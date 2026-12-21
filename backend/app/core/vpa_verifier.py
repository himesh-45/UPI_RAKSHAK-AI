import re
from typing import Dict, Any, List, Optional
try:
    from ..models.schemas import VpaAnalysisResponse
except (ImportError, ValueError):
    from backend.app.models.schemas import VpaAnalysisResponse

# Verified UPI PSP Handles
PSP_HANDLES = {
    "okhdfcbank": "Google Pay (HDFC Bank)",
    "okaxis": "Google Pay (Axis Bank)",
    "okicici": "Google Pay (ICICI Bank)",
    "oksbi": "Google Pay (State Bank of India)",
    "ybl": "PhonePe (Yes Bank)",
    "ibl": "PhonePe (ICICI Bank)",
    "axl": "PhonePe (Axis Bank)",
    "paytm": "Paytm Payments Bank",
    "upi": "BHIM / NPCI Official",
    "sbi": "SBI YONO / BHIM SBI",
    "icici": "iMobile (ICICI Bank)",
    "hdfcbank": "HDFC Bank MobileBanking",
    "axisbank": "Axis Mobile",
    "kotak": "Kotak 811",
    "pnb": "PNB ONE",
    "barodampay": "Bank of Baroda",
    "aubank": "AU Small Finance Bank",
    "federal": "FedMobile",
    "indus": "IndusInd Bank",
    "airtel": "Airtel Payments Bank",
    "jio": "Jio Payments Bank"
}

# Suspicious keywords in consumer handles that impersonate institutions
SUSPICIOUS_HANDLE_PREFIXES = [
    "sbi", "hdfc", "icici", "axis", "pnb", "rbi", "cybercrime", "police",
    "refund", "cashback", "customer", "care", "support", "helpline", "lottery",
    "kbc", "electricity", "bescom", "uppcl", "tsspdcl", "customs", "delivery"
]

# A UPI ID is "username@handle". The username may hold letters, digits, dot, hyphen
# and underscore (phone numbers are common). Handles are letters and digits.
# Providers are not restricted to the list above, which is only used to name them.
VPA_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,50}@[A-Za-z][A-Za-z0-9]{1,29}$")
MAX_VPA_LENGTH = 100


def check_format(vpa: str) -> Optional[str]:
    """Returns why the text is not a valid UPI ID, or None when the format is fine.
    This says nothing about whether the ID is safe."""
    text = (vpa or "").strip()
    if not text:
        return "Enter a UPI ID such as name@bank."
    if len(text) > MAX_VPA_LENGTH:
        return f"A UPI ID is at most {MAX_VPA_LENGTH} characters. This one is {len(text)}."
    if any(ch.isspace() for ch in text):
        return "A UPI ID cannot contain spaces."
    if text.count("@") != 1:
        return "A UPI ID has exactly one @, in the form name@bank."
    username, handle = text.split("@")
    if not username:
        return "The part before @ is missing."
    if not handle:
        return "The part after @ (the bank or app handle) is missing."
    if not VPA_PATTERN.match(text):
        if len(username) > 50:
            return "The part before @ is longer than 50 characters."
        if not re.fullmatch(r"[A-Za-z0-9._-]+", username):
            return "Before @ only letters, numbers, dot (.), hyphen (-) and underscore (_) are allowed."
        return "After @ only letters and numbers are allowed, starting with a letter (for example okhdfcbank)."
    return None


def _near_known_handle(handle: str) -> Optional[str]:
    """A handle one typo away from a well-known one, e.g. 'okhdfcbnk'."""
    if handle in PSP_HANDLES or len(handle) < 4:
        return None
    for known in PSP_HANDLES:
        if len(known) < 4 or abs(len(known) - len(handle)) > 1:
            continue
        if _edit_distance_is_one(handle, known):
            return known
    return None


def _edit_distance_is_one(a: str, b: str) -> bool:
    if a == b:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    for i in range(len(long_)):
        if long_[:i] + long_[i + 1:] == short:
            return True
    return False


class VpaVerifier:
    """
    Step 1 checks the format of a UPI ID. Step 2, only for well-formed IDs, looks for
    fraud indicators (impersonation, collect-request traps, name mismatch, large amounts).
    A well-formed ID is never reported as "safe": no indicators found is not a guarantee.
    """

    def analyze(
        self,
        vpa: str,
        payee_name: Optional[str] = "",
        amount: Optional[float] = None,
        is_collect: bool = False
    ) -> VpaAnalysisResponse:
        original = (vpa or "")
        vpa_clean = original.strip()

        # 1. Format check (not a threat verdict)
        problem = check_format(vpa_clean)
        if problem:
            shown = vpa_clean if len(vpa_clean) <= 60 else vpa_clean[:57] + "..."
            return VpaAnalysisResponse(
                vpa=shown,
                handle="",
                provider="Unknown",
                is_valid_format=False,
                is_collect_request=is_collect,
                risk_score=0,
                verdict="INVALID FORMAT",
                reasons=[problem],
                warning_notice="This is not a valid UPI ID, so no fraud check was run. Fix the ID and try again.",
                outcome="invalid_format",
                threat_analysis_performed=False,
            )

        username, handle = vpa_clean.lower().split("@")
        provider = PSP_HANDLES.get(handle, f"Handle @{handle} (not in our list of known apps and banks)")
        reasons: List[str] = []
        risk_score = 0

        # 2. Collect request: someone is asking YOU to pay. Genuine ones exist (a shop you are
        # paying), but fraudsters use them to make people approve money OUT, so it always warrants
        # care; how much depends on the other signals below, not on this alone.
        if is_collect:
            risk_score += 45
            reasons.append("This is a request for you to pay. Approve it only if you started this payment yourself and know who is asking.")
            reasons.append("Receiving money never needs approval or your UPI PIN. If someone says you must approve or enter a PIN to receive money, it is a scam.")
            if amount and amount >= 5000.0:
                risk_score += 15
                reasons.append(f"The request is for a large amount (Rs. {amount:,.0f}). Fraudsters ask for large sums in collect requests.")

        # 3. Institutional Impersonation Check in Username
        matched_impersonations = [kw for kw in SUSPICIOUS_HANDLE_PREFIXES if kw in username]
        is_retail_psp = handle in ["paytm", "ybl", "ibl", "axl", "okhdfcbank", "okaxis", "okicici", "oksbi"]

        if matched_impersonations and is_retail_psp:
            risk_score += 50
            reasons.append(
                f"Institutional Brand Impersonation: UPI ID username contains '{matched_impersonations[0]}', "
                f"but is hosted on a retail consumer handle (@{handle}). Legitimate institutions use verified corporate merchant IDs."
            )
        elif matched_impersonations:
            risk_score += 15
            reasons.append(
                f"The name contains '{matched_impersonations[0]}'. Confirm the payee through the bank's or company's own app or website."
            )

        # 4. Look-alike of a well-known handle
        lookalike = _near_known_handle(handle)
        if lookalike:
            risk_score += 35
            reasons.append(f"Look-alike handle: @{handle} is one character away from the well-known @{lookalike}. Check it was not mistyped or copied from a fake page.")

        # 5. Payee Name & VPA Mismatch
        if payee_name:
            clean_name = payee_name.lower().strip()
            if any(kw in clean_name for kw in ["sbi", "hdfc", "bank", "electricity", "support", "refund"]) and is_retail_psp:
                risk_score += 40
                reasons.append(
                    f"Payee Identity Mismatch: Display name '{payee_name}' claims to be an official service, "
                    f"but payment routes to personal handle '{vpa_clean}'."
                )

        # 6. High-Value Alert
        if amount and amount >= 25000.0:
            risk_score += 15
            reasons.append(f"High-Value Transaction: Amount of Rs. {amount:,.2f} exceeds standard peer-to-peer threshold.")

        capped_score = max(0, min(100, risk_score))
        if capped_score <= 34:
            verdict = "NO INDICATORS"
            outcome = "no_indicators"
            warning_notice = (
                "The format is valid and we found no suspicious indicators in the details you entered. "
                "That does not confirm the account is genuine. Check the payee name your UPI app shows before paying."
            )
        elif capped_score <= 69:
            verdict = "SUSPICIOUS"
            outcome = "indicators_found"
            warning_notice = "Caution: Anomalies detected in payment request. Confirm payee identity independently."
        else:
            verdict = "HIGH RISK"
            outcome = "indicators_found"
            warning_notice = "CRITICAL WARNING: High probability of digital payment fraud. Do NOT enter your UPI PIN."

        if provider.startswith("Handle @") and verdict == "NO INDICATORS":
            reasons.append("The handle is not in our list of well-known apps and banks. The list is not complete, so this alone is not a warning.")
        if not reasons:
            reasons.append(f"No impersonation, collect-request, name-mismatch or amount indicators found. Handle belongs to {provider}.")

        return VpaAnalysisResponse(
            vpa=vpa_clean,
            handle=handle,
            provider=provider,
            is_valid_format=True,
            is_collect_request=is_collect,
            risk_score=capped_score,
            verdict=verdict,
            reasons=reasons,
            warning_notice=warning_notice,
            outcome=outcome,
            threat_analysis_performed=True,
        )

vpa_verifier = VpaVerifier()
