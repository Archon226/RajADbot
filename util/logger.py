from pyrogram import Client
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, LinkPreviewOptions
from datetime import datetime
import pytz
from db.setting import get_settings

IST = pytz.timezone('Asia/Kolkata')

async def send_log(bot_client: Client, user_id: int, category_id: str, log_type: str, data: dict):
    settings = await get_settings(category_id)
    log_channel_id = settings.get("log_channel_id")
    
    current_time = datetime.now(IST).strftime("%I:%M %p IST")
    
    text = ""
    reply_markup = None
    target_chat = user_id 
    
    try:
        if log_type == "sent":
            target_chat = log_channel_id if log_channel_id else user_id
            text = (
                "<pre>[ MESSAGE DELIVERED ]</pre>\n"
                f"<b>Account:</b> <code>{data.get('phone')}</code>\n"
                f"<b>Group:</b> {data.get('group_name')}\n"
                f"<b>Chat ID:</b> <code>{data.get('chat_id')}</code>\n"
                f"<b>Time:</b> <code>{current_time}</code>\n"
                f"<b>Link:</b> {data.get('msg_link')}"
            )

        elif log_type == "join":
            target_chat = user_id
            text = (
                "<pre>[ GROUP JOINED ]</pre>\n"
                f"<b>Account:</b> <code>{data.get('phone')}</code>\n"
                f"<b>Category:</b> <code>{category_id}</code>\n"
                f"<b>Group:</b> {data.get('group_name')}\n"
                f"<b>Link:</b> {data.get('link')}\n"
                f"<b>Time:</b> <code>{current_time}</code>"
            )

        elif log_type == "frozen":
            target_chat = user_id
            phone = data.get('phone')
            reason = data.get('reason', 'Account banned or globally restricted by Telegram.')
            
            text = (
                "<pre>[ ACCOUNT FROZEN / RESTRICTED ]</pre>\n"
                f"<b>Session:</b> <code>{phone}</code>\n"
                f"<b>Category:</b> <code>{category_id}</code>\n\n"
                f"<b>Response/Reason:</b>\n"
                f"<code>{reason}</code>\n\n"
                "<b>Action:</b> Session frozen in database. Delete it to remove from loop."
            )
            
            reply_markup = InlineKeyboardMarkup([
                [InlineKeyboardButton("🗑 Remove Session", callback_data=f"auth_del_{category_id}_{phone}")]
            ])

        elif log_type == "floodwait":
            target_chat = log_channel_id if log_channel_id else user_id
            text = (
                "<pre>[ FLOODWAIT WARNING ]</pre>\n"
                f"<b>Account:</b> <code>{data.get('phone')}</code>\n"
                f"<b>Wait Time:</b> <code>{data.get('wait_time')} seconds</code>\n"
                f"<b>Time:</b> <code>{current_time}</code>\n"
                f"<b>Action:</b> Account sleeping independently."
            )
            
        elif log_type == "join_failed":
            target_chat = user_id
            text = (
                "<pre>[ JOIN FAILED / INVALID ]</pre>\n"
                f"<b>Account:</b> <code>{data.get('phone')}</code>\n"
                f"<b>Link:</b> {data.get('link')}\n"
                f"<b>Error:</b> <code>{data.get('error')}</code>\n"
                f"<b>Action:</b> Link marked as failed in Queue."
            )

        if text:
            await bot_client.send_message(
                chat_id=target_chat,
                text=text,
                reply_markup=reply_markup,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
            
    except Exception as e:
        print(f"[ERROR] Logger failed to send message: {e}")
