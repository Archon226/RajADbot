import asyncio

USER_STATE = {}

def set_state(user_id: int, step: str, msg_id: int, data: dict = None):
    USER_STATE[user_id] = {
        "step": step,
        "msg_id": msg_id,
        "data": data or {}
    }

def get_state(user_id: int):
    return USER_STATE.get(user_id)

def update_state(user_id: int, step: str = None, new_data: dict = None):
    if user_id in USER_STATE:
        if step:
            USER_STATE[user_id]["step"] = step
        if new_data:
            USER_STATE[user_id]["data"].update(new_data)

def clear_state(user_id: int):
    if user_id in USER_STATE:
        del USER_STATE[user_id]

ENGINE_STATE = {}

def set_engine_state(category_id: str, task: asyncio.Task):
    ENGINE_STATE[category_id] = {
        "task": task,
        "status": "running"
    }

def get_engine_state(category_id: str):
    return ENGINE_STATE.get(category_id)

def stop_engine(category_id: str) -> bool:
    if category_id in ENGINE_STATE:
        task = ENGINE_STATE[category_id]["task"]
        if not task.done():
            task.cancel()
        del ENGINE_STATE[category_id]
        return True
    return False
