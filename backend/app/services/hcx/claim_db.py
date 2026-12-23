"""
IntelliClaim - Normalized Relational SQLite Persistence Engine
============================================================
Implements structured relational storage with active foreign-key integrity
(`PRAGMA foreign_keys = ON`) for:
  1. Master Reference Tables: `hospitals`, `doctors`, `cghs_tariffs`
  2. Policyholder & Contract Tables: `policyholders`, `policies`
  3. Transactional Claim Tables: `hcx_claims`, `claim_line_items`,
     `claim_audit_events`, and `submitted_claim_fingerprints`
"""

import os
import math
import json
import logging
import sqlite3
import datetime
from contextlib import contextmanager
from typing import Dict, Any, List, Optional, Callable, Sequence

_db_logger = logging.getLogger("intelliclaim.db")


class ClaimStateConflictError(Exception):
    """Raised when a concurrent or duplicate state transition conflicts with current DB state."""

    def __init__(self, message: str, current_status: Optional[str] = None):
        super().__init__(message)
        self.current_status = current_status


class ClaimValidationError(ValueError):
    """Raised when a claim transition or line adjustment violates business or statutory rules."""

DB_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "data"))
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, "intelliclaim_hcx.db")


_DEFAULT_DOCTORS = [
    ("48921-TN", "Dr. S. K. Narayanan", "Tamil Nadu", "General Surgery", 1),
    ("72340-MH", "Dr. Priya Mehta", "Maharashtra", "Obstetrics & Gynecology", 1),
    ("19211-DL", "Dr. Rajan Khanna", "Delhi", "Cardiology", 1),
    ("55012-KA", "Dr. Anitha Reddy", "Karnataka", "Neurosurgery", 1),
    ("00001-XX", "CANCELLED DOCTOR", "N/A", "None", 0),
]

_DEFAULT_HOSPITALS = [
    ("8900012345678", "Apollo Hospitals Enterprise Ltd., Greams Road", "Chennai", "Tamil Nadu", "NABH_TERTIARY", 1, "ACTIVE", 1),
    ("8900099887766", "External Healthcare Facility", "Unknown", "Unknown", "GENERAL", 0, "NOT_EMPANELLED", 0),
    ("8900000000001", "City Care Hospital", "Mumbai", "Maharashtra", "NABH_SECONDARY", 1, "ACTIVE", 1),
    ("8900044556677", "Max Super Speciality Hospital, Saket", "New Delhi", "Delhi", "NABH_TERTIARY", 1, "ACTIVE", 1),
]

_DEFAULT_POLICYHOLDERS = [
    ("HLD-AMIT-001", "Amit Kumar", "XXXX-XXXX-8921", "+91 XXXXX 98214", 42, "Male"),
    ("HLD-RAJESH-002", "Rajesh Sharma", "XXXX-XXXX-4410", "+91 XXXXX 77210", 55, "Male"),
    ("HLD-SUNITA-003", "Sunita Patel", "XXXX-XXXX-7721", "+91 XXXXX 66109", 63, "Female"),
    ("HLD-VIKRAM-004", "Vikram Malhotra", "XXXX-XXXX-3390", "+91 XXXXX 55012", 48, "Male"),
    ("HLD-SNEHA-005", "Sneha Iyer", "XXXX-XXXX-5512", "+91 XXXXX 33981", 36, "Female"),
]

_DEFAULT_POLICIES = [
    ("STAR-HLT-9821482", "HLD-AMIT-001", "Star Health Comprehensive Gold", "HEALTH_INDEMNITY", 500000.0, "SINGLE_PRIVATE", 4.2, 1),
    ("STAR-HLT-2024-8842", "HLD-AMIT-001", "Optima Restore Family Health", "HEALTH_INDEMNITY", 500000.0, "SINGLE_PRIVATE", 4.2, 1),
    ("MAX-BUPA-2023-1190", "HLD-RAJESH-002", "Health Companion Platinum", "HEALTH_INDEMNITY", 500000.0, "TWIN_SHARING", 3.1, 1),
    ("CARE-ADV-2022-7711", "HLD-SUNITA-003", "Care Advantage 1 Crore", "HEALTH_INDEMNITY", 1000000.0, "SINGLE_PRIVATE", 4.5, 1),
    ("HDFC-ERGO-2025-3390", "HLD-VIKRAM-004", "My:Health Suraksha Silver", "HEALTH_INDEMNITY", 400000.0, "GENERAL_WARD", 1.2, 1),
    ("NIVA-BUPA-2024-5512", "HLD-SNEHA-005", "ReAssure 2.0 Comprehensive", "HEALTH_INDEMNITY", 750000.0, "SINGLE_PRIVATE", 2.8, 1),
]

# Pre-hashed (salted scrypt n=16384) whitelist of 7 authorized accounts — ZERO plaintext passwords in code
_DEFAULT_USER_SEEDS = [
    ("USR-OFF-001", "officer.lead@intelliclaim.in", "officer", "Meera Nair", "Senior Claims Adjudicator (L2)", None, "a7edb439277c6ed55d4f77cb2374a7b7$0a174fd84ca73bb98f347b41cb6a9796a966f7a8904108c992b90846fe5d08c9", 1),
    ("USR-SIU-002", "siu.lead@intelliclaim.in", "siu", "Vikram Rathore", "Lead Special Investigation Officer", None, "92db2fff13ccf3147ee68e84ad435701$afaa5b60f8a268dfa16b037d85e283127512a670e1a4995eff5bc92bbe4d9f81", 1),
    ("USR-HSP-003", "desk.apollo@intelliclaim.in", "hospital", "Priya Krishnan", "Billing Desk Coordinator • Apollo Chennai", "8900012345678", "6c7a6ca74be1abd6c8b29dc78f5a5c71$0ea2d007fb3896e53712cc00f563c85e3e8d4feebb1e5b46f9709eea530d20b4", 1),
    ("USR-ADM-004", "admin.ops@intelliclaim.in", "admin", "Arvind Deshmukh", "VP Claims Operations & Compliance", None, "5f4ce843265189c76ed8898f41df7adf$e48b24a1fe027aca50351e6730291fa310a544033b02e99315b2078530672844", 1),
    ("USR-OFF-005", "officer.l1@intelliclaim.in", "officer", "Ananya Verma", "Medical Claims Adjudicator (L1)", None, "df979a0ef6df966e0b515d92395ee322$e43fa2444495f41e6ae38792843b1942a54db3243ea88dc6dd7a5457d05047be", 1),
    ("USR-SIU-006", "siu.forensic@intelliclaim.in", "siu", "Rohan Kulkarni", "Forensic Claims Auditor (SIU)", None, "e749029b9ba1fc18c22544e948297991$165a1ff5c264e6cd76d0aa5dbefc40c0677963662ef976bc0b8f2ec454dac867", 1),
    ("USR-HSP-007", "desk.citycare@intelliclaim.in", "hospital", "Sneha Deshpande", "Billing Desk Coordinator • City Care Hospital", "8900000000001", "5c2ca8a8d8505e2256e1cb811dd1504e$b921add9a25895deae3da8a8eaa3e05d73f71ac180cb44e7eff904029fb67f8f", 1),
]


class ClaimDatabase:
    """Manages normalized relational SQLite storage for claims, registries, and audits."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_tables()
        self.seed_reference_registries()
        env_mode = os.getenv("APP_ENV", os.getenv("ENVIRONMENT", "development")).strip().lower()
        is_prod = env_mode in ("prod", "production")
        if not is_prod or os.getenv("SEED_DEFAULT_USERS", "").strip().lower() == "true":
            self.seed_default_users()
        if not is_prod or os.getenv("SEED_SAMPLE_DATA", "").strip().lower() == "true":
            self.seed_sample_inbox()

    @contextmanager
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 15000;")
        try:
            yield conn
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_tables(self):
        """Creates all normalized relational tables and B-tree indexes if not exists."""
        with self._get_connection() as conn:
            conn.execute("PRAGMA journal_mode = WAL;")
            # 1. Master Reference Tables
            conn.execute("""
                CREATE TABLE IF NOT EXISTS hospitals (
                    rohini_code TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    city TEXT,
                    state TEXT,
                    hospital_type TEXT,
                    active_network INTEGER NOT NULL DEFAULT 1,
                    empanelment_status TEXT NOT NULL DEFAULT 'ACTIVE',
                    package_tariff_negotiated INTEGER NOT NULL DEFAULT 1,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS doctors (
                    nmc_number TEXT PRIMARY KEY,
                    doctor_name TEXT NOT NULL,
                    state TEXT,
                    specialty TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS cghs_tariffs (
                    procedure_key TEXT PRIMARY KEY,
                    code TEXT NOT NULL,
                    description TEXT NOT NULL,
                    keywords_json TEXT NOT NULL,
                    cghs_rate_nabh REAL NOT NULL,
                    cghs_rate_non_nabh REAL NOT NULL,
                    category TEXT NOT NULL
                );
            """)

            # 2. Policyholder & Policy Tables
            conn.execute("""
                CREATE TABLE IF NOT EXISTS policyholders (
                    holder_id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    masked_aadhaar TEXT,
                    masked_phone TEXT,
                    age INTEGER,
                    gender TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS policies (
                    policy_number TEXT PRIMARY KEY,
                    holder_id TEXT NOT NULL,
                    policy_name TEXT,
                    policy_type TEXT NOT NULL DEFAULT 'HEALTH_INDEMNITY',
                    sum_insured REAL NOT NULL,
                    room_tier TEXT DEFAULT 'SINGLE_PRIVATE',
                    vintage_years REAL DEFAULT 1.0,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY(holder_id) REFERENCES policyholders(holder_id) ON DELETE CASCADE
                );
            """)

            # 3. Core Claims Header Table (Preserves existing schema compatibility)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS hcx_claims (
                    workflow_id TEXT PRIMARY KEY,
                    correlation_id TEXT,
                    policy_number TEXT,
                    patient_name TEXT,
                    hospital_name TEXT,
                    rohini_code TEXT,
                    claimed_amount REAL,
                    net_admissible_amount REAL,
                    total_deductions REAL,
                    pipeline_decision TEXT,
                    voucher_id TEXT,
                    status TEXT,
                    execution_latency_ms REAL,
                    audit_payload TEXT,
                    signed_doc_filename TEXT,
                    signed_doc_storage_name TEXT,
                    signed_doc_mime TEXT,
                    signed_doc_status TEXT,
                    identity_match_status TEXT,
                    identity_match_note TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            claim_cols = {r[1] for r in conn.execute("PRAGMA table_info(hcx_claims)").fetchall()}
            for col_name, col_def in (
                ("signed_doc_filename", "TEXT"),
                ("signed_doc_storage_name", "TEXT"),
                ("signed_doc_mime", "TEXT"),
                ("signed_doc_status", "TEXT"),
                ("identity_match_status", "TEXT"),
                ("identity_match_note", "TEXT"),
            ):
                if col_name not in claim_cols:
                    conn.execute(f"ALTER TABLE hcx_claims ADD COLUMN {col_name} {col_def};")

            # 4. Normalized Child Line Items Table (Cascade linked to hcx_claims)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS claim_line_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workflow_id TEXT NOT NULL,
                    s_no INTEGER NOT NULL,
                    description TEXT NOT NULL,
                    category TEXT NOT NULL,
                    quantity REAL DEFAULT 1,
                    unit_price REAL DEFAULT 0.0,
                    amount REAL DEFAULT 0.0,
                    is_non_payable INTEGER DEFAULT 0,
                    deduction_amount REAL DEFAULT 0.0,
                    officer_note TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(workflow_id) REFERENCES hcx_claims(workflow_id) ON DELETE CASCADE
                );
            """)

            # 5. Audit Trail Events Table (Cascade linked to hcx_claims)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS claim_audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workflow_id TEXT,
                    stage TEXT,
                    details TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(workflow_id) REFERENCES hcx_claims(workflow_id) ON DELETE CASCADE
                );
            """)

            # 6. Deduplication & Cross-Policy Person-Event Fingerprints
            conn.execute("""
                CREATE TABLE IF NOT EXISTS submitted_claim_fingerprints (
                    fingerprint TEXT PRIMARY KEY,
                    person_event_key TEXT NOT NULL,
                    policy_number TEXT NOT NULL,
                    policy_type TEXT NOT NULL DEFAULT 'HEALTH_INDEMNITY',
                    sum_insured REAL DEFAULT 0.0,
                    rohini_code TEXT,
                    claimed_amount REAL DEFAULT 0.0,
                    submitted_at TEXT NOT NULL
                );
            """)

            # 7. JWT Logout Revocation Denylist & ABDM HCX Replay Guard
            conn.execute("""
                CREATE TABLE IF NOT EXISTS revoked_tokens (
                    jti TEXT PRIMARY KEY,
                    expires_at INTEGER NOT NULL
                );
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS hcx_replay_guard (
                    jti TEXT PRIMARY KEY,
                    expires_at INTEGER NOT NULL
                );
            """)

            # 8. Authorized RBAC Users Whitelist (Unique random-salted scrypt digests)
            conn.execute("""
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
            """)
            user_cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
            if "token_version" not in user_cols:
                conn.execute("ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 1;")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);")

            # 9. Append-Only System Security & Access Audit Trail (NO CASCADE DELETE)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS system_audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    actor_id TEXT,
                    actor_email TEXT,
                    actor_role TEXT,
                    target_id TEXT,
                    ip_address TEXT,
                    details TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sys_audit_type ON system_audit_events(event_type);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sys_audit_created ON system_audit_events(created_at);")

            conn.commit()

            # Upgrade pre-existing legacy `claim_audit_events` table without ON DELETE CASCADE cleanly
            fk_info = conn.execute("PRAGMA foreign_key_list('claim_audit_events');").fetchall()
            needs_cascade_migration = fk_info and any(str(r["on_delete"]).upper() != "CASCADE" for r in fk_info)
            if needs_cascade_migration:
                conn.commit()
                conn.execute("PRAGMA foreign_keys = OFF;")
                conn.execute("""
                    CREATE TABLE claim_audit_events_new (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        workflow_id TEXT,
                        stage TEXT,
                        details TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY(workflow_id) REFERENCES hcx_claims(workflow_id) ON DELETE CASCADE
                    );
                """)
                conn.execute("""
                    INSERT INTO claim_audit_events_new (id, workflow_id, stage, details, created_at)
                    SELECT id, workflow_id, stage, details, created_at
                    FROM claim_audit_events
                    WHERE workflow_id IN (SELECT workflow_id FROM hcx_claims);
                """)
                conn.execute("DROP TABLE claim_audit_events;")
                conn.execute("ALTER TABLE claim_audit_events_new RENAME TO claim_audit_events;")
                conn.commit()
                conn.execute("PRAGMA foreign_keys = ON;")

            # Indexes for fast analytical & queue queries
            conn.execute("CREATE INDEX IF NOT EXISTS idx_line_items_wf ON claim_line_items(workflow_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_wf ON claim_audit_events(workflow_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_fingerprints_person ON submitted_claim_fingerprints(person_event_key);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_policies_holder ON policies(holder_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_claims_policy ON hcx_claims(policy_number);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_claims_decision ON hcx_claims(pipeline_decision);")
            conn.commit()

    def seed_reference_registries(self):
        """Idempotently seeds master doctors, hospitals, policyholders, and policies."""
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR IGNORE INTO doctors (nmc_number, doctor_name, state, specialty, is_active)
                VALUES (?, ?, ?, ?, ?)
                """,
                _DEFAULT_DOCTORS,
            )
            conn.executemany(
                """
                INSERT OR IGNORE INTO hospitals
                (rohini_code, name, city, state, hospital_type, active_network, empanelment_status, package_tariff_negotiated)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                _DEFAULT_HOSPITALS,
            )
            conn.executemany(
                """
                INSERT OR IGNORE INTO policyholders (holder_id, full_name, masked_aadhaar, masked_phone, age, gender)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                _DEFAULT_POLICYHOLDERS,
            )
            conn.executemany(
                """
                INSERT OR IGNORE INTO policies
                (policy_number, holder_id, policy_name, policy_type, sum_insured, room_tier, vintage_years, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                _DEFAULT_POLICIES,
            )
            conn.commit()

    def seed_default_users(self):
        """Idempotently seeds the 7 authorized hashed user accounts and removes legacy insecure defaults."""
        with self._get_connection() as conn:
            conn.execute(
                "DELETE FROM users WHERE LOWER(email) IN (?, ?, ?, ?)",
                (
                    "meera.nair@intelliclaim.in",
                    "vikram.rathore@intelliclaim.in",
                    "priya.krishnan@intelliclaim.in",
                    "arvind.deshmukh@intelliclaim.in",
                ),
            )
            conn.executemany(
                """
                INSERT OR IGNORE INTO users
                (user_id, email, role, persona_name, persona_title, rohini_code, password_hash, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                _DEFAULT_USER_SEEDS,
            )
            conn.commit()

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Fetches user authentication row from SQLite `users` table."""
        if not email:
            return None
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = LOWER(?)",
                (email.strip(),),
            ).fetchone()
            return dict(row) if row else None

    def upsert_user(self, user: Dict[str, Any]) -> None:
        """Inserts or updates a user row cleanly (used by Admin CLI and ephemeral test setup)."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users
                (user_id, email, role, persona_name, persona_title, rohini_code, password_hash, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    email = excluded.email,
                    role = excluded.role,
                    persona_name = excluded.persona_name,
                    persona_title = excluded.persona_title,
                    rohini_code = excluded.rohini_code,
                    password_hash = excluded.password_hash,
                    is_active = excluded.is_active
                """,
                (
                    user["user_id"],
                    user["email"].strip().lower(),
                    user["role"].strip().lower(),
                    user["persona_name"],
                    user.get("persona_title", ""),
                    user.get("rohini_code"),
                    user["password_hash"],
                    int(user.get("is_active", 1)),
                ),
            )
            conn.commit()

    def update_user_password(self, email: str, new_password_hash: str) -> bool:
        """Updates stored scrypt password hash for an existing account."""
        with self._get_connection() as conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ? WHERE LOWER(email) = LOWER(?)",
                (new_password_hash, email.strip()),
            )
            conn.commit()
            return cur.rowcount > 0

    def list_users_public(self) -> List[Dict[str, Any]]:
        """Lists authorized user profiles without password hashes."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT user_id, email, role, persona_name, persona_title, rohini_code, is_active FROM users WHERE user_id NOT LIKE 'USR-PYTEST-%' ORDER BY user_id"
            ).fetchall()
            return [dict(r) for r in rows]

    def delete_test_users(self) -> None:
        """Deletes temporary USR-PYTEST-% rows after test completion."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM users WHERE user_id LIKE 'USR-PYTEST-%'")
            conn.commit()

    def seed_cghs_tariffs(self, tariffs: Dict[str, Dict[str, Any]]):
        """Populates normalized cghs_tariffs table from CGHS benchmark dictionary."""
        rows = [
            (
                key,
                entry["code"],
                entry["description"],
                json.dumps(entry.get("keywords", [])),
                float(entry["cghs_rate_nabh"]),
                float(entry["cghs_rate_non_nabh"]),
                entry["category"],
            )
            for key, entry in tariffs.items()
        ]
        with self._get_connection() as conn:
            conn.executemany(
                """
                INSERT OR IGNORE INTO cghs_tariffs
                (procedure_key, code, description, keywords_json, cghs_rate_nabh, cghs_rate_non_nabh, category)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.commit()

    def list_cghs_tariffs(self) -> Dict[str, Dict[str, Any]]:
        """Reads normalized CGHS tariffs back as structured lookup dictionary."""
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM cghs_tariffs").fetchall()
            out: Dict[str, Dict[str, Any]] = {}
            for r in rows:
                out[r["procedure_key"]] = {
                    "code": r["code"],
                    "description": r["description"],
                    "keywords": json.loads(r["keywords_json"]),
                    "cghs_rate_nabh": float(r["cghs_rate_nabh"]),
                    "cghs_rate_non_nabh": float(r["cghs_rate_non_nabh"]),
                    "category": r["category"],
                }
            return out

    def get_doctor(self, nmc_number: str) -> Optional[Dict[str, Any]]:
        """Fetches practitioner license row from SQLite `doctors` table."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM doctors WHERE nmc_number = ?",
                (nmc_number.strip(),),
            ).fetchone()
            if not row:
                return None
            return {
                "nmc_number": row["nmc_number"],
                "name": row["doctor_name"],
                "state": row["state"],
                "specialty": row["specialty"],
                "active": bool(row["is_active"]),
            }

    def get_hospital(self, rohini_code: str) -> Optional[Dict[str, Any]]:
        """Fetches facility empanelment row from SQLite `hospitals` table."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM hospitals WHERE rohini_code = ?",
                (rohini_code.strip(),),
            ).fetchone()
            if not row:
                return None
            return {
                "rohini_code": row["rohini_code"],
                "name": row["name"],
                "city": row["city"],
                "state": row["state"],
                "type": row["hospital_type"],
                "active_network": bool(row["active_network"]),
                "empanelment_status": row["empanelment_status"],
                "package_tariff_negotiated": bool(row["package_tariff_negotiated"]),
            }

    def record_claim_fingerprint(self, entry: Dict[str, Any]):
        """Persists claim deduplication fingerprint & person-event key in SQLite."""
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO submitted_claim_fingerprints
                (fingerprint, person_event_key, policy_number, policy_type, sum_insured, rohini_code, claimed_amount, submitted_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry["fingerprint"],
                    entry["person_event_key"],
                    entry["policy_number"],
                    entry.get("policy_type", "HEALTH_INDEMNITY"),
                    float(entry.get("sum_insured", 0.0)),
                    entry.get("rohini_code", ""),
                    float(entry.get("claimed_amount", 0.0)),
                    entry.get("submitted_at", ""),
                ),
            )
            conn.commit()

    def get_fingerprint(self, fingerprint: str) -> Optional[Dict[str, Any]]:
        """Reads a claim fingerprint record from SQLite for persistent duplicate checking."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM submitted_claim_fingerprints WHERE fingerprint = ?",
                (fingerprint,),
            ).fetchone()
            if not row:
                return None
            return {
                "claim_id": row["policy_number"],
                "policy_number": row["policy_number"],
                "policy_type": row["policy_type"],
                "sum_insured": float(row["sum_insured"] or 0.0),
                "submitted_at": row["submitted_at"],
                "rohini_code": row["rohini_code"],
                "claimed_amount": float(row["claimed_amount"] or 0.0),
                "fingerprint": row["fingerprint"],
                "person_event_key": row["person_event_key"],
            }

    def delete_fingerprints_for_policies(self, policy_numbers: List[str]):
        """Removes specific policy fingerprint rows (used cleanly by isolated test resets)."""
        if not policy_numbers:
            return
        with self._get_connection() as conn:
            placeholders = ",".join("?" for _ in policy_numbers)
            conn.execute(
                f"DELETE FROM submitted_claim_fingerprints WHERE UPPER(policy_number) IN ({placeholders})",
                tuple(p.strip().upper() for p in policy_numbers),
            )
            conn.commit()

    def delete_fingerprints_for_person_event(self, person_event_key: str):
        """Removes fingerprint rows matching a synthetic person-event key for deterministic test isolation."""
        with self._get_connection() as conn:
            conn.execute(
                "DELETE FROM submitted_claim_fingerprints WHERE person_event_key = ?",
                (person_event_key,),
            )
            conn.commit()

    def get_claims_by_person_event(self, person_event_key: str) -> List[Dict[str, Any]]:
        """Lists all persisted claims for a given person-event hash to catch cross-policy stacking."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM submitted_claim_fingerprints WHERE person_event_key = ?",
                (person_event_key,),
            ).fetchall()
            return [
                {
                    "claim_id": r["policy_number"],
                    "policy_number": r["policy_number"],
                    "policy_type": r["policy_type"],
                    "sum_insured": float(r["sum_insured"] or 0.0),
                    "submitted_at": r["submitted_at"],
                    "rohini_code": r["rohini_code"],
                    "claimed_amount": float(r["claimed_amount"] or 0.0),
                    "fingerprint": r["fingerprint"],
                    "person_event_key": r["person_event_key"],
                }
                for r in rows
            ]

    def get_policy_with_holder(self, policy_number: str) -> Optional[Dict[str, Any]]:
        """Fetches real policy metadata joined with policyholder details."""
        if not policy_number:
            return None
        with self._get_connection() as conn:
            row = conn.execute(
                """
                SELECT p.*, h.full_name, h.masked_aadhaar, h.masked_phone, h.age, h.gender
                FROM policies p
                JOIN policyholders h ON p.holder_id = h.holder_id
                WHERE UPPER(p.policy_number) = UPPER(?)
                """,
                (policy_number.strip(),),
            ).fetchone()
            if not row:
                return None
            return {
                "policy_number": row["policy_number"],
                "policy_name": row["policy_name"],
                "policy_type": row["policy_type"],
                "sum_insured": float(row["sum_insured"] or 500000.0),
                "eligible_room_tier": row["room_tier"],
                "policy_vintage_years": float(row["vintage_years"] or 1.0),
                "is_active": bool(row["is_active"]),
                "patient_name": row["full_name"],
                "masked_aadhaar": row["masked_aadhaar"],
                "masked_phone": row["masked_phone"],
                "patient_age": int(row["age"] or 40),
                "patient_gender": row["gender"] or "Male",
            }

    def log_system_event(
        self,
        event_type: str,
        actor_id: Optional[str] = None,
        actor_email: Optional[str] = None,
        actor_role: Optional[str] = None,
        target_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: str = "",
    ) -> None:
        """Appends an immutable security, admin, or PHI-access event to `system_audit_events`."""
        try:
            with self._get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO system_audit_events
                    (event_type, actor_id, actor_email, actor_role, target_id, ip_address, details)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(event_type or "SYSTEM_EVENT")[:64],
                        str(actor_id)[:64] if actor_id else None,
                        str(actor_email)[:254] if actor_email else None,
                        str(actor_role)[:32] if actor_role else None,
                        str(target_id)[:128] if target_id else None,
                        str(ip_address)[:64] if ip_address else None,
                        str(details or "")[:1000],
                    ),
                )
                conn.commit()
        except Exception as exc:
            _db_logger.warning("Failed to record system audit event %s: %s", event_type, exc)

    def transition_claim_status(
        self,
        workflow_id: str,
        new_status: str,
        pipeline_decision: str,
        actor: str,
        notes: str,
        voucher_id: Optional[str] = None,
        clear_voucher: bool = False,
        extra_payload_fields: Optional[Dict[str, Any]] = None,
        audit_stage: Optional[str] = None,
        override_net_admissible: Optional[float] = None,
        override_total_deductions: Optional[float] = None,
        append_hard_rejection: Optional[str] = None,
        allowed_from_statuses: Optional[Sequence[str]] = None,
        expected_from_status: Optional[str] = None,
        validator: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Atomically validates state/rules and transitions claim status inside BEGIN IMMEDIATE,
        preventing TOCTOU race conditions and preserving audit integrity.
        """
        with self._get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT * FROM hcx_claims WHERE workflow_id = ?",
                (workflow_id,),
            ).fetchone()
            if not row:
                conn.rollback()
                return None

            payload_dict: Dict[str, Any] = {}
            if row["audit_payload"]:
                try:
                    payload_dict = json.loads(row["audit_payload"])
                    if not isinstance(payload_dict, dict):
                        raise ValueError("audit_payload must be a JSON object")
                except Exception as exc:
                    conn.rollback()
                    raise ClaimValidationError(
                        "Corrupt audit_payload JSON in database; aborting transition to prevent data loss."
                    ) from exc

            cur_status = str(row["status"] or payload_dict.get("status") or "").upper()
            if allowed_from_statuses is not None:
                allowed_set = {str(s).upper() for s in allowed_from_statuses}
                if cur_status not in allowed_set:
                    conn.rollback()
                    if expected_from_status and cur_status != str(expected_from_status).upper():
                        raise ClaimStateConflictError(
                            f"Concurrent update detected: claim status changed from '{expected_from_status}' to '{cur_status}'.",
                            current_status=cur_status,
                        )
                    if cur_status == "APPROVED":
                        raise ClaimStateConflictError(
                            f"Claim '{workflow_id}' has already been approved.",
                            current_status=cur_status,
                        )
                    raise ClaimValidationError(
                        f"Transition to '{new_status}' is not allowed from current status '{cur_status}'."
                    )

            authoritative_claim = self._row_to_claim_dict(row)
            if validator is not None:
                try:
                    validator(authoritative_claim)
                except Exception:
                    conn.rollback()
                    raise

            prior_voucher = row["voucher_id"]
            resolved_voucher = None if clear_voucher else (voucher_id if voucher_id is not None else prior_voucher)
            resolved_net = float(override_net_admissible) if override_net_admissible is not None else float(row["net_admissible_amount"] or 0.0)
            resolved_ded = float(override_total_deductions) if override_total_deductions is not None else float(row["total_deductions"] or 0.0)

            resolved_decision = pipeline_decision
            if resolved_decision == "__AUTO_FROM_DEDUCTIONS__":
                resolved_decision = "APPROVED_WITH_STATUTORY_CUTS" if resolved_ded > 0 else "AUTO_APPROVED_100_PERCENT"

            ts_now = datetime.datetime.now().isoformat()
            payload_dict["status"] = new_status
            payload_dict["pipeline_decision"] = resolved_decision
            payload_dict["voucher_id"] = resolved_voucher
            payload_dict["net_admissible_amount"] = resolved_net
            payload_dict["total_deductions"] = resolved_ded
            payload_dict["last_action_by"] = actor
            payload_dict["last_action_notes"] = notes
            payload_dict["last_action_at"] = ts_now

            if clear_voucher and prior_voucher and new_status in ("REJECTED", "ESCALATED"):
                payload_dict["voided_voucher_id"] = prior_voucher

            if append_hard_rejection:
                stat_adj = payload_dict.get("statutory_adjudication")
                if not isinstance(stat_adj, dict):
                    stat_adj = {}
                reasons = stat_adj.get("hard_rejection_reasons")
                if not isinstance(reasons, list):
                    reasons = []
                if append_hard_rejection not in reasons:
                    reasons.append(append_hard_rejection)
                stat_adj["hard_rejection_reasons"] = reasons
                payload_dict["statutory_adjudication"] = stat_adj

            if isinstance(extra_payload_fields, dict):
                for k, v in extra_payload_fields.items():
                    payload_dict[k] = v

            conn.execute(
                """
                UPDATE hcx_claims
                SET status = ?, pipeline_decision = ?, voucher_id = ?, net_admissible_amount = ?, total_deductions = ?, audit_payload = ?
                WHERE workflow_id = ?
                """,
                (new_status, resolved_decision, resolved_voucher, resolved_net, resolved_ded, json.dumps(payload_dict), workflow_id),
            )
            conn.execute(
                """
                INSERT INTO claim_audit_events (workflow_id, stage, details)
                VALUES (?, ?, ?)
                """,
                (workflow_id, audit_stage or f"OFFICER_{new_status}", f"{actor}: {notes}"),
            )
            conn.commit()
        return self.get_claim(workflow_id)

    def get_analytics_summary(self) -> Dict[str, Any]:
        """Aggregates live operational KPIs, financial savings, and per-hospital integrity from SQLite."""
        claims = self.list_claims(limit=None)
        with self._get_connection() as conn:
            hosp_rows = conn.execute("SELECT * FROM hospitals").fetchall()
            hosp_lookup = {
                str(r["rohini_code"]).strip(): {
                    "name": r["name"],
                    "empanelment_status": r["empanelment_status"],
                }
                for r in hosp_rows
            }

        total = len(claims)
        approved = 0
        cuts_applied = 0
        escalated = 0
        queried = 0
        statutory_savings = 0.0
        fraud_blocked_exposure = 0.0
        latencies: List[float] = []
        within_sla = 0
        hosp_map: Dict[str, Dict[str, Any]] = {}

        for c in claims:
            dec = str(c.get("pipeline_decision", "")).upper()
            st = str(c.get("status", "")).upper()
            ded = float(c.get("total_deductions") or 0.0)
            billed = float(c.get("claimed_amount") or c.get("billed_amount") or 0.0)
            net_adm = float(c.get("net_admissible_amount") or 0.0)
            lat = float(c.get("execution_latency_ms") or 0.0)
            if lat > 0:
                latencies.append(lat)

            sla_rem = c.get("sla_remaining_minutes")
            if sla_rem is None or float(sla_rem) > 0:
                within_sla += 1

            is_esc = "ESCALAT" in dec or "REJECT" in dec or st in ("ESCALATED", "REJECTED")
            is_qry = "QUER" in dec or st == "QUERIED"
            has_cuts = (not is_esc) and (ded > 0 or "CUTS" in dec)

            if is_esc:
                escalated += 1
                fraud_blocked_exposure += max(0.0, billed - net_adm)
            elif is_qry:
                queried += 1
            else:
                if has_cuts:
                    cuts_applied += 1
                    statutory_savings += ded
                if st == "APPROVED":
                    approved += 1

            rohini = str(c.get("rohini_code") or "UNKNOWN").strip()
            h_name = str(c.get("hospital_name") or "Unknown Facility")
            if rohini not in hosp_map:
                hosp_info = hosp_lookup.get(rohini)
                hosp_map[rohini] = {
                    "rohini_code": rohini,
                    "name": hosp_info["name"] if hosp_info else h_name,
                    "empanelment": hosp_info["empanelment_status"] if hosp_info else "UNKNOWN",
                    "total_claims": 0,
                    "clean_claims": 0,
                    "flagged_claims": 0,
                    "total_billed": 0.0,
                    "total_deductions": 0.0,
                }
            entry = hosp_map[rohini]
            entry["total_claims"] += 1
            entry["total_billed"] += billed
            entry["total_deductions"] += ded
            if is_esc or is_qry:
                entry["flagged_claims"] += 1
            else:
                entry["clean_claims"] += 1

        hospital_watchlist = []
        for entry in hosp_map.values():
            t_c = max(entry["total_claims"], 1)
            clean_rate = round((entry["clean_claims"] / t_c) * 100)
            flag_note = (
                "Suspended / High-Risk Escalations Detected"
                if entry["flagged_claims"] > 0 and clean_rate < 75
                else ("Tariff Variance / Review Required" if entry["total_deductions"] > 0 else "Low Risk Network Partner")
            )
            hospital_watchlist.append({
                "rohini_code": entry["rohini_code"],
                "name": entry["name"],
                "clean_rate": clean_rate,
                "total_claims": entry["total_claims"],
                "flagged_claims": entry["flagged_claims"],
                "total_deductions": round(entry["total_deductions"], 2),
                "flag": flag_note,
            })
        hospital_watchlist.sort(key=lambda x: x["clean_rate"], reverse=True)

        avg_latency_ms = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
        sla_pct = round((within_sla / max(total, 1)) * 100, 1)

        return {
            "total": total,
            "approved": approved,
            "cuts_applied": cuts_applied,
            "escalated": escalated,
            "queried": queried,
            "statutory_savings_inr": round(statutory_savings, 2),
            "blocked_fraud_exposure_inr": round(fraud_blocked_exposure, 2),
            "avg_execution_latency_ms": avg_latency_ms,
            "sla_compliance_pct": sla_pct,
            "hospital_watchlist": hospital_watchlist,
        }

    def _extract_line_rows_for_db(self, record: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extracts structured line rows from either top-level or adjudication summary."""
        raw_lines = record.get("line_items")
        adj = record.get("statutory_adjudication") or {}
        adj_lines = adj.get("line_by_line_analysis") or []
        adj_map = {int(a.get("s_no", idx + 1)): a for idx, a in enumerate(adj_lines)}

        if raw_lines:
            rows = []
            for idx, item in enumerate(raw_lines, 1):
                s_no = int(item.get("s_no") or item.get("sequence") or idx)
                a_match = adj_map.get(s_no, {})
                rows.append({
                    "s_no": s_no,
                    "description": str(item.get("description", "Hospital Service")),
                    "category": str(item.get("normalized_category") or item.get("category") or "GENERAL"),
                    "quantity": float(item.get("quantity", 1) or 1),
                    "unit_price": float(item.get("unit_price", item.get("amount", 0.0)) or 0.0),
                    "amount": float(item.get("amount", item.get("total_amount", 0.0)) or 0.0),
                    "is_non_payable": 1 if item.get("is_non_payable_consumable") else 0,
                    "deduction_amount": float(a_match.get("deduction_amount", a_match.get("deduction", 0.0)) or 0.0),
                    "officer_note": str(item.get("officer_note") or a_match.get("officer_note") or a_match.get("note") or "")
                })
            return rows

        if adj_lines:
            return [
                {
                    "s_no": int(a.get("s_no", idx + 1)),
                    "description": str(a.get("description", "Hospital Service")),
                    "category": str(a.get("category", "GENERAL")),
                    "quantity": 1.0,
                    "unit_price": float(a.get("billed_amount", 0.0) or 0.0),
                    "amount": float(a.get("billed_amount", 0.0) or 0.0),
                    "is_non_payable": 1 if float(a.get("deduction_amount", a.get("deduction", 0.0)) or 0.0) > 0 else 0,
                    "deduction_amount": float(a.get("deduction_amount", a.get("deduction", 0.0)) or 0.0),
                    "officer_note": str(a.get("officer_note", a.get("note", "")))
                }
                for idx, a in enumerate(adj_lines)
            ]

        return []

    def save_claim(self, record: Dict[str, Any], allow_overwrite: bool = True):
        """
        Persists or updates an HCX claim header, inserts normalized line items,
        and appends an audit event. Set allow_overwrite=False for external submissions
        so existing or finalized claims can never be overwritten.
        """
        wf_id = record["workflow_id"]
        line_rows = self._extract_line_rows_for_db(record)
        claimed_amt = float(record.get("billed_amount", record.get("claimed_amount", 0.0)))

        if allow_overwrite:
            sql_hdr = """
                INSERT INTO hcx_claims (
                    workflow_id, correlation_id, policy_number, patient_name,
                    hospital_name, rohini_code, claimed_amount, net_admissible_amount,
                    total_deductions, pipeline_decision, voucher_id, status,
                    execution_latency_ms, audit_payload,
                    signed_doc_filename, signed_doc_storage_name, signed_doc_mime,
                    signed_doc_status, identity_match_status, identity_match_note,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(workflow_id) DO UPDATE SET
                    correlation_id = excluded.correlation_id,
                    policy_number = excluded.policy_number,
                    patient_name = excluded.patient_name,
                    hospital_name = excluded.hospital_name,
                    rohini_code = excluded.rohini_code,
                    claimed_amount = excluded.claimed_amount,
                    net_admissible_amount = excluded.net_admissible_amount,
                    total_deductions = excluded.total_deductions,
                    pipeline_decision = excluded.pipeline_decision,
                    voucher_id = excluded.voucher_id,
                    status = excluded.status,
                    execution_latency_ms = excluded.execution_latency_ms,
                    audit_payload = excluded.audit_payload,
                    signed_doc_filename = COALESCE(excluded.signed_doc_filename, hcx_claims.signed_doc_filename),
                    signed_doc_storage_name = COALESCE(excluded.signed_doc_storage_name, hcx_claims.signed_doc_storage_name),
                    signed_doc_mime = COALESCE(excluded.signed_doc_mime, hcx_claims.signed_doc_mime),
                    signed_doc_status = COALESCE(excluded.signed_doc_status, hcx_claims.signed_doc_status),
                    identity_match_status = COALESCE(excluded.identity_match_status, hcx_claims.identity_match_status),
                    identity_match_note = COALESCE(excluded.identity_match_note, hcx_claims.identity_match_note)
            """
        else:
            sql_hdr = """
                INSERT INTO hcx_claims (
                    workflow_id, correlation_id, policy_number, patient_name,
                    hospital_name, rohini_code, claimed_amount, net_admissible_amount,
                    total_deductions, pipeline_decision, voucher_id, status,
                    execution_latency_ms, audit_payload,
                    signed_doc_filename, signed_doc_storage_name, signed_doc_mime,
                    signed_doc_status, identity_match_status, identity_match_note,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """

        with self._get_connection() as conn:
            try:
                conn.execute(sql_hdr, (
                wf_id,
                record.get("correlation_id"),
                record.get("policy_number", (record.get("statutory_adjudication") or {}).get("claim_id", "UNKNOWN")),
                record.get("patient_name", "Anonymous"),
                record.get("hospital_name", "Empanelled Facility"),
                record.get("rohini_code", ""),
                claimed_amt,
                float(record.get("net_admissible_amount", 0.0)),
                float(record.get("total_deductions", 0.0)),
                record.get("pipeline_decision", "COMPLETED"),
                record.get("voucher_id"),
                record.get("status", "COMPLETED"),
                float(record.get("execution_latency_ms", 0.0)),
                json.dumps(record),
                record.get("signed_doc_filename"),
                record.get("signed_doc_storage_name"),
                record.get("signed_doc_mime"),
                record.get("signed_doc_status"),
                record.get("identity_match_status"),
                record.get("identity_match_note"),
                record.get("processed_at", datetime.datetime.now().isoformat())
                ))
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"Workflow ID '{wf_id}' already exists and cannot be overwritten.") from exc

            if line_rows:
                conn.execute("DELETE FROM claim_line_items WHERE workflow_id = ?", (wf_id,))
                conn.executemany(
                    """
                    INSERT INTO claim_line_items
                    (workflow_id, s_no, description, category, quantity, unit_price, amount, is_non_payable, deduction_amount, officer_note)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            wf_id,
                            lr["s_no"],
                            lr["description"],
                            lr["category"],
                            lr["quantity"],
                            lr["unit_price"],
                            lr["amount"],
                            lr["is_non_payable"],
                            lr["deduction_amount"],
                            lr["officer_note"],
                        )
                        for lr in line_rows
                    ],
                )

            audit_stage = record.get("pipeline_decision", "ADJUDICATED")
            audit_details = f"Voucher: {record.get('voucher_id')} | Admissible: Rs. {record.get('net_admissible_amount')}"
            dup_ev = conn.execute(
                "SELECT 1 FROM claim_audit_events WHERE workflow_id = ? AND stage = ? AND details = ? LIMIT 1",
                (wf_id, audit_stage, audit_details),
            ).fetchone()
            if not dup_ev:
                conn.execute(
                    """
                    INSERT INTO claim_audit_events (workflow_id, stage, details)
                    VALUES (?, ?, ?)
                    """,
                    (wf_id, audit_stage, audit_details),
                )
            conn.commit()

    def get_claim_line_items(self, workflow_id: str) -> List[Dict[str, Any]]:
        """Reads normalized line items from SQLite `claim_line_items` for a workflow."""
        with self._get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM claim_line_items WHERE workflow_id = ? ORDER BY s_no ASC",
                (workflow_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    @staticmethod
    def _compute_live_sla_fields(row: sqlite3.Row, data: Dict[str, Any]) -> None:
        """
        Computes remaining 1-hour IRDAI SLA minutes dynamically from `processed_at` / `created_at`
        whenever `sla_remaining_minutes` was not explicitly seeded.
        """
        if data.get("sla_remaining_minutes") is not None:
            return
        keys = set(row.keys())
        raw_ts = data.get("processed_at") or (row["created_at"] if "created_at" in keys else None)
        rem_min = 60
        if raw_ts:
            try:
                ts_str = str(raw_ts).strip().replace("Z", "+00:00")
                dt = datetime.datetime.fromisoformat(ts_str)
                if dt.tzinfo is not None:
                    now = datetime.datetime.now(dt.tzinfo)
                elif "T" not in str(raw_ts):
                    # SQLite CURRENT_TIMESTAMP defaults to UTC without 'T'
                    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
                else:
                    now = datetime.datetime.now()
                elapsed_min = max(0.0, (now - dt).total_seconds() / 60.0)
                rem_min = max(0, min(60, int(round(60.0 - elapsed_min))))
            except Exception:
                rem_min = 60
        data["sla_remaining_minutes"] = rem_min
        if rem_min <= 0:
            data["sla_status"] = "BREACHED_RED"
        elif rem_min < 15:
            data["sla_status"] = "URGENT_RED"
        elif rem_min < 30:
            data["sla_status"] = "WARNING_AMBER"
        else:
            data["sla_status"] = "NORMAL_GREEN"

    @staticmethod
    def _row_to_claim_dict(row: sqlite3.Row) -> Dict[str, Any]:
        keys = set(row.keys())
        raw_payload = row["audit_payload"] if "audit_payload" in keys else None
        data: Dict[str, Any] = {}
        corrupt_payload = False
        if raw_payload:
            try:
                parsed = json.loads(raw_payload)
                if isinstance(parsed, dict):
                    data = parsed
                else:
                    corrupt_payload = True
            except Exception as exc:
                corrupt_payload = True
                _db_logger.warning("Corrupt audit_payload JSON on %s: %s", row["workflow_id"], exc)
        if not data:
            data = {
                "workflow_id": row["workflow_id"],
                "correlation_id": row["correlation_id"],
                "policy_number": row["policy_number"],
                "patient_name": row["patient_name"],
                "hospital_name": row["hospital_name"],
                "rohini_code": row["rohini_code"],
                "claimed_amount": float(row["claimed_amount"] or 0.0),
                "billed_amount": float(row["claimed_amount"] or 0.0),
                "net_admissible_amount": float(row["net_admissible_amount"] or 0.0),
                "total_deductions": float(row["total_deductions"] or 0.0),
                "pipeline_decision": row["pipeline_decision"] or "COMPLETED",
                "voucher_id": row["voucher_id"],
                "status": row["status"] or "COMPLETED",
                "execution_latency_ms": float(row["execution_latency_ms"] or 0.0),
            }
        if corrupt_payload:
            data["_corrupt_audit_payload"] = True
        # Always synchronize authoritative header columns over stale JSON copies
        data["workflow_id"] = row["workflow_id"]
        data["status"] = row["status"] or data.get("status") or "COMPLETED"
        data["pipeline_decision"] = row["pipeline_decision"] or data.get("pipeline_decision") or "COMPLETED"
        data["voucher_id"] = row["voucher_id"]
        data["net_admissible_amount"] = float(row["net_admissible_amount"] or 0.0)
        data["total_deductions"] = float(row["total_deductions"] or 0.0)
        # Surface signed doc & identity verification fields consistently across old & new rows
        for col in (
            "signed_doc_filename",
            "signed_doc_storage_name",
            "signed_doc_mime",
            "signed_doc_status",
            "identity_match_status",
            "identity_match_note",
        ):
            if col in keys and row[col] is not None:
                data[col] = row[col]
        wf_id = str(data.get("workflow_id") or "")
        if not data.get("signed_doc_status"):
            data["signed_doc_status"] = "SEEDED_ON_FILE" if wf_id.startswith("HCX-CLAIM-2026-") else "MISSING"
        if not data.get("identity_match_status"):
            data["identity_match_status"] = "MATCH" if wf_id.startswith("HCX-CLAIM-2026-") else "UNVERIFIED_NEW_POLICY"
        ClaimDatabase._compute_live_sla_fields(row, data)
        return data

    def get_claim(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a single claim record by workflow ID, enriched with normalized line items."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM hcx_claims WHERE workflow_id = ?",
                (workflow_id,)
            )
            row = cursor.fetchone()
            if row:
                data = self._row_to_claim_dict(row)
                norm_lines = self.get_claim_line_items(workflow_id)
                if norm_lines and not data.get("normalized_db_line_items"):
                    data["normalized_db_line_items"] = norm_lines
                return data
        return None

    def list_claims(self, limit: Optional[int] = 50, rohini_code: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns claims ordered newest-first, pushing optional ROHINI filter directly into SQL."""
        results = []
        where_clause = ""
        params: List[Any] = []
        if rohini_code is not None:
            where_clause = " WHERE TRIM(rohini_code) = ?"
            params.append(str(rohini_code).strip())

        sql = f"SELECT * FROM hcx_claims{where_clause} ORDER BY created_at DESC"
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))

        with self._get_connection() as conn:
            cursor = conn.execute(sql, tuple(params))
            for row in cursor.fetchall():
                results.append(self._row_to_claim_dict(row))
        return results

    def revoke_token(self, jti: str, expires_at: int):
        """Stores a revoked JWT ID (jti) in SQLite until expiry and prunes old entries."""
        if not jti:
            return
        now_ts = int(datetime.datetime.now().timestamp())
        with self._get_connection() as conn:
            conn.execute("DELETE FROM revoked_tokens WHERE expires_at < ?", (now_ts,))
            conn.execute(
                "INSERT OR REPLACE INTO revoked_tokens (jti, expires_at) VALUES (?, ?)",
                (str(jti), int(expires_at)),
            )
            conn.commit()

    def is_token_revoked(self, jti: str) -> bool:
        """Returns True if the given JWT jti has been explicitly revoked."""
        if not jti:
            return False
        now_ts = int(datetime.datetime.now().timestamp())
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT expires_at FROM revoked_tokens WHERE jti = ?",
                (str(jti),),
            ).fetchone()
            return bool(row and int(row["expires_at"]) > now_ts)

    def register_hcx_jti_once(self, jti: str, expires_at: int) -> bool:
        """Records an ABDM HCX JWS jti once; returns False if replayed."""
        if not jti:
            return True
        now_ts = int(datetime.datetime.now().timestamp())
        with self._get_connection() as conn:
            conn.execute("DELETE FROM hcx_replay_guard WHERE expires_at < ?", (now_ts,))
            try:
                conn.execute(
                    "INSERT INTO hcx_replay_guard (jti, expires_at) VALUES (?, ?)",
                    (str(jti), int(expires_at)),
                )
                conn.commit()
                return True
            except sqlite3.IntegrityError:
                return False

    def get_inbox(
        self,
        search: Optional[str] = None,
        filter_status: Optional[str] = None,
        rohini_code: Optional[str] = None,
        sla_bucket: Optional[str] = None,
        scope: str = "active",
    ) -> Dict[str, Any]:
        """Returns enriched inbox claims list, live category & SLA metrics (scoped by active/archived/all)."""
        all_claims = self.list_claims(limit=None, rohini_code=rohini_code)

        norm_scope = str(scope or "active").strip().lower()
        finalized_statuses = ("APPROVED", "REJECTED")

        archived_claims = [c for c in all_claims if str(c.get("status", "")).upper() in finalized_statuses]
        active_claims = [c for c in all_claims if str(c.get("status", "")).upper() not in finalized_statuses]

        archived_approved_count = sum(1 for c in archived_claims if str(c.get("status", "")).upper() == "APPROVED")
        archived_rejected_count = sum(1 for c in archived_claims if str(c.get("status", "")).upper() == "REJECTED")

        if norm_scope == "archived":
            raw_claims = archived_claims
        elif norm_scope == "all":
            raw_claims = all_claims
        else:
            raw_claims = active_claims

        filtered = []

        total = len(raw_claims)
        approved_count = 0
        cuts_count = 0
        escalated_count = 0
        suspicious_count = 0
        rejected_count = 0
        queried_count = 0
        replied_count = 0
        cleared_count = 0
        within_sla = 0

        critical_sla_count = 0
        warning_sla_count = 0
        normal_sla_count = 0
        sla_tracked_count = 0
        for c in raw_claims:
            c["patient_name"] = c.get("patient_name") or c.get("claim_data", {}).get("patient_name") or "Anonymous Claimant"
            c["policy_number"] = c.get("policy_number") or c.get("claim_data", {}).get("policy_number") or "POL-UNKNOWN"
            c["hospital_name"] = c.get("hospital_name") or c.get("claim_data", {}).get("hospital_name") or "Empanelled Facility"
            c["claimed_amount"] = float(c.get("claimed_amount") or c.get("billed_amount") or c.get("claim_data", {}).get("claimed_amount", 0.0))

            dec = str(c.get("pipeline_decision", "")).upper()
            st = str(c.get("status", "")).upper()
            ded = float(c.get("total_deductions", 0.0))

            sla_rem = c.get("sla_remaining_minutes")
            if sla_rem is not None:
                sla_val = float(sla_rem)
                sla_tracked_count += 1
                if sla_val > 0:
                    within_sla += 1
                if sla_val < 15:
                    critical_sla_count += 1
                elif sla_val < 30:
                    warning_sla_count += 1
                else:
                    normal_sla_count += 1
            else:
                within_sla += 1
                normal_sla_count += 1

            is_rejected = "CONFIRMED_FORGERY" in dec or "REJECT" in dec or st == "REJECTED"
            is_suspicious = ("ESCALAT" in dec or st == "ESCALATED") and not is_rejected
            is_esc = is_suspicious or is_rejected
            is_qry = st == "QUERIED" or "QUERIED" in dec
            is_rep = st == "HOSPITAL_REPLIED" or "HOSPITAL_REPLIED" in dec
            is_clr = "SIU_CLEARED" in dec
            if norm_scope == "archived":
                is_approved_match = st == "APPROVED"
            elif norm_scope == "all":
                is_approved_match = st == "APPROVED" or (not is_esc and not is_qry and "AUTO_APPROVED" in dec)
            else:
                is_approved_match = not is_esc and not is_qry and ("AUTO_APPROVED" in dec or st == "APPROVED")

            if is_esc:
                escalated_count += 1
            if is_suspicious:
                suspicious_count += 1
            if is_rejected:
                rejected_count += 1
            if is_approved_match:
                approved_count += 1
            elif not is_esc and (ded > 0 or "CUTS" in dec):
                cuts_count += 1

            if is_qry:
                queried_count += 1
            if is_rep:
                replied_count += 1
            if is_clr:
                cleared_count += 1

            if search:
                s_term = search.strip().lower()
                p_num = c["policy_number"].lower()
                p_name = c["patient_name"].lower()
                h_name = c["hospital_name"].lower()
                r_code = str(c.get("rohini_code") or "").lower()
                wf_id = c.get("workflow_id", "").lower()
                if not (s_term in p_num or s_term in p_name or s_term in h_name or s_term in wf_id or s_term in r_code):
                    continue

            if filter_status and filter_status != "ALL":
                if filter_status == "APPROVED" and not is_approved_match:
                    continue
                elif filter_status == "SUSPICIOUS" and not is_suspicious:
                    continue
                elif filter_status == "CUTS" and not ((ded > 0 or "CUTS" in dec) and not is_esc):
                    continue
                elif filter_status == "ESCALATED" and not is_esc:
                    continue
                elif filter_status == "SIU_REJECTED" and not is_rejected:
                    continue
                elif filter_status == "QUERIED" and not is_qry:
                    continue
                elif filter_status == "HOSPITAL_REPLIED" and not is_rep:
                    continue
                elif filter_status == "SIU_CLEARED" and not is_clr:
                    continue
                elif filter_status == "SLA_URGENT" and not (sla_rem is not None and float(sla_rem) < 15):
                    continue
                elif filter_status == "SLA_MODERATE" and not (sla_rem is not None and 15 <= float(sla_rem) < 30):
                    continue
                elif filter_status == "SLA_ENOUGH" and not (sla_rem is None or float(sla_rem) >= 30):
                    continue

            if sla_bucket and sla_bucket != "ALL":
                if sla_bucket == "SLA_URGENT" and not (sla_rem is not None and float(sla_rem) < 15):
                    continue
                elif sla_bucket == "SLA_MODERATE" and not (sla_rem is not None and 15 <= float(sla_rem) < 30):
                    continue
                elif sla_bucket == "SLA_ENOUGH" and not (sla_rem is None or float(sla_rem) >= 30):
                    continue

            filtered.append(c)

        sla_pct = round((within_sla / max(total, 1)) * 100, 1)

        return {
            "summary": {
                "total": total,
                "approved": approved_count,
                "cuts_applied": cuts_count,
                "escalated": escalated_count,
                "suspicious_count": suspicious_count,
                "rejected_count": rejected_count,
                "queried": queried_count,
                "hospital_replied": replied_count,
                "siu_cleared": cleared_count,
                "sla_compliance_pct": sla_pct,
                "critical_sla_count": critical_sla_count,
                "warning_sla_count": warning_sla_count,
                "normal_sla_count": normal_sla_count,
                "sla_tracked_count": sla_tracked_count,
                "active_count": len(active_claims),
                "archived_count": len(archived_claims),
                "archived_approved_count": archived_approved_count,
                "archived_rejected_count": archived_rejected_count,
                "scope": norm_scope,
                "filtered_count": len(filtered)
            },
            "claims": filtered
        }

    def get_audit_events(self, workflow_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Fetches chronological claim audit events for a specific workflow_id, or combined
        claim + append-only system security/admin/PHI audit events when workflow_id is omitted.
        """
        with self._get_connection() as conn:
            if workflow_id:
                rows = conn.execute(
                    """
                    SELECT e.*, c.policy_number, c.patient_name, c.hospital_name
                    FROM claim_audit_events e
                    LEFT JOIN hcx_claims c ON e.workflow_id = c.workflow_id
                    WHERE e.workflow_id = ?
                    ORDER BY e.id ASC
                    """,
                    (workflow_id,),
                ).fetchall()
                return [dict(r) for r in rows]

            rows = conn.execute(
                """
                SELECT * FROM (
                    SELECT e.id AS id, e.workflow_id AS workflow_id, e.stage AS stage,
                           e.details AS details, e.created_at AS created_at,
                           c.policy_number AS policy_number, c.patient_name AS patient_name,
                           c.hospital_name AS hospital_name, 'claim' AS source
                    FROM claim_audit_events e
                    LEFT JOIN hcx_claims c ON e.workflow_id = c.workflow_id
                    UNION ALL
                    SELECT (10000000 + s.id) AS id,
                           COALESCE(s.target_id, 'SYSTEM') AS workflow_id,
                           s.event_type AS stage,
                           TRIM(
                               COALESCE(s.actor_email || ' (' || COALESCE(s.actor_role, 'system') || '): ', '') ||
                               COALESCE(s.details, '') ||
                               CASE WHEN s.ip_address IS NOT NULL AND s.ip_address != '' THEN ' [IP: ' || s.ip_address || ']' ELSE '' END
                           ) AS details,
                           s.created_at AS created_at,
                           NULL AS policy_number, NULL AS patient_name,
                           NULL AS hospital_name, 'system' AS source
                    FROM system_audit_events s
                )
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
            return [dict(r) for r in rows]

    def adjust_claim_lines(
        self,
        workflow_id: str,
        adjustments: List[Dict[str, Any]],
        actor: str,
        summary_note: str = "",
    ) -> Optional[Dict[str, Any]]:
        """Updates line-item deductions & officer notes atomically for unlocked claims only."""
        adj_map = {int(a["s_no"]): a for a in adjustments if a.get("s_no") is not None}

        with self._get_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row_hdr = conn.execute(
                "SELECT status, claimed_amount, audit_payload FROM hcx_claims WHERE workflow_id = ?",
                (workflow_id,),
            ).fetchone()
            if not row_hdr:
                conn.rollback()
                return None

            cur_status = str(row_hdr["status"] or "").upper()
            if cur_status in ("REJECTED", "ESCALATED", "APPROVED"):
                conn.rollback()
                raise ValueError(f"Line adjustments are locked while claim status is '{cur_status}'.")

            payload_dict: Dict[str, Any] = {}
            if row_hdr["audit_payload"]:
                try:
                    payload_dict = json.loads(row_hdr["audit_payload"])
                    if not isinstance(payload_dict, dict):
                        raise ValueError("audit_payload must be a JSON object")
                except Exception as exc:
                    conn.rollback()
                    raise ValueError(
                        "Corrupt audit_payload JSON in database; aborting line adjustment to prevent data loss."
                    ) from exc

            stat_adj = payload_dict.get("statutory_adjudication") or {}
            hard_rejects = stat_adj.get("hard_rejection_reasons") or []
            if hard_rejects:
                conn.rollback()
                raise ValueError("Cannot adjust line deductions on a claim with hard statutory or fraud rejections.")

            billed_total = float(row_hdr["claimed_amount"] or payload_dict.get("billed_amount") or 0.0)
            db_lines = conn.execute(
                "SELECT * FROM claim_line_items WHERE workflow_id = ? ORDER BY s_no ASC",
                (workflow_id,),
            ).fetchall()

            total_ded = 0.0
            updated_adj_lines: List[Dict[str, Any]] = []

            if db_lines:
                for row in db_lines:
                    s_no = int(row["s_no"])
                    amt = float(row["amount"] or 0.0)
                    cur_ded = float(row["deduction_amount"] or 0.0)
                    cur_note = row["officer_note"] or ""
                    if s_no in adj_map:
                        raw_ded = adj_map[s_no].get("deduction_amount", cur_ded)
                        new_ded = float(raw_ded if raw_ded is not None else cur_ded)
                        if not math.isfinite(new_ded) or new_ded < 0:
                            conn.rollback()
                            raise ValueError(f"Invalid deduction_amount for line #{s_no}: must be finite and non-negative.")
                        new_ded = max(0.0, min(max(amt, 0.0), new_ded)) if amt >= 0 else 0.0
                        cur_ded = round(new_ded, 2)
                        if "officer_note" in adj_map[s_no] and adj_map[s_no]["officer_note"] is not None:
                            cur_note = str(adj_map[s_no]["officer_note"])[:300]
                        conn.execute(
                            "UPDATE claim_line_items SET deduction_amount = ?, officer_note = ? WHERE id = ?",
                            (cur_ded, cur_note, row["id"]),
                        )
                    total_ded += cur_ded
                    updated_adj_lines.append({
                        "s_no": s_no,
                        "description": row["description"],
                        "category": row["category"],
                        "billed_amount": amt,
                        "deduction_amount": cur_ded,
                        "admissible_amount": round(amt - cur_ded, 2) if amt >= 0 else amt,
                        "officer_note": cur_note,
                    })
            else:
                # Fallback if claim had only JSON statutory_adjudication lines
                stat_lines = stat_adj.get("line_by_line_analysis") or []
                for idx, item in enumerate(stat_lines, 1):
                    s_no = int(item.get("s_no") or idx)
                    amt = float(item.get("billed_amount") or item.get("amount") or 0.0)
                    cur_ded = float(item.get("deduction_amount") or 0.0)
                    cur_note = item.get("officer_note") or ""
                    if s_no in adj_map:
                        raw_ded = adj_map[s_no].get("deduction_amount", cur_ded)
                        new_ded = float(raw_ded if raw_ded is not None else cur_ded)
                        if not math.isfinite(new_ded) or new_ded < 0:
                            conn.rollback()
                            raise ValueError(f"Invalid deduction_amount for line #{s_no}: must be finite and non-negative.")
                        cur_ded = round(max(0.0, min(max(amt, 0.0), new_ded)) if amt >= 0 else 0.0, 2)
                        if "officer_note" in adj_map[s_no] and adj_map[s_no]["officer_note"] is not None:
                            cur_note = str(adj_map[s_no]["officer_note"])[:300]
                    total_ded += cur_ded
                    updated_adj_lines.append({
                        **item,
                        "s_no": s_no,
                        "deduction_amount": cur_ded,
                        "admissible_amount": round(amt - cur_ded, 2) if amt >= 0 else amt,
                        "officer_note": cur_note,
                    })

            total_ded = round(min(max(total_ded, 0.0), max(billed_total, 0.0)), 2)
            net_adm = round(max(0.0, billed_total - total_ded), 2)

            fin = stat_adj.get("financial_summary") or {}
            fin["total_billed_amount"] = billed_total
            fin["total_deductions"] = total_ded
            fin["net_admissible_amount"] = net_adm
            if billed_total > 0:
                fin["admissible_percentage"] = round((net_adm / billed_total) * 100.0, 1)
            stat_adj["financial_summary"] = fin
            if updated_adj_lines:
                stat_adj["line_by_line_analysis"] = updated_adj_lines
            payload_dict["statutory_adjudication"] = stat_adj
            payload_dict["total_deductions"] = total_ded
            payload_dict["net_admissible_amount"] = net_adm
            payload_dict["last_action_by"] = actor
            payload_dict["last_action_notes"] = summary_note or "Officer adjusted itemized statutory deductions."
            payload_dict["last_action_at"] = datetime.datetime.now().isoformat()

            conn.execute(
                """
                UPDATE hcx_claims
                SET total_deductions = ?, net_admissible_amount = ?, audit_payload = ?
                WHERE workflow_id = ?
                """,
                (total_ded, net_adm, json.dumps(payload_dict), workflow_id),
            )
            conn.execute(
                """
                INSERT INTO claim_audit_events (workflow_id, stage, details)
                VALUES (?, ?, ?)
                """,
                (
                    workflow_id,
                    "OFFICER_LINE_ADJUSTMENT",
                    f"{actor}: Recalculated deductions=Rs.{total_ded:,.2f}, net=Rs.{net_adm:,.2f}. {summary_note}".strip(),
                ),
            )
            conn.commit()
        return self.get_claim(workflow_id)

    def get_siu_intelligence(self) -> Dict[str, Any]:
        """Aggregates cross-claim fraud rings, suspended clinician hits & tampered/rejected cases."""
        claims = self.list_claims(limit=None)
        flagged = []
        doc_clusters: Dict[str, Dict[str, Any]] = {}
        hosp_clusters: Dict[str, Dict[str, Any]] = {}
        patient_hits: Dict[str, List[str]] = {}

        for c in claims:
            dec = str(c.get("pipeline_decision", "")).upper()
            st = str(c.get("status", "")).upper()
            fsum = c.get("forensic_summary") or {}
            is_flag = "ESCALAT" in dec or "REJECT" in dec or st in ("ESCALATED", "REJECTED") or bool(fsum.get("tamper_detected"))
            if is_flag:
                flagged.append(c)

            doc_name = str(c.get("treating_doctor") or c.get("claim_data", {}).get("treating_doctor") or "Unknown Clinician")
            doc_clusters.setdefault(doc_name, {"doctor": doc_name, "total": 0, "flagged": 0, "exposure_inr": 0.0, "workflows": []})
            doc_clusters[doc_name]["total"] += 1
            doc_clusters[doc_name]["workflows"].append(c["workflow_id"])
            if is_flag:
                doc_clusters[doc_name]["flagged"] += 1
                doc_clusters[doc_name]["exposure_inr"] += float(c.get("claimed_amount") or c.get("billed_amount") or 0.0)

            rohini = str(c.get("rohini_code") or "UNKNOWN")
            h_name = str(c.get("hospital_name") or "Unknown Facility")
            hosp_clusters.setdefault(rohini, {"rohini_code": rohini, "hospital_name": h_name, "total": 0, "flagged": 0, "exposure_inr": 0.0})
            hosp_clusters[rohini]["total"] += 1
            if is_flag:
                hosp_clusters[rohini]["flagged"] += 1
                hosp_clusters[rohini]["exposure_inr"] += float(c.get("claimed_amount") or c.get("billed_amount") or 0.0)

            pname = str(c.get("patient_name") or "").strip().lower()
            if pname:
                patient_hits.setdefault(pname, []).append(c["workflow_id"])

        multi_claim_patients = [
            {"patient_name": name.title(), "claim_count": len(wfs), "workflows": wfs}
            for name, wfs in patient_hits.items()
            if len(wfs) > 1
        ]

        with self._get_connection() as conn:
            fp_count = int(conn.execute("SELECT COUNT(*) FROM submitted_claim_fingerprints").fetchone()[0])

        return {
            "flagged_count": len(flagged),
            "flagged_claims": flagged,
            "doctor_risk_rings": sorted(doc_clusters.values(), key=lambda d: (d["flagged"], d["exposure_inr"]), reverse=True),
            "hospital_risk_rings": sorted(hosp_clusters.values(), key=lambda h: (h["flagged"], h["exposure_inr"]), reverse=True),
            "multi_claim_patients": multi_claim_patients,
            "dedup_fingerprints_indexed": fp_count,
        }

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Fetches user profile by user_id (without exposing password_hash)."""
        if not user_id:
            return None
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT user_id, email, role, persona_name, persona_title, rohini_code, is_active, token_version, created_at FROM users WHERE user_id = ?",
                (user_id.strip(),),
            ).fetchone()
            return dict(row) if row else None

    def toggle_user_active(self, user_id: str, is_active: int) -> Optional[Dict[str, Any]]:
        """Activates or deactivates an authorized account; deactivating bumps token_version to revoke active JWTs immediately."""
        active_val = 1 if is_active else 0
        with self._get_connection() as conn:
            if active_val == 0:
                conn.execute(
                    "UPDATE users SET is_active = 0, token_version = COALESCE(token_version, 1) + 1 WHERE user_id = ?",
                    (user_id.strip(),),
                )
            else:
                conn.execute(
                    "UPDATE users SET is_active = 1 WHERE user_id = ?",
                    (user_id.strip(),),
                )
            conn.commit()
        return self.get_user_by_id(user_id)

    def reset_user_password_by_id(self, user_id: str, new_password_hash: str) -> bool:
        """Rotates stored scrypt password hash and bumps token_version to invalidate all prior sessions."""
        with self._get_connection() as conn:
            cur = conn.execute(
                "UPDATE users SET password_hash = ?, token_version = COALESCE(token_version, 1) + 1 WHERE user_id = ?",
                (new_password_hash, user_id.strip()),
            )
            conn.commit()
            return cur.rowcount > 0

    def list_doctors(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM doctors ORDER BY nmc_number").fetchall()]

    def upsert_doctor(self, nmc_number: str, doctor_name: str, state: str, specialty: str, is_active: bool):
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO doctors (nmc_number, doctor_name, state, specialty, is_active)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(nmc_number) DO UPDATE SET
                    doctor_name = excluded.doctor_name,
                    state = excluded.state,
                    specialty = excluded.specialty,
                    is_active = excluded.is_active,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (nmc_number.strip(), doctor_name.strip(), state.strip(), specialty.strip(), 1 if is_active else 0),
            )
            conn.commit()

    def list_hospitals(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM hospitals ORDER BY rohini_code").fetchall()]

    def upsert_hospital(
        self,
        rohini_code: str,
        name: str,
        city: str,
        state: str,
        hospital_type: str,
        active_network: bool,
        empanelment_status: str,
    ):
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO hospitals (rohini_code, name, city, state, hospital_type, active_network, empanelment_status, package_tariff_negotiated)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(rohini_code) DO UPDATE SET
                    name = excluded.name,
                    city = excluded.city,
                    state = excluded.state,
                    hospital_type = excluded.hospital_type,
                    active_network = excluded.active_network,
                    empanelment_status = excluded.empanelment_status,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (rohini_code.strip(), name.strip(), city.strip(), state.strip(), hospital_type.strip(), 1 if active_network else 0, empanelment_status.strip()),
            )
            conn.commit()

    def upsert_cghs_tariff(
        self,
        procedure_key: str,
        code: str,
        description: str,
        cghs_rate_nabh: float,
        cghs_rate_non_nabh: float,
        category: str,
    ):
        with self._get_connection() as conn:
            row = conn.execute("SELECT keywords_json FROM cghs_tariffs WHERE procedure_key = ?", (procedure_key.strip(),)).fetchone()
            kw_json = row["keywords_json"] if row else json.dumps([description.strip().lower()])
            conn.execute(
                """
                INSERT INTO cghs_tariffs (procedure_key, code, description, keywords_json, cghs_rate_nabh, cghs_rate_non_nabh, category)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(procedure_key) DO UPDATE SET
                    code = excluded.code,
                    description = excluded.description,
                    cghs_rate_nabh = excluded.cghs_rate_nabh,
                    cghs_rate_non_nabh = excluded.cghs_rate_non_nabh,
                    category = excluded.category
                """,
                (procedure_key.strip(), code.strip(), description.strip(), kw_json, float(cghs_rate_nabh), float(cghs_rate_non_nabh), category.strip()),
            )
            conn.commit()

    def get_database_summary(self) -> Dict[str, Any]:
        """Returns normalized table counts and schema integrity metrics for observability."""
        tables = [
            "hospitals",
            "doctors",
            "cghs_tariffs",
            "policyholders",
            "policies",
            "hcx_claims",
            "claim_line_items",
            "claim_audit_events",
            "submitted_claim_fingerprints",
        ]
        counts = {}
        with self._get_connection() as conn:
            fk_row = conn.execute("PRAGMA foreign_keys;").fetchone()
            fk_enabled = bool(fk_row[0]) if fk_row else False
            for t in tables:
                c = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                counts[t] = int(c)
        return {
            "database_path": self.db_path,
            "foreign_keys_enabled": fk_enabled,
            "tables": counts,
        }

    def seed_sample_inbox(self, force: bool = False):
        """Seeds 8 distinct, non-colliding HCX claims covering all queue outcomes."""
        with self._get_connection() as conn:
            if force:
                conn.execute("DELETE FROM claim_line_items")
                conn.execute("DELETE FROM claim_audit_events")
                conn.execute("DELETE FROM hcx_claims")
                conn.commit()
            else:
                cur = conn.execute("SELECT count(*) as cnt FROM hcx_claims")
                row = cur.fetchone()
                existing_count = row["cnt"] if row else 0
                line_cur = conn.execute("SELECT count(*) as cnt FROM claim_line_items")
                line_row = line_cur.fetchone()
                existing_lines = line_row["cnt"] if line_row else 0
                if existing_count >= 8 and existing_lines >= 8:
                    return

        samples = [
            {
                "workflow_id": "HCX-CLAIM-2026-001",
                "correlation_id": "CORR-APOLLO-001",
                "policy_number": "STAR-HLT-2024-8842",
                "policy_name": "Optima Restore Family Health",
                "patient_name": "Amit Kumar",
                "patient_age": 42,
                "patient_gender": "Male",
                "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
                "rohini_code": "8900012345678",
                "treating_doctor": "Dr. S. K. Narayanan (NMC: 48921-TN)",
                "admission_date": "12-Nov-2026",
                "discharge_date": "14-Nov-2026",
                "diagnosis": "K35.80",
                "diagnosis_title": "Acute Appendicitis (Laparoscopic Appendectomy)",
                "sum_insured": 500000.0,
                "billed_amount": 50000.0,
                "claimed_amount": 50000.0,
                "net_admissible_amount": 50000.0,
                "total_deductions": 0.0,
                "pipeline_decision": "AUTO_APPROVED_100_PERCENT",
                "voucher_id": "ICL-HCX-AUTH-001-9824",
                "status": "APPROVED",
                "sla_remaining_minutes": 48,
                "sla_status": "NORMAL_GREEN",
                "execution_latency_ms": 3.82,
                "advisory": "100% Cashless pre-authorization approved under IRDAI 1-Hour SLA guidelines.",
                "preset_key": "apollo_genuine",
                "line_items": [
                    {"s_no": 1, "description": "Twin Sharing Room Charges (2 Days)", "category": "ROOM_NURSING", "quantity": 2, "unit_price": 1500.0, "amount": 3000.0, "officer_note": "Within 1% SI allowance."},
                    {"s_no": 2, "description": "Laparoscopic Appendectomy Package", "category": "SURGERY_OT", "quantity": 1, "unit_price": 32000.0, "amount": 32000.0, "officer_note": "Approved per contract tariff."},
                    {"s_no": 3, "description": "OT, Diagnostics & Pharmacy Supply", "category": "PHARMACY", "quantity": 1, "unit_price": 15000.0, "amount": 15000.0, "officer_note": "Standard post-op inpatient medicines."},
                ],
            },
            {
                "workflow_id": "HCX-CLAIM-2026-002",
                "correlation_id": "CORR-APOLLO-002",
                "policy_number": "MAX-BUPA-2023-1190",
                "policy_name": "Health Companion Platinum",
                "patient_name": "Rajesh Sharma",
                "patient_age": 55,
                "patient_gender": "Male",
                "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
                "rohini_code": "8900012345678",
                "treating_doctor": "Dr. S. K. Narayanan (NMC: 48921-TN)",
                "admission_date": "12-Nov-2026",
                "discharge_date": "14-Nov-2026",
                "diagnosis": "J18.9",
                "diagnosis_title": "Severe Community-Acquired Pneumonia (With Room Cap Cuts)",
                "sum_insured": 500000.0,
                "billed_amount": 95000.0,
                "claimed_amount": 95000.0,
                "net_admissible_amount": 71168.0,
                "total_deductions": 23832.0,
                "pipeline_decision": "APPROVED_WITH_STATUTORY_CUTS",
                "voucher_id": "ICL-HCX-AUTH-002-4410",
                "status": "ADJUDICATED_WITH_CUTS",
                "sla_remaining_minutes": 29,
                "sla_status": "WARNING_AMBER",
                "execution_latency_ms": 4.15,
                "advisory": "Statutory reductions applied (-₹23,832.00) due to 1% room rent limit breach and proportional surgery scaling.",
                "preset_key": "apollo_genuine",
                "forensic_summary": {
                    "tamper_detected": False,
                    "overall_fraud_risk": "AUTHENTIC_CLEAN",
                    "composite_confidence": 0.11,
                    "flagged_reasons": [],
                },
                "line_items": [
                    {"s_no": 1, "description": "Single Deluxe Room Charges (3 Days)", "category": "ROOM_NURSING", "quantity": 3, "unit_price": 8000.0, "amount": 24000.0, "deduction_amount": 9000.0, "officer_note": "Breaches ₹5,000/day 1% SI cap (₹3,000/day × 3 = ₹9,000 excess cut)."},
                    {"s_no": 2, "description": "Pulmonary Bronchoscopy & ICU Management", "category": "SURGERY_OT", "quantity": 1, "unit_price": 71000.0, "amount": 71000.0, "deduction_amount": 14832.0, "officer_note": "Proportionately scaled per room ratio."},
                ],
            },
            {
                "workflow_id": "HCX-CLAIM-2026-003",
                "correlation_id": "CORR-CITY-003",
                "policy_number": "CARE-ADV-2022-7711",
                "policy_name": "Care Advantage 1 Crore",
                "patient_name": "Sunita Patel",
                "patient_age": 63,
                "patient_gender": "Female",
                "hospital_name": "City Care Hospital",
                "rohini_code": "8900000000001",
                "treating_doctor": "Dr. Priya Mehta (NMC: 72340-MH)",
                "admission_date": "10-Nov-2026",
                "discharge_date": "15-Nov-2026",
                "diagnosis": "M17.11",
                "diagnosis_title": "Primary Osteoarthritis (Total Knee Arthroplasty)",
                "sum_insured": 1000000.0,
                "billed_amount": 165000.0,
                "claimed_amount": 165000.0,
                "net_admissible_amount": 165000.0,
                "total_deductions": 0.0,
                "pipeline_decision": "HOSPITAL_REPLIED_PENDING_REVIEW",
                "voucher_id": None,
                "status": "HOSPITAL_REPLIED",
                "query_note": "Please upload prosthesis implant barcode sticker and signed OT operative notes.",
                "query_checklist": ["Implant Serial Barcode", "Operative Notes"],
                "hospital_reply_note": "Attached orthopedic implant barcode serial sheet and surgeon operative notes.",
                "hospital_reply_attachment": "implant_barcode_ot_notes.pdf (412.6 KB verified)",
                "sla_remaining_minutes": 19,
                "sla_status": "WARNING_AMBER",
                "execution_latency_ms": 4.60,
                "advisory": "Hospital submitted missing implant sticker & OT clarification documents; ready for final Officer review.",
                "preset_key": "apollo_genuine",
                "line_items": [
                    {"s_no": 1, "description": "Total Knee Arthroplasty Implant & OT Package", "category": "SURGERY_OT", "quantity": 1, "unit_price": 115000.0, "amount": 115000.0, "officer_note": "Implant barcode proof attached by hospital."},
                    {"s_no": 2, "description": "Single Private Ward (5 Days)", "category": "ROOM_NURSING", "quantity": 5, "unit_price": 10000.0, "amount": 50000.0, "officer_note": "Within ₹10L policy 1% SI allowance."},
                ],
            },
            {
                "workflow_id": "HCX-CLAIM-2026-004",
                "correlation_id": "CORR-APEX-004",
                "policy_number": "HDFC-ERGO-2025-3390",
                "policy_name": "My:Health Suraksha Silver",
                "patient_name": "Vikram Malhotra",
                "patient_age": 48,
                "patient_gender": "Male",
                "hospital_name": "External Healthcare Facility",
                "rohini_code": "8900099887766",
                "treating_doctor": "Dr. Suspended Practitioner (NMC: 00001-XX)",
                "admission_date": "14-Nov-2026",
                "discharge_date": "16-Nov-2026",
                "diagnosis": "K80.00",
                "diagnosis_title": "Calculus of Gallbladder (Cancelled Doctor & Non-Network)",
                "sum_insured": 400000.0,
                "billed_amount": 88000.0,
                "claimed_amount": 88000.0,
                "net_admissible_amount": 0.0,
                "total_deductions": 88000.0,
                "pipeline_decision": "ESCALATED_SIU_DOCTOR_LICENSE",
                "voucher_id": None,
                "status": "ESCALATED",
                "sla_remaining_minutes": 8,
                "sla_status": "URGENT_RED",
                "execution_latency_ms": 2.90,
                "advisory": "CRITICAL SIU ALERT: Treating practitioner NMC: 00001-XX is cancelled and hospital is non-network.",
                "preset_key": "apollo_tampered",
                "line_items": [
                    {"s_no": 1, "description": "Gallbladder Laparoscopy Package (Escalated)", "category": "SURGERY_OT", "quantity": 1, "unit_price": 88000.0, "amount": 88000.0, "deduction_amount": 88000.0, "officer_note": "Hold payout: NMC license cancelled & facility non-network."}
                ],
                "statutory_adjudication": {
                    "financial_summary": {"total_billed_amount": 88000.0, "total_deductions": 88000.0, "net_admissible_amount": 0.0},
                    "line_by_line_analysis": [
                        {"s_no": 1, "description": "Gallbladder Laparoscopy Package (Escalated)", "category": "SURGERY_OT", "billed_amount": 88000.0, "deduction_amount": 88000.0, "admissible_amount": 0.0, "officer_note": "Hold payout: NMC license cancelled & facility non-network."}
                    ],
                },
            },
            {
                "workflow_id": "HCX-CLAIM-2026-005",
                "correlation_id": "CORR-APOLLO-005",
                "policy_number": "NIVA-BUPA-2024-5512",
                "policy_name": "ReAssure 2.0 Comprehensive",
                "patient_name": "Sneha Iyer",
                "patient_age": 36,
                "patient_gender": "Female",
                "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
                "rohini_code": "8900012345678",
                "treating_doctor": "Dr. Rajan Khanna (NMC: 19211-DL)",
                "admission_date": "08-Nov-2026",
                "discharge_date": "11-Nov-2026",
                "diagnosis": "A90",
                "diagnosis_title": "Dengue Fever with Thrombocytopenia (Missing Lab Report)",
                "sum_insured": 750000.0,
                "billed_amount": 42000.0,
                "claimed_amount": 42000.0,
                "net_admissible_amount": 42000.0,
                "total_deductions": 0.0,
                "pipeline_decision": "QUERIED_PENDING_HOSPITAL",
                "voucher_id": None,
                "status": "QUERIED",
                "query_note": "Upload NS1 Elisa diagnostic sheet and single-donor platelet cross-match record.",
                "query_checklist": ["NS1 Diagnostic Report", "Platelet Cross-Match Sticker"],
                "sla_remaining_minutes": 24,
                "sla_status": "WARNING_AMBER",
                "execution_latency_ms": 3.44,
                "advisory": "Insurer query dispatched to Apollo Billing Desk; awaiting diagnostic platelet report.",
                "preset_key": "apollo_genuine",
                "line_items": [
                    {"s_no": 1, "description": "Single Room Isolation & Monitoring (3 Days)", "category": "ROOM_NURSING", "quantity": 3, "unit_price": 5000.0, "amount": 15000.0, "officer_note": "Within policy limit."},
                    {"s_no": 2, "description": "Single Donor Platelet Transfusion & NS1 Panel", "category": "INVESTIGATION", "quantity": 1, "unit_price": 27000.0, "amount": 27000.0, "officer_note": "Awaiting hospital lab attachment."}
                ],
            },
            {
                "workflow_id": "HCX-CLAIM-2026-006",
                "correlation_id": "CORR-CITY-006",
                "policy_number": "ICICI-LOM-2024-9045",
                "policy_name": "Complete Health Insurance Gold",
                "patient_name": "Aarav Sengupta",
                "patient_age": 51,
                "patient_gender": "Male",
                "hospital_name": "City Care Hospital",
                "rohini_code": "8900000000001",
                "treating_doctor": "Dr. Priya Mehta (NMC: 72340-MH)",
                "admission_date": "15-Nov-2026",
                "discharge_date": "18-Nov-2026",
                "diagnosis": "K40.90",
                "diagnosis_title": "Inguinal Hernia Repair (Suspected Bill Pixel Tampering)",
                "sum_insured": 500000.0,
                "billed_amount": 95000.0,
                "claimed_amount": 95000.0,
                "net_admissible_amount": 0.0,
                "total_deductions": 95000.0,
                "pipeline_decision": "ESCALATED_SIU_TAMPERING",
                "voucher_id": None,
                "status": "ESCALATED",
                "sla_remaining_minutes": 11,
                "sla_status": "URGENT_RED",
                "execution_latency_ms": 18.4,
                "advisory": "SIU Forensic Hold: ELA compression anomaly + Adobe Photoshop EXIF signature detected on invoice amount.",
                "preset_key": "apollo_tampered",
                "forensic_summary": {
                    "tamper_detected": True,
                    "overall_fraud_risk": "TAMPERING_CONFIRMED",
                    "composite_confidence": 0.91,
                    "flagged_reasons": [
                        "ELA Compression Anomaly detected over invoice amount line.",
                        "Software Signature Mismatch: Adobe Photoshop EXIF tag found."
                    ]
                },
                "line_items": [
                    {"s_no": 1, "description": "Mesh Hernioplasty Surgical Fee (Tampered Amount)", "category": "SURGERY_OT", "quantity": 1, "unit_price": 62000.0, "amount": 62000.0, "deduction_amount": 62000.0, "officer_note": "ELA splice detected on currency column."},
                    {"s_no": 2, "description": "Surgical Consumables & Recovery Room", "category": "PHARMACY", "quantity": 1, "unit_price": 33000.0, "amount": 33000.0, "deduction_amount": 33000.0, "officer_note": "Held pending SIU confirmation."}
                ],
                "statutory_adjudication": {
                    "financial_summary": {"total_billed_amount": 95000.0, "total_deductions": 95000.0, "net_admissible_amount": 0.0},
                    "line_by_line_analysis": [
                        {"s_no": 1, "description": "Mesh Hernioplasty Surgical Fee (Tampered Amount)", "category": "SURGERY_OT", "billed_amount": 62000.0, "deduction_amount": 62000.0, "admissible_amount": 0.0, "officer_note": "ELA splice detected on currency column."},
                        {"s_no": 2, "description": "Surgical Consumables & Recovery Room", "category": "PHARMACY", "billed_amount": 33000.0, "deduction_amount": 33000.0, "admissible_amount": 0.0, "officer_note": "Held pending SIU confirmation."}
                    ],
                },
            },
            {
                "workflow_id": "HCX-CLAIM-2026-007",
                "correlation_id": "CORR-APOLLO-007",
                "policy_number": "BAJAJ-ALL-2023-6182",
                "policy_name": "Health Guard Family Silver",
                "patient_name": "Meenakshi Sundaram",
                "patient_age": 66,
                "patient_gender": "Female",
                "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
                "rohini_code": "8900012345678",
                "treating_doctor": "Dr. S. K. Narayanan (NMC: 48921-TN)",
                "admission_date": "16-Nov-2026",
                "discharge_date": "17-Nov-2026",
                "diagnosis": "H26.9",
                "diagnosis_title": "Senile Cataract Phaco + IOL (SIU Cleared WhatsApp Scan)",
                "sum_insured": 400000.0,
                "billed_amount": 36000.0,
                "claimed_amount": 36000.0,
                "net_admissible_amount": 36000.0,
                "total_deductions": 0.0,
                "pipeline_decision": "SIU_CLEARED_FOR_ADJUDICATION",
                "voucher_id": None,
                "status": "UNDER_REVIEW",
                "siu_verdict": "CLEARED_FALSE_ALARM",
                "siu_notes": "Uniform WhatsApp DQT Q=68 re-compression confirmed authentic; cleared for Officer payout review.",
                "sla_remaining_minutes": 34,
                "sla_status": "NORMAL_GREEN",
                "execution_latency_ms": 6.12,
                "advisory": "SIU Cleared False Alarm: Document noise baseline verified authentic; unlocked for Claims Officer approval.",
                "preset_key": "apollo_flattened",
                "forensic_summary": {
                    "tamper_detected": False,
                    "overall_fraud_risk": "AUTHENTIC_CLEAN",
                    "composite_confidence": 0.14,
                    "flagged_reasons": []
                },
                "line_items": [
                    {"s_no": 1, "description": "Phacoemulsification & Foldable IOL Package", "category": "SURGERY_OT", "quantity": 1, "unit_price": 30000.0, "amount": 30000.0, "officer_note": "SIU verified authentic bill."},
                    {"s_no": 2, "description": "Daycare Ophthalmic Observation & Drops", "category": "ROOM_NURSING", "quantity": 1, "unit_price": 6000.0, "amount": 6000.0, "officer_note": "Daycare cataract exception covered."}
                ],
            },
            {
                "workflow_id": "HCX-CLAIM-2026-008",
                "correlation_id": "CORR-APOLLO-008",
                "policy_number": "HDFC-OPT-2024-3319",
                "policy_name": "Optima Secure Individual",
                "patient_name": "Kavita Deshpande",
                "patient_age": 39,
                "patient_gender": "Female",
                "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
                "rohini_code": "8900012345678",
                "treating_doctor": "Dr. S. K. Narayanan (NMC: 48921-TN)",
                "admission_date": "17-Nov-2026",
                "discharge_date": "19-Nov-2026",
                "diagnosis": "K80.20",
                "diagnosis_title": "Calculus of Gallbladder (Laparoscopic Cholecystectomy)",
                "sum_insured": 500000.0,
                "billed_amount": 44000.0,
                "claimed_amount": 44000.0,
                "net_admissible_amount": 44000.0,
                "total_deductions": 0.0,
                "pipeline_decision": "AUTO_APPROVED_100_PERCENT",
                "voucher_id": None,
                "status": "UNDER_REVIEW",
                "sla_remaining_minutes": 52,
                "sla_status": "NORMAL_GREEN",
                "execution_latency_ms": 3.45,
                "advisory": "100% clean bill within policy limits & zero tampering detected. Ready for Claims Officer approval.",
                "preset_key": "apollo_genuine",
                "forensic_summary": {
                    "tamper_detected": False,
                    "overall_fraud_risk": "AUTHENTIC_CLEAN",
                    "composite_confidence": 0.12,
                    "flagged_reasons": []
                },
                "line_items": [
                    {"s_no": 1, "description": "Twin Sharing Room Charges (2 Days)", "category": "ROOM_NURSING", "quantity": 2, "unit_price": 2000.0, "amount": 4000.0, "officer_note": "Within ₹5,000/day 1% SI cap."},
                    {"s_no": 2, "description": "Laparoscopic Cholecystectomy Package", "category": "SURGERY_OT", "quantity": 1, "unit_price": 28000.0, "amount": 28000.0, "officer_note": "Matches contracted tariff."},
                    {"s_no": 3, "description": "OT, Diagnostics & Post-Op Pharmacy", "category": "PHARMACY", "quantity": 1, "unit_price": 12000.0, "amount": 12000.0, "officer_note": "Standard inpatient consumables & medicines."}
                ],
            },
        ]

        existing_ids = set()
        if not force:
            with self._get_connection() as conn:
                existing_ids = {r[0] for r in conn.execute("SELECT workflow_id FROM hcx_claims").fetchall()}

        for s in samples:
            if not force and s["workflow_id"] in existing_ids:
                continue
            s.setdefault("signed_doc_status", "SEEDED_ON_FILE")
            s.setdefault("identity_match_status", "MATCH")
            s.setdefault("identity_match_note", "Pre-seeded historical claim verified against policyholder master record.")
            self.save_claim(s)


claim_db = ClaimDatabase()
