import os
from dotenv import load_dotenv


load_dotenv()

class Config:
    # Telegram API Credentials
    API_ID = int(os.getenv("API_ID", ""))
    API_HASH = os.getenv("API_HASH", "")
    BOT_TOKEN = os.getenv("BOT_TOKEN", "")
    
    # Database Configuration (MongoDB)
    DB_URI = os.getenv("DB_URI", "")
    DB_NAME = os.getenv("DB_NAME", "category") 
    
    
    @classmethod
    def validate(cls):
        if not cls.API_ID or not cls.API_HASH:
            raise ValueError("❌ API_ID ya API_HASH missing hai .env file mein!")
        if not cls.BOT_TOKEN:
            raise ValueError("❌ BOT_TOKEN missing hai .env file mein!")
        if not cls.DB_URI:
            raise ValueError("❌ DB_URI missing hai! MongoDB connection ke bina bot nahi chalega.")


Config.validate()
