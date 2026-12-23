# INTELLICLAIM — SYSTEM ARCHITECTURE DOCUMENT (SAD) & HIGH-LEVEL DESIGN (HLD)

**Document ID:** DOC-06-SAD-HLD  
**Lifecycle Phase:** Phase 6 (System Architecture & Technical Design)  
**Tier:** Tier 1 — The Inception Pack (Foundational Baseline)  
**Target Domain:** Indian Health Insurance Adjudication & TPA Workflows  
**Target Release:** v1.0 Integrated Release (React 18 + FastAPI + SQLite)  
**Current Status:** Synchronized with Implemented v1.0 Codebase  
**Date:** November 2026  

---

## 1. Architectural Vision & Guiding Principles

The architecture of **IntelliClaim** resolves a sharp engineering challenge: **executing multi-layer visual pixel forensics, PDF table extraction, Indian statutory tariff math, and clinical correlation in milliseconds**, backed by a calm role-separated React web application.

### Core Architectural Principles

1. **Zero-Friction Local & Container Deployment:** Runs cleanly out of the box with zero heavy cloud dependencies using **FastAPI + SQLite (`data/intelliclaim_hcx.db`) + Vite React 18**, while packing Dockerfiles (`backend/Dockerfile`, `frontend/Dockerfile`) for container deployment.
2. **Modular 4-Domain Python Engine Design:** Forensics (`forensics/`), Document Extraction (`ocr/`), Adjudication & Clinical Rules (`adjudication/`), and ABDM Exchange Persistence (`hcx/`) operate as clean, unit-tested services behind FastAPI routers.
3. **Deterministic Glass-Box Statutory Computation:** Financial deductions and fraud indicators are driven by explicit deterministic mathematics (ELA compression deltas, CLAHE noise variance, CGHS benchmarks, IRDAI formulas) rather than opaque black-box ML scores — ensuring 100% legal defensibility before the Insurance Ombudsman.
4. **Role-Specific Presentation & Deliberate Safety:** A clean editorial **13-page (14-route) React + Tailwind CSS** portal separates public visitors (`/`, `/about`, `/compliance`, `/manual`, `/login -> /?login=1`), Claims Officers, SIU Fraud Investigators, Hospital Desks, and Leadership Admins, using hover-to-learn glossary tooltips, a centered glassmorphic Login modal (`/`), and **Zero Keyboard Shortcuts** (click-only confirmation modals).

---

## 2. System Context View (C4 Model — Level 1)

The System Context diagram illustrates how IntelliClaim sits at the center of the healthcare claims ecosystem:

```
┌────────────────────────┐                               ┌────────────────────────┐
│ Hospital Billing Desk  │                               │ TPA Claim Adjudicator  │
│ (Uploads Bills & Forms)│                               │ (Reviews & Decides)    │
└───────────┬────────────┘                               └───────────▲────────────┘
            │                                                        │
            │ REST / Multipart                                       │ WebSocket / HTTP
            ▼                                                        │
┌────────────────────────────────────────────────────────────────────┴────────────┐
│                                                                                 │
│                       INTELLICLAIM COPILOT PLATFORM                             │
│                                                                                 │
│   • Multi-Modal Ingestion & PII Redaction (DPDP Act)                            │
│   • Forensic Document Integrity & Pixel Tamper Detection (ELA)                  │
│   • Optical Character Recognition (OCR) & Line-Item Table Extraction            │
│   • Indian Statutory Engine (IRDAI 1-Hour SLA, Section 45, CGHS Rates)          │
│   • Machine Learning Risk Scoring (XGBoost) & Glass-Box Explainability (SHAP)   │
│                                                                                 │
└───────────┬────────────────────────────────────────────────────────┬────────────┘
            │                                                        │
            │ Internal Cache Query (<15ms)                           │ REST / SQL
            ▼                                                        ▼
┌────────────────────────┐                               ┌────────────────────────┐
│ IIB ROHINI Registry &  │                               │ Core Insurance ERP     │
│ CGHS Tariff Master     │                               │ (TCS BaNCS, Guidewire) │
└────────────────────────┘                               └────────────────────────┘
```

---

## 3. Container View & Implemented Technology Stack (C4 Model — Level 2)

In **v1.0**, the live application runs cleanly across two cohesive runtime containers (`frontend` and `backend`) backed by persistent local SQLite storage and in-memory TTL registries:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                            CLIENT / PRESENTATION LAYER (Port 3000)                     │
│   React 18 + Vite + Tailwind CSS + React Router (13 Pages / 14 Routes, Editorial UI)   │
│   • Public & Help: `/` Home (centered `LoginModal`), `/about`, `/compliance`           │
│     (`#privacy`, `#regulatory`), `/manual`, `/login` (redirects to `/?login=1`)        │
│   • Officer: `/queue` Claims Queue, `/workspace` Claim Review Screen (50/50 split),    │
│     `/archive` Completed Records, `/forensic-lab` Fraud Alert Summary                  │
│   • Fraud SIU: `/queue` Flagged Claims Queue, `/forensic-lab` Bill Forensic Check,     │
│     `/siu-intel` Linked Claims & Fraud Patterns, `/archive` Completed Records          │
│   • Hospital: `/hospital` Hospital Cashless Desk (ROHINI-isolated), `/archive`         │
│   • Leadership: `/analytics` Claims & Savings Overview, `/admin` Staff, Registries &   │
│     Activity Log, `/queue` Claims Oversight, plus `/onboarding` Role Tour              │
│   • Safety Standards: Hover `JargonTooltip`, DPDP `PII Masked`, Zero Hotkeys           │
└───────────────────────────────────────────▲────────────────────────────────────────────┘
                                            │ HTTP / REST + GZip JSON + Binary PDF
┌───────────────────────────────────────────▼────────────────────────────────────────────┐
│                           FASTAPI BACKEND GATEWAY (Port 8000)                          │
│   Python FastAPI (`backend/app/main.py`) + Structured JSON Access Logger               │
│   • `/api/v1/auth`: Login (brute-force throttle), HttpOnly/Bearer JWT & Logout (`jti`) │
│   • `/api/v1/forensics`: Raw EXIF upload preservation, presets, PDFs & Ombudsman PDF   │
│   • `/api/v1/claims`: Presets, unified upload (`/analyze-upload`), multi-policy & PDF  │
│   • `/api/v1/hcx`: ABDM HCX gateway, `/claims/inbox`, `/siu/intelligence`, `/summary`  │
│   • `/api/v1/admin`: Admin whitelist users, password rotation, NMC/ROHINI/CGHS, audit  │
│   • Sliding-Window Rate Limiter (180 req/min) & `/health` (12 active engine probes)    │
└──────────────────┬───────────────────────────────────────────────────┬─────────────────┘
                   │                                                   │
                   ▼                                                   ▼
┌──────────────────────────────────────────┐   ┌─────────────────────────────────────────┐
│    NORMALIZED SQLITE RELATIONAL STORE    │   │      24h TTL REGISTRY & HASH INDEX      │
│   `data/intelliclaim_hcx.db` (FK = ON)   │   │   `module_d_validators.py`              │
│   • 13 Normalized Tables: 9 core tables  │   │   • SHA-256 Duplicate & Cross-Policy    │
│     (`hospitals`, `doctors`, `cghs_...`) │   │     `person_event_key` persisted in DB  │
│     + `users`, `revoked_tokens`,         │   │   • SQLite-backed NMC & ROHINI lookup   │
│     `hcx_replay_guard`, `system_audit...`│   │     with 24-hour TTL cache              │
└──────────────────────────────────────────┘   └─────────────────────────────────────────┘
```

### Implemented Technology Selection Rationale

| Layer | Implemented Stack (v1.0) | Future Cloud Scale Path | Engineering Rationale |
| :--- | :--- | :--- | :--- |
| **API Backend** | **FastAPI + Uvicorn (Python 3.14 / 3.11+)** | FastAPI Horizontal Pods | Fast async request handling, Pydantic validation, auto Swagger `/docs`, GZip compression, and structured JSON logging (`logger.py`). |
| **UI Layer** | **React 18 + Vite + Tailwind + React Router** | Nginx / CDN Edge | Upgraded from early prototypes into a clean, scrollable 13-page (14-route) role-based web platform with distinct visual themes per user team. |
| **Database** | **Normalized SQLite (`data/intelliclaim_hcx.db`)** | PostgreSQL 16 + MongoDB | 13 normalized tables (9 core claim/registry tables + `users`, `revoked_tokens`, `hcx_replay_guard`, `system_audit_events`) with `PRAGMA foreign_keys = ON` and `ON DELETE CASCADE`; zero external DB daemon setup required. |
| **OCR & PDF Extraction** | **Offline `RapidOCR` ONNX + `PyMuPDF` (`fitz`)** | GPU PaddleOCR Cluster | Runs completely locally (`rapidocr_onnxruntime`) on arbitrary bill photos & scanned PDFs, isolating GST & 100+ IRDAI consumables. |
| **CV Forensics** | **OpenCV + Pillow + NumPy + Piexif** | GPU Image Workers | 4-layer inspection: DQT-calibrated ELA, Structural Border Masking, Anti-Flattening CLAHE Noise Shield, and raw upload EXIF preservation. |
| **Statutory & Clinical Rules** | **Pure Deterministic Python (`adjudication/`)** | Modular Microservices | Evaluates Room Tiers, 1%/2% SI, Multi-Policy Contribution vs. Life/PA Stacking, 38 ICD-10 pathways, 44 CGHS benchmarks & A4 PDF Letters. |

---

## 4. Component View: Actual Implemented Backend Modules (`backend/app/services/`)

The backend business logic is cleanly organized into four service packages probed live by `/health` (**12 active engines**):

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                      BACKEND SOURCE TREE (`backend/app/services/`)                     │
├────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                        │
│  1. VISUAL DOCUMENT FORENSICS (`backend/app/services/forensics/`)                      │
│     ├── `ela_analyzer.py`: Vectorized NumPy ELA, EXIF transpose & DQT calibration.     │
│     ├── `noise_analyzer.py`: CLAHE lighting normalization & WhatsApp Q=68 whiteout net │
│     ├── `structural_masker.py`: Filters genuine table grids & barcodes to kill FPs.   │
│     ├── `metadata_inspector.py`: Parses EXIF/software signatures (`Adobe Photoshop`).  │
│     └── `multi_modal_engine.py`: Fuses all 4 signals into composite risk & overlays.   │
│                                                                                        │
│  2. DOCUMENT, LOCAL OCR & TABLE PARSING (`backend/app/services/ocr/`)                  │
│     ├── `ocr_engine.py`: Offline `RapidOCR` ONNX wrapper with 2x upscaling & rows.     │
│     ├── `pdf_processor.py`: Dual-engine PyMuPDF + RapidOCR scanned-PDF text extractor. │
│     ├── `table_extractor.py`: Dynamic OCR/regex table parser, GST, bullets & notes.    │
│     └── `clinical_categorizer.py`: Word-boundary matching over 100+ IRDAI consumables. │
│                                                                                        │
│  3. STATUTORY, CLINICAL & MULTI-POLICY (`backend/app/services/adjudication/`)          │
│     ├── `statutory_rules.py`: Sec 45, 30d/24m/36m waits, Day-Care, Room Tiers & 1%/2%. │
│     ├── `multi_policy_engine.py`: 100% Life/PA Stacking vs IRDAI Pro-Rata Contribution. │
│     ├── `clinical_correlator.py`: 38 ICD-10 pathways, MLC/FIR, Intoxication, Never-Ev. │
│     ├── `cghs_rates.py`: 44 SQLite-backed NABH/Non-NABH CGHS procedure benchmarks.     │
│     ├── `module_d_validators.py`: SQLite-backed NMC & ROHINI + Person Key + 24h Cache. │
│     └── `settlement_letter_generator.py`: Streams A4 statutory PDF settlement letters. │
│                                                                                        │
│  4. ABDM HCX EXCHANGE & PERSISTENCE (`backend/app/services/hcx/`)                      │
│     ├── `hcx_protocol.py`: ABDM HCX v1.2 FHIR normalization & JWS/JWE verification.    │
│     ├── `claim_queue.py`: Sync end-to-end orchestration, holds & decision routing.     │
│     └── `claim_db.py`: 13 normalized SQLite tables (`data/intelliclaim_hcx.db`).       │
│                                                                                        │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. End-to-End Execution Sequence (v1.0 Claim Journey)

Below is the chronological sequence detailing what happens under the hood when a hospital submits a claim:

```
Hospital Desk         FastAPI Gateway       Forensics & PDF         Rules & Registries      Adjudicator UI
     │                      │                      │                       │                      │
     │ 1. POST /claims/hcx  │                      │                       │                      │
     │──(PDF / Img / JSON)─►│                      │                       │                      │
     │                      │ 2. Raw Byte Preserve │                       │                      │
     │                      │    & Init 1-Hr SLA ─►│                       │                      │
     │                      │                      │                       │                      │
     │                      │ 3. Parallel Dispatch │                       │                      │
     │                      │─────────────────────►│                       │                      │
     │                      │                      │ • CV Deskew & CLAHE   │                      │
     │                      │                      │ • ELA Pixel Tampering │                      │
     │                      │                      │ • SHA-256 Hash Check  │                      │
     │                      │                      │ • Table Regex & GST   │                      │
     │                      │                      │                       │                      │
     │                      │ 4. Extracted Payload │                       │                      │
     │                      │◄─────────────────────│                       │                      │
     │                      │                      │                       │                      │
     │                      │ 5. Evaluate Statutory, Clinical & Multi-Policy                      │
     │                      │─────────────────────────────────────────────►│                      │
     │                      │                      │ • Sec 45 & 30d/24m    │                      │
     │                      │                      │ • Room Tiers & 1%/2%  │                      │
     │                      │                      │ • Multi-Policy Split  │                      │
     │                      │                      │ • 38 ICD-10 & MLC/Nev │                      │
     │                      │                      │ • Line Bullets & Notes│                      │
     │                      │                      │                       │                      │
     │                      │ 6. Consolidated Settlement & Forensics       │                      │
     │                      │◄─────────────────────────────────────────────│                      │
     │                      │                      │                       │                      │
     │                      │ 7. Persist SQLite & Audit Event              │                      │
     │                      │    (`data/intelliclaim_hcx.db`)              │                      │
     │                      │                                              │                      │
     │                      │ 8. Push Real-Time Notification to Queue                             │
     │                      │────────────────────────────────────────────────────────────────────►│
     │                      │                                                                     │
     │                      │                      [Elapsed Time: 18 Seconds]                     │
     │                      │                                                                     │
     │                      │                                              9. Adjudicator Opens   │
     │                      │                                                 Split-Screen Review │
     │                      │                                              10. 1-Click Approval   │
     │                      │◄────────────────────────────────────────────────────────────────────│
     │                      │                      │                       │                      │
     │ 11. Approval Voucher │                      │                       │                      │
     │◄─────────────────────│                      │                       │                      │
```

---

## 6. Detailed Design of Key Algorithms

### 6.1 Error Level Analysis (ELA) Tampering Detection Algorithm

Error Level Analysis works on the premise that digital JPEG images lose information at a predictable rate when re-saved at a specific compression level.

If an original bill was compressed by a scanner at 85% quality, and a fraudster edits a single number (e.g., changing `₹10,000` to `₹70,000`) in Photoshop and re-saves the image, the modified text area now has a different error level compared to the rest of the document.

```
                    ERROR LEVEL ANALYSIS (ELA) PIPELINE
  ┌─────────────────┐
  │ Original Image  │ ────┐
  └─────────────────┘     │
                          ▼
                  ┌───────────────┐
                  │ Re-compress   │ ──► Saved in memory at uniform 95% JPEG quality
                  └───────┬───────┘
                          │
  ┌───────────────────────┘
  ▼
[ Calculate Absolute Difference: |Original - Recompressed| ]
  │
  ▼
[ Dynamic Contrast Scale: Pixel_Value = Diff * Scale_Factor (e.g., 20x) ]
  │
  ▼
[ Output ELA Heatmap: High error areas glow bright magenta/white ]
```

* **Mathematical Formula:**
  $$\text{Diff}(x, y) = |\text{Image}_{\text{orig}}(x, y) - \text{Image}_{\text{recompress}}(x, y)|$$
  $$\text{ELA}(x, y) = \min(255, \text{Diff}(x, y) \times \text{ScaleFactor})$$
* **Interpretation:** Unmodified areas appear as a dark, uniform gray speckled noise. Spliced or digitally modified numbers glow brightly with distinct high-frequency edges.

---

### 6.2 Line-Item Spatial Table Extraction Algorithm

Indian hospital bills rarely have standard computer-readable tabular tags. Tesseract OCR outputs a flat stream of bounding boxes: `[word, left, top, width, height]`.

IntelliClaim groups these bounding boxes into structured rows and columns using **Spatial Bounding-Box Clustering**:

1. **Vertical Projection & Row Clustering:** Sort words by their `top` coordinate. Words whose vertical centers differ by less than `0.5 × Line_Height` are clustered into the same horizontal line.
2. **Horizontal Column Alignment:** Identify column headers (`Date`, `Particulars`, `Rate`, `Qty`, `Amount`) using keyword anchors. Compute vertical boundary lines for each column.
3. **Line-Item Entity Extraction:** Map each row into a standardized JSON line item:

   ```json
   {
     "line_number": 4,
     "item_name": "ICU Bed Charges (Day 1 to 3)",
     "category": "INTENSIVE_CARE_UNIT",
     "billed_quantity": 3,
     "billed_unit_rate": 12500.00,
     "billed_total_amount": 37500.00
   }
   ```

---

### 6.3 Declarative Regulatory Rule Engine

Rules are implemented using the **Specification Pattern**. Every regulatory statute is an isolated, testable class with a single evaluation method:

```python
class Section45Rule(BaseRegulatoryRule):
    """
    Enforces Section 45 of the Insurance Act, 1938.
    Policies active for >= 3 years cannot be questioned for non-disclosure.
    """
    def evaluate(self, claim_context: ClaimContext) -> RuleResult:
        vintage_days = (claim_context.admission_date - claim_context.policy_inception_date).days
        if vintage_days >= 1096: # 3 Continuous Years
            return RuleResult(
                rule_id="IRDAI_SEC_45",
                status="PROTECTED",
                is_repudiation_blocked=True,
                message="Policy vintage > 3 years. Rejection on non-disclosure grounds is legally barred."
            )
        return RuleResult(rule_id="IRDAI_SEC_45", status="UNRESTRICTED")
```

---

## 7. Security, Privacy & Network Architecture

### 7.1 Data Protection & DPDP Compliance Architecture

* **Encryption Standards:**
  * **In Transit:** All external and internal service communications enforced via **TLS 1.3** with strict cipher suites.
  * **At Rest:** Active SQLite storage (`data/intelliclaim_hcx.db`) and future enterprise PostgreSQL / MongoDB volumes secured via OS/volume **AES-256** encryption.
* **Data Residency:** All database clusters and compute nodes are strictly bound to Indian geographic boundaries (e.g., AWS Region `ap-south-1` Mumbai or local on-premises hardware) to satisfy IRDAI data localization circulars.

### 7.2 Role-Based Access Control (RBAC) Matrix (`frontend/src/config/roles.js`)

| User Role | Portal Color Theme | Queue, Workspace & Archive | Forensic Lab & SIU Intel | Hospital Portal | Executive Analytics & Admin |
| :--- | :--- | :--- | :--- | :---: | :---: |
| **Claims Officer** (`officer`) | Indigo (`#4F50FF`) | Full `/queue`, `/workspace`, `/archive` | Fraud Alert Summary (`/forensic-lab`) | No | No |
| **SIU Fraud Investigator** (`siu`) | Amber (`#FFAE00`) | `/queue` (Flagged) & `/archive` | Full Lab (`/forensic-lab`) & `/siu-intel` | No | No |
| **Hospital TPA Desk** (`hospital`) | Coral (`#FF6B3D`) | `/archive` (Own ROHINI records) | No | `/hospital` (Own ROHINI Upload, Queries & Vouchers) | No |
| **Leadership Admin** (`admin`) | Deep Ocean Teal (`#05404A`) | Full Organization Access (`/queue`, `/workspace`, `/archive`) | Full Audit Access (`/forensic-lab`, `/siu-intel`) | Full Oversight (`/hospital`) | Full Executive & Governance (`/analytics`, `/admin`) |

*(Note: Public routes `/`, `/about`, `/compliance`, `/manual`, `/login` -> `/?login=1`, and authenticated `/onboarding` Role Tour remain cleanly accessible across all 4 roles.)*

---

## 8. Actual Deployment Topology (`docker-compose.yml` & Windows Launchers)

* **1-Click Windows Launch:** [`START_INTELLICLAIM.bat`](../START_INTELLICLAIM.bat) launches FastAPI on port `8000` (`127.0.0.1`) and Vite React on port `3000`.
* **Containerized Deployment (`docker-compose.yml`):**

```yaml
version: '3.8'

services:
  backend:
    build:
      context: .
      dockerfile: backend/Dockerfile
    container_name: intelliclaim-backend
    ports:
      - "8000:8000"
    environment:
      - PYTHONPATH=/app

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    container_name: intelliclaim-frontend
    ports:
      - "3000:80" # Nginx serving Vite build + proxying /api/v1/ to backend:8000
    depends_on:
      backend:
        condition: service_healthy
```

---

## 9. Architecture Decision Records (ADRs) Summary

* **ADR-01: FastAPI Microservice Gateway**  
  * *Decision:* Chosen for async throughput, Pydantic validation, GZip support for base64 heatmaps, and live OpenAPI `/docs`.
* **ADR-02: Zero-Config SQLite Persistence (`claim_db.py`) over Heavy Container Databases**  
  * *Context:* Academic evaluation and single-node TPAs need zero-setup portability without provisioning external Postgres/Mongo/Redis daemons first.  
  * *Decision:* Persist ABDM HCX claims and audit trails in SQLite (`data/intelliclaim_hcx.db`) with clean separation for future Postgres/Redis enterprise scaling.
* **ADR-03: 4-Layer Pixel Forensics (ELA + DQT + CLAHE Noise Shield + EXIF) over Custom Deep CNN**  
  * *Decision:* Deterministic compression + spatial noise math runs in ~150–250 ms without requiring huge labeled Indian bill datasets, while resisting WhatsApp `Q=68` flattening and preserving transparent stamps.
* **ADR-04: Deterministic Statutory & Clinical Rules with Line-by-Line Bullet Officer Notes over Black-Box ML**  
  * *Decision:* All financial deductions, multi-policy pro-rata splits, room tier downgrades, and clinical/accident rules map explicitly to IRDAI policy clauses, making every decision Ombudsman-defensible and human-readable.
* **ADR-05: Role-Separated 13-Page (14-Route) React App with Zero Keyboard Shortcuts**  
  * *Decision:* Clear separation between public pages (`/`, `/about`, `/compliance`, `/manual`), centered Login popup modal (`LoginModal` with `/login -> /?login=1`), role-colored portals, 50/50 Claim Review Screen, Completed Records archive, Forensic Lab, SIU Intelligence, and Admin Governance — strictly omitting keyboard shortcuts (`Zero Keyboard Shortcuts Active`) to prevent accidental payout approvals.

---

## 10. Summary & Transition to Database Design

With the System Architecture Document finalized:

* Every microservice, data boundary, forensic pipeline, and statutory gate has a clear technical blueprint.
* We are now ready to design the exact tabular schemas, MongoDB collections, and Redis keys in **Document 07: Database Design Document (DDD) & ERD / Data Dictionary**.

---
*End of Document 06 — System Architecture Document (SAD) & High-Level Design (HLD).*
