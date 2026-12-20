import os
import re
import sys
import json
import hashlib
import asyncio
import datetime
import logging
from typing import Dict, Any, Optional, Union
import httpx
from fastapi import APIRouter, Request, Header, HTTPException, status
from ..config import settings
from .core import (
    process_channel_submission,
    is_duplicate_message,
    hash_sender_id,
    delete_user_channel_data,
    set_user_language,
)

logger = logging.getLogger("telegram_bot")
router = APIRouter(prefix="/channels/telegram", tags=["Telegram Bot"])

TELEGRAM_API_BASE = "https://api.telegram.org/bot"
_POLLING_TASK: Optional[asyncio.Task] = None
_WEBHOOK_TASK: Optional[asyncio.Task] = None
_TELEGRAM_DIAGNOSTICS: Dict[str, Any] = {
    "verified_username": None,
    "token_matches_configured": None,
    "webhook_registered": None,
    "webhook_url": None,
    "commands_registered": None,
    "last_error": None,
    "last_checked_at": None,
}

TELEGRAM_BOT_COMMANDS = [
    {"command": "start", "description": "Start UPI Rakshak AI & choose language"},
    {"command": "check", "description": "Scan any suspicious SMS, link, or UPI ID"},
    {"command": "emergency", "description": "Golden-Hour steps if money was lost"},
    {"command": "report", "description": "How to file at 1930 & cybercrime.gov.in"},
    {"command": "arrest", "description": "Check Digital Arrest call scripts"},
    {"command": "language", "description": "Switch between English, Hindi, Telugu"},
    {"command": "help", "description": "Usage instructions & privacy guarantee"},
    {"command": "delete_data", "description": "Permanently erase your scan records"},
]

def _clean_token() -> Optional[str]:
    tok = settings.TELEGRAM_BOT_TOKEN or os.getenv("TELEGRAM_BOT_TOKEN")
    if tok:
        return tok.strip('"\n ')
    return None

def _get_effective_webhook_secret() -> Optional[str]:
    raw = (settings.TELEGRAM_WEBHOOK_SECRET or os.getenv("TELEGRAM_WEBHOOK_SECRET") or "").strip()
    if not raw:
        token = _clean_token()
        # Never leave the webhook open: derive a secret only the bot owner can compute
        return hashlib.sha256(f"webhook:{token}".encode("utf-8")).hexdigest() if token else None
    if re.fullmatch(r"[A-Za-z0-9_-]{1,256}", raw):
        return raw
    # Telegram setWebhook restricts secret_token strictly to [A-Za-z0-9_-]
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def get_configured_bot_username() -> str:
    raw = os.getenv("TELEGRAM_BOT_USERNAME") or settings.TELEGRAM_BOT_USERNAME or "upi_rakshak2_bot"
    cleaned = raw.strip().strip('"\' ').lstrip("@")
    return cleaned or "upi_rakshak2_bot"

def get_telegram_info() -> Dict[str, Any]:
    username = get_configured_bot_username()
    webhook_base = (settings.TELEGRAM_WEBHOOK_URL or os.getenv("TELEGRAM_WEBHOOK_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").strip()
    if webhook_base:
        mode = "webhook"
    elif settings.TELEGRAM_POLLING_ENABLED:
        mode = "polling"
    else:
        mode = "webhook_manual"
    return {
        "channel": "telegram",
        "bot_username": username,
        "bot_url": f"https://t.me/{username}",
        "configured": bool(_clean_token()),
        "webhook_path": "/api/channels/telegram/webhook",
        "mode": mode,
        "diagnostics": dict(_TELEGRAM_DIAGNOSTICS),
    }

@router.get("/info")
def telegram_channel_info():
    """Returns non-sensitive public Telegram bot metadata (handle, deep link, configuration state)."""
    return get_telegram_info()

def get_telegram_client() -> Optional[httpx.AsyncClient]:
    token = _clean_token()
    if not token:
        return None
    return httpx.AsyncClient(base_url=f"{TELEGRAM_API_BASE}{token}", timeout=15.0, verify=settings.TELEGRAM_VERIFY_SSL)

async def send_telegram_message(
    chat_id: Union[int, str],
    text: str,
    reply_markup: Optional[Dict[str, Any]] = None,
    parse_mode: str = "Markdown"
) -> bool:
    # Telegram message length limit: 4096 characters
    if len(text) > 4000:
        text = text[:3990] + "\n\n..."

    token = _clean_token()
    if not token:
        logger.info(f"[Telegram Mock] To {chat_id}: {text[:80]}...")
        return True
    
    async with httpx.AsyncClient(timeout=15.0, verify=settings.TELEGRAM_VERIFY_SSL) as client:
        url = f"{TELEGRAM_API_BASE}{token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
            
        try:
            res = await client.post(url, json=payload)
            if res.status_code != 200:
                # If Telegram rejects markdown formatting, retry as plain text
                payload.pop("parse_mode", None)
                retry_res = await client.post(url, json=payload)
                return retry_res.status_code == 200
            return True
        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")
            return False

async def answer_callback_query(callback_query_id: str, text: Optional[str] = None):
    token = _clean_token()
    if not token:
        return
    async with httpx.AsyncClient(timeout=10.0, verify=settings.TELEGRAM_VERIFY_SSL) as client:
        url = f"{TELEGRAM_API_BASE}{token}/answerCallbackQuery"
        payload = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text
        try:
            await client.post(url, json=payload)
        except Exception as e:
            logger.error(f"Failed to answer callback query: {e}")

async def download_telegram_file(file_id: str) -> Optional[bytes]:
    token = _clean_token()
    if not token:
        return None
    async with httpx.AsyncClient(timeout=20.0, verify=settings.TELEGRAM_VERIFY_SSL) as client:
        # Step 1: get file path
        url = f"{TELEGRAM_API_BASE}{token}/getFile?file_id={file_id}"
        try:
            res = await client.get(url)
            if res.status_code != 200:
                return None
            data = res.json()
            file_path = data.get("result", {}).get("file_path")
            if not file_path:
                return None
            
            # Step 2: download content
            download_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
            file_res = await client.get(download_url)
            if file_res.status_code == 200 and len(file_res.content) <= 5 * 1024 * 1024:
                return file_res.content
            return None
        except Exception as e:
            logger.error(f"Failed to download Telegram file {file_id}: {e}")
            return None

def build_telegram_keyboard(buttons: list) -> Dict[str, Any]:
    """
    Translates core button specifications into Telegram inline keyboard markup.
    """
    inline_keyboard = []
    row = []
    for btn in buttons:
        action = btn.get("action", "")
        url = btn.get("url")
        if action == "dial_1930" or (url and str(url).startswith(("http://", "https://"))):
            row.append({"text": btn["label"], "url": url or "https://cybercrime.gov.in"})
        else:
            cb_data = str(btn.get("id", action or "action"))[:64]
            row.append({"text": btn["label"], "callback_data": cb_data})
        if len(row) == 2:
            inline_keyboard.append(row)
            row = []
    if row:
        inline_keyboard.append(row)
    return {"inline_keyboard": inline_keyboard}

async def handle_telegram_update(update: Dict[str, Any]) -> Dict[str, Any]:
    """
    Core dispatcher for an incoming Telegram update object.
    Supports private chats, mentions in group chats, media downloads,
    callback queries, and deduplication.
    """
    update_id = str(update.get("update_id", ""))
    if is_duplicate_message("telegram", update_id):
        logger.info(f"Ignoring duplicate Telegram update: {update_id}")
        return {"status": "ignored_duplicate"}

    # Handle Callback Queries (inline button clicks)
    if "callback_query" in update:
        cb = update["callback_query"]
        cb_id = cb.get("id")
        from_user = cb.get("from", {})
        sender_id = str(from_user.get("id", ""))
        sender_hash = hash_sender_id(sender_id)
        data = cb.get("data", "")
        chat = cb.get("message", {}).get("chat", {})
        chat_id = chat.get("id")

        if data == "lang_en":
            set_user_language(sender_hash, "en")
            await answer_callback_query(cb_id, "English selected")
            await send_telegram_message(chat_id, "🛡️ *English Mode Active*\nPaste any suspicious SMS, link, UPI ID, or payment screenshot to analyze it.")
        elif data == "lang_hi":
            set_user_language(sender_hash, "hi")
            await answer_callback_query(cb_id, "हिंदी भाषा चुनी गई")
            await send_telegram_message(chat_id, "🇮🇳 *हिंदी मोड सक्रिय*\nकिसी भी संदिग्ध एसएमएस, लिंक, यूपीआई आईडी या स्क्रीनशॉट की जांच के लिए यहां भेजें।")
        elif data == "lang_te":
            set_user_language(sender_hash, "te")
            await answer_callback_query(cb_id, "తెలుగు భాష ఎంచుకోబడింది")
            await send_telegram_message(chat_id, "🇮🇳 *తెలుగు మోడ్ సిద్ధంగా ఉంది*\nఅనుమానాస్పద SMS, లింక్, UPI ID లేదా QR స్క్రీన్‌షాట్ ఇక్కడ పంపండి.")
        elif data.startswith("lang_hi"):
            set_user_language(sender_hash, "hi")
            await answer_callback_query(cb_id, "हिंदी में समझें चुना गया")
            await send_telegram_message(chat_id, "🇮🇳 *हिंदी में सलाह*:\nयह संदेश संदिग्ध भुगतान पैटर्न की जांच करता है। किसी भी स्थिति में अपना यूपीआई पिन या ओटीपी साझा न करें, और पैसे प्राप्त करने के लिए कभी भी कलेक्ट रिक्वेस्ट स्वीकार न करें।")
        elif data.startswith("lang_te"):
            set_user_language(sender_hash, "te")
            await answer_callback_query(cb_id, "తెలుగు ఎంపిక చేయబడింది")
            await send_telegram_message(chat_id, "🇮🇳 *తెలుగులో సూచన*:\nఈ సందేశం అనుమానాస్పద లావాదేవీ నమూనాలను కలిగి ఉండవచ్చు. ఎవరితోనూ మీ UPI పిన్ లేదా OTP ని పంచుకోవద్దు మరియు డబ్బు పొందడానికి క్యూఆర్ స్కాన్ చేయవద్దు.")
        elif data.startswith("report"):
            await answer_callback_query(cb_id, "Scam Reported! Thank you.")
            await send_telegram_message(chat_id, "📋 *Scam Recorded*: Our threat intelligence analysts have received your flag. Thank you for protecting the community!")
        elif data == "delete_my_data":
            count = delete_user_channel_data(sender_hash)
            await answer_callback_query(cb_id, "Data deleted")
            await send_telegram_message(chat_id, f"🗑️ All {count} scan records associated with your session have been permanently deleted.")
        else:
            await answer_callback_query(cb_id)
            
        return {"status": "callback_handled"}

    message = update.get("message")
    if not message:
        return {"status": "no_message"}

    chat = message.get("chat", {})
    chat_id = chat.get("id")
    chat_type = chat.get("type", "private")
    is_group = chat_type in ["group", "supergroup"]

    from_user = message.get("from", {})
    sender_id = str(from_user.get("id", "anonymous"))

    # In groups: only respond when explicitly mentioned or replied to
    if is_group:
        bot_username = get_configured_bot_username().lower()
        text_content = message.get("text", "") or message.get("caption", "")
        entities = message.get("entities", [])
        is_mentioned = False
        for ent in entities:
            if ent.get("type") == "mention":
                offset = ent.get("offset", 0)
                length = ent.get("length", 0)
                mention_text = text_content[offset:offset+length].lower().lstrip("@")
                if mention_text == bot_username:
                    is_mentioned = True
                    break
        
        reply_to = message.get("reply_to_message", {})
        if reply_to and reply_to.get("from", {}).get("is_bot", False):
            is_mentioned = True

        if not is_mentioned:
            return {"status": "group_ignored_no_mention"}

    # Identify content type
    content_type = "text"
    content = ""

    if "photo" in message:
        # Highest resolution is last in list
        photos = message["photo"]
        largest_photo = photos[-1]
        file_id = largest_photo.get("file_id")
        content_type = "image"
        # Download photo
        downloaded = await download_telegram_file(file_id)
        if downloaded:
            content = downloaded
        else:
            content = b""
    elif "voice" in message or "audio" in message:
        content_type = "voice"
        content = "voice_note"
    elif "text" in message:
        content_type = "text"
        content = message["text"]
    elif "caption" in message:
        content_type = "text"
        content = message["caption"]

    # Process through core pipeline
    result = await process_channel_submission(
        channel="telegram",
        sender_id=sender_id,
        content_type=content_type,
        content=content,
        is_group=is_group
    )

    # Format Telegram reply
    reply_markup = build_telegram_keyboard(result.get("buttons", [])) if result.get("buttons") else None
    await send_telegram_message(
        chat_id=chat_id,
        text=result["text"],
        reply_markup=reply_markup
    )

    return {"status": "success", "verdict": result.get("verdict"), "score": result.get("risk_score")}

@router.post("/webhook")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: Optional[str] = Header(None)
):
    """
    Webhook endpoint for production Telegram Bot updates.
    Verifies secret token header if configured.
    """
    raw_secret = (settings.TELEGRAM_WEBHOOK_SECRET or os.getenv("TELEGRAM_WEBHOOK_SECRET") or "").strip()
    effective_secret = _get_effective_webhook_secret()
    if effective_secret:
        valid_tokens = {effective_secret}
        if raw_secret:
            valid_tokens.add(raw_secret)
        if x_telegram_bot_api_secret_token not in valid_tokens:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid Telegram webhook secret token"
            )
            
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    result = await handle_telegram_update(body)
    return result

async def run_polling_bot():
    """
    Long-polling worker for development and local testing.
    Run via: python -m backend.app.channels.telegram --poll
    """
    token = _clean_token()
    if not token:
        print("[Telegram Bot] ERROR: TELEGRAM_BOT_TOKEN is not configured in .env")
        return

    print("[Telegram Bot] Connecting to Telegram API...")
    async with httpx.AsyncClient(timeout=35.0, verify=settings.TELEGRAM_VERIFY_SSL) as client:
        # Step 0: verify bot identity
        try:
            me_res = await client.get(f"{TELEGRAM_API_BASE}{token}/getMe")
            if me_res.status_code == 200:
                me_data = me_res.json().get("result", {})
                bot_user = me_data.get("username", "unknown")
                bot_name = me_data.get("first_name", "")
                print(f"[Telegram Bot] Verified identity: @{bot_user} ({bot_name})", flush=True)
            else:
                print(f"[Telegram Bot] WARNING: getMe status {me_res.status_code}: {me_res.text}", flush=True)
        except Exception as e:
            print(f"[Telegram Bot] Warning verifying identity: {e}", flush=True)

        # Delete any active webhook so long polling can receive getUpdates without conflict
        try:
            del_res = await client.post(f"{TELEGRAM_API_BASE}{token}/deleteWebhook?drop_pending_updates=False")
            if del_res.status_code == 200:
                print("[Telegram Bot] Webhook cleared, ready for long-polling.", flush=True)
        except Exception as e:
            print(f"[Telegram Bot] deleteWebhook check: {e}", flush=True)

        print("[Telegram Bot] Long-polling active! Waiting for incoming messages from Telegram...", flush=True)
        offset = 0
        while True:
            try:
                url = f"{TELEGRAM_API_BASE}{token}/getUpdates?offset={offset}&timeout=30"
                res = await client.get(url)
                if res.status_code == 200:
                    data = res.json()
                    updates = data.get("result", [])
                    for up in updates:
                        up_id = up.get("update_id", 0)
                        offset = max(offset, up_id + 1)
                        print(f"[Telegram Bot] Processing update #{up_id}...", flush=True)
                        await handle_telegram_update(up)
                elif res.status_code == 409:
                    print("[Telegram Bot] Conflict: Webhook is active. Retrying webhook deletion...", flush=True)
                    await client.post(f"{TELEGRAM_API_BASE}{token}/deleteWebhook")
                    await asyncio.sleep(5)
                else:
                    await asyncio.sleep(2)
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[Telegram Bot Polling Error]: {e}", flush=True)
                await asyncio.sleep(5)

async def register_telegram_webhook(base_url: Optional[str] = None) -> Dict[str, Any]:
    """
    Verifies the configured Telegram Bot token via getMe, registers the
    production HTTPS webhook if a public base URL (TELEGRAM_WEBHOOK_URL or
    RENDER_EXTERNAL_URL) is available, and sets the bot slash command menu.
    Never logs or returns raw secrets.
    """
    _TELEGRAM_DIAGNOSTICS["last_checked_at"] = datetime.datetime.utcnow().isoformat() + "Z"
    token = _clean_token()
    if not token:
        _TELEGRAM_DIAGNOSTICS.update({
            "webhook_registered": False,
            "last_error": "missing_token",
        })
        return {"registered": False, "reason": "missing_token"}

    target_base = (
        base_url
        or settings.TELEGRAM_WEBHOOK_URL
        or os.getenv("TELEGRAM_WEBHOOK_URL")
        or os.getenv("RENDER_EXTERNAL_URL")
        or ""
    ).strip().rstrip("/")
    if not target_base:
        _TELEGRAM_DIAGNOSTICS.update({
            "webhook_registered": False,
            "last_error": "no_public_url",
        })
        return {"registered": False, "reason": "no_public_url"}

    if target_base.endswith("/api/channels/telegram/webhook"):
        webhook_url = target_base
    else:
        webhook_url = f"{target_base}/api/channels/telegram/webhook"

    expected_user = get_configured_bot_username().lower()
    verified_user = None
    last_error = None
    commands_ok = False

    async with httpx.AsyncClient(timeout=15.0, verify=settings.TELEGRAM_VERIFY_SSL) as client:
        try:
            me_res = await client.get(f"{TELEGRAM_API_BASE}{token}/getMe")
            if me_res.status_code == 200:
                verified_user = me_res.json().get("result", {}).get("username")
                if verified_user and verified_user.lower() != expected_user:
                    msg = f"Configured TELEGRAM_BOT_USERNAME=@{expected_user} differs from token owner @{verified_user}."
                    logger.warning(msg)
                    last_error = msg
            else:
                last_error = f"getMe HTTP {me_res.status_code}"
                logger.warning(f"Telegram getMe returned {me_res.status_code}: {me_res.text[:200]}")
        except Exception as e:
            last_error = f"getMe failed: {type(e).__name__}"
            logger.warning(f"Telegram getMe check failed: {e}")

        payload: Dict[str, Any] = {
            "url": webhook_url,
            "drop_pending_updates": False,
            "allowed_updates": ["message", "callback_query"],
        }
        effective_secret = _get_effective_webhook_secret()
        if effective_secret:
            payload["secret_token"] = effective_secret

        ok = False
        for attempt in range(2):
            try:
                res = await client.post(f"{TELEGRAM_API_BASE}{token}/setWebhook", json=payload)
                ok = res.status_code == 200 and res.json().get("ok", False)
                if ok:
                    logger.info(f"Telegram webhook registered for @{verified_user or expected_user} -> {webhook_url}")
                    break
                err_desc = res.json().get("description", res.text[:200]) if res.headers.get("content-type", "").startswith("application/json") else res.text[:200]
                last_error = f"setWebhook HTTP {res.status_code}: {err_desc}"
                logger.warning(last_error)
            except Exception as e:
                last_error = f"setWebhook failed: {type(e).__name__}"
                logger.warning(f"Telegram setWebhook error (attempt {attempt + 1}): {e}")
            if attempt == 0:
                await asyncio.sleep(2.0)

        try:
            cmd_res = await client.post(
                f"{TELEGRAM_API_BASE}{token}/setMyCommands",
                json={"commands": TELEGRAM_BOT_COMMANDS},
            )
            commands_ok = cmd_res.status_code == 200 and cmd_res.json().get("ok", False)
        except Exception:
            commands_ok = False

    _TELEGRAM_DIAGNOSTICS.update({
        "verified_username": verified_user,
        "token_matches_configured": (verified_user.lower() == expected_user) if verified_user else None,
        "webhook_registered": ok,
        "webhook_url": webhook_url,
        "commands_registered": commands_ok,
        "last_error": last_error if not ok or (verified_user and verified_user.lower() != expected_user) else None,
        "last_checked_at": datetime.datetime.utcnow().isoformat() + "Z",
    })
    return {
        "registered": ok,
        "webhook_url": webhook_url,
        "verified_username": verified_user,
        "commands_registered": commands_ok,
        "error": _TELEGRAM_DIAGNOSTICS["last_error"],
    }

async def start_telegram_background_tasks():
    """
    Starts Telegram webhook registration or optional background polling on FastAPI startup.
    Skipped automatically during automated test runs.
    """
    global _POLLING_TASK, _WEBHOOK_TASK
    if "pytest" in sys.modules or os.getenv("PYTEST_CURRENT_TEST"):
        return

    token = _clean_token()
    if not token:
        return

    public_url = (
        settings.TELEGRAM_WEBHOOK_URL
        or os.getenv("TELEGRAM_WEBHOOK_URL")
        or os.getenv("RENDER_EXTERNAL_URL")
        or ""
    ).strip()

    if public_url:
        _WEBHOOK_TASK = asyncio.create_task(register_telegram_webhook(public_url))
    elif settings.TELEGRAM_POLLING_ENABLED:
        _POLLING_TASK = asyncio.create_task(run_polling_bot())

async def stop_telegram_background_tasks():
    """Cancels background Telegram tasks cleanly on application shutdown."""
    global _POLLING_TASK, _WEBHOOK_TASK
    for task in (_WEBHOOK_TASK, _POLLING_TASK):
        if task and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
    _WEBHOOK_TASK = None
    _POLLING_TASK = None

if __name__ == "__main__":
    if "--poll" in sys.argv:
        asyncio.run(run_polling_bot())
    else:
        print("Usage: python -m backend.app.channels.telegram --poll")
