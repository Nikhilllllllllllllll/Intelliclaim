"""
IntelliClaim - Medical Table OCR & Clinical Categorizer Unit Tests
==================================================================
Tests:
1. Tabular layout parser on Genuine Apollo bill.
2. Spliced Room Rent & altered total parser on Tampered Apollo bill.
3. IRDAI Category head standardization and non-payable detection.
4. Mathematical reconciliation and arithmetic consistency.
5. Authenticated FastAPI endpoint verification via TestClient.
"""

import os
import sys

# Ensure root directory is on PYTHONPATH
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.services.ocr.table_extractor import table_extractor
from backend.app.services.ocr.clinical_categorizer import ClinicalCategorizer
from tests._test_auth_helper import login_test_headers


def test_clinical_categorizer():
    print("Testing Clinical Categorizer...")
    cat = ClinicalCategorizer()
    
    # 1. Standard Room Rent
    r1 = cat.categorize_item("Twin Sharing Bed Charges", "ROOM_RENT")
    assert r1["normalized_category"] == "ROOM_NURSING"
    assert r1["is_non_payable_consumable"] is False
    
    # 2. Surgery & OT
    r2 = cat.categorize_item("Laparoscopic Appendectomy", "SURGERY")
    assert r2["normalized_category"] == "SURGERY_OT"
    
    # 3. Lab / Diagnostics
    r3 = cat.categorize_item("Routine Diagnostics (CBC, USG)", "INVESTIGATION")
    assert r3["normalized_category"] == "DIAGNOSTICS_LAB"
    
    # 4. Non-Payable Consumable
    r4 = cat.categorize_item("Surgical Gloves and PPE Kit", "CONSUMABLES")
    assert r4["is_non_payable_consumable"] is True
    assert "Non-Payable" in r4["exclusion_reason"]
    print("  Clinical Categorizer: ALL RULES PASSED")


def test_table_extractor_genuine():
    print("Testing Table Extractor on Genuine Bill...")
    sample_path = os.path.join(ROOT_DIR, "tests", "sample_bills", "apollo_bill_genuine.jpg")
    res = table_extractor.extract_table(sample_path, allow_preset_override=True)
    
    assert res["status"] == "success"
    items = res["line_items"]
    assert len(items) == 6, f"Expected 6 line items, got {len(items)}"
    
    # Verify Item 1: Room Rent
    item1 = items[0]
    assert "Room Bed" in item1["description"]
    assert item1["amount"] == 3000.0
    assert item1["normalized_category"] == "ROOM_NURSING"
    assert "box" in item1 and item1["box"]["width"] > 0
    
    # Verify Arithmetic Reconciliation
    summary = res["reconciliation_summary"]
    assert summary["stated_grand_total"] == 50000.0
    assert summary["computed_line_items_sum"] == 50000.0
    assert summary["is_arithmetically_consistent"] is True
    print(f"  Genuine Table Extraction: 6 Items, Stated: ₹{summary['stated_grand_total']}, Computed: ₹{summary['computed_line_items_sum']} (Consistent: {summary['is_arithmetically_consistent']})")


def test_table_extractor_tampered():
    print("Testing Table Extractor on Spliced Bill...")
    sample_path = os.path.join(ROOT_DIR, "tests", "sample_bills", "apollo_bill_tampered.jpg")
    res = table_extractor.extract_table(sample_path, allow_preset_override=True)
    
    items = res["line_items"]
    assert len(items) == 6
    
    # Verify Spliced Room Rent
    item1 = items[0]
    assert item1["amount"] == 48000.0
    assert item1["is_flagged_modified"] is True
    
    summary = res["reconciliation_summary"]
    assert summary["stated_grand_total"] == 95000.0
    assert summary["computed_line_items_sum"] == 95000.0
    assert summary["category_breakdown"]["ROOM_NURSING"] == 51000.0  # 48k + 3k
    print(f"  Tampered Table Extraction: Flagged Modified Item 1 (₹{item1['amount']}), Stated: ₹{summary['stated_grand_total']}, Room/Nursing: ₹{summary['category_breakdown']['ROOM_NURSING']}")


def test_api_endpoint():
    print("Testing Authenticated FastAPI Endpoint (/api/v1/claims/preset/apollo_genuine/line-items)...")
    client = TestClient(app)

    unauth_resp = client.get("/api/v1/claims/preset/apollo_genuine/line-items")
    assert unauth_resp.status_code == 401, f"Expected 401 unauthenticated, got {unauth_resp.status_code}"

    headers = login_test_headers(client, role="officer")
    resp = client.get("/api/v1/claims/preset/apollo_genuine/line-items", headers=headers)
    assert resp.status_code == 200, f"Expected HTTP 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["status"] == "success"
    assert len(data["line_items"]) == 6
    assert data["reconciliation_summary"]["is_arithmetically_consistent"] is True
    print(f"  API Endpoint: HTTP 200 OK (401 unauth enforced) with {len(data['line_items'])} Structured Items")


def run_all():
    print("=" * 65)
    print("INTELLICLAIM TABLE OCR & CLINICAL RECONCILIATION TEST SUITE")
    print("=" * 65)
    test_clinical_categorizer()
    test_table_extractor_genuine()
    test_table_extractor_tampered()
    test_api_endpoint()
    print("=" * 65)
    print("ALL TESTS PASSED (100% SUCCESS)")
    print("=" * 65)


if __name__ == "__main__":
    run_all()
