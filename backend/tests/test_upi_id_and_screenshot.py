import io
import os

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from backend.app.core.vpa_verifier import vpa_verifier
from backend.app.main import app

client = TestClient(app)


def vpa(value, **extra):
    return client.post("/api/analyze/vpa", json={"vpa": value, **extra})


# ----------------------------------------------------------------- UPI ID ---

@pytest.mark.parametrize("value", [
    "rahul@okhdfcbank", "rahul.sharma@oksbi", "9876543210@paytm", "shop-name_1@ybl",
    "a@upi", "name@somenewbank", "x" * 50 + "@ybl",
])
def test_valid_formats_are_accepted_and_get_a_threat_check_but_never_called_safe(value):
    r = vpa(value)
    assert r.status_code == 200
    d = r.json()
    assert d["is_valid_format"] is True and d["threat_analysis_performed"] is True
    assert d["verdict"] != "SAFE" and d["verdict"] != "INVALID FORMAT"
    assert "safe" not in d["warning_notice"].lower().replace("not confirm", "")  # no safety claim
    assert d["reasons"]


@pytest.mark.parametrize("value,fragment", [
    ("abc", "exactly one @"),
    ("name@@ybl", "exactly one @"),
    ("rahul verma@ybl", "spaces"),
    ("@ybl", "before @ is missing"),
    ("name@", "after @"),
    ("na$me@ybl", "Before @ only letters"),
    ("name@1bank", "After @ only letters"),
    ("<script>alert(1)</script>@ybl", "Before @ only letters"),
    ("a" * 120 + "@ybl", "at most 100"),
    ("x" * 60 + "@ybl", "longer than 50"),
])
def test_invalid_formats_get_a_clear_reason_and_no_fake_threat_score(value, fragment):
    r = vpa(value)
    assert r.status_code == 200
    d = r.json()
    assert d["is_valid_format"] is False
    assert d["verdict"] == "INVALID FORMAT" and d["outcome"] == "invalid_format"
    assert d["threat_analysis_performed"] is False and d["risk_score"] == 0
    assert fragment in d["reasons"][0]
    assert len(d["vpa"]) <= 60  # a huge input is not echoed back whole


def test_empty_input_is_rejected():
    assert vpa("").status_code == 422
    d = vpa("   ").json()
    assert d["verdict"] == "INVALID FORMAT" and "Enter a UPI ID" in d["reasons"][0]


def test_extremely_long_input_is_refused_cleanly():
    assert vpa("a" * 600 + "@ybl").status_code == 422
    assert vpa("a" * 400 + "@ybl").json()["verdict"] == "INVALID FORMAT"


def test_validation_errors_carry_a_readable_message():
    detail = vpa("").json()["detail"]
    assert isinstance(detail, list) and isinstance(detail[0]["msg"], str)  # the page turns this into text


def test_suspicious_indicators_are_reported_with_evidence():
    d = vpa("sbi-refund@ybl", payee_name="SBI Customer Support", amount=15000, is_collect=True).json()
    assert d["verdict"] == "HIGH RISK" and d["outcome"] == "indicators_found"
    text = " ".join(d["reasons"])
    assert "Impersonation" in text and "request for you to pay" in text and "Mismatch" in text
    lookalike = vpa("name@okhdfcbnk").json()
    assert lookalike["verdict"] == "SUSPICIOUS" and any("Look-alike" in r for r in lookalike["reasons"])


def test_format_check_and_threat_check_are_independent():
    # Same shape, different findings: format passes in both, only the indicators differ.
    plain = vpa_verifier.analyze("rahul@okhdfcbank")
    spoof = vpa_verifier.analyze("sbi-helpdesk@okhdfcbank")
    assert plain.is_valid_format and spoof.is_valid_format
    assert plain.risk_score == 0 and spoof.risk_score >= 50


# ------------------------------------------------------------- Screenshot ---

def _screenshot(lines, size=(900, 520), fmt="PNG"):
    img = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(img)
    font = None
    for path in ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(path):
            font = ImageFont.truetype(path, 30)
            break
    font = font or ImageFont.load_default(30)
    for i, line in enumerate(lines):
        d.text((30, 40 + i * 70), line, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, fmt)
    return buf.getvalue()


SCAM_LINES = ["SBI ALERT: Your KYC is pending.", "Account will be blocked today.",
              "Update now: http://sbi-kyc-update.top/verify", "Call 9876543210 or share OTP to refund Rs. 4,999"]


def upload(data, name="shot.png", ctype="image/png", **form):
    return client.post("/api/analyze/image", files={"file": (name, io.BytesIO(data), ctype)}, data={"save_history": "false", **form})


@pytest.mark.parametrize("fmt,name,ctype", [("PNG", "a.png", "image/png"), ("JPEG", "a.jpg", "image/jpeg"), ("JPEG", "a.jpeg", "image/jpeg")])
def test_png_and_jpeg_screenshots_are_read_and_judged(fmt, name, ctype):
    r = upload(_screenshot(SCAM_LINES, fmt=fmt), name, ctype)
    assert r.status_code == 200
    d = r.json()
    assert d["verdict"] == "HIGH RISK" and d["risk_score"] >= 70
    info = d["image_analysis"]
    assert info["status"] == "analyzed" and info["characters_read"] > 40
    assert any("sbi-kyc-update" in u for u in info["entities"]["urls"])
    assert "9876543210" in " ".join(info["entities"]["phone_numbers"])
    assert info["extracted_text"]
    assert d["evidence"] and d["recommended_actions"] and d["plain_language_explanation"]
    assert "external AI vision model" in info["method"]    # honest about how it was analysed


def test_a_screenshot_sent_without_a_content_type_is_still_accepted():
    r = upload(_screenshot(SCAM_LINES), "shot", "application/octet-stream")
    assert r.status_code == 200 and r.json()["verdict"] == "HIGH RISK"


def test_a_real_image_pretending_to_be_something_else_is_judged_by_content():
    assert upload(b"MZ\x90\x00 not an image", "evil.png", "image/png").status_code == 400
    r = upload(b"hello", "note.txt", "text/plain")
    assert r.status_code == 400 and "unsupported file format" in r.json()["detail"].lower()
    gif = io.BytesIO()
    Image.new("RGB", (40, 40)).save(gif, "GIF")
    assert upload(gif.getvalue(), "a.png", "image/png").status_code == 400


def test_empty_and_oversized_uploads_get_clear_errors():
    assert "empty" in upload(b"").json()["detail"].lower()
    r = upload(b"0" * (6 * 1024 * 1024))
    assert r.status_code == 400 and "5MB" in r.json()["detail"]


def test_an_unreadable_screenshot_says_so_instead_of_claiming_safe():
    blank = io.BytesIO()
    Image.new("RGB", (300, 200), (128, 128, 128)).save(blank, "PNG")
    r = upload(blank.getvalue())
    assert r.status_code == 200
    d = r.json()
    assert d["image_analysis"]["status"] in ("insufficient_content", "ocr_unavailable")
    assert d["detected_category"] == "insufficient_content" and d["risk_score"] == 0 and d["evidence"] == []
    assert "could not read" in d["plain_language_explanation"].lower() or "cannot read" in d["plain_language_explanation"].lower()


def test_unreadable_screenshots_are_not_saved_to_history():
    from backend.app.database import SessionLocal
    from backend.app.models.db_models import AnalysisHistory
    with SessionLocal() as db:
        before = db.query(AnalysisHistory).count()
    blank = io.BytesIO()
    Image.new("RGB", (300, 200), (200, 200, 200)).save(blank, "PNG")
    client.post("/api/analyze/image", files={"file": ("b.png", blank.getvalue(), "image/png")}, data={"save_history": "true"})
    with SessionLocal() as db:
        assert db.query(AnalysisHistory).count() == before


def test_a_phone_sized_photo_is_scaled_before_reading():
    big = _screenshot(SCAM_LINES, size=(3600, 2400))
    r = upload(big)
    assert r.status_code == 200 and r.json()["image_analysis"]["status"] in ("analyzed", "insufficient_content")
