import asyncio
import random
from pyrogram import Client
from pyrogram.enums import ChatType
from pyrogram.errors import (
    FloodWait, 
    Unauthorized, 
    UserDeactivated, 
    ChatWriteForbidden, 
    UserBannedInChannel,
    PeerIdInvalid,
    UserAlreadyParticipant,
    InviteRequestSent
)
from db.account import get_active_accounts, update_account_status
from db.setting import get_settings
from config import Config
from util.error import error_handler
from util.logger import send_log

async def run_campaign(bot_client: Client, category_id: str):
    print(f"[INFO] [ENGINE START] Launching WAVE BROADCASTER for Category ID: {category_id}")
    
    try:
        while True:
            settings = await get_settings(category_id)
            ad_messages = settings.get("ad_messages", [])
            gc_delay = settings.get("gc_to_gc", 30)
            rest_time = settings.get("rest_after_loop", 300)
            
            accounts = await get_active_accounts(category_id)
            if not accounts or not ad_messages:
                print(f"[WARNING] [WAITING] Missing active accounts or ads for {category_id}. Pausing 60s.")
                await asyncio.sleep(60)
                continue

            print(f"[INFO] [WAVE INIT] Firing up {len(accounts)} accounts for Synchronized Wave...")
            
            active_clients = []
            for acc in accounts:
                client = Client(
                    name=f"session_{acc['phone_number']}",
                    api_id=Config.API_ID,
                    api_hash=Config.API_HASH,
                    session_string=acc['session_string'],
                    in_memory=True,
                    no_updates=True
                )
                active_clients.append({
                    'client': client,
                    'account': acc,
                    'groups': [],
                    'msg_index': 0,
                    'is_dead': False
                })

            for c_data in active_clients:
                try:
                    await c_data['client'].start()
                except Exception:
                    c_data['is_dead'] = True

            async def setup_client(c_data):
                if c_data['is_dead']: return
                client = c_data['client']
                phone = c_data['account']['phone_number']
                
                try:
                    await client.send_message("spambot", "/start")
                    await asyncio.sleep(2)
                    async for bot_msg in client.get_chat_history("spambot", limit=2):
                        if bot_msg.outgoing: continue
                        msg_text_bot = getattr(bot_msg, "text", "")
                        if msg_text_bot and "Good news" not in msg_text_bot and "free from any restrictions" not in msg_text_bot:
                            c_data['is_dead'] = True
                            await update_account_status(phone, category_id, "frozen")
                            await send_log(bot_client, c_data['account']['user_id'], category_id, "frozen", {"phone": phone, "reason": msg_text_bot})
                        break
                except Exception:
                    pass

                if not c_data['is_dead']:
                    try:
                        async for dialog in client.get_dialogs():
                            if dialog.chat.type in [ChatType.GROUP, ChatType.SUPERGROUP]:
                                c_data['groups'].append(dialog.chat)
                    except Exception:
                        pass

            print(f"[INFO] Running Spam Check and fetching groups for all accounts...")
            await asyncio.gather(*(setup_client(c) for c in active_clients))

            active_clients = [c for c in active_clients if not c['is_dead']]
            if not active_clients:
                print(f"[WARNING] No surviving accounts for {category_id} this round.")
                await asyncio.sleep(60)
                continue

            max_groups = max([len(c['groups']) for c in active_clients] or [0])
            print(f"[INFO] [WAVE READY] Army prepared! Broadcasting to max {max_groups} groups per account.")

            for i in range(max_groups):
                wave_tasks = []
                for c_data in active_clients:
                    if c_data['is_dead']: continue
                    if i < len(c_data['groups']):
                        chat = c_data['groups'][i]
                        wave_tasks.append(process_single_group(c_data, chat, settings, bot_client))

                if wave_tasks:
                    print(f"\n[WAVE] ---> Executing Broadcast for Group Set #{i+1}")
                    await asyncio.gather(*wave_tasks)
                    
                    print(f"[WAVE] <--- Group Set #{i+1} done. GAP TRIGGERED: Sleeping {gc_delay}s...")
                    await asyncio.sleep(gc_delay)

            print(f"\n[INFO] [WAVE COMPLETE] Cycle done. Disconnecting army and resting for {rest_time}s.")
            for c_data in active_clients:
                try:
                    if c_data['client'].is_connected:
                        await c_data['client'].stop()
                except Exception:
                    pass
                    
            await asyncio.sleep(rest_time)

    except asyncio.CancelledError:
        print(f"[INFO] [ENGINE STOPPED] Campaign halted for Category: {category_id}")
        raise 
    except Exception as e:
        print(f"[ERROR] [CRITICAL ERROR] Engine crashed for {category_id}: {e}")

async def process_single_group(c_data, chat, settings, bot_client):
    client = c_data['client']
    phone = c_data['account']['phone_number']
    category_id = c_data['account']['category_id']
    user_id = c_data['account']['user_id']
    
    msg_type = settings.get("msg_type", "random").lower()
    ad_messages = settings.get("ad_messages", [])
    inline_join = settings.get("inline_join", True)

    if msg_type == "sequential":
        msg_text = ad_messages[c_data['msg_index'] % len(ad_messages)]
        c_data['msg_index'] += 1
    else:
        msg_text = random.choice(ad_messages)

    async def execute_inner_send(target_thread_id=None):
        kwargs = {"chat_id": chat.id, "text": msg_text}
        if target_thread_id:
            kwargs["message_thread_id"] = target_thread_id
            
        sent_msg = await client.send_message(**kwargs)
        
        if inline_join:
            await asyncio.sleep(2)
            fsub_bypassed = False
            
            async for history_msg in client.get_chat_history(chat.id, limit=3):
                if history_msg.reply_markup and getattr(history_msg.reply_markup, "inline_keyboard", None):
                    links = []
                    for row in history_msg.reply_markup.inline_keyboard:
                        for btn in row:
                            if btn.url and "t.me" in btn.url and "/c/" not in btn.url:
                                clean_link = btn.url.replace("https://t.me/+", "https://t.me/joinchat/") if "+" in btn.url else btn.url
                                links.append(clean_link)
                    
                    if links:
                        print(f"[INFO] [{phone}] Fsub Bot detected in {chat.title}. Bypassing...")
                        for link in links:
                            try:
                                await client.join_chat(link)
                                await asyncio.sleep(1)  
                            except (UserAlreadyParticipant, InviteRequestSent):
                                pass
                            except Exception:
                                pass 
                        
                        try: await sent_msg.delete()
                        except Exception: pass
                            
                        sent_msg = await client.send_message(**kwargs)
                        print(f"[SUCCESS] [{phone}] Fsub Bypassed & Resent -> {chat.title}")
                        fsub_bypassed = True
                        break 
                        
            if not fsub_bypassed:
                print(f"[SUCCESS] [{phone}] Sent -> {chat.title}")
        else:
            print(f"[SUCCESS] [{phone}] Sent -> {chat.title}")
        
        log_data = {
            "phone": phone,
            "group_name": chat.title,
            "chat_id": chat.id,
            "msg_link": sent_msg.link if sent_msg.link else "Private Group (No Link)"
        }
        await send_log(bot_client, user_id, category_id, "sent", log_data)

    try:
        if getattr(chat, "is_forum", False):
            active_topics = []
            async for topic in client.get_forum_topics(chat.id):
                active_topics.append(topic.message_thread_id)
            for thread_id in active_topics:
                await execute_inner_send(target_thread_id=thread_id)
        else:
            await execute_inner_send()
            
    except (ChatWriteForbidden, UserBannedInChannel):
        print(f"[WARNING] [{phone}] Write forbidden in {chat.title}. Auto-leaving group.")
        try: await client.leave_chat(chat.id)
        except Exception: pass
        
    except FloodWait as e:
        print(f"[WARNING] [{phone}] FloodWait {e.value}s in {chat.title}. Skipping to next.")
        log_data = {"phone": phone, "wait_time": e.value}
        await send_log(bot_client, user_id, category_id, "floodwait", log_data)
        
    except (Unauthorized, UserDeactivated):
        reason_text = "Session Revoked (Logged out) or Account Deleted."
        print(f"[ERROR] [{phone}] {reason_text}")
        c_data['is_dead'] = True 
        await update_account_status(phone, category_id, "frozen")
        log_data = {"phone": phone, "reason": reason_text}
        await send_log(bot_client, user_id, category_id, "frozen", log_data)
        
    except PeerIdInvalid:
        pass
    except Exception as e:
        print(f"[ERROR] [{phone}] Failed on group {chat.title}: {e}")
