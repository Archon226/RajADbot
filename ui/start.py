from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from db.user import register_user
from util.state import clear_state

@Client.on_message(filters.command("start") & filters.private)
async def start_command(client: Client, message: Message):
    user = message.from_user
    
    clear_state(user.id)
    
    try:
        await message.delete()
    except Exception:
        pass
        
    await register_user(
        user_id=user.id, 
        username=user.username, 
        first_name=user.first_name
    )
    
    text = (
        f"<b>Welcome, {user.first_name}.</b>\n\n"
        "This is the Advanced Automation System.\n"
        "Use the menu below to manage your categories, accounts, and campaigns.\n\n"
        "<b>System Status:</b> Active"
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Categories", callback_data="cat_main")],
        [InlineKeyboardButton("Close", callback_data="close_menu")]
    ])
    
    await message.reply_text(
        text=text,
        reply_markup=keyboard
    )

@Client.on_callback_query(filters.regex("^close_menu$"))
async def close_menu_handler(client: Client, callback: CallbackQuery):
    clear_state(callback.from_user.id)
    await callback.message.delete()
