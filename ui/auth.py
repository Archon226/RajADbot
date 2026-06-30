import math
from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from db.account import count_accounts, get_accounts, delete_account, delete_dead_accounts
from util.state import set_state

# --- 1. ACCOUNT MANAGEMENT DASHBOARD ---
@Client.on_callback_query(filters.regex(r"^auth_main_(.+)$"))
async def account_dashboard(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    stats = await count_accounts(category_id)
    
    text = (
        f"<b>Account Management</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        f"<b>Total Accounts:</b> {stats['total']}\n"
        f"<b>Active Accounts:</b> {stats['active']}\n"
        f"<b>Frozen/Dead:</b> {stats['frozen']}\n\n"
        "Choose an option below to add new sessions or manage existing accounts."
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Login via Phone (OTP)", callback_data=f"auth_login_{category_id}")],
        [InlineKeyboardButton("Add Session String", callback_data=f"auth_string_{category_id}"),
         InlineKeyboardButton("Upload .zip", callback_data=f"auth_zip_{category_id}")],
        [InlineKeyboardButton("View Accounts", callback_data=f"auth_view_{category_id}_1"), 
         InlineKeyboardButton("Clean Dead", callback_data=f"auth_clean_{category_id}")],
        [InlineKeyboardButton("Back to Panel", callback_data=f"cat_open_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)


# --- 2. TRIGGER PHONE LOGIN (OTP Flow) ---
@Client.on_callback_query(filters.regex(r"^auth_login_(.+)$"))
async def prompt_phone_login(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    user_id = callback.from_user.id
    
    set_state(user_id, "WAITING_PHONE", callback.message.id, {"category_id": category_id})
    
    text = (
        f"<b>Login via Phone Number</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        "Please send the Telegram account phone number in international format.\n"
        "Example: <code>+919876543210</code>\n\n"
        "<i>Send your input below, or type 'cancel' to abort.</i>"
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)


# --- 3. TRIGGER ADD SESSION STRING ---
@Client.on_callback_query(filters.regex(r"^auth_string_(.+)$"))
async def prompt_session_string(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    user_id = callback.from_user.id
    
    set_state(user_id, "ADD_SESSION", callback.message.id, {"category_id": category_id})
    
    text = (
        f"<b>Add Session String</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        "Please send your Pyrogram Session String in the format:\n"
        "<code>Phone_Number|Session_String</code>\n\n"
        "<i>Send your input below, or type 'cancel' to abort.</i>"
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)


# --- 4. TRIGGER ZIP UPLOAD ---
@Client.on_callback_query(filters.regex(r"^auth_zip_(.+)$"))
async def prompt_bulk_upload(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    user_id = callback.from_user.id
    
    set_state(user_id, "UPLOAD_SESSIONS", callback.message.id, {"category_id": category_id})
    
    text = (
        f"<b>Bulk Upload Sessions</b>\n\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
        "Please send your <code>.txt</code> or <code>.zip</code> file containing session strings, or Pyrogram <code>.session</code> SQLite files.\n"
        "<b>Format inside .txt file:</b>\n<code>Phone_Number|Session_String</code> (one per line)\n\n"
        "<i>Send the document below, or type 'cancel' to abort.</i>"
    )
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]
    ])
    
    await callback.message.edit_text(text=text, reply_markup=keyboard)


# --- 5. VIEW ACCOUNTS PAGINATOR ---
@Client.on_callback_query(filters.regex(r"^auth_view_([^_]+)_(\d+)$"))
async def view_accounts_paginator(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    page = int(callback.matches[0].group(2))
    
    accounts = await get_accounts(category_id)
    total_accounts = len(accounts)
    
    if total_accounts == 0:
        await callback.answer("[INFO] No accounts found in this category.", show_alert=True)
        return
        
    ITEMS_PER_PAGE = 5
    total_pages = math.ceil(total_accounts / ITEMS_PER_PAGE)
    
    if page > total_pages: page = total_pages
    if page < 1: page = 1
        
    start_idx = (page - 1) * ITEMS_PER_PAGE
    end_idx = start_idx + ITEMS_PER_PAGE
    paginated_accs = accounts[start_idx:end_idx]
    
    text = (
        f"<b>View Accounts (Page {page}/{total_pages})</b>\n"
        f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
    )
    
    buttons = []
    
    for idx, acc in enumerate(paginated_accs, start=start_idx + 1):
        phone = acc['phone_number']
        status = acc['status'].upper()
        
        text += f"{idx}. <code>{phone}</code> - [{status}]\n"
        
        buttons.append([InlineKeyboardButton(f"Delete {phone}", callback_data=f"auth_del_{category_id}_{phone}")])
        
    nav_buttons = []
    if page > 1:
        nav_buttons.append(InlineKeyboardButton("< Prev", callback_data=f"auth_view_{category_id}_{page - 1}"))
    if total_pages > 1:
        nav_buttons.append(InlineKeyboardButton(f"{page}/{total_pages}", callback_data="ignore_click"))
    if page < total_pages:
        nav_buttons.append(InlineKeyboardButton("Next >", callback_data=f"auth_view_{category_id}_{page + 1}"))
        
    if nav_buttons:
        buttons.append(nav_buttons)
        
    buttons.append([InlineKeyboardButton("Back to Account Manager", callback_data=f"auth_main_{category_id}")])
    
    await callback.message.edit_text(text=text, reply_markup=InlineKeyboardMarkup(buttons))


# --- 6. DELETE SPECIFIC ACCOUNT ---
@Client.on_callback_query(filters.regex(r"^auth_del_([^_]+)_(.+)$"))
async def delete_specific_account_handler(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    phone_number = callback.matches[0].group(2)
    
    success = await delete_account(phone_number, category_id)
    
    if success:
        await callback.answer(f"[SUCCESS] {phone_number} deleted.", show_alert=False)
    else:
        await callback.answer(f"[ERROR] Failed to delete {phone_number}.", show_alert=False)
        
    callback.matches[0] = type('obj', (object,), {'group': lambda self, x: category_id if x == 1 else "1"})()
    await view_accounts_paginator(client, callback)


# --- 7. CLEAN DEAD ACCOUNTS (BULK DELETE) ---
@Client.on_callback_query(filters.regex(r"^auth_clean_(.+)$"))
async def clean_dead_accounts_handler(client: Client, callback: CallbackQuery):
    category_id = callback.matches[0].group(1)
    
    deleted_count = await delete_dead_accounts(category_id)
    
    if deleted_count > 0:
        await callback.answer(f"[SUCCESS] Removed {deleted_count} dead/frozen accounts.", show_alert=True)
    else:
        await callback.answer("[INFO] No dead accounts found to clean.", show_alert=True)
        
    await account_dashboard(client, callback)
