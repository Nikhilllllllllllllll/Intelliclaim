# IntelliClaim — AI Insurance Fraud Detection & Claims Adjudication Platform

> **Helping Indian Health Insurers and TPAs approve honest cashless hospital claims calmly in minutes — while catching edited bills, fake doctor credentials, and rule violations before payout.**

---

## 1. Quick Start: How to Launch the Live View

### Option A: One-Click Windows Launch (Recommended)
1. Double-click **[`START_INTELLICLAIM.bat`](START_INTELLICLAIM.bat)** inside the project folder.
2. Two server windows will open cleanly (Backend API on port `8000` and Web Portal on port `3000`), and your browser will automatically open:
   * **Web Platform:** `http://localhost:3000/`
   * **Interactive API Docs (Swagger):** `http://127.0.0.1:8000/docs`

### Option B: Manual Terminal Launch (Python 3.11+ — Tested on 3.11 & 3.14)
If you prefer starting from PowerShell manually (replace `<PROJECT_ROOT>` with your repo path, and use `.venv\Scripts\python.exe`, `py -3`, or `python` on `PATH`), open two terminals:

**Terminal 1 — FastAPI Backend (Port 8000):**
```powershell
$env:PYTHONPATH = (Get-Location).Path
# Use .venv\Scripts\python.exe if present, otherwise py -3 / python
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — React Web Portal (Port 3000):**
```powershell
cd frontend
npm.cmd run dev
```

Then open **`http://localhost:3000/`** in Chrome or Edge.
*(Note: [`START_INTELLICLAIM.bat`](START_INTELLICLAIM.bat) automatically prefers `.venv\Scripts\python.exe`, then `where python`, then `py -3`, with local `%LOCALAPPDATA%\Python` fallback if present.)*

---

## 2. What Problem IntelliClaim Solves

Every year in India, insurance companies lose huge sums to **Fraud, Waste, and Abuse (FWA)** — digitally altered invoices, inflated room charges, ghost doctors, and multi-policy double dipping.

At the same time, **IRDAI regulations** require insurers to decide initial hospital cashless requests within **60 minutes (1 Hour)**. Human officers only get ~5 minutes per file:
* If they rush to beat the 1-hour timer, fraudulent or overcharged bills slip through.
* If they investigate slowly by hand, genuine patients wait at hospital discharge counters and the insurer breaches IRDAI rules.

**IntelliClaim resolves this dilemma** by scanning images for tampering, parsing line items, checking Indian statutory rules, verifying medical diagnosis pathways, and handing the officer clear bullet points in seconds.

---

## 3. Website Walkthrough — Explore Every Page & Role

IntelliClaim is built as a **13-page role-based web platform across 14 routes** (including a clean `/login` redirect), assigning distinct visual color themes and strict permissions to each user group:

| Route | Screen Name & Purpose | Who Accesses It |
| :--- | :--- | :--- |
| **`/`** | **Home Page** — Public landing overview, 4-step workflow, 4-role workspace cards, and the centered glassmorphic **Login** popup modal (`LoginModal`) | Everyone |
| **`/about`** | **About Us** — Mission story, engineering principles, and interactive Clean-vs-Altered bill inspector (`See How It Thinks`) | Everyone |
| **`/compliance`** | **Privacy & Compliance** — Unified DPDP Act 2023 offline privacy guarantees (`#privacy`) and Indian statutory/regulatory rules (`#regulatory`) | Everyone |
| **`/manual`** | **User Manual** — Searchable claim status guide, common situations playbook, safety rules, and A–Z plain-English dictionary | Everyone |
| **`/login`** | **Login Redirect** — Redirects cleanly to `/?login=1` and opens the centered sign-in popup modal on the Home page | Everyone |
| **`/onboarding`** | **Role Tour** — Interactive walkthrough tailored to the logged-in team role | All Authenticated Roles |
| **`/queue`** | **Claims Queue / Flagged Claims Queue** — Live SQLite claims inbox, 1-hour SLA Urgency Bar, search, and filters | Claims Officers, SIU, Leadership |
| **`/archive`** | **Completed Records** — Read-only archive of finalized Approved and Rejected claims, signed documents, and Settlement PDFs | Claims Officers, SIU, Hospitals, Leadership |
| **`/workspace`** | **Claim Review Screen** — **50/50 Split Workspace**: Bill / Signed Document canvas on left; Final Payable Summary, Multi-Policy Split, Bill Breakdown + Officer Notes, and Timeline on right | Claims Officers, Leadership |
| **`/forensic-lab`** | **Bill Forensic Check** — SIU investigators get zoomed Original vs ELA Edit Heatmap & CLAHE Noise maps + EXIF/DQT + Ombudsman Dossier PDF + Clear/Confirm Fraud verdict; Claims Officers see a simplified Fraud Alert Summary with `Escalate to SIU` | SIU Investigators, Claims Officers, Leadership |
| **`/siu-intel`** | **Linked Claims & Fraud Patterns** — Cross-claim doctor, ROHINI facility, and duplicate/person-event risk cluster intelligence | SIU Investigators, Leadership |
| **`/hospital`** | **Hospital Cashless Desk** — Coral-orange facility portal for 3-step cashless submission (with mandatory Signed Insurance Doc), `Queries to Answer`, and `All Claims` / Settlement PDFs scoped strictly to the facility's ROHINI code | Hospital TPA Desks, Leadership |
| **`/analytics`** | **Claims & Savings Overview** — Deep-teal executive dashboard tracking 1% cap savings, blocked fraud exposure, SLA adherence, hospital watchlist, and CSV export | Leadership Admin |
| **`/admin`** | **Staff, Registries & Activity Log** — Manage the 7-account authorized staff whitelist, active status & password rotation, NMC/ROHINI/CGHS registries, and global saved activity log | Leadership Admin |

### Key Built-In Safety & Usability Features
* **Hover-to-Learn Jargon Tooltips:** Move your mouse over any dotted insurance or forensic term (`SLA`, `ROHINI`, `Section 45`, `ELA`, `CLAHE`, `ICD-10`, `DPDP`) — a plain-English explanation pops up automatically without clicking.
* **Deliberate Click Safety (Zero Keyboard Shortcuts):** To protect multitasking officers from accidentally pressing `A` or `E` and authorizing a multi-lakh payout, every financial decision requires explicit clicks and confirmation modals.
* **Line-by-Line Officer Notes:** Instead of cryptic numbers, every billing line explains in plain bullet points *what* failed and prints a custom **Officer Note** right underneath.

---

## 4. Core Engines Implemented in the Backend

### Module A — 4-Layer Visual Document Forensics (`backend/app/services/forensics/`)
* **Vectorized ELA + DQT Quality Calibration (`ela_analyzer.py`):** Compares compression artifacts to catch edited amounts while calibrating for scanner JPEG quality (`DQT` markers) and protecting crisp transparent stamps with white-background compositing.
* **Structural Masking (`structural_masker.py`):** Filters out natural printed table borders and barcodes so clean bills avoid false alarms (`AUTHENTIC_CLEAN`).
* **Anti-Flattening Noise Shield (`noise_analyzer.py`):** Uses CLAHE normalization to catch pure-white digital whiteout boxes even after EXIF metadata is stripped and images are compressed over WhatsApp (`Q=68`).
* **Raw EXIF Metadata Inspector (`metadata_inspector.py` & `forensics.py`):** Preserves original bytes during upload (no pre-resave wiping) to catch Adobe Photoshop / editing software traces.

### Module B — Offline RapidOCR, Multi-Page PDF & Bill Parsing (`backend/app/services/ocr/`)
* **Local Offline RapidOCR (`ocr_engine.py`):** Runs completely locally via `rapidocr-onnxruntime` (zero external Google Vision API calls or DPDP cloud leakages), extracting bounding boxes and clustering text rows cleanly on any uploaded hospital bill image.
* **Dual-Engine PDF Ingestion (`pdf_processor.py`):** Uses PyMuPDF (`fitz`) with automatic RapidOCR fallback on scanned image-only PDFs + pure-Python fallback to separate multi-page packets (`INVOICE_BILL`, `DISCHARGE_SUMMARY`, `PHARMACY_PRESCRIPTION`, `LAB_REPORT`).
* **Unified Upload Pipeline & Table Extractor (`clinical_categorizer.py`, `table_extractor.py`, `/claims/analyze-upload`):** Enforces word-boundary matching across **100+ IRDAI Non-Payables consumables**, isolates GST tax lines, parses arbitrary uploaded bill photos/PDFs cleanly, and feeds real extracted items + statutory cuts + A4 Settlement Letters straight to the UI.

### Module C — Indian Statutory Rules, Medical Intelligence & Multi-Policy Engine (`backend/app/services/adjudication/`)
* **Room Tier Downgrades & 1%/2% SI Limits (`statutory_rules.py`):** Evaluates all bed rows (including General Ward → ICU split stays), enforces both policy room tiers (`GENERAL_WARD` vs `SINGLE_PRIVATE`) and `1% SI` (`2% ICU`) limits, scaling surgeon and OT fees proportionally.
* **Multi-Policy Contribution & Life/PA Stacking (`multi_policy_engine.py`):** Tracks the **person + hospital + date** across multiple policies (`module_d_validators.py`). Allows Fixed-Benefit plans (10 Term Life / Critical Illness / PA policies) to stack 100%, while splitting Health Indemnity bills pro-rata under IRDAI’s Contribution Clause so combined payouts stay capped at 100% of admissible medical expenses.
* **38 Clinical Pathways, Accidents, Exclusions & Hospital Mishaps (`clinical_correlator.py`):** Validates `ICD-10` diagnoses across 38 major Indian conditions, detects unknown/rare conditions safely (`UNMAPPED` instead of guessing), checks RTA Police **FIR/MLC**, catches alcohol/intoxication/cosmetic exclusions, detects surgical **Never Events** (retained sponges), checks medication quantities (>4 units/day), and enforces 30-day/24-month waiting periods, 0-day Day-Care exemptions, Co-Surgery (50% secondary), Disease Sub-limits, Senior Co-Pay, and **IRDAI 5-Year Health Moratorium (Section 45 / 60 Months)**.
* **Official A4 Settlement PDF Generator (`settlement_letter_generator.py`):** Streams clean, print-ready settlement letters (`GET /api/v1/claims/preset/{id}/settlement-letter` and `POST /api/v1/claims/generate-settlement-letter`).

### Module D & F — Normalized SQLite Database, Security Auth, Registries & ABDM HCX (`backend/app/services/hcx/`)
* **13-Table Normalized Relational SQLite Store (`claim_db.py`):** Enforces `PRAGMA foreign_keys = ON` and `ON DELETE CASCADE` inside `data/intelliclaim_hcx.db` across **9 core domain tables** (`hospitals`, `doctors`, `cghs_tariffs` [44 benchmarks], `policyholders`, `policies`, `hcx_claims`, `claim_line_items`, `claim_audit_events`, and `submitted_claim_fingerprints`) plus **4 security/audit tables** (`users` [7-account salted `scrypt` RBAC whitelist], `revoked_tokens` [server-side JWT logout denylist], `hcx_replay_guard` [ABDM HCX `jti` replay protection], and append-only `system_audit_events`).
* **24-Hour Cached SQLite Registry Validation (`module_d_validators.py`):** Cross-checks NMC doctor license status + fuzzy name matching and NHA ROHINI hospital empanelment directly against SQLite master tables with a 24-hour TTL cache.
* **5 Versioned FastAPI Routers:** `/api/v1/auth` (`auth.py`), `/api/v1/forensics` (`forensics.py`), `/api/v1/claims` (`claims.py`), `/api/v1/hcx` (`hcx.py`), and `/api/v1/admin` (`admin.py`).

---

## 5. Honest Design Choices & Production Path

* **Transparent Formulas vs Black-Box ML:** Instead of relying purely on opaque ML probabilities, all financial deductions use legally defensible deterministic formulas backed by CGHS benchmarks, forensic pixel signals, and Ombudsman-ready citations.
* **Modular Backend Engines:** 12 core backend services probed live via `GET /health` across `forensics/`, `ocr/`, `adjudication/`, and `hcx/`, persisted in 13 normalized SQLite tables (`data/intelliclaim_hcx.db`) with `.github/workflows/ci.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml` (port `3000` Nginx + port `8000` FastAPI), and JSON access logging (`logger.py`) ready for cloud scale.

---

## 6. How to Run All Automated Verification Tests

Double-click **[`RUN_ALL_TESTS.bat`](RUN_ALL_TESTS.bat)** (or pass `--no-pause` / set `CI=1` for automated terminals) to run all **12 standalone/`TestClient` suites** without needing a running server, or execute them individually from PowerShell:

```powershell
$env:PYTHONPATH = (Get-Location).Path
python tests/test_statutory_adjudication.py
python tests/test_table_ocr.py
python tests/test_forensics_demo.py
python tests/test_multi_modal_forensics.py
python tests/test_module_d_validators.py
python tests/test_pdf_and_clinical_correlation.py
python tests/test_hcx_pipeline.py
python tests/test_inbox_and_settlement_pdf.py
python tests/test_api_endpoints.py
python tests/test_edge_cases_and_gaps.py
python tests/test_ocr_and_normalized_db.py
python tests/test_redteam_regressions.py
```

*(Note: All 12 suites above also run automatically in [`.github/workflows/ci.yml`](.github/workflows/ci.yml) on Python 3.11 alongside the Node 20 `npm run build` check.)*

### Live End-to-End Workbench Test (`tests/test_e2e_workbench.py`)
`tests/test_e2e_workbench.py` tests live HTTP traffic against a running Backend (`127.0.0.1:8000`) and Frontend (`localhost:3000`). Launch the app with [`START_INTELLICLAIM.bat`](START_INTELLICLAIM.bat), set valid staff credentials, and run:
```powershell
$env:PYTHONPATH = (Get-Location).Path
$env:INTELLICLAIM_TEST_EMAIL = "<authorized-staff-email>"
$env:INTELLICLAIM_TEST_PASSWORD = "<authorized-staff-password>"
python tests/test_e2e_workbench.py
```
*(When running `RUN_ALL_TESTS.bat`, `test_e2e_workbench.py` runs automatically if both servers and both env vars are active, and skips cleanly otherwise.)*

*Academic, technical architecture, and website content specifications (`DOC-01` through `DOC-08`, including [`08_WEBSITE_PAGES_AND_CONTENT_ARCHITECTURE.md`](docs/08_WEBSITE_PAGES_AND_CONTENT_ARCHITECTURE.md)) are synchronized with this live v1.0 release inside [`docs/`](docs/).*
