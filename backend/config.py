import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Database
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = os.getenv('DB_PORT', '5432')
    DB_NAME = os.getenv('DB_NAME', 'bcf_db')
    DB_USER = os.getenv('DB_USER', 'postgres')
    DB_PASSWORD = os.getenv('DB_PASSWORD', '')
    
    # LLM
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')
    
    # Server
    PORT = int(os.getenv('PORT', 8080))
    
    # External APIs
    CURRENCY_API_BASE = "https://api.frankfurter.app"
    LOCATION_API_BASE = "https://nominatim.openstreetmap.org"
