"""
IntelliClaim - Operations Admin Governance & Registry API Router
================================================================
Restricted strictly to `admin` role:
  1. Manage authorized whitelist users (toggle active state, force password reset)
  2. Inspect and manage live Master Registries (`doctors`, `hospitals`, `cghs_tariffs`)
  3. Inspect global immutable audit logs (`claim_audit_events`)
"""

import math
import re
import threading
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Body, Request, status
from pydantic import BaseModel, Field

from backend.app.core.security import require_roles, hash_password, get_client_ip
from backend.app.services.hcx.claim_db import claim_db
from backend.app.services.adjudication.cghs_rates import CGHS_BENCHMARK_DATABASE, cghs_reconciler
from backend.app.services.adjudication.module_d_validators import registry_cache

router = APIRouter()

_CGHS_UPDATE_LOCK = threading.RLock()
_ALLOWED_HOSPITAL_TYPES = {
    "NABH_TERTIARY",
    "NABH_SECONDARY",
    "NON_NABH",
    "GENERAL",
    "GOVERNMENT",
    "DAYCARE",
    "MULTI_SPECIALITY",
}
_ALLOWED_EMPANELMENT_STATUSES = {
    "ACTIVE",
    "SUSPENDED",
    "NOT_EMPANELLED",
    "BLACKLISTED",
    "PENDING",
}


class PasswordResetRequest(BaseModel):
    new_password: str


class DoctorRegistryRequest(BaseModel):
    nmc_number: str = Field(..., min_length=2, max_length=64)
    doctor_name: str = Field(..., min_length=2, max_length=200)
    state: str = Field(default="Tamil Nadu", max_length=80)
    specialty: str = Field(default="General Medicine", max_length=120)
    is_active: bool = True


class HospitalRegistryRequest(BaseModel):
    rohini_code: str = Field(..., min_length=4, max_length=64)
    name: str = Field(..., min_length=2, max_length=240)
    city: str = Field(default="Chennai", max_length=80)
    state: str = Field(default="Tamil Nadu", max_length=80)
    hospital_type: str = Field(default="NABH_TERTIARY", max_length=64)
    active_network: bool = True
    empanelment_status: str = Field(default="ACTIVE", max_length=64)


class CGHSUpdateRequest(BaseModel):
    procedure_key: str = Field(..., min_length=2, max_length=120)
    code: str = Field(..., min_length=2, max_length=64)
    description: str = Field(..., min_length=2, max_length=240)
    cghs_rate_nabh: float
    cghs_rate_non_nabh: float
    category: str = Field(default="SURGERY_OT", min_length=2, max_length=64)


@router.get("/users")
async def admin_list_users(current_user: Dict[str, Any] = Depends(require_roles("admin"))) -> Dict[str, Any]:
    users = claim_db.list_users_public()
    return {"status": "success", "count": len(users), "users": users}


@router.post("/users/{user_id}/toggle-active")
async def admin_toggle_user_active(
    user_id: str,
    request: Request,
    payload: Optional[Dict[str, Any]] = Body(None),
    current_user: Dict[str, Any] = Depends(require_roles("admin")),
) -> Dict[str, Any]:
    if user_id == current_user.get("uid"):
        raise HTTPException(status_code=400, detail="Admin cannot deactivate their own currently logged-in account.")
    target = claim_db.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail=f"User ID '{user_id}' not found.")

    raw_desired = payload.get("is_active") if isinstance(payload, dict) and "is_active" in payload else None
    if raw_desired is None:
        desired_flag = 0 if target["is_active"] else 1
    elif isinstance(raw_desired, bool):
        desired_flag = 1 if raw_desired else 0
    elif isinstance(raw_desired, (int, float)) and raw_desired in (0, 1):
        desired_flag = int(raw_desired)
    elif isinstance(raw_desired, str):
        val = raw_desired.strip().lower()
        if val in ("true", "1", "yes", "active"):
            desired_flag = 1
        elif val in ("false", "0", "no", "inactive"):
            desired_flag = 0
        else:
            raise HTTPException(status_code=400, detail="is_active must be a boolean (true/false).")
    else:
        raise HTTPException(status_code=400, detail="is_active must be a boolean (true/false).")
    updated = claim_db.toggle_user_active(user_id, desired_flag)
    claim_db.log_system_event(
        event_type="ADMIN_USER_TOGGLE_ACTIVE",
        actor_id=current_user.get("uid"),
        actor_email=current_user.get("email"),
        actor_role=current_user.get("role"),
        target_id=user_id,
        ip_address=get_client_ip(request),
        details=f"Set user '{target['email']}' is_active={desired_flag}.",
    )
    return {"status": "success", "user": updated}


@router.post("/users/{user_id}/reset-password")
async def admin_reset_user_password(
    user_id: str,
    payload: PasswordResetRequest,
    request: Request,
    current_user: Dict[str, Any] = Depends(require_roles("admin")),
) -> Dict[str, Any]:
    pw = payload.new_password or ""
    if len(pw) > 128:
        raise HTTPException(status_code=400, detail="New password must not exceed 128 characters.")
    if len(pw) < 12 or not re.search(r"[A-Z]", pw) or not re.search(r"[a-z]", pw) or not re.search(r"[0-9]", pw):
        raise HTTPException(
            status_code=400,
            detail="New password must be at least 12 characters with uppercase, lowercase, and numeric characters.",
        )
    target = claim_db.get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail=f"User ID '{user_id}' not found.")
    ok = claim_db.reset_user_password_by_id(user_id, hash_password(pw))
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to rotate user password.")
    claim_db.log_system_event(
        event_type="ADMIN_USER_PASSWORD_RESET",
        actor_id=current_user.get("uid"),
        actor_email=current_user.get("email"),
        actor_role=current_user.get("role"),
        target_id=user_id,
        ip_address=get_client_ip(request),
        details=f"Rotated password and invalidated active tokens for {target['email']}.",
    )
    return {"status": "success", "user_id": user_id, "message": f"Password rotated cleanly for {target['email']}."}


@router.get("/audit-logs")
async def admin_audit_logs(
    limit: int = 100,
    current_user: Dict[str, Any] = Depends(require_roles("admin")),
) -> Dict[str, Any]:
    events = claim_db.get_audit_events(limit=min(max(limit, 1), 300))
    return {"status": "success", "count": len(events), "events": events}


@router.get("/registries")
async def admin_get_registries(current_user: Dict[str, Any] = Depends(require_roles("admin"))) -> Dict[str, Any]:
    doctors = claim_db.list_doctors()
    hospitals = claim_db.list_hospitals()
    cghs = claim_db.list_cghs_tariffs()
    return {
        "status": "success",
        "doctors": doctors,
        "hospitals": hospitals,
        "cghs_tariffs": cghs,
    }


@router.post("/registries/doctor")
async def admin_upsert_doctor(
    req: DoctorRegistryRequest,
    request: Request,
    current_user: Dict[str, Any] = Depends(require_roles("admin")),
) -> Dict[str, Any]:
    nmc_clean = req.nmc_number.strip().upper()
    doc_clean = req.doctor_name.strip()
    if not nmc_clean or not doc_clean:
        raise HTTPException(status_code=400, detail="NMC number and doctor name are required.")
    claim_db.upsert_doctor(
        nmc_number=nmc_clean,
        doctor_name=doc_clean,
        state=req.state.strip() or "Tamil Nadu",
        specialty=req.specialty.strip() or "General Medicine",
        is_active=req.is_active,
    )
    registry_cache.clear()
    claim_db.log_system_event(
        event_type="ADMIN_UPSERT_DOCTOR",
        actor_id=current_user.get("uid"),
        actor_email=current_user.get("email"),
        actor_role=current_user.get("role"),
        target_id=nmc_clean,
        ip_address=get_client_ip(request),
        details=f"Updated NMC doctor '{doc_clean}' (active={req.is_active}).",
    )
    return {"status": "success", "doctor": claim_db.get_doctor(nmc_clean)}


@router.post("/registries/hospital")
async def admin_upsert_hospital(
    req: HospitalRegistryRequest,
    request: Request,
    current_user: Dict[str, Any] = Depends(require_roles("admin")),
) -> Dict[str, Any]:
    rohini_clean = req.rohini_code.strip()
    name_clean = req.name.strip()
    hosp_type = req.hospital_type.strip().upper()
    emp_status = req.empanelment_status.strip().upper()
    if not rohini_clean or not name_clean:
        raise HTTPException(status_code=400, detail="ROHINI code and hospital name are required.")
    if hosp_type not in _ALLOWED_HOSPITAL_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid hospital_type '{hosp_type}'. Allowed: {sorted(_ALLOWED_HOSPITAL_TYPES)}",
        )
    if emp_status not in _ALLOWED_EMPANELMENT_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid empanelment_status '{emp_status}'. Allowed: {sorted(_ALLOWED_EMPANELMENT_STATUSES)}",
        )
    claim_db.upsert_hospital(
        rohini_code=rohini_clean,
        name=name_clean,
        city=req.city.strip() or "Chennai",
        state=req.state.strip() or "Tamil Nadu",
        hospital_type=hosp_type,
        active_network=req.active_network,
        empanelment_status=emp_status,
    )
    registry_cache.clear()
    claim_db.log_system_event(
        event_type="ADMIN_UPSERT_HOSPITAL",
        actor_id=current_user.get("uid"),
        actor_email=current_user.get("email"),
        actor_role=current_user.get("role"),
        target_id=rohini_clean,
        ip_address=get_client_ip(request),
        details=f"Updated ROHINI hospital '{name_clean}' (active_network={req.active_network}, status={emp_status}).",
    )
    return {"status": "success", "hospital": claim_db.get_hospital(rohini_clean)}


@router.post("/registries/cghs")
async def admin_upsert_cghs(
    req: CGHSUpdateRequest,
    request: Request,
    current_user: Dict[str, Any] = Depends(require_roles("admin")),
) -> Dict[str, Any]:
    if (
        not math.isfinite(req.cghs_rate_nabh)
        or not math.isfinite(req.cghs_rate_non_nabh)
        or req.cghs_rate_nabh <= 0
        or req.cghs_rate_non_nabh <= 0
        or req.cghs_rate_nabh > 10_000_000
        or req.cghs_rate_non_nabh > 10_000_000
    ):
        raise HTTPException(status_code=400, detail="CGHS rates must be finite positive numbers up to 1,00,00,000.")
    if req.cghs_rate_non_nabh > req.cghs_rate_nabh:
        raise HTTPException(status_code=400, detail="Non-NABH CGHS rate cannot exceed NABH CGHS rate.")

    proc_key = req.procedure_key.strip()
    claim_db.upsert_cghs_tariff(
        procedure_key=proc_key,
        code=req.code.strip(),
        description=req.description.strip(),
        cghs_rate_nabh=req.cghs_rate_nabh,
        cghs_rate_non_nabh=req.cghs_rate_non_nabh,
        category=req.category.strip(),
    )
    # Keep live CGHS reconciler & benchmark dict synced cleanly under lock
    with _CGHS_UPDATE_LOCK:
        existing_kw = CGHS_BENCHMARK_DATABASE.get(proc_key, {}).get("keywords", [req.description.strip().lower()])
        CGHS_BENCHMARK_DATABASE[proc_key] = {
            "code": req.code.strip(),
            "description": req.description.strip(),
            "keywords": existing_kw,
            "cghs_rate_nabh": float(req.cghs_rate_nabh),
            "cghs_rate_non_nabh": float(req.cghs_rate_non_nabh),
            "category": req.category.strip(),
        }
        cghs_reconciler.sync_and_load_from_db()

    claim_db.log_system_event(
        event_type="ADMIN_UPSERT_CGHS",
        actor_id=current_user.get("uid"),
        actor_email=current_user.get("email"),
        actor_role=current_user.get("role"),
        target_id=proc_key,
        ip_address=get_client_ip(request),
        details=f"Updated CGHS tariff '{proc_key}' (NABH={req.cghs_rate_nabh}, Non-NABH={req.cghs_rate_non_nabh}).",
    )
    return {"status": "success", "procedure_key": proc_key}
