"""
Reviewed safety playbooks for the most common questions about UPI fraud.

Why this exists: the knowledge base is retrieved by keyword similarity, which sent some
common questions to unrelated articles (for example "How can I report UPI fraud?" returned
a Telegram reporting guide). A playbook is a short, fixed, reviewed answer that is matched
by topic and written in English, Hindi and Telugu.

Rules every playbook follows:
- only official channels are named: 1930, cybercrime.gov.in, the bank's own helpline,
  the UPI app's dispute option, cms.rbi.org.in and npci.org.in
- no promises ("you will get your money back"), no invented numbers or links
- never asks for a PIN, OTP, password or card detail
- never calls a link, ID or payment "safe"

The Hindi and Telugu text was written by the team and still needs review by native speakers.
"""

import re
from typing import Dict, List, Optional, Tuple

LANGS = ("en", "hi", "te")

LABELS = {
    "en": {"steps": "What to do", "official": "Official help", "more": "Good to know",
           "official_line": "1930 (National Cyber Crime Helpline) · cybercrime.gov.in",
           "source": "UPI Rakshak safety playbook, based on public RBI, NPCI and I4C guidance"},
    "hi": {"steps": "क्या करें", "official": "आधिकारिक मदद", "more": "ध्यान रखें",
           "official_line": "1930 (राष्ट्रीय साइबर अपराध हेल्पलाइन) · cybercrime.gov.in",
           "source": "UPI रक्षक सुरक्षा गाइड, RBI, NPCI और I4C की सार्वजनिक सलाह पर आधारित"},
    "te": {"steps": "ఏం చేయాలి", "official": "అధికారిక సహాయం", "more": "గుర్తుంచుకోండి",
           "official_line": "1930 (జాతీయ సైబర్ క్రైమ్ హెల్ప్‌లైన్) · cybercrime.gov.in",
           "source": "UPI రక్షక్ భద్రతా గైడ్, RBI, NPCI, I4C ప్రజా సూచనల ఆధారంగా"},
}

QUICK_Q = {
    "shared_otp": {"en": "I accidentally shared my OTP. What should I do?", "hi": "मैंने गलती से OTP बता दिया, क्या करूं?", "te": "నేను పొరపాటున OTP చెప్పేశాను, ఏం చేయాలి?"},
    "collect_request": {"en": "What is a collect request?", "hi": "कलेक्ट रिक्वेस्ट क्या होती है?", "te": "కలెక్ట్ రిక్వెస్ట్ అంటే ఏమిటి?"},
    "report_fraud": {"en": "How can I report UPI fraud?", "hi": "मुझे UPI धोखाधड़ी की शिकायत कैसे करनी चाहिए?", "te": "UPI మోసాన్ని ఎలా ఫిర్యాదు చేయాలి?"},
    "wrong_transfer": {"en": "I sent money to the wrong UPI ID. What now?", "hi": "गलत UPI ID पर पैसे चले गए, क्या करूं?", "te": "తప్పు UPI ID కి డబ్బు వెళ్లింది, ఏం చేయాలి?"},
    "fake_kyc": {"en": "How can I identify a fake bank KYC message?", "hi": "नकली बैंक KYC संदेश कैसे पहचानें?", "te": "నకిలీ బ్యాంక్ KYC మెసేజ్‌ను ఎలా గుర్తించాలి?"},
    "digital_arrest": {"en": "What is a digital arrest scam?", "hi": "डिजिटल अरेस्ट क्या है?", "te": "డిజిటల్ అరెస్ట్ అంటే ఏమిటి?"},
    "block_requests": {"en": "How can I block suspicious UPI requests?", "hi": "संदिग्ध UPI रिक्वेस्ट कैसे ब्लॉक करें?", "te": "అనుమానాస్పద UPI రిక్వెస్ట్‌లను ఎలా బ్లాక్ చేయాలి?"},
    "clicked_link": {"en": "What happens if I click a suspicious link?", "hi": "संदिग्ध लिंक पर क्लिक करने पर क्या होता है?", "te": "అనుమానాస్పద లింక్‌ను క్లిక్ చేస్తే ఏమవుతుంది?"},
    "prevention": {"en": "How can I stay safe from UPI fraud?", "hi": "UPI धोखाधड़ी से कैसे बचें?", "te": "UPI మోసాల నుండి ఎలా సురక్షితంగా ఉండాలి?"},
    "remote_access": {"en": "I installed AnyDesk because a caller asked. What should I do?", "hi": "कॉल करने वाले के कहने पर मैंने AnyDesk इंस्टॉल किया, क्या करूं?", "te": "కాల్ చేసినవారు చెప్పడంతో AnyDesk ఇన్‌స్టాల్ చేశాను, ఏం చేయాలి?"},
    "qr_receive": {"en": "Should I scan a QR code to receive money?", "hi": "पैसे पाने के लिए QR कोड स्कैन करना चाहिए?", "te": "డబ్బు అందుకోవడానికి QR కోడ్ స్కాన్ చేయాలా?"},
}

CHECK_REPLY = {
    "en": "Check a suspicious message",
    "hi": "संदिग्ध संदेश जांचें",
    "te": "అనుమానాస్పద మెసేజ్ తనిఖీ చేయండి",
}

# id -> {patterns: [(regex, weight)], en/hi/te: {title, summary, steps, more}, related: [ids]}
PLAYBOOKS: Dict[str, dict] = {
    "shared_otp": {
        "patterns": [
            (r"(shared|gave|given|told|sent|revealed|disclosed|leaked|entered).{0,30}(otp|pin|password|cvv)", 4),
            (r"(otp|pin|password|cvv).{0,30}(shared|given|told|leaked|revealed)", 4),
            (r"(otp|ओटीपी|ఓటీపీ).{0,12}(bata|de diya|cheppanu|share)", 4),
            (r"(ओटीपी|पिन|otp|pin).{0,20}(बता|शेयर|साझा|दे दिया|दे दी)", 4),
            (r"(ఓటీపీ|పిన్|otp|pin).{0,20}(చెప్పా|షేర్|ఇచ్చా|చెప్పేశా|ఇచ్చేశా)", 4),
        ],
        "related": ["report_fraud", "prevention"],
        "en": {
            "title": "You shared your OTP or PIN: act now",
            "summary": "Anyone who has your OTP or UPI PIN can move money out of your account. Speed matters, so work through these in order.",
            "steps": [
                "Call your bank's official helpline (the number on your card or in the bank's app) and ask them to block your UPI, card and net banking.",
                "Change your UPI PIN and net-banking password from your own app.",
                "Call 1930 or report on cybercrime.gov.in right away, even if no money has left yet.",
                "Open your statement and note every transaction you did not make: amount, time and transaction ID.",
                "Do not share anything more, even with someone who says they are from the bank or the police.",
            ],
            "more": [
                "Keep ready: transaction IDs (UTR), the caller's number, screenshots of the messages and your account details for the bank.",
                "Reporting quickly gives the bank and the police the best chance to stop the money.",
            ],
        },
        "hi": {
            "title": "OTP या PIN बता दिया है: तुरंत कदम उठाएं",
            "summary": "जिसके पास आपका OTP या UPI PIN है, वह आपके खाते से पैसे निकाल सकता है। देर न करें, इन कदमों को क्रम से करें।",
            "steps": [
                "अपने बैंक की आधिकारिक हेल्पलाइन (कार्ड या बैंक ऐप में दिया नंबर) पर कॉल करके UPI, कार्ड और नेट बैंकिंग ब्लॉक करवाएं।",
                "अपने ही ऐप से UPI PIN और नेट बैंकिंग का पासवर्ड बदलें।",
                "तुरंत 1930 पर कॉल करें या cybercrime.gov.in पर शिकायत करें, भले ही अभी पैसे न कटे हों।",
                "अपना स्टेटमेंट खोलें और हर उस लेन-देन को नोट करें जो आपने नहीं किया: राशि, समय और ट्रांज़ैक्शन ID।",
                "किसी को और कुछ न बताएं, चाहे वह खुद को बैंक या पुलिस का बताए।",
            ],
            "more": [
                "तैयार रखें: ट्रांज़ैक्शन ID (UTR), कॉल करने वाले का नंबर, संदेशों के स्क्रीनशॉट और बैंक के लिए खाते की जानकारी।",
                "जल्दी शिकायत करने से बैंक और पुलिस को पैसे रोकने का सबसे अच्छा मौका मिलता है।",
            ],
        },
        "te": {
            "title": "OTP లేదా PIN చెప్పేశారా? వెంటనే చర్య తీసుకోండి",
            "summary": "మీ OTP లేదా UPI PIN ఉన్నవారు మీ ఖాతా నుండి డబ్బు తీసుకోగలరు. ఆలస్యం చేయకండి, ఈ దశలను వరుసగా చేయండి.",
            "steps": [
                "మీ బ్యాంక్ అధికారిక హెల్ప్‌లైన్‌కు (కార్డుపై లేదా బ్యాంక్ యాప్‌లో ఉన్న నంబర్) కాల్ చేసి UPI, కార్డ్, నెట్ బ్యాంకింగ్ బ్లాక్ చేయించండి.",
                "మీ సొంత యాప్ నుండి UPI PIN, నెట్ బ్యాంకింగ్ పాస్‌వర్డ్ మార్చండి.",
                "వెంటనే 1930 కు కాల్ చేయండి లేదా cybercrime.gov.in లో ఫిర్యాదు చేయండి, ఇంకా డబ్బు పోకపోయినా సరే.",
                "మీ స్టేట్‌మెంట్ తెరిచి, మీరు చేయని ప్రతి లావాదేవీని నోట్ చేయండి: మొత్తం, సమయం, ట్రాన్సాక్షన్ ID.",
                "ఇంకేమీ చెప్పకండి, బ్యాంక్ లేదా పోలీసు అని చెప్పినవారికి కూడా.",
            ],
            "more": [
                "సిద్ధంగా ఉంచుకోండి: ట్రాన్సాక్షన్ ID (UTR), కాల్ చేసినవారి నంబర్, మెసేజ్‌ల స్క్రీన్‌షాట్‌లు, బ్యాంక్ కోసం ఖాతా వివరాలు.",
                "త్వరగా ఫిర్యాదు చేస్తే బ్యాంక్, పోలీసులు డబ్బును ఆపడానికి ఎక్కువ అవకాశం ఉంటుంది.",
            ],
        },
    },
    "collect_request": {
        "patterns": [
            (r"collect request|collect money request|payment request|money request|request money", 4),
            (r"(approve|accept|decline|reject).{0,20}(request|collect)", 3),
            (r"(कलेक्ट|कलेक्ट रिक्वेस्ट|पेमेंट रिक्वेस्ट|पैसे मांगने)", 4),
            (r"(కలెక్ట్|పేమెంట్ రిక్వెస్ట్|డబ్బు రిక్వెస్ట్)", 4),
            # Someone is asking for the PIN, often with a cashback / refund / prize lure
            (r"(पिन|पीन|pin).{0,20}(मांग|मांगा|मांगी|पूछ|माँग)", 4),
            (r"(मांग|माँग|पूछ).{0,20}(पिन|पीन|pin)", 4),
            (r"(पిన్|పిన్|pin).{0,20}(అడుగు|అడిగ)", 4),
            (r"(అడుగు|అడిగ).{0,20}(పిన్|pin)", 4),
            (r"(कैशबैक|रिफंड|इनाम|క్యాష్‌బ్యాక్|క్యాష్ బ్యాక్|రీఫండ్).{0,40}(पिन|पीन|పిన్|pin)", 3),
            (r"(pin).{0,20}(maang|maanga|puch|adugu|adigaru)", 4),
        ],
        "related": ["block_requests", "qr_receive"],
        "en": {
            "title": "Collect request: do not approve it unless you started it",
            "summary": "A collect request asks for money from you. Entering your UPI PIN approves a payment out of your account. You never need a PIN to receive money, even if the message promises cashback, a refund or a prize.",
            "steps": [
                "Decline the request.",
                "Block and report the sender in your UPI app.",
                "Never enter your PIN to receive money.",
                "Read the screen before you approve anything: it should say you are paying, not receiving.",
                "If you already entered your PIN, call your bank and 1930 immediately.",
            ],
            "more": ["Only approve a request from someone you know, for an amount you expect, and that you asked for."],
        },
        "hi": {
            "title": "कलेक्ट रिक्वेस्ट: जब तक आपने खुद शुरू न की हो, मंज़ूर न करें",
            "summary": "कलेक्ट रिक्वेस्ट आपसे पैसे मांगती है। UPI PIN डालने का मतलब है आपके खाते से भुगतान मंज़ूर करना। पैसे पाने के लिए PIN की ज़रूरत कभी नहीं होती, चाहे संदेश कैशबैक, रिफंड या इनाम का वादा करे।",
            "steps": [
                "रिक्वेस्ट को अस्वीकार (Decline) करें।",
                "अपने UPI ऐप में भेजने वाले को ब्लॉक करें और रिपोर्ट करें।",
                "पैसे पाने के लिए कभी PIN न डालें।",
                "मंज़ूर करने से पहले स्क्रीन पढ़ें: उसमें भुगतान करना लिखा होगा, पाना नहीं।",
                "अगर PIN डाल दिया है, तो तुरंत अपने बैंक और 1930 पर कॉल करें।",
            ],
            "more": ["रिक्वेस्ट तभी मंज़ूर करें जब वह किसी जानकार की हो, उतनी ही राशि की हो जितनी आप उम्मीद करते हैं, और आपने ही मांगी हो।"],
        },
        "te": {
            "title": "కలెక్ట్ రిక్వెస్ట్: మీరే ప్రారంభించకపోతే ఆమోదించకండి",
            "summary": "కలెక్ట్ రిక్వెస్ట్ మీ నుండి డబ్బు అడుగుతుంది. UPI PIN ఎంటర్ చేస్తే మీ ఖాతా నుండి చెల్లింపును ఆమోదించినట్టే. డబ్బు అందుకోవడానికి PIN అవసరం లేదు, మెసేజ్ క్యాష్‌బ్యాక్, రీఫండ్ లేదా బహుమతి అని చెప్పినా సరే.",
            "steps": [
                "రిక్వెస్ట్‌ను తిరస్కరించండి (Decline).",
                "మీ UPI యాప్‌లో పంపినవారిని బ్లాక్ చేసి రిపోర్ట్ చేయండి.",
                "డబ్బు అందుకోవడానికి ఎప్పుడూ PIN ఎంటర్ చేయకండి.",
                "ఆమోదించే ముందు స్క్రీన్ చదవండి: అది మీరు చెల్లిస్తున్నట్టు చూపుతుంది, అందుకుంటున్నట్టు కాదు.",
                "ఇప్పటికే PIN ఎంటర్ చేసి ఉంటే, వెంటనే మీ బ్యాంక్‌కు, 1930 కు కాల్ చేయండి.",
            ],
            "more": ["మీకు తెలిసినవారి నుండి, మీరు ఆశించిన మొత్తానికి, మీరే అడిగిన రిక్వెస్ట్‌ను మాత్రమే ఆమోదించండి."],
        },
    },
    "report_fraud": {
        "patterns": [
            (r"(report|complain|complaint|file|lodge|register).{0,30}(upi|fraud|scam|cyber|online|payment|cheat)", 3),
            (r"(upi|fraud|scam|cyber).{0,30}(report|complaint|complain)", 3),
            (r"\b1930\b|cybercrime\.gov|cyber ?crime", 2),
            (r"(शिकायत|रिपोर्ट).{0,40}(धोखाधड़ी|धोखा|यूपीआई|upi|फ्रॉड|साइबर)", 3),
            (r"(धोखाधड़ी|यूपीआई|upi|फ्रॉड|साइबर).{0,40}(शिकायत|रिपोर्ट)", 3),
            (r"(ఫిర్యాదు|రిపోర్ట్).{0,40}(మోస|upi|యూపీఐ|సైబర్|ఫ్రాడ్)", 3),
            (r"(మోస|upi|యూపీఐ|సైబర్|ఫ్రాడ్).{0,40}(ఫిర్యాదు|రిపోర్ట్)", 3),
        ],
        "related": ["shared_otp", "wrong_transfer"],
        "en": {
            "title": "How to report UPI fraud",
            "summary": "Report as fast as you can. Quick reports give the best chance of freezing the money.",
            "steps": [
                "Call 1930, the National Cyber Crime Helpline, as soon as possible. The first hour matters most.",
                "File a complaint on cybercrime.gov.in under financial fraud.",
                "Tell your bank at once and raise a dispute in your UPI app.",
                "Save the evidence: screenshots, the transaction ID (UTR), and the scammer's phone number and UPI ID.",
                "If you are asked to, file an FIR at your local police station.",
            ],
            "more": [
                "RBI rules limit what you can lose when you report an unauthorised transaction to your bank quickly. If you shared your OTP or PIN yourself, the bank may treat the case differently, so report either way.",
            ],
        },
        "hi": {
            "title": "UPI धोखाधड़ी की शिकायत कैसे करें",
            "summary": "जितनी जल्दी हो सके शिकायत करें। जल्दी शिकायत से पैसे फ्रीज़ होने की सबसे अच्छी संभावना रहती है।",
            "steps": [
                "जल्द से जल्द 1930 (राष्ट्रीय साइबर अपराध हेल्पलाइन) पर कॉल करें। पहला घंटा सबसे अहम है।",
                "cybercrime.gov.in पर वित्तीय धोखाधड़ी की श्रेणी में शिकायत दर्ज करें।",
                "तुरंत अपने बैंक को बताएं और अपने UPI ऐप में विवाद (Dispute) दर्ज करें।",
                "सबूत सहेजें: स्क्रीनशॉट, ट्रांज़ैक्शन ID (UTR), ठग का फ़ोन नंबर और UPI ID।",
                "ज़रूरत हो तो नज़दीकी पुलिस थाने में FIR दर्ज कराएं।",
            ],
            "more": [
                "बैंक को जल्दी बताने पर RBI के नियमों के अनुसार अनधिकृत लेन-देन में आपका नुकसान सीमित रहता है। अगर OTP या PIN आपने खुद बताया है, तो बैंक मामले को अलग तरह से देख सकता है, फिर भी शिकायत ज़रूर करें।",
            ],
        },
        "te": {
            "title": "UPI మోసాన్ని ఎలా ఫిర్యాదు చేయాలి",
            "summary": "వీలైనంత త్వరగా ఫిర్యాదు చేయండి. త్వరగా ఫిర్యాదు చేస్తే డబ్బు ఫ్రీజ్ అయ్యే అవకాశం ఎక్కువ.",
            "steps": [
                "వీలైనంత త్వరగా 1930 (జాతీయ సైబర్ క్రైమ్ హెల్ప్‌లైన్) కు కాల్ చేయండి. మొదటి గంట అత్యంత ముఖ్యం.",
                "cybercrime.gov.in లో ఆర్థిక మోసం విభాగంలో ఫిర్యాదు నమోదు చేయండి.",
                "వెంటనే మీ బ్యాంక్‌కు చెప్పి, మీ UPI యాప్‌లో వివాదం (Dispute) నమోదు చేయండి.",
                "సాక్ష్యాలు భద్రపరచండి: స్క్రీన్‌షాట్‌లు, ట్రాన్సాక్షన్ ID (UTR), మోసగాడి ఫోన్ నంబర్, UPI ID.",
                "అవసరమైతే దగ్గరి పోలీస్ స్టేషన్‌లో FIR నమోదు చేయండి.",
            ],
            "more": [
                "అనధికార లావాదేవీని బ్యాంక్‌కు త్వరగా తెలిపితే RBI నిబంధనల ప్రకారం మీ నష్టం పరిమితమవుతుంది. OTP లేదా PIN మీరే చెప్పి ఉంటే బ్యాంక్ కేసును వేరుగా చూడవచ్చు, అయినా తప్పక ఫిర్యాదు చేయండి.",
            ],
        },
    },
    "wrong_transfer": {
        "patterns": [
            (r"wrong (upi|number|account|person|id|vpa|beneficiary)", 4),
            (r"(sent|transferred|paid|send|transfer).{0,40}(wrong|by mistake|mistakenly)", 4),
            (r"(by mistake|mistakenly|accidentally).{0,30}(sent|transferred|paid)", 4),
            (r"गलत.{0,12}(नंबर|यूपीआई|upi|अकाउंट|खाते|आईडी)", 4),
            (r"गलती से.{0,25}(भेज|ट्रांसफर|चले गए)", 4),
            (r"తప్పు.{0,12}(నంబర్|upi|యూపీఐ|ఖాతా|ఐడి)", 4),
            (r"పొరపాటున.{0,25}(పంపా|ట్రాన్స్‌ఫర్|వెళ్ళ)", 4),
        ],
        "related": ["report_fraud", "prevention"],
        "en": {
            "title": "Money sent to the wrong UPI ID",
            "summary": "Do not trust anyone who offers to get it back for a fee. A genuine reversal goes through your bank, and a refund is not guaranteed because it depends on the receiver and the bank.",
            "steps": [
                "Take a screenshot of the payment with the transaction ID (UTR), the time and the receiver's UPI ID.",
                "In your UPI app, open the payment and use Help or Raise a dispute.",
                "Call your bank's official customer care and ask for a complaint number.",
                "If the receiver is someone you know, ask them to send it back.",
                "If it is not resolved, escalate to the bank's grievance officer, then to the RBI Ombudsman at cms.rbi.org.in.",
                "If the receiver turns out to be a scammer, also call 1930.",
            ],
            "more": ["Always check the name shown on the screen before you tap pay. For a first payment to a new person, send a small amount first."],
        },
        "hi": {
            "title": "गलत UPI ID पर पैसे चले गए",
            "summary": "जो फीस लेकर पैसे वापस दिलाने का दावा करे, उस पर भरोसा न करें। असली रिवर्सल आपके बैंक के ज़रिए होता है, और वापसी की गारंटी नहीं होती क्योंकि यह पाने वाले और बैंक पर निर्भर है।",
            "steps": [
                "भुगतान का स्क्रीनशॉट लें जिसमें ट्रांज़ैक्शन ID (UTR), समय और पाने वाले की UPI ID दिखे।",
                "अपने UPI ऐप में उस भुगतान को खोलें और Help या विवाद दर्ज (Raise a dispute) चुनें।",
                "अपने बैंक के आधिकारिक कस्टमर केयर को कॉल करें और शिकायत नंबर लें।",
                "अगर पाने वाला आपका जानकार है, तो उससे पैसे लौटाने को कहें।",
                "हल न होने पर बैंक के शिकायत अधिकारी, फिर cms.rbi.org.in पर RBI लोकपाल के पास जाएं।",
                "अगर पाने वाला ठग निकले, तो 1930 पर भी कॉल करें।",
            ],
            "more": ["भुगतान दबाने से पहले स्क्रीन पर दिखा नाम हमेशा जांचें। किसी नए व्यक्ति को पहली बार भेजते समय पहले थोड़ी राशि भेजें।"],
        },
        "te": {
            "title": "తప్పు UPI ID కి డబ్బు వెళ్లింది",
            "summary": "ఫీజు తీసుకుని డబ్బు తిరిగి ఇప్పిస్తామన్నవారిని నమ్మకండి. నిజమైన రివర్సల్ మీ బ్యాంక్ ద్వారానే జరుగుతుంది, తిరిగి వస్తుందన్న హామీ లేదు, ఇది అందుకున్నవారిపై, బ్యాంక్‌పై ఆధారపడి ఉంటుంది.",
            "steps": [
                "చెల్లింపు స్క్రీన్‌షాట్ తీసుకోండి: ట్రాన్సాక్షన్ ID (UTR), సమయం, అందుకున్నవారి UPI ID కనిపించేలా.",
                "మీ UPI యాప్‌లో ఆ చెల్లింపును తెరిచి Help లేదా వివాదం నమోదు (Raise a dispute) ఎంచుకోండి.",
                "మీ బ్యాంక్ అధికారిక కస్టమర్ కేర్‌కు కాల్ చేసి ఫిర్యాదు నంబర్ తీసుకోండి.",
                "అందుకున్నవారు మీకు తెలిసినవారైతే, డబ్బు తిరిగి పంపమని అడగండి.",
                "పరిష్కారం కాకపోతే బ్యాంక్ గ్రీవెన్స్ అధికారికి, తర్వాత cms.rbi.org.in లో RBI అంబుడ్స్‌మన్‌కు వెళ్లండి.",
                "అందుకున్నవారు మోసగాడని తేలితే 1930 కు కూడా కాల్ చేయండి.",
            ],
            "more": ["పే నొక్కే ముందు స్క్రీన్‌పై కనిపించే పేరు ఎల్లప్పుడూ చూడండి. కొత్తవారికి మొదటిసారి పంపేటప్పుడు ముందు చిన్న మొత్తం పంపండి."],
        },
    },
    "fake_kyc": {
        "patterns": [
            (r"\bkyc\b", 3),
            (r"pan (card )?(update|block|suspend)", 3),
            (r"(fake|genuine|real|identify|spot|recogni[sz]e).{0,25}(bank|sms|message).{0,25}(message|sms|alert)", 2),
            (r"(केवाईसी|केवाइसी|केवाईसी)", 4),
            (r"(కేవైసీ|కెవైసీ|కేవైసి)", 4),
        ],
        "related": ["clicked_link", "prevention"],
        "en": {
            "title": "How to spot a fake bank KYC message",
            "summary": "Banks do not ask you to complete KYC through a link in an SMS or WhatsApp message, or over a phone call.",
            "steps": [
                "Do not tap the link or call the number in the message.",
                "Look for warning signs: a threat that your account will be blocked today, a link that is not your bank's official website (for example .top or a shortened link), a personal mobile number to call, and spelling mistakes.",
                "Check your KYC status only in your bank's official app or at the branch.",
                "Never share your OTP, PIN, card details or Aadhaar copy with the sender.",
                "Report the message on cybercrime.gov.in or 1930, and paste it into Check a Message in this app.",
            ],
            "more": ["A sender name that looks like a bank can be forged, so judge the message by what it asks you to do, not by who it seems to be from."],
        },
        "hi": {
            "title": "नकली बैंक KYC संदेश कैसे पहचानें",
            "summary": "बैंक SMS या WhatsApp के लिंक या फ़ोन कॉल के ज़रिए KYC पूरा करने को नहीं कहते।",
            "steps": [
                "संदेश में दिए लिंक पर क्लिक न करें और दिए नंबर पर कॉल न करें।",
                "चेतावनी के संकेत देखें: आज ही खाता बंद होने की धमकी, ऐसा लिंक जो बैंक की आधिकारिक वेबसाइट का न हो (जैसे .top या छोटा किया गया लिंक), कॉल करने के लिए निजी मोबाइल नंबर, और वर्तनी की गलतियां।",
                "KYC की स्थिति सिर्फ़ अपने बैंक के आधिकारिक ऐप या शाखा में जांचें।",
                "भेजने वाले को OTP, PIN, कार्ड की जानकारी या आधार की कॉपी कभी न दें।",
                "संदेश की शिकायत cybercrime.gov.in या 1930 पर करें, और इस ऐप के Check a Message में उसे पेस्ट करके जांचें।",
            ],
            "more": ["बैंक जैसा दिखने वाला भेजने वाले का नाम नकली हो सकता है, इसलिए संदेश को इस आधार पर परखें कि वह आपसे क्या करवाना चाहता है, न कि वह किसका लगता है।"],
        },
        "te": {
            "title": "నకిలీ బ్యాంక్ KYC మెసేజ్‌ను ఎలా గుర్తించాలి",
            "summary": "SMS, WhatsApp లింక్ ద్వారా లేదా ఫోన్ కాల్ ద్వారా KYC పూర్తి చేయమని బ్యాంక్‌లు అడగవు.",
            "steps": [
                "మెసేజ్‌లోని లింక్‌ను నొక్కకండి, అందులోని నంబర్‌కు కాల్ చేయకండి.",
                "హెచ్చరిక సంకేతాలు చూడండి: ఈ రోజే ఖాతా బ్లాక్ అవుతుందనే బెదిరింపు, బ్యాంక్ అధికారిక వెబ్‌సైట్ కాని లింక్ (ఉదా. .top లేదా చిన్నగా చేసిన లింక్), కాల్ చేయమని వ్యక్తిగత మొబైల్ నంబర్, స్పెల్లింగ్ తప్పులు.",
                "KYC స్థితిని మీ బ్యాంక్ అధికారిక యాప్‌లో లేదా బ్రాంచ్‌లో మాత్రమే చూడండి.",
                "పంపినవారికి OTP, PIN, కార్డ్ వివరాలు, ఆధార్ కాపీ ఎప్పుడూ ఇవ్వకండి.",
                "ఆ మెసేజ్‌ను cybercrime.gov.in లేదా 1930 లో ఫిర్యాదు చేసి, ఈ యాప్‌లోని Check a Message లో పేస్ట్ చేసి తనిఖీ చేయండి.",
            ],
            "more": ["బ్యాంక్‌లా కనిపించే పంపినవారి పేరు నకిలీ కావచ్చు, కాబట్టి మెసేజ్ ఎవరిదో కాదు, అది మిమ్మల్ని ఏం చేయమంటోందో చూసి నిర్ణయించండి."],
        },
    },
    "digital_arrest": {
        "patterns": [
            (r"digital arrest", 5),
            (r"(arrest|arrested).{0,30}(video call|whatsapp|skype|phone|online)", 4),
            (r"fake (cbi|police|ed|customs|officer|narcotics)", 3),
            (r"(डिजिटल अरेस्ट|डिजिटल गिरफ्तार|डिजिटल गिरफ्तारी)", 5),
            (r"(డిజిటల్ అరెస్ట్|డిజిటల్ అరెస్టు)", 5),
        ],
        "related": ["report_fraud", "prevention"],
        "en": {
            "title": "Digital arrest is a scam",
            "summary": "No police officer, CBI, ED, customs officer or court can arrest you over a video or phone call, or ask you to pay money to avoid arrest. A digital arrest is a fraud meant to scare you into paying.",
            "steps": [
                "Hang up. Do not stay on the video call or follow orders to keep it on.",
                "Do not transfer any money, however official the caller or the uniform looks.",
                "Do not share your Aadhaar, bank details or OTP.",
                "Tell a family member or a friend straight away.",
                "Report it on 1930 and cybercrime.gov.in. If you already sent money, call 1930 at once.",
            ],
            "more": ["Scammers stay on the call and tell you not to speak to anyone. That secrecy is itself the warning sign."],
        },
        "hi": {
            "title": "डिजिटल अरेस्ट एक ठगी है",
            "summary": "कोई पुलिस अधिकारी, CBI, ED, कस्टम अधिकारी या अदालत वीडियो या फ़ोन कॉल पर आपको गिरफ्तार नहीं कर सकती, न ही गिरफ्तारी से बचने के लिए पैसे मांग सकती है। डिजिटल अरेस्ट डराकर पैसे ऐंठने की धोखाधड़ी है।",
            "steps": [
                "कॉल काट दें। वीडियो कॉल पर न रुकें और कॉल चालू रखने के आदेश न मानें।",
                "कॉल करने वाला या वर्दी कितनी भी असली लगे, कोई पैसा ट्रांसफर न करें।",
                "अपना आधार, बैंक की जानकारी या OTP न बताएं।",
                "तुरंत किसी परिवार के सदस्य या दोस्त को बताएं।",
                "1930 और cybercrime.gov.in पर शिकायत करें। अगर पैसे भेज दिए हैं, तो तुरंत 1930 पर कॉल करें।",
            ],
            "more": ["ठग कॉल पर बने रहने और किसी से बात न करने को कहते हैं। यह गोपनीयता ही खतरे का संकेत है।"],
        },
        "te": {
            "title": "డిజిటల్ అరెస్ట్ ఒక మోసం",
            "summary": "ఏ పోలీసు అధికారి, CBI, ED, కస్టమ్స్ అధికారి లేదా కోర్టు వీడియో లేదా ఫోన్ కాల్ ద్వారా మిమ్మల్ని అరెస్ట్ చేయలేరు, అరెస్ట్ తప్పించుకోవడానికి డబ్బు అడగలేరు. డిజిటల్ అరెస్ట్ భయపెట్టి డబ్బు గుంజే మోసం.",
            "steps": [
                "కాల్ కట్ చేయండి. వీడియో కాల్‌లో ఉండకండి, కాల్ ఆన్‌లో ఉంచమనే ఆదేశాలు పాటించకండి.",
                "కాల్ చేసినవారు, యూనిఫాం ఎంత నిజమైనవిగా కనిపించినా, డబ్బు ట్రాన్స్‌ఫర్ చేయకండి.",
                "మీ ఆధార్, బ్యాంక్ వివరాలు, OTP చెప్పకండి.",
                "వెంటనే కుటుంబ సభ్యుడికి లేదా స్నేహితుడికి చెప్పండి.",
                "1930 లో, cybercrime.gov.in లో ఫిర్యాదు చేయండి. డబ్బు పంపి ఉంటే వెంటనే 1930 కు కాల్ చేయండి.",
            ],
            "more": ["మోసగాళ్లు కాల్‌లోనే ఉండమని, ఎవరితోనూ మాట్లాడవద్దని చెబుతారు. ఆ గోప్యతే ప్రమాద సంకేతం."],
        },
    },
    "block_requests": {
        "patterns": [
            (r"block.{0,30}(upi|request|number|id|payment|spam|scam|collect|sender)", 4),
            (r"(stop|prevent|avoid|disable|turn off).{0,30}(upi|collect|payment|money)?.{0,15}requests?", 3),
            (r"(ब्लॉक).{0,30}(यूपीआई|upi|रिक्वेस्ट|नंबर|आईडी)", 4),
            (r"(यूपीआई|upi|रिक्वेस्ट).{0,30}(ब्लॉक)", 4),
            (r"(బ్లాక్).{0,30}(upi|యూపీఐ|రిక్వెస్ట్|నంబర్|ఐడి)", 4),
            (r"(upi|యూపీఐ|రిక్వెస్ట్).{0,30}(బ్లాక్)", 4),
        ],
        "related": ["collect_request", "prevention"],
        "en": {
            "title": "How to block suspicious UPI requests",
            "summary": "Menu names differ between UPI apps, but the major apps let you decline, report and block a sender.",
            "steps": [
                "Decline the request, then use Report or Block on it in your UPI app.",
                "Block the sender's number and UPI ID in the app and in your phone.",
                "Keep your per-transaction limit low, and turn on the app lock or screen lock for your UPI apps.",
                "Do not tap pay or enter your PIN for a request you did not start.",
                "Report the sender on cybercrime.gov.in, and call 1930 if money was lost.",
            ],
            "more": ["If you are not sure which button to use, decline first. Declining never costs you money."],
        },
        "hi": {
            "title": "संदिग्ध UPI रिक्वेस्ट को कैसे ब्लॉक करें",
            "summary": "अलग-अलग UPI ऐप में मेन्यू के नाम अलग होते हैं, लेकिन प्रमुख ऐप में आप रिक्वेस्ट अस्वीकार, रिपोर्ट और भेजने वाले को ब्लॉक कर सकते हैं।",
            "steps": [
                "रिक्वेस्ट अस्वीकार करें, फिर अपने UPI ऐप में उस पर Report या Block चुनें।",
                "ऐप में और अपने फ़ोन में भेजने वाले का नंबर और UPI ID ब्लॉक करें।",
                "प्रति लेन-देन की सीमा कम रखें और अपने UPI ऐप के लिए ऐप लॉक या स्क्रीन लॉक चालू रखें।",
                "जो रिक्वेस्ट आपने शुरू नहीं की, उस पर Pay न दबाएं और PIN न डालें।",
                "भेजने वाले की शिकायत cybercrime.gov.in पर करें, और पैसे कटे हों तो 1930 पर कॉल करें।",
            ],
            "more": ["अगर समझ न आए कि कौन सा बटन दबाएं, तो पहले अस्वीकार करें। अस्वीकार करने से कभी पैसे नहीं कटते।"],
        },
        "te": {
            "title": "అనుమానాస్పద UPI రిక్వెస్ట్‌లను ఎలా బ్లాక్ చేయాలి",
            "summary": "UPI యాప్‌లను బట్టి మెనూ పేర్లు మారతాయి, కానీ ప్రధాన యాప్‌లలో రిక్వెస్ట్‌ను తిరస్కరించడం, రిపోర్ట్ చేయడం, పంపినవారిని బ్లాక్ చేయడం సాధ్యమే.",
            "steps": [
                "రిక్వెస్ట్‌ను తిరస్కరించి, మీ UPI యాప్‌లో దానిపై Report లేదా Block ఎంచుకోండి.",
                "యాప్‌లో, మీ ఫోన్‌లో పంపినవారి నంబర్‌ను, UPI ID ని బ్లాక్ చేయండి.",
                "ఒక్కో లావాదేవీ పరిమితిని తక్కువగా ఉంచండి, మీ UPI యాప్‌లకు యాప్ లాక్ లేదా స్క్రీన్ లాక్ ఆన్ చేయండి.",
                "మీరు ప్రారంభించని రిక్వెస్ట్‌కు Pay నొక్కకండి, PIN ఎంటర్ చేయకండి.",
                "పంపినవారిని cybercrime.gov.in లో రిపోర్ట్ చేయండి, డబ్బు పోతే 1930 కు కాల్ చేయండి.",
            ],
            "more": ["ఏ బటన్ నొక్కాలో తెలియకపోతే ముందు తిరస్కరించండి. తిరస్కరిస్తే డబ్బు పోదు."],
        },
    },
    "clicked_link": {
        "patterns": [
            (r"click(ed|ing)?.{0,40}(link|url|button)", 4),
            (r"(link|url).{0,40}(click|open|tap)", 3),
            (r"(opened|tapped|installed|downloaded).{0,25}(link|apk|file|app)", 3),
            (r"suspicious.{0,15}(payment )?link", 3),
            (r"(लिंक).{0,30}(क्लिक|खोल|खुल)", 4),
            (r"(क्लिक).{0,30}(लिंक)", 4),
            (r"(లింక్).{0,30}(క్లిక్|ఓపెన్|నొక్క)", 4),
            (r"(క్లిక్).{0,30}(లింక్)", 4),
        ],
        "related": ["fake_kyc", "report_fraud"],
        "en": {
            "title": "If you clicked a suspicious payment link",
            "summary": "Clicking alone does not always cause harm, but never assume a link is safe. What you do next matters most.",
            "steps": [
                "Close the page. Do not enter any card, UPI, OTP or bank details.",
                "If you entered details, call your bank at once to block the card and UPI, then change your PINs and passwords.",
                "If an app or file was downloaded, do not open it. Uninstall it and check Settings for unknown apps with special access.",
                "Watch your bank messages and statement for the next few days.",
                "If money has gone, call 1930 straight away and report on cybercrime.gov.in.",
                "Use Check a Link in this app before you open links like this.",
            ],
            "more": ["A link cannot be called safe just by looking at it. Open payment links only from your official apps."],
        },
        "hi": {
            "title": "अगर आपने संदिग्ध पेमेंट लिंक पर क्लिक कर दिया है",
            "summary": "सिर्फ़ क्लिक से हमेशा नुकसान नहीं होता, लेकिन किसी लिंक को सुरक्षित मानकर न चलें। आगे आप क्या करते हैं, यही सबसे अहम है।",
            "steps": [
                "पेज बंद करें। कार्ड, UPI, OTP या बैंक की कोई जानकारी न डालें।",
                "अगर जानकारी डाल दी है, तो तुरंत बैंक को कॉल करके कार्ड और UPI ब्लॉक करवाएं, फिर PIN और पासवर्ड बदलें।",
                "अगर कोई ऐप या फ़ाइल डाउनलोड हुई है, तो उसे न खोलें। उसे अनइंस्टॉल करें और सेटिंग में विशेष अनुमति वाले अनजान ऐप देखें।",
                "अगले कुछ दिन बैंक के संदेश और स्टेटमेंट पर नज़र रखें।",
                "अगर पैसे कट गए हैं, तो तुरंत 1930 पर कॉल करें और cybercrime.gov.in पर शिकायत करें।",
                "ऐसे लिंक खोलने से पहले इस ऐप के Check a Link से जांचें।",
            ],
            "more": ["सिर्फ़ देखकर किसी लिंक को सुरक्षित नहीं कहा जा सकता। पेमेंट लिंक सिर्फ़ अपने आधिकारिक ऐप से खोलें।"],
        },
        "te": {
            "title": "అనుమానాస్పద పేమెంట్ లింక్‌ను క్లిక్ చేస్తే",
            "summary": "క్లిక్ చేయడం వల్లే ఎప్పుడూ నష్టం జరగదు, కానీ ఏ లింక్‌నూ సురక్షితమని అనుకోకండి. తర్వాత మీరు ఏం చేస్తారన్నదే ముఖ్యం.",
            "steps": [
                "పేజీని మూసివేయండి. కార్డ్, UPI, OTP లేదా బ్యాంక్ వివరాలు ఏవీ ఎంటర్ చేయకండి.",
                "వివరాలు ఎంటర్ చేసి ఉంటే, వెంటనే బ్యాంక్‌కు కాల్ చేసి కార్డ్, UPI బ్లాక్ చేయించి, PINలు, పాస్‌వర్డ్‌లు మార్చండి.",
                "ఏదైనా యాప్ లేదా ఫైల్ డౌన్‌లోడ్ అయితే తెరవకండి. అన్‌ఇన్‌స్టాల్ చేసి, సెట్టింగ్స్‌లో ప్రత్యేక అనుమతులున్న తెలియని యాప్‌లు చూడండి.",
                "రాబోయే కొన్ని రోజులు బ్యాంక్ మెసేజ్‌లను, స్టేట్‌మెంట్‌ను గమనించండి.",
                "డబ్బు పోతే వెంటనే 1930 కు కాల్ చేసి cybercrime.gov.in లో ఫిర్యాదు చేయండి.",
                "ఇలాంటి లింక్‌లు తెరిచే ముందు ఈ యాప్‌లోని Check a Link తో తనిఖీ చేయండి.",
            ],
            "more": ["చూసినంత మాత్రాన లింక్‌ను సురక్షితమని చెప్పలేం. పేమెంట్ లింక్‌లను మీ అధికారిక యాప్‌ల నుండి మాత్రమే తెరవండి."],
        },
    },
    "prevention": {
        "patterns": [
            (r"(prevent|prevention|protect|protection|avoid|tips).{0,30}(upi|fraud|scam|payment|cheat)", 3),
            (r"(upi|fraud|scam|payment).{0,30}(prevent|prevention|protect|protection|tips|safe|safety)", 3),
            (r"stay safe|be safe|safety tips|how (do|can) i (stay|be|keep).{0,10}safe", 3),
            (r"(बचाव|रोकथाम|सुरक्षित|बचें|सावधानी).{0,40}(यूपीआई|upi|धोखाधड़ी|ठगी)", 3),
            (r"(यूपीआई|upi|धोखाधड़ी|ठगी).{0,40}(बचाव|रोकथाम|सुरक्षित|बचें|सावधानी)", 3),
            (r"(నివారణ|జాగ్రత్త|రక్షణ|సురక్షిత|భద్రత).{0,40}(upi|యూపీఐ|మోస|ఫ్రాడ్)", 3),
            (r"(upi|యూపీఐ|మోస|ఫ్రాడ్).{0,40}(నివారణ|జాగ్రత్త|రక్షణ|సురక్షిత|భద్రత)", 3),
        ],
        "related": ["collect_request", "report_fraud"],
        "en": {
            "title": "How to stay safe from UPI fraud",
            "summary": "A few habits stop most UPI fraud.",
            "steps": [
                "Your UPI PIN is only for sending money. Never enter it to receive money.",
                "Never share your OTP, PIN, CVV or password with anyone, including people who say they are from your bank or the police.",
                "Check the name shown on the screen before you pay.",
                "Do not scan a QR code to receive money.",
                "Do not install apps or screen-sharing tools (AnyDesk, TeamViewer) because someone asked you to.",
                "Get customer-care numbers only from your card, your official app or the bank's own website.",
                "If something goes wrong, report quickly: call 1930.",
            ],
            "more": ["Fraudsters create panic or excitement so that you act before you think. Stop, and check through an official channel."],
        },
        "hi": {
            "title": "UPI धोखाधड़ी से कैसे बचें",
            "summary": "कुछ आदतें अधिकतर UPI धोखाधड़ी रोक देती हैं।",
            "steps": [
                "आपका UPI PIN सिर्फ़ पैसे भेजने के लिए है। पैसे पाने के लिए कभी PIN न डालें।",
                "OTP, PIN, CVV या पासवर्ड किसी को न बताएं, चाहे वह खुद को बैंक या पुलिस का बताए।",
                "भुगतान से पहले स्क्रीन पर दिखा नाम जांचें।",
                "पैसे पाने के लिए QR कोड स्कैन न करें।",
                "किसी के कहने पर ऐप या स्क्रीन-शेयरिंग टूल (AnyDesk, TeamViewer) इंस्टॉल न करें।",
                "कस्टमर केयर नंबर सिर्फ़ अपने कार्ड, आधिकारिक ऐप या बैंक की अपनी वेबसाइट से लें।",
                "कुछ गड़बड़ हो तो जल्दी शिकायत करें: 1930 पर कॉल करें।",
            ],
            "more": ["ठग घबराहट या खुशी पैदा करते हैं ताकि आप सोचने से पहले कदम उठा लें। रुकें और आधिकारिक माध्यम से जांचें।"],
        },
        "te": {
            "title": "UPI మోసాల నుండి ఎలా సురక్షితంగా ఉండాలి",
            "summary": "కొన్ని అలవాట్లు చాలా UPI మోసాలను ఆపుతాయి.",
            "steps": [
                "మీ UPI PIN డబ్బు పంపడానికి మాత్రమే. డబ్బు అందుకోవడానికి ఎప్పుడూ ఎంటర్ చేయకండి.",
                "OTP, PIN, CVV, పాస్‌వర్డ్ ఎవరికీ చెప్పకండి, బ్యాంక్ లేదా పోలీసు అని చెప్పినవారికి కూడా.",
                "చెల్లించే ముందు స్క్రీన్‌పై కనిపించే పేరు చూడండి.",
                "డబ్బు అందుకోవడానికి QR కోడ్ స్కాన్ చేయకండి.",
                "ఎవరో అడిగారని యాప్‌లు లేదా స్క్రీన్-షేరింగ్ టూల్స్ (AnyDesk, TeamViewer) ఇన్‌స్టాల్ చేయకండి.",
                "కస్టమర్ కేర్ నంబర్‌ను మీ కార్డ్, అధికారిక యాప్ లేదా బ్యాంక్ సొంత వెబ్‌సైట్ నుండి మాత్రమే తీసుకోండి.",
                "ఏదైనా తప్పు జరిగితే త్వరగా ఫిర్యాదు చేయండి: 1930 కు కాల్ చేయండి.",
            ],
            "more": ["మోసగాళ్లు భయం లేదా ఆనందం కలిగించి, ఆలోచించకముందే మీరు చర్య తీసుకునేలా చేస్తారు. ఆగి, అధికారిక మార్గంలో తనిఖీ చేయండి."],
        },
    },
    "remote_access": {
        "patterns": [
            (r"anydesk|team ?viewer|quick ?support|rustdesk|remote access|screen shar", 5),
            (r"(एनीडेस्क|टीमव्यूअर|स्क्रीन शेयर|रिमोट)", 5),
            (r"(ఎనీడెస్క్|టీమ్ వ్యూయర్|స్క్రీన్ షేర్|రిమోట్)", 5),
        ],
        "related": ["report_fraud", "shared_otp"],
        "en": {
            "title": "Screen-sharing app (AnyDesk, TeamViewer): remove it now",
            "summary": "These apps let someone see and control your phone, so they can read OTPs and approve payments. No genuine bank or company asks you to install them.",
            "steps": [
                "Turn off mobile data and Wi-Fi to cut the connection.",
                "Uninstall the app.",
                "From another device, change your banking passwords and UPI PIN.",
                "Call your bank to block UPI and cards.",
                "Call 1930 and report on cybercrime.gov.in.",
            ],
            "more": ["Do not reinstall the app, even if the caller calls back and says it will fix the problem."],
        },
        "hi": {
            "title": "स्क्रीन-शेयरिंग ऐप (AnyDesk, TeamViewer): अभी हटाएं",
            "summary": "ये ऐप किसी को आपका फ़ोन देखने और चलाने देते हैं, जिससे वे OTP पढ़ सकते हैं और भुगतान मंज़ूर कर सकते हैं। कोई असली बैंक या कंपनी इन्हें इंस्टॉल करने को नहीं कहती।",
            "steps": [
                "कनेक्शन काटने के लिए मोबाइल डेटा और Wi-Fi बंद करें।",
                "ऐप अनइंस्टॉल करें।",
                "किसी दूसरे डिवाइस से बैंकिंग पासवर्ड और UPI PIN बदलें।",
                "बैंक को कॉल करके UPI और कार्ड ब्लॉक करवाएं।",
                "1930 पर कॉल करें और cybercrime.gov.in पर शिकायत करें।",
            ],
            "more": ["कॉल करने वाला दोबारा फ़ोन करके समस्या ठीक करने का कहे, तब भी ऐप दोबारा इंस्टॉल न करें।"],
        },
        "te": {
            "title": "స్క్రీన్-షేరింగ్ యాప్ (AnyDesk, TeamViewer): ఇప్పుడే తొలగించండి",
            "summary": "ఈ యాప్‌లు ఎవరికైనా మీ ఫోన్‌ను చూడటానికి, నియంత్రించడానికి అనుమతిస్తాయి, దాంతో వారు OTPలు చదివి చెల్లింపులను ఆమోదించగలరు. నిజమైన బ్యాంక్ లేదా కంపెనీ వీటిని ఇన్‌స్టాల్ చేయమని అడగదు.",
            "steps": [
                "కనెక్షన్ తెంచడానికి మొబైల్ డేటా, Wi-Fi ఆఫ్ చేయండి.",
                "యాప్‌ను అన్‌ఇన్‌స్టాల్ చేయండి.",
                "మరో పరికరం నుండి బ్యాంకింగ్ పాస్‌వర్డ్‌లు, UPI PIN మార్చండి.",
                "బ్యాంక్‌కు కాల్ చేసి UPI, కార్డులు బ్లాక్ చేయించండి.",
                "1930 కు కాల్ చేసి cybercrime.gov.in లో ఫిర్యాదు చేయండి.",
            ],
            "more": ["కాల్ చేసినవారు మళ్లీ ఫోన్ చేసి సమస్య సరిచేస్తామన్నా యాప్‌ను మళ్లీ ఇన్‌స్టాల్ చేయకండి."],
        },
    },
    "qr_receive": {
        "patterns": [
            (r"(scan|scanning).{0,30}(qr|code)", 4),
            (r"qr.{0,30}(receive|refund|money|advance|collect|payment)", 4),
            (r"(क्यूआर|क्यू आर|qr).{0,30}(स्कैन)", 4),
            (r"(స్కాన్).{0,30}(క్యూఆర్|qr)", 4),
            (r"(క్యూఆర్|qr).{0,30}(స్కాన్)", 4),
        ],
        "related": ["collect_request", "prevention"],
        "en": {
            "title": "Scanning a QR code to receive money is a trick",
            "summary": "A QR code is for paying. If someone asks you to scan one to receive a refund, an advance or a payment, money will leave your account.",
            "steps": [
                "Do not scan it and do not enter your PIN.",
                "To receive money, share only your UPI ID or let the sender pay you.",
                "On marketplaces such as OLX, be careful with buyers who offer an advance or claim to be army officers.",
                "If you already scanned and paid, call your bank and 1930 at once.",
            ],
            "more": ["Receiving money never needs a PIN or a scan from you."],
        },
        "hi": {
            "title": "पैसे पाने के लिए QR कोड स्कैन करवाना एक चाल है",
            "summary": "QR कोड भुगतान करने के लिए होता है। अगर कोई रिफंड, एडवांस या भुगतान पाने के लिए आपसे QR स्कैन करवाए, तो आपके खाते से पैसे कटेंगे।",
            "steps": [
                "उसे स्कैन न करें और PIN न डालें।",
                "पैसे पाने के लिए सिर्फ़ अपनी UPI ID दें या भेजने वाले को खुद भुगतान करने दें।",
                "OLX जैसे बाज़ारों में एडवांस देने का प्रस्ताव रखने वाले या खुद को सेना का अधिकारी बताने वाले खरीदारों से सावधान रहें।",
                "अगर स्कैन करके भुगतान हो गया है, तो तुरंत बैंक और 1930 पर कॉल करें।",
            ],
            "more": ["पैसे पाने के लिए न PIN चाहिए, न आपको कुछ स्कैन करना होता है।"],
        },
        "te": {
            "title": "డబ్బు అందుకోవడానికి QR కోడ్ స్కాన్ చేయమనడం ఒక ఎత్తుగడ",
            "summary": "QR కోడ్ చెల్లించడానికి. రీఫండ్, అడ్వాన్స్ లేదా చెల్లింపు అందుకోవడానికి QR స్కాన్ చేయమని ఎవరైనా అడిగితే, మీ ఖాతా నుండి డబ్బు పోతుంది.",
            "steps": [
                "స్కాన్ చేయకండి, PIN ఎంటర్ చేయకండి.",
                "డబ్బు అందుకోవడానికి మీ UPI ID మాత్రమే ఇవ్వండి, లేదా పంపేవారినే చెల్లించనివ్వండి.",
                "OLX వంటి మార్కెట్‌ప్లేస్‌లలో అడ్వాన్స్ ఇస్తామనే లేదా ఆర్మీ అధికారినని చెప్పే కొనుగోలుదారుల పట్ల జాగ్రత్తగా ఉండండి.",
                "ఇప్పటికే స్కాన్ చేసి చెల్లించి ఉంటే, వెంటనే బ్యాంక్‌కు, 1930 కు కాల్ చేయండి.",
            ],
            "more": ["డబ్బు అందుకోవడానికి PIN గాని, మీరు ఏదైనా స్కాన్ చేయడం గాని అవసరం లేదు."],
        },
    },
}

_COMPILED = {
    pid: [(re.compile(pat, re.IGNORECASE), weight) for pat, weight in book["patterns"]]
    for pid, book in PLAYBOOKS.items()
}

# A question or a first-person statement, as opposed to a pasted scam message.
_QUESTION = re.compile(
    r"\?|\b(how|what|why|when|where|which|should|can|could|do|does|is|are|explain|tell me|help|steps|guide|"
    r"i|i'm|i've|my|me|someone|somebody|kaise|kya|kyun|ela|enti|cheppandi|batao|bataiye)\b"
    r"|(कैसे|क्या|क्यों|कृपया|बताएं|बताओ|समझाएं|मैंने|मुझे|मेरे|मेरा|मैं)"
    r"|(ఎలా|ఏమిటి|ఏం|ఎందుకు|చెప్పండి|వివరించండి|నేను|నాకు|నా )",
    re.IGNORECASE,
)
_ARTIFACT = re.compile(r"https?://|www\.|\b[\w.\-]{2,}@[a-z]{2,}\b|\b[6-9]\d{9}\b", re.IGNORECASE)
_FOLLOW_UP = re.compile(
    r"^(?:\s*)(how|what next|where|tell me more|more|details|steps|what should i prepare|what to prepare|and then|then what|ok|okay)\b"
    r"|(आगे|और बताओ|और बताएं|कैसे करूं|क्या करूं|फिर क्या|ఇంకా|తర్వాత|ఎలా చేయాలి|ఏం చేయాలి)",
    re.IGNORECASE,
)
_LANG_REQUEST = [
    (re.compile(r"\bin telugu\b|తెలుగులో|telugu me|telugu mein", re.IGNORECASE), "te"),
    (re.compile(r"\bin hindi\b|हिंदी में|हिन्दी में|hindi me|hindi mein", re.IGNORECASE), "hi"),
    (re.compile(r"\bin english\b|अंग्रेज़ी में|అంగ్లంలో|ఇంగ్లీష్‌లో", re.IGNORECASE), "en"),
]

MIN_SCORE = 3


def language_for(message: str, requested: Optional[str]) -> str:
    """The language the user asked for in words, else the one typed in, else the selected one."""
    for pattern, lang in _LANG_REQUEST:
        if pattern.search(message):
            return lang
    letters = [c for c in message if c.isalpha()]
    if letters:
        telugu = sum(1 for c in letters if "\u0c00" <= c <= "\u0c7f")
        hindi = sum(1 for c in letters if "\u0900" <= c <= "\u097f")
        if telugu / len(letters) > 0.3:
            return "te"
        if hindi / len(letters) > 0.3:
            return "hi"
    return requested if requested in LANGS else "en"


def _score(message: str) -> Optional[Tuple[str, int]]:
    best: Optional[Tuple[str, int]] = None
    for pid, patterns in _COMPILED.items():
        total = sum(weight for rx, weight in patterns if rx.search(message))
        if total >= MIN_SCORE and (best is None or total > best[1]):
            best = (pid, total)
    return best


def match(message: str) -> Optional[str]:
    """Playbook id for a question or first-person statement about a known topic, else None."""
    text = (message or "").strip()
    if not text or len(text) > 320 or _ARTIFACT.search(text) or not _QUESTION.search(text):
        return None
    found = _score(text)
    return found[0] if found else None


def match_follow_up(message: str, history: Optional[List[dict]]) -> Optional[str]:
    """For short replies such as "how do I do that?": the playbook of the last topic discussed."""
    text = (message or "").strip()
    if not history or len(text.split()) > 8 or not _FOLLOW_UP.search(text):
        return None
    for turn in reversed(history):
        if turn.get("role") == "user":
            pid = match(turn.get("content", ""))
            if pid:
                return pid
    return None


def render(pid: str, lang: str, follow_up: bool = False) -> dict:
    """Reply text, steps, quick replies and citation fields for a playbook in one language."""
    book = PLAYBOOKS[pid]
    lang = lang if lang in LANGS else "en"
    body, labels = book[lang], LABELS[lang]
    lines = [f"**{body['title']}**", "", body["summary"], ""]
    if follow_up:
        lines += [f"**{labels['more']}**"] + [f"- {item}" for item in body["more"]] + [""]
    lines += [f"**{labels['steps']}**"] + [f"{i}. {step}" for i, step in enumerate(body["steps"], 1)]
    if not follow_up and body["more"]:
        lines += ["", f"**{labels['more']}**"] + [f"- {item}" for item in body["more"]]
    lines += ["", f"**{labels['official']}:** {labels['official_line']}"]
    quick = [QUICK_Q[r][lang] for r in book["related"]] + [CHECK_REPLY[lang]]
    return {
        "reply": "\n".join(lines),
        "steps": body["steps"],
        "title": body["title"],
        "summary": body["summary"],
        "source": labels["source"],
        "quick_replies": quick,
        "language": lang,
    }
