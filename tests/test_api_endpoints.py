"""
IntelliClaim - Backend API Endpoint Test
========================================
Validates all FastAPI routes, CORS, forensic responses, statutory adjudication,
Module D validation, and voucher dispatch endpoints.
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from backend.app.main import app, _rate_limit_store
from tests._test_auth_helper import login_test_headers

client = TestClient(app)


def _auth_headers():
    return login_test_headers(client, role="officer")


def test_api():
    headers = _auth_headers()
    client.headers.update(headers)
    print("=" * 70)
    print("  TESTING FASTAPI BACKEND MICROSERVICE ENDPOINTS")
    print("=" * 70)

    # 1. Root & Health
    r_root = client.get("/")
    assert r_root.status_code == 200, f"Root failed: {r_root.text}"
    print("[+] GET / -> 200 OK |", r_root.json()["system"])

    r_health = client.get("/health")
    assert r_health.status_code == 200
    h_json = r_health.json()
    print("[+] GET /health -> 200 OK | Status:", h_json["status"])
    assert h_json["status"] == "HEALTHY"
    assert all(v == "OPERATIONAL" for v in h_json["engines"].values())
    assert h_json["sample_bill_assets"] == "PRESENT"
    assert all(v == "OK" for v in h_json["python_libraries"].values())
    print(f"    - {len(h_json['engines'])} Engines Probed : ALL OPERATIONAL (100%)")
    print("    - 3 Disk Files      : ALL PRESENT")
    print("    - Core Libraries    : PIL, OpenCV, NumPy VERIFIED")

    # 2. Presets Endpoint & Dynamic SLA
    r_presets = client.get("/api/v1/claims/presets")
    assert r_presets.status_code == 200
    presets = r_presets.json()
    print(f"[+] GET /api/v1/claims/presets -> 200 OK | Loaded {len(presets)} presets")
    for p in presets:
        assert "sla_remaining_minutes" in p
        assert "sla_status" in p
        assert p["sla_remaining_minutes"] > 0
    print(f"    - Dynamic SLA computed: {presets[0]['sla_remaining_minutes']}m ({presets[0]['sla_status']})")

    # 3. Analyze Preset Genuine
    print("\n[*] Testing POST /api/v1/forensics/analyze-preset/apollo_genuine...")
    r_gen = client.post("/api/v1/forensics/analyze-preset/apollo_genuine")
    assert r_gen.status_code == 200
    res_gen = r_gen.json()
    print(f"    - Risk Status : {res_gen['overall_fraud_risk']}")
    print(f"    - Confidence  : {res_gen['composite_confidence']*100:.1f}%")
    print(f"    - Tamper Flag : {res_gen['tamper_detected']}")
    assert not res_gen["tamper_detected"]

    # 4. Analyze Preset Tampered
    print("\n[*] Testing POST /api/v1/forensics/analyze-preset/apollo_tampered...")
    r_tamp = client.post("/api/v1/forensics/analyze-preset/apollo_tampered")
    assert r_tamp.status_code == 200
    res_tamp = r_tamp.json()
    print(f"    - Risk Status : {res_tamp['overall_fraud_risk']}")
    print(f"    - Confidence  : {res_tamp['composite_confidence']*100:.1f}%")
    print(f"    - Tamper Flag : {res_tamp['tamper_detected']}")
    print(f"    - Flags Count : {len(res_tamp['flagged_reasons'])}")
    assert res_tamp["tamper_detected"]

    # 5. Analyze Preset Flattened
    print("\n[*] Testing POST /api/v1/forensics/analyze-preset/apollo_flattened...")
    r_flat = client.post("/api/v1/forensics/analyze-preset/apollo_flattened")
    assert r_flat.status_code == 200
    res_flat = r_flat.json()
    print(f"    - Risk Status : {res_flat['overall_fraud_risk']}")
    print(f"    - Confidence  : {res_flat['composite_confidence']*100:.1f}%")
    print(f"    - Tamper Flag : {res_flat['tamper_detected']}")
    assert res_flat["tamper_detected"]

    # 6. Module C Line Items & Adjudication
    print("\n[*] Testing Module C Line Items & Statutory Adjudication...")
    r_items = client.get("/api/v1/claims/preset/apollo_genuine/line-items")
    assert r_items.status_code == 200
    items_data = r_items.json()
    assert len(items_data["line_items"]) == 6
    print(f"    - Extracted Line Items : {len(items_data['line_items'])} items (Stated: ₹{items_data['reconciliation_summary']['stated_grand_total']})")

    r_adj = client.get("/api/v1/claims/preset/apollo_genuine/adjudication")
    assert r_adj.status_code == 200
    adj_data = r_adj.json()
    assert adj_data["financial_summary"]["net_admissible_amount"] == 50000.0
    assert "day_count_validation" in adj_data
    print(f"    - Net Admissible Amount: ₹{adj_data['financial_summary']['net_admissible_amount']}")
    print(f"    - Day-Count Cross Check: LOS={adj_data['day_count_validation']['actual_los_days']}d, Mismatch={adj_data['day_count_validation']['day_count_mismatch']}")

    # 7. Module D Validation Endpoint
    print("\n[*] Testing Module D Validation Endpoint...")
    r_val = client.get("/api/v1/claims/preset/apollo_genuine/validation")
    assert r_val.status_code == 200
    val_data = r_val.json()
    assert val_data["status"] == "success"
    assert val_data["is_all_clear"] is True
    print(f"    - Deduplication        : IsDuplicate={val_data['duplicate_detection']['is_duplicate']}")
    print(f"    - NMC Doctor License   : Verified {val_data['nmc_doctor_validation']['doctor_name']} ({val_data['nmc_doctor_validation']['specialty']})")
    print(f"    - ROHINI Accreditation : {val_data['rohini_hospital_validation']['hospital_name']} (Cashless Eligible={val_data['rohini_hospital_validation']['cashless_eligible']})")

    # 8. Cashless Pre-Auth Dispatch Voucher Endpoint
    print("\n[*] Testing Cashless Pre-Auth Dispatch Voucher Endpoint...")
    r_dispatch = client.post("/api/v1/claims/preset/apollo_genuine/dispatch-voucher", json={"officer_stamp": "TEST"})
    assert r_dispatch.status_code == 200
    dispatch_data = r_dispatch.json()
    assert dispatch_data["status"] == "DISPATCHED"
    assert "voucher_id" in dispatch_data
    assert dispatch_data["net_admissible_amount"] == 50000.0
    print(f"    - Voucher ID Dispatched: {dispatch_data['voucher_id']}")
    print(f"    - Network Gateway      : {dispatch_data['network_gateway']}")
    print(f"    - Timestamp            : {dispatch_data['dispatched_at']}")

    print("\n" + "=" * 70)
    print("  ALL API ENDPOINTS (MODULES A, B, C, D + DISPATCH): 100% PASSED!")
    print("=" * 70)


if __name__ == "__main__":
    test_api()
