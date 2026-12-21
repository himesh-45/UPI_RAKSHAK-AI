"""Browser tests for the UPI ID check and the screenshot check, against the real running backend."""
import io
import os
import re
import urllib.request

import pytest
from PIL import Image
from playwright.sync_api import expect, sync_playwright

from backend.tests.test_upi_id_and_screenshot import SCAM_LINES, _screenshot

FRONTEND_URL = os.getenv("E2E_FRONTEND_URL", "http://127.0.0.1:5173")


@pytest.fixture(scope="module", autouse=True)
def server_is_up():
    try:
        urllib.request.urlopen(FRONTEND_URL + "/api/health", timeout=3)
    except Exception:
        pytest.skip(f"No server at {FRONTEND_URL}; start the backend to run these tests.")


@pytest.fixture()
def page():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pg = browser.new_page(viewport={"width": 1100, "height": 1000})
        pg.goto(FRONTEND_URL)
        yield pg
        browser.close()


def open_tab(page, name):
    page.locator("button").filter(has_text=re.compile(rf"^\s*{name}\s*$")).first.click()


def png(color=(255, 255, 255), size=(300, 200)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


# ------------------------------------------------------------------ UPI ID

def check_vpa(page, value):
    open_tab(page, "UPI ID")
    box = page.get_by_placeholder("e.g. name@oksbi, phonepe-support@ybl, 9876543210@paytm")
    box.fill(value)
    page.get_by_role("button", name="Safe-Check This UPI ID").click()


def test_empty_and_malformed_ids_are_rejected_in_the_page(page):
    check_vpa(page, "")
    expect(page.get_by_role("alert").filter(has_text="Enter a UPI ID")).to_be_visible()
    check_vpa(page, "rahul verma@ybl")
    expect(page.get_by_role("alert").filter(has_text="cannot contain spaces")).to_be_visible()
    check_vpa(page, "a" * 150)
    expect(page.get_by_role("alert").filter(has_text="at most 100")).to_be_visible()
    check_vpa(page, "na$me@ybl")
    expect(page.get_by_role("alert").filter(has_text="Before @ only letters")).to_be_visible()
    expect(page.get_by_text("NO SUSPICIOUS INDICATORS FOUND")).to_have_count(0)


def test_a_valid_id_gets_a_real_check_and_is_never_called_safe(page):
    check_vpa(page, "rahul.sharma@okhdfcbank")
    expect(page.get_by_text("NO SUSPICIOUS INDICATORS FOUND")).to_be_visible()
    card = page.get_by_text("NO SUSPICIOUS INDICATORS FOUND").locator("xpath=ancestor::div[contains(@class,'rounded-2xl')][1]").inner_text()
    assert "does not confirm the account is genuine" in card
    assert not re.search(r"\bsafe\b", card, re.I)          # a valid format is not a safety claim
    assert page.get_by_text("Looks ok").count() == 0


def test_suspicious_id_shows_evidence(page):
    check_vpa(page, "sbi-refund@ybl")
    expect(page.get_by_text("SUSPICIOUS", exact=True)).to_be_visible()
    expect(page.get_by_text("Institutional Brand Impersonation")).to_be_visible()


def test_server_failure_is_reported_as_a_failed_check_not_a_result(page):
    page.route("**/api/analyze/vpa", lambda r: r.fulfill(status=500, content_type="application/json", body='{"detail":"boom"}'))
    check_vpa(page, "rahul@okhdfcbank")
    expect(page.get_by_text("The check could not be completed")).to_be_visible()
    expect(page.get_by_text("NO SUSPICIOUS INDICATORS FOUND")).to_have_count(0)


def test_unreachable_server_is_reported(page):
    page.route("**/api/analyze/vpa", lambda r: r.abort())
    check_vpa(page, "rahul@okhdfcbank")
    expect(page.get_by_text("Could not reach the server")).to_be_visible()


# -------------------------------------------------------------- Screenshot

def open_screenshot(page):
    open_tab(page, "Screenshot")
    return page.locator("input[type=file]")


def test_unsupported_and_oversized_files_are_refused_in_the_page(page):
    chooser = open_screenshot(page)
    chooser.set_input_files({"name": "notes.txt", "mimeType": "text/plain", "buffer": b"hello"})
    expect(page.get_by_role("alert").filter(has_text="not a supported image")).to_be_visible()
    chooser.set_input_files({"name": "huge.png", "mimeType": "image/png", "buffer": b"0" * (6 * 1024 * 1024)})
    expect(page.get_by_role("alert").filter(has_text="The limit is 5 MB")).to_be_visible()
    expect(page.get_by_alt_text("Preview of the screenshot you chose")).to_have_count(0)


def test_preview_replace_and_remove(page):
    chooser = open_screenshot(page)
    chooser.set_input_files({"name": "one.png", "mimeType": "image/png", "buffer": png()})
    expect(page.get_by_alt_text("Preview of the screenshot you chose")).to_be_visible()
    expect(page.get_by_text("one.png")).to_be_visible()
    page.locator("input[type=file]").set_input_files({"name": "two.png", "mimeType": "image/png", "buffer": png((200, 0, 0))})
    expect(page.get_by_text("two.png")).to_be_visible()
    page.get_by_role("button", name="Remove").click()
    expect(page.get_by_alt_text("Preview of the screenshot you chose")).to_have_count(0)
    expect(page.get_by_text("Choose a screenshot or QR code")).to_be_visible()


@pytest.mark.parametrize("fmt,name,mime", [("PNG", "sms.png", "image/png"), ("JPEG", "sms.jpg", "image/jpeg")])
def test_a_scam_screenshot_is_really_uploaded_and_analysed(page, fmt, name, mime):
    sent = []

    def record(route):
        sent.append((route.request.headers.get("content-type", ""), route.request.post_data_buffer))
        route.continue_()

    page.route("**/api/analyze/image", record)
    chooser = open_screenshot(page)
    chooser.set_input_files({"name": name, "mimeType": mime, "buffer": _screenshot(SCAM_LINES, fmt=fmt)})
    page.get_by_role("button", name="Analyze Threat").click()
    expect(page.get_by_text("This looks like a scam")).to_be_visible(timeout=60000)
    expect(page.get_by_text("What we read from your screenshot")).to_be_visible()
    expect(page.get_by_text("sbi-kyc-update", exact=False).first).to_be_visible()
    assert len(sent) == 1
    content_type, body = sent[0]
    assert "multipart/form-data" in content_type
    assert body is not None and len(body) > 5000 and name.encode() in body   # the picture's bytes went, not just its name


def test_unreadable_screenshot_gets_an_insufficient_quality_message(page):
    chooser = open_screenshot(page)
    chooser.set_input_files({"name": "grey.png", "mimeType": "image/png", "buffer": png((128, 128, 128))})
    page.get_by_role("button", name="Analyze Threat").click()
    expect(page.get_by_text("We could not read this screenshot")).to_be_visible(timeout=60000)
    expect(page.get_by_text("No verdict was given")).to_be_visible()
    assert page.get_by_text("Looks ok").count() == 0 and page.get_by_text("No strong scam signals found").count() == 0


def test_backend_failure_on_a_screenshot_shows_an_error(page):
    page.route("**/api/analyze/image", lambda r: r.fulfill(status=500, content_type="application/json", body='{"detail":"The screenshot could not be analysed because of a server error."}'))
    chooser = open_screenshot(page)
    chooser.set_input_files({"name": "a.png", "mimeType": "image/png", "buffer": png()})
    page.get_by_role("button", name="Analyze Threat").click()
    expect(page.get_by_role("alert").filter(has_text="server error")).to_be_visible()


def test_only_one_analysis_request_runs_at_a_time(page):
    calls = []

    def slow(route):
        calls.append(1)
        import time
        time.sleep(1.5)
        route.continue_()

    page.route("**/api/analyze/image", slow)
    chooser = open_screenshot(page)
    chooser.set_input_files({"name": "a.png", "mimeType": "image/png", "buffer": _screenshot(SCAM_LINES)})
    button = page.get_by_role("button", name="Analyze Threat")
    button.dblclick()
    page.get_by_text("This looks like a scam").wait_for(timeout=60000)
    assert len(calls) == 1


# --------------------------------------------------------------- QR codes

def _qr(payload):
    import qrcode
    buf = io.BytesIO()
    qrcode.make(payload).convert("RGB").save(buf, "PNG")
    return buf.getvalue()


def test_a_genuine_payment_qr_shows_who_gets_the_money(page):
    open_screenshot(page).set_input_files({"name": "shop.png", "mimeType": "image/png",
                                           "buffer": _qr("upi://pay?pa=sharmakirana@okicici&pn=Sharma%20Kirana%20Store&am=250")})
    page.get_by_role("button", name="Analyze Threat").click()
    expect(page.get_by_text("UPI payment QR code")).to_be_visible(timeout=60000)
    expect(page.get_by_text("Sharma Kirana Store").first).to_be_visible()
    expect(page.get_by_text("sharmakirana@okicici").first).to_be_visible()
    expect(page.get_by_text("Rs. 250", exact=True)).to_be_visible()
    expect(page.get_by_text("Scanning this QR sends money from your account")).to_be_visible()


def test_a_scam_qr_is_called_a_scam_with_the_reason(page):
    open_screenshot(page).set_input_files({"name": "refund.png", "mimeType": "image/png",
                                           "buffer": _qr("upi://pay?pa=9876543210@ybl&pn=SBI%20Refund%20Desk&am=4999&tn=cashback%20refund")})
    page.get_by_role("button", name="Analyze Threat").click()
    expect(page.get_by_text("This looks like a scam")).to_be_visible(timeout=60000)
    expect(page.get_by_text("Deceptive QR Payment Lure").first).to_be_visible()


def test_a_payment_request_is_cautioned_but_not_a_flat_high_score(page):
    open_tab(page, "UPI ID")
    page.get_by_placeholder("e.g. name@oksbi, phonepe-support@ybl, 9876543210@paytm").fill("rahul@okhdfcbank")
    page.get_by_label(re.compile("someone asking YOU to pay", re.I)).check()
    page.get_by_role("button", name="Safe-Check This UPI ID").click()
    expect(page.get_by_text("Indicator score: 45 / 100")).to_be_visible()
    expect(page.get_by_text("started this payment yourself")).to_be_visible()
