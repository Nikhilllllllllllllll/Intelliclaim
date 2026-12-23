"""
IntelliClaim - Claims & Preset Router
====================================
Serves preset claims, policy details, IRDAI SLA status, statutory adjudication,
and Module D validations (duplicate claim detection, NMC doctor registry, ROHINI accreditation).
"""

import os
import io
import json
import re
import math
import time
import uuid
import tempfile
import datetime
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Body, Request, Response, UploadFile, File, Form
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from PIL import Image

# Enforce 40 MP decompression bomb guard globally before any Image.open/verify call
if Image.MAX_IMAGE_PIXELS is None or Image.MAX_IMAGE_PIXELS > 40_000_000:
    Image.MAX_IMAGE_PIXELS = 40_000_000


def _sanitize_download_name(value: Any, default: str = "CLAIM") -> str:
    """Strips slashes, quotes, control chars & path traversal from PDF download filenames."""
    raw = str(value or default).strip()
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "_", raw)
    return cleaned.strip("_") or default


from backend.app.core.security import (
    get_current_user,
    require_roles,
    read_upload_bounded,
    get_client_ip,
    check_identity_rate_limit,
    record_identity_failure,
    clear_identity_failures,
)
from backend.app.api.v1.forensics import forensic_engine, pil_to_base64
from backend.app.api.v1.hcx import _enforce_hospital_claim_access
from backend.app.services.ocr.pdf_processor import pdf_processor
from backend.app.services.ocr.table_extractor import table_extractor
from backend.app.services.adjudication.statutory_rules import statutory_adjudication_engine
from backend.app.services.adjudication.multi_policy_engine import multi_policy_engine
from backend.app.services.adjudication.module_d_validators import (
    deduplication_engine, nmc_validator, rohini_validator
)
from backend.app.services.adjudication.settlement_letter_generator import settlement_letter_generator
from backend.app.services.hcx.claim_db import (
    claim_db,
    ClaimStateConflictError,
    ClaimValidationError,
)
from backend.app.services.hcx.claim_queue import cache_workflow_record

router = APIRouter()

SAMPLE_BILLS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tests", "sample_bills"))
CLAIM_DOCS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "data", "claim_docs"))
BILLS_DOCS_DIR = os.path.abspath(os.path.join(CLAIM_DOCS_DIR, "bills"))


class DispatchCustomVoucherRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    workflow_id: Optional[str] = Field(default=None, max_length=120)
    approved_amount: Optional[float] = None
    claim_data: Dict[str, Any] = Field(default_factory=dict)
    adjudication_data: Dict[str, Any] = Field(default_factory=dict)


class MultiPolicyInputItem(BaseModel):
    model_config = ConfigDict(extra="allow")

    policy_number: str = Field(default="POL-CUSTOM", max_length=120)
    insurer_name: str = Field(default="Insurer", max_length=120)
    policy_type: str = Field(default="HEALTH_INDEMNITY", max_length=64)
    sum_insured: float = Field(default=500000.0, ge=0.0, le=1_000_000_000.0)
    daily_cash_benefit: float = Field(default=0.0, ge=0.0, le=1_000_000.0)

    @field_validator("sum_insured", "daily_cash_benefit")
    @classmethod
    def _validate_finite(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Policy financial amounts must be finite.")
        return v


class MultiPolicyEvaluateRequest(BaseModel):
    net_admissible_medical_bill: float = Field(default=0.0, ge=0.0, le=100_000_000.0)
    applied_policies: List[MultiPolicyInputItem] = Field(default_factory=list, max_length=20)
    event_type: str = Field(default="DISEASE", max_length=64)
    pa_injury_outcome: str = Field(default="HOSPITALIZATION_ONLY", max_length=64)
    already_settled_indemnity_amount: float = Field(default=0.0, ge=0.0, le=100_000_000.0)

    @field_validator("net_admissible_medical_bill", "already_settled_indemnity_amount")
    @classmethod
    def _validate_finite(cls, v: float) -> float:
        if not math.isfinite(v):
            raise ValueError("Financial evaluation fields must be finite.")
        return v


_PROCESS_START_MONOTONIC = time.monotonic()


def _compute_dynamic_sla(preset_id: str) -> Dict[str, Any]:
    """
    Computes bounded demo SLA remaining minutes according to IRDAI 2024 1-Hour Mandate (60 min max)
    using smooth monotonic drift clamped safely to non-zero tier floors.
    """
    elapsed_demo = int((time.monotonic() - _PROCESS_START_MONOTONIC) // 60)
    if "genuine" in preset_id:
        remaining = max(35, 45 - min(elapsed_demo, 10))
        status = "NORMAL_GREEN"
    elif "tampered" in preset_id:
        remaining = max(16, 22 - min(elapsed_demo, 6))
        status = "WARNING_AMBER"
    else:
        remaining = max(5, 9 - min(elapsed_demo, 4))
        status = "CRITICAL_RED"

    return {
        "sla_remaining_minutes": remaining,
        "sla_status": status,
        "mandate_total_minutes": 60,
        "elapsed_minutes": 60 - remaining
    }


PRESETS_DATA = [
    {
        "id": "apollo_genuine",
        "title": "Apollo Hospitals - Genuine Claim (₹50,000)",
        "badge": "GENUINE_BENCHMARK",
        "patient_name": "Amit Kumar",
        "patient_age": 42,
        "patient_gender": "Male",
        "masked_aadhaar": "XXXX-XXXX-8921",
        "masked_phone": "+91 XXXXX 98214",
        "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
        "rohini_code": "8900012345678",
        "policy_number": "STAR-HLT-9821482",
        "policy_name": "Star Health Comprehensive Gold",
        "policy_vintage_years": 4.2,
        "section_45_active": True,
        "sum_insured": 500000.0,
        "claimed_amount": 50000.0,
        "admission_date": "12-Nov-2026",
        "discharge_date": "14-Nov-2026",
        "treating_doctor": "Dr. S. K. Narayanan (NMC: 48921-TN)",
        "sla_remaining_minutes": 42,
        "sla_status": "NORMAL_GREEN",
        "description": "Authentic scanned bill. Uniform compression across all lines. 100% genuine Apollo billing export."
    },
    {
        "id": "apollo_tampered",
        "title": "Apollo Hospitals - Spliced Tampered Claim (₹95,000)",
        "badge": "DIGITAL_FORGERY",
        "patient_name": "Amit Kumar",
        "patient_age": 42,
        "patient_gender": "Male",
        "masked_aadhaar": "XXXX-XXXX-8921",
        "masked_phone": "+91 XXXXX 98214",
        "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
        "rohini_code": "8900012345678",
        "policy_number": "STAR-HLT-9821482",
        "policy_name": "Star Health Comprehensive Gold",
        "policy_vintage_years": 4.2,
        "section_45_active": True,
        "sum_insured": 500000.0,
        "claimed_amount": 95000.0,
        "admission_date": "12-Nov-2026",
        "discharge_date": "14-Nov-2026",
        "treating_doctor": "Dr. S. K. Narayanan (NMC: 48921-TN)",
        "sla_remaining_minutes": 18,
        "sla_status": "WARNING_AMBER",
        "description": "Digitally modified bill. Spliced Total Amount (₹95,000) and Room Rent (₹48,000) in Adobe Photoshop 2024."
    },
    {
        "id": "apollo_flattened",
        "title": "Apollo Hospitals - Adversarial Flattened Bill (WhatsApp Q=68)",
        "badge": "EVASION_ATTACK",
        "patient_name": "Amit Kumar",
        "patient_age": 42,
        "patient_gender": "Male",
        "masked_aadhaar": "XXXX-XXXX-8921",
        "masked_phone": "+91 XXXXX 98214",
        "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
        "rohini_code": "8900012345678",
        "policy_number": "STAR-HLT-9821482",
        "policy_name": "Star Health Comprehensive Gold",
        "policy_vintage_years": 4.2,
        "section_45_active": True,
        "sum_insured": 500000.0,
        "claimed_amount": 95000.0,
        "admission_date": "12-Nov-2026",
        "discharge_date": "14-Nov-2026",
        "treating_doctor": "Dr. S. K. Narayanan (NMC: 48921-TN)",
        "sla_remaining_minutes": 8,
        "sla_status": "CRITICAL_RED",
        "description": "Spliced bill re-compressed via WhatsApp/Screenshot with EXIF stripped to evade basic ELA. Caught by Sensor Noise Shield."
    }
]


@router.get("/presets")
async def get_presets(current_user: Dict[str, Any] = Depends(get_current_user)) -> List[Dict[str, Any]]:
    """Return all available preset claims with dynamic SLA calculation."""
    results = []
    for p in PRESETS_DATA:
        p_copy = dict(p)
        sla_info = _compute_dynamic_sla(p["id"])
        p_copy.update(sla_info)
        results.append(p_copy)
    return results


@router.get("/preset/{preset_id}")
async def get_preset_details(preset_id: str, current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """Return specific preset details with dynamic SLA status."""
    for p in PRESETS_DATA:
        if p["id"] == preset_id:
            p_copy = dict(p)
            sla_info = _compute_dynamic_sla(preset_id)
            p_copy.update(sla_info)
            return p_copy
    raise HTTPException(status_code=404, detail="Preset claim not found")


@router.get("/preset-image/{preset_id}")
async def get_preset_image(preset_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Serve the raw original image for a preset."""
    file_map = {
        "apollo_genuine": "apollo_bill_genuine.jpg",
        "apollo_tampered": "apollo_bill_tampered.jpg",
        "apollo_flattened": "apollo_bill_flattened.jpg"
    }
    if preset_id not in file_map:
        raise HTTPException(status_code=404, detail="Invalid preset id")

    filepath = os.path.join(SAMPLE_BILLS_DIR, file_map[preset_id])
    if not os.path.exists(filepath):
        from tests.generate_test_bills import generate_bills
        from tests.test_multi_modal_forensics import create_flattened_tampered_bill
        generate_bills(SAMPLE_BILLS_DIR)
        create_flattened_tampered_bill(
            os.path.join(SAMPLE_BILLS_DIR, "apollo_bill_tampered.jpg"),
            os.path.join(SAMPLE_BILLS_DIR, "apollo_bill_flattened.jpg")
        )

    return FileResponse(filepath, media_type="image/jpeg")


@router.get("/preset/{preset_id}/line-items")
async def get_preset_line_items(preset_id: str, current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """
    Extracts itemized billing rows, categories, and arithmetic reconciliation
    for a preset claim invoice.
    """
    file_map = {
        "apollo_genuine": "apollo_bill_genuine.jpg",
        "apollo_tampered": "apollo_bill_tampered.jpg",
        "apollo_flattened": "apollo_bill_flattened.jpg"
    }
    if preset_id not in file_map:
        raise HTTPException(status_code=404, detail="Invalid preset id")

    filepath = os.path.join(SAMPLE_BILLS_DIR, file_map[preset_id])
    if not os.path.exists(filepath):
        from tests.generate_test_bills import generate_bills
        from tests.test_multi_modal_forensics import create_flattened_tampered_bill
        generate_bills(SAMPLE_BILLS_DIR)
        create_flattened_tampered_bill(
            os.path.join(SAMPLE_BILLS_DIR, "apollo_bill_tampered.jpg"),
            os.path.join(SAMPLE_BILLS_DIR, "apollo_bill_flattened.jpg")
        )

    res = table_extractor.extract_table(filepath, allow_preset_override=True)
    return res


@router.get("/preset/{preset_id}/adjudication")
async def get_preset_adjudication(preset_id: str, current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """
    Computes statutory 1% room rent proportional deductions, CGHS tariff benchmarking,
    day-count cross validation, and net admissible claim voucher for a preset claim.
    """
    claim = await get_preset_details(preset_id, current_user=current_user)
    line_items_res = await get_preset_line_items(preset_id, current_user=current_user)

    res = statutory_adjudication_engine.adjudicate_claim(claim, line_items_res["line_items"])
    return res


@router.get("/preset/{preset_id}/validation")
async def get_preset_validation(preset_id: str, current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """
    Module D: Cross-claim duplicate detection, NMC doctor registry verification,
    and ROHINI hospital network accreditation check.
    """
    claim = await get_preset_details(preset_id, current_user=current_user)

    duplicate_check = deduplication_engine.check_duplicate(claim, record_submission=False)
    nmc_check = nmc_validator.validate(claim.get("treating_doctor", ""))
    rohini_check = rohini_validator.validate(claim.get("rohini_code", ""))

    all_clear = (
        not duplicate_check["is_duplicate"] and
        nmc_check.get("is_active", False) and
        rohini_check.get("is_network_hospital", False)
    )

    return {
        "status": "success",
        "claim_id": preset_id,
        "is_all_clear": all_clear,
        "duplicate_detection": duplicate_check,
        "nmc_doctor_validation": nmc_check,
        "rohini_hospital_validation": rohini_check,
        "timestamp": datetime.datetime.now().isoformat()
    }


@router.post("/preset/{preset_id}/dispatch-voucher")
async def dispatch_cashless_voucher(
    preset_id: str,
    payload: Optional[Dict[str, Any]] = Body(None),
    current_user: Dict[str, Any] = Depends(require_roles("officer")),
) -> Dict[str, Any]:
    """
    Issues a verified cashless authorization voucher for a preset claim (Officer only).
    """
    claim = await get_preset_details(preset_id, current_user=current_user)
    adjudication = await get_preset_adjudication(preset_id, current_user=current_user)

    net_admissible = adjudication["financial_summary"]["net_admissible_amount"]
    if adjudication.get("hard_rejection_reasons") or net_admissible <= 0:
        raise HTTPException(status_code=400, detail="Cannot dispatch voucher for rejected or ₹0 admissible claim.")

    voucher_id = f"ICL-AUTH-{preset_id.upper()[:8]}-{int(time.time())}"

    return {
        "status": "DISPATCHED",
        "voucher_id": voucher_id,
        "policy_number": claim["policy_number"],
        "patient_name": claim["patient_name"],
        "hospital_name": claim["hospital_name"],
        "rohini_code": claim["rohini_code"],
        "net_admissible_amount": net_admissible,
        "total_claimed_amount": claim["claimed_amount"],
        "total_statutory_deductions": adjudication["financial_summary"]["total_deductions"],
        "network_gateway": "ABDM / HCX (Health Claims Exchange Protocol v1.2)",
        "dispatched_at": datetime.datetime.now().strftime("%d-%b-%Y %H:%M:%S IST"),
        "advisory": f"Cashless Pre-Authorization Voucher {voucher_id} for ₹{net_admissible:,.2f} successfully transmitted to {claim['hospital_name']}."
    }


@router.post("/dispatch-custom-voucher")
async def dispatch_custom_voucher(
    req: DispatchCustomVoucherRequest,
    request: Request,
    current_user: Dict[str, Any] = Depends(require_roles("officer")),
) -> Dict[str, Any]:
    """
    Dispatches a verified pre-authorization voucher for a saved HCX claim inside an atomic
    SQLite BEGIN IMMEDIATE transaction. Unpersisted / unknown workflow_ids are rejected.
    """
    claim_data = req.claim_data or {}
    workflow_id = str(req.workflow_id or claim_data.get("workflow_id") or "").strip()
    if not workflow_id:
        raise HTTPException(
            status_code=400,
            detail="A saved workflow_id is required to dispatch a cashless voucher.",
        )

    db_existing = claim_db.get_claim(workflow_id)
    if not db_existing:
        raise HTTPException(
            status_code=400,
            detail=f"Saved workflow_id '{workflow_id}' not found in SQLite; cannot dispatch an unpersisted cashless voucher.",
        )

    allowed_from = ("UNDER_REVIEW", "ADJUDICATED_WITH_CUTS", "HOSPITAL_REPLIED", "COMPLETED")
    blocked_decisions = ("REJECTED", "AUTO_REJECTED", "ESCALATED", "SIU_CONFIRMED", "INELIGIBLE", "HOLD_")

    def _validate_voucher_dispatch(auth: Dict[str, Any]) -> None:
        a_dec = str(auth.get("pipeline_decision", "")).upper()
        a_fsum = auth.get("forensic_summary") or {}
        a_siu = str(auth.get("siu_verdict") or "").upper()
        if any(a_dec.startswith(p) for p in blocked_decisions):
            raise ClaimValidationError(f"Cannot dispatch voucher for blocked decision '{a_dec}'.")
        if a_fsum.get("tamper_detected") and a_siu != "CLEARED_FALSE_ALARM":
            raise ClaimValidationError("Tamper-flagged claims require SIU CLEAR_TO_OFFICER sign-off before voucher dispatch.")
        a_net = float(auth.get("net_admissible_amount") or 0.0)
        a_rejects = (auth.get("statutory_adjudication") or {}).get("hard_rejection_reasons") or []
        if a_rejects or not math.isfinite(a_net) or a_net <= 0:
            raise ClaimValidationError("Cannot approve a rejected or ₹0 net admissible claim.")

    cur_status = str(db_existing.get("status", "")).upper()
    if cur_status not in allowed_from:
        raise HTTPException(
            status_code=409 if cur_status == "APPROVED" else 400,
            detail=f"Cannot dispatch voucher while claim status is '{cur_status}'.",
        )
    try:
        _validate_voucher_dispatch(db_existing)
    except ClaimValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    voucher_id = f"ICL-AUTH-CUST-{uuid.uuid4().hex[:10].upper()}"
    actor = f"{current_user.get('name', current_user.get('sub'))} ({current_user.get('role')})"
    pre_net = float(db_existing.get("net_admissible_amount") or 0.0)

    try:
        updated = claim_db.transition_claim_status(
            workflow_id=workflow_id,
            new_status="APPROVED",
            pipeline_decision="__AUTO_FROM_DEDUCTIONS__",
            actor=actor,
            notes=f"Dispatched voucher {voucher_id} for Rs. {pre_net:,.2f}",
            voucher_id=voucher_id,
            audit_stage="OFFICER_APPROVED",
            allowed_from_statuses=allowed_from,
            expected_from_status=cur_status,
            validator=_validate_voucher_dispatch,
        )
    except ClaimStateConflictError as ce:
        raise HTTPException(status_code=409, detail=str(ce))
    except ClaimValidationError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    if not updated:
        raise HTTPException(status_code=404, detail=f"Workflow '{workflow_id}' not found.")

    cache_workflow_record(workflow_id, updated)
    net_admissible = float(updated.get("net_admissible_amount") or 0.0)
    deductions = float(updated.get("total_deductions") or 0.0)
    policy_no = updated.get("policy_number") or "CUSTOM-CLAIM"
    patient_name = updated.get("patient_name") or "Claimant"
    hospital_name = updated.get("hospital_name") or "Hospital Desk"
    rohini_code = updated.get("rohini_code") or ""
    claimed_amt = float(updated.get("claimed_amount") or updated.get("billed_amount") or net_admissible)

    claim_db.log_system_event(
        event_type="OFFICER_VOUCHER_DISPATCHED",
        actor_id=current_user.get("uid"),
        actor_email=current_user.get("email"),
        actor_role=current_user.get("role"),
        target_id=workflow_id,
        ip_address=get_client_ip(request),
        details=f"Dispatched voucher {voucher_id} (net=Rs.{net_admissible:,.2f}).",
    )

    return {
        "status": "DISPATCHED",
        "voucher_id": voucher_id,
        "workflow_id": workflow_id,
        "policy_number": policy_no,
        "patient_name": patient_name,
        "hospital_name": hospital_name,
        "rohini_code": rohini_code,
        "net_admissible_amount": net_admissible,
        "total_claimed_amount": claimed_amt,
        "total_statutory_deductions": deductions,
        "network_gateway": "ABDM / HCX (Health Claims Exchange Protocol v1.2)",
        "dispatched_at": datetime.datetime.now().strftime("%d-%b-%Y %H:%M:%S IST"),
        "advisory": f"Pre-Authorization Voucher {voucher_id} for ₹{net_admissible:,.2f} registered and transmitted via ABDM / HCX.",
    }


@router.get("/preset/{preset_id}/settlement-letter")
async def download_settlement_letter_pdf(
    preset_id: str,
    request: Request,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Generates and streams an official, print-ready 1-page A4 settlement letter PDF.
    """
    claim = await get_preset_details(preset_id, current_user=current_user)
    adjudication = await get_preset_adjudication(preset_id, current_user=current_user)
    voucher_id = f"ICL-AUTH-{preset_id.upper()[:8]}-{int(time.time())}"

    pdf_bytes = settlement_letter_generator.generate_pdf(claim, adjudication, voucher_id=voucher_id)
    claim_db.log_system_event(
        event_type="PHI_SETTLEMENT_PDF_EXPORT",
        actor_id=current_user.get("uid"),
        actor_email=current_user.get("email"),
        actor_role=current_user.get("role"),
        target_id=preset_id,
        ip_address=get_client_ip(request),
        details=f"Downloaded preset settlement letter PDF ({len(pdf_bytes)} bytes).",
    )
    filename = f"Settlement_Authorization_{_sanitize_download_name(claim.get('policy_number'), 'POLICY')}_{_sanitize_download_name(preset_id, 'preset')}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


@router.post("/generate-settlement-letter")
async def generate_custom_settlement_letter(
    request: Request,
    payload: Dict[str, Any] = Body(...),
    current_user: Dict[str, Any] = Depends(require_roles("officer", "hospital", "admin")),
):
    """
    Generates an official settlement letter PDF.
    - When `workflow_id` is supplied: hydrates authoritative claim, adjudication, status & voucher_id from SQLite.
    - Hospital callers MUST supply `workflow_id`, own the ROHINI facility, and the claim MUST be APPROVED with a server voucher.
    - Only Officers may generate ad-hoc preview PDFs when `workflow_id` is omitted.
    """
    role = str(current_user.get("role", "")).lower()
    client_claim = payload.get("claim_data") or {}
    workflow_id = str(payload.get("workflow_id") or client_claim.get("workflow_id") or "").strip()

    if workflow_id:
        db_rec = claim_db.get_claim(workflow_id)
        if not db_rec:
            raise HTTPException(status_code=404, detail=f"Claim workflow '{workflow_id}' not found.")
        _enforce_hospital_claim_access(current_user, db_rec)

        db_status = str(db_rec.get("status") or "").upper()
        db_voucher = str(db_rec.get("voucher_id") or "").strip() or None
        if role == "hospital" and (db_status != "APPROVED" or not db_voucher):
            raise HTTPException(
                status_code=403,
                detail="Settlement authorization PDF is only available to hospitals after final claim approval and voucher issuance.",
            )

        claim_data = {
            **(db_rec.get("claim_data") or {}),
            "workflow_id": db_rec["workflow_id"],
            "patient_name": db_rec.get("patient_name"),
            "policy_number": db_rec.get("policy_number"),
            "hospital_name": db_rec.get("hospital_name"),
            "rohini_code": db_rec.get("rohini_code"),
            "treating_doctor": db_rec.get("treating_doctor") or (db_rec.get("claim_data") or {}).get("treating_doctor"),
            "diagnosis": db_rec.get("diagnosis_title") or db_rec.get("diagnosis") or (db_rec.get("claim_data") or {}).get("diagnosis"),
            "claimed_amount": db_rec.get("claimed_amount") or db_rec.get("billed_amount") or 0.0,
            "billed_amount": db_rec.get("billed_amount") or db_rec.get("claimed_amount") or 0.0,
            "net_admissible_amount": db_rec.get("net_admissible_amount") or 0.0,
            "total_deductions": db_rec.get("total_deductions") or 0.0,
            "policy_vintage_years": db_rec.get("policy_vintage_years") or (db_rec.get("claim_data") or {}).get("policy_vintage_years"),
            "status": db_status,
            "pipeline_decision": db_rec.get("pipeline_decision"),
            "voucher_id": db_voucher,
        }
        raw_adj = db_rec.get("statutory_adjudication")
        if isinstance(raw_adj, dict):
            adjudication_data = dict(raw_adj)
        else:
            adjudication_data = {
                "financial_summary": {
                    "total_billed_amount": float(claim_data["claimed_amount"] or 0.0),
                    "total_deductions": float(claim_data["total_deductions"] or 0.0),
                    "net_admissible_amount": float(claim_data["net_admissible_amount"] or 0.0),
                },
                "hard_rejection_reasons": [],
            }
        if db_status != "APPROVED":
            reasons = list(adjudication_data.get("hard_rejection_reasons") or [])
            status_marker = f"WORKFLOW_STATUS_{db_status}"
            if not reasons:
                reasons.append(status_marker)
            adjudication_data["hard_rejection_reasons"] = reasons
            voucher_id = f"NOT-APPROVED-{db_status}"
        else:
            voucher_id = db_voucher
    else:
        if role != "officer":
            raise HTTPException(
                status_code=403 if role == "hospital" else 400,
                detail="A saved workflow_id is required to generate a settlement authorization PDF.",
            )
        claim_data = client_claim
        adjudication_data = payload.get("adjudication_data")
        voucher_id = payload.get("voucher_id")

    pdf_bytes = settlement_letter_generator.generate_pdf(claim_data, adjudication_data, voucher_id=voucher_id)
    claim_db.log_system_event(
        event_type="PHI_SETTLEMENT_PDF_EXPORT",
        actor_id=current_user.get("uid"),
        actor_email=current_user.get("email"),
        actor_role=current_user.get("role"),
        target_id=workflow_id or str(claim_data.get("policy_number") or "AD_HOC"),
        ip_address=get_client_ip(request),
        details=f"Generated settlement PDF ({len(pdf_bytes)} bytes).",
    )
    filename = f"Settlement_Authorization_{_sanitize_download_name(claim_data.get('policy_number'), 'CLAIM')}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        }
    )


@router.post("/evaluate-multi-policy")
async def evaluate_multi_policy_claims(
    payload: MultiPolicyEvaluateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Evaluates compensation per policy when one person holds 1 to 10+ policies
    across Health Indemnity, Term Life, Personal Accident, and Critical Illness.
    """
    return multi_policy_engine.evaluate_multi_policy_payout(
        net_admissible_medical_bill=payload.net_admissible_medical_bill,
        applied_policies=[p.model_dump() for p in payload.applied_policies],
        event_type=payload.event_type.strip().upper() or "DISEASE",
        pa_injury_outcome=payload.pa_injury_outcome.strip().upper() or "HOSPITALIZATION_ONLY",
        already_settled_indemnity_amount=payload.already_settled_indemnity_amount,
    )


@router.post("/analyze-upload")
async def analyze_uploaded_claim_document(
    file: UploadFile = File(...),
    signed_insurance_doc: Optional[UploadFile] = File(None),
    sum_insured: Optional[float] = Form(None),
    policy_type: str = Form("HEALTH_INDEMNITY"),
    room_tier: Optional[str] = Form(None),
    diagnosis: Optional[str] = Form(None),
    policy_vintage_years: Optional[float] = Form(None),
    patient_age: Optional[int] = Form(None),
    patient_name: Optional[str] = Form(None),
    policy_number: Optional[str] = Form(None),
    additional_policies_json: Optional[str] = Form(None),
    treating_doctor: Optional[str] = Form(None),
    admission_date: Optional[str] = Form(None),
    discharge_date: Optional[str] = Form(None),
    persist_to_inbox: bool = Form(False),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Unified Upload Pipeline:
    Runs 4-layer pixel forensics + local offline RapidOCR / PyMuPDF table extraction
    + Statutory adjudication + Module D registry checks on ANY uploaded JPG/PNG/PDF claim file.
    When persist_to_inbox=True, requires a valid Signed Insurance Document AND matching patient identity.
    """
    signed_doc_bytes: Optional[bytes] = None
    signed_doc_filename: Optional[str] = None
    signed_doc_mime: Optional[str] = None
    signed_doc_ext: str = ""

    role_l = str(current_user.get("role", "")).lower()
    if persist_to_inbox and role_l not in ("hospital", "officer"):
        raise HTTPException(
            status_code=403,
            detail=f"Role '{role_l}' is not permitted to persist new claims into the adjudication inbox.",
        )

    if sum_insured is not None and (not math.isfinite(sum_insured) or sum_insured < 0 or sum_insured > 1_000_000_000):
        raise HTTPException(status_code=400, detail="sum_insured must be a finite non-negative amount up to 100 Cr.")
    if policy_vintage_years is not None and (not math.isfinite(policy_vintage_years) or policy_vintage_years < 0 or policy_vintage_years > 100):
        raise HTTPException(status_code=400, detail="policy_vintage_years must be between 0 and 100.")
    if patient_age is not None and (patient_age < 0 or patient_age > 130):
        raise HTTPException(status_code=400, detail="patient_age must be between 0 and 130.")

    signed_doc_bytes: Optional[bytes] = None
    signed_doc_filename: Optional[str] = None
    signed_doc_mime: Optional[str] = None
    signed_doc_ext: str = ""

    if persist_to_inbox:
        if signed_insurance_doc is None or not (signed_insurance_doc.filename or "").strip():
            raise HTTPException(
                status_code=400,
                detail="Claim rejected at entry: Signed Insurance Claim Document is mandatory. This claim was not entered or stored anywhere in the system.",
            )
        signed_doc_bytes = await read_upload_bounded(signed_insurance_doc)
        if not signed_doc_bytes:
            raise HTTPException(
                status_code=400,
                detail="Claim rejected at entry: Signed Insurance Claim Document file is empty.",
            )
        raw_signed_name = os.path.basename(signed_insurance_doc.filename.strip())
        signed_doc_filename = re.sub(r"[^A-Za-z0-9._-]", "_", raw_signed_name).strip("._") or "signed_doc"
        s_low = signed_doc_filename.lower()
        if s_low.endswith(".pdf"):
            if not signed_doc_bytes.startswith(b"%PDF"):
                raise HTTPException(status_code=400, detail="Signed Insurance Claim Document must be a valid PDF or image.")
            signed_doc_mime = "application/pdf"
            signed_doc_ext = ".pdf"
        else:
            s_ext = os.path.splitext(s_low)[1]
            if s_ext not in (".jpg", ".jpeg", ".png", ".webp"):
                raise HTTPException(status_code=400, detail="Signed Insurance Claim Document must be PDF, JPG, PNG, or WEBP.")
            try:
                with Image.open(io.BytesIO(signed_doc_bytes)) as s_probe:
                    s_probe.verify()
            except Image.DecompressionBombError:
                raise HTTPException(status_code=400, detail="Signed Insurance Claim Document dimensions exceed safe processing cap (40 MP).")
            except Exception:
                raise HTTPException(status_code=400, detail="Signed Insurance Claim Document image is corrupt or unreadable.")
            signed_doc_mime = "image/png" if s_ext == ".png" else ("image/webp" if s_ext == ".webp" else "image/jpeg")
            signed_doc_ext = s_ext

    contents = await read_upload_bounded(file)
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    filename = os.path.basename(file.filename or "uploaded_bill.jpg")
    filename_lower = filename.lower()
    extracted_diag_hint = None
    bill_ext = ".pdf" if filename_lower.endswith(".pdf") else os.path.splitext(filename_lower)[1]

    if filename_lower.endswith(".pdf"):
        if not contents.startswith(b"%PDF"):
            raise HTTPException(status_code=400, detail="Invalid PDF header signature.")
        try:
            pdf_res = await run_in_threadpool(pdf_processor.process_pdf, contents)
        except ValueError as ve:
            raise HTTPException(status_code=400, detail=str(ve))
        primary_idx = max(0, pdf_res["primary_bill_page"] - 1)
        primary_page = pdf_res["pages"][primary_idx] if pdf_res["pages"] else None
        if not primary_page:
            raise HTTPException(status_code=400, detail="Empty or unreadable PDF document.")

        forensic_result = {
            "status": "success",
            "filename": filename,
            "is_pdf": True,
            "total_pages": pdf_res["total_pages"],
            "primary_bill_page": pdf_res["primary_bill_page"],
            "discharge_summary_found": pdf_res["discharge_summary_found"],
            "tamper_detected": pdf_res["any_tampering_detected"],
            "overall_fraud_risk": pdf_res["overall_fraud_risk"],
            "composite_confidence": pdf_res["worst_confidence"],
            "flagged_reasons": primary_page["flagged_reasons"],
            "ela_metrics": primary_page["ela_metrics"],
            "noise_metrics": primary_page["noise_metrics"],
            "metadata_metrics": primary_page["metadata_metrics"],
            "visual_evidence": {
                "annotated_image": pil_to_base64(primary_page["visual_evidence"]["annotated_image"]),
                "ela_heatmap": pil_to_base64(primary_page["visual_evidence"]["ela_heatmap"]),
                "noise_heatmap": pil_to_base64(primary_page["visual_evidence"]["noise_heatmap"]),
            },
            "multi_page_dossier": [
                {
                    "page_number": p["page_number"],
                    "section_type": p["section_type"],
                    "tamper_detected": p["tamper_detected"],
                    "overall_fraud_risk": p["overall_fraud_risk"],
                    "composite_confidence": p["composite_confidence"],
                    "annotated_thumbnail": pil_to_base64(p["visual_evidence"]["annotated_image"]),
                }
                for p in pdf_res["pages"]
            ],
        }
        line_items_data = await run_in_threadpool(table_extractor.extract_from_pdf_text, pdf_res["pages"], filename)
        if pdf_res.get("discharge_summary_text"):
            extracted_diag_hint = pdf_res["discharge_summary_text"][:400]
    else:
        ext = os.path.splitext(filename_lower)[1] if filename_lower else ""
        if ext not in [".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"]:
            raise HTTPException(status_code=400, detail=f"Unsupported file format '{ext or 'unknown'}'. Upload JPG, PNG, PDF, WEBP, BMP, or TIFF.")

        try:
            with Image.open(io.BytesIO(contents)) as probe:
                probe.verify()
        except Image.DecompressionBombError:
            raise HTTPException(status_code=400, detail="Image pixel dimensions exceed safe processing cap (40 MP).")
        except Exception:
            raise HTTPException(status_code=400, detail="Corrupt or unsupported image file uploaded.")

        # Run forensics & OCR directly in memory off the main event loop (no temp patient bill left on disk)
        res = await run_in_threadpool(forensic_engine.analyze, contents)
        line_items_data = await run_in_threadpool(table_extractor.extract_from_image_ocr, contents, filename)

        forensic_result = {
            "status": "success",
            "filename": filename,
            "is_pdf": False,
            "total_pages": 1,
            "tamper_detected": res["tamper_detected"],
            "overall_fraud_risk": res["overall_fraud_risk"],
            "composite_confidence": res["composite_confidence"],
            "flagged_reasons": res["flagged_reasons"],
            "ela_metrics": res["ela_metrics"],
            "noise_metrics": res["noise_metrics"],
            "metadata_metrics": res["metadata_metrics"],
            "visual_evidence": {
                "annotated_image": pil_to_base64(res["visual_evidence"]["annotated_image"]),
                "ela_heatmap": pil_to_base64(res["visual_evidence"]["ela_heatmap"]),
                "noise_heatmap": pil_to_base64(res["visual_evidence"]["noise_heatmap"]),
            }
        }

    meta = line_items_data.get("extracted_metadata") or {}
    reconcil = line_items_data.get("reconciliation_summary") or {}
    claimed_amt = float(
        reconcil.get("stated_grand_total")
        or reconcil.get("computed_line_items_sum")
        or 0.0
    )

    policy_no = (policy_number.strip() if policy_number and policy_number.strip() else None) or meta.get("policy_number") or "POL-UPLOAD-2026"
    # Prevent cross-tenant policyholder PII disclosure when hospital users upload arbitrary policy numbers
    db_pol = claim_db.get_policy_with_holder(policy_no) if role_l != "hospital" else None

    resolved_si = float(sum_insured if sum_insured is not None else (db_pol["sum_insured"] if db_pol else 500000.0))
    if policy_vintage_years is not None:
        resolved_vintage: Optional[float] = float(policy_vintage_years)
    elif db_pol:
        resolved_vintage = float(db_pol["policy_vintage_years"])
    else:
        resolved_vintage = None
    resolved_age = int(
        patient_age
        if patient_age is not None
        else (db_pol["patient_age"] if db_pol else 42)
    )
    resolved_tier = room_tier or (db_pol["eligible_room_tier"] if db_pol else None)
    resolved_diag = diagnosis or meta.get("diagnosis") or extracted_diag_hint or "Acute Inpatient Admission"

    if role_l == "hospital":
        user_rohini = str(current_user.get("rohini_code") or "").strip()
        if not user_rohini:
            raise HTTPException(status_code=403, detail="Hospital account is missing a valid ROHINI facility code.")
        extracted_rohini = str(meta.get("rohini_code") or "").strip()
        if persist_to_inbox and extracted_rohini and extracted_rohini != user_rohini:
            raise HTTPException(status_code=403, detail="Hospital accounts cannot persist claims for a foreign ROHINI facility code.")
        rohini_code = user_rohini
    else:
        rohini_code = meta.get("rohini_code") or ""

    db_hosp = claim_db.get_hospital(rohini_code) if rohini_code else None
    treating_doc = (treating_doctor.strip() if treating_doctor and treating_doctor.strip() else None) or meta.get("treating_doctor") or ""
    hospital_name = meta.get("hospital_name") or (db_hosp["name"] if db_hosp else "Uploaded Medical Facility")
    admission_date_val = (admission_date.strip() if admission_date and admission_date.strip() else None) or meta.get("admission_date") or ""
    discharge_date_val = (discharge_date.strip() if discharge_date and discharge_date.strip() else None) or meta.get("discharge_date") or ""

    workflow_id = f"UPL-WF-{uuid.uuid4().hex[:10].upper()}" if persist_to_inbox else None

    claim_data = {
        "id": workflow_id.lower() if workflow_id else "custom_upload",
        "workflow_id": workflow_id,
        "title": f"Uploaded Document ({filename})",
        "patient_name": (patient_name.strip() if patient_name and patient_name.strip() else None) or meta.get("patient_name") or (db_pol["patient_name"] if db_pol else "Uploaded Claimant"),
        "patient_age": resolved_age,
        "patient_gender": db_pol["patient_gender"] if db_pol else "Not provided",
        "masked_aadhaar": db_pol["masked_aadhaar"] if db_pol else "Not provided",
        "masked_phone": db_pol["masked_phone"] if db_pol else "Not provided",
        "hospital_name": hospital_name,
        "rohini_code": rohini_code,
        "policy_number": policy_no,
        "policy_name": db_pol["policy_name"] if db_pol else "Standard Health Insurance Policy",
        "policy_type": policy_type,
        "policy_vintage_years": resolved_vintage,
        "section_45_active": bool(resolved_vintage is not None and resolved_vintage >= 5.0),
        "sum_insured": resolved_si,
        "claimed_amount": claimed_amt,
        "admission_date": admission_date_val,
        "discharge_date": discharge_date_val,
        "diagnosis": resolved_diag,
        "treating_doctor": treating_doc,
        "extraction_mode": line_items_data.get("extraction_mode"),
        "description": f"Uploaded '{filename}' analyzed live by Multi-Modal Forensics + Offline RapidOCR."
    }
    if not persist_to_inbox:
        claim_data["sla_remaining_minutes"] = 60
        claim_data["sla_status"] = "NORMAL_GREEN"
    if resolved_tier:
        claim_data["eligible_room_tier"] = resolved_tier

    additional_policies: list = []
    if additional_policies_json and additional_policies_json.strip():
        try:
            parsed_pols = json.loads(additional_policies_json)
            if isinstance(parsed_pols, list):
                for idx_p, item_p in enumerate(parsed_pols[:10]):
                    if not isinstance(item_p, dict):
                        continue
                    p_num = str(item_p.get("policy_number") or "").strip()
                    if not p_num:
                        continue
                    si_val = float(item_p.get("sum_insured") or 0.0)
                    if not math.isfinite(si_val) or si_val < 0:
                        si_val = 0.0
                    additional_policies.append({
                        "policy_number": p_num,
                        "insurer_name": str(item_p.get("insurer_name") or f"Secondary Insurer #{idx_p + 1}").strip()[:80],
                        "policy_type": str(item_p.get("policy_type") or "HEALTH_INDEMNITY").strip().upper(),
                        "sum_insured": si_val,
                    })
        except Exception:
            raise HTTPException(status_code=400, detail="additional_policies_json must be a valid JSON list of policies.")
    if additional_policies:
        claim_data["additional_policies"] = additional_policies

    adjudication_data = statutory_adjudication_engine.adjudicate_claim(
        claim_data, line_items_data.get("line_items", [])
    )

    # Check patient identity BEFORE persisting or recording any fingerprint!
    from backend.app.services.adjudication.identity_matcher import match_patient_identity

    hospital_actor_key = str(current_user.get("user_id") or current_user.get("uid") or "")
    if role_l == "hospital" and persist_to_inbox:
        check_identity_rate_limit(hospital_actor_key)

    # Do not perform policyholder lookup for hospital non-persisting previews to avoid policy-name enumeration
    internal_pol = claim_db.get_policy_with_holder(policy_no) if (role_l != "hospital" or persist_to_inbox) else None
    identity_check = match_patient_identity(
        submitted_name=(patient_name.strip() if patient_name and patient_name.strip() else None) or (db_pol["patient_name"] if db_pol else None),
        policy_record=internal_pol,
        ocr_name=meta.get("patient_name"),
        public_safe_error=(role_l == "hospital"),
    )
    if persist_to_inbox and identity_check["is_mismatch"]:
        if role_l == "hospital":
            record_identity_failure(hospital_actor_key)
            raise HTTPException(
                status_code=422,
                detail="Claim submission rejected at entry: submitted patient or policy details could not be verified. Nothing was saved.",
            )
        raise HTTPException(
            status_code=422,
            detail=identity_check["reason"],
        )
    if role_l == "hospital" and persist_to_inbox:
        clear_identity_failures(hospital_actor_key)
        identity_check = {
            "status": identity_check["status"],
            "is_mismatch": False,
            "reason": "Submitted patient and policy details accepted for review.",
        }

    # Check duplicates without recording a persistent fingerprint if the bill is tampered
    is_tampered_upload = bool(forensic_result.get("tamper_detected"))
    dup_check = deduplication_engine.check_duplicate(
        claim_data,
        record_submission=(persist_to_inbox and not is_tampered_upload),
    )
    nmc_check = nmc_validator.validate(treating_doc)
    rohini_check = rohini_validator.validate(rohini_code)

    validation_data = {
        "status": "success",
        "claim_id": claim_data["id"],
        "is_all_clear": (
            not dup_check["is_duplicate"]
            and not identity_check["is_mismatch"]
            and nmc_check.get("is_active", False)
            and rohini_check.get("is_network_hospital", False)
        ),
        "identity_match": identity_check,
        "duplicate_detection": dup_check,
        "nmc_doctor_validation": nmc_check,
        "rohini_hospital_validation": rohini_check,
        "timestamp": datetime.datetime.now().isoformat()
    }

    if persist_to_inbox and workflow_id:
        fin = adjudication_data["financial_summary"]
        hard_rej = adjudication_data.get("hard_rejection_reasons", [])
        if is_tampered_upload:
            dec = "ESCALATED_SIU_TAMPERING"
            st = "ESCALATED"
            vid = None
        elif hard_rej or fin["net_admissible_amount"] <= 0:
            dec = "REJECTED_STATUTORY_EXCLUSION"
            st = "REJECTED"
            vid = None
        elif not validation_data["is_all_clear"]:
            dec = "ESCALATED_REGISTRY_ALERT"
            st = "ESCALATED"
            vid = None
        elif role_l == "hospital":
            # Hospital uploads MUST undergo insurer Officer review — never self-approve or emit vouchers
            dec = "PENDING_OFFICER_REVIEW"
            st = "UNDER_REVIEW"
            vid = None
        elif fin["total_deductions"] > 0:
            # Officer uploads enter review queue (never bypass explicit approval)
            dec = "APPROVED_WITH_STATUTORY_CUTS"
            st = "ADJUDICATED_WITH_CUTS"
            vid = None
        else:
            dec = "AUTO_APPROVED_100_PERCENT"
            st = "UNDER_REVIEW"
            vid = None

        signed_doc_storage_name = None
        if signed_doc_bytes is not None:
            os.makedirs(CLAIM_DOCS_DIR, exist_ok=True)
            signed_doc_storage_name = f"{workflow_id}_{uuid.uuid4().hex[:8]}{signed_doc_ext}"
            signed_path = os.path.abspath(os.path.join(CLAIM_DOCS_DIR, signed_doc_storage_name))
            if signed_path.startswith(CLAIM_DOCS_DIR + os.sep):
                with open(signed_path, "wb") as f_doc:
                    f_doc.write(signed_doc_bytes)

        # Persist uploaded hospital bill document so /hcx/claims/{workflow_id}/bill-doc works for newly submitted claims
        if bill_ext in (".pdf", ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"):
            os.makedirs(BILLS_DOCS_DIR, exist_ok=True)
            bill_path = os.path.abspath(os.path.join(BILLS_DOCS_DIR, f"{workflow_id}{bill_ext}"))
            if bill_path.startswith(BILLS_DOCS_DIR + os.sep):
                with open(bill_path, "wb") as f_bill:
                    f_bill.write(contents)

        db_record = {
            "workflow_id": workflow_id,
            "correlation_id": f"CORR-{workflow_id[-8:]}",
            "policy_number": claim_data["policy_number"],
            "patient_name": claim_data["patient_name"],
            "patient_age": claim_data["patient_age"],
            "patient_gender": claim_data["patient_gender"],
            "hospital_name": claim_data["hospital_name"],
            "rohini_code": claim_data["rohini_code"],
            "treating_doctor": claim_data["treating_doctor"],
            "admission_date": claim_data["admission_date"],
            "discharge_date": claim_data["discharge_date"],
            "diagnosis": claim_data["diagnosis"],
            "diagnosis_title": adjudication_data["clinical_correlation"].get("diagnosis_title"),
            "sum_insured": claim_data["sum_insured"],
            "billed_amount": fin["total_billed_amount"],
            "claimed_amount": fin["total_billed_amount"],
            "net_admissible_amount": fin["net_admissible_amount"],
            "total_deductions": fin["total_deductions"],
            "pipeline_decision": dec,
            "voucher_id": vid,
            "status": st,
            "execution_latency_ms": float(line_items_data.get("ocr_latency_ms") or 0.0),
            "signed_doc_filename": signed_doc_filename,
            "signed_doc_storage_name": signed_doc_storage_name,
            "signed_doc_mime": signed_doc_mime,
            "signed_doc_status": "VERIFIED_ATTACHED" if signed_doc_storage_name else "MISSING",
            "identity_match_status": identity_check["status"],
            "identity_match_note": identity_check["reason"],
            "line_items": line_items_data.get("line_items", []),
            "line_items_data": line_items_data,
            "claim_data": claim_data,
            "forensic_summary": {
                "tamper_detected": forensic_result["tamper_detected"],
                "overall_fraud_risk": forensic_result["overall_fraud_risk"],
                "composite_confidence": forensic_result["composite_confidence"],
                "flagged_reasons": forensic_result["flagged_reasons"],
                "ela_metrics": forensic_result["ela_metrics"],
                "noise_metrics": forensic_result["noise_metrics"],
                "metadata_metrics": forensic_result["metadata_metrics"],
            },
            "registries": validation_data,
            "statutory_adjudication": adjudication_data,
            "advisory": "; ".join(forensic_result["flagged_reasons"]) if forensic_result["flagged_reasons"] else "Uploaded packet analyzed live.",
            "processed_at": datetime.datetime.now().isoformat(),
        }
        claim_db.save_claim(db_record)
        cache_workflow_record(workflow_id, db_record)

    return {
        "status": "success",
        "workflow_id": workflow_id,
        "claim_data": claim_data,
        "forensic_result": forensic_result,
        "line_items_data": line_items_data,
        "adjudication_data": adjudication_data,
        "validation_data": validation_data
    }
