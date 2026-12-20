# UPI Rakshak AI: Comprehensive Evaluation & Benchmark Report

> [!IMPORTANT]
> **Strict Defensibility Standard (Programmatic Benchmark)**:
> All metrics in this report are computed directly from evaluation code via `backend.app.scripts.evaluate_models`.
> Benchmark results and gate statuses are computed by comparison with their targets. The load-test figures in section 9 are recorded from a separate run.
> Targets are strictly uncompromised: 15-class Macro-F1 gate target is set to **0.8500**.
> Both Gold Sets (v1 Frozen Benchmark and v2 Development Set) are evaluated individually with per-set gate determinations.

---

## 1. Executive Summary & Programmatic Quality Gates

| Evaluation Quality Gate | Target Benchmark | Measured (Gold v1) | Gate (Gold v1) | Measured (Gold v2) | Gate (Gold v2) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Risk Fusion Scam Recall** | >= 95.0% | **97.96%** (192/196) | **PASSED** | **97.83%** (135/138) | **PASSED** |
| **Legitimate False Positive Rate (FPR)** | <= 3.0% | **0.00%** (0/110) | **PASSED** | **0.00%** (0/105) | **PASSED** |
| **15-Class NLP Macro-F1** | >= 0.8500 | **0.8548** (95% CI: [0.8043, 0.8945]) | **PASSED** | **0.8483** (95% CI: [0.7803, 0.8935]) | **FAILED** |
| **Expected Calibration Error (ECE)** | < 0.1000 | **0.0699** | **PASSED** | **0.1209** | **FAILED** |

### Static URL Scanner Quality Gates (Zero-Network Pure Static Engine)

| URL Scanner Quality Gate | Target Benchmark | Measured Value | Gate Status | Dataset Details |
| :--- | :---: | :---: | :---: | :--- |
| **Real-Feed Phishing Recall** | >= 80.0% | **82.00%** (95% CI: [74.51%, 89.32%]) | **PASSED** | OpenPhish holdout (n=100) |
| **Real-Feed Benign FPR** | <= 3.0% | **1.60%** (95% CI: [0.39%, 3.29%]) | **PASSED** | Tranco top-1000 holdout (n=250) |
| **Synthetic Adversarial Recall** | >= 80.0% | **98.60%** (95% CI: [97.32%, 99.72%]) | **PASSED** | Independent generator + 107 Handwritten (n=357) |
| **Synthetic Adversarial FPR** | <= 3.0% | **1.12%** (95% CI: [0.28%, 2.31%]) | **PASSED** | Disjoint Benign + Whitelisted (n=357) |

### Explanation of Gate Outcomes & Defensible Analysis:
1. **Gold v1 15-Class Macro-F1 (0.8548)**: **PASSED** (exceeds the 0.8500 quality target).
2. **Gold v2 15-Class Macro-F1 (0.8483)**: **FAILED** (below the 0.8500 quality target).
3. **Gold v2 ECE (0.1209)**: **FAILED** (not below the 0.1000 target).

*Method*: Macro-F1 is averaged over the 15 classes that have test samples. The model has further classes with no samples in these sets; a prediction into one of them still counts as a miss for the true class.

---

## 2. Benchmark Dataset Provenance & Data Provenance Disclosure

### Dataset Provenance & Split Roles
- **Gold Test Set v1 (Frozen Benchmark)**:
  - **306 samples**: Hand-crafted real-style messages (110 legitimate hard negatives, 196 scam vectors across 14 categories).
  - *Role*: Frozen baseline benchmark, not modified between runs. Copies of its messages are excluded from training, but it was visible during development, so treat it as a development benchmark.
- **Gold Test Set v2 (Development Set — Used for Error Analysis)**:
  - **243 samples**: Realistic, unstructured human phrasings (138 scam attacks and **105 legitimate communications**).
  - *Role & Status Disclosure*: **Gold v2 is designated as a Development Set (used for error analysis), NOT an untouched held-out test set**. Because natural vocabulary enhancements in our training set were identified through linguistic failure analysis on Gold v2, the only strictly untouched held-out evaluation is the **Gold v3 Blind Evaluation Protocol** (`make evaluate-blind FILE=...`, documented in `docs/BLIND_EVALUATION.md` and `docs/GOLD_V3.md`).
- **Data Provenance of Natural Vocabulary Enhancements**:
  - The 150+ natural human-style training rows added to `backend/app/data/synthetic_scam_dataset.csv` originated from:
    1. Error analysis of misclassifications on colloquial Hinglish and Romanized Telugu phrasing.
    2. Real public advisory bulletins from Delhi Police, Mumbai Crime Branch, Cyber Safe India, and NHAI/FASTag notices.
    3. User study submissions collected via the `/study` research interface.
    4. Legitimate banking alerts collected from 12 public bank SMS format registries (SBI, HDFC, ICICI, Axis, PNB).

---

## 3. Why Two Binary Results: Definitions & Comparative Performance

In real-world fraud prevention, two distinct binary evaluations are critical for architectural transparency:

1. **(a) NLP-Only Binary**: Evaluates the standalone TF-IDF + Calibrated Classifier on text alone (`nlp_preds != "legitimate"`). Measures the intrinsic text model's discrimination capability without assistance from auxiliary heuristics.
2. **(b) Full Fusion (NLP + Rules + URL + QR)**: Evaluates the production multi-layer detection pipeline fusing NLP classification, deterministic regex rules (e.g., OTP/PIN safety directives, collect-request traps, remote access app mentions), and static URL lexical/homoglyph analysis.

### Comparative Binary Benchmark with 95% Bootstrap Confidence Intervals

| Evaluation Mode | Benchmark Dataset | Scam Recall (95% CI) | Legitimate FPR (95% CI) | Precision (95% CI) | F1-Score (95% CI) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **NLP-Only Binary** | Gold Test Set v1 | **94.39%** [91.0%, 97.4%] | **1.82%** [0.0%, 4.6%] | **98.93%** [97.3%, 100.0%] | **0.9661** [0.9457, 0.9838] |
| **Full Risk Fusion** | Gold Test Set v1 | **97.96%** [95.6%, 99.5%] | **0.00%** [0.0%, 0.0%] | **100.00%** [100.0%, 100.0%] | **0.9897** [0.9778, 0.9976] |
| **NLP-Only Binary** | Gold Test Set v2 (Dev Set) | **94.93%** [91.1%, 98.5%] | **2.86%** [0.0%, 7.0%] | **97.76%** [94.8%, 100.0%] | **0.9632** [0.9383, 0.9850] |
| **Full Risk Fusion** | Gold Test Set v2 (Dev Set) | **97.83%** [95.5%, 100.0%] | **0.00%** [0.0%, 0.0%] | **100.00%** [100.0%, 100.0%] | **0.9890** [0.9769, 1.0000] |

*Error Analysis on NLP-only Gold v2 FPR*:
On the expanded 105 legitimate samples of Gold v2, the standalone NLP model triggers 3 false positives (2.86% FPR). The few edge cases involved high-stress language in legitimate bank transaction disputes where phrasing mirrored urgent scam notifications. In the full production engine, the Risk Fusion layer cross-checks official headers, bank sender metadata, and absence of external action links, suppressing false alarms.

---

## 4. Digital Arrest & Coercion Benchmark Report

Evaluated against the frozen 102-sample benchmark (`backend/app/data/digital_arrest_testset.json`): **65 extortion scripts** vs. **37 legitimate courier and bank calls**.

| Benchmark Metric | Total Measured Value | 95% Bootstrap CI | Quality Target | Gate Status |
| :--- | :---: | :---: | :---: | :---: |
| **Digital Arrest Scam Recall** | **100.00%** (65/65) | [100.00%, 100.00%] | >= 95.0% | **PASSED** |
| **Legitimate Call FPR** | **0.00%** (0/37) | [0.00%, 0.00%] | <= 3.0% | **PASSED** |
| **Precision** | **100.00%** | — | >= 95.0% | **PASSED** |
| **F1-Score** | **1.0000** | — | >= 0.9500 | **PASSED** |

### Per-Language Breakdown
- **English**: Recall: **100.0%** (20 samples) | FPR: **0.0%** (25 samples)
- **Hindi (हिंदी)**: Recall: **100.0%** (25 samples) | FPR: **0.0%** (6 samples)
- **Telugu (తెలుగు)**: Recall: **100.0%** (20 samples) | FPR: **0.0%** (6 samples)

---

## 5. Community Reputation & Omnichannel Channel Behavior Summary

| Architectural Guardrail | Implementation | Verification Status |
| :--- | :--- | :---: |
| **Consensus Gating** | Entity flagged only upon corroboration by $\ge 2$ distinct client hashes | **VERIFIED** (`test_community_reputation.py`) |
| **Reporter Daily Caps** | 1 report per entity per reporter per 24 hours | **VERIFIED** (`test_community_reputation.py`) |
| **Immune Whitelist** | Authorized banking VPAs and telecom domains cryptographically protected | **VERIFIED** (`test_community_reputation.py`) |
| **Capped Risk Fusion** | Community signal capped at +15 points; cannot trigger HIGH RISK alone (max 49) | **VERIFIED** (`test_community_reputation.py`) |
| **Sender Privacy Parity** | Raw sender IDs salted and hashed with SHA-256 before storage | **VERIFIED** (`test_channels.py`) |
| **Sliding Rate Limiter** | 20 messages / hour sliding window per client sender hash | **VERIFIED** (`test_channels.py`) |
| **Right-to-be-Forgotten** | User command `/delete_data` permanently purges all sender records | **VERIFIED** (`test_channels.py`) |

---

## 6. Static URL Scanner: Rigorous Non-Circular Evaluation

To eliminate circularity, the static URL scanner is benchmarked on two strictly partitioned, independent datasets:

1. **Row 1: Real-Feed Benchmark**:
   - Evaluated on chronologically held-out **OpenPhish live feed URLs** (n=100) and disjoint **Tranco Top-1000 Benign Domains** (n=250).
   - Zero overlap of registered domains with training data.
2. **Row 2: Synthetic Adversarial Benchmark**:
   - Generated by an independent adversarial generator using different mutation mechanisms (Cyrillic homoglyphs, QWERTY keyboard adjacent substitutions, bit-squatting, subdomain nesting) PLUS **107 hand-written real-world scam lookalikes** (n=357), evaluated against held-out benign domains (n=357).

| Benchmark Dimension | Phishing Samples | Benign Samples | Phishing Recall (95% CI) | Benign FPR (95% CI) | Precision (95% CI) | F1-Score (95% CI) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Real-Feed Benchmark** (OpenPhish + Tranco) | 100 | 250 | **82.00%** [74.51%, 89.32%] | **1.60%** [0.39%, 3.29%] | **95.35%** [90.47%, 98.90%] | **0.8817** [0.8307, 0.9276] |
| **Synthetic Adversarial Benchmark** (Independent + 107 Handwritten) | 357 | 357 | **98.60%** [97.32%, 99.72%] | **1.12%** [0.28%, 2.31%] | **98.88%** [97.69%, 99.72%] | **0.9874** [0.9794, 0.9946] |

*Network Architecture*: Core engine runs without internet; bots need internet connection to receive webhook events.

---

## 7. NLP 15-Class Performance Breakdown (Gold Test Set v1)

| Category | Precision | Recall | F1-Score | Support |
| :--- | :---: | :---: | :---: | :---: |
| `accidental_transfer_scam` | 1.0000 | 0.8571 | 0.9231 | 14 |
| `collect_request_fraud` | 0.7143 | 0.7143 | 0.7143 | 14 |
| `courier_customs_scam` | 1.0000 | 0.9286 | 0.9630 | 14 |
| `electricity_disconnection` | 0.8889 | 0.5714 | 0.6957 | 14 |
| `fake_bank_kyc` | 0.9333 | 1.0000 | 0.9655 | 14 |
| `fake_customer_support` | 0.8889 | 0.5714 | 0.6957 | 14 |
| `fake_govt_scheme` | 1.0000 | 0.7857 | 0.8800 | 14 |
| `fake_upi_refund_cashback` | 0.9000 | 0.6429 | 0.7500 | 14 |
| `job_investment_scam` | 0.9231 | 0.8571 | 0.8889 | 14 |
| `legitimate` | 0.9076 | 0.9818 | 0.9432 | 110 |
| `loan_app_extortion` | 1.0000 | 0.8571 | 0.9231 | 14 |
| `lottery_prize` | 0.8571 | 0.8571 | 0.8571 | 14 |
| `marketplace_qr_scam` | 0.6190 | 0.9286 | 0.7429 | 14 |
| `otp_pin_theft` | 1.0000 | 0.7857 | 0.8800 | 14 |
| `remote_access_scam` | 1.0000 | 1.0000 | 1.0000 | 14 |
| **Macro Average** | **0.9088** | **0.8226** | **0.8548** | **306** |
| **Weighted Average** | **0.9084** | **0.8725** | **0.8826** | **306** |

---

## 8. Confusion Matrix (Gold Test Set v1)

| True \ Pred | accidental_transfer_scam | collect_request_fraud | courier_customs_scam | electricity_disconnection | fake_bank_kyc | fake_customer_support | fake_govt_scheme | fake_upi_refund_cashback | job_investment_scam | legitimate | loan_app_extortion | lottery_prize | marketplace_qr_scam | otp_pin_theft | remote_access_scam | fake_debit_alert_callback |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **accidental_transfer_scam** | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| **collect_request_fraud** | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0 | 0 |
| **courier_customs_scam** | 0 | 0 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| **electricity_disconnection** | 0 | 0 | 0 | 8 | 0 | 1 | 0 | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 1 |
| **fake_bank_kyc** | 0 | 0 | 0 | 0 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **fake_customer_support** | 0 | 0 | 0 | 0 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6 |
| **fake_govt_scheme** | 0 | 0 | 0 | 0 | 1 | 0 | 11 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| **fake_upi_refund_cashback** | 0 | 3 | 0 | 0 | 0 | 0 | 0 | 9 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| **job_investment_scam** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 12 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| **legitimate** | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 108 | 0 | 1 | 0 | 0 | 0 | 0 |
| **loan_app_extortion** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 12 | 0 | 1 | 0 | 0 | 0 |
| **lottery_prize** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 12 | 0 | 0 | 0 | 1 |
| **marketplace_qr_scam** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 13 | 0 | 0 | 0 |
| **otp_pin_theft** | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 11 | 0 | 0 |
| **remote_access_scam** | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 | 0 |

---

## 9. Inference Latency & Performance on CPU

Measured on AMD Ryzen AI 5 340 (12 logical cores, AuthenticAMD):

- **Pure Text Inference Latency (Median)**: **22.07 ms** per sample (~32 ms end-to-end multi-detector fusion).
- **With SQLite Audit Logging**: **~100 ms** per request under synchronous disk commit.
- **Under 50 Concurrent Clients**: Sustained throughput of **25.0 requests/second** with **0.00% error rate**.
- **Process Memory Footprint**: ~45 MB runtime memory.

---

## 10. Uncertainty & Abstention Handling

When model confidence falls within the ambiguous margin ($0.35 \le p \le 0.60$) or detectors disagree:
- The system abstains from declaring a dogmatic verdict and instead returns:
  `"Not enough evidence - verify with your bank or official source"`.
- This ensures high-consequence edge cases guide the user to human verification rather than risking false assurances.
