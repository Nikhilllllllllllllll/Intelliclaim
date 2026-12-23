# INTELLICLAIM — DATABASE DESIGN DOCUMENT (DDD) & DATA DICTIONARY
**Document ID:** DOC-07-DDD-DD  
**Lifecycle Phase:** Phase 6 (System Architecture & Technical Design)  
**Tier:** Tier 1 — The Inception Pack (Foundational Baseline)  
**Target Domain:** Indian Health Insurance Adjudication & TPA Workflows  
**Target Release:** v1.0 Integrated Release (SQLite Active Store + Enterprise Polyglot Blueprint)  
**Current Status:** Synchronized with Implemented v1.0 Codebase  
**Date:** November 2026  

---

## 1. Active Data Strategy (v1.0 Normalized Relational SQLite Architecture)

To guarantee zero-setup portability alongside true relational integrity, **IntelliClaim v1.0** runs on **SQLite (`data/intelliclaim_hcx.db`) with `PRAGMA foreign_keys = ON` across 13 normalized relational tables** (9 core claim/registry tables reported by `/api/v1/hcx/database/summary` plus 4 security, authentication & append-only audit tables):

```
                       IMPLEMENTED v1.0 RELATIONAL SQLITE SCHEMA (13 TABLES)
                                         │
   ┌─────────────────────────────────────┼─────────────────────────────────────┐
   ▼                                     ▼                                     ▼
[ Master Registries (3) ]    [ Contracts, Claims & Audit (6) ]    [ Auth & Audit Security (4) ]
• `hospitals` (ROHINI)       • `policyholders`                    • `users` (7-Account Whitelist)
• `doctors` (NMC Reg)        • `policies` (FK -> holder)          • `revoked_tokens` (JWT JTI)
• `cghs_tariffs` (44 procs)  • `hcx_claims` (Workflow PK)         • `hcx_replay_guard` (HCX JTI)
                             • `claim_line_items` (FK Cascade)    • `system_audit_events` (Append-only)
                             • `claim_audit_events` (FK Cascade)
                             • `submitted_claim_fingerprints`
```

*(Note: Sections 3–5 retain the Enterprise Multi-Node **PostgreSQL + MongoDB + Redis** schema blueprint prepared for cloud cluster scale-out.)*

---

## 2. Implemented Active Schema: SQLite (`backend/app/services/hcx/claim_db.py`)

```sql
PRAGMA foreign_keys = ON;

-- 1. Master Reference Tables
CREATE TABLE IF NOT EXISTS hospitals (
    rohini_code TEXT PRIMARY KEY,
    name TEXT NOT NULL, city TEXT, state TEXT, hospital_type TEXT,
    active_network INTEGER NOT NULL DEFAULT 1,
    empanelment_status TEXT NOT NULL DEFAULT 'ACTIVE',
    package_tariff_negotiated INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS doctors (
    nmc_number TEXT PRIMARY KEY,
    doctor_name TEXT NOT NULL, state TEXT, specialty TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cghs_tariffs (
    procedure_key TEXT PRIMARY KEY,
    code TEXT NOT NULL, description TEXT NOT NULL,
    keywords_json TEXT NOT NULL,
    cghs_rate_nabh REAL NOT NULL, cghs_rate_non_nabh REAL NOT NULL,
    category TEXT NOT NULL
);

-- 2. Policyholders & Policies (Enforced Foreign Key)
CREATE TABLE IF NOT EXISTS policyholders (
    holder_id TEXT PRIMARY KEY, full_name TEXT NOT NULL,
    masked_aadhaar TEXT, masked_phone TEXT, age INTEGER, gender TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS policies (
    policy_number TEXT PRIMARY KEY, holder_id TEXT NOT NULL,
    policy_name TEXT, policy_type TEXT NOT NULL DEFAULT 'HEALTH_INDEMNITY',
    sum_insured REAL NOT NULL, room_tier TEXT DEFAULT 'SINGLE_PRIVATE',
    vintage_years REAL DEFAULT 1.0, is_active INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY(holder_id) REFERENCES policyholders(holder_id) ON DELETE CASCADE
);

-- 3. Transactional Claims, Child Line Items, Audit Trail & Fingerprints
CREATE TABLE IF NOT EXISTS hcx_claims (
    workflow_id TEXT PRIMARY KEY, correlation_id TEXT,
    policy_number TEXT, patient_name TEXT, hospital_name TEXT, rohini_code TEXT,
    claimed_amount REAL, net_admissible_amount REAL, total_deductions REAL,
    pipeline_decision TEXT, voucher_id TEXT, status TEXT,
    execution_latency_ms REAL, audit_payload TEXT,
    signed_doc_filename TEXT, signed_doc_storage_name TEXT,
    signed_doc_mime TEXT, signed_doc_status TEXT,
    identity_match_status TEXT, identity_match_note TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS claim_line_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workflow_id TEXT NOT NULL, s_no INTEGER NOT NULL,
    description TEXT NOT NULL, category TEXT NOT NULL,
    quantity REAL DEFAULT 1, unit_price REAL DEFAULT 0.0, amount REAL DEFAULT 0.0,
    is_non_payable INTEGER DEFAULT 0, deduction_amount REAL DEFAULT 0.0, officer_note TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(workflow_id) REFERENCES hcx_claims(workflow_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS claim_audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workflow_id TEXT, stage TEXT, details TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(workflow_id) REFERENCES hcx_claims(workflow_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS submitted_claim_fingerprints (
    fingerprint TEXT PRIMARY KEY, person_event_key TEXT NOT NULL,
    policy_number TEXT NOT NULL, policy_type TEXT NOT NULL DEFAULT 'HEALTH_INDEMNITY',
    sum_insured REAL DEFAULT 0.0, rohini_code TEXT, claimed_amount REAL DEFAULT 0.0,
    submitted_at TEXT NOT NULL
);

-- 4. Authentication, JWT Revocation & ABDM HCX Replay Security Tables
CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS hcx_replay_guard (
    jti TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    role TEXT NOT NULL,
    persona_name TEXT NOT NULL,
    persona_title TEXT NOT NULL,
    rohini_code TEXT,
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    token_version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS system_audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id TEXT,
    actor_email TEXT,
    actor_role TEXT,
    action TEXT NOT NULL,
    target_type TEXT,
    target_id TEXT,
    client_ip TEXT,
    outcome TEXT NOT NULL DEFAULT 'SUCCESS',
    details TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Active Cross-Policy Fingerprinting & Output Structures
* **Person-Event Deduplication Key (`module_d_validators.py`):** Computes a 20-char SHA-256 prefix over `(patient_name | admission_date | rohini_code | total_billed_amount)` *ignoring `policy_number`* so claims submitted simultaneously across multiple insurers (`Star Health`, `HDFC ERGO`, etc.) trigger **`HOLD_MULTI_POLICY_CONTRIBUTION`** instead of slipping through separately.
* **Per-Line Explainability JSON (`table_extractor.py` & `statutory_rules.py`):** Every itemized billing object carries `finding_bullets: List[str]` and `officer_note: str` consumed directly by the React 50/50 Workspace.

---

## 3. Enterprise Scale Blueprint: Entity-Relationship Diagram (PostgreSQL Future Migration)

The relational schema links policyholders, policies, empanelled hospitals, claims, and the statutory audit trail:

```
┌──────────────────┐               ┌──────────────────┐
│     HOSPITALS    │               │  POLICYHOLDERS   │
├──────────────────┤               ├──────────────────┤
│ PK  hospital_id  │               │ PK  holder_id    │
│     rohini_code  │◄────────┐     │     full_name    │
│     name         │         │     │     aadhaar_hash │
│     city_tier    │         │     │     dob          │
│     nabh_status  │         │     └────────┬─────────┘
└──────────────────┘         │              │ 1
                             │              │
                             │              │ M
                             │     ┌────────┴─────────┐
                             │     │     POLICIES     │
                             │     ├──────────────────┤
                             │     │ PK  policy_id    │
                             │     │ FK  holder_id    │
                             │     │     policy_number│
                             │     │     sum_insured  │
                             │     │     start_date   │
                             │     │     is_active    │
                             │     └────────┬─────────┘
                             │              │ 1
                             │              │
                             │ M            │ M
                       ┌─────┴──────────────┴─────┐
                       │          CLAIMS          │
                       ├──────────────────────────┤
                       │ PK  claim_id             │
                       │ FK  policy_id            │
                       │ FK  hospital_id          │
                       │ FK  assigned_user_id     │
                       │     claim_number         │
                       │     billed_amount        │
                       │     approved_amount      │
                       │     fraud_risk_score     │
                       │     triage_band          │
                       │     status               │
                       │     created_at           │
                       └────────────┬─────────────┘
                                    │ 1
                                    │
                                    │ M
                       ┌────────────┴─────────────┐
                       │    CLAIM_AUDIT_TRAIL     │
                       ├──────────────────────────┤
                       │ PK  audit_id             │
                       │ FK  claim_id             │
                       │ FK  user_id              │
                       │     action_type          │
                       │     section_45_invoked   │
                       │     rejection_clause     │
                       │     timestamp_utc        │
                       └──────────────────────────┘
```

---

## 3. Enterprise Migration Blueprint: PostgreSQL Schema (Future Cloud Scale)

For multi-node cloud deployment beyond single-node SQLite, below is the production SQL DDL prepared for PostgreSQL 16:

```sql
-- ============================================================================
-- INTELLICLAIM POSTGRESQL SCHEMA DEFINITION
-- ============================================================================

-- 1. ENUMS FOR STRICT STATUS TYPING
CREATE TYPE user_role_enum AS ENUM ('ADJUDICATOR', 'INVESTIGATOR', 'ADMIN', 'AUDITOR');
CREATE TYPE triage_band_enum AS ENUM ('GREEN_LOW', 'AMBER_MEDIUM', 'RED_HIGH');
CREATE TYPE claim_status_enum AS ENUM (
    'INGESTED', 'ANALYZING', 'PENDING_REVIEW', 'APPROVED', 'QUERIED', 'REJECTED', 'ESCALATED'
);
CREATE TYPE hospital_tier_enum AS ENUM ('TIER_1_METRO', 'TIER_2', 'TIER_3_RURAL');

-- 2. USERS TABLE (TPA Staff & SIU Officers)
CREATE TABLE users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    role user_role_enum NOT NULL DEFAULT 'ADJUDICATOR',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 3. HOSPITALS TABLE (ROHINI & Network Registry)
CREATE TABLE hospitals (
    hospital_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rohini_code VARCHAR(13) UNIQUE NOT NULL, -- IIB 13-digit Unique ID
    name VARCHAR(200) NOT NULL,
    address_line TEXT NOT NULL,
    state VARCHAR(50) NOT NULL,
    pin_code VARCHAR(6) NOT NULL,
    city_tier hospital_tier_enum NOT NULL DEFAULT 'TIER_2',
    is_nabh_accredited BOOLEAN NOT NULL DEFAULT FALSE,
    is_blacklisted BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_hospitals_rohini ON hospitals(rohini_code);

-- 4. POLICYHOLDERS TABLE (DPDP Act Sensitive Identity)
CREATE TABLE policyholders (
    holder_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    full_name VARCHAR(150) NOT NULL,
    aadhaar_hash VARCHAR(64) NOT NULL, -- SHA-256 Hash of Aadhaar (Zero plain storage)
    aadhaar_masked VARCHAR(14) NOT NULL, -- Formatted: XXXX-XXXX-1234
    pan_masked VARCHAR(10) NOT NULL,     -- Formatted: XXXXX1234X
    date_of_birth DATE NOT NULL,
    gender VARCHAR(10) NOT NULL,
    phone_masked VARCHAR(15) NOT NULL,   -- Formatted: +91 XXXXX 98214
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_policyholder_aadhaar_hash ON policyholders(aadhaar_hash);

-- 5. POLICIES TABLE (Insurance Contract Terms)
CREATE TABLE policies (
    policy_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    holder_id UUID NOT NULL REFERENCES policyholders(holder_id) ON DELETE RESTRICT,
    policy_number VARCHAR(50) UNIQUE NOT NULL,
    insurance_company VARCHAR(100) NOT NULL,
    sum_insured NUMERIC(12, 2) NOT NULL CHECK (sum_insured > 0),
    room_rent_limit_daily NUMERIC(10, 2) NOT NULL, -- e.g. 1% of Sum Insured
    icu_rent_limit_daily NUMERIC(10, 2) NOT NULL,  -- e.g. 2% of Sum Insured
    start_date DATE NOT NULL,
    expiry_date DATE NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_policies_number ON policies(policy_number);

-- 6. CLAIMS TABLE (Core Lifecycle Entity)
CREATE TABLE claims (
    claim_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    policy_id UUID NOT NULL REFERENCES policies(policy_id) ON DELETE RESTRICT,
    hospital_id UUID NOT NULL REFERENCES hospitals(hospital_id) ON DELETE RESTRICT,
    assigned_user_id UUID REFERENCES users(user_id) ON DELETE SET NULL,
    claim_number VARCHAR(50) UNIQUE NOT NULL,
    claim_type VARCHAR(20) NOT NULL DEFAULT 'CASHLESS', -- CASHLESS or REIMBURSEMENT
    admission_date DATE NOT NULL,
    discharge_date DATE,
    billed_amount NUMERIC(12, 2) NOT NULL CHECK (billed_amount >= 0),
    approved_amount NUMERIC(12, 2) DEFAULT 0.00,
    deduction_amount NUMERIC(12, 2) DEFAULT 0.00,
    fraud_risk_score SMALLINT CHECK (fraud_risk_score BETWEEN 0 AND 100),
    triage_band triage_band_enum NOT NULL DEFAULT 'GREEN_LOW',
    status claim_status_enum NOT NULL DEFAULT 'INGESTED',
    tamper_detected BOOLEAN NOT NULL DEFAULT FALSE,
    section_45_eligible BOOLEAN NOT NULL DEFAULT FALSE,
    sla_deadline_utc TIMESTAMPTZ NOT NULL, -- Exactly +60 minutes from ingestion
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_claims_status ON claims(status);
CREATE INDEX idx_claims_triage ON claims(triage_band);
CREATE INDEX idx_claims_sla_deadline ON claims(sla_deadline_utc);

-- 7. CLAIM AUDIT TRAIL TABLE (Ombudsman-Ready Immutable Ledger)
CREATE TABLE claim_audit_trail (
    audit_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_id UUID NOT NULL REFERENCES claims(claim_id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(user_id) ON DELETE SET NULL,
    action_type VARCHAR(50) NOT NULL, -- e.g. 'PRE_AUTH_APPROVED', 'PII_UNMASKED', 'QUERY_RAISED'
    previous_status claim_status_enum,
    new_status claim_status_enum,
    section_45_invoked BOOLEAN NOT NULL DEFAULT FALSE,
    rejection_clause VARCHAR(100), -- Specific policy clause or IRDAI rule
    audit_notes TEXT NOT NULL,
    ip_address VARCHAR(45) NOT NULL,
    timestamp_utc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_audit_claim_id ON claim_audit_trail(claim_id);

-- 8. CGHS TARIFF MASTER TABLE (Indian Benchmark Rates)
CREATE TABLE cghs_tariff_master (
    tariff_id SERIAL PRIMARY KEY,
    procedure_code VARCHAR(20) NOT NULL,
    procedure_name VARCHAR(255) NOT NULL,
    nabh_rate NUMERIC(10, 2) NOT NULL,
    non_nabh_rate NUMERIC(10, 2) NOT NULL,
    city_tier hospital_tier_enum NOT NULL DEFAULT 'TIER_1_METRO',
    category VARCHAR(100) NOT NULL
);
CREATE INDEX idx_cghs_code ON cghs_tariff_master(procedure_code);
CREATE INDEX idx_cghs_procedure ON cghs_tariff_master(procedure_name);
```

---

## 4. Enterprise Migration Blueprint: MongoDB Document Schemas (Future Cloud Scale)

MongoDB stores the non-standard, multi-page document extractions and raw spatial OCR tokens.

### 4.1 Collection: `claim_raw_documents`
Stores physical document metadata, OCR spatial bounding boxes, and Error Level Analysis (ELA) tamper bounding boxes for each page:

```json
{
  "_id": {"$oid": "673f8a12e4b0a1c2d3e4f501"},
  "claim_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "document_filename": "Apollo_Discharge_Bill_98214.pdf",
  "file_hash_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "total_pages": 3,
  "pages": [
    {
      "page_number": 1,
      "image_resolution_dpi": 300,
      "quality_score": 0.94,
      "blur_detected": false,
      "tamper_forensics": {
        "ela_tamper_detected": true,
        "tamper_confidence": 0.88,
        "suspicious_bounding_boxes": [
          {"x": 412, "y": 890, "width": 140, "height": 35, "reason": "High compression variance near Total Amount"}
        ],
        "pdf_metadata": {
          "creator_tool": "Adobe Photoshop 2024 (Macintosh)",
          "creation_date": "2026-11-20T14:22:10Z",
          "modification_date": "2026-11-21T09:15:00Z"
        }
      },
      "ocr_tokens": [
        {"text": "Apollo", "box": [50, 40, 120, 65], "confidence": 98.4},
        {"text": "Hospitals", "box": [125, 40, 210, 65], "confidence": 97.8},
        {"text": "ROHINI:", "box": [50, 75, 110, 92], "confidence": 96.2},
        {"text": "8900012345678", "box": [115, 75, 230, 92], "confidence": 99.1}
      ]
    }
  ],
  "created_at": {"$date": "2026-11-23T04:12:00Z"}
}
```

---

### 4.2 Collection: `claim_itemized_bills`
Stores extracted and normalized line items, categorized and benchmarked against standard CGHS package rates:

```json
{
  "_id": {"$oid": "673f8a12e4b0a1c2d3e4f502"},
  "claim_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "hospital_name": "Apollo Hospitals, Greams Road",
  "rohini_code": "8900012345678",
  "billing_items": [
    {
      "line_no": 1,
      "item_name": "Twin Sharing Room Bed Charges (Day 1 - Day 3)",
      "category": "ROOM_RENT",
      "quantity": 3,
      "billed_unit_rate": 6500.00,
      "billed_total": 19500.00,
      "policy_allowed_rate": 5000.00,
      "cghs_benchmark_rate": 4500.00,
      "is_flagged": true,
      "flag_reason": "Billed room rent exceeds policy 1% limit by ₹1,500/day",
      "suggested_deduction": 4500.00
    },
    {
      "line_no": 2,
      "item_name": "Laparoscopic Cholecystectomy Package",
      "category": "SURGICAL_PROCEDURE",
      "quantity": 1,
      "billed_unit_rate": 45000.00,
      "billed_total": 45000.00,
      "policy_allowed_rate": 45000.00,
      "cghs_benchmark_rate": 38000.00,
      "is_flagged": false,
      "flag_reason": null,
      "suggested_deduction": 0.00
    },
    {
      "line_no": 3,
      "item_name": "PPE Kits and Sterile Gloves (Admission Kit)",
      "category": "CONSUMABLES_NON_MEDICAL",
      "quantity": 4,
      "billed_unit_rate": 1200.00,
      "billed_total": 4800.00,
      "policy_allowed_rate": 0.00,
      "cghs_benchmark_rate": 0.00,
      "is_flagged": true,
      "flag_reason": "Non-payable consumable as per IRDAI 2024 Master Circular List I",
      "suggested_deduction": 4800.00
    }
  ],
  "financial_summary": {
    "gross_billed": 69300.00,
    "total_suggested_deductions": 9300.00,
    "net_admissible_amount": 60000.00
  }
}
```

---

## 5. Enterprise Migration Blueprint: Redis In-Memory Data Structures (Future Cloud Scale)

Redis is utilized for sub-15 millisecond operations that cannot tolerate disk latency.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                 REDIS KEY ARCHITECTURE                                 │
├────────────────────────────────────────────────────────────────────────────────────────┤
│                                                                                        │
│ 1. DUPLICATE BILL FINGERPRINT HASH:                                                    │
│    Key:   `dup:hash:<sha256_hash>`                                                     │
│    Type:  String (Value: JSON of original claim ID & timestamp)                        │
│    TTL:   31,536,000 Seconds (1 Year)                                                  │
│                                                                                        │
│ 2. IRDAI 1-HOUR CASHLESS SLA COUNTDOWN TIMER:                                          │
│    Key:   `sla:claim:<claim_id>`                                                       │
│    Type:  Hash {                                                                       │
│             "start_time_epoch": 1795392000,                                           │
│             "deadline_epoch": 1795395600,                                             │
│             "assigned_user": "ADJ_RAMESH_4091",                                        │
│             "current_stage": "PRE_AUTH_PENDING",                                       │
│             "urgency": "NORMAL_GREEN"                                                  │
│           }                                                                            │
│    TTL:   3,600 Seconds (Auto-expires after 1 hour if not finalized)                   │
│                                                                                        │
│ 3. ACTIVE ADJUDICATOR QUEUE SORTED SET:                                                │
│    Key:   `queue:adjudicator:active`                                                   │
│    Type:  Sorted Set (ZSET)                                                            │
│    Score: `deadline_epoch` (Ascending: claims closest to breaching SLA appear first)   │
│    Value: `<claim_id>`                                                                 │
│                                                                                        │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 6. Comprehensive Data Dictionary

Below is the definitive catalog defining every individual attribute, its legal mapping, and its privacy classification:

| Table / Entity | Column Name | Data Type | Nullable | Business Meaning & Legal Mapping | Privacy Class (DPDP) |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `hospitals` | `rohini_code` | `VARCHAR(13)` | No | 13-digit Insurance Information Bureau (IIB) Unique ID. | Public |
| `hospitals` | `city_tier` | `ENUM` | No | Tier 1/2/3 for CGHS rate normalization. | Internal |
| `policyholders`| `aadhaar_hash` | `VARCHAR(64)` | No | Cryptographic SHA-256 hash. Zero raw Aadhaar storage. | **Restricted / Salted** |
| `policyholders`| `aadhaar_masked`| `VARCHAR(14)`| No | Masked UIDAI format: `XXXX-XXXX-1234`. | Masked Public |
| `policies` | `sum_insured` | `NUMERIC(12,2)`| No | Total coverage limit under the health policy. | Confidential |
| `policies` | `room_rent_limit`| `NUMERIC(10,2)`| No | Daily room rent ceiling (typically 1% of Sum Insured).| Confidential |
| `policies` | `start_date` | `DATE` | No | Used to compute Section 45 3-year vintage. | Confidential |
| `claims` | `claim_number` | `VARCHAR(50)` | No | Unique business claim reference code. | Internal |
| `claims` | `billed_amount`| `NUMERIC(12,2)`| No | Total invoice amount claimed by hospital desk. | Confidential |
| `claims` | `fraud_risk_score`| `SMALLINT` | Yes| Composite multi-modal risk index (`0 to 100`). | Internal |
| `claims` | `triage_band` | `ENUM` | No | `GREEN_LOW`, `AMBER_MEDIUM`, `RED_HIGH`. | Internal |
| `claims` | `tamper_detected`| `BOOLEAN` | No | True if ELA confidence > 0.70. | Internal |
| `claims` | `section_45_eligible`| `BOOLEAN`| No | True if policy age >= 1096 days (3 years). | Statutory Guardrail |
| `claims` | `sla_deadline_utc`| `TIMESTAMPTZ`| No | Hard deadline for IRDAI 1-hour pre-auth SLA. | Regulatory SLA |
| `claim_audit`| `action_type` | `VARCHAR(50)` | No | Action taken (`PRE_AUTH_APPROVED`, `PII_UNMASKED`).| Compliance Audit |
| `claim_audit`| `rejection_clause`| `VARCHAR(100)`| Yes| Specific policy clause cited for Ombudsman defense. | Legal Defense |

---

## 7. Data Lifecycle, Archival & DPDP Compliance Policies

1. **Mandatory Retention Period (IRDAI Circular):**
   * IRDAI regulations mandate that all health insurance claim files, extracted documents, and communication trails must be preserved for a **minimum of 5 years** from the date of final claim settlement.
2. **Right to Privacy & Redaction (DPDP Act 2023):**
   * After the statutory 5-year retention window elapses, policyholder personal identifiers (masked Aadhaar, contact details, home address) are permanently purged via cryptographic shredding (`NULL` overwritten), leaving only anonymized clinical and financial records for epidemiological analysis.
3. **Backup & Disaster Recovery Strategy:**
   * **PostgreSQL:** Daily continuous Write-Ahead Log (WAL) archiving to encrypted local/cloud buckets, enabling Point-In-Time Recovery (PITR) down to the exact second.
   * **MongoDB:** Daily mongodump snapshots with continuous oplog synchronization.
   * **Redis:** Append-Only File (AOF) persistence enabled (`fsync everysec`) ensuring zero SLA timer state loss during unexpected node restarts.

---

## 8. Summary of Tier 1 Inception Pack Completion

With **Document 07** finalized, the entire **Tier 1 Inception Pack** is complete:

```
  ┌─────────────────────────────────────────────────────────────────────────────┐
  │                    TIER 1 INCEPTION PACK: COMPLETE BASELINE                 │
  ├─────────────────────────────────────────────────────────────────────────────┤
  │ [✔] DOC-01: Product Vision & Strategy (Option A / TPA Copilot Focus)       │
  │ [✔] DOC-02: Business Case & Market Requirements Document (MRD)              │
  │ [✔] DOC-03: User Personas & Jobs-to-be-Done (JTBD)                          │
  │ [✔] DOC-04: Product Requirements Document (PRD & MoSCoW Specs)             │
  │ [✔] DOC-05: Indian Regulatory & Statutory Compliance Specification         │
  │ [✔] DOC-06: System Architecture Document (SAD) & High-Level Design (HLD)    │
  │ [✔] DOC-07: Database Design Document (DDD) & Data Dictionary                │
  │ [✔] DOC-08: Website Pages & Content Architecture (13 Pages / 14 Routes)     │
  └─────────────────────────────────────────────────────────────────────────────┘
```

Every foundational question regarding **what we are building, who we are helping, which laws we follow, and how the data is structured** is now documented to the highest professional standard.

---
*End of Document 07 — Database Design Document (DDD) & Data Dictionary.*
