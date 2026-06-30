import motor.motor_asyncio
from config import Config

db_client = motor.motor_asyncio.AsyncIOMotorClient(Config.DB_URI)
db = db_client[Config.DB_NAME]

users_col = db["users"]
categories_col = db["categories"]
accounts_col = db["accounts"]
settings_col = db["settings"]
join_queue_col = db["join_queue"]

async def ping_db():
    try:
        await db.command("ping")
        print("[SUCCESS] MongoDB Connection Successful!")
        return True 
    except Exception as e:
        print(f"[ERROR] MongoDB Connection Failed: {e}")
        return False
