import json
import os
import threading
from contextlib import contextmanager
from http.server import HTTPServer

import pytest
from playwright.sync_api import sync_playwright, expect

from backend.tests.test_playwright_theme_contrast import SpaHandler

FAKE_MIC = """
window.__langs = [];
class FakeRecognition {
  start() {
    window.__langs.push(this.lang);
    setTimeout(() => {
      if (window.__micError) { this.onerror && this.onerror({ error: window.__micError }); this.onend && this.onend(); return; }
      this.onstart && this.onstart();
      const heard = window.__heard || 'hello';
      const make = (final) => ({ results: [Object.assign([{ transcript: heard }], { isFinal: final })] });
      setTimeout(() => this.onresult && this.onresult(make(false)), 20);
      setTimeout(() => { this.onresult && this.onresult(make(true)); this.onend && this.onend(); }, 60);
    }, 10);
  }
  stop() { this.onend && this.onend(); }
  abort() {}
}
window.SpeechRecognition = FakeRecognition;
window.webkitSpeechRecognition = FakeRecognition;
"""

NAV_ASSISTANT = {"en": "Assistant", "hi": "सहायक", "te": "అసిస్టెంట్"}
NO_MIC = "delete window.SpeechRecognition; delete window.webkitSpeechRecognition;"


def chat_reply(language="en", text="Here is some **guidance**. Call 1930."):
    return {"reply": text, "language": language, "verdict": None, "risk_score": None, "citations": [],
            "recommended_actions": [], "intent": "HELP", "quick_replies": [], "action_buttons": []}


@pytest.fixture()
def site():
    if not os.path.exists("frontend/dist"):
        pytest.skip("frontend/dist does not exist. Run npm run build first.")
    server = HTTPServer(("127.0.0.1", 0), SpaHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@contextmanager
def assistant(site, lang="en", width=1100, height=900, init="", delay=0.0, reply_language=None):
    sent = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        page.add_init_script(f"localStorage.setItem('upi_rakshak_lang','{lang}');")
        page.add_init_script(init or FAKE_MIC)
        if delay:  # a slow server, simulated in the page so the test can keep typing meanwhile
            page.add_init_script(
                "const f = window.fetch; window.fetch = (u, o) => String(u).includes('/assistant/chat')"
                f" ? new Promise(r => setTimeout(r, {int(delay * 1000)})).then(() => f(u, o)) : f(u, o);")

        def handle(route):
            sent.append(route.request.post_data_json)
            route.fulfill(status=200, content_type="application/json",
                          body=json.dumps(chat_reply(reply_language or sent[-1]["language"])))

        page.route("**/api/assistant/chat", handle)
        page.goto(site)
        page.get_by_role("button", name=NAV_ASSISTANT[lang]).first.click()
        page.locator("textarea").first.wait_for()
        try:
            yield page, sent
        finally:
            browser.close()


def test_elder_mode_is_gone_and_no_empty_gap_is_left(site):
    with assistant(site) as (page, _):
        expect(page.get_by_text("Elder Mode")).to_have_count(0)
        expect(page.get_by_text("Read Aloud")).to_have_count(0)
        # the chat area starts directly under the header, with no leftover empty block
        header_bottom = page.locator("header").last.bounding_box()
        chat = page.get_by_role("log").bounding_box()
        assert chat["y"] - (header_bottom["y"] + header_bottom["height"]) < 140


def test_language_dropdown_controls_voice_input_and_assistant_language(site):
    expected = {"en": "en-IN", "hi": "hi-IN", "te": "te-IN"}
    with assistant(site) as (page, sent):
        select = page.locator("select[aria-label='Language']")
        for lang, code in expected.items():
            select.select_option(lang)
            page.evaluate("window.__heard = 'check this'")
            page.locator("button[aria-pressed]").click()
            page.wait_for_function(f"window.__langs.at(-1) === '{code}'")
            expect(page.locator("textarea").first).to_have_value("check this")
            page.locator("textarea").first.press("Enter")
            page.wait_for_timeout(300)
            assert sent[-1]["language"] == lang and sent[-1]["message"] == "check this"
        assert page.evaluate("window.__langs") == ["en-IN", "hi-IN", "te-IN"]


def test_speech_is_added_to_text_already_typed(site):
    with assistant(site) as (page, _):
        box = page.locator("textarea").first
        box.fill("I got a call.")
        page.evaluate("window.__heard = 'He asked for my OTP'")
        page.locator("button[aria-pressed]").click()
        expect(box).to_have_value("I got a call. He asked for my OTP")


@pytest.mark.parametrize("lang,fragment", [("en", "not supported"), ("hi", "उपलब्ध नहीं"), ("te", "వాయిస్ ఇన్‌పుట్ లేదు")])
def test_unsupported_browser_explains_instead_of_failing(site, lang, fragment):
    with assistant(site, lang=lang, init=NO_MIC) as (page, _):
        page.locator("button[aria-pressed]").click()
        expect(page.get_by_role("status").filter(has_text=fragment)).to_be_visible()


def test_blocked_microphone_is_reported(site):
    with assistant(site, init="window.__micError='not-allowed';" + FAKE_MIC) as (page, _):
        page.locator("button[aria-pressed]").click()
        expect(page.get_by_role("status").filter(has_text="Microphone access is blocked")).to_be_visible()


def test_input_grows_with_text_then_scrolls_and_keys_work(site):
    with assistant(site) as (page, sent):
        box = page.locator("textarea").first
        start = box.bounding_box()["height"]
        box.fill("\n".join(f"line {i}" for i in range(4)))
        grown = box.bounding_box()["height"]
        assert grown > start
        box.fill("\n".join(f"line {i}" for i in range(40)))
        capped = box.bounding_box()["height"]
        assert capped <= 205 and box.evaluate("e => e.scrollHeight > e.clientHeight")

        box.fill("first")
        box.press("Shift+Enter")
        box.type("second")
        expect(box).to_have_value("first\nsecond")   # Shift+Enter makes a new line
        assert sent == []
        box.press("Enter")                           # Enter sends
        page.wait_for_timeout(300)
        assert [m["message"] for m in sent] == ["first\nsecond"]
        expect(box).to_have_value("")


def test_a_message_cannot_be_sent_twice_while_waiting(site):
    with assistant(site, delay=1.0) as (page, sent):
        box = page.locator("textarea").first
        box.fill("How can I report UPI fraud?")
        box.press("Enter")
        box.fill("How can I report UPI fraud?")
        box.press("Enter")
        send = page.get_by_role("button", name="Send message")
        expect(send).to_be_disabled()
        expect(page.get_by_text("Here is some")).to_be_visible(timeout=5000)
        assert len(sent) == 1


@pytest.mark.parametrize("width", [320, 375, 768])
def test_composer_fits_small_screens(site, width):
    with assistant(site, width=width, height=800) as (page, _):
        page.locator("textarea").first.fill("a long question " * 30)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        for locator in (page.locator("select[aria-label='Language']"), page.locator("button[aria-pressed]"),
                        page.get_by_role("button", name="Send message"), page.get_by_role("button", name="Attach screenshot or message text")):
            box = locator.bounding_box()
            assert box["width"] >= 40 and box["height"] >= 40
            assert 0 <= box["x"] and box["x"] + box["width"] <= width


def test_answers_can_be_read_aloud_in_their_language(site):
    spy = FAKE_MIC + """
    window.__spoken = [];
    window.speechSynthesis.getVoices = () => [];
    window.speechSynthesis.speak = (u) => { window.__spoken.push([u.lang, u.text]);
      setTimeout(() => { u.onstart && u.onstart(); setTimeout(() => u.onend && u.onend(), 10); }, 5); };
    """
    with assistant(site, lang="te", init=spy, reply_language="te") as (page, _):
        box = page.locator("textarea").first
        box.fill("UPI మోసాన్ని ఎలా ఫిర్యాదు చేయాలి?")
        box.press("Enter")
        page.get_by_role("button", name="Read this answer aloud").wait_for()
        page.get_by_role("button", name="Read this answer aloud").click()
        page.wait_for_function("window.__spoken.length >= 2")   # read one sentence at a time
        spoken = page.evaluate("window.__spoken")
        text = " ".join(t for _, t in spoken)
        assert {lang for lang, _ in spoken} == {"te-IN"}
        assert "guidance" in text and "1930" in text and "**" not in text


def test_background_is_the_gradient_and_stays_behind_the_content(site):
    with assistant(site) as (page, _):
        info = page.evaluate("""() => {
          const bg = [...document.querySelectorAll('div')].find(d => getComputedStyle(d).backgroundImage.includes('radial-gradient') && d.parentElement.className.includes('-z-10'));
          const wrap = bg.parentElement; const s = getComputedStyle(wrap);
          return { z: s.zIndex, pe: s.pointerEvents, pos: s.position, w: bg.getBoundingClientRect().width };
        }""")
        assert info["pos"] == "fixed" and info["pe"] == "none" and int(info["z"]) < 0 and info["w"] >= 1000
        # content stays clickable and readable on top of it
        page.locator("textarea").first.fill("still works")
