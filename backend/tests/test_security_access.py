import datetime
import jwt
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.config import settings, _resolve_jwt_secret, _PUBLIC_JWT_SECRETS
from backend.app.core.security import LOGIN_FAILURES, MAX_LOGIN_FAILURES, csv_safe
from backend.app.core.masking import mask_sensitive_data

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_login_failures():
    LOGIN_FAILURES.clear()
    yield
    LOGIN_FAILURES.clear()


@pytest.mark.parametrize("method,path", [
    ("get", "/api/history"),
    ("get", "/api/dashboard/alerts"),
    ("post", "/api/dashboard/alerts/mark-read"),
])
def test_private_endpoints_require_admin(method, path):
    assert getattr(client, method)(path).status_code == 401


def test_public_stats_contain_no_submitted_text():
    client.post("/api/analyze/text", json={"text": "private-marker-zq81 please verify"})
    res = client.get("/api/dashboard/stats")
    assert res.status_code == 200
    assert "private-marker-zq81" not in res.text


@pytest.mark.parametrize("public_secret", sorted(_PUBLIC_JWT_SECRETS))
def test_published_jwt_secrets_are_never_used(public_secret):
    assert _resolve_jwt_secret(public_secret) != public_secret
    token = jwt.encode(
        {"sub": settings.ADMIN_EMAIL,
         "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)},
        public_secret, algorithm="HS256")
    res = client.get("/api/admin/reports", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401


def test_repeated_failed_logins_are_blocked():
    bad = {"email": settings.ADMIN_EMAIL, "password": "wrong"}
    for _ in range(MAX_LOGIN_FAILURES):
        assert client.post("/api/auth/login", json=bad).status_code == 401
    good = {"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD}
    assert client.post("/api/auth/login", json=bad).status_code == 429
    assert client.post("/api/auth/login", json=good).status_code == 429
    # A spoofed earlier X-Forwarded-For entry does not reset the count
    spoofed = {"X-Forwarded-For": "1.2.3.4, testclient"}
    assert client.post("/api/auth/login", json=bad, headers=spoofed).status_code == 429


def test_upi_ids_and_emails_are_masked():
    masked = mask_sensitive_data("Pay ravi.kumar@okicici or mail ravi@example.com or 9876543210@upi")
    assert "ravi.kumar" not in masked and "ravi@" not in masked
    assert "ra***@okicici" in masked
    assert "98******10@upi" in masked


@pytest.mark.parametrize("value", ["=HYPERLINK(1)", "+1", "-2", "@cmd", "  =1"])
def test_csv_cells_cannot_start_a_formula(value):
    assert csv_safe(value).startswith("'")


def test_unknown_origins_get_no_cors_access():
    res = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in res.headers


def test_webhook_is_closed_without_configured_secret(monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "123:test-token")
    monkeypatch.setattr(settings, "TELEGRAM_WEBHOOK_SECRET", None)
    monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
    res = client.post("/api/channels/telegram/webhook", json={})
    assert res.status_code == 403
