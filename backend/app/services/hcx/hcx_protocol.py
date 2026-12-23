"""
IntelliClaim - ABDM HCX (Health Claims Exchange) Protocol Adapter
================================================================
Implements National Health Authority (NHA) ABDM HCX v1.2 claim exchange schema.
Handles incoming FHIR Claim JSON objects for cashless pre-authorization and discharge settlement.
"""

import os
import math
import time
import uuid
import json
import hmac
import hashlib
import base64
import datetime
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.services.ocr.clinical_categorizer import ClinicalCategorizer
from backend.app.services.hcx.claim_db import claim_db


class HCXLineItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    sequence: int = Field(default=1, ge=1, le=10000)
    description: str = Field(..., min_length=1, max_length=500)
    category: str = Field(default="GENERAL", max_length=64)
    quantity: float = Field(default=1.0, gt=0.0, le=10000.0)
    unit_price: float = Field(default=0.0, ge=0.0, le=100_000_000.0)
    total_amount: float = Field(..., ge=0.0, le=100_000_000.0)

    @field_validator("quantity", "unit_price", "total_amount")
    @classmethod
    def _validate_finite(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Line item numeric fields must be finite.")
        return v


class HCXClaimRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    workflow_id: Optional[str] = Field(default=None, max_length=120)
    correlation_id: Optional[str] = Field(default=None, max_length=120)
    sender_code: Optional[str] = Field(default=None, max_length=120, description="Hospital ABDM / ROHINI facility ID")
    recipient_code: Optional[str] = Field(default=None, max_length=120, description="Insurer / TPA participant code")
    timestamp: str = Field(default_factory=lambda: datetime.datetime.now().isoformat())
    action: str = Field(default="claim/submit", max_length=64)

    # Patient & Policy
    patient_id: Optional[str] = Field(default=None, max_length=120)
    patient_name: Optional[str] = Field(default=None, max_length=200)
    patient_gender: Optional[str] = Field(default="Male", max_length=32)
    patient_age: Optional[int] = Field(default=40, ge=0, le=130)
    policy_number: str = Field(..., min_length=1, max_length=120)
    policy_name: Optional[str] = Field(default=None, max_length=200)
    sum_insured: Optional[float] = Field(default=None, ge=0.0, le=1_000_000_000.0)
    policy_vintage_years: Optional[float] = Field(default=None, ge=0.0, le=100.0)

    # Facility & Clinician
    hospital_name: Optional[str] = Field(default=None, max_length=240)
    rohini_code: Optional[str] = Field(default=None, max_length=64)
    treating_doctor_name: Optional[str] = Field(default=None, max_length=200)
    nmc_registration_number: Optional[str] = Field(default=None, max_length=64)

    # Clinical & Stay Details
    admission_date: Optional[str] = Field(default=None, max_length=64)
    discharge_date: Optional[str] = Field(default=None, max_length=64)
    primary_diagnosis_icd10: Optional[str] = Field(default=None, max_length=64)
    diagnosis_title: Optional[str] = Field(default=None, max_length=240)
    total_claimed_amount: float = Field(default=0.0, ge=0.0, le=100_000_000.0)

    # Itemized Billing Rows
    items: List[HCXLineItem] = Field(default_factory=list, max_length=500)

    @field_validator("sum_insured", "policy_vintage_years", "total_claimed_amount")
    @classmethod
    def _validate_finite_opt(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not math.isfinite(v):
            raise ValueError("Numeric claim field must be finite.")
        return v


class HCXProtocolAdapter:
    """Parses, validates, and acknowledges ABDM HCX incoming payloads."""

    @staticmethod
    def parse_and_normalize(payload: Dict[str, Any]) -> Dict[str, Any]:
        """Validates incoming HCX claim and normalizes into internal IntelliClaim format with real categorization & policy lookup."""
        # Security: always assign server-side workflow_id to prevent cross-hospital or finalized-claim overwrites
        external_workflow_ref = str(payload.get("workflow_id") or "").strip()[:120] or None
        workflow_id = f"HCX-WF-{uuid.uuid4().hex[:10].upper()}"
        correlation_id = payload.get("correlation_id") or f"CORR-{int(time.time())}"
        policy_number = payload.get("policy_number", "UNKNOWN-POLICY")

        from backend.app.services.adjudication.identity_matcher import match_patient_identity

        # Lookup persisted policy + holder record when registered in SQLite.
        # Verify submitted patient identity BEFORE replacing fields with insurer policy terms!
        db_policy = claim_db.get_policy_with_holder(policy_number)
        id_check = match_patient_identity(
            submitted_name=payload.get("patient_name"),
            policy_record=db_policy,
            submitted_aadhaar=payload.get("aadhaar_number") or payload.get("masked_aadhaar"),
            public_safe_error=False,
        )
        if id_check["is_mismatch"]:
            raise ValueError(f"PATIENT_IDENTITY_MISMATCH: {id_check['reason']}")

        signed_ref = (
            str(payload.get("signed_doc_ref") or payload.get("signed_doc_name") or "").strip()
            or str((payload.get("signed_insurance_doc") or {}).get("filename") or "").strip()
        )
        if db_policy:
            vintage_yrs: Optional[float] = float(db_policy["policy_vintage_years"])
            eligible_tier = db_policy.get("eligible_room_tier")
            sum_insured = float(db_policy["sum_insured"])
            patient_age = int(db_policy["patient_age"])
            patient_gender = db_policy["patient_gender"]
            policy_name = db_policy["policy_name"]
            patient_name = db_policy["patient_name"]
        else:
            raw_v = payload.get("policy_vintage_years")
            vintage_yrs = float(raw_v) if raw_v is not None else None
            eligible_tier = payload.get("eligible_room_tier")
            raw_si = payload.get("sum_insured")
            sum_insured = float(raw_si) if raw_si is not None else 500000.0
            patient_age = int(payload.get("patient_age") if payload.get("patient_age") is not None else 40)
            patient_gender = payload.get("patient_gender") or "Not provided"
            policy_name = payload.get("policy_name") or "Standard Health Policy"
            patient_name = payload.get("patient_name") or "Not provided"

        doc_name = str(payload.get("treating_doctor_name") or "").strip()
        nmc_reg = str(payload.get("nmc_registration_number") or "").strip()
        if doc_name and nmc_reg:
            treating_doctor_str = f"{doc_name} (NMC: {nmc_reg})"
        elif doc_name:
            treating_doctor_str = doc_name
        elif nmc_reg:
            treating_doctor_str = f"NMC: {nmc_reg}"
        else:
            treating_doctor_str = ""

        normalized_claim = {
            "workflow_id": workflow_id,
            "external_workflow_ref": external_workflow_ref,
            "correlation_id": correlation_id,
            "id": workflow_id.lower(),
            "policy_number": policy_number,
            "policy_name": policy_name,
            "sum_insured": sum_insured,
            "claimed_amount": float(payload.get("total_claimed_amount") or 0.0),
            "patient_name": patient_name,
            "patient_age": patient_age,
            "patient_gender": patient_gender,
            "hospital_name": str(payload.get("hospital_name") or "").strip() or "Not provided",
            "rohini_code": str(payload.get("rohini_code") or "").strip(),
            "treating_doctor": treating_doctor_str,
            "admission_date": str(payload.get("admission_date") or "").strip(),
            "discharge_date": str(payload.get("discharge_date") or "").strip(),
            "diagnosis": str(payload.get("primary_diagnosis_icd10") or "").strip() or "Not provided",
            "clinical_notes": payload.get("clinical_notes", ""),
            "policy_vintage_years": vintage_yrs,
            "section_45_active": bool(vintage_yrs is not None and vintage_yrs >= 5.0),
            "signed_doc_filename": signed_ref or None,
            "signed_doc_status": "VERIFIED_ATTACHED" if signed_ref else "MISSING",
            "identity_match_status": id_check["status"],
            "identity_match_note": id_check["reason"],
        }
        if eligible_tier:
            normalized_claim["eligible_room_tier"] = eligible_tier

        # Normalize & clinically categorize line items via IRDAI Schedule I mapper
        categorizer = ClinicalCategorizer()
        raw_items = payload.get("items", [])
        normalized_items = []
        for idx, it in enumerate(raw_items, 1):
            desc = it.get("description", "Medical Service")
            stated_cat = it.get("category", "GENERAL")
            cat_info = categorizer.categorize_item(desc, stated_cat)
            normalized_items.append({
                "s_no": it.get("sequence", idx),
                "description": desc,
                "category": stated_cat,
                "normalized_category": cat_info["normalized_category"],
                "category_badge": cat_info["display_badge"],
                "is_non_payable_consumable": cat_info["is_non_payable_consumable"],
                "exclusion_reason": cat_info["exclusion_reason"],
                "quantity": float(it.get("quantity", 1.0)),
                "unit_price": float(it.get("unit_price", it.get("total_amount", 0.0))),
                "amount": float(it.get("total_amount", 0.0))
            })

        return {
            "workflow_id": workflow_id,
            "correlation_id": correlation_id,
            "claim_data": normalized_claim,
            "line_items": normalized_items
        }

    @staticmethod
    def create_hcx_ack(workflow_id: str, correlation_id: str, status: str = "QUEUED") -> Dict[str, Any]:
        """Constructs official ABDM HCX acknowledgment envelope."""
        return {
            "x-hcx-status": status,
            "workflow_id": workflow_id,
            "correlation_id": correlation_id,
            "timestamp": datetime.datetime.now().isoformat(),
            "response": {
                "status": "ACCEPTED",
                "message": "Claim successfully queued into IntelliClaim automated adjudication pipeline."
            }
        }

    _ALLOWED_JWS_ALGS = {"RS256", "PS256", "HS256"}
    _ALLOWED_JWE_ALGS = {"RSA-OAEP-256", "RSA-OAEP"}

    @staticmethod
    def _b64url_decode(segment: str) -> bytes:
        if not segment or not isinstance(segment, str):
            raise ValueError("Empty Base64URL segment")
        padding = "=" * (-len(segment) % 4)
        std_b64 = segment.replace("-", "+").replace("_", "/") + padding
        return base64.b64decode(std_b64, validate=True)

    @classmethod
    def verify_hcx_signature(cls, token: str, hmac_secret: Optional[str] = None) -> Dict[str, Any]:
        """
        Fail-closed cryptographic validation of ABDM HCX JWS/JWE envelopes:
        - Strictly decodes Base64URL JOSE header & payload JSON
        - Rejects alg='none', unsupported algorithms, missing/expired exp, and short signatures
        - Verifies HMAC-SHA256 BEFORE registering jti in replay guard (prevents unauthenticated replay poisoning)
        - Fails closed for unverified RS256/PS256/JWE envelopes unless real PKI verification/decryption is configured
        """
        if not token or not isinstance(token, str):
            return {"is_valid": False, "error": "Empty or invalid token format"}
        parts = token.strip().split(".")
        if len(parts) not in [3, 5]:
            return {"is_valid": False, "error": "Token must be compact JWS (3 parts) or JWE (5 parts)"}

        try:
            header_bytes = cls._b64url_decode(parts[0])
            header = json.loads(header_bytes.decode("utf-8"))
        except Exception:
            return {"is_valid": False, "error": "Malformed Base64URL/JSON JOSE header"}

        if not isinstance(header, dict):
            return {"is_valid": False, "error": "JOSE header must be a JSON object"}

        alg = str(header.get("alg", "")).strip()
        if not alg or alg.lower() == "none":
            return {"is_valid": False, "error": "Insecure algorithm 'none' or missing alg rejected"}

        env_mode = os.getenv("APP_ENV", os.getenv("ENVIRONMENT", "development")).strip().lower()
        is_prod = env_mode in ("prod", "production")

        if len(parts) == 3:
            if alg not in cls._ALLOWED_JWS_ALGS:
                return {"is_valid": False, "error": f"Unsupported JWS algorithm '{alg}'"}
            try:
                payload_bytes = cls._b64url_decode(parts[1])
                payload = json.loads(payload_bytes.decode("utf-8"))
                sig_bytes = cls._b64url_decode(parts[2])
            except Exception:
                return {"is_valid": False, "error": "Malformed JWS payload or Base64URL signature"}

            if not isinstance(payload, dict):
                return {"is_valid": False, "error": "JWS payload must be JSON object"}
            if len(sig_bytes) < 16:
                return {"is_valid": False, "error": "Signature segment too short to be cryptographically valid"}

            now_ts = time.time()
            exp = payload.get("exp")
            if isinstance(exp, bool) or not isinstance(exp, (int, float)) or not math.isfinite(exp):
                return {"is_valid": False, "error": "ABDM HCX token must include a valid numeric 'exp' claim"}
            if exp <= now_ts:
                return {"is_valid": False, "error": "ABDM HCX token has expired"}

            jti = payload.get("jti")
            if is_prod and (not jti or not str(jti).strip()):
                return {"is_valid": False, "error": "ABDM HCX token must include a non-empty 'jti' claim in production"}

            # Verify cryptographic signature BEFORE recording jti to prevent unauthenticated replay-guard poisoning
            crypto_verified = False
            if alg == "HS256":
                secret = hmac_secret if hmac_secret is not None else os.getenv("HCX_SHARED_SECRET", "")
                if not secret:
                    return {"is_valid": False, "error": "HCX_SHARED_SECRET is required to verify HS256 envelopes"}
                expected_sig = hmac.new(
                    secret.encode("utf-8"),
                    f"{parts[0]}.{parts[1]}".encode("ascii"),
                    hashlib.sha256,
                ).digest()
                if not hmac.compare_digest(expected_sig, sig_bytes):
                    return {"is_valid": False, "error": "HMAC-SHA256 signature verification failed"}
                crypto_verified = True
            else:
                # Fail closed for RS256/PS256 until real PEM/JWKS signature verification is configured
                return {
                    "is_valid": False,
                    "error": f"Asymmetric JWS algorithm '{alg}' lacks configured PKI public-key verification (fail-closed).",
                }

            if jti and str(jti).strip():
                # Cap replay-guard TTL at 24h so far-future exp values cannot bloat SQLite
                ttl_exp = min(int(exp), int(now_ts) + 86400)
                if not claim_db.register_hcx_jti_once(str(jti).strip(), ttl_exp):
                    return {"is_valid": False, "error": "Replayed ABDM HCX envelope (duplicate jti rejected)"}

            return {
                "is_valid": True,
                "token_type": "JWS",
                "algorithm": alg,
                "encryption": "NONE",
                "crypto_verified": crypto_verified,
                "verified_participant": payload.get("iss") or "NHA-ABDM-GATEWAY",
                "timestamp": datetime.datetime.now().isoformat(),
            }

        # 5-part JWE envelopes require real private-key decryption; fail closed until PKI keys are configured
        if alg not in cls._ALLOWED_JWE_ALGS:
            return {"is_valid": False, "error": f"Unsupported JWE algorithm '{alg}'"}
        enc = str(header.get("enc", "")).strip()
        if enc not in {"A256GCM", "A128GCM"}:
            return {"is_valid": False, "error": "Unsupported or missing JWE content encryption 'enc'"}
        if any(len(p) < 8 for p in parts[1:]):
            return {"is_valid": False, "error": "Incomplete JWE ciphertext / tag segments"}

        return {
            "is_valid": False,
            "token_type": "JWE",
            "algorithm": alg,
            "encryption": enc,
            "crypto_verified": False,
            "error": "JWE private-key decryption is not configured; unverified JWE envelopes are rejected (fail-closed).",
        }


hcx_adapter = HCXProtocolAdapter()
