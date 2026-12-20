import os
import json
import asyncio
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.config import settings
from backend.app.database import SessionLocal
from backend.app.models.db_models import AnalysisHistory
from backend.app.channels.core import (
    hash_sender_id,
    check_channel_rate_limit,
    is_duplicate_message,
    delete_user_channel_data,
    process_channel_submission,
    _RATE_LIMIT_BUCKET,
    _SEEN_UPDATES,
    _USER_LANGUAGES,
)

client = TestClient(app)

async def _mock_send_telegram(*args, **kwargs):
    return True

@pytest.fixture(autouse=True)
def clean_channel_state(monkeypatch):
    """Reset rate limiter and deduplication buckets between tests."""
    _RATE_LIMIT_BUCKET.clear()
    _SEEN_UPDATES.clear()
    _USER_LANGUAGES.clear()
    monkeypatch.setattr(settings, "CHANNEL_RATE_LIMIT_PER_HOUR", 20)
    monkeypatch.setattr("backend.app.channels.telegram.send_telegram_message", _mock_send_telegram)
    yield
    _RATE_LIMIT_BUCKET.clear()
    _SEEN_UPDATES.clear()
    _USER_LANGUAGES.clear()

def test_sender_hash_privacy():
    raw_id = "+919876543210"
    h1 = hash_sender_id(raw_id)
    h2 = hash_sender_id(raw_id)
    assert h1 == h2
    assert len(h1) == 64
    assert raw_id not in h1
    assert "9876543210" not in h1

def test_rate_limiter_20_per_hour():
    sender_hash = hash_sender_id("test_rate_user")
    
    # First 20 should pass
    for i in range(20):
        allowed, remaining = check_channel_rate_limit(sender_hash)
        assert allowed is True
        assert remaining == 20 - (i + 1)

    # 21st must be blocked
    allowed, remaining = check_channel_rate_limit(sender_hash)
    assert allowed is False
    assert remaining == 0

def test_deduplication():
    assert is_duplicate_message("telegram", "update_1001") is False
    assert is_duplicate_message("telegram", "update_1001") is True
    assert is_duplicate_message("telegram", "update_1002") is False
    assert is_duplicate_message("web", "update_1001") is False  # Separate channel

def test_channel_process_text_and_privacy_db():
    raw_phone = "+919123456789"
    sender_hash = hash_sender_id(raw_phone)
    delete_user_channel_data(sender_hash)

    msg = "Urgent: Electricity power disconnect tonight at 9:30 PM. Call officer at 9876543210 immediately."
    res = asyncio.run(process_channel_submission(
        channel="telegram",
        sender_id=raw_phone,
        content_type="text",
        content=msg,
        data_source="test_traffic"
    ))

    assert res["verdict"] in ["HIGH RISK", "SUSPICIOUS"]
    assert res["risk_score"] >= 50
    assert "1930" in res["text"] or "Dial 1930" in str(res["buttons"])

    # Verify Database row
    db = SessionLocal()
    try:
        row = db.query(AnalysisHistory).filter(AnalysisHistory.sender_hash == sender_hash).first()
        assert row is not None
        assert row.channel == "telegram"
        assert row.sender_hash == sender_hash
        assert row.data_source == "test_traffic"
        # Raw phone number must be masked in raw_input_masked
        assert raw_phone not in row.raw_input_masked
        assert "[PHONE_REDACTED]" in row.raw_input_masked or "******" in row.raw_input_masked
    finally:
        db.close()

    # Test /delete_data command
    del_res = asyncio.run(process_channel_submission(
        channel="telegram",
        sender_id=raw_phone,
        content_type="text",
        content="/delete_data"
    ))
    assert "deleted 1" in del_res["text"].lower()

    db = SessionLocal()
    try:
        remaining_rows = db.query(AnalysisHistory).filter(AnalysisHistory.sender_hash == sender_hash).count()
        assert remaining_rows == 0
    finally:
        db.close()

def test_group_chat_privacy_no_db_persistence():
    group_sender = "user_in_group_555"
    sender_hash = hash_sender_id(group_sender)
    delete_user_channel_data(sender_hash)

    res = asyncio.run(process_channel_submission(
        channel="telegram",
        sender_id=group_sender,
        content_type="text",
        content="Free Rs. 5000 cashback! Scan QR now: http://fake-cashback.top",
        is_group=True
    ))
    assert res["verdict"] == "HIGH RISK"

    # Strictly assert NO record is created in database for group messages
    db = SessionLocal()
    try:
        count = db.query(AnalysisHistory).filter(AnalysisHistory.sender_hash == sender_hash).count()
        assert count == 0, "Group chat messages must NEVER be stored in DB"
    finally:
        db.close()

def test_telegram_webhook_secret_verification(monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", "super_secret_webhook_token_123")

    payload = {
        "update_id": 999111,
        "message": {
            "chat": {"id": 12345, "type": "private"},
            "from": {"id": 12345},
            "text": "Hello bot"
        }
    }

    # Without header -> 403
    res_bad = client.post("/api/channels/telegram/webhook", json=payload)
    assert res_bad.status_code == 403

    # With invalid header -> 403
    res_invalid = client.post(
        "/api/channels/telegram/webhook",
        json=payload,
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong_token"}
    )
    assert res_invalid.status_code == 403

    # With correct header -> 200
    res_ok = client.post(
        "/api/channels/telegram/webhook",
        json=payload,
        headers={"X-Telegram-Bot-Api-Secret-Token": "super_secret_webhook_token_123"}
    )
    assert res_ok.status_code == 200

def test_whatsapp_routes_removed():
    """Verify that all legacy WhatsApp webhook endpoints have been removed."""
    res_meta = client.get("/api/channels/whatsapp/meta?hub.mode=subscribe&hub.challenge=115599&hub.verify_token=demo_token")
    assert res_meta.status_code == 404

    res_twilio = client.post("/api/channels/whatsapp/twilio", data={"MessageSid": "SM123"})
    assert res_twilio.status_code in [404, 405]

def test_share_card_generation_and_api():
    """Verify server-side 1200x630 shareable PNG card generation is fast and valid."""
    import time
    from backend.app.assistant.share_card import generate_scam_alert_card, generate_guardian_avatar_png

    # Warm-up call
    _ = generate_scam_alert_card("SAFE", 10, "Warmup")

    start = time.time()
    png_bytes = generate_scam_alert_card(
        verdict="HIGH RISK",
        score=92,
        message_snippet="Call 9876543210 immediately to unblock your SBI bank account"
    )
    duration = time.time() - start
    assert duration < 0.350  # Must be fast (< 350ms)
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")

    # API Endpoint check
    res = client.get("/api/assistant/share-card?verdict=HIGH+RISK&score=92&text=Suspicious+message")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/png"
    assert res.content.startswith(b"\x89PNG\r\n\x1a\n")

    # Guardian Avatar PNG check
    avatar_bytes = generate_guardian_avatar_png(size=640)
    assert avatar_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    res_av = client.get("/api/assistant/avatar?size=640")
    assert res_av.status_code == 200
    assert res_av.headers["content-type"] == "image/png"


def test_telegram_info_endpoint_and_group_mention(monkeypatch):
    """Verify public Telegram bot metadata endpoint and @upi_rakshak_bot group mention matching."""
    monkeypatch.setenv("TELEGRAM_BOT_USERNAME", "upi_rakshak_bot")
    # Never use a real token from a local .env: no network calls, no webhook secret
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", None)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", None)
    monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
    monkeypatch.setattr(settings, "TELEGRAM_BOT_USERNAME", "upi_rakshak_bot")

    res = client.get("/api/channels/telegram/info")
    assert res.status_code == 200
    data = res.json()
    assert data["channel"] == "telegram"
    assert data["bot_username"] == "upi_rakshak_bot"
    assert data["bot_url"] == "https://t.me/upi_rakshak_bot"
    assert data["webhook_path"] == "/api/channels/telegram/webhook"
    assert "token" not in json.dumps(data).lower() or "bot_token" not in data

    # Group message mentioning @upi_rakshak_bot should be processed
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", None)
    mention_text = "@upi_rakshak_bot Hello"
    payload = {
        "update_id": 888201,
        "message": {
            "chat": {"id": -100999, "type": "supergroup"},
            "from": {"id": 55501},
            "text": mention_text,
            "entities": [{"type": "mention", "offset": 0, "length": len("@upi_rakshak_bot")}],
        },
    }
    res_mention = client.post("/api/channels/telegram/webhook", json=payload)
    assert res_mention.status_code == 200
    assert res_mention.json()["status"] == "success"

    # Unmentioned group message must be ignored
    payload_ignored = {
        "update_id": 888202,
        "message": {
            "chat": {"id": -100999, "type": "supergroup"},
            "from": {"id": 55502},
            "text": "Random group chatter without bot mention",
            "entities": [],
        },
    }
    res_ignored = client.post("/api/channels/telegram/webhook", json=payload_ignored)
    assert res_ignored.status_code == 200
    assert res_ignored.json()["status"] == "group_ignored_no_mention"


def test_register_telegram_webhook_uses_render_url(monkeypatch):
    """Verify register_telegram_webhook builds Render webhook URL and passes secret_token."""
    from backend.app.channels import telegram as tg_mod

    captured_calls = []

    class DummyResp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    class DummyClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url):
            captured_calls.append(("GET", url, None))
            return DummyResp(200, {"ok": True, "result": {"username": "upi_rakshak_bot"}})

        async def post(self, url, json=None):
            captured_calls.append(("POST", url, json))
            return DummyResp(200, {"ok": True, "result": True})

    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "123456:TEST_TOKEN")
    monkeypatch.setattr(settings, "TELEGRAM_BOT_USERNAME", "upi_rakshak_bot")
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", "sec_123")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://upi-rakshak-ai.onrender.com/")
    monkeypatch.setattr(tg_mod.httpx, "AsyncClient", DummyClient)

    result = asyncio.run(tg_mod.register_telegram_webhook())
    assert result["registered"] is True
    assert result["webhook_url"] == "https://upi-rakshak-ai.onrender.com/api/channels/telegram/webhook"
    assert result["verified_username"] == "upi_rakshak_bot"
    assert result["commands_registered"] is True
    webhook_calls = [c for c in captured_calls if c[0] == "POST" and "setWebhook" in c[1]]
    cmd_calls = [c for c in captured_calls if c[0] == "POST" and "setMyCommands" in c[1]]
    assert len(webhook_calls) == 1
    assert len(cmd_calls) == 1
    assert webhook_calls[0][2]["url"] == "https://upi-rakshak-ai.onrender.com/api/channels/telegram/webhook"
    assert webhook_calls[0][2]["secret_token"] == "sec_123"


def test_telegram_webhook_secret_sanitization(monkeypatch):
    """Verify non-alphanumeric Render secrets are normalized to Telegram-safe tokens."""
    from backend.app.channels import telegram as tg_mod

    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", "abc+123/xyz==")
    effective = tg_mod._get_effective_webhook_secret()
    assert effective is not None
    assert effective != "abc+123/xyz=="
    assert len(effective) == 64

    payload = {
        "update_id": 777301,
        "message": {
            "chat": {"id": 9901, "type": "private"},
            "from": {"id": 9901},
            "text": "/start@upi_rakshak_bot",
        },
    }
    res_ok = client.post(
        "/api/channels/telegram/webhook",
        json=payload,
        headers={"X-Telegram-Bot-Api-Secret-Token": effective},
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["verdict"] == "INFO"


def test_telegram_slash_commands_and_language_state():
    """Verify /check force-analysis, /emergency, /report, and /lang persistence."""
    res_check = asyncio.run(process_channel_submission(
        channel="telegram",
        sender_id="cmd_user_1",
        content_type="text",
        content="/check@upi_rakshak_bot Alert: Rs 49,999 debited from your account. Call +91-9876543210 immediately.",
        data_source="test_traffic",
    ))
    assert res_check["verdict"] in ["HIGH RISK", "SUSPICIOUS"]
    assert res_check["risk_score"] >= 50

    res_lang = asyncio.run(process_channel_submission(
        channel="telegram",
        sender_id="cmd_user_1",
        content_type="text",
        content="/lang hi",
    ))
    assert res_lang["verdict"] == "INFO"

    res_emg = asyncio.run(process_channel_submission(
        channel="telegram",
        sender_id="cmd_user_1",
        content_type="text",
        content="/emergency",
    ))
    assert res_emg["verdict"] == "INFO"
    assert "1930" in res_emg["text"]

    res_rep = asyncio.run(process_channel_submission(
        channel="telegram",
        sender_id="cmd_user_1",
        content_type="text",
        content="/report",
    ))
    assert res_rep["verdict"] == "INFO"
    assert "cybercrime.gov.in" in res_rep["text"].lower() or "1930" in res_rep["text"]



