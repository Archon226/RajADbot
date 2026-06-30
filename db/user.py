from db.core import users_col
from datetime import datetime

async def register_user(user_id: int, username: str, first_name: str) -> bool:
    try:
        user = await users_col.find_one({"user_id": user_id})
        
        if not user:
            await users_col.insert_one({
                "user_id": user_id,
                "username": username,
                "first_name": first_name,
                "total_categories": 0,
                "active": True,
                "joined_at": datetime.utcnow()
            })
            print(f"🆕 New User Registered: {user_id} | {first_name}")
            return True
        
        if user.get("username") != username or user.get("first_name") != first_name:
            await users_col.update_one(
                {"user_id": user_id},
                {"$set": {
                    "username": username, 
                    "first_name": first_name
                }}
            )
            
        return False
    except Exception as e:
        print(f"❌ Error in register_user: {e}")
        return False

async def get_user(user_id: int) -> dict:
    try:
        return await users_col.find_one({"user_id": user_id})
    except Exception as e:
        print(f"❌ Error in get_user: {e}")
        return None
