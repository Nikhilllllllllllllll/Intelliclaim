"""
IntelliClaim - HCX Automated Adjudication Queue & Dispatcher
============================================================
Handles incoming HCX claims in an asynchronous processing pipeline:
1. Validates ABDM HCX envelope & FHIR Claim schema.
2. Executes Module D registries (Deduplication, NMC Doctor, ROHINI Hospital).
3. Executes Statutory Adjudication & Clinical Correlation (1% room rent, CGHS, ICD-10).
4. Emits automated cashless authorization voucher or triggers SIU alert.
"""

import time
import datetime
import threading
from typing import Dict, Any, Optional

from backend.app.services.hcx.hcx_protocol import hcx_adapter
from backend.app.services.hcx.claim_db import claim_db
from backend.app.services.adjudication.module_d_validators import (
    deduplication_engine, nmc_validator, rohini_validator
)
from backend.app.services.adjudication.statutory_rules import statutory_adjudication_engine


_REGISTRY_LOCK = threading.RLock()
_MAX_WORKFLOW_CACHE = 250
_CLAIM_WORKFLOW_REGISTRY: Dict[str, Dict[str, Any]] = {}


def cache_workflow_record(workflow_id: str, record: Optional[Dict[str, Any]]) -> None:
    """Updates bounded in-memory workflow cache safely without unbounded memory growth."""
    if not workflow_id:
        return
    with _REGISTRY_LOCK:
        if record is None:
            _CLAIM_WORKFLOW_REGISTRY.pop(workflow_id, None)
            return
        if workflow_id in _CLAIM_WORKFLOW_REGISTRY:
            _CLAIM_WORKFLOW_REGISTRY.pop(workflow_id, None)
        elif len(_CLAIM_WORKFLOW_REGISTRY) >= _MAX_WORKFLOW_CACHE:
            oldest_key = next(iter(_CLAIM_WORKFLOW_REGISTRY))
            _CLAIM_WORKFLOW_REGISTRY.pop(oldest_key, None)
        _CLAIM_WORKFLOW_REGISTRY[workflow_id] = record


class HCXClaimQueueDispatcher:
    """Manages concurrent claim queues and automated adjudication execution."""

    def process_claim_sync(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes immediate end-to-end adjudication on an incoming HCX claim,
        recording the execution record in the workflow registry.
        """
        start_time = time.time()
        normalized = hcx_adapter.parse_and_normalize(payload)
        wf_id = normalized["workflow_id"]
        corr_id = normalized["correlation_id"]
        claim_data = normalized["claim_data"]
        line_items = normalized["line_items"]

        # 1. Module D Registries Check
        dup_check = deduplication_engine.check_duplicate(claim_data)
        nmc_check = nmc_validator.validate(claim_data.get("treating_doctor", ""))
        rohini_check = rohini_validator.validate(claim_data.get("rohini_code", ""))

        registries_all_clear = (
            not dup_check["is_duplicate"] and
            nmc_check.get("is_active", False) and
            rohini_check.get("is_network_hospital", False)
        )

        # 2. Statutory Adjudication & Clinical Correlation
        adjudication_result = statutory_adjudication_engine.adjudicate_claim(claim_data, line_items)
        fin = adjudication_result["financial_summary"]
        net_admissible = fin["net_admissible_amount"]
        total_deductions = fin["total_deductions"]

        # 3. Automated Adjudication Decision
        hard_rejects = adjudication_result.get("hard_rejection_reasons", [])
        clin = adjudication_result.get("clinical_correlation", {})
        if dup_check["is_duplicate"]:
            pipeline_decision = "AUTO_REJECTED_DUPLICATE"
            voucher_id = None
            advisory = f"Claim automatically blocked: {dup_check['advisory']}"
        elif hard_rejects:
            pipeline_decision = "REJECTED_STATUTORY_EXCLUSION"
            voucher_id = None
            advisory = f"Claim inadmissible: {'; '.join(hard_rejects)}"
        elif clin.get("hospital_never_event_alerts"):
            pipeline_decision = "ESCALATED_HOSPITAL_LIABILITY"
            voucher_id = None
            advisory = f"Escalated: {clin.get('advisory')}"
        elif not nmc_check.get("is_active", False):
            pipeline_decision = "ESCALATED_SIU_DOCTOR_LICENSE"
            voucher_id = None
            advisory = f"Claim escalated to SIU: {nmc_check['advisory']}"
        elif not rohini_check.get("is_network_hospital", False):
            pipeline_decision = "INELIGIBLE_NON_NETWORK"
            voucher_id = None
            advisory = f"Facility not empanelled for cashless: {rohini_check['advisory']}"
        elif adjudication_result.get("day_count_validation", {}).get("requires_medical_review"):
            pipeline_decision = "HOLD_FOR_24H_STAY_VERIFICATION"
            voucher_id = None
            advisory = adjudication_result["day_count_validation"]["advisory"]
        elif dup_check.get("multi_policy_detected"):
            pipeline_decision = "HOLD_MULTI_POLICY_CONTRIBUTION"
            voucher_id = f"ICL-HCX-CONTRIB-{wf_id[-6:]}-{int(time.time())}"
            advisory = f"Multi-policy coordination triggered: {dup_check['advisory']} Net admissible pool: ₹{net_admissible:,.2f}."
        elif total_deductions > 0:
            pipeline_decision = "APPROVED_WITH_STATUTORY_CUTS"
            voucher_id = f"ICL-HCX-AUTH-{wf_id[-6:]}-{int(time.time())}"
            advisory = f"Cashless pre-auth approved with statutory reductions (-₹{total_deductions:,.2f})."
        else:
            pipeline_decision = "AUTO_APPROVED_100_PERCENT"
            voucher_id = f"ICL-HCX-AUTH-{wf_id[-6:]}-{int(time.time())}"
            advisory = "100% Cashless pre-authorization approved under IRDAI 1-Hour SLA guidelines."

        execution_latency_ms = round((time.time() - start_time) * 1000, 2)

        if pipeline_decision.startswith("ESCALATED"):
            wf_status = "ESCALATED"
        elif pipeline_decision.startswith(("AUTO_REJECTED", "REJECTED", "INELIGIBLE")):
            wf_status = "REJECTED"
        elif pipeline_decision.startswith("HOLD_"):
            wf_status = "UNDER_REVIEW"
        else:
            wf_status = "COMPLETED"

        record = {
            "workflow_id": wf_id,
            "correlation_id": corr_id,
            "policy_number": claim_data.get("policy_number", "UNKNOWN"),
            "patient_name": claim_data.get("patient_name", "Anonymous"),
            "hospital_name": claim_data.get("hospital_name", "Empanelled Facility"),
            "rohini_code": claim_data.get("rohini_code", ""),
            "status": wf_status,
            "pipeline_decision": pipeline_decision,
            "voucher_id": voucher_id,
            "net_admissible_amount": net_admissible,
            "total_deductions": total_deductions,
            "billed_amount": fin["total_billed_amount"],
            "admissibility_percentage": fin["admissible_percentage"],
            "execution_latency_ms": execution_latency_ms,
            "line_items": line_items,
            "registries": {
                "is_all_clear": registries_all_clear,
                "deduplication": dup_check,
                "nmc_doctor": nmc_check,
                "rohini_hospital": rohini_check
            },
            "statutory_adjudication": adjudication_result,
            "advisory": advisory,
            "processed_at": datetime.datetime.now().isoformat()
        }

        # Persist insert-only to SQLite BEFORE updating bounded in-memory cache
        claim_db.save_claim(record, allow_overwrite=False)
        cache_workflow_record(wf_id, record)

        return record

    def get_workflow(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Always queries authoritative SQLite state so multi-worker deployments never serve stale statuses."""
        record = claim_db.get_claim(workflow_id)
        cache_workflow_record(workflow_id, record)
        return record

    def get_all_workflows(self) -> Dict[str, Dict[str, Any]]:
        """Return bounded snapshot of recently tracked claim workflow jobs."""
        with _REGISTRY_LOCK:
            return dict(_CLAIM_WORKFLOW_REGISTRY)


claim_queue_dispatcher = HCXClaimQueueDispatcher()
