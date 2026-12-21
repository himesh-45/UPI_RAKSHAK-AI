"""Real QR images through the real API: what a payment QR is, and whether it is a trap."""
import io

import pytest
import qrcode
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from backend.app.core.vpa_verifier import vpa_verifier
from backend.app.detectors.qr_scanner import qr_scanner
from backend.app.main import app

client = TestClient(app)


def qr_png(payload, box_size=10, border=4, scale=None):
    img = qrcode.make(payload, box_size=box_size, border=border).convert("RGB")
    if scale:
        img = img.resize((int(img.width * scale), int(img.height * scale)))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def check(png):
    r = client.post("/api/analyze/image", files={"file": ("qr.png", png, "image/png")}, data={"save_history": "false"})
    assert r.status_code == 200
    return r.json()


MERCHANT = "upi://pay?pa=sharmakirana@okicici&pn=Sharma%20Kirana%20Store&am=250&cu=INR&mc=5411"
PERSONAL = "upi://pay?pa=rahul.verma@okhdfcbank&pn=Rahul%20Verma&cu=INR"


@pytest.mark.parametrize("payload", [MERCHANT, PERSONAL])
def test_a_genuine_payment_qr_is_read_and_explained_not_just_called_safe(payload):
    d = check(qr_png(payload))
    assert d["verdict"] == "SAFE" and d["risk_score"] == 0
    info = d["image_analysis"]
    assert info["status"] == "analyzed" and info["qr_found"] is True
    pay = info["qr"]["payment"]
    assert pay["payee_vpa"] in payload and pay["kind"] == "pay"
    assert pay["payee_name"] in ("Sharma Kirana Store", "Rahul Verma")
    # says what scanning does and tells the user to check the name
    assert "sends" in d["plain_language_explanation"] and pay["payee_name"] in d["plain_language_explanation"]
    assert "check" in d["plain_language_explanation"].lower()
    assert len(d["evidence"]) == 1 and d["evidence"][0]["source_module"] == "QR_PARSER"   # no "service notification" noise
    assert "UPI PIN" in " ".join(d["recommended_actions"])


@pytest.mark.parametrize("payload,expect", [
    ("upi://pay?pa=9876543210@ybl&pn=SBI%20Refund%20Desk&am=4999&tn=cashback%20refund", "Deceptive QR Payment Lure"),
    ("tez://upi/pay?pa=sbi-refund@ybl&pn=SBI%20Refund&am=9999&tn=refund", "Deceptive QR Payment Lure"),
    ("phonepe://pay?pa=win-lottery@paytm&pn=KBC%20Lottery&am=5000&tn=prize", "Deceptive QR Payment Lure"),
    ("UPI://PAY?pa=sbi-helpline@ybl&pn=SBI%20Helpline&am=15000&tn=KYC%20unblock", "Impersonation"),
    ("upi://collect?pa=fraud-refund@ybl&pn=Refund&am=9999", "collect request"),
    ("upi://mandate?pa=shop@ybl&pn=Shop&am=9999&recur=monthly&tn=refund", "recurring auto-debit"),
    ("upi://pay?pa=shop@okhdfcbnk&pn=Shop", "Look-alike handle"),
    ("upi://pay?pn=Shop&am=100", "no usable payee"),
])
def test_scam_qr_codes_are_flagged_whatever_link_form_they_use(payload, expect):
    d = check(qr_png(payload))
    assert d["verdict"] in ("SUSPICIOUS", "HIGH RISK"), d["verdict"]
    assert any(expect.lower() in e["signal"].lower() for e in d["evidence"]), [e["signal"] for e in d["evidence"]]
    assert d["detected_category"] != "legitimate"          # no longer labelled legitimate
    assert d["recommended_actions"] and d["plain_language_explanation"]


def test_qr_that_links_to_a_phishing_site_is_flagged():
    d = check(qr_png("http://sbi-kyc-update.top/verify"))
    assert d["verdict"] == "HIGH RISK"


@pytest.mark.parametrize("kwargs", [
    {"box_size": 3, "border": 2},                 # small and tight
    {"box_size": 10, "border": 0},                # no quiet zone
    {"box_size": 10, "border": 4, "scale": 0.5},  # shrunk
    {"box_size": 6, "border": 4, "scale": 2.5},   # blown up
])
def test_qr_codes_are_found_at_awkward_sizes(kwargs):
    d = check(qr_png(MERCHANT, **kwargs))
    assert d["image_analysis"]["qr_found"] is True


def test_a_qr_inside_a_busy_screenshot_is_found():
    canvas = Image.new("RGB", (1080, 2000), (245, 245, 245))
    ImageDraw.Draw(canvas).text((40, 60), "Scan to pay shop", fill="black")
    canvas.paste(Image.open(io.BytesIO(qr_png("upi://pay?pa=sbi-refund@ybl&pn=SBI%20Refund&tn=refund", box_size=8))), (250, 500))
    buf = io.BytesIO()
    canvas.save(buf, "PNG")
    d = check(buf.getvalue())
    assert d["image_analysis"]["qr_found"] and d["verdict"] in ("SUSPICIOUS", "HIGH RISK")


def test_bharat_qr_merchant_codes_are_read():
    def tlv(tag, value):
        return f"{tag}{len(value):02d}{value}"

    payload = ("000201" + "010211" + tlv("26", tlv("00", "A000000677010111") + tlv("01", "sharmakirana@okicici"))
               + tlv("52", "5411") + tlv("53", "356") + tlv("54", "250.00") + tlv("58", "IN")
               + tlv("59", "Sharma Kirana") + tlv("60", "Delhi") + "6304ABCD")
    analysis = qr_scanner.analyze_qr_payload(payload)
    assert analysis["payment"]["payee_name"] == "Sharma Kirana"
    assert analysis["payment"]["payee_vpa"] == "sharmakirana@okicici"
    assert analysis["payment"]["amount"] == "250.00" and analysis["qr_score"] == 0.0


def test_a_qr_without_any_payment_or_link_is_not_called_a_scam():
    d = check(qr_png("WIFI:T:WPA;S:HomeNet;P:secret123;;"))
    assert d["verdict"] == "SAFE" and d["image_analysis"]["qr"]["payment"] is None


# ---- UPI ID tab: payment request scoring

def test_a_plain_payment_id_has_no_indicators():
    r = vpa_verifier.analyze("rahul@okhdfcbank", amount=450)
    assert r.verdict == "NO INDICATORS" and r.risk_score == 0


def test_a_collect_request_is_cautioned_in_proportion_not_a_flat_65():
    small = vpa_verifier.analyze("rahul@okhdfcbank", amount=450, is_collect=True)
    large = vpa_verifier.analyze("rahul@okhdfcbank", amount=12000, is_collect=True)
    trap = vpa_verifier.analyze("sbi-support@ybl", payee_name="SBI Support", amount=10000, is_collect=True)
    assert small.risk_score == 45 and small.verdict == "SUSPICIOUS"
    assert large.risk_score == 60 and large.risk_score > small.risk_score
    assert trap.verdict == "HIGH RISK" and trap.risk_score >= 70
    assert any("started this payment yourself" in r for r in small.reasons)
