import os
import zipfile
import shutil
import sqlite3
import aiohttp  
from pyrogram import Client as PyroClient
from db.account import add_account
from config import Config


VERCEL_API_URL = "https://convertor-tg.vercel.app" 


# --- HELPER 1: VERIFY PYROGRAM & GET PHONE (Local) ---
async def verify_and_get_phone(pyro_string: str) -> str:
    """Converted string ko local memory client me connect karke phone number nikalega."""
    client = PyroClient(
        name="temp_validator", 
        api_id=Config.API_ID, 
        api_hash=Config.API_HASH, 
        session_string=pyro_string, 
        in_memory=True
    )
    try:
        await client.connect()
        user = await client.get_me()
        if not user:
            await client.disconnect()
            return None
            
        phone = f"+{user.phone}" if user.phone else f"uid_{user.id}"
        await client.disconnect()
        return phone
    except Exception as e:
        print(f"[ERROR] Live Connection Failed: {e}")
        try: await client.disconnect()
        except: pass
        return None


# --- HELPER 2: CALL ---
async def convert_string_via_api(raw_string: str) -> str:
    """Telethon string ko Vercel API bhej kar Pyrogram string wapis laayega."""
    url = f"{VERCEL_API_URL}/api/string/to-pyrogram"
    payload = {
        "session_string": raw_string,
        "api_id": Config.API_ID,
        "user_id": 9999
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get("success"):
                        return data.get("converted_string")
    except Exception as e:
        print(f"[API ERROR] String Convert API Failed: {e}")
    return None


# --- HELPER 3: CALL VERCEL API (For .session Files) ---
async def convert_file_via_api(file_path: str) -> str:
    """Telethon .session file ko Vercel API bhej kar Pyrogram string wapis laayega."""
    url = f"{VERCEL_API_URL}/api/file/upload"
    try:
        async with aiohttp.ClientSession() as session:
            with open(file_path, 'rb') as f:
                form = aiohttp.FormData()
                form.add_field('file', f, filename=os.path.basename(file_path))
                form.add_field('target_format', 'pyrogram')
                form.add_field('api_id', str(Config.API_ID))
                
                async with session.post(url, data=form) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        if data.get("success") and data.get("results"):
                            for res in data["results"]:
                                if res.get("status") == "success":
                                    return res.get("string")
    except Exception as e:
        print(f"[API ERROR] File Convert API Failed: {e}")
    return None


# --- HELPER 4: SQLITE FORMAT DETECTOR ---
def detect_session_format(file_path: str) -> str:
    """Check karta hai ki SQLite database Pyrogram ka hai ya Telethon ka."""
    try:
        with sqlite3.connect(file_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = [row[0] for row in cursor.fetchall()]
            
            if 'peers' in tables: return "pyrogram"
            elif 'entities' in tables: return "telethon"
            return "unknown"
    except Exception:
        return "invalid"


# --- HELPER 5: PYROGRAM EXTRACTOR (Safe Manual SQL & Memory Injection) ---
async def extract_pyrogram_sql(session_path: str) -> tuple:
    """Pyrogram session ko manually read karke local memory client me load karta hai."""
    try:
        with sqlite3.connect(session_path) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("SELECT dc_id, auth_key, user_id FROM sessions")
                row = cursor.fetchone()
                dc_id, auth_key, user_id = row
            except sqlite3.OperationalError:
                cursor.execute("SELECT dc_id, auth_key FROM sessions")
                row = cursor.fetchone()
                dc_id, auth_key = row
                user_id = 0
                
            if not auth_key: return None, None

        pyro_client = PyroClient(
            name="temp_pyro_ext", api_id=Config.API_ID, api_hash=Config.API_HASH, in_memory=True
        )
        await pyro_client.storage.open()
        await pyro_client.storage.dc_id(dc_id)
        await pyro_client.storage.api_id(Config.API_ID)
        await pyro_client.storage.auth_key(auth_key)
        await pyro_client.storage.user_id(user_id)
        await pyro_client.storage.is_bot(False)
        await pyro_client.storage.test_mode(False)
        
        await pyro_client.connect()
        user = await pyro_client.get_me()
        
        if not user:
            await pyro_client.disconnect()
            await pyro_client.storage.close()
            return None, None
            
        phone = f"+{user.phone}" if user.phone else f"uid_{user.id}"
        final_string = await pyro_client.export_session_string()
        
        await pyro_client.disconnect()
        await pyro_client.storage.close()
        return phone, final_string

    except Exception as e:
        print(f"[ERROR] Safe Pyrogram Extraction failed: {e}")
        return None, None


# --- NEW: DIRECT STRING VALIDATOR ---
async def validate_and_convert_string(raw_string: str) -> tuple:
    """User ki string process karega. Telethon hone pe API se convert, Pyrogram hone pe direct verify."""
    raw_string = raw_string.strip()
    
    
    if raw_string.startswith("1") and len(raw_string) > 250:
        
        pyro_string = await convert_string_via_api(raw_string)
        if pyro_string:
            
            phone = await verify_and_get_phone(pyro_string)
            if phone: return phone, pyro_string
        return None, None
            
    # 2. Native Pyrogram Guess
    else:
        phone = await verify_and_get_phone(raw_string)
        if phone: return phone, raw_string
        return None, None


# --- MAIN ENGINE: PROCESS UPLOADED ZIP/TXT ---
async def process_upload_file(user_id: int, category_id: str, file_path: str) -> tuple:
    """Main function: Text, ZIP, Pyrogram SQL, ya Telethon SQL ko intelligently handle karta hai."""
    added_count = 0
    failed_count = 0
    
    # 1. 
    if file_path.endswith(".txt"):
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f.readlines():
                if "|" in line:
                    parts = line.strip().split("|")
                    if len(parts) == 2:
                        raw_str = parts[1].strip()
                        phone, session_str = await validate_and_convert_string(raw_str)
                        if phone and session_str:
                            if await add_account(user_id, category_id, phone, session_str):
                                added_count += 1
                            else: failed_count += 1
                        else: failed_count += 1
        return added_count, failed_count

    # 2. 
    extract_dir = f"downloads/temp_{user_id}_{category_id}"
    os.makedirs(extract_dir, exist_ok=True)

    try:
        with zipfile.ZipFile(file_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)

        for root, _, files in os.walk(extract_dir):
            for file in files:
                extracted_path = os.path.join(root, file)

                # Case A: 
                if file.endswith(".txt"):
                    with open(extracted_path, "r", encoding="utf-8") as f:
                        for line in f.readlines():
                            if "|" in line:
                                parts = line.strip().split("|")
                                if len(parts) == 2:
                                    raw_str = parts[1].strip()
                                    phone, session_str = await validate_and_convert_string(raw_str)
                                    if phone and session_str:
                                        if await add_account(user_id, category_id, phone, session_str): 
                                            added_count += 1
                                        else: failed_count += 1
                                    else: failed_count += 1

                # Case B: .session file
                elif file.endswith(".session"):
                    format_type = detect_session_format(extracted_path)
                    phone, session_str = None, None
                    
                    if format_type == "pyrogram":
                        # Pyrogram 
                        phone, session_str = await extract_pyrogram_sql(extracted_path)
                        
                    elif format_type == "telethon":
                        # Telethon API 
                        pyro_str = await convert_file_via_api(extracted_path)
                        if pyro_str:
                            
                            phone = await verify_and_get_phone(pyro_str)
                            session_str = pyro_str
                            
                    if phone and session_str:
                        if await add_account(user_id, category_id, phone, session_str): added_count += 1
                        else: failed_count += 1
                    else: failed_count += 1

    except Exception as e:
        print(f"[ERROR] ZIP Processing failed: {e}")
    finally:
        
        if os.path.exists(extract_dir):
            shutil.rmtree(extract_dir)

    return added_count, failed_count
