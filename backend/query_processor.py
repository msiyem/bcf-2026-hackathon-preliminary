from database import db
from llm_service import LLMService
from external_apis import ExternalAPIs
import re

class QueryProcessor:
    
    def __init__(self):
        self.llm_service = LLMService()
    
    def determine_result_type(self, rows, columns):
        
        if not rows or len(rows) == 0:
            return 'scalar'
        
        if len(rows) == 1 and len(columns) == 1:
            return 'scalar'
        elif len(rows) == 1:
            return 'record'
        else:
            return 'table'
    
    def normalize_rows(self, rows):
        
        normalized = []
        for row in rows:
            normalized_row = []
            for value in row:
                if value is None:
                    normalized_row.append(None)
                elif isinstance(value, (int, float, str, bool)):
                    normalized_row.append(value)
                else:
                    normalized_row.append(str(value))
            normalized.append(normalized_row)
        return normalized
    
    def process_database_question(self, question, llm_name):
        
        try:
            schema_info = db.format_schema_for_llm()
            sql = self.llm_service.generate_sql(question, schema_info, llm_name)
            
            print(f"Generated SQL: {sql}")
            
            result = db.execute_query(sql)
            columns = result['columns']
            rows = self.normalize_rows(result['rows'])
            
            result_type = self.determine_result_type(rows, columns)
            
            return {
                'question': question,
                'llm': llm_name,
                'result_type': result_type,
                'columns': columns,
                'rows': rows,
                'meta': {
                    'row_count': len(rows),
                    'source': 'database'
                }
            }
        except Exception as e:
            raise Exception(f"Database query failed: {str(e)}")
    
    def process_external_question(self, question, llm_name):
        
        api_info = self.llm_service.extract_external_api_params(question)
        
        if api_info['type'] == 'currency_conversion':
            params = api_info['params']
            date = params.get('date')
            
            if params.get('amount'):
                converted = ExternalAPIs.convert_amount(
                    params['amount'],
                    params['from_currency'],
                    params['to_currency'],
                    date
                )
                column_name = f"amount_{params['to_currency'].lower()}"
                return {
                    'question': question,
                    'llm': llm_name,
                    'result_type': 'scalar',
                    'columns': [column_name],
                    'rows': [[converted]],
                    'meta': {
                        'row_count': 1,
                        'source': 'external'
                    }
                }
            else:
                rate = ExternalAPIs.get_conversion_rate(
                    params['from_currency'],
                    params['to_currency'],
                    date
                )
                return {
                    'question': question,
                    'llm': llm_name,
                    'result_type': 'scalar',
                    'columns': ['rate'],
                    'rows': [[rate]],
                    'meta': {
                        'row_count': 1,
                        'source': 'external'
                    }
                }
        
        elif api_info['type'] == 'location':
            params = api_info['params']
            location = ExternalAPIs.get_location(params['place_name'])
            if location:
                # latitude
                if params.get('return_lat_only'):
                    return {
                        'question': question,
                        'llm': llm_name,
                        'result_type': 'scalar',
                        'columns': ['latitude'],
                        'rows': [[location['lat']]],
                        'meta': {
                            'row_count': 1,
                            'source': 'external'
                        }
                    }
                # longitude
                elif params.get('return_lon_only'):
                    return {
                        'question': question,
                        'llm': llm_name,
                        'result_type': 'scalar',
                        'columns': ['longitude'],
                        'rows': [[location['lon']]],
                        'meta': {
                            'row_count': 1,
                            'source': 'external'
                        }
                    }
                # both
                else:
                    return {
                        'question': question,
                        'llm': llm_name,
                        'result_type': 'record',
                        'columns': ['lat', 'lon'],
                        'rows': [[location['lat'], location['lon']]],
                        'meta': {
                            'row_count': 1,
                            'source': 'external'
                        }
                    }
        
        raise Exception("Could not process external API question")
    
    def process_mixed_question(self, question, llm_name):
        api_info = self.llm_service.extract_external_api_params(question)
        date = api_info['params'].get('date') if api_info['params'] else None
        
        analysis = self.llm_service.analyze_question_with_llm(question, llm_name)
        
        if not analysis:
            return self._handle_mixed_fallback(question, llm_name, date)
        
        db_question = analysis.get('db_question', question)
        schema_info = db.format_schema_for_llm()
        sql = self.llm_service.generate_sql(db_question, schema_info, llm_name)
        
        print(f"Generated SQL for mixed query: {sql}")
        
        result = db.execute_query(sql)
        
        if analysis.get('needs_currency_conversion'):
            from_curr = analysis.get('from_currency', 'EUR')
            to_curr = analysis.get('to_currency', 'USD')
            
            rate = ExternalAPIs.get_conversion_rate(from_curr, to_curr, date)
            
            converted_rows = []
            for row in result['rows']:
                converted_row = []
                for value in row:
                    if isinstance(value, (int, float)) and value is not None:
                        converted_row.append(round(value * rate, 2))
                    else:
                        converted_row.append(value)
                converted_rows.append(converted_row)
            
            converted_columns = []
            for col in result['columns']:
                if 'paid' in col.lower() or 'amount' in col.lower() or 'cost' in col.lower() or 'revenue' in col.lower() or 'balance' in col.lower() or 'salary' in col.lower() or 'pay' in col.lower():
                    converted_columns.append(col.replace('_eur', '').replace('_paid', '').replace('_usd', '') + f'_{to_curr.lower()}')
                else:
                    converted_columns.append(col)
            
            rows = self.normalize_rows(converted_rows)
            result_type = self.determine_result_type(rows, converted_columns)
            
            return {
                'question': question,
                'llm': llm_name,
                'result_type': result_type,
                'columns': converted_columns,
                'rows': rows,
                'meta': {
                    'row_count': len(rows),
                    'source': 'mixed'
                }
            }
        
        rows = self.normalize_rows(result['rows'])
        result_type = self.determine_result_type(rows, result['columns'])
        
        return {
            'question': question,
            'llm': llm_name,
            'result_type': result_type,
            'columns': result['columns'],
            'rows': rows,
            'meta': {
                'row_count': len(rows),
                'source': 'mixed'
            }
        }
    
    def _handle_mixed_fallback(self, question, llm_name, date=None):
        question_lower = question.lower()
        
        to_currency = 'USD'
        from_currency = 'EUR'
        
        if 'pound' in question_lower or 'gbp' in question_lower:
            to_currency = 'GBP'
        elif 'yen' in question_lower or 'jpy' in question_lower:
            to_currency = 'JPY'
        elif 'usd' in question_lower or 'dollar' in question_lower:
            to_currency = 'USD'
        elif 'euro' in question_lower or 'eur' in question_lower:
            to_currency = 'EUR'
        
        schema_info = db.format_schema_for_llm()
        sql = self.llm_service.generate_sql(question, schema_info, llm_name)
        
        print(f"Generated SQL (fallback): {sql}")
        
        result = db.execute_query(sql)
        rate = ExternalAPIs.get_conversion_rate(from_currency, to_currency, date)
        
        converted_rows = []
        for row in result['rows']:
            converted_row = []
            for value in row:
                if isinstance(value, (int, float)) and value is not None:
                    converted_row.append(round(value * rate, 2))
                else:
                    converted_row.append(value)
            converted_rows.append(converted_row)
        
        converted_columns = []
        for col in result['columns']:
            if any(keyword in col.lower() for keyword in ['paid', 'amount', 'cost', 'revenue', 'total']):
                converted_columns.append(col + f'_{to_currency.lower()}')
            else:
                converted_columns.append(col)
        
        rows = self.normalize_rows(converted_rows)
        result_type = self.determine_result_type(rows, converted_columns)
        
        return {
            'question': question,
            'llm': llm_name,
            'result_type': result_type,
            'columns': converted_columns,
            'rows': rows,
            'meta': {
                'row_count': len(rows),
                'source': 'mixed'
            }
        }
    
    def process_query(self, question, llm_name='gemini-2.5-flash'):
        """main process"""
        
        # classify question
        question_type = self.llm_service.classify_question(question)
        
        print(f"Question type: {question_type}")
        
        if question_type == 'database':
            return self.process_database_question(question, llm_name)
        elif question_type == 'external':
            return self.process_external_question(question, llm_name)
        elif question_type == 'mixed':
            return self.process_mixed_question(question, llm_name)
        else:
            raise Exception(f"Unknown question type: {question_type}")
