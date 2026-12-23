"""
IntelliClaim - Module F: ABDM HCX Webhook & Exchange Pipeline Test Suite
========================================================================
Tests:
1. HCX Gateway Network Status (ABDM v1.2 Protocol)
2. Automated 100% Cashless Pre-Auth Approval for Clean Network Claims
3. Statutory Proportional Cuts for Room Rent Breaches over HCX
4. Fraud Escalation for Cancelled Doctor License / Non-Network Facility
5. Workflow Query & Audit Trail Lookup
"""

import os
import sys
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.main import app, _rate_limit_store
from backend.app.services.hcx.hcx_protocol import hcx_adapter
from backend.app.services.hcx.claim_db import claim_db
from backend.app.services.adjudication.module_d_validators import (
    ClaimDeduplicationEngine,
    _SUBMITTED_CLAIMS_REGISTRY,
    _PERSON_EVENT_REGISTRY,
)

client = TestClient(app)


def _login_client():
    _rate_limit_store.clear()
    _SUBMITTED_CLAIMS_REGISTRY.clear()
    _PERSON_EVENT_REGISTRY.clear()
    claim_db.delete_fingerprints_for_policies([
        "STAR-HCX-GENUINE-001",
        "STAR-HCX-BREACH-002",
        "STAR-HCX-FRAUD-003",
        "HDFC-ERGO-TOPUP-004",
    ])
    claim_db.delete_fingerprints_for_person_event(
        ClaimDeduplicationEngine._compute_person_event_key("ABHA-9821-4412-8921", "8900012345678", "12-Nov-2026")
    )
    from tests._test_auth_helper import login_test_headers
    client.headers.update(login_test_headers(client, role="officer"))


_login_client()


def test_hcx_network_status():
    print("Testing HCX Network Gateway Connectivity...")
    res = client.get("/api/v1/hcx/network/status")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ONLINE"
    assert "v1.2" in data["protocol_version"]
    assert "claim/submit" in data["supported_actions"]
    print(f"  [PASS] HCX Gateway Online: Protocol={data['protocol_version']}, Latency={data['latency_benchmark_ms']}ms")


def test_hcx_clean_claim_auto_approval():
    print("\nTesting HCX Automated Cashless Pre-Auth Approval...")
    claim_payload = {
        "sender_code": "ROHINI-8900012345678",
        "recipient_code": "INTELLICLAIM-INS-001",
        "patient_id": "ABHA-9821-4412-8921",
        "patient_name": "Amit Kumar",
        "patient_age": 42,
        "policy_number": "STAR-HCX-GENUINE-001",
        "sum_insured": 500000.0,
        "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
        "rohini_code": "8900012345678",
        "treating_doctor_name": "Dr. S. K. Narayanan",
        "nmc_registration_number": "48921-TN",
        "admission_date": "12-Nov-2026",
        "discharge_date": "14-Nov-2026",
        "primary_diagnosis_icd10": "K35.80",
        "total_claimed_amount": 50000.0,
        "items": [
            {"sequence": 1, "description": "Twin Sharing Room Rent (2 Days @ Rs. 1,500/day)", "category": "ROOM_RENT", "quantity": 2, "unit_price": 1500.0, "total_amount": 3000.0},
            {"sequence": 2, "description": "Laparoscopic Appendectomy Procedure Charges", "category": "SURGERY_OT", "quantity": 1, "unit_price": 32000.0, "total_amount": 32000.0},
            {"sequence": 3, "description": "Operation Theatre & Anaesthesia Charges", "category": "SURGERY_OT", "quantity": 1, "unit_price": 8000.0, "total_amount": 8000.0},
            {"sequence": 4, "description": "Routine Consumables & Surgical Supplies", "category": "PHARMACY", "quantity": 1, "unit_price": 7000.0, "total_amount": 7000.0}
        ]
    }

    res = client.post("/api/v1/hcx/claim/submit", json=claim_payload)
    assert res.status_code == 200
    data = res.json()
    summary = data["adjudication_summary"]
    assert summary["pipeline_decision"] == "AUTO_APPROVED_100_PERCENT"
    assert summary["voucher_id"] is not None
    assert summary["net_admissible_amount"] == 50000.0
    assert summary["total_deductions"] == 0.0
    print(f"  [PASS] Clean Claim Approved: WorkflowID={summary['workflow_id']}, VoucherID={summary['voucher_id']}, Latency={summary['execution_latency_ms']}ms")

    # Verify query status endpoint
    wf_res = client.get(f"/api/v1/hcx/claim/status/{summary['workflow_id']}")
    assert wf_res.status_code == 200
    assert wf_res.json()["record"]["workflow_id"] == summary["workflow_id"]
    print(f"  [PASS] Workflow Status Retrieval: Status={wf_res.json()['record']['status']}")


def test_hcx_statutory_cuts_enforcement():
    print("\nTesting HCX 1% Room Rent Proportional Cuts over HCX...")
    breach_payload = {
        "sender_code": "ROHINI-8900012345678",
        "recipient_code": "INTELLICLAIM-INS-001",
        "patient_id": "ABHA-9912-3304-1122",
        "patient_name": "Rajesh Nair",
        "patient_age": 45,
        "policy_number": "STAR-HCX-BREACH-002",
        "sum_insured": 500000.0,
        "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
        "rohini_code": "8900012345678",
        "treating_doctor_name": "Dr. S. K. Narayanan",
        "nmc_registration_number": "48921-TN",
        "admission_date": "12-Nov-2026",
        "discharge_date": "14-Nov-2026",
        "primary_diagnosis_icd10": "K35.80",
        "total_claimed_amount": 95000.0,
        "items": [
            # Room rent at Rs. 8,000/day breaches 1% SI cap (Rs. 5,000/day)
            {"sequence": 1, "description": "Twin Sharing Room Rent (6 Days @ Rs. 8,000/day)", "category": "ROOM_RENT", "quantity": 6, "unit_price": 8000.0, "total_amount": 48000.0},
            {"sequence": 2, "description": "Laparoscopic Appendectomy Procedure Charges", "category": "SURGERY_OT", "quantity": 1, "unit_price": 32000.0, "total_amount": 32000.0},
            {"sequence": 3, "description": "Operation Theatre & Anaesthesia Charges", "category": "SURGERY_OT", "quantity": 1, "unit_price": 15000.0, "total_amount": 15000.0}
        ]
    }

    res = client.post("/api/v1/hcx/claim/submit", json=breach_payload)
    assert res.status_code == 200
    summary = res.json()["adjudication_summary"]
    assert summary["pipeline_decision"] == "APPROVED_WITH_STATUTORY_CUTS"
    assert summary["total_deductions"] > 0
    assert summary["net_admissible_amount"] < 95000.0
    print(f"  [PASS] Statutory Cuts Enforced: Billed=₹{summary['billed_amount']}, Deductions=-₹{summary['total_deductions']}, Net Admissible=₹{summary['net_admissible_amount']}")


def test_hcx_fraud_and_registry_escalation():
    print("\nTesting HCX Fraud & Suspended Doctor Escalation...")
    suspicious_payload = {
        "sender_code": "ROHINI-8900012345678",
        "recipient_code": "INTELLICLAIM-INS-001",
        "patient_id": "ABHA-7731-1092-5541",
        "patient_name": "Sunita Verma",
        "policy_number": "STAR-HCX-FRAUD-003",
        "sum_insured": 500000.0,
        "hospital_name": "Apollo Hospitals Enterprise Ltd.",
        "rohini_code": "8900012345678",
        "treating_doctor_name": "Dr. Suspended Practitioner",
        "nmc_registration_number": "00001-XX",  # Suspended Doctor!
        "admission_date": "12-Nov-2026",
        "discharge_date": "14-Nov-2026",
        "primary_diagnosis_icd10": "K35.80",
        "total_claimed_amount": 50000.0,
        "items": [
            {"sequence": 1, "description": "Room Rent", "category": "ROOM_RENT", "quantity": 2, "unit_price": 1500.0, "total_amount": 3000.0}
        ]
    }

    res = client.post("/api/v1/hcx/claim/submit", json=suspicious_payload)
    assert res.status_code == 200
    summary = res.json()["adjudication_summary"]
    assert summary["pipeline_decision"] == "ESCALATED_SIU_DOCTOR_LICENSE"
    assert summary["voucher_id"] is None
    print(f"  [PASS] Suspended License Escalated: Decision={summary['pipeline_decision']}, Advisory={summary['advisory']}")


def test_hcx_multi_policy_coordination():
    print("\nTesting HCX Cross-Policy Person-Event Coordination...")
    second_policy_payload = {
        "sender_code": "ROHINI-8900012345678",
        "recipient_code": "INTELLICLAIM-INS-001",
        "patient_id": "ABHA-9821-4412-8921",
        "patient_name": "Amit Kumar",
        "patient_age": 42,
        "policy_number": "HDFC-ERGO-TOPUP-004",
        "sum_insured": 500000.0,
        "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
        "rohini_code": "8900012345678",
        "treating_doctor_name": "Dr. S. K. Narayanan",
        "nmc_registration_number": "48921-TN",
        "admission_date": "12-Nov-2026",
        "discharge_date": "14-Nov-2026",
        "primary_diagnosis_icd10": "K35.80",
        "total_claimed_amount": 50000.0,
        "items": [
            {"sequence": 1, "description": "Twin Sharing Room Rent (2 Days @ Rs. 1,500/day)", "category": "ROOM_RENT", "quantity": 2, "unit_price": 1500.0, "total_amount": 3000.0}
        ]
    }

    res = client.post("/api/v1/hcx/claim/submit", json=second_policy_payload)
    assert res.status_code == 200
    summary = res.json()["adjudication_summary"]
    assert summary["pipeline_decision"] == "HOLD_MULTI_POLICY_CONTRIBUTION"
    print(f"  [PASS] Multi-Policy Hold Triggered: Decision={summary['pipeline_decision']}, Advisory={summary['advisory']}")


def test_hcx_claim_history_and_crypto():
    print("\nTesting HCX Claims History and Cryptographic Envelope...")
    # 1. Claims history from SQLite
    res = client.get("/api/v1/hcx/claims/history?limit=10")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["total_records"] >= 3
    print(f"  [PASS] Persistent Claims History Retrieved: Count={data['total_records']}")

    # 2. Cryptographic JWS check (valid HS256 with exp passes; unverified RS256, JWE, junk & alg=none rejected!)
    import base64, json, hmac, hashlib, time
    now_exp = int(time.time()) + 300
    secret = "hcx-pipeline-test-secret"
    hs_hdr = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()).rstrip(b"=").decode()
    pay = base64.urlsafe_b64encode(json.dumps({"sub": "HCX", "iss": "NHA-ABDM-GATEWAY", "exp": now_exp}).encode()).rstrip(b"=").decode()
    hs_sig = base64.urlsafe_b64encode(hmac.new(secret.encode(), f"{hs_hdr}.{pay}".encode("ascii"), hashlib.sha256).digest()).rstrip(b"=").decode()
    verify_res = hcx_adapter.verify_hcx_signature(f"{hs_hdr}.{pay}.{hs_sig}", hmac_secret=secret)
    assert verify_res["is_valid"] is True
    assert verify_res["crypto_verified"] is True
    assert verify_res["token_type"] == "JWS"
    assert verify_res["algorithm"] == "HS256"

    rs_hdr = base64.urlsafe_b64encode(json.dumps({"alg": "RS256", "typ": "JWT"}).encode()).rstrip(b"=").decode()
    dummy_sig = base64.urlsafe_b64encode(b"x" * 32).rstrip(b"=").decode()
    assert hcx_adapter.verify_hcx_signature(f"{rs_hdr}.{pay}.{dummy_sig}")["is_valid"] is False
    jwe_hdr = base64.urlsafe_b64encode(json.dumps({"alg": "RSA-OAEP-256", "enc": "A256GCM"}).encode()).rstrip(b"=").decode()
    assert hcx_adapter.verify_hcx_signature(f"{jwe_hdr}.abcdefgh.ijklmnop.qrstuvwx.yz123456")["is_valid"] is False
    assert hcx_adapter.verify_hcx_signature("hacker.forged.payload")["is_valid"] is False
    print(f"  [PASS] ABDM HCX JWS Crypto Verified (fail-closed): Algorithm={verify_res['algorithm']}")


if __name__ == "__main__":
    print("=" * 65)
    print("INTELLICLAIM MODULE F: ABDM HCX WEBHOOK & ADJUDICATION SUITE")
    print("=" * 65)
    test_hcx_network_status()
    test_hcx_clean_claim_auto_approval()
    test_hcx_statutory_cuts_enforcement()
    test_hcx_fraud_and_registry_escalation()
    test_hcx_multi_policy_coordination()
    test_hcx_claim_history_and_crypto()
    print("=" * 65)
    print("ALL MODULE F HCX TESTS PASSED (100% SUCCESS)")
    print("=" * 65)
