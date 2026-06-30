from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from db.setting import get_settings, toggle_fsub, update_engine_modes
from db.join import get_queue_stats
from util.state import set_state

# --- 1. SETTINGS & TIMERS DASHBOARD ---
@Client.on_callback_query(filters.regex(r"^set_main_(.+)$"))
async def settings_dashboard(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    settings = await get_settings(category_id)
    
    fsub_status = "ON" if settings.get("inline_join", True) else "OFF"
    msg_type = settings.get("msg_type", "random").upper()
    join_type = settings.get("join_type", "all").upper()
    log_channel = settings.get("log_channel_id")
    display_log_channel = f"<code>{log_channel}</code>" if log_channel else "DM (Default)"
    
    text = (
        f"<b>Advanced Settings & Timers</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        f"<b>GC to GC Delay:</b> {settings.get('gc_to_gc', 30)} seconds\n"
        f"<b>Rest After Loop:</b> {settings.get('rest_after_loop', 300)} seconds\n"
        f"<b>Inline Join (Fsub):</b> {fsub_status}\n"
        f"<b>Message Mode:</b> {msg_type}\n"
        f"<b>Join Logic:</b> {join_type}\n"
        f"<b>Log Channel:</b> {display_log_channel}\n\n"
        "Use the buttons below to adjust your automation engine configuration."
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Edit Timers", callback_data=f"set_edit_{category_id}")],
        [InlineKeyboardButton("Set Log Channel", callback_data=f"set_log_{category_id}")],
        [InlineKeyboardButton(f"Toggle Fsub (Currently {fsub_status})", callback_data=f"set_fsub_{category_id}")],
        [InlineKeyboardButton(f"Msg Mode: {msg_type}", callback_data=f"set_msg_{category_id}"),
         InlineKeyboardButton(f"Join Logic: {join_type}", callback_data=f"set_join_{category_id}")],
        [InlineKeyboardButton("Back to Panel", callback_data=f"cat_open_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)


# --- 2. TOGGLE FSUB STATUS ---
@Client.on_callback_query(filters.regex(r"^set_fsub_(.+)$"))
async def toggle_fsub_handler(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    settings = await get_settings(category_id)
    
    new_status = not settings.get("inline_join", True)
    await toggle_fsub(category_id, new_status)
    
    await settings_dashboard(client, callback)


# --- 3. TOGGLE MESSAGE TYPE (Random <-> Sequential) ---
@Client.on_callback_query(filters.regex(r"^set_msg_(.+)$"))
async def toggle_msg_type_handler(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    settings = await get_settings(category_id)
    
    current_type = settings.get("msg_type", "random")
    new_type = "sequential" if current_type == "random" else "random"
    
    await update_engine_modes(category_id, msg_type=new_type)
    await settings_dashboard(client, callback)


# --- 4. TOGGLE JOIN LOGIC (All <-> Distributed) ---
@Client.on_callback_query(filters.regex(r"^set_join_(.+)$"))
async def toggle_join_type_handler(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    settings = await get_settings(category_id)
    
    current_type = settings.get("join_type", "all")
    new_type = "distributed" if current_type == "all" else "all"
    
    await update_engine_modes(category_id, join_type=new_type)
    await settings_dashboard(client, callback)


# --- 5. EDIT TIMERS (Trigger Prompt in Same Message) ---
@Client.on_callback_query(filters.regex(r"^set_edit_(.+)$"))
async def prompt_edit_timers(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    user_id = callback.from_user.id
    
    set_state(user_id, "EDIT_TIMERS", callback.message.id, {"category_id": category_id})
    
    text = (
        f"<b>Edit Timers</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        "Enter new timers in the format:\n"
        "<code>GC_Delay | Rest_Delay</code>\n"
        "Example: <code>30 | 300</code>\n\n"
        "<i>Send your input below, or type 'cancel' to abort.</i>"
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Cancel", callback_data=f"set_main_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)


# --- 6. AUTO-JOIN QUEUE DASHBOARD ---
@Client.on_callback_query(filters.regex(r"^links_main_(.+)$"))
async def links_dashboard(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    
    # Fetch live stats from the join queue database
    stats = await get_queue_stats(category_id)
    
    text = (
        f"<b>Auto-Join Queue Management</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        f"<b>Total Links:</b> {stats['total']}\n"
        f"<b>Successfully Joined:</b> {stats['joined']}\n"
        f"<b>Pending in Queue:</b> {stats['pending']}\n"
        f"<b>Frozen (Floodwait):</b> {stats['frozen']}\n"
        f"<b>Failed/Invalid:</b> {stats['failed']}\n\n"
        "Add new links to the persistent queue. The background worker will automatically distribute and join them."
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Add Links to Queue", callback_data=f"links_edit_{category_id}")],
        [InlineKeyboardButton("Back to Panel", callback_data=f"cat_open_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)


# --- 7. ADD LINKS TO QUEUE (Trigger Prompt) ---
@Client.on_callback_query(filters.regex(r"^links_edit_(.+)$"))
async def prompt_edit_links(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    user_id = callback.from_user.id
    
    set_state(user_id, "EDIT_LINKS", callback.message.id, {"category_id": category_id})
    
    text = (
        f"<b>Add Links to Auto-Join Queue</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        "Send all target links separated by a space, comma, or new line.\n"
        "<i>Note: These links will be appended to the queue based on your Join Logic settings.</i>\n\n"
        "<i>Send your input below, or type 'cancel' to abort.</i>"
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Cancel", callback_data=f"links_main_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)


# --- 8. SET LOG CHANNEL (Trigger Prompt) ---
@Client.on_callback_query(filters.regex(r"^set_log_(.+)$"))
async def prompt_set_log_channel(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    user_id = callback.from_user.id
    
    set_state(user_id, "SET_LOG_CHANNEL", callback.message.id, {"category_id": category_id})
    
    text = (
        f"<b>Set Log Channel</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        "Please make sure the bot is an <b>Admin</b> in your target channel.\n"
        "Send the Channel ID (e.g., <code>-100123456789</code>) below.\n\n"
        "<i>To remove the log channel and use DM logs, type 'none' or 'remove'.</i>\n\n"
        "<i>Send your input below, or type 'cancel' to abort.</i>"
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Cancel", callback_data=f"set_main_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)
