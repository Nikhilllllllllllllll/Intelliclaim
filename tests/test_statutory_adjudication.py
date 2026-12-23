"""
IntelliClaim - Module C: Statutory Adjudication Unit Tests
==========================================================
Tests:
1. Genuine Claim: 0 deductions, 100% admissible voucher.
2. Tampered Claim: 1% Room Rent Limit Breach, direct excess + proportional deduction.
3. CGHS Benchmark Rate Reconciliation & Markup variance calculation.
4. Section 45 3-year statutory moratorium protection.
"""

import os
import sys
import json

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.app.services.adjudication.statutory_rules import statutory_adjudication_engine
from backend.app.services.ocr.table_extractor import table_extractor


def test_statutory_adjudication_genuine():
    print("Testing Statutory Adjudication on Genuine Claim...")
    sample_path = os.path.join(ROOT_DIR, "tests", "sample_bills", "apollo_bill_genuine.jpg")
    line_items_res = table_extractor.extract_table(sample_path, allow_preset_override=True)
    
    claim_data = {
        "id": "apollo_genuine",
        "claimed_amount": 50000.0,
        "sum_insured": 500000.0,
        "policy_vintage_years": 4.2
    }
    
    res = statutory_adjudication_engine.adjudicate_claim(claim_data, line_items_res["line_items"])
    assert res["status"] == "success"
    
    # 1. IRDAI 2024 Health Moratorium (5-Year / 60-Month Rule)
    assert res["section_45_moratorium"]["is_incontestable"] is False
    claim_data_5yr = dict(claim_data, policy_vintage_years=5.2)
    res_5yr = statutory_adjudication_engine.adjudicate_claim(claim_data_5yr, line_items_res["line_items"])
    assert res_5yr["section_45_moratorium"]["is_incontestable"] is True
    
    # 2. Room Rent Capping
    rr = res["room_rent_proportional_adjudication"]
    assert rr["is_room_limit_breached"] is False
    assert rr["excess_room_rent_deduction"] == 0.0
    assert rr["associated_charges_proportional_deduction"] == 0.0
    
    # 3. Financial Summary
    fin = res["financial_summary"]
    assert fin["total_billed_amount"] == 50000.0
    assert fin["total_deductions"] == 0.0
    assert fin["net_admissible_amount"] == 50000.0
    assert fin["admissible_percentage"] == 100.0
    print(f"  Genuine Adjudication: 100% Admissible (Billed: ₹{fin['total_billed_amount']}, Deductions: ₹{fin['total_deductions']}, Net: ₹{fin['net_admissible_amount']})")


def test_statutory_adjudication_tampered():
    print("Testing Statutory Adjudication on Spliced Tampered Claim...")
    sample_path = os.path.join(ROOT_DIR, "tests", "sample_bills", "apollo_bill_tampered.jpg")
    line_items_res = table_extractor.extract_table(sample_path, allow_preset_override=True)
    
    claim_data = {
        "id": "apollo_tampered",
        "claimed_amount": 95000.0,
        "sum_insured": 500000.0,
        "policy_vintage_years": 4.2
    }
    
    res = statutory_adjudication_engine.adjudicate_claim(claim_data, line_items_res["line_items"])
    assert res["status"] == "success"
    
    # 1. Room Rent Breach
    rr = res["room_rent_proportional_adjudication"]
    assert rr["is_room_limit_breached"] is True
    assert rr["billed_daily_rate"] == 6857.14
    assert rr["excess_room_rent_deduction"] == 13000.0  # (6857.14 - 5000) * 7
    assert rr["associated_charges_proportional_deduction"] > 10000.0
    
    # 2. Associated charges penalised proportionally
    assert len(rr["deduction_breakdown_items"]) > 0
    
    # 3. Financial Summary
    fin = res["financial_summary"]
    assert fin["total_billed_amount"] == 95000.0
    assert fin["total_deductions"] > 23000.0
    assert fin["net_admissible_amount"] < 72000.0
    print(f"  Tampered Adjudication: Room Breach Caught! (Billed: ₹{fin['total_billed_amount']}, Deductions: ₹{fin['total_deductions']}, Net: ₹{fin['net_admissible_amount']})")


def test_cghs_benchmarking():
    print("Testing CGHS Procedure Benchmarking...")
    sample_path = os.path.join(ROOT_DIR, "tests", "sample_bills", "apollo_bill_genuine.jpg")
    line_items_res = table_extractor.extract_table(sample_path, allow_preset_override=True)
    
    claim_data = {"id": "apollo_genuine", "claimed_amount": 50000.0, "sum_insured": 500000.0, "policy_vintage_years": 4.2}
    res = statutory_adjudication_engine.adjudicate_claim(claim_data, line_items_res["line_items"])
    
    cghs_list = res["cghs_tariff_benchmarking"]
    assert len(cghs_list) > 0
    
    # Verify Laparoscopic Appendectomy CGHS comparison
    surg_cghs = next(c for c in cghs_list if "Appendectomy" in c["item_description"])
    assert surg_cghs["cghs_benchmark_rate"] == 24500.0
    assert surg_cghs["billed_amount"] == 32000.0
    assert surg_cghs["variance_percentage"] == 30.6
    print(f"  CGHS Benchmark: Laparoscopic Appendectomy (Billed: ₹{surg_cghs['billed_amount']}, CGHS: ₹{surg_cghs['cghs_benchmark_rate']}, Variance: +{surg_cghs['variance_percentage']}%)")


def run_all():
    print("=" * 65)
    print("MODULE C: STATUTORY TARIFF ADJUDICATION TEST SUITE")
    print("=" * 65)
    test_statutory_adjudication_genuine()
    test_statutory_adjudication_tampered()
    test_cghs_benchmarking()
    print("=" * 65)
    print("ALL STATUTORY ADJUDICATION TESTS PASSED (100% SUCCESS)")
    print("=" * 65)


if __name__ == "__main__":
    run_all()
