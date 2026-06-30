from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from db.category import get_category, delete_entire_category
from util.state import set_state, get_engine_state

@Client.on_callback_query(filters.regex(r"^cat_open_(.+)$"))
async def open_category_panel(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    category = await get_category(category_id)
    
    if not category:
        await callback.answer("[ERROR] Category not found or deleted.", show_alert=True)
        return

    is_running = get_engine_state(category_id) is not None
    display_status = "RUNNING" if is_running else "STOPPED"

    text = (
        f"<b>Category Control Panel</b>\n\n"
        f"<b>Name:</b> {category['name']}\n"
        f"<b>Status:</b> {display_status}\n"
        f"<b>ID:</b> <code>{category_id}</code>\n\n"
        "Configure settings and manage accounts for this campaign below:"
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Manage Accounts", callback_data=f"auth_main_{category_id}"),
         InlineKeyboardButton("Manage Messages", callback_data=f"msg_main_{category_id}")],
        [InlineKeyboardButton("Manage Settings", callback_data=f"set_main_{category_id}"),
         InlineKeyboardButton("Join Groups", callback_data=f"links_main_{category_id}")],
        [InlineKeyboardButton("Start", callback_data=f"start_engine_{category_id}"),
         InlineKeyboardButton("Stop", callback_data=f"stop_engine_{category_id}")],
        [InlineKeyboardButton("Delete Category", callback_data=f"cat_del_{category_id}")],
        [InlineKeyboardButton("Back to Categories", callback_data="cat_main")]
    ])

    await callback.message.edit_text(text=text, reply_markup=keyboard)


@Client.on_callback_query(filters.regex(r"^cat_del_(.+)$"))
async def delete_category_handler(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    
    if get_engine_state(category_id):
        from util.state import stop_engine
        stop_engine(category_id)
    
    success = await delete_entire_category(category_id)
    
    if success:
        await callback.answer("[SUCCESS] Category & all data wiped completely!", show_alert=False)
    else:
        await callback.answer("[ERROR] Failed to delete category.", show_alert=True)
        
    from ui.category import category_dashboard
    callback.matches = None
    await category_dashboard(client, callback)


@Client.on_callback_query(filters.regex("^cat_create$"))
async def prompt_create_category(client: Client, callback: CallbackQuery):
    user_id = callback.from_user.id
    
    set_state(user_id, "CREATE_CATEGORY", callback.message.id)
    
    text = (
        "<b>Create New Category</b>\n\n"
        "Please enter a name for your new category (max 30 characters).\n\n"
        "<i>Send your input below, or type 'cancel' to abort.</i>"
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Cancel", callback_data="cat_main")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)
