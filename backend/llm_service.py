import google.generativeai as genai
from config import Config
import json
import re
import time
import random

class LLMService:
    
    def __init__(self):
        if Config.GEMINI_API_KEY:
            genai.configure(api_key=Config.GEMINI_API_KEY)
        self.models = {
            'gemini-2.5-flash': 'gemini-2.5-flash',
        }
        self.rate_limit_rpm = 4  # limit 5rpm
        self.request_timestamps = []
    
    def classify_question(self, question):
        question_lower = question.lower()
        
        currency_keywords = ['convert', 'conversion', 'rate', 'exchange', 'eur', 'gbp', 'jpy', 'pound', 'euro', 'yen', 'usd', 'dollar']
        location_keywords = ['latitude', 'longitude', 'location', 'coordinates', 'lat', 'lon']
        
        has_currency = any(keyword in question_lower for keyword in currency_keywords)
        has_location = any(keyword in question_lower for keyword in location_keywords)
        
        db_keywords = ['customer', 'employee', 'invoice', 'order', 'payroll', 'department', 'product', 'paid', 'revenue', 'salary', 'outstanding', 'balance']
        has_db = any(keyword in question_lower for keyword in db_keywords)
        
        if (has_currency or has_location) and has_db:
            return 'mixed'
        elif has_currency or has_location:
            return 'external'
        else:
            return 'database'

    def _respect_rate_limit(self):
        
        if not self.rate_limit_rpm:
            return
        now = time.time()
        window = 60
        self.request_timestamps = [t for t in self.request_timestamps if now - t < window]
        if len(self.request_timestamps) >= self.rate_limit_rpm:
            sleep_for = max(0.5, window - (now - self.request_timestamps[0]) + 0.25)
            print(f"Rate limiter sleeping for {sleep_for:.1f}s to stay under quota")
            time.sleep(sleep_for)
        self.request_timestamps.append(time.time())
    
    def generate_sql(self, question, schema_info, llm_name='gemini-2.5-flash'):
        
        model_name = self.models.get(llm_name, 'gemini-2.0-flash')
        self._respect_rate_limit()
        
        prompt = f"""You are a SQL expert. Given a database schema and a natural language question, generate a valid PostgreSQL query.

{schema_info}

Rules:
1. Generate ONLY the SQL query, no explanations
2. Use proper JOINs, WHERE clauses, GROUP BY, ORDER BY as needed
3. For "total" questions, use SUM()
4. For "highest/most/top" questions, use ORDER BY DESC LIMIT 1 (or LIMIT N for top N)
5. For date ranges like "last 30 days" or "last 24 months", use CURRENT_DATE
6. For "overdue" invoices, compare due_date < CURRENT_DATE AND status != 'paid'
7. Return exact column names that answer the question
8. Do not use semicolon at the end
9. For currency amounts, ensure proper decimal handling
10. Be case-insensitive in comparisons where appropriate

Question: {question}

SQL Query:"""

        max_retries = 3
        for attempt in range(max_retries):
            try:
                model = genai.GenerativeModel(model_name)
                response = model.generate_content(prompt)
                sql = response.text.strip()
                
                # clean SQL
                sql = sql.replace('```sql', '').replace('```', '').strip()
                sql = sql.rstrip(';')
                
                return sql
            except Exception as e:
                error_str = str(e)
                is_rate_limit = '429' in error_str or 'quota' in error_str.lower()
                if is_rate_limit and attempt < max_retries - 1:
                    wait_time = (2 ** attempt) * 40 + random.uniform(0, 1)
                    print(f"Rate limit hit, waiting {wait_time:.1f}s before retry {attempt + 1}/{max_retries}")
                    time.sleep(wait_time)
                    continue
                print(f"LLM error: {e}")
                raise Exception(f"Failed to generate SQL: {error_str}")
    
    def extract_external_api_params(self, question):
        question_lower = question.lower()
        result = {
            'type': None,
            'params': {}
        }
        
        date_pattern = r'(?:january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{1,2},\s+\d{4}'
        date_match = re.search(date_pattern, question_lower)
        date_value = None
        if date_match:
            from datetime import datetime
            date_str = date_match.group()
            try:
                dt = datetime.strptime(date_str, '%B %d, %Y')
                date_value = dt.strftime('%Y-%m-%d')
            except:
                pass
        
        if 'latitude' in question_lower or 'longitude' in question_lower:
            place_pattern = r'(?:of|for)\s+([A-Z][a-zA-Z\s,]+?)(?:\s+according|\?|$)'
            match = re.search(place_pattern, question)
            if match:
                place_name = match.group(1).strip().rstrip(',')
                result['type'] = 'location'
                result['params'] = {
                    'place_name': place_name,
                    'return_lat_only': 'latitude' in question_lower and 'longitude' not in question_lower,
                    'return_lon_only': 'longitude' in question_lower and 'latitude' not in question_lower
                }
                return result
        
        if 'convert' in question_lower or 'conversion' in question_lower or 'exchange rate' in question_lower:
            currency_mapping = {
                'us dollar': 'USD', 'dollar': 'USD', 'usd': 'USD',
                'euro': 'EUR', 'eur': 'EUR', 'euros': 'EUR',
                'pound': 'GBP', 'gbp': 'GBP', 'british pound': 'GBP', 'pounds': 'GBP',
                'yen': 'JPY', 'jpy': 'JPY',
                'cad': 'CAD', 'canadian dollar': 'CAD',
            }
            
            from_curr = None
            to_curr = None
            
            to_pattern = r'(?:from\s+)?(\w+)\s+to\s+(\w+)(?:\s+exchange|\s+rate)?'
            match = re.search(to_pattern, question_lower)
            if match:
                from_str = match.group(1)
                to_str = match.group(2)
                from_curr = currency_mapping.get(from_str, from_str.upper())
                to_curr = currency_mapping.get(to_str, to_str.upper())
            
            
            amount_pattern = r'\b(\d+(?:\.\d+)?)\s*(?:us\s+)?(?:dollar|usd|euro|eur|pound|gbp)'
            amount_match = re.search(amount_pattern, question_lower)
            amount = float(amount_match.group(1)) if amount_match else None
            
            if from_curr and to_curr:
                result['type'] = 'currency_conversion'
                result['params'] = {
                    'from_currency': from_curr,
                    'to_currency': to_curr,
                    'amount': amount,
                    'date': date_value
                }
        
        return result
    
    def analyze_question_with_llm(self, question, llm_name='gemini-2.5-flash'):
        
        model_name = self.models.get(llm_name, 'gemini-2.0-flash')
        self._respect_rate_limit()
        
        prompt = f"""Analyze this question and determine what information is needed:

Question: {question}

Respond in JSON format:
{{
    "needs_database": true/false,
    "needs_currency_conversion": true/false,
    "needs_location": true/false,
    "db_question": "rephrased question for database if needed",
    "from_currency": "USD" or null,
    "to_currency": "EUR" or null
}}

Response:"""

        max_retries = 3
        for attempt in range(max_retries):
            try:
                model = genai.GenerativeModel(model_name)
                response = model.generate_content(prompt)
                text = response.text.strip()
                
                # extract JSON
                json_match = re.search(r'\{.*\}', text, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
                return None
            except Exception as e:
                error_str = str(e)
                is_rate_limit = '429' in error_str or 'quota' in error_str.lower()
                if is_rate_limit and attempt < max_retries - 1:
                    wait_time = (2 ** attempt) * 5 + random.uniform(0, 1)
                    print(f"Rate limit hit (analysis), waiting {wait_time:.1f}s before retry {attempt + 1}/{max_retries}")
                    time.sleep(wait_time)
                    continue
                print(f"LLM analysis error: {e}")
                return None
