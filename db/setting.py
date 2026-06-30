from db.core import settings_col

async def init_settings(category_id: str):
    existing = await settings_col.find_one({"category_id": category_id})
    if not existing:
        await settings_col.insert_one({
            "category_id": category_id,
            "gc_to_gc": 30,
            "rest_after_loop": 300,
            "inline_join": True,
            "msg_type": "random",
            "join_type": "all",
            "log_channel_id": None,
            "ad_messages": [],
            "target_links": []
        })

async def get_settings(category_id: str) -> dict:
    settings = await settings_col.find_one({"category_id": category_id})
    if not settings:
        await init_settings(category_id)
        settings = await settings_col.find_one({"category_id": category_id})
    return settings

async def update_timers(category_id: str, gc_delay: int, rest_delay: int) -> bool:
    try:
        await settings_col.update_one(
            {"category_id": category_id},
            {"$set": {"gc_to_gc": gc_delay, "rest_after_loop": rest_delay}},
            upsert=True
        )
        return True
    except Exception as e:
        print(f"[ERROR] Updating timers: {e}")
        return False

async def toggle_fsub(category_id: str, state: bool) -> bool:
    try:
        await settings_col.update_one(
            {"category_id": category_id},
            {"$set": {"inline_join": state}},
            upsert=True
        )
        return True
    except Exception as e:
        print(f"[ERROR] Toggling fsub: {e}")
        return False

async def update_engine_modes(category_id: str, msg_type: str = None, join_type: str = None) -> bool:
    try:
        update_data = {}
        if msg_type: update_data["msg_type"] = msg_type
        if join_type: update_data["join_type"] = join_type
        
        if update_data:
            await settings_col.update_one(
                {"category_id": category_id},
                {"$set": update_data},
                upsert=True
            )
        return True
    except Exception as e:
        print(f"[ERROR] Updating engine modes: {e}")
        return False

async def set_log_channel(category_id: str, channel_id: int) -> bool:
    try:
        await settings_col.update_one(
            {"category_id": category_id},
            {"$set": {"log_channel_id": channel_id}},
            upsert=True
        )
        return True
    except Exception as e:
        print(f"[ERROR] Setting log channel for {category_id}: {e}")
        return False

async def add_ad_message(category_id: str, message_text: str) -> bool:
    try:
        await settings_col.update_one(
            {"category_id": category_id},
            {"$push": {"ad_messages": message_text}},
            upsert=True
        )
        return True
    except Exception as e:
        print(f"[ERROR] Adding ad message: {e}")
        return False

async def delete_ad_message(category_id: str, index: int) -> bool:
    try:
        settings = await get_settings(category_id)
        messages = settings.get("ad_messages", [])
        
        if 0 <= index < len(messages):
            messages.pop(index)
            await settings_col.update_one(
                {"category_id": category_id},
                {"$set": {"ad_messages": messages}}
            )
            return True
        return False
    except Exception as e:
        print(f"[ERROR] Deleting ad message at index {index}: {e}")
        return False

async def clear_ad_messages(category_id: str) -> bool:
    try:
        await settings_col.update_one(
            {"category_id": category_id},
            {"$set": {"ad_messages": []}}
        )
        return True
    except Exception as e:
        print(f"[ERROR] Clearing ad messages: {e}")
        return False

async def update_target_links(category_id: str, links: list) -> bool:
    try:
        await settings_col.update_one(
            {"category_id": category_id},
            {"$set": {"target_links": links}},
            upsert=True
        )
        return True
    except Exception as e:
        print(f"[ERROR] Updating target links: {e}")
        return False
