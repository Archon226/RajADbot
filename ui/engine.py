import asyncio
from pyrogram import Client, filters
from pyrogram.types import CallbackQuery
from worker.core import run_campaign
from util.state import set_engine_state, get_engine_state, stop_engine
from db.category import update_category_status  # <-- Naya import yahan laga diya

# --- THE CONCURRENCY BRAIN ---

@Client.on_callback_query(filters.regex(r"^start_engine_(.+)$"))
async def start_engine_handler(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    
    # 1. Check if engine is already running via central RAM state
    if get_engine_state(category_id):
        await callback.answer("[INFO] Engine is already running for this category.", show_alert=True)
        return
        
    # 2. Database mein status "running" set kar rahe hain (Naye helper function ke through)
    await update_category_status(category_id, "running")
    
    # 3. Asal worker loop ko independent background task start karna
    # [UPDATE]: 'client' pass kiya gaya hai taaki naya logger DM/Channels mein log bhej sake
    task = asyncio.create_task(run_campaign(client, category_id))
    
    # 4. Central memory mein task save karna taaki baad mein kill kar sakein
    set_engine_state(category_id, task)
    
    await callback.answer("[SUCCESS] Engine started successfully.", show_alert=False)
    
    # Status refresh karne ke liye panel reload kar rahe hain
    from ui.panel import open_category_panel
    await open_category_panel(client, callback)


@Client.on_callback_query(filters.regex(r"^stop_engine_(.+)$"))
async def stop_engine_handler(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    
    # 1. Central state manager ka use karke task ko safely kill karna
    is_stopped = stop_engine(category_id)
    
    # 2. Database mein status wapas "stopped" kar dena (Fail-safe)
    await update_category_status(category_id, "stopped")
    
    if is_stopped:
        await callback.answer("[SUCCESS] Engine stopped successfully.", show_alert=False)
    else:
        await callback.answer("[INFO] Engine is not currently running.", show_alert=False)
        
    # Status refresh karne ke liye panel reload
    from ui.panel import open_category_panel
    await open_category_panel(client, callback)
