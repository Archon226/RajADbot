import asyncio
import logging
from pyrogram import Client, idle
from pyrogram.enums import ParseMode
from config import Config
from db.core import ping_db
from worker.join import auto_join_worker
from db.category import get_running_categories
from worker.core import run_campaign
from util.state import set_engine_state

logging.basicConfig(level=logging.WARNING, format='%(asctime)s - %(levelname)s - %(message)s')

bot = Client(
    name="trezlo_bot",
    api_id=Config.API_ID,
    api_hash=Config.API_HASH,
    bot_token=Config.BOT_TOKEN,
    plugins=dict(root="ui"),
    parse_mode=ParseMode.HTML
)

async def start_services():
    print("========================================")
    print("INITIALIZING...")
    print("========================================")
    
    print("🔄 Connecting to Database...")
    db_status = await ping_db()
    if not db_status:
        print("❌ FATAL: Database connection failed. Check your DB_URI. Exiting.")
        return

    print("🔄 Starting Pyrogram Client...")
    await bot.start()
    me = await bot.get_me()
    print(f"✅ Bot Started Successfully: @{me.username}")
    print("✅ UI Handlers Loaded.")
    
    asyncio.create_task(auto_join_worker(bot))
    print("✅ Background Auto-Joiner Engine Activated!")
    
    print("🔄 Scanning database for active campaigns...")
    try:
        running_cats = await get_running_categories()
        if running_cats:
            print(f"🔥 Found {len(running_cats)} active campaigns. Igniting engines...")
            for cat in running_cats:
                cat_id = cat["category_id"]
                print(f"   -> [BOOT] Auto-Resuming Category: {cat_id}")
                
                task = asyncio.create_task(run_campaign(bot, cat_id))
                
                set_engine_state(cat_id, task)
                
            print("✅ All active campaigns auto-resumed successfully!")
        else:
            print("✅ No active campaigns found. Standing by.")
    except Exception as e:
        print(f"❌ [ERROR] Auto-resume failed: {e}")

    print("========================================")
    print("SYSTEM IS LIVE")
    print("========================================\n")
    
    await idle()
    
    print("\n🛑 Stopping Bot gracefully...")
    await bot.stop()
    print("✅ System offline.")

if __name__ == "__main__":
    try:
        loop = asyncio.get_event_loop()
        loop.run_until_complete(start_services())
    except KeyboardInterrupt:
        print("\n⚠️ Process interrupted by user.")
