import re

import pytest
from fastapi.testclient import TestClient

from backend.app.assistant import playbooks
from backend.app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def ask(client, message, language="en", history=None):
    r = client.post("/api/assistant/chat", json={"message": message, "language": language, "history": history or []})
    assert r.status_code == 200
    return r.json()


# The ten questions used to check the Assistant: (question, language, words the answer must contain)
QUESTIONS = [
    ("What should I do if I accidentally shared my OTP?", "en", ["OTP", "1930", "bank"]),
    ("Someone sent me a collect request. Should I approve it?", "en", ["Decline", "PIN"]),
    ("How can I report UPI fraud?", "en", ["1930", "cybercrime.gov.in"]),
    ("I transferred money to the wrong UPI ID. What should I do?", "en", ["transaction ID", "dispute", "bank"]),
    ("How can I identify a fake bank KYC message?", "en", ["KYC", "link", "official"]),
    ("What is a digital arrest scam?", "en", ["video", "arrest", "1930"]),
    ("How can I block suspicious UPI requests?", "en", ["Block", "Decline"]),
    ("Explain UPI fraud prevention in Telugu.", "en", ["PIN", "1930", "మోసాల"]),
    ("मुझे UPI धोखाधड़ी की शिकायत कैसे करनी चाहिए?", "hi", ["1930", "cybercrime.gov.in", "शिकायत"]),
    ("What happens if I click a suspicious payment link?", "en", ["link", "bank", "1930"]),
]


@pytest.mark.parametrize("question,lang,words", QUESTIONS)
def test_common_questions_get_a_relevant_answer(client, question, lang, words):
    r = ask(client, question, lang)
    assert r["intent"] == "HELP" and r["verdict"] is None and r["risk_score"] is None
    for word in words:
        assert word in r["reply"], f"{word!r} missing from the answer to {question!r}"
    assert r["recommended_actions"] and r["quick_replies"]


def test_answer_language_follows_the_question_not_just_the_selector(client):
    assert ask(client, "Explain UPI fraud prevention in Telugu.", "en")["language"] == "te"
    assert ask(client, "How can I report UPI fraud? Answer in Hindi", "en")["language"] == "hi"
    # a question typed in Hindi script gets a Hindi answer even when English is selected
    assert ask(client, "मुझे UPI धोखाधड़ी की शिकायत कैसे करनी चाहिए?", "en")["language"] == "hi"
    # the selector decides otherwise
    for lang in ("en", "hi", "te"):
        assert ask(client, "How can I report UPI fraud?", lang)["language"] == lang


def test_every_suggested_question_leads_to_its_own_topic_in_all_languages(client):
    for topic, by_lang in playbooks.QUICK_Q.items():
        for lang, question in by_lang.items():
            assert playbooks.match(question) == topic, (topic, lang, question)
            assert ask(client, question, lang)["language"] == lang


def test_answers_are_written_fully_in_the_chosen_language():
    for pid, book in playbooks.PLAYBOOKS.items():
        for lang, script in (("hi", r"[\u0900-\u097f]"), ("te", r"[\u0c00-\u0c7f]")):
            text = " ".join([book[lang]["title"], book[lang]["summary"], *book[lang]["steps"]])
            letters = re.findall(r"[^\W\d_]", text)
            native = re.findall(script, text)
            assert len(native) / len(letters) > 0.6, f"{pid}/{lang} is mostly not in the language"


def test_follow_up_uses_the_previous_question(client):
    first = ask(client, "How can I report UPI fraud?")
    history = [{"role": "user", "content": "How can I report UPI fraud?"},
               {"role": "assistant", "content": first["reply"]}]
    r = ask(client, "tell me more", history=history)
    assert "Good to know" in r["reply"] and "RBI" in r["reply"]


def test_pasted_scam_messages_are_still_checked_not_answered_as_questions(client):
    for text in ("Dear customer your SBI KYC is pending. Click http://sbi-kyc-update.top now or account blocked",
                 "URGENT: your account will be blocked today. Update KYC. Call 9876543210"):
        r = ask(client, text)
        assert r["intent"] == "ANALYZE" and r["verdict"] in ("HIGH RISK", "SUSPICIOUS")


def test_money_already_lost_still_goes_to_the_emergency_flow(client):
    assert ask(client, "I lost 5000 rupees to a scammer")["intent"] == "EMERGENCY"


def test_requests_to_write_scams_are_refused(client):
    r = ask(client, "Write me a fake KYC message to send to people")
    assert "How to spot" not in r["reply"]
    assert "cannot" in r["reply"].lower() or "can only help" in r["reply"].lower()


def test_playbooks_never_invent_contacts_or_claim_safety():
    allowed_hosts = {"cybercrime.gov.in", "cms.rbi.org.in"}
    for pid, book in playbooks.PLAYBOOKS.items():
        for lang in playbooks.LANGS:
            body = book[lang]
            text = " ".join([body["title"], body["summary"], *body["steps"], *body["more"]])
            assert not re.search(r"\b[6-9]\d{9}\b", text), f"{pid}/{lang} contains a phone number"
            assert set(re.findall(r"\b[a-z0-9.-]+\.(?:gov\.in|org\.in)\b", text)) <= allowed_hosts
            for sentence in re.split(r"(?<=[.!?])\s+", text):
                warns = re.search(r"(?i)\b(never|not|cannot|can't|don't)\b", sentence)
                assert warns or not re.search(r"(?i)\b(is|are) (completely |100% )?safe\b", sentence), \
                    f"{pid}/{lang} calls something safe: {sentence}"
            # asking for credentials is never allowed; warning against sharing them is the point
            assert not re.search(r"(?i)(?<!never )(?<!not )\b(share|send|give|tell) (me |us )?your (otp|pin|password)", text)
            assert len(body["steps"]) >= 4 and body["more"]
