import re
import urllib.parse
from typing import Dict, Any, Optional, List
import cv2
import numpy as np
from PIL import Image
import io
from .url_scanner import url_scanner
try:
    from ..core.vpa_verifier import PSP_HANDLES, SUSPICIOUS_HANDLE_PREFIXES, check_format, _near_known_handle as near_known_handle
except (ImportError, ValueError):
    from backend.app.core.vpa_verifier import PSP_HANDLES, SUSPICIOUS_HANDLE_PREFIXES, check_format, _near_known_handle as near_known_handle

INSTITUTIONAL_KEYWORDS = [
    "bank", "support", "care", "electricity", "bill", "official", "gov",
    "refund", "power", "helpdesk", "gpay", "google pay", "phonepe", "paytm", "reward", "cashback"
]
PERSONAL_PSP_HANDLES_BARE = {"okhdfcbank", "okaxis", "okicici", "oksbi", "ybl", "ibl", "axl", "paytm"}
PERSONAL_PSP_HANDLES = ["@okhdfcbank", "@okaxis", "@okicici", "@oksbi", "@ybl", "@ibl", "@axl", "@paytm"]

class QRScanner:
    """
    Decodes QR codes without executing or visiting payloads.
    Parses UPI payment URIs (upi://pay) and flags payment anomalies.
    """

    def __init__(self):
        self.detector = cv2.QRCodeDetector()
        self.detectors = [self.detector]
        try:
            self.detectors.append(cv2.QRCodeDetectorAruco())
        except Exception:
            pass

    def _to_bgr(self, image_input):
        if isinstance(image_input, bytes):
            return cv2.imdecode(np.frombuffer(image_input, np.uint8), cv2.IMREAD_COLOR)
        if isinstance(image_input, Image.Image):
            return cv2.cvtColor(np.array(image_input.convert("RGB"), dtype=np.uint8), cv2.COLOR_RGB2BGR)
        if isinstance(image_input, np.ndarray):
            if image_input.dtype == bool:
                img = (image_input * 255).astype(np.uint8)
                return cv2.cvtColor(img, cv2.COLOR_GRAY2BGR) if len(img.shape) == 2 else img
            return image_input
        return None

    def _try_decode(self, img) -> Optional[str]:
        """One attempt with every detector OpenCV offers; returns the first payload read."""
        for detector in self.detectors:
            try:
                text, _, _ = detector.detectAndDecode(img)
                if text:
                    return text.strip()
            except Exception:
                continue
        try:
            ok, texts, _, _ = self.detectors[0].detectAndDecodeMulti(img)
            if ok:
                for text in texts:
                    if text:
                        return text.strip()
        except Exception:
            pass
        return None

    def decode_qr(self, image_input) -> Optional[str]:
        """
        Reads a QR code from a photo or screenshot. OpenCV's detector is sensitive to size,
        margins and contrast, so the image is retried in several forms before giving up.
        Supports PIL.Image, numpy ndarray, or raw bytes.
        """
        try:
            img = self._to_bgr(image_input)
            if img is None:
                return None
            height, width = img.shape[:2]
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            enhanced = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
            _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

            def padded(m, border=None):
                border = border or max(20, min(m.shape[:2]) // 8)
                return cv2.copyMakeBorder(m, border, border, border, border, cv2.BORDER_CONSTANT, value=255 if m.ndim == 2 else (255, 255, 255))

            candidates = [img, padded(img), enhanced, otsu, padded(otsu)]
            if max(height, width) < 900:
                candidates.append(cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
                candidates.append(cv2.resize(padded(img), None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST))
            if max(height, width) > 1200:
                scale = 1200 / max(height, width)
                candidates.append(cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA))
            candidates.append(cv2.bitwise_not(gray))   # light-on-dark codes
            for candidate in candidates:
                text = self._try_decode(candidate)
                if text:
                    return text
            return None
        except Exception as e:
            print(f"[QRScanner Error] {e}")
            return None

    # Payment links: the standard upi:// form and the app-specific forms that also appear in QR codes.
    _PAYMENT_LINK = re.compile(r"^(?:upi|tez|gpay|phonepe|paytmmp|paytm|bhim|bhimupi|credpay|amazonpay|whatsapp|mobikwik)://", re.I)

    def parse_upi_uri(self, uri: str) -> Dict[str, Any]:
        """
        Parses a UPI payment link: pa (payee address), pn (name), am (amount), cu, tn (note),
        mc (merchant code). Works for upi://pay, upi://collect, upi://mandate and the app forms.
        """
        text = (uri or "").strip()
        if not self._PAYMENT_LINK.match(text):
            return {"is_upi": False, "raw_uri": uri}

        parsed = urllib.parse.urlparse(text)
        query_dict = urllib.parse.parse_qs(parsed.query)
        # The standard upi:// link is a payment link even if the payee is missing (that is itself a red flag).
        if "pa" not in {k.lower() for k in query_dict} and not text.lower().startswith("upi://"):
            return {"is_upi": False, "raw_uri": uri}
        query_dict = {k.lower(): v for k, v in query_dict.items()}

        def first(key, default=""):
            return (query_dict.get(key) or [default])[0].strip()

        action = (parsed.netloc + parsed.path).lower()
        kind = "collect" if "collect" in action else "mandate" if "mandate" in action else "pay"
        return {
            "is_upi": True,
            "raw_uri": uri,
            "kind": kind,
            "pa": first("pa"),
            "pn": first("pn"),
            "am": first("am"),
            "cu": first("cu", "INR"),
            "tn": first("tn"),
            "mc": first("mc"),
            "mode": first("mode"),
        }

    @staticmethod
    def _tlv(data: str):
        """Walks EMV tag-length-value data: 2-digit tag, 2-digit length, then the value."""
        i = 0
        while i + 4 <= len(data):
            tag, length = data[i:i + 2], data[i + 2:i + 4]
            if not length.isdigit():
                return
            end = i + 4 + int(length)
            if end > len(data):
                return
            yield tag, data[i + 4:end]
            i = end

    def _parse_bharat_qr(self, payload: str) -> Optional[Dict[str, Any]]:
        """Merchant QR in the BharatQR/EMV format (starts with 000201): finds the UPI ID, name and amount."""
        if not payload.startswith("000201"):
            return None
        vpa, name, amount = "", "", ""
        for tag, value in self._tlv(payload):
            if 26 <= int(tag) <= 51 and not vpa:
                for _, inner in self._tlv(value):
                    found = re.search(r"[A-Za-z0-9._-]{2,50}@[A-Za-z][A-Za-z0-9]{1,29}", inner)
                    if found:
                        vpa = found.group(0)
                        break
            elif tag == "59":
                name = value.strip()
            elif tag == "54":
                amount = value.strip()
        return {"is_upi": True, "raw_uri": payload, "kind": "pay", "pa": vpa, "pn": name,
                "am": amount, "cu": "INR", "tn": "", "mc": "", "mode": "bharatqr"}

    @staticmethod
    def _signal(text: str, weight: float, severity: str) -> Dict[str, Any]:
        return {"signal": text, "source_module": "QR_PARSER", "weight": weight, "severity": severity}

    def _analyze_payment(self, d: Dict[str, Any]):
        """Looks for the signs that a payment QR is a trap. Returns (score, signals, summary)."""
        signals: List[Dict[str, Any]] = []
        score = 0.0
        kind, pa, pn, am, tn = d["kind"], d["pa"], d["pn"], d["am"], d["tn"]
        username, _, handle = pa.lower().partition("@")

        summary = {
            "kind": kind,
            "payee_name": pn,
            "payee_vpa": pa,
            "amount": am,
            "note": tn,
            "provider": PSP_HANDLES.get(handle, ""),
        }

        problem = check_format(pa)
        if problem:
            score += 40.0
            signals.append(self._signal(f"The QR has no usable payee UPI ID ('{pa or 'missing'}'): {problem} A genuine payment QR always names who gets the money.", 40.0, "HIGH"))

        # Payee name claims an official entity but the money goes to a personal handle
        pn_lower = pn.lower()
        claims_institution = any(kw in pn_lower for kw in INSTITUTIONAL_KEYWORDS)
        has_personal_handle = any(pa.lower().endswith(h) for h in PERSONAL_PSP_HANDLES)
        digits_in_pa = len(re.findall(r"\d", username))
        if claims_institution and (has_personal_handle or digits_in_pa >= 4):
            score += 45.0
            signals.append(self._signal(f"Payee Name & VPA Mismatch: QR claims payee name '{pn}', but destination VPA '{pa}' belongs to an unverified personal handle.", 45.0, "CRITICAL"))
        elif not problem:
            # An official-sounding word in the ID itself, on a personal handle (e.g. sbi-refund@ybl)
            hits = [kw for kw in SUSPICIOUS_HANDLE_PREFIXES if kw in username]
            if hits and handle in PERSONAL_PSP_HANDLES_BARE:
                score += 45.0
                signals.append(self._signal(f"Institutional Brand Impersonation: the UPI ID '{pa}' contains '{hits[0]}' but is a personal-app handle (@{handle}). Real organisations are paid through verified merchant IDs.", 45.0, "CRITICAL"))

        lookalike = None if problem else near_known_handle(handle)
        if lookalike:
            score += 35.0
            signals.append(self._signal(f"Look-alike handle: @{handle} is one character away from the well-known @{lookalike}.", 35.0, "HIGH"))

        # A lure in the note: scanning a QR only ever sends money
        matched = [w for w in ["refund", "cashback", "reward", "lottery", "prize", "kyc", "claim", "bonus", "unblock"] if w in tn.lower()]
        if matched:
            score += 50.0
            signals.append(self._signal(f"Deceptive QR Payment Lure: Note claims '{tn}'. Scanning a QR code ALWAYS sends money; you can NEVER receive refunds or cashback by scanning a QR.", 50.0, "CRITICAL"))

        if kind == "collect":
            score += 45.0
            signals.append(self._signal("This QR is a collect request: it asks you to approve a payment OUT of your account. Receiving money never needs your approval or UPI PIN.", 45.0, "HIGH"))
        elif kind == "mandate":
            score += 35.0
            signals.append(self._signal("This QR sets up a recurring auto-debit (mandate). It can take money from you repeatedly. Only approve one for a service you chose yourself.", 35.0, "HIGH"))

        if am:
            try:
                amount_val = float(am)
                if amount_val >= 2000.0:
                    score += 30.0
                    signals.append(self._signal(f"Pre-filled High Payment Amount: QR code pre-authorizes Rs. {amount_val:,.2f} transfer.", 30.0, "HIGH"))
            except ValueError:
                signals.append(self._signal(f"The amount in the QR ('{am}') is not a valid number.", 15.0, "MEDIUM"))
                score += 15.0
        return score, signals, summary

    def analyze_qr_payload(self, payload: str) -> Dict[str, Any]:
        if not payload:
            return {"has_qr": False, "payload": "", "qr_score": 0.0, "signals": [], "upi_details": None, "payment": None, "content_type": "none"}

        payload = payload.strip()
        signals: List[Dict[str, Any]] = []
        score = 0.0
        upi_details = None
        payment = None
        content_type = "text"

        details = self.parse_upi_uri(payload)
        if not details["is_upi"]:
            details = self._parse_bharat_qr(payload) or details

        if details["is_upi"]:
            upi_details = details
            content_type = "upi_" + details["kind"]
            score, signals, payment = self._analyze_payment(details)

        elif re.match(r"(?i)^https?://", payload):
            content_type = "url"
            url_res = url_scanner.analyze_url(payload)
            score = url_res["url_score"]
            signals = [self._signal(f"QR Code Encodes URL: {s['signal']}", s["weight"], s["severity"]) for s in url_res["signals"]]

        else:
            # Plain text. Check any link hidden in it, and wording that asks for credentials.
            for url in url_scanner.extract_urls(payload)[:3]:
                url_res = url_scanner.analyze_url(url)
                if url_res["url_score"] > score:
                    score = url_res["url_score"]
                    signals = [self._signal(f"QR text contains a link: {s['signal']}", s["weight"], s["severity"]) for s in url_res["signals"]]
            if any(kw in payload.lower() for kw in ["pin", "otp", "blocked", "kyc"]):
                score += 30.0
                signals.append(self._signal(f"Suspicious QR Text Content: QR contains text referencing payment credentials or blocks: '{payload[:60]}...'", 30.0, "MEDIUM"))

        return {
            "has_qr": True,
            "payload": payload,
            "qr_score": max(0.0, min(100.0, score)),
            "signals": signals,
            "upi_details": upi_details,
            "payment": payment,
            "content_type": content_type,
        }

qr_scanner = QRScanner()
