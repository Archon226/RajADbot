import math
from datetime import datetime
from bson import ObjectId
from db.core import db
from db.account import get_active_accounts

join_queue_col = db["join_queue"]

async def add_to_join_queue(user_id: int, category_id: str, links_list: list, join_type: str) -> bool:
    try:
        accounts = await get_active_accounts(category_id)
        if not accounts:
            print(f"[ERROR] No active accounts found to assign links for category {category_id}")
            return False

        tasks_to_insert = []

        if join_type.lower() == "all":
            for acc in accounts:
                for link in links_list:
                    existing = await join_queue_col.find_one({
                        "category_id": category_id,
                        "phone_number": acc["phone_number"],
                        "target_link": link,
                        "status": {"$in": ["pending", "floodwait", "success"]}
                    })
                    if not existing:
                        tasks_to_insert.append({
                            "user_id": user_id,
                            "category_id": category_id,
                            "phone_number": acc["phone_number"],
                            "session_string": acc["session_string"],
                            "target_link": link,
                            "status": "pending",
                            "resume_at": None,
                            "error_reason": None,
                            "created_at": datetime.utcnow()
                        })

        elif join_type.lower() == "distributed":
            chunk_size = math.ceil(len(links_list) / len(accounts))
            
            for i, acc in enumerate(accounts):
                assigned_chunk = links_list[i * chunk_size : (i + 1) * chunk_size]
                
                for link in assigned_chunk:
                    existing = await join_queue_col.find_one({
                        "category_id": category_id,
                        "phone_number": acc["phone_number"],
                        "target_link": link,
                        "status": {"$in": ["pending", "floodwait", "success"]}
                    })
                    if not existing:
                        tasks_to_insert.append({
                            "user_id": user_id,
                            "category_id": category_id,
                            "phone_number": acc["phone_number"],
                            "session_string": acc["session_string"],
                            "target_link": link,
                            "status": "pending",
                            "resume_at": None,
                            "error_reason": None,
                            "created_at": datetime.utcnow()
                        })

        if tasks_to_insert:
            await join_queue_col.insert_many(tasks_to_insert)
            return True
            
        return False

    except Exception as e:
        print(f"[ERROR] Failed to add tasks to join queue: {e}")
        return False

async def get_pending_joins() -> list:
    try:
        current_time = datetime.utcnow()
        
        active_floodwaits = await join_queue_col.find({
            "status": "floodwait",
            "resume_at": {"$gt": current_time}
        }).to_list(length=None)
        
        blocked_phones = [task["phone_number"] for task in active_floodwaits]

        query = {
            "$or": [
                {
                    "status": "pending",
                    "phone_number": {"$nin": blocked_phones}
                },
                {
                    "status": "floodwait",
                    "resume_at": {"$lte": current_time}
                }
            ]
        }
        cursor = join_queue_col.find(query)
        return await cursor.to_list(length=500)
    except Exception as e:
        print(f"[ERROR] Fetching pending joins from queue: {e}")
        return []

async def update_join_status(task_id: ObjectId, status: str, resume_at: datetime = None) -> bool:
    try:
        update_data = {"status": status}
        if resume_at:
            update_data["resume_at"] = resume_at
            
        result = await join_queue_col.update_one(
            {"_id": task_id},
            {"$set": update_data}
        )
        return result.modified_count > 0
    except Exception as e:
        print(f"[ERROR] Updating join status for task {task_id}: {e}")
        return False

async def mark_join_failed(task_id: ObjectId, reason: str) -> bool:
    try:
        result = await join_queue_col.update_one(
            {"_id": task_id},
            {"$set": {"status": "failed", "error_reason": reason}}
        )
        return result.modified_count > 0
    except Exception as e:
        print(f"[ERROR] Marking join task {task_id} as failed: {e}")
        return False

async def get_queue_stats(category_id: str) -> dict:
    try:
        all_tasks = await join_queue_col.find({"category_id": category_id}).to_list(length=None)
        
        total = len(all_tasks)
        joined = sum(1 for t in all_tasks if t.get("status") == "success")
        pending = sum(1 for t in all_tasks if t.get("status") == "pending")
        frozen = sum(1 for t in all_tasks if t.get("status") == "floodwait")
        failed = sum(1 for t in all_tasks if t.get("status") == "failed")
        
        return {
            "total": total,
            "joined": joined,
            "pending": pending,
            "frozen": frozen,
            "failed": failed
        }
    except Exception as e:
        print(f"[ERROR] Fetching queue stats for {category_id}: {e}")
        return {"total": 0, "joined": 0, "pending": 0, "frozen": 0, "failed": 0}
