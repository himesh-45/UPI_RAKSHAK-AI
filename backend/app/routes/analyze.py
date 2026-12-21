import io
import json
import logging
import re
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Request, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from ..database import get_db
from ..models.db_models import AnalysisHistory, Feedback
from ..models.schemas import (
    TextAnalysisRequest, UrlAnalysisRequest, SafetyReport, EvidenceItem,
    VpaAnalysisRequest, VpaAnalysisResponse,
    BatchAnalysisRequest, BatchAnalysisResponse,
    UserFeedbackRequest, UserFeedbackResponse
)
from ..detectors.nlp_classifier import nlp_classifier
from ..detectors.rule_engine import rule_engine
from ..detectors.url_scanner import url_scanner
from ..detectors.ocr_pipeline import ocr_pipeline
from ..core.vpa_verifier import vpa_verifier
from ..fusion.risk_engine import risk_engine
from ..core.masking import mask_sensitive_data
from ..core.security import sanitize_text, rate_limiter, MAX_FILE_SIZE_BYTES

router = APIRouter(prefix="/analyze", tags=["Threat Analysis"])

@router.post("/text", response_model=SafetyReport, dependencies=[Depends(rate_limiter)])
def analyze_text(req: TextAnalysisRequest, db: Session = Depends(get_db)):
    raw_text = req.text.strip()
    if not raw_text:
        raise HTTPException(status_code=400, detail="Text payload cannot be empty")

    # 1. Multi-Layer Detectors
    nlp_res = nlp_classifier.predict(raw_text)
    rule_res = rule_engine.evaluate(raw_text)
    url_res = url_scanner.scan_all_urls(raw_text)

    # 2. Risk Fusion Engine
    report = risk_engine.fuse(
        input_type="text",
        text=raw_text,
        nlp_result=nlp_res,
        rule_result=rule_res,
        url_results=url_res,
        language_override=req.language
    )

    # 3. Privacy Masking
    masked = mask_sensitive_data(raw_text)
    report.masked_input = masked

    # 4. Persistence (if user consented to history logging)
    if req.save_history:
        data_src = getattr(req, "data_source", "live_user") or "live_user"
        record = AnalysisHistory(
            input_type="text",
            raw_input_masked=masked,
            verdict=report.verdict,
            risk_score=report.risk_score,
            detected_category=report.detected_category,
            language=report.language,
            evidence_json=json.dumps([e.model_dump() for e in report.evidence]),
            actions_json=json.dumps(report.recommended_actions),
            is_simulated=False,
            data_source=data_src
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        report.id = record.id

    return report

@router.post("/url", response_model=SafetyReport, dependencies=[Depends(rate_limiter)])
def analyze_url(req: UrlAnalysisRequest, db: Session = Depends(get_db)):
    url = req.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL cannot be empty")

    # Static analysis
    url_res = [url_scanner.analyze_url(url)]
    rule_res = rule_engine.evaluate(url)
    nlp_res = nlp_classifier.predict(url)

    report = risk_engine.fuse(
        input_type="url",
        text=url,
        nlp_result=nlp_res,
        rule_result=rule_res,
        url_results=url_res,
        language_override=req.language
    )

    masked = mask_sensitive_data(url)
    report.masked_input = masked

    if req.save_history:
        data_src = getattr(req, "data_source", "live_user") or "live_user"
        record = AnalysisHistory(
            input_type="url",
            raw_input_masked=masked,
            verdict=report.verdict,
            risk_score=report.risk_score,
            detected_category=report.detected_category,
            language=report.language,
            evidence_json=json.dumps([e.model_dump() for e in report.evidence]),
            actions_json=json.dumps(report.recommended_actions),
            is_simulated=False,
            data_source=data_src
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        report.id = record.id

    return report

ALLOWED_IMAGE_FORMATS = {"PNG": "PNG", "JPEG": "JPEG", "WEBP": "WEBP"}
MIN_READABLE_CHARACTERS = 12   # fewer letters/digits than this is not enough to judge a screenshot
MAX_IMAGE_PIXELS = 40_000_000  # refuse absurdly large images instead of exhausting memory


def _sniff_image(image_bytes: bytes):
    """Returns (format, width, height) from the file's real content, or None if it is not an image."""
    from PIL import Image
    try:
        with Image.open(io.BytesIO(image_bytes)) as im:
            return im.format, im.width, im.height
    except Exception:
        return None


def _run_image_analysis(image_bytes: bytes, filename: str, language: str):
    """The slow part (OCR plus detectors). Runs in a worker thread so the server stays responsive."""
    ocr_res = ocr_pipeline.process_image(image_bytes)
    if not ocr_res["success"]:
        return ocr_res, None, None

    combined_text = ocr_res["combined_text"]
    qr_analysis = ocr_res.get("qr_analysis")
    nlp_res = nlp_classifier.predict(combined_text) if combined_text else {"category": "legitimate", "confidence": 0.5, "language": "en"}
    rule_res = rule_engine.evaluate(combined_text) if combined_text else {"matched_rules": [], "rule_score": 0.0, "hard_override_high_risk": False}
    url_res = url_scanner.scan_all_urls(combined_text)

    report = risk_engine.fuse(
        input_type="image",
        text=combined_text,
        nlp_result=nlp_res,
        rule_result=rule_res,
        url_results=url_res,
        qr_result=qr_analysis,
        ocr_result=ocr_res,
        language_override=language
    )
    return ocr_res, report, combined_text


def _image_analysis_info(ocr_res: dict, combined_text: str) -> dict:
    """Describes what was really read from the image, so the user can see the basis of the verdict."""
    readable = len(re.findall(r"[^\W_]", ocr_res.get("ocr_text") or "", flags=re.UNICODE))
    qr_found = bool(ocr_res.get("has_qr"))
    if not qr_found and readable < MIN_READABLE_CHARACTERS:
        if not ocr_res.get("ocr_available"):
            status = "ocr_unavailable"
            message = ("This server cannot read text from images right now, so the screenshot could not be checked. "
                       "Paste the message text into the Message tab instead.")
        else:
            status = "insufficient_content"
            message = ("We could not read enough text or find a QR code in this image, so no judgement was made. "
                       "Try a sharper, uncropped screenshot, or paste the message text instead.")
    else:
        status = "analyzed"
        message = "Text and QR codes were read from your screenshot and checked with the same detectors used for pasted messages."
    entities = ocr_res.get("entities") or {}
    return {
        "status": status,
        "message": message,
        "method": "On-server OCR plus the pattern, link and QR detectors. No external AI vision model is used.",
        "ocr_engine": ocr_res.get("ocr_engine") or "none",
        "characters_read": readable,
        "qr_found": qr_found,
        "extracted_text": mask_sensitive_data((ocr_res.get("ocr_text") or "")[:1500]),
        "entities": {k: entities.get(k, []) for k in ("urls", "phone_numbers", "upi_vpas", "amounts", "keywords")},
    }


def _apply_qr_findings(report, qr, info: dict) -> None:
    """Makes the report say what the QR code really is, instead of whatever the text classifier guessed."""
    if not qr or not qr.get("has_qr"):
        return
    info["qr"] = {"content_type": qr.get("content_type"), "payment": qr.get("payment"), "score": qr.get("qr_score", 0)}
    payment = qr.get("payment")
    flagged = qr.get("qr_score", 0) >= 35

    if flagged and report.detected_category == "legitimate":
        # The classifier only saw the link text. The QR checks found the real problem.
        kinds = (payment or {}).get("kind")
        report.detected_category = "collect_request_fraud" if kinds == "collect" else "fake_upi_refund_cashback" if payment else "marketplace_qr_scam"
        report.recommended_actions = risk_engine.generate_actions(report.verdict, report.detected_category, {}, report.language)
        report.plain_language_explanation = risk_engine.generate_plain_explanation(
            report.verdict, report.risk_score, report.detected_category, report.evidence, report.language)

    if payment and not flagged and report.verdict == "SAFE":
        # The text classifier only saw a link and called it a "service notification"; that says nothing
        # useful about a QR, so replace it with what the QR checks actually found.
        report.evidence = [EvidenceItem(
            signal=f"Payment QR to {payment.get('payee_name') or payment.get('payee_vpa')}: no impersonation, deceptive note, look-alike handle or collect/mandate request found.",
            source_module="QR_PARSER", weight=0.0, severity="INFO")]
        report.recommended_actions = [
            "Check that the name your UPI app shows matches the person or shop you mean to pay.",
            "Confirm the amount before you enter your UPI PIN.",
            "Never enter your UPI PIN to receive money. Only paying needs a PIN.",
        ]
        amount = f"Rs. {payment['amount']} " if payment.get("amount") else ""
        who = payment.get("payee_name") or "the payee"
        report.plain_language_explanation = (
            f"This QR is a payment code. Scanning it sends {amount}to {who} ({payment.get('payee_vpa')}). "
            "We found no scam signs in the code itself, but a QR only ever sends money: before you pay, "
            "check that the name your UPI app shows is the person or shop you mean to pay. Never enter your UPI PIN to receive money."
        )


@router.post("/image", response_model=SafetyReport, dependencies=[Depends(rate_limiter)])
async def analyze_image(
    file: UploadFile = File(...),
    save_history: bool = Form(True),
    language: str = Form("auto"),
    data_source: str = Form("live_user"),
    db: Session = Depends(get_db)
):
    # Read at most one byte past the limit so a huge upload cannot fill memory.
    image_bytes = await file.read(MAX_FILE_SIZE_BYTES + 1)
    if len(image_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="File size exceeds maximum 5MB limit")
    if not image_bytes:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    # Judge the real file content, not only the type the browser declared (phones and
    # share sheets often send an empty or generic type for screenshots).
    sniffed = _sniff_image(image_bytes)
    if sniffed is None or sniffed[0] not in ALLOWED_IMAGE_FORMATS:
        declared = file.content_type or "unknown"
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format: {declared}. Allowed: PNG, JPEG, JPG, WEBP"
        )
    _, width, height = sniffed
    if width * height > MAX_IMAGE_PIXELS:
        raise HTTPException(status_code=400, detail="This image is too large to process. Please upload a normal screenshot.")

    try:
        ocr_res, report, combined_text = await run_in_threadpool(_run_image_analysis, image_bytes, file.filename or "", language)
    except Exception:
        logging.getLogger(__name__).exception("Screenshot analysis crashed")
        raise HTTPException(status_code=500, detail="The screenshot could not be analysed because of a server error. Please try again or paste the text instead.")
    if report is None:
        raise HTTPException(status_code=400, detail=ocr_res.get("error", "Image processing failed"))

    info = _image_analysis_info(ocr_res, combined_text)
    report.image_analysis = info
    _apply_qr_findings(report, ocr_res.get("qr_analysis"), info)

    if info["status"] != "analyzed":
        # Nothing readable: do not present "no scam signals" as a finding and do not log it.
        report.detected_category = "insufficient_content"
        report.risk_score = 0
        report.evidence = []
        report.recommended_actions = [
            "Take a clear, full screenshot of the message and upload it again.",
            "Or paste the message text into the Message tab.",
            "Do not act on the message until it has been checked.",
        ]
        report.plain_language_explanation = info["message"]
        report.masked_input = f"[Image: {mask_sensitive_data(file.filename or '')}] (nothing readable)"
        return report

    masked_summary = f"[Image: {mask_sensitive_data(file.filename or '')}] " + mask_sensitive_data(combined_text[:300])
    report.masked_input = masked_summary

    if save_history:
        record = AnalysisHistory(
            input_type="image",
            raw_input_masked=masked_summary,
            verdict=report.verdict,
            risk_score=report.risk_score,
            detected_category=report.detected_category,
            language=report.language,
            evidence_json=json.dumps([e.model_dump() for e in report.evidence]),
            actions_json=json.dumps(report.recommended_actions),
            is_simulated=False,
            data_source=data_source or "live_user"
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        report.id = record.id

    return report

@router.post("/vpa", response_model=VpaAnalysisResponse, dependencies=[Depends(rate_limiter)])
def analyze_vpa(req: VpaAnalysisRequest):
    """
    Analyzes a UPI VPA (UPI ID), checking handle provider validity,
    brand impersonation, collect request trick indicators, and high amount risks.
    """
    return vpa_verifier.analyze(
        vpa=req.vpa,
        payee_name=req.payee_name,
        amount=req.amount,
        is_collect=req.is_collect
    )

@router.post("/batch", response_model=BatchAnalysisResponse, dependencies=[Depends(rate_limiter)])
def analyze_batch(req: BatchAnalysisRequest, db: Session = Depends(get_db)):
    """
    Batch processes up to 50 text items concurrently, returning individual safety reports.
    """
    reports = []
    for item in req.items:
        raw_text = item.text.strip()
        if not raw_text:
            continue
        nlp_res = nlp_classifier.predict(raw_text)
        rule_res = rule_engine.evaluate(raw_text)
        url_res = url_scanner.scan_all_urls(raw_text)
        rep = risk_engine.fuse(
            input_type="text",
            text=raw_text,
            nlp_result=nlp_res,
            rule_result=rule_res,
            url_results=url_res,
            language_override=item.language
        )
        rep.masked_input = mask_sensitive_data(raw_text)
        reports.append(rep)

    return BatchAnalysisResponse(
        total_processed=len(reports),
        reports=reports
    )

@router.post("/feedback", response_model=UserFeedbackResponse, dependencies=[Depends(rate_limiter)])
def submit_feedback(req: UserFeedbackRequest, db: Session = Depends(get_db)):
    """
    Submits user correction/validation feedback for continuous improvement and retrain audits.
    """
    masked_text = mask_sensitive_data(req.input_text) if req.input_text else None
    feedback_record = Feedback(
        analysis_id=req.analysis_id,
        input_text_masked=masked_text,
        reported_verdict=req.reported_verdict,
        is_correct=req.is_correct,
        correct_category=req.correct_category,
        feedback_notes=mask_sensitive_data(req.feedback_notes)
    )
    db.add(feedback_record)
    db.commit()
    db.refresh(feedback_record)

    return UserFeedbackResponse(
        id=feedback_record.id,
        status="success",
        message="Feedback logged successfully. Thank you for making UPI Rakshak AI stronger."
    )
