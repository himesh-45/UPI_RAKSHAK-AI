import json
import os
from contextlib import contextmanager
import threading
from http.server import HTTPServer
from urllib.parse import parse_qs, urlparse

import pytest
from playwright.sync_api import sync_playwright, expect

from backend.tests.test_playwright_theme_contrast import SpaHandler


def fake_report(category, verdict="HIGH RISK", signal="UPI Collect Fraud Rule: Receiving money NEVER requires entering a PIN."):
    return {
        "id": 7, "verdict": verdict, "risk_score": 88, "confidence": 0.9, "language": "en",
        "detected_category": category, "plain_language_explanation": "Looks like a trick.",
        "evidence": [{"signal": signal, "source_module": "RULE_SAFETY_LAYER", "weight": 45, "severity": "CRITICAL"}],
        "recommended_actions": ["Do not approve the request."], "highlight_spans": [], "waterfall": [],
        "citations": [], "disclaimer": "Prototype.", "masked_input": "test",
        "scam_story": None, "prefilled_1930_summary": None,
    }


@pytest.fixture()
def site():
    if not os.path.exists("frontend/dist"):
        pytest.skip("frontend/dist does not exist. Run npm run build first.")
    server = HTTPServer(("127.0.0.1", 0), SpaHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


SPEECH_RECORDER = """
window.__spoken = [];
window.speechSynthesis.getVoices = () => [];  // like Android, which often lists none
window.speechSynthesis.speak = (u) => { window.__spoken.push([u.lang, u.text]); setTimeout(() => { u.onstart && u.onstart(); setTimeout(() => u.onend && u.onend(), 20); }, 10); };
"""


@contextmanager
def run_check(site, report, lang="en"):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1100, "height": 900})
        page.add_init_script(f"localStorage.setItem('upi_rakshak_lang','{lang}');")
        page.add_init_script("window.addEventListener('load', () => {" + SPEECH_RECORDER + "});")
        page.route("**/api/analyze/text", lambda r: r.fulfill(
            status=200, content_type="application/json", body=json.dumps(report)))
        page.goto(site)
        page.locator("textarea").first.fill("Accept the collect request to receive Rs 5000 cashback")
        page.locator("button.btn-gold-primary").first.click()
        try:
            yield page
        finally:
            browser.close()


def test_pin_warning_shown_for_collect_request_in_three_languages(site):
    expected = {"en": "Do not enter your PIN", "hi": "अपना PIN न डालें", "te": "మీ PIN ఎంటర్ చేయవద్దు"}
    for lang, title in expected.items():
        with run_check(site, fake_report("collect_request_fraud"), lang) as page:
            expect(page.get_by_role("alert").filter(has_text=title)).to_be_visible()


def test_no_pin_warning_for_other_scams_or_safe_results(site):
    for report in (fake_report("kyc_phishing", signal="Urgent KYC wording"),
                   fake_report("collect_request_fraud", verdict="SAFE")):
        with run_check(site, report) as page:
            expect(page.get_by_text("This looks like a scam").first).to_be_visible() if report["verdict"] != "SAFE" else page.wait_for_timeout(500)
            assert page.get_by_text("Do not enter your PIN").count() == 0


def test_listen_reads_the_result_in_the_chosen_language(site):
    with run_check(site, fake_report("collect_request_fraud"), "te") as page:
        page.get_by_role("button", name="వినండి").last.click()
        page.wait_for_function("window.__spoken.length > 0")
        spoken = page.evaluate("window.__spoken")
        assert {lang for lang, _ in spoken} == {"te-IN"}
        assert "PIN ఎంటర్ చేయవద్దు" in " ".join(text for _, text in spoken)


def test_warn_family_opens_whatsapp_without_the_message_text(site):
    with run_check(site, fake_report("collect_request_fraud"), "hi") as page:
        link = page.get_by_role("link", name="परिवार को चेतावनी भेजें")
        expect(link).to_be_visible()
        href = link.get_attribute("href")
        assert href.startswith("https://wa.me/?text=")
        text = parse_qs(urlparse(href).query)["text"][0]
        assert "1930" in text and site in text
        assert "cashback" not in text and "5000" not in text  # the checked message is not shared


def test_warn_family_is_hidden_for_safe_results(site):
    with run_check(site, fake_report("general", verdict="SAFE", signal="No strong signals")) as page:
        page.wait_for_timeout(600)
        assert page.get_by_role("link", name="Warn my family").count() == 0


def test_listen_explains_when_the_phone_has_no_voice_for_the_language(site):
    with run_check(site, fake_report("collect_request_fraud"), "te") as page:
        page.evaluate("window.speechSynthesis.getVoices = () => [{lang: 'en-US', name: 'English'}]")
        page.get_by_role("button", name="వినండి").last.click()
        expect(page.get_by_role("status").filter(has_text="తెలుగు వాయిస్ లేదు")).to_be_visible()
        assert page.evaluate("window.__spoken.length") == 0
        expect(page.get_by_role("button", name="వినండి").last).to_be_visible()  # button is usable again


def test_long_results_are_read_one_sentence_at_a_time(site):
    with run_check(site, fake_report("collect_request_fraud"), "en") as page:
        page.get_by_role("button", name="Listen").last.click()
        page.wait_for_function("window.__spoken.length >= 2")
        spoken = page.evaluate("window.__spoken")
        assert len(spoken) >= 2 and all(len(text) <= 200 for _, text in spoken)


def test_elder_mode_reads_the_real_result_not_a_greeting(site):
    with run_check(site, fake_report("collect_request_fraud"), "en") as page:
        page.get_by_role("button", name="Elder Mode: OFF").click()
        page.wait_for_function("window.__spoken.length > 0")
        spoken = " ".join(text for _, text in page.evaluate("window.__spoken"))
        assert "Do not approve the request" in spoken and "Hello. I am Rakshak" not in spoken
        assert page.get_by_role("button", name="Read Aloud").count() == 0  # one Listen button only
