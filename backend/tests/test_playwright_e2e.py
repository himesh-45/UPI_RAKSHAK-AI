import os
import pytest
import urllib.request
from playwright.sync_api import sync_playwright

FRONTEND_URL = os.getenv("E2E_FRONTEND_URL", "http://127.0.0.1:5173")

def is_frontend_running() -> bool:
    try:
        urllib.request.urlopen(FRONTEND_URL, timeout=1)
        return True
    except Exception:
        return False

@pytest.mark.skipif(not is_frontend_running(), reason=f"Frontend not running at {FRONTEND_URL}")
def test_playwright_full_demo_flow():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        page.on("console", lambda msg: print(f"[CONSOLE {msg.type}] {msg.text}"))

        # 1. Navigate to Frontend
        page.goto(FRONTEND_URL, wait_until="networkidle", timeout=15000)
        assert "UPI Rakshak" in page.title()

        # 2. Verify Hero Header
        hero_heading = page.locator("h1")
        assert hero_heading.is_visible()

        # 3. Enter a realistic scam message in the text area
        text_area = page.locator("textarea").first
        assert text_area.is_visible()
        text_area.fill("URGENT: Your SBI account is suspended! Update KYC immediately at http://sbi.co.in.fake-kyc.com or call 9876543210")

        # 4. Trigger Analysis
        analyze_btn = page.locator("button:has-text('Analyze Threat')").first
        if not analyze_btn.is_visible():
            analyze_btn = page.locator("button:has-text('खतरे की जांच करें')").first
        
        analyze_btn.click()

        # 5. Wait for the safety report to appear
        page.wait_for_selector("text=Dial 1930", timeout=15000)

        # 6. Verify Explainability Modules are present
        assert page.locator("text=Dial 1930").first.is_visible()

        # 7. Test Language Switcher
        hindi_btn = page.locator("button:has-text('हिंदी')").first
        if hindi_btn.is_visible():
            hindi_btn.click()
            page.wait_for_selector("h1:has-text('धोखाधड़ी')", timeout=5000)

        browser.close()
