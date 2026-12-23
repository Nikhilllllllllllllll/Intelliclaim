"""
IntelliClaim - Module D & Day-Count Validation Test Suite
=========================================================
Tests:
1. ClaimDeduplicationEngine (Hash-based duplicate detection & re-submission catching)
2. NMCDoctorValidator (Practitioner license verification, active vs suspended, ghost doctors)
3. ROHINIHospitalValidator (NHA hospital empanelment, network status, cashless eligibility)
4. Day-Count Cross-Validation in StatutoryAdjudicationEngine (LOS vs billed room nights)
"""

import sys
import os

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.services.adjudication.module_d_validators import (
    ClaimDeduplicationEngine,
    NMCDoctorValidator,
    ROHINIHospitalValidator,
    _SUBMITTED_CLAIMS_REGISTRY,
    _PERSON_EVENT_REGISTRY
)
from backend.app.services.hcx.claim_db import claim_db
from backend.app.services.adjudication.statutory_rules import statutory_adjudication_engine


def test_claim_deduplication():
    print("Testing Claim Deduplication Engine...")
    engine = ClaimDeduplicationEngine()
    _SUBMITTED_CLAIMS_REGISTRY.clear()  # reset state for clean test
    _PERSON_EVENT_REGISTRY.clear()
    claim_db.delete_fingerprints_for_policies(["STAR-TEST-001", "STAR-TEST-002"])

    claim_a = {
        "policy_number": "STAR-TEST-001",
        "rohini_code": "8900012345678",
        "admission_date": "12-Nov-2026",
        "claimed_amount": 50000.0,
        "patient_name": "Dedup Isolated Patient"
    }

    # 1. First submission -> Must be CLEAR
    res1 = engine.check_duplicate(claim_a)
    assert res1["is_duplicate"] is False, "First submission should not be flagged as duplicate"
    assert res1["risk_level"] == "CLEAR"
    print(f"  [PASS] Initial Submission: Fingerprint={res1['fingerprint']}, Duplicate={res1['is_duplicate']}")

    # 2. Immediate Re-submission -> Must be CRITICAL DUPLICATE
    res2 = engine.check_duplicate(claim_a)
    assert res2["is_duplicate"] is True, "Second submission of identical claim must be caught"
    assert res2["risk_level"] == "CRITICAL"
    assert "DUPLICATE CLAIM DETECTED" in res2["advisory"]
    print(f"  [PASS] Duplicate Re-Submission Caught: PriorID={res2['prior_submission_id']}, Risk={res2['risk_level']}")

    # 3. Different claim -> Must be CLEAR
    claim_b = {
        "policy_number": "STAR-TEST-002",
        "rohini_code": "8900012345678",
        "admission_date": "12-Nov-2026",
        "claimed_amount": 75000.0
    }
    res3 = engine.check_duplicate(claim_b)
    assert res3["is_duplicate"] is False, "Different claim should not be duplicate"
    print(f"  [PASS] Distinct Claim Allowed: Fingerprint={res3['fingerprint']}")


def test_nmc_doctor_validator():
    print("\nTesting NMC Doctor Validator...")
    validator = NMCDoctorValidator()

    # 1. Valid Active Doctor
    doc_valid = "Dr. S. K. Narayanan (NMC: 48921-TN)"
    res1 = validator.validate(doc_valid)
    assert res1["nmc_number_found"] is True
    assert res1["is_valid_registration"] is True
    assert res1["is_active"] is True
    assert res1["risk_level"] == "CLEAR"
    assert res1["specialty"] == "General Surgery"
    print(f"  [PASS] Active Doctor Verified: {res1['doctor_name']} ({res1['specialty']}, {res1['state']})")

    # 2. Suspended / Cancelled Doctor
    doc_cancelled = "Dr. Suspended (NMC: 00001-XX)"
    res2 = validator.validate(doc_cancelled)
    assert res2["nmc_number_found"] is True
    assert res2["is_valid_registration"] is True
    assert res2["is_active"] is False
    assert res2["risk_level"] == "CRITICAL"
    print(f"  [PASS] Suspended License Caught: Risk={res2['risk_level']}")

    # 3. Ghost Doctor (Not in registry)
    doc_ghost = "Dr. Ghost Practitioner (NMC: 99999-ZZ)"
    res3 = validator.validate(doc_ghost)
    assert res3["nmc_number_found"] is True
    assert res3["is_valid_registration"] is False
    assert res3["risk_level"] == "HIGH"
    print(f"  [PASS] Ghost Doctor Detected: Risk={res3['risk_level']}")

    # 4. No NMC format in string
    doc_none = "Dr. Unverified Consultant"
    res4 = validator.validate(doc_none)
    assert res4["nmc_number_found"] is False
    assert res4["risk_level"] == "MEDIUM"
    print(f"  [PASS] Unparseable Doctor Format Handled: Risk={res4['risk_level']}")


def test_rohini_hospital_validator():
    print("\nTesting ROHINI Hospital Validator...")
    validator = ROHINIHospitalValidator()

    # 1. Valid Network Hospital
    rohini_valid = "8900012345678"
    res1 = validator.validate(rohini_valid)
    assert res1["is_valid_rohini"] is True
    assert res1["is_network_hospital"] is True
    assert res1["cashless_eligible"] is True
    assert res1["risk_level"] == "CLEAR"
    print(f"  [PASS] Network Hospital Verified: {res1['hospital_name']} (Cashless Eligible={res1['cashless_eligible']})")

    # 2. Non-Empanelled Facility
    rohini_non_net = "8900099887766"
    res2 = validator.validate(rohini_non_net)
    assert res2["is_valid_rohini"] is True
    assert res2["is_network_hospital"] is False
    assert res2["cashless_eligible"] is False
    assert res2["risk_level"] == "CRITICAL"
    print(f"  [PASS] Non-Network Hospital Caught: Empanelment={res2['empanelment_status']}, Risk={res2['risk_level']}")

    # 3. Fake ROHINI Code
    rohini_fake = "1111222233334"
    res3 = validator.validate(rohini_fake)
    assert res3["is_valid_rohini"] is False
    assert res3["risk_level"] == "HIGH"
    print(f"  [PASS] Forged ROHINI Code Caught: Risk={res3['risk_level']}")


def test_day_count_cross_validation():
    print("\nTesting Day-Count Cross-Validation...")

    # Case A: Genuine claim: Admit 12-Nov-2026 -> Disch 14-Nov-2026 (2 days). Billed 2 room nights.
    claim_genuine = {
        "id": "apollo_genuine",
        "policy_number": "STAR-HLT-9821482",
        "sum_insured": 500000.0,
        "admission_date": "12-Nov-2026",
        "discharge_date": "14-Nov-2026",
        "claimed_amount": 50000.0,
        "policy_vintage_years": 4.2
    }
    line_items_genuine = [
        {"s_no": 1, "description": "Twin Sharing Room Rent (2 Days @ Rs. 1,500/day)", "category": "ROOM_RENT", "quantity": 2, "unit_price": 1500.0, "amount": 3000.0},
        {"s_no": 2, "description": "Laparoscopic Appendectomy Procedure Charges", "category": "SURGERY_OT", "quantity": 1, "unit_price": 32000.0, "amount": 32000.0}
    ]
    res_gen = statutory_adjudication_engine.adjudicate_claim(claim_genuine, line_items_genuine)
    day_val = res_gen.get("day_count_validation")
    assert day_val is not None, "Day count validation block must be present"
    assert day_val["actual_los_days"] == 2
    assert day_val["billed_room_nights"] == 2
    assert day_val["day_count_mismatch"] is False
    print(f"  [PASS] Genuine Claim: LOS={day_val['actual_los_days']} days, Billed={day_val['billed_room_nights']} nights, Mismatch={day_val['day_count_mismatch']}")

    # Case B: Tampered / inflated claim: Admit 12-Nov-2026 -> Disch 14-Nov-2026 (2 days). Billed 6 room nights!
    claim_tampered = {
        "id": "apollo_tampered",
        "policy_number": "STAR-HLT-9821482",
        "sum_insured": 500000.0,
        "admission_date": "12-Nov-2026",
        "discharge_date": "14-Nov-2026",
        "claimed_amount": 95000.0,
        "policy_vintage_years": 4.2
    }
    line_items_tampered = [
        {"s_no": 1, "description": "Twin Sharing Room Rent (6 Days @ Rs. 8,000/day)", "category": "ROOM_RENT", "quantity": 6, "unit_price": 8000.0, "amount": 48000.0},
        {"s_no": 2, "description": "Laparoscopic Appendectomy Procedure Charges", "category": "SURGERY_OT", "quantity": 1, "unit_price": 32000.0, "amount": 32000.0}
    ]
    res_tamp = statutory_adjudication_engine.adjudicate_claim(claim_tampered, line_items_tampered)
    day_val_tamp = res_tamp.get("day_count_validation")
    assert day_val_tamp is not None
    assert day_val_tamp["actual_los_days"] == 2
    assert day_val_tamp["billed_room_nights"] == 6
    assert day_val_tamp["day_count_mismatch"] is True
    assert day_val_tamp["excess_billed_nights"] == 4
    print(f"  [PASS] Inflated Room Days Caught: LOS={day_val_tamp['actual_los_days']}, Billed={day_val_tamp['billed_room_nights']}, Excess={day_val_tamp['excess_billed_nights']} nights")


if __name__ == "__main__":
    print("=" * 65)
    print("INTELLICLAIM MODULE D & STATUTORY DAY-COUNT VALIDATION SUITE")
    print("=" * 65)
    test_claim_deduplication()
    test_nmc_doctor_validator()
    test_rohini_hospital_validator()
    test_day_count_cross_validation()
    print("=" * 65)
    print("ALL MODULE D TESTS PASSED (100% SUCCESS)")
    print("=" * 65)
