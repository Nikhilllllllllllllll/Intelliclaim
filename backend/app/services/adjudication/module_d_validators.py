"""
IntelliClaim - Module D: Duplicate Claim, NMC & ROHINI Validators
=================================================================
Implements:
1. ClaimDeduplicationEngine – cross-claim hash-based duplicate detection
2. NMCDoctorValidator       – NMC doctor license registry lookup (simulation)
3. ROHINIHospitalValidator  – NHA ROHINI network accreditation check (simulation)

In a production system these would call live government APIs:
  - NMC public registry: https://www.nmc.org.in/MCIRest/open/getPGMedRegisteredDoctor
  - NHA ROHINI: https://rohini.nhp.gov.in
"""

from datetime import datetime
import hashlib
import re
import difflib
import time
import threading
from typing import Dict, Any, Optional, List, Tuple

from backend.app.services.hcx.claim_db import claim_db
from backend.app.services.adjudication.clinical_correlator import _safe_float


# ───────────────────────────────────────────────────────────────────────────────
# REGISTRY CACHE WITH 24-HOUR TTL
# ───────────────────────────────────────────────────────────────────────────────
class RegistryCache:
    """Thread-safe in-memory cache with TTL (Time-To-Live). Default 24 hours."""
    def __init__(self, default_ttl_seconds: int = 86400):
        self.default_ttl = default_ttl_seconds
        self._cache: Dict[str, Tuple[float, Any]] = {}
        self._lock = threading.RLock()

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            if key in self._cache:
                ts, val = self._cache[key]
                if time.time() - ts < self.default_ttl:
                    return val
                else:
                    del self._cache[key]
            return None

    def set(self, key: str, value: Any):
        with self._lock:
            self._cache[key] = (time.time(), value)

    def clear(self):
        with self._lock:
            self._cache.clear()


registry_cache = RegistryCache(default_ttl_seconds=86400)


# ───────────────────────────────────────────────────────────────────────────────
# IN-MEMORY CLAIM REGISTRY (would be a database in production)
# ───────────────────────────────────────────────────────────────────────────────
_DEDUP_LOCK = threading.RLock()
_MAX_DEDUP_CACHE = 5000
_SUBMITTED_CLAIMS_REGISTRY: Dict[str, Dict] = {}
_PERSON_EVENT_REGISTRY: Dict[str, List[Dict[str, Any]]] = {}

_DEDUP_DATE_FORMATS = (
    "%Y-%m-%d", "%d-%b-%Y", "%d/%m/%Y", "%d-%m-%Y",
    "%d %b %Y", "%d.%m.%Y", "%d-%B-%Y", "%d %B %Y",
    "%Y/%m/%d", "%m/%d/%Y",
)


def _canonicalize_admission_date(date_str: Optional[str]) -> str:
    """Normalizes varied date strings (e.g., '12-Nov-2026', '12/11/2026') to ISO YYYY-MM-DD."""
    s = str(date_str or "").strip()
    if not s:
        return ""
    for fmt in _DEDUP_DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s.lower()


def _cache_put_submission(fingerprint: str, entry: Dict[str, Any]) -> None:
    if fingerprint in _SUBMITTED_CLAIMS_REGISTRY:
        _SUBMITTED_CLAIMS_REGISTRY.pop(fingerprint, None)
    while len(_SUBMITTED_CLAIMS_REGISTRY) >= _MAX_DEDUP_CACHE:
        _SUBMITTED_CLAIMS_REGISTRY.pop(next(iter(_SUBMITTED_CLAIMS_REGISTRY)), None)
    _SUBMITTED_CLAIMS_REGISTRY[fingerprint] = entry


def _cache_put_person_event(person_key: str, entry: Dict[str, Any]) -> None:
    if person_key in _PERSON_EVENT_REGISTRY:
        existing = _PERSON_EVENT_REGISTRY.pop(person_key)
    else:
        existing = []
        while len(_PERSON_EVENT_REGISTRY) >= _MAX_DEDUP_CACHE:
            _PERSON_EVENT_REGISTRY.pop(next(iter(_PERSON_EVENT_REGISTRY)), None)
    if not any(e.get("fingerprint") == entry.get("fingerprint") for e in existing):
        existing.append(entry)
    _PERSON_EVENT_REGISTRY[person_key] = existing


class ClaimDeduplicationEngine:
    """
    Detects:
      1. Exact duplicate re-submissions on the SAME policy_number (CRITICAL fraud block)
      2. Near-duplicate submissions on same policy+admission date with minor amount shifts
      3. Cross-policy concurrent claims by the SAME PERSON (different policy numbers for
         the same hospitalization/accident event) -> triggers IRDAI Contribution Split!
    """

    @staticmethod
    def _compute_claim_fingerprint(
        policy_number: Optional[str],
        rohini_code: Optional[str],
        admission_date: Optional[str],
        claimed_amount: Any,
        patient_name: Optional[str] = ""
    ) -> str:
        """SHA-256 fingerprint of exact policy + canonical admission date + claim identifiers."""
        pol_clean = str(policy_number or "").strip().upper()
        roh_clean = str(rohini_code or "").strip()
        iso_date = _canonicalize_admission_date(admission_date)
        amt = round(_safe_float(claimed_amount, 0.0), 2)
        # Include normalized patient name when present to avoid Family Floater false duplicate collisions
        p_norm = re.sub(r"\s+", " ", str(patient_name or "").strip().lower())
        raw = (
            f"{pol_clean}|{roh_clean}|{iso_date}|{amt}|{p_norm}"
            if p_norm
            else f"{pol_clean}|{roh_clean}|{iso_date}|{amt}"
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]

    @staticmethod
    def _compute_person_event_key(
        patient_identifier: Optional[str],
        rohini_code: Optional[str],
        admission_date: Optional[str]
    ) -> str:
        """Person-level fingerprint IGNORING policy_number to catch multi-insurance stacking."""
        clean_id = re.sub(r"[^a-z0-9]", "", str(patient_identifier or "").lower().strip())
        roh_clean = str(rohini_code or "").strip()
        iso_date = _canonicalize_admission_date(admission_date)
        raw = f"{clean_id}|{roh_clean}|{iso_date}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:20]

    def check_duplicate(self, claim_data: Optional[Dict[str, Any]], record_submission: bool = True) -> Dict[str, Any]:
        """
        Checks exact policy duplicate, same-policy near-duplicate, AND cross-policy multi-insurance applications.
        Holds _DEDUP_LOCK atomically across check-and-insert and persists to SQLite when `record_submission=True`.
        """
        safe_data = claim_data or {}
        policy_num = str(safe_data.get("policy_number") or "UNKNOWN").strip().upper()
        rohini_code = str(safe_data.get("rohini_code") or "").strip()
        admission_date = str(safe_data.get("admission_date") or "").strip()
        iso_date = _canonicalize_admission_date(admission_date)
        claimed_amount = _safe_float(safe_data.get("claimed_amount"), 0.0)
        p_name_raw = str(safe_data.get("patient_name") or "")
        p_name_norm = re.sub(r"\s+", " ", p_name_raw.strip().lower())
        patient_id = str(
            safe_data.get("patient_id")
            or safe_data.get("masked_aadhaar")
            or p_name_raw
        )

        fingerprint = self._compute_claim_fingerprint(
            policy_number=policy_num,
            rohini_code=rohini_code,
            admission_date=admission_date,
            claimed_amount=claimed_amount,
            patient_name=p_name_raw,
        )
        person_key = self._compute_person_event_key(patient_id, rohini_code, admission_date)

        with _DEDUP_LOCK:
            # 1. Exact same policy re-submission (RAM + persistent SQLite check)
            prior = _SUBMITTED_CLAIMS_REGISTRY.get(fingerprint)
            if prior is not None:
                _cache_put_submission(fingerprint, prior)
            else:
                try:
                    prior = claim_db.get_fingerprint(fingerprint)
                    if prior:
                        _cache_put_submission(fingerprint, prior)
                except Exception:
                    prior = None

            if prior:
                return {
                    "is_duplicate": True,
                    "near_duplicate_warning": False,
                    "multi_policy_detected": False,
                    "concurrent_policies": [],
                    "fingerprint": fingerprint,
                    "person_event_key": person_key,
                    "prior_submission_id": prior.get("claim_id"),
                    "prior_submission_date": prior.get("submitted_at"),
                    "risk_level": "CRITICAL",
                    "advisory": (
                        f"DUPLICATE CLAIM DETECTED: Fingerprint matches prior submission "
                        f"'{prior.get('claim_id')}' on {prior.get('submitted_at')}. "
                        f"Possible dual-insurance fraud or re-submission of denied claim."
                    )
                }

            # 2. Check cross-policy & same-policy-near-duplicate submissions (RAM + SQLite)
            prior_person_claims = list(_PERSON_EVENT_REGISTRY.get(person_key, []))
            try:
                db_person_claims = claim_db.get_claims_by_person_event(person_key)
                known_fps = {c.get("fingerprint") for c in prior_person_claims}
                for dbc in db_person_claims:
                    if dbc.get("fingerprint") not in known_fps:
                        prior_person_claims.append(dbc)
                        _cache_put_person_event(person_key, dbc)
            except Exception:
                pass

            other_policies = [c for c in prior_person_claims if c.get("policy_number") != policy_num]

            # Secondary near-duplicate check on same policy + canonical admission date (+ rohini + patient if present)
            near_dup_prior = None
            for existing in _SUBMITTED_CLAIMS_REGISTRY.values():
                if (
                    existing.get("policy_number") == policy_num
                    and existing.get("admission_date_iso", _canonicalize_admission_date(existing.get("admission_date"))) == iso_date
                    and existing.get("rohini_code", "") == rohini_code
                    and (not p_name_norm or not existing.get("patient_name_norm") or existing.get("patient_name_norm") == p_name_norm)
                ):
                    near_dup_prior = existing
                    break
            if near_dup_prior is None:
                same_policy_person = [c for c in prior_person_claims if c.get("policy_number") == policy_num]
                if same_policy_person:
                    near_dup_prior = same_policy_person[0]

            # Register both exact fingerprint and person-level event atomically before releasing lock
            now_str = datetime.now().strftime("%d-%b-%Y %H:%M")
            entry = {
                "claim_id": policy_num,
                "policy_number": policy_num,
                "policy_type": safe_data.get("policy_type", "HEALTH_INDEMNITY"),
                "sum_insured": max(0.0, _safe_float(safe_data.get("sum_insured"), 500000.0)),
                "submitted_at": now_str,
                "admission_date": admission_date,
                "admission_date_iso": iso_date,
                "patient_name_norm": p_name_norm,
                "rohini_code": rohini_code,
                "claimed_amount": claimed_amount,
                "fingerprint": fingerprint,
                "person_event_key": person_key,
            }
            if record_submission:
                _cache_put_submission(fingerprint, entry)
                _cache_put_person_event(person_key, entry)
                try:
                    claim_db.record_claim_fingerprint(entry)
                except Exception:
                    pass

        if other_policies:
            return {
                "is_duplicate": False,
                "near_duplicate_warning": bool(near_dup_prior),
                "multi_policy_detected": True,
                "concurrent_policies": prior_person_claims,
                "fingerprint": fingerprint,
                "person_event_key": person_key,
                "risk_level": "HIGH_CONTRIBUTION_CHECK",
                "advisory": (
                    f"MULTI-POLICY CLAIM DETECTED: Same claimant already filed {len(other_policies)} "
                    f"other policy claim(s) for this admission ({', '.join(c['policy_number'] for c in other_policies)}). "
                    f"IRDAI Contribution Rule pro-rata compensation split required."
                )
            }

        if near_dup_prior:
            prior_amt = _safe_float(near_dup_prior.get("claimed_amount"), 0.0)
            diff_amt = round(abs(claimed_amount - prior_amt), 2)
            return {
                "is_duplicate": False,
                "near_duplicate_warning": True,
                "multi_policy_detected": False,
                "concurrent_policies": [],
                "fingerprint": fingerprint,
                "person_event_key": person_key,
                "prior_submission_id": near_dup_prior.get("claim_id"),
                "prior_submission_date": near_dup_prior.get("submitted_at"),
                "prior_claimed_amount": prior_amt,
                "risk_level": "HIGH_NEAR_DUPLICATE",
                "advisory": (
                    f"NEAR-DUPLICATE WARNING: Another claim already exists on policy '{policy_num}' for "
                    f"admission date '{iso_date or admission_date}' (prior ₹{prior_amt:,.2f} vs current ₹{claimed_amount:,.2f}, "
                    f"delta ₹{diff_amt:,.2f}). Verify whether this is an altered re-submission or supplemental bill."
                )
            }

        return {
            "is_duplicate": False,
            "near_duplicate_warning": False,
            "multi_policy_detected": False,
            "concurrent_policies": [],
            "fingerprint": fingerprint,
            "person_event_key": person_key,
            "risk_level": "CLEAR",
            "advisory": "No prior duplicate or concurrent cross-policy claim found in registry."
        }


# ───────────────────────────────────────────────────────────────────────────────
# NMC DOCTOR REGISTRY VALIDATOR
# ───────────────────────────────────────────────────────────────────────────────

# Simulated NMC registry – active valid registrations
# Format: "NMC_NUMBER": {"name": ..., "state": ..., "active": bool, "specialty": ...}
_NMC_REGISTRY: Dict[str, Dict] = {
    "48921-TN": {"name": "Dr. S. K. Narayanan", "state": "Tamil Nadu", "active": True, "specialty": "General Surgery"},
    "72340-MH": {"name": "Dr. Priya Mehta", "state": "Maharashtra", "active": True, "specialty": "Obstetrics & Gynecology"},
    "19211-DL": {"name": "Dr. Rajan Khanna", "state": "Delhi", "active": True, "specialty": "Cardiology"},
    "55012-KA": {"name": "Dr. Anitha Reddy", "state": "Karnataka", "active": True, "specialty": "Neurosurgery"},
    "00001-XX": {"name": "CANCELLED DOCTOR", "state": "N/A", "active": False, "specialty": "None"},
}


class NMCDoctorValidator:
    """
    Validates treating physician's NMC registration number against the
    National Medical Commission practitioner registry.

    Production endpoint: NMC REST API (requires API key)
    """

    _NMC_NUMBER_PATTERN = re.compile(r"NMC\s*[:\-]?\s*([A-Z0-9\-]+)", re.IGNORECASE)

    def validate(self, treating_doctor_string: Optional[str]) -> Dict[str, Any]:
        """
        Extract and validate NMC number from the treating_doctor field.
        e.g. "Dr. S. K. Narayanan (NMC: 48921-TN)"
        """
        result = {
            "nmc_number_found": False,
            "nmc_number": None,
            "is_valid_registration": False,
            "is_active": False,
            "doctor_name": None,
            "specialty": None,
            "state": None,
            "risk_level": "UNKNOWN",
            "advisory": "NMC number not found in doctor string."
        }

        raw_doc = str(treating_doctor_string or "").strip()
        if not raw_doc:
            result["risk_level"] = "MEDIUM"
            result["advisory"] = (
                "Treating doctor string is empty. Manual NMC verification recommended."
            )
            return result

        match = self._NMC_NUMBER_PATTERN.search(raw_doc)
        if not match:
            result["risk_level"] = "MEDIUM"
            result["advisory"] = (
                "NMC registration number not parseable from doctor field. "
                "Manual verification recommended."
            )
            return result

        nmc_num = match.group(1).strip().upper()
        result["nmc_number_found"] = True
        result["nmc_number"] = nmc_num

        cache_key = f"nmc:{nmc_num}"
        cached_entry = registry_cache.get(cache_key)
        if cached_entry:
            reg = cached_entry
            cache_status = "HIT"
            source_name = "SQLITE_NMC_REGISTRY_CACHED"
        else:
            db_doc = None
            try:
                db_doc = claim_db.get_doctor(nmc_num)
            except Exception:
                db_doc = None

            if db_doc:
                reg = db_doc
                registry_cache.set(cache_key, reg)
                cache_status = "MISS"
                source_name = "SQLITE_NMC_REGISTRY"
            elif nmc_num in _NMC_REGISTRY:
                reg = _NMC_REGISTRY[nmc_num]
                registry_cache.set(cache_key, reg)
                cache_status = "MISS"
                source_name = "FALLBACK_NMC_REGISTRY"
            else:
                reg = None
                cache_status = "NOT_FOUND"
                source_name = "SQLITE_NMC_REGISTRY"

        result["cache_status"] = cache_status
        result["registry_source"] = source_name

        if reg:
            result["is_valid_registration"] = True
            result["is_active"] = reg["active"]
            result["doctor_name"] = reg["name"]
            result["specialty"] = reg["specialty"]
            result["state"] = reg["state"]

            # Identity cross-check: Compare claimed doctor name against registered license holder
            claimed_name = re.sub(r"\s*\(NMC.*?\)", "", raw_doc, flags=re.IGNORECASE).strip()
            claimed_name = re.sub(r"\s*\(?\s*NMC\s*[:\-]?.*?\)?$", "", claimed_name, flags=re.IGNORECASE).strip()
            # Clean Dr. prefix and whitespace for comparison
            c_clean = re.sub(r"^Dr\.?\s*", "", claimed_name, flags=re.IGNORECASE).strip().lower()
            r_clean = re.sub(r"^Dr\.?\s*", "", reg["name"], flags=re.IGNORECASE).strip().lower()

            name_sim = difflib.SequenceMatcher(None, c_clean, r_clean).ratio()
            result["name_match_ratio"] = round(name_sim, 2)

            if not reg["active"]:
                result["risk_level"] = "CRITICAL"
                result["advisory"] = (
                    f"ALERT: NMC registration {nmc_num} is CANCELLED/SUSPENDED. "
                    f"Practitioner may not legally practice medicine. Escalate immediately."
                )
            elif len(c_clean) <= 3:
                result["risk_level"] = "MEDIUM"
                result["advisory"] = (
                    f"Doctor name '{claimed_name or raw_doc}' is abbreviated/missing; license {nmc_num} "
                    f"belongs to '{reg['name']}'. Manual identity verification recommended."
                )
            elif name_sim < 0.40:
                # License valid, but doctor name does not match at all -> Identity Spoofing!
                result["is_active"] = False
                result["risk_level"] = "CRITICAL"
                result["advisory"] = (
                    f"IDENTITY SPOOFING DETECTED: License {nmc_num} belongs to '{reg['name']}', "
                    f"but bill claims '{claimed_name}' (Match: {int(name_sim*100)}%). "
                    f"Possible stolen medical registration. Escalate to SIU immediately."
                )
            else:
                result["risk_level"] = "CLEAR"
                result["advisory"] = (
                    f"NMC registration {nmc_num} verified: {reg['name']} – "
                    f"{reg['specialty']}, {reg['state']}. Active registration."
                )
        else:
            result["risk_level"] = "HIGH"
            result["advisory"] = (
                f"NMC number '{nmc_num}' not found in registry. "
                f"Possible ghost doctor or forged credentials. Escalate for manual verification."
            )

        return result


# ───────────────────────────────────────────────────────────────────────────────
# ROHINI HOSPITAL NETWORK VALIDATOR
# ───────────────────────────────────────────────────────────────────────────────

# Simulated ROHINI (Repository of Health Insurance for India) registry
# NHA maintains ~40,000+ hospitals
_ROHINI_REGISTRY: Dict[str, Dict] = {
    "8900012345678": {
        "name": "Apollo Hospitals Enterprise Ltd., Greams Road",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "type": "NABH_TERTIARY",
        "active_network": True,
        "empanelment_status": "ACTIVE",
        "package_tariff_negotiated": True,
    },
    "8900099887766": {
        "name": "External Healthcare Facility",
        "city": "Unknown",
        "state": "Unknown",
        "type": "GENERAL",
        "active_network": False,
        "empanelment_status": "NOT_EMPANELLED",
        "package_tariff_negotiated": False,
    },
    "8900000000001": {
        "name": "City Care Hospital",
        "city": "Mumbai",
        "state": "Maharashtra",
        "type": "NABH_SECONDARY",
        "active_network": True,
        "empanelment_status": "ACTIVE",
        "package_tariff_negotiated": True,
    },
}


class ROHINIHospitalValidator:
    """
    Validates hospital ROHINI code against the NHA empanelment registry.
    Non-network hospitals are ineligible for cashless settlement.
    """

    def validate(self, rohini_code: Optional[str]) -> Dict[str, Any]:
        """
        Lookup a hospital ROHINI code and return network/accreditation status.
        """
        clean_code = str(rohini_code or "").strip()
        result = {
            "rohini_code": clean_code,
            "is_valid_rohini": False,
            "is_network_hospital": False,
            "empanelment_status": "UNKNOWN",
            "hospital_name": None,
            "hospital_type": None,
            "city": None,
            "state": None,
            "risk_level": "UNKNOWN",
            "cashless_eligible": False,
            "advisory": "ROHINI code not found in NHA network registry."
        }

        if not clean_code:
            result["risk_level"] = "HIGH"
            result["advisory"] = "ROHINI code is missing. Escalate for hospital verification."
            return result

        cache_key = f"rohini:{clean_code}"
        cached_entry = registry_cache.get(cache_key)
        if cached_entry:
            reg = cached_entry
            cache_status = "HIT"
            source_name = "SQLITE_ROHINI_REGISTRY_CACHED"
        else:
            db_hosp = None
            try:
                db_hosp = claim_db.get_hospital(clean_code)
            except Exception:
                db_hosp = None

            if db_hosp:
                reg = db_hosp
                registry_cache.set(cache_key, reg)
                cache_status = "MISS"
                source_name = "SQLITE_ROHINI_REGISTRY"
            elif clean_code in _ROHINI_REGISTRY:
                reg = _ROHINI_REGISTRY[clean_code]
                registry_cache.set(cache_key, reg)
                cache_status = "MISS"
                source_name = "FALLBACK_ROHINI_REGISTRY"
            else:
                reg = None
                cache_status = "NOT_FOUND"
                source_name = "SQLITE_ROHINI_REGISTRY"

        result["cache_status"] = cache_status
        result["registry_source"] = source_name

        if reg:
            result["is_valid_rohini"] = True
            result["hospital_name"] = reg["name"]
            result["hospital_type"] = reg["type"]
            result["city"] = reg["city"]
            result["state"] = reg["state"]
            result["empanelment_status"] = reg["empanelment_status"]
            result["is_network_hospital"] = reg["active_network"]
            result["cashless_eligible"] = reg["active_network"] and reg["package_tariff_negotiated"]

            if reg["active_network"]:
                result["risk_level"] = "CLEAR"
                result["advisory"] = (
                    f"ROHINI {clean_code}: {reg['name']} is an active empanelled "
                    f"network hospital ({reg['type']}). Cashless eligible."
                )
            else:
                result["risk_level"] = "CRITICAL"
                result["advisory"] = (
                    f"ALERT: ROHINI {clean_code} ({reg['name']}) is NOT an empanelled network hospital. "
                    f"Cashless treatment at non-network facilities is inadmissible without prior approval. "
                    f"Reimbursement mode only."
                )
        else:
            result["risk_level"] = "HIGH"
            result["advisory"] = (
                f"ROHINI code '{clean_code}' does not exist in NHA registry. "
                f"Possibly forged hospital identity. Escalate for verification."
            )

        return result


# ── Singleton instances ──────────────────────────────────────────────────────
deduplication_engine = ClaimDeduplicationEngine()
nmc_validator = NMCDoctorValidator()
rohini_validator = ROHINIHospitalValidator()
