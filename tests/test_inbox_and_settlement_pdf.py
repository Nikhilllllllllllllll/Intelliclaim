"""
IntelliClaim - Claims Inbox & Settlement PDF Verification Suite
===============================================================
Tests:
1. Claims Inbox & SQLite Query Pipeline (/api/v1/hcx/claims/inbox)
2. Filter & Search capabilities (Patient name, Policy, Status badges)
3. Direct Claim detail retrieval (/api/v1/hcx/claims/{workflow_id})
4. Vector PDF Settlement Letter Generation (PyMuPDF / PIL fallback)
5. Preset & Custom Settlement PDF Streaming Endpoints
"""

import sys
import os
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.main import app, _rate_limit_store
from backend.app.services.hcx.claim_db import claim_db
from backend.app.services.adjudication.settlement_letter_generator import settlement_letter_generator

from tests._test_auth_helper import login_test_headers

client = TestClient(app)
client.headers.update(login_test_headers(client, role="officer"))


def test_claims_inbox_pipeline():
    print("Testing Claims Inbox Pipeline...")
    # Seed rich sample claims first
    claim_db.seed_sample_inbox(force=True)

    # 1. Fetch Active Inbox (finalized APPROVED / REJECTED live in Completed Records archive)
    res = client.get("/api/v1/hcx/claims/inbox")
    assert res.status_code == 200, f"Inbox fetch failed: {res.text}"
    data = res.json()

    assert "summary" in data
    assert "claims" in data
    summary = data["summary"]
    assert summary["active_count"] >= 5
    assert summary["archived_count"] >= 1
    assert all(c.get("status") not in ("APPROVED", "REJECTED") for c in data["claims"])
    print(f"  [PASS] Active Inbox Loaded: Active={summary['active_count']}, Archived={summary['archived_count']}, Cuts={summary['cuts_applied']}, SIU={summary['escalated']}")

    # 2. Test Completed Records Archive & Status Filtering
    res_app = client.get("/api/v1/hcx/claims/inbox?scope=archived&filter_status=APPROVED")
    assert res_app.status_code == 200
    app_data = res_app.json()
    assert len(app_data["claims"]) > 0
    assert all(c.get("status") == "APPROVED" for c in app_data["claims"])
    print(f"  [PASS] Completed Records Filter (APPROVED): Count={len(app_data['claims'])}")

    # 3. Test Text Search on Combined Scope
    res_search = client.get("/api/v1/hcx/claims/inbox?scope=all&search=Kumar")
    assert res_search.status_code == 200
    s_data = res_search.json()
    assert any("Kumar" in c.get("patient_name", "") for c in s_data["claims"])
    print(f"  [PASS] Search by Patient ('Kumar'): Matched={len(s_data['claims'])}")


def test_claim_detail_lookup():
    print("\nTesting Claim Detail Lookup by Workflow ID...")
    res = client.get("/api/v1/hcx/claims/HCX-CLAIM-2026-001")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "success"
    claim = body["claim"]
    assert claim["patient_name"] == "Amit Kumar"
    assert claim["billed_amount"] == 50000.0
    print(f"  [PASS] Claim Detail Retrieved: {claim['workflow_id']} for {claim['patient_name']} (Rs. {claim['billed_amount']})")


def test_settlement_letter_pdf_generation():
    print("\nTesting Settlement Letter PDF Generation...")
    sample_claim = {
        "patient_name": "Amit Kumar",
        "policy_number": "STAR-HLT-2024-8842",
        "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
        "rohini_code": "8900012345678",
        "treating_doctor": "Dr. S. K. Narayanan (NMC: 48921-TN)",
        "claimed_amount": 50000.0,
        "net_admissible_amount": 50000.0,
        "total_deductions": 0.0,
        "voucher_id": "ICL-AUTH-TEST-001"
    }

    pdf_bytes = settlement_letter_generator.generate_pdf(sample_claim)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 2000
    assert pdf_bytes.startswith(b"%PDF"), "Must be a valid PDF document with %PDF magic header"
    print(f"  [PASS] Vector Settlement PDF Generated: Size={len(pdf_bytes)} bytes, MagicHeader=%PDF")


def test_settlement_letter_api_endpoints():
    print("\nTesting Settlement Letter HTTP Streaming Endpoints...")
    # 1. Preset Apollo Genuine
    res_gen = client.get("/api/v1/claims/preset/apollo_genuine/settlement-letter")
    assert res_gen.status_code == 200
    assert res_gen.headers["content-type"] == "application/pdf"
    assert res_gen.content.startswith(b"%PDF")
    print(f"  [PASS] GET /claims/preset/apollo_genuine/settlement-letter: Size={len(res_gen.content)} bytes")

    # 2. Preset Apollo Tampered (with statutory cuts)
    res_tamp = client.get("/api/v1/claims/preset/apollo_tampered/settlement-letter")
    assert res_tamp.status_code == 200
    assert res_tamp.headers["content-type"] == "application/pdf"
    assert res_tamp.content.startswith(b"%PDF")
    print(f"  [PASS] GET /claims/preset/apollo_tampered/settlement-letter: Size={len(res_tamp.content)} bytes")

    # 3. Custom POST payload
    custom_payload = {
        "claim_data": {
            "patient_name": "Custom Patient",
            "policy_number": "CUST-POL-99",
            "hospital_name": "City Care Hospital",
            "claimed_amount": 75000.0
        },
        "adjudication_data": {
            "financial_summary": {
                "net_admissible_amount": 65000.0,
                "total_deductions": 10000.0
            }
        },
        "voucher_id": "ICL-AUTH-CUSTOM-77"
    }
    res_post = client.post("/api/v1/claims/generate-settlement-letter", json=custom_payload)
    assert res_post.status_code == 200
    assert res_post.headers["content-type"] == "application/pdf"
    assert res_post.content.startswith(b"%PDF")
    print(f"  [PASS] POST /claims/generate-settlement-letter: Size={len(res_post.content)} bytes")


if __name__ == "__main__":
    print("=" * 70)
    print("INTELLICLAIM INBOX & SETTLEMENT PDF AUTOMATED TEST SUITE")
    print("=" * 70)
    test_claims_inbox_pipeline()
    test_claim_detail_lookup()
    test_settlement_letter_pdf_generation()
    test_settlement_letter_api_endpoints()
    print("=" * 70)
    print("ALL INBOX & SETTLEMENT PDF TESTS PASSED (100% SUCCESS)!")
    print("=" * 70)
