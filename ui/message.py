import math
from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from db.setting import get_settings, clear_ad_messages, delete_ad_message
from util.state import set_state

@Client.on_callback_query(filters.regex(r"^msg_main_(.+)$"))
async def message_dashboard(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    
    settings = await get_settings(category_id)
    ad_messages = settings.get("ad_messages", [])
    total_messages = len(ad_messages)
    
    text = (
        f"<b>Message Management</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n"
        f"<b>Total Ad Messages:</b> {total_messages}\n\n"
    )
    
    if total_messages > 0:
        preview = ad_messages[0][:50] + "..." if len(ad_messages[0]) > 50 else ad_messages[0]
        text += f"<b>Preview (Msg 1):</b> <i>{preview}</i>\n\n"
    
    text += "Add new messages, view existing ones, or clear the pool."

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Add New Message", callback_data=f"msg_add_{category_id}"),
         InlineKeyboardButton("View Messages", callback_data=f"msg_view_{category_id}_1")],
        [InlineKeyboardButton("Clear All Messages", callback_data=f"msg_clear_{category_id}")],
        [InlineKeyboardButton("Back to Panel", callback_data=f"cat_open_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)


@Client.on_callback_query(filters.regex(r"^msg_add_(.+)$"))
async def prompt_add_message(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    user_id = callback.from_user.id
    
    set_state(user_id, "ADD_MESSAGE", callback.message.id, {"category_id": category_id})
    
    text = (
        f"<b>Add New Ad Message</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        "Please send your new Ad Message below.\n"
        "<i>You can use Telegram text formatting (HTML, bold, links).</i>\n\n"
        "<i>Send your input below, or type 'cancel' to abort.</i>"
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Cancel", callback_data=f"msg_main_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)


@Client.on_callback_query(filters.regex(r"^msg_view_(.+)_(\d+)$"))
async def view_messages_paginator(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    page = int(callback.matches[0].group(2))
    
    settings = await get_settings(category_id)
    ad_messages = settings.get("ad_messages", [])
    total_messages = len(ad_messages)
    
    if total_messages == 0:
        await callback.answer("[INFO] No messages found.", show_alert=True)
        return
        
    if page > total_messages: page = total_messages
    if page < 1: page = 1
        
    idx = page - 1
    current_msg = ad_messages[idx]
    
    text = (
        f"<b>View Ad Messages</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n"
        f"<b>Message {page} of {total_messages}:</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"{current_msg}\n"
        "━━━━━━━━━━━━━━━━━━━━"
    )
    
    buttons = []
    
    buttons.append([InlineKeyboardButton("Delete This Message", callback_data=f"msg_del_{category_id}_{idx}")])
    
    nav_buttons = []
    if page > 1:
        nav_buttons.append(InlineKeyboardButton("< Prev", callback_data=f"msg_view_{category_id}_{page - 1}"))
    if total_messages > 1:
        nav_buttons.append(InlineKeyboardButton(f"{page}/{total_messages}", callback_data="ignore_click"))
    if page < total_messages:
        nav_buttons.append(InlineKeyboardButton("Next >", callback_data=f"msg_view_{category_id}_{page + 1}"))
        
    if nav_buttons:
        buttons.append(nav_buttons)
        
    buttons.append([InlineKeyboardButton("Back to Messages", callback_data=f"msg_main_{category_id}")])
    
    await callback.message.edit_text(text=text, reply_markup=InlineKeyboardMarkup(buttons))


@Client.on_callback_query(filters.regex(r"^msg_del_(.+)_(\d+)$"))
async def delete_specific_message_handler(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    idx = int(callback.matches[0].group(2))
    
    await delete_ad_message(category_id, idx)
    await callback.answer("[SUCCESS] Message deleted.", show_alert=False)
    
    callback.matches[0] = type('obj', (object,), {'group': lambda self, x: category_id})()
    await message_dashboard(client, callback)


@Client.on_callback_query(filters.regex(r"^msg_clear_(.+)$"))
async def clear_messages_handler(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    
    await clear_ad_messages(category_id)
    await callback.answer("[SUCCESS] All messages cleared successfully.", show_alert=True)
    await message_dashboard(client, callback)
