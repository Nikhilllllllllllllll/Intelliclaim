# Document 08: Website Pages & Content Architecture Guide
**Document ID:** DOC-08-WPCA  
**Product:** IntelliClaim Health Assurance Copilot  
**Current Status:** Synchronized with Implemented v1.0 Codebase (`13 Pages / 14 Routes`)  
**Scope:** Complete Public Website, Centered Login Modal & Authenticated Role Workspaces (`frontend/src/App.jsx`)

---

## 1. Architecture Summary: 13 Pages Across 14 Routes

IntelliClaim separates public informational pages from authenticated, role-restricted operational workspaces while sharing one calm visual language (`#F7F5EB` warm paper surface, `#18181D` ink, `#4F50FF` indigo brand accent, and role-specific accent bands).

* **Unified Compliance Decision (Option B Implemented):** Rather than splitting thin pages across `/privacy` and `/regulatory`, IntelliClaim unifies both into **`/compliance` (`CompliancePage.jsx`)** with two direct footer anchor sections: **`/compliance#privacy`** (`Privacy & Data Safety`) and **`/compliance#regulatory`** (`Regulatory Architecture`).
* **Centered Login Popup Modal (Zero Standalone Login Page):** Clicking **Login** in the top `Navbar` or **Authorized Login** in the `Footer` opens the centered glassmorphic **`LoginModal`** directly over the Home Page (`/`). Visiting **`/login`** redirects cleanly via `<Navigate to="/?login=1" replace />` and opens the modal automatically.
* **Fallback Guard:** Unknown routes (`*`) redirect cleanly to `/`.

---

## 2. Complete Route & Screen Directory (`frontend/src/App.jsx`)

| # | Route | Component | Plain-English Screen Name | Access Level | Primary Role / Audience |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | **`/`** | `HomePage.jsx` | **Home Page** (+ centered `LoginModal`) | Public | Everyone |
| 2 | **`/about`** | `AboutUsPage.jsx` | **About Us** | Public | Decision Makers, Hospitals, Evaluators |
| 3 | **`/compliance`** | `CompliancePage.jsx` | **Privacy & Compliance** (`#privacy`, `#regulatory`) | Public | Legal, DPOs, IRDAI Reviewers, Patients |
| 4 | **`/manual`** | `UserManualPage.jsx` | **User Manual** | Public | All Staff & Evaluators |
| 5 | **`/login`** | `<Navigate to="/?login=1" replace />` | **Login Modal Redirect** | Public | Redirects to `/` and opens `LoginModal` |
| 6 | **`/onboarding`** | `OnboardingPage.jsx` | **Role Tour** | Protected | Authenticated Roles (`officer`, `siu`, `hospital`, `admin`) |
| 7 | **`/queue`** | `QueueCommandCenter.jsx` | **Claims Queue** / **Flagged Claims Queue** | Protected | Claims Officers, Leadership (`Claims Queue`); SIU (`Flagged Claims Queue`) |
| 8 | **`/archive`** | `CompletedRecordsPage.jsx` | **Completed Records** | Protected | Claims Officers, SIU, Hospital Desk (ROHINI-scoped), Leadership |
| 9 | **`/workspace`** | `AdjudicationWorkspace.jsx` | **Claim Review Screen** | Protected | Claims Officers, Leadership |
| 10 | **`/forensic-lab`** | `ForensicLabPage.jsx` | **Bill Forensic Check** / **Fraud Alert Summary** | Protected | SIU & Leadership (Full Lab); Claims Officers (Alert Summary) |
| 11 | **`/siu-intel`** | `SIUIntelligencePage.jsx` | **Linked Claims & Fraud Patterns** (`Fraud Patterns`) | Protected | SIU Investigators, Leadership |
| 12 | **`/hospital`** | `HospitalPortalPage.jsx` | **Hospital Cashless Desk** | Protected | Hospital TPA Desks (ROHINI-isolated), Leadership |
| 13 | **`/analytics`** | `AnalyticsDashboardPage.jsx` | **Claims & Savings Overview** | Protected | Leadership Admin |
| 14 | **`/admin`** | `AdminConsolePage.jsx` | **Staff, Registries & Activity Log** | Protected | Leadership Admin |

---

## 3. Anti-Collision Content Map (Who Owns What?)

| Topic | Owner Page | Every Other Page Does... |
| :--- | :--- | :--- |
| Emotional promise, 4-step workflow & 4-role overview cards | **Home (`/`)** | Does not repeat generic product pitch |
| Why IntelliClaim exists, 4 promises & interactive "See How It Thinks" bill demo | **About Us (`/about`)** | Links to About Us instead of embedding bill demo |
| Offline OCR data boundary, Aadhaar/phone masking, DPDP Act 2023 (`#privacy`) & IRDAI/Section 45/ABDM HCX/NMC/ROHINI/CGHS/ICD-10 (`#regulatory`) | **Privacy & Compliance (`/compliance`)** | Only brief 1-line trust summaries or hover `JargonTooltip` definitions |
| Role-specific interactive walkthrough showing screens, buttons & practice tasks | **Role Tour (`/onboarding`)** | Never puts static A–Z glossaries or troubleshooting text walls |
| Searchable Claim Status Guide, Common Situations Playbook, Safety Rules & A–Z Plain-English Dictionary | **User Manual (`/manual`)** | Role Tour and Workspace links route here for quick reference |

---

## 4. Public & Informational Page Blueprints

### PAGE 1: Home Page (`/`) — `HomePage.jsx`
* **Core Goal:** Build instant clarity in 30 seconds — *what IntelliClaim does, how the 4 steps work, and who the 4 user teams are.*
* **Layout:**
  * **Navbar (`Navbar.jsx`):** Sticky warm paper `#F7F5EB` header with blue scroll progress line, lowercase `#4F50FF` `intelliclaim` brand wordmark on left, and single `Login` pill on right.
  * **Hero Section (`#0C0D14` Scrim over Family Photo):**
    * *H1:* `Health claims made for real life.`
    * *CTAs:* Primary `Know About Us` (`/about`) + `How It Works` (`#how-it-works`).
  * **Section 2 — How It Works (`#how-it-works`):** 2-row asymmetric bento flow connected by directional flow arrows explaining the 4 pipeline stages (`Ingest & OCR`, `Pixel Forensics`, `IRDAI Compliance`, `Closed-Loop Action`).
  * **Section 3 — Role Architecture (`#E8E8FF` Lavender Band):** 2x2 cards for `Hospital TPA Desk`, `Operations Executive`, `SIU Fraud Investigator`, and `Claims Officer`.
  * **Centered Login Popup Modal (`LoginModal.jsx`):** Glassmorphic modal centered over `/` (auto-opened via `/?login=1` or `/login`). Authenticates against SQLite `users` (`scrypt` + HttpOnly cookie + Bearer JWT) and navigates directly to the user's `defaultRoute` (`/queue`, `/hospital`, or `/analytics`).

### PAGE 2: About Us (`/about`) — `AboutUsPage.jsx`
* **Core Goal:** Explain *why* IntelliClaim exists, show live explainable line-item reasoning, and state our engineering promises.
* **Sections:**
  1. **Mission Hero:** *Built to bring fairness and speed back to hospital discharges.*
  2. **Live Reasoning Showcase (`From billing desk bottleneck to calm resolution`):** Interactive `Clean Bill` vs `Altered Bill` demo (`Twin Sharing Bed` `₹3,000` vs `₹48,000`) with hover `JargonTooltip` definitions and an explicit Officer Note.
  3. **Engineering Promises (`Four promises we never compromise on`):** Offline zero-cloud-leak processing, glass-box math, human-deliberate click safety, and Indian statutory literacy.

### PAGE 3: Privacy & Compliance (`/compliance`) — `CompliancePage.jsx`
* **Core Goal:** Consolidate patient data privacy and Indian statutory rules cleanly without duplicating pages.
* **Hero:** *Safe with patient data. Fair under Indian law.*
* **Section 1 (`#privacy` — `Privacy & Data Safety`):** Offline `PyMuPDF` + `RapidOCR` ONNX processing, DPDP Act 2023 default Aadhaar/phone masking (`PII Masked`), strict hospital ROHINI tenant isolation, salted `scrypt` whitelist auth + server-side JWT logout revocation, and immutable audit trails.
* **Section 2 (`#regulatory` — `Regulatory Architecture`):** IRDAI 60-minute pre-auth / 3-hour discharge SLAs, 1% / 2% SI Room Rent proportional rules, Schedule I non-payable consumables, Insurance Act 1938 Section 45 (3-year incontestability), ABDM HCX v1.2 exchange, and national registries (ROHINI, NMC, 38 ICD-10 pathways, 44 CGHS tariffs).

### PAGE 4: User Manual (`/manual`) — `UserManualPage.jsx`
* **Core Goal:** Fast, searchable everyday desk reference in plain English (`Everyday answers in plain words.`).
* **Sections:**
  1. **Claim Statuses (`#statuses`):** Plain-English meanings and next steps for every workflow badge (`Approved`, `Cuts Applied`, `Needs Review`, `Enquired Hospital`, `Hospital Replied`, `Held for Fraud Check`, `Cleared by SIU`, `Totally Rejected`).
  2. **Common Situations Playbook (`#sops`):** Filterable by stage (`1. Submission` through `6. Archive & Safety`) and role (`Hospital Desk`, `Claims Officer`, `SIU`, `Admin`).
  3. **A–Z Dictionary (`#glossary`):** Filterable plain-English definitions across `Rules & Law`, `Image Forensics`, `Medical & Registries`, and `Privacy & Portal`.
  4. **Safety Rules (`#safety`):** Explains why keyboard shortcuts are strictly disabled (`Zero Keyboard Shortcuts Active`) and why every payout decision requires a deliberate modal click.

---

## 5. Authenticated Role Tour & Portal Screens (`PortalShell.jsx`)

All protected screens share `PortalShell.jsx` with a role-colored top accent bar (`#4F50FF` Officer, `#FFAE00` SIU, `#FF6B3D` Hospital, `#05404A` Admin), top links to **Role Tour** (`/onboarding`), **Manual** (`/manual`), and a profile menu (`Profile`, `Settings`, `Logout`).

1. **`/onboarding` — Role Tour (`OnboardingPage.jsx`):** Tailored walkthrough per role (`Welcome to your Claim Review Screen`, `Welcome to the Fraud Investigation Desk`, `Welcome to your Hospital Cashless Desk`, `Welcome to Claims & Savings Overview`) with interactive screen previews and practice checklists.
2. **`/queue` — Claims Queue / Flagged Claims Queue (`QueueCommandCenter.jsx`):**
   * Live SQLite inbox (`scope=active`), **1-Hour SLA Urgency Bar** (`Urgent <15m`, `Moderate 15–30m`, `Enough 30m+`), text search, and status filter pills.
   * For **Claims Officers & Admin**: shows **`Claims Queue`** with `Review` buttons opening `/workspace` (Admin oversight is read-only).
   * For **SIU Investigators**: shows **`Flagged Claims Queue`** with `Inspect Lab` buttons opening `/forensic-lab`.
3. **`/archive` — Completed Records (`CompletedRecordsPage.jsx`):**
   * Locked, read-only ledger of finalized `APPROVED` and `REJECTED` claims (`scope=archived`), searchable with Signed Insurance Doc preview, A4 Settlement PDF download, and CSV export.
4. **`/workspace` — Claim Review Screen (`AdjudicationWorkspace.jsx`):**
   * **50/50 Split Workspace:** Left pane displays the Hospital Bill / Signed Insurance Document with zoom controls; Right pane features 3 tabs (`Final Payable Summary` with Multi-Policy Split & Settlement PDF, `Bill Breakdown` with Line-by-Line Bullet Findings, Officer Notes & `Adjust Deductions`, and `Patient, Registries & Timeline`), plus click-only `Approve Cashless`, `Raise Query` / `Update Query`, and `Escalate to SIU` modals.
   * **DPDP Privacy Toggle:** `PII Masked / PII Visible` keeps Aadhaar and phone numbers masked (`XXXX-XXXX-8921`) by default.
5. **`/forensic-lab` — Bill Forensic Check (`ForensicLabPage.jsx`):**
   * **SIU & Admin View:** Synchronized zoomed side-by-side Original, Edit Heatmap (`ELA`), and Whiteout/Noise View (`CLAHE`), EXIF/DQT software detection, Ombudsman Dossier PDF export, and `Clear & Send to Officer` / `Confirm Fraud` verdict controls.
   * **Claims Officer View:** Clean `Fraud Alert Summary` (Fraud Confidence Score + plain-English reasons + `Escalate to SIU` button) without exposing dark technical heatmaps.
6. **`/siu-intel` — Linked Claims & Fraud Patterns (`SIUIntelligencePage.jsx`):**
   * Aggregates cross-claim risk clusters across treating doctors (NMC status), hospitals (ROHINI network status), and duplicate/cross-policy person-event fingerprints.
7. **`/hospital` — Hospital Cashless Desk (`HospitalPortalPage.jsx`):**
   * Coral-orange workspace strictly scoped to the logged-in hospital's `ROHINI` code: **Submit Claim** (3-step intake requiring Hospital Bill + Signed Insurance Document & identity match, supporting multiple policies), **Queries to Answer** (structured replies with document attachments), and **All Claims** (status tracking & downloadable A4 Settlement PDFs).
8. **`/analytics` — Claims & Savings Overview (`AnalyticsDashboardPage.jsx`):**
   * Deep-teal executive dashboard displaying live statutory savings, blocked fraud exposure, SLA adherence percentage, hospital performance watchlist, and CSV export.
9. **`/admin` — Staff, Registries & Activity Log (`AdminConsolePage.jsx`):**
   * Governance center restricted to `admin` role for managing the 7-account authorized staff whitelist (active toggles & password rotation), updating live `doctors` (NMC), `hospitals` (ROHINI), and `cghs_tariffs` registries, and inspecting the global saved claim activity log (`claim_audit_events`).

---
*End of Document 08 — Website Pages & Content Architecture Guide.*
