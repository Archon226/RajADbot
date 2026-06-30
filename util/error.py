import asyncio
import random
import functools
from pyrogram.errors import (
    FloodWait,
    Unauthorized,
    UserDeactivated,
    ChatWriteForbidden,
    UserBannedInChannel,
    SlowmodeWait
)

def error_handler(func):
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        while True:
            try:
                return await func(*args, **kwargs)
                
            except FloodWait as e:
                buffer = random.randint(2, 5) 
                wait_time = e.value + buffer
                print(f"⏳ [FLOODWAIT] Rate limited. Sleeping for {wait_time} seconds...")
                await asyncio.sleep(wait_time)
                continue 
                
            except SlowmodeWait as e:
                print(f"🐌 [SLOWMODE] Chat has slowmode. Sleeping for {e.value} seconds...")
                await asyncio.sleep(e.value)
                continue
                
            except (Unauthorized, UserDeactivated):
                print("☠️ [DEAD SESSION] Account is banned or logged out.")
                return "dead"
                
            except (ChatWriteForbidden, UserBannedInChannel):
                print("🚫 [RESTRICTED] Account lacks permission to write in this chat.")
                return "skip"
                
            except Exception as e:
                print(f"❌ [UNEXPECTED ERROR] {e}")
                return "error"
                
    return wrapper
