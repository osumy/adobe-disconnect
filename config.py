import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    BOT_TOKEN = os.getenv("BOT_TOKEN")
    API_BASE_URL = os.getenv("API_BASE_URL")
    FILES_PATH = os.getenv("FILES_PATH")
    APARAT_USERNAME = os.getenv("APARAT_USERNAME")
    APARAT_PASSWORD = os.getenv("APARAT_PASSWORD")
    NAMASHA_USERNAME = os.getenv("NAMASHA_USERNAME")
    NAMASHA_PASSWORD = os.getenv("NAMASHA_PASSWORD")
    
config = Config()
