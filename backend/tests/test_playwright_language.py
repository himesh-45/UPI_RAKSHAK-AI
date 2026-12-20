import os
import threading
from http.server import HTTPServer

import pytest
from playwright.sync_api import sync_playwright, expect

from backend.tests.test_playwright_theme_contrast import SpaHandler


def test_language_switch_translates_and_restores_screen_text():
    """Hindi/Telugu replace text that components hard-code in English."""
    if not os.path.exists("frontend/dist"):
        pytest.skip("frontend/dist does not exist. Run npm run build first.")

    server = HTTPServer(("127.0.0.1", 0), SpaHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(f"http://127.0.0.1:{server.server_port}")
            header = page.locator("header")

            def choose(label):
                header.get_by_role("button", name=label).first.click()

            footer = page.locator("footer")
            expect(footer).to_contain_text("How we compare to a chatbot")

            choose("Switch to Telugu")
            expect(footer).to_contain_text("చాట్‌బాట్‌తో మా పోలిక")
            expect(header).to_contain_text("డిజిటల్ అరెస్ట్")

            choose("Switch to Hindi")
            expect(footer).to_contain_text("चैटबॉट से हमारी तुलना")

            choose("Switch to English")
            expect(footer).to_contain_text("How we compare to a chatbot")
            expect(header).to_contain_text("Digital Arrest")
            browser.close()
    finally:
        server.shutdown()
