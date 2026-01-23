import requests
from config import Config

class ExternalAPIs:
    
    @staticmethod
    def get_conversion_rate(base_currency, target_currency, date=None):
    
        try:
            if date:
                url = f"{Config.CURRENCY_API_BASE}/{date}"
            else:
                url = f"{Config.CURRENCY_API_BASE}/latest"
            
            params = {
                'base': base_currency.upper(),
                'symbols': target_currency.upper()
            }
            response = requests.get(url, params=params, timeout=50)
            response.raise_for_status()
            data = response.json()
            
            rate = data['rates'].get(target_currency.upper())
            return rate
        except Exception as e:
            print(f"Currency API error: {e}")
            return None
    
    @staticmethod
    def convert_amount(amount, from_currency, to_currency, date=None):
        rate = ExternalAPIs.get_conversion_rate(from_currency, to_currency, date)
        if rate:
            return round(amount * rate, 2)
        return None
    
    @staticmethod
    def get_location(place_name):
        try:
            url = f"{Config.LOCATION_API_BASE}/search"
            params = {
                'q': place_name,
                'format': 'json',
                'limit': 1
            }
            headers = {
                'User-Agent': 'BCF-Hackathon-2026'
            }
            response = requests.get(url, params=params, headers=headers, timeout=50)
            response.raise_for_status()
            data = response.json()
            
            if data and len(data) > 0:
                first_result = data[0]
                return {
                    'lat': float(first_result['lat']),
                    'lon': float(first_result['lon']),
                    'display_name': first_result.get('display_name', '')
                }
            return None
        except Exception as e:
            print(f"Location API error: {e}")
            return None
    
    @staticmethod
    def get_supported_currencies():

        try:
            url = f"{Config.CURRENCY_API_BASE}/currencies"
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Currency list error: {e}")
            return None
