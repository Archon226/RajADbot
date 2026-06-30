import os
from pyrogram import Client, filters
from pyrogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton
from pyrogram.errors import SessionPasswordNeeded, PhoneCodeInvalid, PasswordHashInvalid


from util.state import get_state, clear_state, update_state
from util.zip import process_upload_file, validate_and_convert_string
from db.account import add_account, count_accounts
from db.setting import add_ad_message, get_settings, update_timers, update_target_links, set_log_channel
from db.category import create_category, get_categories
from config import Config

@Client.on_message((filters.text | filters.document) & filters.private & ~filters.command(["start", "help"]))
async def universal_input_catcher(client: Client, message: Message):
    user_id = message.from_user.id
    state_info = get_state(user_id)
    
    
    if not state_info:
        message.continue_propagation()
        return
        
    step = state_info["step"]
    msg_id = state_info["msg_id"]
    data = state_info["data"]
    
    
    try:
        await message.delete()
    except Exception:
        pass
    
    
    if message.text and message.text.lower() in ["cancel", "/cancel", "exit"]:
        if "temp_client" in data:
            try:
                await data["temp_client"].disconnect()
            except Exception:
                pass
                
        clear_state(user_id)
        
        await client.edit_message_text(
            chat_id=user_id,
            message_id=msg_id,
            text="<b>[CANCELLED] Operation Aborted.</b>\n\nUse /start to open the main menu again."
        )
        return

    # ====================================================
    # A. ADD SESSION STRING LOGIC 
    # ====================================================
    if step == "ADD_SESSION":
        category_id = data.get("category_id")
        raw_string = message.text.strip()
        
        
        await client.edit_message_text(
            chat_id=user_id,
            message_id=msg_id,
            text="<b>[PROCESSING]</b> Checking session, extracting phone number, and converting format if needed... Please wait ⏳"
        )
        
        try:
            
            phone, session_str = await validate_and_convert_string(raw_string)
            
            if not phone or not session_str:
                raise ValueError("Invalid, Dead, or Corrupted Session String.")
                
            
            success = await add_account(user_id, category_id, phone, session_str)
            
            clear_state(user_id)
            stats = await count_accounts(category_id)
            
            text = (
                f"<b>Account Management</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"<b>Total Accounts:</b> {stats['total']}\n"
                f"<b>Active Accounts:</b> {stats['active']}\n"
                f"<b>Frozen/Dead:</b> {stats['frozen']}\n\n"
            )
            
            if success:
                text += f"<b>System Notification:</b> [SUCCESS] Session added for <code>{phone}</code>!\nChoose an option below."
            else:
                text += f"<b>System Notification:</b> [WARNING] Failed. Number <code>{phone}</code> might already exist.\nChoose an option below."
                
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Login via Phone (OTP)", callback_data=f"auth_login_{category_id}")],
                [InlineKeyboardButton("Add Session String", callback_data=f"auth_string_{category_id}"),
                 InlineKeyboardButton("Upload .zip", callback_data=f"auth_zip_{category_id}")],
                [InlineKeyboardButton("View Accounts", callback_data=f"auth_view_{category_id}_1"),
                 InlineKeyboardButton("Clean Dead", callback_data=f"auth_clean_{category_id}")],
                [InlineKeyboardButton("Back to Panel", callback_data=f"cat_open_{category_id}")]
            ])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=keyboard)
            
        except Exception as e:
            error_text = (
                f"<b>Add Session String</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"[ERROR] Failed to validate session: {e}\n\n"
                "<i>Ensure the string is correct and the account is alive. Try again, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)

    # ====================================================
    # B. ADD AD MESSAGE LOGIC
    # ====================================================
    elif step == "ADD_MESSAGE":
        category_id = data.get("category_id")
        try:
            ad_text = message.text.strip()
            await add_ad_message(category_id, ad_text)
            clear_state(user_id)
            
            settings = await get_settings(category_id)
            ad_messages = settings.get("ad_messages", [])
            total_messages = len(ad_messages)
            
            text = (
                f"<b>Message Management</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n"
                f"<b>Total Ad Messages:</b> {total_messages}\n\n"
            )
            if total_messages > 0:
                preview = ad_messages[-1][:50] + "..." if len(ad_messages[-1]) > 50 else ad_messages[-1]
                text += f"<b>Preview (Newly Added):</b> <i>{preview}</i>\n\n"
                
            text += "<b>System Notification:</b> [SUCCESS] Message added successfully!\nChoose an option below."
            
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Add New Message", callback_data=f"msg_add_{category_id}")],
                [InlineKeyboardButton("Clear All Messages", callback_data=f"msg_clear_{category_id}")],
                [InlineKeyboardButton("Back to Panel", callback_data=f"cat_open_{category_id}")]
            ])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=keyboard)
            
        except Exception:
            error_text = (
                f"<b>Add New Ad Message</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"[ERROR] Failed to add message. Please try again.\n\n"
                "<i>Send your input below, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"msg_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)

    # ====================================================
    # C. CREATE CATEGORY LOGIC
    # ====================================================
    elif step == "CREATE_CATEGORY":
        try:
            cat_name = message.text.strip()[:30]
            await create_category(user_id, cat_name)
            clear_state(user_id)
            
            categories = await get_categories(user_id)
            text = (
                "<b>Categories Dashboard</b>\n\n"
                "Here you can manage your isolated campaigns. Select an existing category to configure its settings, or create a new one.\n\n"
                "<b>System Notification:</b> [SUCCESS] Category Created Successfully!"
            )
            
            buttons = []
            if categories:
                for cat in categories:
                    buttons.append([
                        InlineKeyboardButton(
                            text=f"{cat['name']} [{cat['status'].upper()}]", 
                            callback_data=f"cat_open_{cat['category_id']}"
                        )
                    ])

            buttons.append([InlineKeyboardButton("Create Category", callback_data="cat_create")])
            buttons.append([InlineKeyboardButton("Close", callback_data="close_menu")])
            
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=InlineKeyboardMarkup(buttons))
            
        except Exception:
            error_text = (
                "<b>Create New Category</b>\n\n"
                "[ERROR] Failed to create category. Please try again.\n\n"
                "<i>Send your input below, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="cat_main")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)

    # ====================================================
    # D. EDIT TIMERS LOGIC
    # ====================================================
    elif step == "EDIT_TIMERS":
        category_id = data.get("category_id")
        try:
            inputs = message.text.split("|")
            gc_delay = int(inputs[0].strip())
            rest_delay = int(inputs[1].strip())
            
            await update_timers(category_id, gc_delay, rest_delay)
            clear_state(user_id)
            
            settings = await get_settings(category_id)
            fsub_status = "ON" if settings.get("inline_join", True) else "OFF"
            
            text = (
                f"<b>Timer & Fsub Settings</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"<b>GC to GC Delay:</b> {settings.get('gc_to_gc', 30)} seconds\n"
                f"<b>Rest After Loop:</b> {settings.get('rest_after_loop', 300)} seconds\n"
                f"<b>Inline Join (Fsub):</b> {fsub_status}\n\n"
                "<b>System Notification:</b> [SUCCESS] Timers updated successfully!\n"
                "Use the buttons below to adjust your automation speeds."
            )
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Edit Timers", callback_data=f"set_edit_{category_id}")],
                [InlineKeyboardButton(f"Toggle Fsub (Currently {fsub_status})", callback_data=f"set_fsub_{category_id}")],
                [InlineKeyboardButton("Back to Panel", callback_data=f"cat_open_{category_id}")]
            ])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=keyboard)
            
        except Exception:
            error_text = (
                f"<b>Edit Timers</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                "[ERROR] Invalid format! Please use:\n"
                "<code>GC_Delay | Rest_Delay</code> (e.g., <code>30 | 300</code>)\n\n"
                "<i>Try again, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"set_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)

    # ====================================================
    # E. EDIT TARGET LINKS LOGIC
    # ====================================================
    elif step == "EDIT_LINKS":
        category_id = data.get("category_id")
        try:
            raw_text = message.text.replace(",", " ").replace("\n", " ")
            raw_links = [link.strip() for link in raw_text.split(" ") if link.strip()]
            
            
            links_list = []
            for link in raw_links:
                if link.startswith("@"):
                    links_list.append(link[1:]) 
                elif link.startswith("https://t.me/+"):
                    links_list.append(link.replace("https://t.me/+", "https://t.me/joinchat/"))
                elif link.startswith("t.me/+"):
                    links_list.append(link.replace("t.me/+", "https://t.me/joinchat/"))
                elif link.startswith("https://t.me/") and "joinchat" not in link:
                    links_list.append(link.replace("https://t.me/", "")) 
                elif link.startswith("t.me/") and "joinchat" not in link:
                    links_list.append(link.replace("t.me/", "")) 
                else:
                    links_list.append(link) # Default fallback for valid joinchat links
            # ---------------------------------
            
            settings = await get_settings(category_id)
            join_type = settings.get("join_type", "all")
            
            from db.join import add_to_join_queue, get_queue_stats
            
            
            success = await add_to_join_queue(user_id, category_id, links_list, join_type)
            clear_state(user_id)
            
            stats = await get_queue_stats(category_id)
            
            text = (
                f"<b>Auto-Join Queue Management</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"<b>Total Links:</b> {stats['total']}\n"
                f"<b>Successfully Joined:</b> {stats['joined']}\n"
                f"<b>Pending in Queue:</b> {stats['pending']}\n\n"
            )
            
            if success:
                text += f"<b>System Notification:</b> [SUCCESS] Added {len(links_list)} links to queue!\n"
            else:
                text += "<b>System Notification:</b> [ERROR] Failed. (Ensure you have ACTIVE accounts in this category first!).\n"
                
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Add More Links", callback_data=f"links_edit_{category_id}")],
                [InlineKeyboardButton("Back to Panel", callback_data=f"cat_open_{category_id}")]
            ])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=keyboard)
            
        except Exception as e:
            error_text = (
                f"<b>Add Links to Queue</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"[ERROR] Failed to save links: {e}\n\n"
                "<i>Send your input below, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"links_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)

    # ====================================================
    # F. BULK FILE UPLOAD LOGIC 
    # ====================================================
    elif step == "UPLOAD_SESSIONS":
        category_id = data.get("category_id")
        
        if not message.document:
            error_text = (
                f"<b>Bulk Upload Sessions</b>\n\n"
                f"[ERROR] Invalid Input! Please upload a <code>.txt</code> or <code>.zip</code> file.\n\n"
                "<i>Send the document below, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)
            return

        file_name = message.document.file_name
        if not (file_name.endswith(".txt") or file_name.endswith(".zip")):
            error_text = (
                f"<b>Bulk Upload Sessions</b>\n\n"
                f"[ERROR] Invalid File Type! Only <code>.txt</code> or <code>.zip</code> are allowed.\n\n"
                "<i>Send a valid document below, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)
            return

        await client.edit_message_text(
            chat_id=user_id,
            message_id=msg_id,
            text=f"<b>Bulk Upload Sessions</b>\n\n<i>[PROCESSING] Downloading and processing {file_name}... Please wait.</i>"
        )
        
        file_path = None
        try:
            file_path = await message.download()
            
            
            added_count, failed_count = await process_upload_file(user_id, category_id, file_path)
                            
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
                
            clear_state(user_id)
            
            text = (
                f"<b>[SUCCESS] Bulk Upload Complete!</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n"
                f"<b>Successfully Added:</b> {added_count}\n"
                f"<b>Failed/Duplicates:</b> {failed_count}\n"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Back to Account Manager", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=keyboard)
            
        except Exception as e:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
            error_text = (
                f"<b>Bulk Upload Sessions</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"[ERROR] Processing file: {e}\n\n"
                "<i>Send a valid document below, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)

    # ====================================================
    # G. LIVE OTP LOGIN 
    # ====================================================
    elif step == "WAITING_PHONE":
        category_id = data.get("category_id")
        phone_number = message.text.strip()
        
        await client.edit_message_text(
            chat_id=user_id, message_id=msg_id,
            text=f"<b>Login via Phone</b>\n\n[PROCESSING] Requesting OTP for <code>{phone_number}</code>..."
        )
        
        try:
            temp_client = Client(name=f"temp_{user_id}", api_id=Config.API_ID, api_hash=Config.API_HASH, in_memory=True)
            await temp_client.connect()
            sent_code = await temp_client.send_code(phone_number)
            
            update_state(user_id, step="WAITING_CODE", new_data={
                "phone": phone_number,
                "phone_code_hash": sent_code.phone_code_hash,
                "temp_client": temp_client
            })
            
            text = (
                f"<b>Enter OTP Code</b>\n\n"
                f"An OTP was sent to Telegram for <code>{phone_number}</code>.\n"
                "Please enter the code below.\n\n"
                "<i>Send your input, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=keyboard)
            
        except Exception as e:
            if 'temp_client' in locals():
                try: await temp_client.disconnect() 
                except: pass
            error_text = (
                f"<b>Login via Phone</b>\n\n"
                f"[ERROR] Failed to send code: {e}\n\n"
                "<i>Try again, or type 'cancel'.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)

    # ====================================================
    # H. LIVE OTP LOGIN - STEP 2 (WAITING FOR CODE)
    # ====================================================
    elif step == "WAITING_CODE":
        category_id = data.get("category_id")
        code = message.text.strip()
        temp_client = data.get("temp_client")
        phone = data.get("phone")
        phone_code_hash = data.get("phone_code_hash")
        
        try:
            await temp_client.sign_in(phone, phone_code_hash, code)
            
            # If successful (No 2FA), export and save
            session_string = await temp_client.export_session_string()
            await add_account(user_id, category_id, phone, session_string)
            await temp_client.disconnect()
            clear_state(user_id)
            
            stats = await count_accounts(category_id)
            text = (
                f"<b>Account Management</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"<b>Total Accounts:</b> {stats['total']}\n"
                f"<b>System Notification:</b> [SUCCESS] Phone login successful!\n"
            )
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Back to Panel", callback_data=f"cat_open_{category_id}")],
                [InlineKeyboardButton("Manage More Accounts", callback_data=f"auth_main_{category_id}")]
            ])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=keyboard)
            
        except SessionPasswordNeeded:
            update_state(user_id, step="WAITING_2FA")
            text = (
                f"<b>Two-Step Verification Required</b>\n\n"
                f"Account <code>{phone}</code> is protected by a 2FA password.\n"
                "Please enter it below.\n\n"
                "<i>Send your password, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=keyboard)
            
        except PhoneCodeInvalid:
            error_text = (
                f"<b>Enter OTP Code</b>\n\n"
                f"[ERROR] The code you entered is invalid. Try again.\n\n"
                "<i>Send your code, or type 'cancel'.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)
            
        except Exception as e:
            error_text = f"<b>Enter OTP Code</b>\n\n[ERROR] An error occurred: {e}\n\n<i>Try again, or type 'cancel'.</i>"
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)



    # ====================================================
    # J. SET LOG CHANNEL LOGIC
    # ====================================================
    elif step == "SET_LOG_CHANNEL":
        category_id = data.get("category_id")
        user_input = message.text.strip()
        
        try:
            
            if user_input.lower() in ["none", "remove", "0", "false"]:
                await set_log_channel(category_id, None)
                result_text = "[SUCCESS] Log channel removed! All logs will now go to your DM."
            
            
            else:
                channel_id = int(user_input)
                
                # Check if bot can access the channel and is an admin
                chat_member = await client.get_chat_member(channel_id, "me")
                if str(chat_member.status) not in ["ChatMemberStatus.ADMINISTRATOR", "ChatMemberStatus.OWNER"]:
                    raise ValueError("Bot is not an admin.")
                
                await set_log_channel(category_id, channel_id)
                result_text = f"[SUCCESS] Log channel set to <code>{channel_id}</code> successfully!"
            
            clear_state(user_id)
            
            text = (
                f"<b>Log Channel Setup</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"<b>System Notification:</b> {result_text}\n\n"
                "Click below to return to the Settings Panel."
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Back to Settings", callback_data=f"set_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=keyboard)
            
        except ValueError:
            error_text = (
                f"<b>Set Log Channel</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"[ERROR] Invalid ID format or Bot is NOT an Admin in that channel.\n"
                "Please add the bot to the channel as an Admin first!\n\n"
                "<i>Send a valid Channel ID (e.g., -100...), or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"set_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)
            
        except Exception as e:
            error_text = (
                f"<b>Set Log Channel</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"[ERROR] Telegram Error: <code>{e}</code>\n"
                "Ensure the ID is correct and the Bot is an Admin.\n\n"
                "<i>Send a valid Channel ID, or type 'cancel' to abort.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"set_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)

    
    # ====================================================
    # I. LIVE OTP LOGIN - STEP 3 (WAITING FOR 2FA)
    # ====================================================
    elif step == "WAITING_2FA":
        category_id = data.get("category_id")
        password = message.text.strip()
        temp_client = data.get("temp_client")
        phone = data.get("phone")
        
        try:
            await temp_client.check_password(password)
            
            session_string = await temp_client.export_session_string()
            await add_account(user_id, category_id, phone, session_string)
            await temp_client.disconnect()
            clear_state(user_id)
            
            stats = await count_accounts(category_id)
            text = (
                f"<b>Account Management</b>\n\n"
                f"<b>Category ID:</b> <code>{category_id}</code>\n\n"
                f"<b>Total Accounts:</b> {stats['total']}\n"
                f"<b>System Notification:</b> [SUCCESS] 2FA Verified and Login successful!\n"
            )
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Back to Panel", callback_data=f"cat_open_{category_id}")],
                [InlineKeyboardButton("Manage More Accounts", callback_data=f"auth_main_{category_id}")]
            ])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=text, reply_markup=keyboard)
            
        except PasswordHashInvalid:
            error_text = (
                f"<b>Two-Step Verification</b>\n\n"
                f"[ERROR] Invalid password. Please try again.\n\n"
                "<i>Send your password, or type 'cancel'.</i>"
            )
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)
            
        except Exception as e:
            error_text = f"<b>Two-Step Verification</b>\n\n[ERROR] An error occurred: {e}\n\n<i>Try again, or type 'cancel'.</i>"
            keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data=f"auth_main_{category_id}")]])
            await client.edit_message_text(chat_id=user_id, message_id=msg_id, text=error_text, reply_markup=keyboard)


