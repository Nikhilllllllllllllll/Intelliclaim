"""
IntelliClaim - End-to-End Workbench Integration Test
===================================================
Tests live communication between Frontend (port 3000) and Backend (port 8000).
Verifies:
1. Backend Health & Subsystem Readiness
2. Claim Presets Retrieval & Section 45 Compliance Metadata
3. Full Multi-Modal Forensic Analysis for all 3 Presets (Genuine, Photoshop Spliced, WhatsApp Flattened)
4. Base64 Heatmap Rendering & Visual Evidence Integrity
5. Frontend Live Serving Status
"""

import os
import sys
import json
import urllib.request
import urllib.error
import io

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://localhost:3000"
_AUTH_TOKEN = None


def _ensure_token():
    global _AUTH_TOKEN
    if _AUTH_TOKEN:
        return _AUTH_TOKEN
    email = os.getenv("INTELLICLAIM_TEST_EMAIL")
    password = os.getenv("INTELLICLAIM_TEST_PASSWORD")
    if not email or not password:
        raise RuntimeError(
            "Set INTELLICLAIM_TEST_EMAIL and INTELLICLAIM_TEST_PASSWORD env vars to run live E2E checks."
        )
    req = urllib.request.Request(
        f"{BACKEND_URL}/api/v1/auth/login",
        data=json.dumps({"email": email, "password": password}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        _AUTH_TOKEN = data["access_token"]
        return _AUTH_TOKEN


def get_json(url):
    headers = {"Accept": "application/json"}
    if "/api/v1/" in url:
        headers["Authorization"] = f"Bearer {_ensure_token()}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def post_json(url, data=None):
    headers = {"Accept": "application/json"}
    if "/api/v1/" in url:
        headers["Authorization"] = f"Bearer {_ensure_token()}"
    req = urllib.request.Request(url, data=data or b"", headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))

def test_backend_health():
    print("Testing Backend Health on Port 8000...")
    data = get_json(f"{BACKEND_URL}/health")
    assert data["status"] == "HEALTHY", f"Expected HEALTHY, got {data['status']}"
    for engine, status in data["engines"].items():
        assert status == "OPERATIONAL", f"Engine {engine} is {status}"
    print(f"  Backend Health: ALL {len(data['engines'])} ENGINES OPERATIONAL")

def test_presets_metadata():
    print("Testing Presets Metadata & Section 45 Attributes...")
    presets = get_json(f"{BACKEND_URL}/api/v1/claims/presets")
    assert len(presets) >= 3, f"Expected at least 3 presets, got {len(presets)}"
    
    preset_ids = [p["id"] for p in presets]
    assert "apollo_genuine" in preset_ids, "Missing apollo_genuine preset"
    assert "apollo_tampered" in preset_ids, "Missing apollo_tampered preset"
    assert "apollo_flattened" in preset_ids, "Missing apollo_flattened preset"
    
    # Verify Section 45 rule assignment
    for p in presets:
        assert "section_45_active" in p, f"Preset {p['id']} missing section_45_active"
        assert "policy_vintage_years" in p, f"Preset {p['id']} missing policy_vintage_years"
        assert "rohini_code" in p, f"Preset {p['id']} missing rohini_code"
    print(f"  Presets Metadata: {len(presets)} Presets Validated with Statutory Metadata")

def test_forensics_analysis_presets():
    print("Testing Live Forensic Analysis on Presets...")
    
    # 1. Genuine Preset
    res_gen = post_json(f"{BACKEND_URL}/api/v1/forensics/analyze-preset/apollo_genuine")
    assert res_gen["status"] == "success", f"Expected success status, got {res_gen['status']}"
    assert res_gen["overall_fraud_risk"] == "AUTHENTIC_CLEAN", f"Expected AUTHENTIC_CLEAN, got {res_gen['overall_fraud_risk']}"
    assert res_gen["tamper_detected"] is False, "Expected tamper_detected False for genuine"
    assert res_gen["composite_confidence"] < 0.20, f"Expected low confidence, got {res_gen['composite_confidence']}"
    assert "visual_evidence" in res_gen and len(res_gen["visual_evidence"]["annotated_image"]) > 1000
    print(f"  Genuine Preset: {res_gen['overall_fraud_risk']} (Confidence: {res_gen['composite_confidence']*100:.1f}%)")
    
    # 2. Tampered Preset (Photoshop)
    res_tamp = post_json(f"{BACKEND_URL}/api/v1/forensics/analyze-preset/apollo_tampered")
    assert res_tamp["status"] == "success"
    assert res_tamp["overall_fraud_risk"] == "TAMPERING_CONFIRMED", f"Expected TAMPERING_CONFIRMED, got {res_tamp['overall_fraud_risk']}"
    assert res_tamp["tamper_detected"] is True, "Expected tamper_detected True for tampered"
    assert res_tamp["composite_confidence"] >= 0.90, f"Expected >= 0.90 confidence, got {res_tamp['composite_confidence']}"
    assert res_tamp["noise_metrics"]["anomalous_regions_count"] > 0
    assert res_tamp["metadata_metrics"]["suspicious_editor"] is True
    print(f"  Tampered Preset: {res_tamp['overall_fraud_risk']} (Confidence: {res_tamp['composite_confidence']*100:.1f}%, Photoshop EXIF & Whiteout Detected)")
    
    # 3. Flattened Preset (WhatsApp Q=68)
    res_flat = post_json(f"{BACKEND_URL}/api/v1/forensics/analyze-preset/apollo_flattened")
    assert res_flat["status"] == "success"
    assert res_flat["overall_fraud_risk"] == "TAMPERING_CONFIRMED", f"Expected TAMPERING_CONFIRMED, got {res_flat['overall_fraud_risk']}"
    assert res_flat["tamper_detected"] is True, "Expected tamper_detected True for flattened"
    assert res_flat["composite_confidence"] >= 0.70, f"Expected >= 0.70 confidence, got {res_flat['composite_confidence']}"
    assert res_flat["noise_metrics"]["anomalous_regions_count"] > 0
    print(f"  Flattened Preset: {res_flat['overall_fraud_risk']} (Confidence: {res_flat['composite_confidence']*100:.1f}%, Noise Shield Triggered with {res_flat['noise_metrics']['anomalous_regions_count']} anomalous regions)")

def test_line_items_live():
    print("Testing Live Line-Items OCR Endpoint...")
    res_gen = get_json(f"{BACKEND_URL}/api/v1/claims/preset/apollo_genuine/line-items")
    assert res_gen["status"] == "success"
    assert len(res_gen["line_items"]) == 6
    assert res_gen["reconciliation_summary"]["is_arithmetically_consistent"] is True
    print(f"  Genuine Line-Items: {len(res_gen['line_items'])} items extracted, Sum = ₹{res_gen['reconciliation_summary']['computed_line_items_sum']}")

    res_tamp = get_json(f"{BACKEND_URL}/api/v1/claims/preset/apollo_tampered/line-items")
    assert res_tamp["status"] == "success"
    assert any(i["is_flagged_modified"] for i in res_tamp["line_items"])
    print(f"  Tampered Line-Items: Spliced item flagged, Stated = ₹{res_tamp['reconciliation_summary']['stated_grand_total']}")

def test_statutory_adjudication_live():
    print("Testing Live Statutory Adjudication (Module C)...")
    res_gen = get_json(f"{BACKEND_URL}/api/v1/claims/preset/apollo_genuine/adjudication")
    assert res_gen["status"] == "success"
    assert res_gen["financial_summary"]["total_deductions"] == 0.0
    assert res_gen["financial_summary"]["net_admissible_amount"] == 50000.0
    print(f"  Genuine Adjudication: Net Admissible ₹{res_gen['financial_summary']['net_admissible_amount']} (100% Settled)")

    res_tamp = get_json(f"{BACKEND_URL}/api/v1/claims/preset/apollo_tampered/adjudication")
    assert res_tamp["status"] == "success"
    assert res_tamp["financial_summary"]["total_deductions"] == 23832.0
    assert res_tamp["financial_summary"]["net_admissible_amount"] == 71168.0
    assert res_tamp["room_rent_proportional_adjudication"]["is_room_limit_breached"] is True
    assert len(res_tamp["cghs_tariff_benchmarking"]) > 0
    print(f"  Tampered Adjudication: Breached Room Rent Caught! Net Admissible ₹{res_tamp['financial_summary']['net_admissible_amount']} (Deductions: -₹{res_tamp['financial_summary']['total_deductions']})")

def test_frontend_serving():
    print("Testing React Frontend Serving on Port 3000...")
    req = urllib.request.Request(FRONTEND_URL)
    with urllib.request.urlopen(req, timeout=10) as resp:
        html = resp.read().decode("utf-8")
        assert resp.status == 200, f"Expected HTTP 200, got {resp.status}"
        assert "IntelliClaim" in html, "HTML missing IntelliClaim title"
        assert "src/main.jsx" in html, "HTML missing root script bundle"
    print("  Frontend Serving: HTTP 200 OK with IntelliClaim Application HTML")

def test_module_d_and_voucher_live():
    print("Testing Live Module D Validations & Cashless Voucher Dispatch...")
    # 1. Validation
    res_val = get_json(f"{BACKEND_URL}/api/v1/claims/preset/apollo_genuine/validation")
    assert res_val["status"] == "success"
    assert res_val["is_all_clear"] is True
    print(f"  Module D Validation: Deduplication={res_val['duplicate_detection']['risk_level']}, NMC={res_val['nmc_doctor_validation']['doctor_name']}, ROHINI={res_val['rohini_hospital_validation']['empanelment_status']}")

    # 2. Dispatch Voucher
    req = urllib.request.Request(
        f"{BACKEND_URL}/api/v1/claims/preset/apollo_genuine/dispatch-voucher",
        data=json.dumps({"officer_note": "Approved per statutory guidelines"}).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {_ensure_token()}",
        },
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        voucher_data = json.loads(resp.read().decode("utf-8"))
        assert voucher_data["status"] == "DISPATCHED"
        assert "voucher_id" in voucher_data
        assert voucher_data["net_admissible_amount"] == 50000.0
    print(f"  Voucher Dispatch Live: {voucher_data['voucher_id']} -> Net ₹{voucher_data['net_admissible_amount']}")

def run_all_tests():
    print("=" * 65)
    print("INTELLICLAIM WORKBENCH END-TO-END VERIFICATION SUITE")
    print("=" * 65)
    test_backend_health()
    test_presets_metadata()
    test_forensics_analysis_presets()
    test_line_items_live()
    test_statutory_adjudication_live()
    test_module_d_and_voucher_live()
    test_frontend_serving()
    print("=" * 65)
    print("ALL INTEGRATION TESTS PASSED (100% SUCCESS)")
    print("=" * 65)

if __name__ == "__main__":
    run_all_tests()
