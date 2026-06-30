import math
from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from db.category import get_categories

@Client.on_callback_query(filters.regex(r"^cat_main(?:_(\d+))?$"))
async def category_dashboard(client: Client, callback: CallbackQuery):
    user_id = callback.from_user.id
    
    page = 1
    if callback.matches and callback.matches[0].group(1):
        page = int(callback.matches[0].group(1))
        
    categories = await get_categories(user_id)
    total_categories = len(categories) if categories else 0
    
    text = (
        "<b>Categories Dashboard</b>\n\n"
        "Here you can manage your isolated campaigns. Select an existing category to configure its settings, or create a new one."
    )
    
    buttons = []
    
    if total_categories > 0:
        ITEMS_PER_PAGE = 5
        total_pages = math.ceil(total_categories / ITEMS_PER_PAGE)
        
        if page > total_pages: page = total_pages
        if page < 1: page = 1
        
        start_idx = (page - 1) * ITEMS_PER_PAGE
        end_idx = start_idx + ITEMS_PER_PAGE
        paginated_cats = categories[start_idx:end_idx]
        
        for cat in paginated_cats:
            buttons.append([
                InlineKeyboardButton(
                    text=f"{cat['name']} [{cat['status'].upper()}]", 
                    callback_data=f"cat_open_{cat['category_id']}"
                )
            ])
            
        nav_buttons = []
        if page > 1:
            nav_buttons.append(InlineKeyboardButton("< Prev", callback_data=f"cat_main_{page - 1}"))
            
        if total_pages > 1:
            nav_buttons.append(InlineKeyboardButton(f"Page {page}/{total_pages}", callback_data="ignore_click"))
            
        if page < total_pages:
            nav_buttons.append(InlineKeyboardButton("Next >", callback_data=f"cat_main_{page + 1}"))
            
        if nav_buttons:
            buttons.append(nav_buttons)
            
    else:
        text += "\n\n<i>[INFO] You have not created any categories yet.</i>"

    buttons.append([InlineKeyboardButton("Create Category", callback_data="cat_create")])
    buttons.append([InlineKeyboardButton("Close", callback_data="close_menu")])
    
    await callback.message.edit_text(
        text=text,
        reply_markup=InlineKeyboardMarkup(buttons)
    )

@Client.on_callback_query(filters.regex("^ignore_click$"))
async def ignore_click_handler(client: Client, callback: CallbackQuery):
    await callback.answer()
