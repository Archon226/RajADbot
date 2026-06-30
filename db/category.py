import uuid
from datetime import datetime
from db.core import categories_col, accounts_col, settings_col, join_queue_col

async def create_category(user_id: int, name: str) -> str:
    """New cata."""
    try:
        # Generate 
        category_id = uuid.uuid4().hex[:8]
        
        await categories_col.insert_one({
            "category_id": category_id,
            "user_id": user_id,
            "name": name,
            "status": "stopped", # default status
            "created_at": datetime.utcnow()
        })
        
        return category_id
    except Exception as e:
        print(f"[ERROR] Error creating category for {user_id}: {e}")
        return None

async def get_categories(user_id: int) -> list:
    """User list"""
    try:
        cursor = categories_col.find({"user_id": user_id}).sort("created_at", -1)
        categories = await cursor.to_list(length=100) # Maximum 100 categories per user
        return categories
    except Exception as e:
        print(f"[ERROR] Error fetching categories for {user_id}: {e}")
        return []

async def get_category(category_id: str) -> dict:
    """specs"""
    try:
        return await categories_col.find_one({"category_id": category_id})
    except Exception as e:
        print(f"[ERROR] Error fetching category {category_id}: {e}")
        return None

async def delete_entire_category(category_id: str) -> bool:
    """
    DEEP CLEAN
    """
    try:
        # 1. Main 
        await categories_col.delete_one({"category_id": category_id})
        
        
        await accounts_col.delete_many({"category_id": category_id})
        
        
        await settings_col.delete_one({"category_id": category_id})
        
        
        await join_queue_col.delete_many({"category_id": category_id})
        
        print(f"[SUCCESS] Deep Clean complete for Category: {category_id}. All associated data wiped.")
        return True
    except Exception as e:
        print(f"[ERROR] Category Deep Clean failed for {category_id}: {e}")
        return False



async def update_category_status(category_id: str, status: str) -> bool:
    """Cat."""
    try:
        result = await categories_col.update_one(
            {"category_id": category_id}, 
            {"$set": {"status": status}}
        )
        return result.modified_count > 0
    except Exception as e:
        print(f"[ERROR] Status update failed for category {category_id}: {e}")
        return False

async def get_running_categories() -> list:
    """Bot start."""
    try:
        cursor = categories_col.find({"status": "running"})
        return await cursor.to_list(length=None)
    except Exception as e:
        print(f"[ERROR] Failed to fetch running categories: {e}")
        return []
