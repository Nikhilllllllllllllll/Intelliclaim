"""
IntelliClaim - ABDM HCX Webhook & Exchange API Router
=====================================================
Receives live hospital and TPA claim payloads over the NHA ABDM HCX network.
"""

import os
import io
import re
import copy
import math
import uuid
import datetime
from typing import Dict, Any, Optional, List
from fastapi import APIRouter, Depends, Header, HTTPException, Body, Request, UploadFile, File, Form, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ValidationError
from PIL import Image

from backend.app.core.security import (
    get_current_user,
    require_roles,
    read_upload_bounded,
    is_production_env,
    get_client_ip,
    check_identity_rate_limit,
    record_identity_failure,
    clear_identity_failures,
)
from backend.app.services.hcx.hcx_protocol import hcx_adapter, HCXClaimRequest
from backend.app.services.hcx.claim_queue import (
    claim_queue_dispatcher,
    _CLAIM_WORKFLOW_REGISTRY,
    cache_workflow_record,
)
from backend.app.services.hcx.claim_db import (
    claim_db,
    ClaimStateConflictError,
    ClaimValidationError,
)

if Image.MAX_IMAGE_PIXELS is None or Image.MAX_IMAGE_PIXELS > 40_000_000:
    Image.MAX_IMAGE_PIXELS = 40_000_000

CLAIM_DOCS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "data", "claim_docs"))
REPLIES_DOCS_DIR = os.path.abspath(os.path.join(CLAIM_DOCS_DIR, "replies"))

router = APIRouter()

_HOSPITAL_STRIP_KEYS = {
    "siu_notes",
    "siu_verdict",
    "ela_metrics",
    "noise_metrics",
    "metadata_metrics",
    "visual_evidence",
    "last_action_by",
    "last_action_at",
    "forensic_summary",
    "multi_page_dossier",
    "registries",
    "escalation_reason",
    "escalated_at",
    "escalated_by",
    "siu_cleared_at",
    "voided_voucher_id",
    "identity_match_note",
    "_corrupt_audit_payload",
}
_FORENSIC_LEAK_RE = re.compile(
    r"\b(ela|splice|photoshop|exif|siu|tamper|forgery|whiteout|dqt|clahe|noise|cancelled|ghost)\b",
    re.IGNORECASE,
)


def _sanitize_line_items_for_hospital(items: Any, claim_status: str) -> Any:
    if not isinstance(items, list):
        return items
    is_esc_or_rej = claim_status in ("ESCALATED", "REJECTED")
    cleaned = []
    for item in items:
        if not isinstance(item, dict):
            cleaned.append(item)
            continue
        row = dict(item)
        note = str(row.get("officer_note") or "")
        if note and (is_esc_or_rej or _FORENSIC_LEAK_RE.search(note)):
            row["officer_note"] = "Under insurer review." if claim_status == "ESCALATED" else "Reviewed by insurer."
        cleaned.append(row)
    return cleaned


def _sanitize_claim_for_hospital(claim: Dict[str, Any]) -> Dict[str, Any]:
    """Strips internal SIU, forensic metrics, staff identities, and fraud triggers for hospital callers."""
    sanitized = copy.deepcopy(claim)
    st = str(sanitized.get("status") or "").upper()
    for key in _HOSPITAL_STRIP_KEYS:
        sanitized.pop(key, None)

    if st not in ("QUERIED", "HOSPITAL_REPLIED"):
        sanitized.pop("last_action_notes", None)

    if isinstance(sanitized.get("claim_data"), dict):
        for key in _HOSPITAL_STRIP_KEYS:
            sanitized["claim_data"].pop(key, None)
        sanitized["claim_data"].pop("last_action_notes", None)

    advisory = str(sanitized.get("advisory") or "")
    if st in ("ESCALATED", "REJECTED") or _FORENSIC_LEAK_RE.search(advisory):
        sanitized["advisory"] = (
            "Claim closed following insurer review."
            if st == "REJECTED"
            else "Claim is currently under insurer review."
        )

    for list_key in ("line_items", "normalized_db_line_items"):
        if list_key in sanitized:
            sanitized[list_key] = _sanitize_line_items_for_hospital(sanitized[list_key], st)

    if isinstance(sanitized.get("statutory_adjudication"), dict):
        stat_adj = sanitized["statutory_adjudication"]
        if "line_by_line_analysis" in stat_adj:
            stat_adj["line_by_line_analysis"] = _sanitize_line_items_for_hospital(
                stat_adj["line_by_line_analysis"], st
            )
        if isinstance(stat_adj.get("hard_rejection_reasons"), list):
            stat_adj["hard_rejection_reasons"] = [
                "Claim rejected following review."
                if _FORENSIC_LEAK_RE.search(str(r))
                else r
                for r in stat_adj["hard_rejection_reasons"]
            ]

    return sanitized


def _sanitize_audit_events_for_hospital(events: List[Dict[str, Any]], claim_status: str) -> List[Dict[str, Any]]:
    """Redacts internal staff names and SIU forensic details from claim audit trail for hospital callers."""
    out: List[Dict[str, Any]] = []
    for ev in events:
        stage = str(ev.get("stage") or "").upper()
        if any(tok in stage for tok in ("SIU", "ESCALAT", "TAMPER", "FORGERY")):
            if stage == "SIU_CONFIRMED_FRAUD" or (claim_status == "REJECTED" and "REJECT" in stage):
                out.append({
                    "id": ev.get("id"),
                    "workflow_id": ev.get("workflow_id"),
                    "stage": "CLAIM_REJECTED",
                    "details": "Claim rejected by insurer.",
                    "created_at": ev.get("created_at"),
                })
            continue
        raw_details = str(ev.get("details") or "")
        # Strip leading actor identity prefix like "Meera Nair (officer): "
        clean_details = re.sub(r"^[^:]{1,100}\((?:officer|siu|admin|hospital)\):\s*", "", raw_details, flags=re.IGNORECASE)
        if stage == "OFFICER_LINE_ADJUSTMENT":
            clean_details = "Claim deductions updated by insurer."
        elif _FORENSIC_LEAK_RE.search(clean_details):
            clean_details = "Claim updated by insurer."
        out.append({
            "id": ev.get("id"),
            "workflow_id": ev.get("workflow_id"),
            "stage": ev.get("stage"),
            "details": clean_details,
            "created_at": ev.get("created_at"),
        })
    return out


def _enforce_hospital_claim_access(current_user: Dict[str, Any], record: Dict[str, Any]) -> None:
    """Prevents cross-hospital IDOR when a hospital user accesses single-claim detail endpoints."""
    if str(current_user.get("role", "")).lower() == "hospital":
        user_rohini = str(current_user.get("rohini_code") or "").strip()
        claim_rohini = str(record.get("rohini_code") or "").strip()
        if not user_rohini or claim_rohini != user_rohini:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: hospital accounts may only inspect their own ROHINI facility claims.",
            )


class ClaimTransitionRequest(BaseModel):
    action: str  # 'APPROVE' | 'QUERY' | 'REPLY' | 'ESCALATE' | 'CONFIRM_FRAUD' | 'CLEAR_TO_OFFICER'
    notes: str = ""
    voucher_id: Optional[str] = None
    checklist: Optional[List[str]] = None


class LineAdjustmentItem(BaseModel):
    s_no: int
    deduction_amount: float
    officer_note: Optional[str] = None


class ClaimAdjustLinesRequest(BaseModel):
    adjustments: List[LineAdjustmentItem]
    summary_note: str = ""


@router.get("/network/status")
async def get_hcx_network_status(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """
    Returns ABDM Health Claims Exchange (HCX) participant connectivity status.
    """
    return {
        "status": "ONLINE",
        "gateway": "National Health Authority (NHA) ABDM HCX Gateway",
        "protocol_version": "v1.2-FHIR-R4",
        "participant_code": "INTELLICLAIM-INS-001",
        "supported_actions": [
            "coverageeligibility/check",
            "preauth/submit",
            "claim/submit",
            "claim/status"
        ],
        "latency_benchmark_ms": 115.0,
        "active_empanelled_hospitals": 42000,
        "security": "Mutual TLS (mTLS) with JWE/JWS PKI Encryption"
    }


@router.post("/claim/submit", status_code=status.HTTP_200_OK)
async def submit_hcx_claim(
    claim: Dict[str, Any] = Body(...),
    x_hcx_signature: Optional[str] = Header(default=None, alias="X-HCX-Signature"),
    current_user: Dict[str, Any] = Depends(require_roles("hospital", "officer")),
) -> Dict[str, Any]:
    """
    Ingests an incoming HCX claim or pre-auth request from a hospital,
    verifies any supplied JWS/JWE signature fail-closed, enforces hospital
    ROHINI ownership, validates schema via HCXClaimRequest, and persists to SQLite.
    """
    env_mode = os.getenv("APP_ENV", os.getenv("ENVIRONMENT", "development")).strip().lower()
    require_sig = os.getenv("REQUIRE_HCX_SIGNATURE", "true" if env_mode in ("prod", "production") else "false").strip().lower() == "true"

    if x_hcx_signature or require_sig:
        sig_res = hcx_adapter.verify_hcx_signature(x_hcx_signature or "")
        if not sig_res.get("is_valid"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid ABDM HCX JWS signature: {sig_res.get('error', 'verification failed')}",
            )

    role = str(current_user.get("role", "")).lower()
    if role == "hospital":
        user_rohini = str(current_user.get("rohini_code") or "").strip()
        claimed_rohini = str(claim.get("rohini_code") or user_rohini).strip()
        if not user_rohini or claimed_rohini != user_rohini:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: hospital accounts may only submit claims for their own ROHINI code.",
            )
        claim = {**claim, "rohini_code": user_rohini}

    try:
        validated_req = HCXClaimRequest.model_validate(claim)
    except ValidationError as ve:
        raise HTTPException(status_code=400, detail=f"Invalid HCX claim payload: {ve.errors()[0].get('msg', 'validation failed')}")

    validated_payload = validated_req.model_dump()
    if not math.isfinite(validated_req.total_claimed_amount) or validated_req.total_claimed_amount < 0 or validated_req.total_claimed_amount > 100_000_000:
        raise HTTPException(status_code=400, detail="total_claimed_amount out of valid bounds (0 .. 10 Cr).")

    # Hard Entry Gate 1: Require Signed Insurance Claim Document reference for direct hospital portal HCX submissions
    signed_ref = (
        str(claim.get("signed_doc_ref") or claim.get("signed_doc_name") or "").strip()
        or str((claim.get("signed_insurance_doc") or {}).get("filename") or "").strip()
    )
    if role == "hospital" and not signed_ref:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Claim rejected at entry: Signed Insurance Claim Document (signed_doc_ref) is mandatory. Nothing was saved.",
        )

    if role == "hospital":
        check_identity_rate_limit(str(current_user.get("user_id") or current_user.get("uid") or ""))

    try:
        record = claim_queue_dispatcher.process_claim_sync(validated_payload)
        if role == "hospital":
            clear_identity_failures(str(current_user.get("user_id") or current_user.get("uid") or ""))
        ack = hcx_adapter.create_hcx_ack(record["workflow_id"], record["correlation_id"], status="PROCESSED")
        out_record = _sanitize_claim_for_hospital(record) if role == "hospital" else record

        return {
            "status": "success",
            "hcx_envelope": ack,
            "adjudication_summary": {
                "workflow_id": out_record["workflow_id"],
                "pipeline_decision": out_record["pipeline_decision"],
                "voucher_id": out_record["voucher_id"],
                "net_admissible_amount": out_record["net_admissible_amount"],
                "total_deductions": out_record["total_deductions"],
                "billed_amount": out_record["billed_amount"],
                "execution_latency_ms": out_record["execution_latency_ms"],
                "advisory": out_record["advisory"],
                "identity_match_status": out_record.get("identity_match_status"),
                "signed_doc_status": out_record.get("signed_doc_status"),
            },
            "audit_record": out_record,
        }
    except HTTPException:
        raise
    except ValueError as ve:
        msg = str(ve)
        if msg.startswith("PATIENT_IDENTITY_MISMATCH:"):
            if role == "hospital":
                record_identity_failure(str(current_user.get("user_id") or current_user.get("uid") or ""))
            detail_msg = (
                "Claim submission rejected at entry: submitted patient or policy details could not be verified. Nothing was saved."
                if role == "hospital"
                else msg.replace("PATIENT_IDENTITY_MISMATCH:", "").strip()
            )
            raise HTTPException(status_code=422, detail=detail_msg)
        raise HTTPException(status_code=400, detail=msg)
    except Exception:
        raise HTTPException(status_code=500, detail="HCX claim ingestion failed due to internal processing error.")


@router.get("/claim/status/{workflow_id}")
async def get_claim_status(workflow_id: str, current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """
    Query the real-time processing status and audit log of an HCX claim.
    """
    record = claim_queue_dispatcher.get_workflow(workflow_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"HCX Workflow ID '{workflow_id}' not found.")
    _enforce_hospital_claim_access(current_user, record)
    if str(current_user.get("role", "")).lower() == "hospital":
        record = _sanitize_claim_for_hospital(record)
    return {
        "status": "success",
        "workflow_id": workflow_id,
        "record": record
    }


@router.get("/claims/history")
async def get_claims_history(
    limit: int = 50,
    current_user: Dict[str, Any] = Depends(require_roles("officer", "siu", "admin", "hospital")),
) -> Dict[str, Any]:
    """
    Query the persistent SQLite audit history of ingested ABDM HCX claims.
    Filters hospital accounts at SQL WHERE level before applying LIMIT.
    """
    role = str(current_user.get("role", "")).lower()
    bounded_limit = min(max(limit, 1), 500)
    if role == "hospital":
        user_rohini = str(current_user.get("rohini_code") or "").strip()
        if not user_rohini:
            records = []
        else:
            records = [
                _sanitize_claim_for_hospital(r)
                for r in claim_db.list_claims(limit=bounded_limit, rohini_code=user_rohini)
            ]
    else:
        records = claim_db.list_claims(limit=bounded_limit)
    return {
        "status": "success",
        "total_records": len(records),
        "claims": records
    }


@router.get("/database/summary")
async def get_database_summary(current_user: Dict[str, Any] = Depends(require_roles("officer", "siu", "admin"))) -> Dict[str, Any]:
    """
    Returns normalized relational SQLite schema counts and foreign-key status.
    """
    return {
        "status": "success",
        **claim_db.get_database_summary()
    }


@router.get("/analytics/summary")
async def get_analytics_summary(current_user: Dict[str, Any] = Depends(require_roles("officer", "siu", "admin"))) -> Dict[str, Any]:
    """
    Returns live operational KPIs, statutory savings, blocked fraud exposure,
    and per-hospital integrity metrics computed directly from SQLite.
    """
    return {
        "status": "success",
        **claim_db.get_analytics_summary(),
    }


@router.get("/claims/inbox")
async def get_claims_inbox(
    search: Optional[str] = None,
    filter_status: Optional[str] = None,
    sla_bucket: Optional[str] = None,
    scope: str = "active",
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Returns filtered and categorized claims inbox list for the adjudication dashboard.
    scope='active' (default) returns pending action items only; scope='archived' returns
    finalized (APPROVED / REJECTED) claims; scope='all' returns every claim.
    """
    role = str(current_user.get("role", "")).lower()
    if role == "hospital":
        user_rohini = str(current_user.get("rohini_code") or "").strip()
        if not user_rohini:
            return {
                "status": "success",
                "summary": {
                    "total": 0,
                    "approved": 0,
                    "cuts_applied": 0,
                    "escalated": 0,
                    "queried": 0,
                    "hospital_replied": 0,
                    "siu_cleared": 0,
                    "active_count": 0,
                    "archived_count": 0,
                    "archived_approved_count": 0,
                    "archived_rejected_count": 0,
                    "sla_compliance_pct": 100.0,
                    "filtered_count": 0,
                },
                "claims": [],
            }
        inbox = claim_db.get_inbox(
            search=search,
            filter_status=filter_status,
            rohini_code=user_rohini,
            sla_bucket=sla_bucket,
            scope=scope,
        )
        inbox["claims"] = [_sanitize_claim_for_hospital(c) for c in inbox.get("claims", [])]
        return inbox

    return claim_db.get_inbox(
        search=search,
        filter_status=filter_status,
        rohini_code=None,
        sla_bucket=sla_bucket,
        scope=scope,
    )


@router.get("/claims/{workflow_id}/signed-doc")
async def get_claim_signed_document(
    workflow_id: str,
    request: Request,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Serves the uploaded Signed Insurance Claim Document strictly to authorized callers."""
    existing = claim_db.get_claim(workflow_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Claim '{workflow_id}' not found.")
    _enforce_hospital_claim_access(current_user, existing)

    storage_name = existing.get("signed_doc_storage_name")
    if not storage_name:
        raise HTTPException(
            status_code=404,
            detail="No scanned signed insurance document file is stored for this pre-seeded demo claim.",
        )
    safe_name = os.path.basename(str(storage_name))
    full_path = os.path.abspath(os.path.join(CLAIM_DOCS_DIR, safe_name))
    if not full_path.startswith(CLAIM_DOCS_DIR + os.sep) or not os.path.isfile(full_path):
        raise HTTPException(status_code=404, detail="Signed insurance document file not found on server.")

    media_type = existing.get("signed_doc_mime") or "application/octet-stream"
    raw_orig = os.path.basename(str(existing.get("signed_doc_filename") or safe_name))
    safe_orig = re.sub(r"[^A-Za-z0-9._-]", "_", raw_orig).strip("._") or safe_name
    claim_db.log_system_event(
        event_type="PHI_SIGNED_DOC_VIEW",
        actor_id=current_user.get("uid"),
        actor_email=current_user.get("email"),
        actor_role=current_user.get("role"),
        target_id=workflow_id,
        ip_address=get_client_ip(request),
        details=f"Accessed signed insurance document '{safe_orig}'.",
    )
    return FileResponse(
        path=full_path,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_orig}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/claims/{workflow_id}/bill-doc")
async def get_claim_bill_document(
    workflow_id: str,
    request: Request,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Serves the matched hospital bill invoice image/PDF strictly to authorized callers."""
    existing = claim_db.get_claim(workflow_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Claim '{workflow_id}' not found.")
    _enforce_hospital_claim_access(current_user, existing)

    safe_wf = re.sub(r"[^A-Za-z0-9_-]", "_", os.path.basename(str(workflow_id)))
    bills_dir = os.path.abspath(os.path.join(CLAIM_DOCS_DIR, "bills"))
    for ext, mime in (
        (".png", "image/png"),
        (".jpg", "image/jpeg"),
        (".jpeg", "image/jpeg"),
        (".webp", "image/webp"),
        (".bmp", "image/bmp"),
        (".tiff", "image/tiff"),
        (".pdf", "application/pdf"),
    ):
        candidate = os.path.abspath(os.path.join(bills_dir, f"{safe_wf}{ext}"))
        if candidate.startswith(bills_dir + os.sep) and os.path.isfile(candidate):
            claim_db.log_system_event(
                event_type="PHI_BILL_DOC_VIEW",
                actor_id=current_user.get("uid"),
                actor_email=current_user.get("email"),
                actor_role=current_user.get("role"),
                target_id=workflow_id,
                ip_address=get_client_ip(request),
                details=f"Accessed bill document '{safe_wf}{ext}'.",
            )
            return FileResponse(
                path=candidate,
                media_type=mime,
                headers={
                    "Content-Disposition": f'inline; filename="{safe_wf}{ext}"',
                    "X-Content-Type-Options": "nosniff",
                },
            )
    raise HTTPException(status_code=404, detail="Matched hospital bill image not found for this claim.")


@router.get("/claims/{workflow_id}/line-items")
async def get_claim_normalized_line_items(
    workflow_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Returns normalized relational line-item rows from `claim_line_items` for a workflow.
    """
    existing = claim_db.get_claim(workflow_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Claim '{workflow_id}' not found in registry.")
    _enforce_hospital_claim_access(current_user, existing)
    items = claim_db.get_claim_line_items(workflow_id)
    if str(current_user.get("role", "")).lower() == "hospital":
        items = _sanitize_line_items_for_hospital(items, str(existing.get("status") or "").upper())
    return {
        "status": "success",
        "workflow_id": workflow_id,
        "count": len(items),
        "line_items": items
    }


@router.get("/claims/{workflow_id}")
async def get_inbox_claim_detail(
    workflow_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """
    Retrieves full claim payload and audit details by workflow ID.
    """
    record = claim_db.get_claim(workflow_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Claim '{workflow_id}' not found in registry.")
    _enforce_hospital_claim_access(current_user, record)
    if str(current_user.get("role", "")).lower() == "hospital":
        record = _sanitize_claim_for_hospital(record)
    return {
        "status": "success",
        "workflow_id": workflow_id,
        "claim": record
    }


@router.post("/claims/{workflow_id}/transition")
async def transition_claim_decision(
    workflow_id: str,
    payload: ClaimTransitionRequest,
    current_user: Dict[str, Any] = Depends(require_roles("officer", "siu", "hospital")),
) -> Dict[str, Any]:
    """
    Atomically persists role-scoped decision transitions inside SQLite BEGIN IMMEDIATE:
      - APPROVE (officer only)
      - QUERY (officer, siu; blocked on ESCALATED/APPROVED/REJECTED)
      - REPLY (hospital [own ROHINI] only)
      - ESCALATE (officer, siu; blocked on ESCALATED/REJECTED; APPROVED clawback SIU only)
      - CONFIRM_FRAUD (siu only)
      - CLEAR_TO_OFFICER (siu only)
    with immutable `claim_audit_events` tracking in SQLite.
    """
    existing = claim_db.get_claim(workflow_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Claim '{workflow_id}' not found.")

    role = str(current_user.get("role", "")).lower()
    action = payload.action.strip().upper()
    actor = f"{current_user.get('name', current_user.get('sub'))} ({role})"
    cur_status = str(existing.get("status", "")).upper()
    clear_voucher = False
    extra_fields: Dict[str, Any] = {}
    override_net = None
    override_ded = None
    append_hard_rejection = None
    allowed_from: tuple = ()
    validator_fn = None

    blocked_approve_decisions = ("REJECTED", "AUTO_REJECTED", "ESCALATED", "SIU_CONFIRMED", "INELIGIBLE", "HOLD_")

    def _validate_approve(auth: Dict[str, Any]) -> None:
        a_dec = str(auth.get("pipeline_decision", "")).upper()
        a_fsum = auth.get("forensic_summary") or {}
        a_siu = str(auth.get("siu_verdict") or "").upper()
        if any(a_dec.startswith(p) for p in blocked_approve_decisions):
            raise ClaimValidationError(f"Cannot approve claim with blocked decision '{a_dec}'.")
        if a_fsum.get("tamper_detected") and a_siu != "CLEARED_FALSE_ALARM":
            raise ClaimValidationError("Tamper-flagged claims require SIU CLEAR_TO_OFFICER sign-off before officer approval.")
        a_net = float(auth.get("net_admissible_amount") or 0.0)
        a_rejects = (auth.get("statutory_adjudication") or {}).get("hard_rejection_reasons", [])
        if a_rejects or not math.isfinite(a_net) or a_net <= 0:
            raise ClaimValidationError("Cannot approve a rejected or ₹0 net admissible claim.")

    def _validate_reply(auth: Dict[str, Any]) -> None:
        _enforce_hospital_claim_access(current_user, auth)

    def _validate_escalate(auth: Dict[str, Any]) -> None:
        a_st = str(auth.get("status", "")).upper()
        if a_st == "APPROVED" and role != "siu":
            raise HTTPException(
                status_code=403,
                detail="Only SIU may escalate an approved claim for post-payout clawback review.",
            )

    if action == "APPROVE":
        if role != "officer":
            raise HTTPException(status_code=403, detail="Only Claims Officer may approve cashless payouts.")
        allowed_from = ("UNDER_REVIEW", "ADJUDICATED_WITH_CUTS", "HOSPITAL_REPLIED", "COMPLETED")
        validator_fn = _validate_approve
        if cur_status not in allowed_from:
            raise HTTPException(
                status_code=409 if cur_status == "APPROVED" else 400,
                detail=f"Cannot approve claim in status '{cur_status}'. Only unlocked pre-decision claims may be approved.",
            )
        try:
            _validate_approve(existing)
        except ClaimValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        new_status = "APPROVED"
        decision = "__AUTO_FROM_DEDUCTIONS__"
        voucher = f"ICL-AUTH-{uuid.uuid4().hex[:10].upper()}"
        audit_stage = "OFFICER_APPROVED"
    elif action == "QUERY":
        if role not in ("officer", "siu"):
            raise HTTPException(status_code=403, detail="Only Claims Officer or SIU may raise insurer queries.")
        if cur_status == "ESCALATED":
            raise HTTPException(
                status_code=400,
                detail="Escalated claims cannot be queried by Officer until SIU clears them.",
            )
        allowed_from = ("UNDER_REVIEW", "ADJUDICATED_WITH_CUTS", "HOSPITAL_REPLIED", "QUERIED", "COMPLETED")
        if cur_status not in allowed_from:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot query finalized claim in status '{cur_status}'.",
            )
        new_status = "QUERIED"
        decision = "QUERIED_PENDING_HOSPITAL"
        voucher = None
        clear_voucher = True
        extra_fields = {
            "query_note": payload.notes,
            "query_checklist": payload.checklist or [],
            "queried_at": datetime.datetime.now().isoformat(),
        }
        audit_stage = "OFFICER_QUERIED"
    elif action == "REPLY":
        if role != "hospital":
            raise HTTPException(status_code=403, detail="Only Hospital Billing Desk can submit hospital clarifications.")
        _enforce_hospital_claim_access(current_user, existing)
        allowed_from = ("QUERIED",)
        validator_fn = _validate_reply
        if cur_status != "QUERIED":
            raise HTTPException(status_code=400, detail=f"Hospital reply is only accepted for QUERIED claims (current status: '{cur_status}').")
        if not payload.notes.strip():
            raise HTTPException(status_code=400, detail="Clarification message notes cannot be empty.")
        new_status = "HOSPITAL_REPLIED"
        decision = "HOSPITAL_REPLIED_PENDING_REVIEW"
        voucher = None
        clear_voucher = True
        extra_fields = {"hospital_reply_note": payload.notes.strip()}
        audit_stage = "HOSPITAL_REPLIED"
    elif action == "ESCALATE":
        if role not in ("officer", "siu"):
            raise HTTPException(status_code=403, detail="Hospital accounts cannot trigger SIU escalations.")
        if cur_status == "REJECTED":
            raise HTTPException(status_code=400, detail="Rejected claims cannot be re-escalated.")
        if cur_status == "ESCALATED":
            raise HTTPException(
                status_code=400,
                detail="Claim is already escalated to SIU; original escalation decision preserved.",
            )
        if cur_status == "APPROVED" and role != "siu":
            raise HTTPException(status_code=403, detail="Only SIU may escalate an approved claim for post-payout clawback review.")
        allowed_from = ("UNDER_REVIEW", "ADJUDICATED_WITH_CUTS", "QUERIED", "HOSPITAL_REPLIED", "COMPLETED", "APPROVED")
        validator_fn = _validate_escalate
        new_status = "ESCALATED"
        decision = "ESCALATED_TO_SIU"
        voucher = None
        clear_voucher = True
        esc_reason = (payload.notes or "").strip() or existing.get("escalation_reason") or "Escalated for SIU verification"
        extra_fields = {
            "escalation_reason": esc_reason,
            "escalated_at": datetime.datetime.now().isoformat(),
            "escalated_by": actor,
        }
        if cur_status == "APPROVED" and existing.get("voucher_id"):
            extra_fields["voided_voucher_id"] = existing.get("voucher_id")
        audit_stage = "SIU_ESCALATED"
    elif action == "CONFIRM_FRAUD":
        if role != "siu":
            raise HTTPException(status_code=403, detail="Only SIU Fraud Investigator can confirm permanent fraud rejection.")
        if cur_status == "REJECTED":
            raise HTTPException(status_code=400, detail="Claim is already permanently rejected.")
        allowed_from = ("UNDER_REVIEW", "ADJUDICATED_WITH_CUTS", "QUERIED", "HOSPITAL_REPLIED", "ESCALATED", "APPROVED", "COMPLETED")
        billed = float(existing.get("claimed_amount") or existing.get("billed_amount") or 0.0)
        new_status = "REJECTED"
        decision = "SIU_CONFIRMED_FORGERY"
        voucher = None
        clear_voucher = True
        override_net = 0.0
        override_ded = billed
        reason_note = (payload.notes or "Confirmed document tampering / fraud").strip()[:240]
        append_hard_rejection = f"SIU_CONFIRMED_FORGERY: {reason_note}"
        extra_fields = {
            "siu_verdict": "CONFIRMED_FRAUD",
            "siu_notes": payload.notes,
            "escalation_reason": existing.get("escalation_reason") or existing.get("pipeline_decision"),
        }
        if existing.get("voucher_id"):
            extra_fields["voided_voucher_id"] = existing.get("voucher_id")
        audit_stage = "SIU_CONFIRMED_FRAUD"
    elif action == "CLEAR_TO_OFFICER":
        if role != "siu":
            raise HTTPException(status_code=403, detail="Only SIU Fraud Investigator can clear a claim back to Officer adjudication.")
        allowed_from = ("ESCALATED",)
        if cur_status != "ESCALATED":
            raise HTTPException(status_code=400, detail=f"Only ESCALATED claims can be cleared to Officer (current status: '{cur_status}').")
        new_status = "UNDER_REVIEW"
        decision = "SIU_CLEARED_FOR_ADJUDICATION"
        voucher = None
        clear_voucher = True
        extra_fields = {
            "siu_verdict": "CLEARED_FALSE_ALARM",
            "siu_notes": payload.notes,
            "siu_cleared_at": datetime.datetime.now().isoformat(),
            "escalation_reason": existing.get("escalation_reason") or existing.get("pipeline_decision") or existing.get("advisory"),
        }
        audit_stage = "SIU_CLEARED"
    else:
        raise HTTPException(
            status_code=400,
            detail="Unsupported action. Expected APPROVE, QUERY, REPLY, ESCALATE, CONFIRM_FRAUD, or CLEAR_TO_OFFICER.",
        )

    try:
        updated = claim_db.transition_claim_status(
            workflow_id=workflow_id,
            new_status=new_status,
            pipeline_decision=decision,
            actor=actor,
            notes=payload.notes or f"Transitioned to {new_status}",
            voucher_id=voucher,
            clear_voucher=clear_voucher,
            extra_payload_fields=extra_fields,
            audit_stage=audit_stage,
            override_net_admissible=override_net,
            override_total_deductions=override_ded,
            append_hard_rejection=append_hard_rejection,
            allowed_from_statuses=allowed_from,
            expected_from_status=cur_status,
            validator=validator_fn,
        )
    except ClaimStateConflictError as ce:
        raise HTTPException(status_code=409, detail=str(ce))
    except ClaimValidationError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    if updated:
        cache_workflow_record(workflow_id, updated)
    out_claim = _sanitize_claim_for_hospital(updated) if (updated and role == "hospital") else updated

    return {
        "status": "success",
        "workflow_id": workflow_id,
        "new_status": new_status,
        "pipeline_decision": out_claim["pipeline_decision"] if out_claim else decision,
        "voucher_id": None if clear_voucher else voucher,
        "claim": out_claim,
    }


@router.post("/claims/{workflow_id}/reply")
async def hospital_submit_clarification_reply(
    workflow_id: str,
    notes: str = Form(...),
    file: Optional[UploadFile] = File(None),
    current_user: Dict[str, Any] = Depends(require_roles("hospital")),
) -> Dict[str, Any]:
    """Hospital submits clarification response + validated & persisted supporting PDF/image proof."""
    existing = claim_db.get_claim(workflow_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Claim '{workflow_id}' not found.")
    _enforce_hospital_claim_access(current_user, existing)
    cur_status = str(existing.get("status", "")).upper()
    if cur_status != "QUERIED":
        raise HTTPException(
            status_code=400,
            detail=f"Clarification replies are only accepted for QUERIED claims (current status: '{existing.get('status')}').",
        )
    if not notes or not notes.strip():
        raise HTTPException(status_code=400, detail="Clarification message notes cannot be empty.")

    attachment_info = None
    attachment_storage = None
    if file is not None and file.filename:
        raw = await read_upload_bounded(file)
        if not raw:
            raise HTTPException(status_code=400, detail="Attached clarification document is empty.")
        raw_base = os.path.basename(file.filename.strip())
        safe_fname = re.sub(r"[^A-Za-z0-9._-]", "_", raw_base).strip("._") or "attachment"
        ext = os.path.splitext(safe_fname.lower())[1]
        if ext == ".pdf":
            if not raw.startswith(b"%PDF"):
                raise HTTPException(status_code=400, detail="Attached PDF has invalid signature.")
        elif ext in (".jpg", ".jpeg", ".png", ".webp"):
            try:
                with Image.open(io.BytesIO(raw)) as probe:
                    probe.verify()
            except Image.DecompressionBombError:
                raise HTTPException(status_code=400, detail="Attached image pixel dimensions exceed safe cap (40 MP).")
            except Exception:
                raise HTTPException(status_code=400, detail="Attached clarification image is corrupt or unreadable.")
        else:
            raise HTTPException(status_code=400, detail="Clarification attachment must be PDF, JPG, PNG, or WEBP.")

        os.makedirs(REPLIES_DOCS_DIR, exist_ok=True)
        safe_wf = re.sub(r"[^A-Za-z0-9_-]", "_", os.path.basename(workflow_id))
        storage_name = f"{safe_wf}_{uuid.uuid4().hex[:8]}{ext}"
        dest_path = os.path.abspath(os.path.join(REPLIES_DOCS_DIR, storage_name))
        if not dest_path.startswith(REPLIES_DOCS_DIR + os.sep):
            raise HTTPException(status_code=400, detail="Invalid attachment storage path.")
        with open(dest_path, "wb") as f_rep:
            f_rep.write(raw)
        attachment_storage = storage_name
        attachment_info = f"{safe_fname} ({round(len(raw)/1024, 1)} KB verified)"

    actor = f"{current_user.get('name', current_user.get('sub'))} ({current_user.get('role')})"
    full_note = notes.strip() + (f" [Attachment: {attachment_info}]" if attachment_info else "")
    try:
        updated = claim_db.transition_claim_status(
            workflow_id=workflow_id,
            new_status="HOSPITAL_REPLIED",
            pipeline_decision="HOSPITAL_REPLIED_PENDING_REVIEW",
            actor=actor,
            notes=full_note,
            clear_voucher=True,
            extra_payload_fields={
                "hospital_reply_note": notes.strip(),
                "hospital_reply_attachment": attachment_info,
                "hospital_reply_storage_name": attachment_storage,
            },
            audit_stage="HOSPITAL_REPLIED",
            allowed_from_statuses=("QUERIED",),
            expected_from_status=cur_status,
            validator=lambda auth: _enforce_hospital_claim_access(current_user, auth),
        )
    except ClaimStateConflictError as ce:
        raise HTTPException(status_code=409, detail=str(ce))
    except ClaimValidationError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    if updated:
        cache_workflow_record(workflow_id, updated)
        updated = _sanitize_claim_for_hospital(updated)

    return {"status": "success", "workflow_id": workflow_id, "attachment": attachment_info, "claim": updated}


@router.get("/claims/{workflow_id}/audit-trail")
async def get_claim_audit_trail(
    workflow_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """Returns chronological immutable SQLite audit trail events for a workflow."""
    existing = claim_db.get_claim(workflow_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Claim '{workflow_id}' not found.")
    _enforce_hospital_claim_access(current_user, existing)
    events = claim_db.get_audit_events(workflow_id=workflow_id)
    if str(current_user.get("role", "")).lower() == "hospital":
        events = _sanitize_audit_events_for_hospital(events, str(existing.get("status") or "").upper())
    return {"status": "success", "workflow_id": workflow_id, "events": events}


@router.post("/claims/{workflow_id}/adjust-lines")
async def adjust_claim_line_items(
    workflow_id: str,
    payload: ClaimAdjustLinesRequest,
    current_user: Dict[str, Any] = Depends(require_roles("officer")),
) -> Dict[str, Any]:
    """Allows Claims Officer to refine line-level deductions & recalculate net payout cleanly."""
    existing = claim_db.get_claim(workflow_id)
    if not existing:
        raise HTTPException(status_code=404, detail=f"Claim '{workflow_id}' not found.")
    for a in payload.adjustments:
        if not math.isfinite(a.deduction_amount) or a.deduction_amount < 0:
            raise HTTPException(status_code=400, detail=f"Invalid deduction_amount for line #{a.s_no}.")
    actor = f"{current_user.get('name', current_user.get('sub'))} ({current_user.get('role')})"
    adj_list = [a.model_dump() for a in payload.adjustments]
    try:
        updated = claim_db.adjust_claim_lines(workflow_id, adj_list, actor=actor, summary_note=payload.summary_note)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if updated:
        cache_workflow_record(workflow_id, updated)
    return {"status": "success", "workflow_id": workflow_id, "claim": updated}


@router.get("/siu/intelligence")
async def get_siu_fraud_intelligence(
    current_user: Dict[str, Any] = Depends(require_roles("siu", "admin")),
) -> Dict[str, Any]:
    """Cross-claim collusion, doctor/hospital risk clusters, and flagged fraud cases for SIU."""
    return {"status": "success", **claim_db.get_siu_intelligence()}


@router.post("/claims/seed")
async def seed_inbox_claims(
    force: bool = False,
    current_user: Dict[str, Any] = Depends(require_roles("admin")),
) -> Dict[str, Any]:
    """
    Reseeds sample claims for non-production interactive testing (Admin only).
    Destructive force=True resets are blocked in production environments.
    """
    if is_production_env():
        raise HTTPException(status_code=403, detail="Database seeding is disabled in production.")
    if force and os.getenv("ALLOW_DB_RESET", "false").strip().lower() != "true":
        raise HTTPException(status_code=403, detail="Destructive DB reset requires ALLOW_DB_RESET=true.")
    claim_db.seed_sample_inbox(force=force)
    if force:
        _CLAIM_WORKFLOW_REGISTRY.clear()
    return {
        "status": "success",
        "force": force,
        "message": "Inbox claims seeded successfully.",
    }
