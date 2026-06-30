from db.core import accounts_col
from datetime import datetime

async def add_account(user_id: int, category_id: str, phone_number: str, session_string: str) -> bool:
    """new"""
    try:
        
        existing = await accounts_col.find_one({
            "category_id": category_id,
            "phone_number": phone_number
        })
        
        if existing:
            return False

        await accounts_col.insert_one({
            "user_id": user_id,
            "category_id": category_id,
            "phone_number": phone_number,
            "session_string": session_string,
            "status": "active",
            "added_at": datetime.utcnow()
        })
        return True
    except Exception as e:
        print(f"[ERROR] Adding account: {e}")
        return False

async def get_accounts(category_id: str) -> list:
    """specific"""
    try:
        cursor = accounts_col.find({"category_id": category_id})
        return await cursor.to_list(length=1000) 
    except Exception as e:
        print(f"[ERROR] Fetching accounts for {category_id}: {e}")
        return []

async def get_active_accounts(category_id: str) -> list:
    """all"""
    try:
        cursor = accounts_col.find({"category_id": category_id, "status": "active"})
        return await cursor.to_list(length=1000)
    except Exception as e:
        print(f"[ERROR] Fetching active accounts for {category_id}: {e}")
        return []

async def update_account_status(phone_number: str, category_id: str, status: str) -> bool:
    """Account freeze"""
    try:
        result = await accounts_col.update_one(
            {"phone_number": phone_number, "category_id": category_id},
            {"$set": {"status": status}}
        )
        return result.modified_count > 0
    except Exception as e:
        print(f"[ERROR] Updating account status: {e}")
        return False

async def delete_account(phone_number: str, category_id: str) -> bool:
    """Specific account"""
    try:
        result = await accounts_col.delete_one({
            "phone_number": phone_number,
            "category_id": category_id
        })
        return result.deleted_count > 0
    except Exception as e:
        print(f"[ERROR] Deleting account: {e}")
        return False

async def delete_dead_accounts(category_id: str) -> int:
    """dead"""
    try:
        result = await accounts_col.delete_many({
            "category_id": category_id,
            "status": {"$ne": "active"}
        })
        return result.deleted_count
    except Exception as e:
        print(f"[ERROR] Cleaning dead accounts: {e}")
        return 0
        
async def count_accounts(category_id: str) -> dict:
    """
    dash
    """
    try:
        # Single query fetch
        all_accs = await accounts_col.find({"category_id": category_id}).to_list(length=None)
        
        total = len(all_accs)
        active = sum(1 for a in all_accs if a.get("status") == "active")
        frozen = total - active
        
        return {"total": total, "active": active, "frozen": frozen}
    except Exception as e:
        print(f"[ERROR] Counting accounts: {e}")
        return {"total": 0, "active": 0, "frozen": 0}
