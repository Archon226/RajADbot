import asyncio
from datetime import datetime, timedelta
from pyrogram import Client
from pyrogram.errors import (
    FloodWait, 
    UserAlreadyParticipant, 
    InviteRequestSent, 
    InviteHashExpired, 
    InviteHashInvalid,
    Unauthorized,
    UserDeactivated
)
from db.join import get_pending_joins, update_join_status, mark_join_failed
from db.account import update_account_status
from config import Config
from util.logger import send_log

async def auto_join_worker(bot_client: Client):
    print("[INFO] Persistent Auto-Join WAVE Worker Started.")
    
    while True:
        try:
            pending_tasks = await get_pending_joins()
            
            if not pending_tasks:
                await asyncio.sleep(30)
                continue
                
            accounts_data = {}
            tasks_by_link = {}
            
            for task in pending_tasks:
                phone = task["phone_number"]
                link = task["target_link"]
                
                if phone not in accounts_data:
                    accounts_data[phone] = {
                        "session_string": task["session_string"],
                        "user_id": task["user_id"],
                        "category_id": task["category_id"]
                    }
                    
                if link not in tasks_by_link:
                    tasks_by_link[link] = []
                tasks_by_link[link].append(task)

            print(f"[WAVE INIT] Connecting {len(accounts_data)} accounts for Join Wave...")
            active_clients = {}
            dead_or_frozen_phones = set()
            
            for phone, data in accounts_data.items():
                client = Client(
                    name=f"joiner_{phone}",
                    api_id=Config.API_ID,
                    api_hash=Config.API_HASH,
                    session_string=data["session_string"],
                    in_memory=True,
                    no_updates=True
                )
                try:
                    await client.start()
                    active_clients[phone] = client
                except (Unauthorized, UserDeactivated):
                    print(f"[ERROR] [{phone}] Account logged out or dead. Freezing in DB.")
                    await update_account_status(phone, data["category_id"], "frozen")
                    
                    reason_text = "Session Revoked (Logged out) or Account Deleted."
                    await send_log(bot_client, data["user_id"], data["category_id"], "frozen", {"phone": phone, "reason": reason_text})
                    
                    dead_or_frozen_phones.add(phone)
                    for t in pending_tasks:
                        if t["phone_number"] == phone:
                            await mark_join_failed(t["_id"], "account_dead")
                except Exception as e:
                    print(f"[WARNING] Could not start client for {phone}: {e}")
                    dead_or_frozen_phones.add(phone)

            if not active_clients:
                print("[WARNING] No active clients successfully connected. Retrying later...")
                await asyncio.sleep(30)
                continue

            for link, tasks in tasks_by_link.items():
                wave_tasks = []
                
                for task in tasks:
                    phone = task["phone_number"]
                    if phone in dead_or_frozen_phones or phone not in active_clients:
                        continue
                        
                    client = active_clients[phone]
                    wave_tasks.append(execute_single_join(bot_client, client, task, dead_or_frozen_phones))
                
                if wave_tasks:
                    print(f"\n[WAVE JOIN] ---> Attacking Link: {link} with {len(wave_tasks)} accounts")
                    await asyncio.gather(*wave_tasks)
                    
                    print(f"[WAVE JOIN] <--- Join Wave Complete for link. GAP TRIGGERED: Sleeping 60s...")
                    await asyncio.sleep(60)

            print("\n[INFO] [WAVE COMPLETE] Queue processed. Disconnecting Join Army.")
            for client in active_clients.values():
                try:
                    if client.is_connected:
                        await client.stop()
                except Exception:
                    pass
            
            await asyncio.sleep(10)
            
        except Exception as e:
            print(f"[ERROR] Auto-Join Worker Loop crashed: {e}")
            await asyncio.sleep(10)


async def execute_single_join(bot_client, client, task, floodwaited_set):
    link = task["target_link"]
    task_id = task["_id"]
    phone = task["phone_number"]
    user_id = task["user_id"]
    category_id = task["category_id"]

    try:
        clean_link = link.replace("https://t.me/+", "https://t.me/joinchat/") if "+" in link else link
        chat = await client.join_chat(clean_link)
        
        await update_join_status(task_id, "success")
        log_data = {"phone": phone, "group_name": chat.title, "link": clean_link}
        await send_log(bot_client, user_id, category_id, "join", log_data)
        
    except UserAlreadyParticipant:
        await update_join_status(task_id, "success")
        
    except InviteRequestSent:
        await update_join_status(task_id, "success")
        log_data = {"phone": phone, "group_name": "Private Group (Approval Pending)", "link": clean_link}
        await send_log(bot_client, user_id, category_id, "join", log_data)
        
    except FloodWait as e:
        floodwaited_set.add(phone)
        resume_time = datetime.utcnow() + timedelta(seconds=e.value)
        await update_join_status(task_id, "floodwait", resume_at=resume_time)
        
        log_data = {"phone": phone, "wait_time": e.value}
        await send_log(bot_client, user_id, category_id, "floodwait", log_data)
        
    except (InviteHashExpired, InviteHashInvalid):
        await mark_join_failed(task_id, "invalid_link")
        log_data = {"phone": phone, "link": clean_link, "error": "Invalid or Expired Link"}
        await send_log(bot_client, user_id, category_id, "join_failed", log_data)
        
    except Exception as e:
        await mark_join_failed(task_id, str(e))
        log_data = {"phone": phone, "link": clean_link, "error": str(e)[:50]}
        await send_log(bot_client, user_id, category_id, "join_failed", log_data)
