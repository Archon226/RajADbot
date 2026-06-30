from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from util.state import set_state

# --- 1. UPLOAD PROMPT ---
@Client.on_callback_query(filters.regex(r"^auth_zip_(.+)$"))
async def prompt_bulk_upload(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    user_id = callback.from_user.id
    
    
    set_state(user_id, "UPLOAD_SESSIONS", callback.message.id, {"category_id": category_id})
    
    text = (
        f"<b>Bulk Upload Sessions</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        "Please send your <code>.txt</code> or <code>.zip</code> file containing session strings.\n"
        "<b>Format inside file:</b>\n<code>Phone_Number|Session_String</code> (one per line)\n\n"
        "<i>Send the document below, or type 'cancel' to abort.</i>"
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)
