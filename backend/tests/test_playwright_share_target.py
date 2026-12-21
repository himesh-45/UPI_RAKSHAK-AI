import os
import threading
from http.server import HTTPServer
from urllib.parse import quote

import pytest
from playwright.sync_api import sync_playwright, expect

from backend.tests.test_playwright_theme_contrast import SpaHandler


@pytest.fixture()
def site():
    if not os.path.exists("frontend/dist"):
        pytest.skip("frontend/dist does not exist. Run npm run build first.")
    server = HTTPServer(("127.0.0.1", 0), SpaHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def open_shared(site, query, endpoint):
    """Open the app the way Android does after Share, and capture the check request."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        sent = []

        def capture(route):
            sent.append(route.request.post_data_json)
            route.fulfill(status=500, content_type="application/json", body='{"detail":"offline test"}')

        page.route(f"**/api/analyze/{endpoint}", capture)
        page.goto(f"{site}/?{query}")
        expect(page.get_by_role("status")).to_contain_text("Checking it now")
        page.wait_for_timeout(300)
        url_after = page.url
        browser.close()
    return sent, url_after, site


def test_manifest_can_be_installed_and_receives_shares(site):
    import json
    import urllib.request

    manifest = json.load(urllib.request.urlopen(f"{site}/manifest.json"))
    sizes = {i["sizes"] for i in manifest["icons"] if i["type"] == "image/png"}
    assert {"192x192", "512x512"} <= sizes
    assert manifest["share_target"]["method"] == "GET"
    for icon in manifest["icons"]:
        assert urllib.request.urlopen(f"{site}{icon['src']}").status == 200


def test_shared_message_is_checked_automatically(site):
    message = "Your SBI account is blocked. Share OTP now"
    sent, url_after, base = open_shared(site, f"text={quote(message)}", "text")
    assert len(sent) == 1 and sent[0]["text"] == message
    assert url_after == base + "/"  # share parameters are removed from the address


def test_shared_bare_link_is_checked_as_a_link(site):
    sent, _, _ = open_shared(site, f"text={quote('http://sbi-kyc-update.top')}", "url")
    assert len(sent) == 1 and sent[0]["url"] == "http://sbi-kyc-update.top"


def test_paste_and_check_uses_the_copied_message(site):
    message = "Your SBI account is blocked. Share OTP now"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(permissions=["clipboard-read", "clipboard-write"])
        page = context.new_page()
        sent = []

        def capture(route):
            sent.append(route.request.post_data_json)
            route.fulfill(status=500, content_type="application/json", body='{"detail":"offline test"}')

        page.route("**/api/analyze/text", capture)
        page.goto(site)
        page.evaluate("text => navigator.clipboard.writeText(text)", message)
        page.get_by_role("button", name="Paste & check").click()
        page.wait_for_timeout(500)
        assert len(sent) == 1 and sent[0]["text"] == message

        page.evaluate("navigator.clipboard.writeText('')")
        page.get_by_role("button", name="Paste & check").click()
        expect(page.get_by_role("alert")).to_contain_text("Nothing copied yet")
        browser.close()
