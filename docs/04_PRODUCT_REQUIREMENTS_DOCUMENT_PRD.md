# INTELLICLAIM — PRODUCT REQUIREMENTS DOCUMENT (PRD)

**Document ID:** DOC-04-PRD  
**Lifecycle Phase:** Phase 4 (Requirements Engineering & Analysis)  
**Tier:** Tier 1 — The Inception Pack (Foundational Baseline)  
**Target Domain:** Indian Health Insurance Adjudication & TPA Workflows  
**Target Release:** v1.0 Integrated Release (13-Page Role Platform across 14 Routes + Multi-Modal Forensics & Statutory Copilot)  
**Current Status:** Synchronized with Implemented v1.0 Codebase  
**Date:** November 2026  

---

## 1. Product Overview & Strategic Goals

### 1.1 Purpose of this Document

This Product Requirements Document (PRD) serves as the authoritative functional and technical contract between product planning, machine learning engineering, backend development, and user interface design for **IntelliClaim (Horizon 1: Cashless Claims Copilot)**. It translates the strategic vision (Doc 01), the business justification (Doc 02), and user personas (Doc 03) into concrete, testable engineering specifications.

### 1.2 Core Value Proposition

IntelliClaim is an AI-powered claims copilot designed to empower medical claim adjudicators at Indian Third-Party Administrators (TPAs) and health insurance companies. It takes messy, multi-page scanned hospital bills, extracts itemized billing records, detects digital PDF/image tampering through pixel forensics, benchmarks charges against Indian government tariffs (CGHS), enforces IRDAI statutory rules, and presents the adjudicator with an explainable, 1-click decision workbench—slashing adjudication time from **52 minutes to under 5 minutes**.

### 1.3 Key Measurable Success Metrics (KPIs)

* **Adjudication Velocity:** 90th percentile (P90) claim review time reduced to `< 6 minutes`.
* **SLA Compliance:** Zero avoidable breaches of the IRDAI **1-Hour Cashless Pre-Authorization SLA** on complete submissions.
* **Tamper Detection Recall:** Detection of `> 90%` of digitally modified (Photoshop/Acrobat) amounts, dates, or signatures.
* **Fairness & Customer Protection:** False positive query rate maintained at `< 4.0%` to protect genuine patients.
* **Legal Defensibility:** 100% of risk scores backed by human-readable, Ombudsman-compliant audit explanations.

---

## 2. Scope & MoSCoW Prioritization Matrix

To ensure disciplined execution and avoid feature creep, requirements are strictly prioritized using the **MoSCoW** framework:

```
                            MOSCOW FEATURE SCOPE MATRIX (v1.0 ACTUAL BUILD)
  ┌─────────────────────────────────────────────────────────────────────────────┐
  │ MUST HAVE (IMPLEMENTED IN v1.0 BUILD)                                       │
  │ • Multi-page PDF/Image ingestion (`PyMuPDF` + pure-Python fallback)         │
  │ • DPDP-compliant PII redaction (`PII Masked / PII Visible` toggle)          │
  │ • Table extractor with 100+ IRDAI non-payables & GST summary isolation      │
  │ • Offline `RapidOCR` ONNX raster bill reader + `/claims/analyze-upload`     │
  │ • Normalized 13-table SQLite schema (`PRAGMA foreign_keys = ON`: 9 core     │
  │   claim/registry tables + `users`, `revoked_tokens`, `hcx_replay_guard`,    │
  │   `system_audit_events`)                                                    │
  │ • 4-Layer Forensics: ELA+DQT, Structural Masking, CLAHE Noise Shield & EXIF │
  │ • SHA-256 Claim Duplicate + Person-Event Multi-Policy Fingerprinting        │
  │ • 44 CGHS Benchmarks, 1%/2% SI & Room Tier Downgrades (`General Ward` etc)  │
  │ • Multi-Policy Contribution Splits & 100% Life/PA Stacking Simulator        │
  │ • Section 45, 30-day/24-mo/36-mo Waits, 38 ICD-10 Pathways, RTA/MLC &       │
  │   Surgical Never-Events with Per-Line Bullet Findings & Custom Officer Note │
  │ • Editorial 13-Page (14-Route) Role Portal (`/`, `/about`, `/compliance`,   │
  │   `/manual`, `/login -> /?login=1`, `/onboarding`, `/queue`, `/archive`,    │
  │   `/workspace`, `/forensic-lab`, `/siu-intel`, `/hospital`, `/analytics`,   │
  │   `/admin`), Centered Login Modal, Hover Jargon Tips, Zero Hotkeys & PDFs   │
  ├─────────────────────────────────────────────────────────────────────────────┤
  │ SHOULD HAVE (FUTURE PRODUCTION SCALE ENHANCEMENTS)                          │
  │ • Multilingual regional settlement letter translations                      │
  │ • Production GPU PaddleOCR worker cluster for handwritten doctor notes      │
  │ • Live government NHA/NMC production mTLS registry credentials              │
  ├─────────────────────────────────────────────────────────────────────────────┤
  │ COULD HAVE (HORIZON 2 EXPANSION)                                            │
  │ • Motor insurance accidental damage photo forensics                         │
  │ • Multi-insurer actuarial XGBoost scoring trained on live portfolio ledgers │
  ├─────────────────────────────────────────────────────────────────────────────┤
  │ WON'T HAVE (STRICTLY OUT OF SCOPE)                                          │
  │ • US Medical Coding (CPT/HCPCS/DRG)                                         │
  │ • Direct payment gateway disbursement (Razorpay/bank APIs)                  │
  │ • Accidental hotkey/keyboard-shortcut payout triggers                       │
  └─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Detailed Functional Specifications (Epics & Features)

---

### EPIC 1: Document Ingestion, Pre-Processing & Privacy (ING)

#### Feature ING-01: Multi-Format Document Ingestion

* **User Story:** *As an adjudicator or hospital desk operator, I want to upload claim documents in various common file formats, so that I can process files without manual format conversion.*
* **Inputs:** Scanned PDF (single or multi-page), JPG, JPEG, PNG, TIFF. Max file size: 30 MB per document; up to 50 pages per claim package.
* **Processing Logic:**
  1. Validate file format against mime-types.
  2. If PDF, render each page as a normalized 300 DPI image array in memory.
  3. Generate unique `document_id` and store raw document securely.
* **Outputs:** Normalized array of image frames ready for downstream forensics and OCR.
* **Acceptance Criteria:**
  * Ingestion of a 15-page PDF completes in `< 4 seconds`.
  * Rejects corrupt or password-protected PDFs with a clear error prompt.

#### Feature ING-02: Computer Vision Image Pre-Processing & Quality Guardrails

* **User Story:** *As an adjudicator, I want crooked, skewed, or dark mobile phone photos automatically cleaned, so that OCR accuracy is maximized.*
* **Processing Logic:**
  1. **Deskewing:** Calculate text orientation angle using Hough Line Transform and rotate to 0° upright.
  2. **Adaptive Contrast Normalization:** Apply CLAHE (Contrast Limited Adaptive Histogram Equalization) to balance faded carbon-copy pharmacy bills.
  3. **Blur Detection:** Compute the Laplacian variance. If variance is below threshold (`< 100`), flag page as `BLURRY_UNREADABLE`.
* **Outputs:** Cleaned image stream + Quality Score metadata.
* **Acceptance Criteria:**
  * Auto-rotates upside-down or sideways pages to upright orientation.
  * Warns user immediately if a document page is too blurry for reliable legal verification.

#### Feature ING-03: DPDP-Compliant PII Redaction & Data Masking

* **User Story:** *As a compliance officer, I want patient Aadhaar, PAN, and contact details masked by default, so that our organization complies with the Digital Personal Data Protection (DPDP) Act 2023.*
* **Processing Logic:**
  1. Run regex scanners across extracted text for 12-digit Aadhaar patterns (`\d{4}\s?\d{4}\s?\d{4}`) and 10-character PAN patterns (`[A-Z]{5}[0-9]{4}[A-Z]{1}`).
  2. Apply digital black bounding boxes over matching coordinates on the displayed image.
  3. Mask values in the UI data view (e.g., `XXXX-XXXX-8921`), with an explicit permission-logged "Unmask" button.
* **Outputs:** Masked display view + Audit log entry when PII is unmasked.
* **Acceptance Criteria:**
  * 100% of standard 12-digit Aadhaar and PAN strings are masked by default.

---

### EPIC 2: Forensic Document Integrity & Tampering Engine (FOR)

```
                     DOCUMENT FORENSIC PIPELINE
  ┌───────────────┐     ┌─────────────────────────────────────────────────┐
  │ Uploaded Bill │ ──► │ 1. SHA-256 Cryptographic Hash Check             │
  └───────────────┘     │    (Catches exact duplicate bills instantly)     │
                        ├─────────────────────────────────────────────────┤
                        │ 2. PDF Metadata & Software Tag Analysis         │
                        │    (Flags files edited in Photoshop/Canva)      │
                        ├─────────────────────────────────────────────────┤
                        │ 3. Error Level Analysis (ELA) Heatmap           │
                        │    (Highlights digitally spliced numbers/text)  │
                        └─────────────────────────────────────────────────┘
```

#### Feature FOR-01: Error Level Analysis (ELA) Pixel Tamper Heatmap

* **User Story:** *As an investigator, I want to see a visual heatmap of image compression inconsistencies, so that I can instantly detect if bill numbers, totals, or dates were edited in Photoshop.*
* **Processing Logic:**
  1. Save the incoming document image at a known uniform JPEG compression quality (95%).
  2. Calculate the absolute pixel-by-pixel difference between the original image and the recompressed version.
  3. Scale the difference dynamically to amplify compression artifacts.
  4. Areas modified digitally post-generation exhibit higher error variance (different compression history) and illuminate as bright white/magenta pixels.
  5. Calculate a `Tamper_Confidence_Score` (0.0 to 1.0) based on localized high-frequency clusters.
* **Outputs:** Visual ELA Heatmap image + Tamper Confidence Score + Flagged Bounding Boxes.
* **Acceptance Criteria:**
  * Accurately detects and visually highlights text altered in Photoshop or MS Paint on a standard bill scan.
  * Generation of ELA heatmap takes `< 1.5 seconds` per page.

#### Feature FOR-02: PDF Metadata & Digital Artifact Inspector

* **User Story:** *As an investigator, I want to inspect the underlying software metadata of the uploaded document, so that I know if it came from legitimate billing software or an image editing suite.*
* **Processing Logic:**
  1. Parse PDF object dictionary and EXIF metadata tags.
  2. Inspect `Creator`, `Producer`, `ModDate`, and embedded font tables.
  3. Flag suspicious creator signatures: `Adobe Photoshop`, `Adobe Illustrator`, `Canva`, `GIMP`, `Microsoft Paint`.
  4. Flag font discrepancies (e.g., if the invoice total uses a different un-embedded TrueType font compared to the rest of the bill).
* **Outputs:** Metadata Audit Summary (`origin_software`, `created_date`, `modified_date`, `suspicious_tool_flag: boolean`).
* **Acceptance Criteria:**
  * Flags any PDF generated or edited using desktop image manipulation tools.

#### Feature FOR-03: Duplicate & Cross-Policy Fingerprinting (`module_d_validators.py`)

* **User Story:** *As an adjudicator, I want instant notification if this exact bill or a second policy for the same admission is filed, so that duplicate payouts or undisclosed multi-policy over-claims are stopped.*
* **Processing Logic:**
  1. Compute SHA-256 claim fingerprint (`Hospital_ID + Patient + Admission_Date + Billed_Amount`) AND separate cross-policy `person_event_key` (ignoring `policy_number`).
  2. Query indexed in-memory store backed by persistent SQLite claim history (`data/intelliclaim_hcx.db`).
  3. Flag exact resubmissions as `AUTO_REJECTED_DUPLICATE`, and same-person multi-policy indemnity submissions as `HOLD_MULTI_POLICY_CONTRIBUTION`.
* **Outputs:** Duplicate / Multi-Policy coordination alert + IRDAI Contribution Split summary.

#### Feature FOR-04: Anti-Flattening CLAHE Noise Residual Shield (`noise_analyzer.py`)

* **Processing Logic:**
  1. Apply CLAHE lighting normalization and extract high-frequency spatial noise residuals.
  2. Detect synthetic digital whiteout boxes and spliced text even when EXIF tags are stripped and bills are recompressed over WhatsApp (`Q=68`).
  3. Guard transparent RGBA hospital stamps with clean white-background compositing (`_safe_to_white_rgb`) and `< 32px` dimension guards.

---

### EPIC 3: Intelligent Medical Information Extraction (EXT)

#### Feature EXT-01: Hybrid Document Extraction & Layout Table Parser

* **User Story:** *As an adjudicator, I want multi-column hospital bills extracted into structured tables, so that I don't have to re-type line items manually.*
* **Processing Logic:**
  1. **Dual Extraction Strategy (`pdf_processor.py` & `table_extractor.py`):**
     * *Digital Vector PDFs:* `PyMuPDF` (`fitz`) plus a pure-Python content-stream fallback classifies pages (`INVOICE_BILL`, `DISCHARGE_SUMMARY`, `PHARMACY_PRESCRIPTION`, `LAB_REPORT`) and extracts digital text tables cleanly.
     * *Structured Text / Future Handwritten OCR Hook:* Dynamic regex line parser (`extract_from_text_lines`) with GST tax summary isolation and 100+ IRDAI non-payable mapping; GPU `PaddleOCR` / `Tesseract` cluster reserved cleanly for handwritten scanned slips at enterprise scale.
  2. Perform line and column clustering using spatial coordinates to detect tabular grids.
  3. Extract core header entities:
     * Patient Name, Age, Gender, Policy/Card Number.
     * Hospital Name, Address, **ROHINI Hospital Code (13 digits)**.
     * Treating Doctor Name, **NMC/State Medical Council Reg No**.
     * Date of Admission (DOA), Date of Discharge (DOD).
     * Final Diagnosis (mapped to ICD-10 category).
  4. Extract line-item table columns: `[Item Description | Category | Unit Price | Qty | Total Amount]`.
* **Outputs:** Normalized structured JSON schema.
* **Acceptance Criteria:**
  * Extraction achieves `> 92%` field accuracy on scanned machine-printed Indian hospital bills, and `100%` on digital PDFs.
  * Correctly categorizes items into: `Room & Nursing`, `ICU/CCU`, `Pharmacy/Drugs`, `Diagnostics/Lab`, `Operation Theatre & Surgeon`, `Consumables/Others`.

---

### EPIC 4: Indian Regulatory & Statutory Rule Engine (REG)

```
                            STATUTORY COMPLIANCE FLOW
  ┌─────────────────────────┐
  │ Extracted Claim Payload │
  └────────────┬────────────┘
               │
               ├─► Rule REG-01: Calculate Minutes Left on IRDAI 1-Hour SLA Clock
               ├─► Rule REG-02: Check Policy Age (Insurance Act 1938, Section 45)
               ├─► Rule REG-03: Check Diagnosis against 36-Month PED Waiting Period
               ├─► Rule REG-04: Compare Line Items against CGHS Benchmark Ceiling
               └─► Rule REG-05: Calculate Room Rent 1% Sum Insured Sub-Limit Deductions
```

#### Feature REG-01: IRDAI 1-Hour Cashless SLA Countdown Engine

* **User Story:** *As a TPA adjudicator, I want a persistent countdown timer showing the remaining time to meet IRDAI's 1-hour cashless authorization deadline, so that claims are never delayed past legal limits.*
* **Processing Logic:**
  1. `SLA_Start_Time` recorded the moment the hospital API/portal transmits the file.
  2. `Time_Elapsed = Current_Time - SLA_Start_Time`.
  3. `Time_Remaining = 60 minutes - Time_Elapsed`.
  4. Dynamically assign queue priority badges:
     * `🟢 GREEN (Normal):` > 30 minutes remaining.
     * `🟡 AMBER (Warning):` 15 to 30 minutes remaining.
     * `🔴 RED (CRITICAL):` < 15 minutes remaining (auto-pinned to top of adjudicator queue).
* **Outputs:** Real-time countdown widget in UI + automated queue re-sorting.
* **Acceptance Criteria:**
  * Claims with `< 15 mins` remaining are visually highlighted and prioritized at the top of the queue.

#### Feature REG-02: Section 45 (Insurance Act 1938) Incontestability Guardrail

* **User Story:** *As an adjudicator, I want the system to alert me if a policy is older than 3 continuous years, so that I do not raise unlawful misrepresentation queries that violate Section 45.*
* **Processing Logic:**
  1. Compute `Policy_Vintage_Years = (Claim_Admission_Date - Policy_Inception_Date) / 365.25`.
  2. If `Policy_Vintage_Years >= 3.0`:
     * Set `Section_45_Protected = TRUE`.
     * Disable standard "Pre-Existing Disease Non-Disclosure" query options in the workbench.
     * Display compliance banner: *"Section 45 Protected: Policy vintage > 3 years. Rejection on non-disclosure grounds is legally prohibited unless clear, incontrovertible criminal fraud is proven."*
* **Outputs:** Section 45 Compliance Badge + Guardrail restrictions on rejection workflows.
* **Acceptance Criteria:**
  * Prevents accidental issuance of non-disclosure rejections for policies older than 36 months.

#### Feature REG-03: Pre-Existing Disease (PED) 36-Month Waiting Period Rule

* **User Story:** *As an adjudicator, I want to automatically verify if the diagnosed ailment falls within the newly mandated IRDAI 36-month waiting period.*
* **Processing Logic:**
  1. Map diagnosed condition to standard PED categories (e.g., Hypertension, Diabetes, Cataract, Joint Replacement).
  2. Compare against `Policy_Vintage_Years`.
  3. If `Policy_Vintage_Years < 3.0` and diagnosis matches a specific PED waiting period clause:
     * Flag: `PED_WAITING_PERIOD_ACTIVE`.
     * Pre-calculate the eligible versus ineligible claim amount.
* **Outputs:** PED Risk Flag + Clause reference.
* **Acceptance Criteria:**
  * Correctly flags declared pre-existing conditions occurring before the 36-month threshold.

#### Feature REG-04: CGHS Tariff Benchmark Reconciliation

* **User Story:** *As an adjudicator, I want line items compared against standard government CGHS ceiling rates, so that inflated hospital charges are automatically caught.*
* **Processing Logic:**
  1. Match extracted billing line items against CGHS rate master database based on hospital tier (Tier 1 Metro vs Tier 2) and accreditation (NABH vs Non-NABH).
  2. Calculate `Price_Variance_Percentage = ((Billed_Rate - Benchmark_Rate) / Benchmark_Rate) * 100`.
  3. If `Price_Variance_Percentage > 50%`:
     * Flag line item in AMBER.
     * Calculate suggested deductible amount.
* **Outputs:** Itemized markup analysis + Recommended deduction amount.
* **Acceptance Criteria:**
  * Accurately identifies inflated procedure and diagnostic charges exceeding CGHS benchmark ceilings.

---

### EPIC 5: Deterministic Risk Composite & Glass-Box Line Explainability (MLR)

#### Feature MLR-01: Multi-Modal Forensic & Clinical Risk Scoring
* **Active v1.0 Pipeline:** Computes a deterministic weighted forensic confidence score (`0.0%` to `99.0%`) combining DQT-calibrated ELA anomalies, CLAHE Noise Residual discontinuities, EXIF software alerts, Structural Masking, Statutory breaches, Clinical/ICD-10 pathway coherence (38 pathways), and NMC/ROHINI verification (`composite_confidence`, `overall_fraud_risk`).
* **Risk Triage Bands:**
  * **🟢 AUTHENTIC_CLEAN:** Uniform compression history, registries valid, statutory math reconciled.
  * **🟡 REVIEW / STATUTORY CUTS:** Room tier downgrade, 1%/2% SI excess, non-payable consumables, or clinical query needed.
  * **🔴 TAMPERING_CONFIRMED / CRITICAL:** High-confidence Photoshop splicing, WhatsApp whiteout box, cancelled NMC doctor license, or hospital surgical never-event -> escalate to `/forensic-lab` (SIU).

#### Feature MLR-02: Glass-Box Line-by-Line Bullet Findings & Officer Notes
* **Implemented Output:** Instead of opaque black-box ML numbers, every hospital bill row attaches plain-English `finding_bullets` explaining *what* failed (e.g., IRDAI non-payable exclusion, Room Cap excess, CGHS variance, or pixel edit) alongside a custom `officer_note` right under the item. *(Phase-2 Roadmap: Optional actuarial Gradient Boosted Trees model trained once multi-year historical insurer claim data is connected.)*

---

### EPIC 6: 13-Page (14-Route) Editorial Role-Based Web Portal & Adjudication Flows (UIW)

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│            INTELLICLAIM 13-PAGE (14-ROUTE) ROLE-BASED WEB ARCHITECTURE (PORT 3000)     │
├────────────────────────────────────────────────────────────────────────────────────────┤
│  PUBLIC & INFORMATIONAL ROUTES:                                                        │
│  • `/` Home Page: Editorial hero, 4-step workflow, 4-role overview cards, & centered   │
│    glassmorphic `LoginModal` popup (plus hover glossary tooltips `JargonTooltip`)      │
│  • `/about` About Us: Product mission, promises & Clean-vs-Altered bill inspector      │
│  • `/compliance` Privacy & Compliance: Unified DPDP Act 2023 (`#privacy`) & Indian     │
│    statutory/regulatory architecture (`#regulatory`)                                   │
│  • `/manual` User Manual: Searchable statuses, SOPs, safety rules & A–Z dictionary     │
│  • `/login` Login Redirect: Redirects cleanly to `/?login=1` to open the Login modal   │
├────────────────────────────────────────────────────────────────────────────────────────┤
│  AUTHENTICATED ROLE PORTALS (`ProtectedRoute` via HttpOnly/Bearer JWT + RBAC):         │
│  • `/onboarding` Role Tour: Role-tailored interactive walkthrough                      │
│  • `/queue` Claims Queue (Officer/Admin) / Flagged Claims Queue (SIU): Live SLA inbox  │
│  • `/archive` Completed Records: Read-only archive of Approved/Rejected claims & PDFs  │
│  • `/workspace` Claim Review Screen (Indigo 50/50 Split):                              │
│      LEFT PANE: Hospital Bill / Signed Insurance Document Viewer + Zoom                │
│      RIGHT PANE Tabs:                                                                  │
│        1) Final Payable Summary (1%/2% SI, Room Tiers, Multi-Policy Split & PDF)       │
│        2) Bill Breakdown & Officer Notes (Bulleted per-line analysis + GST + Adjust)   │
│        3) Patient, Registries & Timeline (Section 45, NMC, ROHINI, Audit log)          │
│      BOTTOM ACTION BAR: [ Approve ] [ Raise Query ] [ Escalate to SIU ] (Click-Only    │
│                         Modals; ZERO Keyboard Shortcuts Active for Officer Safety!)    │
│  • `/forensic-lab` Bill Forensic Check (Amber SIU Full Lab / Officer Summary View):    │
│      Side-by-side zoomed Original vs ELA Edit Heatmap vs CLAHE Noise + EXIF + Verdict  │
│  • `/siu-intel` Linked Claims & Fraud Patterns: Cross-claim doctor & hospital clusters │
│  • `/hospital` Hospital Cashless Desk (Coral): 3-step submit, Queries & Vouchers       │
│  • `/analytics` Claims & Savings Overview (Deep Teal): Savings, SLA & CSV export       │
│  • `/admin` Staff, Registries & Activity Log (Deep Teal): Whitelist, NMC/ROHINI/CGHS   │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

#### Feature UIW-01: Hover-to-Learn Jargon & User Help System
* Moving the cursor over any dotted technical/legal term (`SLA`, `ROHINI`, `Section 45`, `ELA`, `CLAHE`, `Contribution Clause`, `Waiting Period`, `Never Event`, `MLC`) opens an instant contextual tooltip without clicking.

#### Feature UIW-02: Deliberate Click Decision Engine & A4 PDF Settlement Letters
* **[Approve Cashless] / [Query Hospital] / [Escalate to SIU]:** Every financial decision requires explicit click confirmation inside a dedicated modal (keyboard shortcuts are intentionally omitted across the app).
* **[Download Letter (PDF)]:** Streams an official 1-page A4 statutory settlement letter (`GET /api/v1/claims/preset/{preset_id}/settlement-letter` or `POST /api/v1/claims/generate-settlement-letter`).

---

## 4. Non-Functional Requirements (NFRs)

```
┌───────────────────────┬──────────────────────────────────────────────────────────────┐
│ NFR CATEGORY          │ SPECIFICATION & METRIC                                       │
├───────────────────────┼──────────────────────────────────────────────────────────────┤
│ 1. Latency & Speed    │ • OCR + ELA + Scoring completed in < 25s for 10-page claim.  │
│                       │ • UI page load and split-screen rendering in < 800ms.        │
├───────────────────────┼──────────────────────────────────────────────────────────────┤
│ 2. Reliability & HA   │ • 99.9% uptime (24/7/365 emergency cashless support).       │
│                       │ • Graceful degradation: if ELA fails, OCR & rules continue.  │
├───────────────────────┼──────────────────────────────────────────────────────────────┤
│ 3. Security & DPDP    │ • AES-256 encryption at rest; TLS 1.3 in transit.            │
│                       │ • Zero patient data leaves Indian jurisdiction.             │
│                       │ • Immutable audit trail recording every user click/decision. │
├───────────────────────┼──────────────────────────────────────────────────────────────┤
│ 4. Concurrency        │ • System handles 50 concurrent active adjudicators with      │
│                       │   zero performance degradation.                              │
└───────────────────────┴──────────────────────────────────────────────────────────────┘
```

---

## 5. Technical Interface Data Contracts (Sample JSON)

### 5.1 Analysis Response Schema (`POST /api/v1/claims/analyze`)

```json
{
  "claim_id": "CLM-2026-98214",
  "sla_status": {
    "elapsed_minutes": 18,
    "remaining_minutes": 42,
    "urgency": "NORMAL_GREEN"
  },
  "compliance_checks": {
    "policy_vintage_years": 4.2,
    "section_45_active": true,
    "ped_waiting_period_breached": false,
    "rohini_id_verified": true
  },
  "forensic_integrity": {
    "tamper_detected": false,
    "tamper_confidence": 0.08,
    "duplicate_detected": false,
    "metadata_clean": true
  },
  "financial_reconciliation": {
    "total_claimed_amount": 42000.00,
    "suggested_deductions": 4000.00,
    "net_eligible_amount": 38000.00,
    "flagged_line_items": [
      {
        "line_no": 4,
        "description": "Appendectomy Procedure Fee",
        "billed_rate": 42000.00,
        "cghs_ceiling_rate": 38000.00,
        "variance_percentage": 10.5,
        "reason": "Exceeds CGHS Tier-1 benchmark tariff"
      }
    ]
  },
  "risk_assessment": {
    "overall_fraud_score": 24,
    "risk_band": "LOW_RISK",
    "recommended_action": "APPROVE_WITH_DEDUCTION",
    "explainable_reasons": [
      "No digital pixel manipulation detected in bill images",
      "Hospital ROHINI ID matches national registry",
      "Policy active > 4 years; Section 45 protected"
    ]
  }
}
```

---

## 6. Definition of Done (DoD) & Acceptance Sign-Off

A feature in this PRD is considered complete and production-ready only when:

1. **Code Complete:** Core functionality implemented and passes automated unit tests with `> 80%` test coverage.
2. **Regulatory Verified:** All calculation logic matches IRDAI 2024 Master Circular rules and Insurance Act 1938 Section 45 definitions.
3. **Forensically Validated:** Tested against a verified test suite of both genuine bills and tampered (Photoshop altered) invoices.
4. **Adjudicator Tested:** Successfully executed end-to-end within the split-screen workbench in `< 30 seconds`.
5. **Security Certified:** Verified zero PII exposure without explicit audit logging.

---
*End of Document 04 — Product Requirements Document (PRD).*
