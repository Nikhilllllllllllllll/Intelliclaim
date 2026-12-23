"""
IntelliClaim - Adversarial Edge-Case, Disease, Multi-Policy & Anomaly Stress Suite
==================================================================================
Fires real-world complex edge cases across every engine to expose & verify fixes:
1. 10-Policy Portfolios: Life/PA Stacking vs IRDAI Health Contribution Splits & Exhaustion.
2. Room Tier Downgrade (₹10L Policy restricted to General Ward, patient took Private Room).
3. Multi-Room Split Stay (2 days General Ward + 2 days ICU = 4 nights vs 4-day LOS).
4. Unknown/Rare Disease handling (Must NOT silently fall back to Appendicitis).
5. Road Traffic Accident (RTA) with <30-day policy wait waiver + Missing FIR/MLC alert.
6. Alcohol Intoxication Exclusion + 24-month Specific Illness Wait (Cataract on 1-yr policy).
7. Day-Care Same-Day 0-day Procedure exemption (Cataract / Dialysis).
8. In-Hospital Surgical "Never Event" (Retained Sponge / Gossypiboma) Escalation.
9. Co-Surgery (100% + 50%), Disease Sub-Limits, Deductible & Senior Co-Pay Math.
10. Inverted Discharge Dates, Negative Amounts, Tiny 10x10 Image & Transparent RGBA PNG.
11. Upload Endpoint Forensics Preservation (Original Photoshop EXIF survives upload!).
"""

import io
import os
import sys
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.main import app, _rate_limit_store
from backend.app.services.adjudication.multi_policy_engine import multi_policy_engine
from backend.app.services.adjudication.statutory_rules import statutory_adjudication_engine
from backend.app.services.adjudication.clinical_correlator import clinical_correlator
from backend.app.services.adjudication.module_d_validators import ClaimDeduplicationEngine, _SUBMITTED_CLAIMS_REGISTRY, _PERSON_EVENT_REGISTRY
from backend.app.services.forensics.ela_analyzer import ELAAnalyzer
from backend.app.services.forensics.noise_analyzer import NoiseInconsistencyAnalyzer

from tests._test_auth_helper import login_test_headers

client = TestClient(app)
client.headers.update(login_test_headers(client, role="officer"))


def test_multi_policy_10_insurances():
    print("\n[1] Testing 10-Policy Portfolio Scenarios (Life, PA, Health Indemnity)...")
    # 1A. Person has 10 Term Life policies -> Accidental Death -> All 10 stack 100%!
    ten_life_policies = [
        {"policy_number": f"LIFE-{i:02d}", "insurer_name": f"LifeInsurer {i}", "policy_type": "LIFE_TERM", "sum_insured": 2500000.0}
        for i in range(1, 11)
    ]
    res_life = multi_policy_engine.evaluate_multi_policy_payout(
        net_admissible_medical_bill=0.0,
        applied_policies=ten_life_policies,
        event_type="DEATH"
    )
    assert res_life["total_fixed_benefit_compensation"] == 25000000.0  # ₹2.5 Cr across all 10!
    print(f"  [PASS] 10 Stacked Term Life Policies on Death -> Total Paid: ₹{res_life['total_fixed_benefit_compensation']:,.2f}")

    # 1B. Person applies to 3 Health Indemnity policies concurrently for ₹9L medical bill
    health_policies = [
        {"policy_number": "HLT-A", "insurer_name": "Star Health", "policy_type": "HEALTH_INDEMNITY", "sum_insured": 500000.0},
        {"policy_number": "HLT-B", "insurer_name": "HDFC Ergo", "policy_type": "HEALTH_INDEMNITY", "sum_insured": 1000000.0},
        {"policy_number": "HLT-C", "insurer_name": "Niva Bupa", "policy_type": "HEALTH_INDEMNITY", "sum_insured": 500000.0},
    ]
    res_hlt = multi_policy_engine.evaluate_multi_policy_payout(
        net_admissible_medical_bill=900000.0,
        applied_policies=health_policies,
        event_type="DISEASE"
    )
    assert res_hlt["total_indemnity_compensation"] == 900000.0
    shares = {a["policy_number"]: a["compensation_payable"] for a in res_hlt["per_policy_allocations"]}
    assert shares["HLT-A"] == 225000.0 and shares["HLT-B"] == 450000.0 and shares["HLT-C"] == 225000.0
    print(f"  [PASS] IRDAI Indemnity Contribution Split on ₹9L Bill -> A: ₹{shares['HLT-A']:,.0f}, B: ₹{shares['HLT-B']:,.0f}, C: ₹{shares['HLT-C']:,.0f}")

    # 1C. Claiming extra Indemnity after 100% bill is already paid -> ₹0.00! While PA Single-Limb pays 50%!
    mixed_policies = [
        {"policy_number": "HLT-EXTRA", "insurer_name": "Care Health", "policy_type": "HEALTH_INDEMNITY", "sum_insured": 500000.0},
        {"policy_number": "PA-01", "insurer_name": "ICICI Lombard PA", "policy_type": "PERSONAL_ACCIDENT", "sum_insured": 2000000.0}
    ]
    res_mixed = multi_policy_engine.evaluate_multi_policy_payout(
        net_admissible_medical_bill=900000.0,
        applied_policies=mixed_policies,
        event_type="ACCIDENT",
        pa_injury_outcome="LOSS_ONE_LIMB_OR_ONE_EYE",
        already_settled_indemnity_amount=900000.0
    )
    alloc_m = {a["policy_number"]: a for a in res_mixed["per_policy_allocations"]}
    assert alloc_m["HLT-EXTRA"]["compensation_payable"] == 0.0
    assert alloc_m["PA-01"]["compensation_payable"] == 1000000.0  # 50% of 20L
    print(f"  [PASS] Exhausted Indemnity -> ₹0.00 | Personal Accident (1 Limb Loss) -> ₹{alloc_m['PA-01']['compensation_payable']:,.0f}")

    # 1D. Cross-policy same-person detection in ClaimDeduplicationEngine
    from backend.app.services.hcx.claim_db import claim_db
    dedup = ClaimDeduplicationEngine()
    _SUBMITTED_CLAIMS_REGISTRY.clear()
    _PERSON_EVENT_REGISTRY.clear()
    claim_db.delete_fingerprints_for_policies(["POL-ONE", "POL-TWO"])
    c1 = {"policy_number": "POL-ONE", "patient_id": "AADHAAR-9988", "rohini_code": "890001", "admission_date": "12-Nov-2026", "claimed_amount": 50000.0}
    c2 = {"policy_number": "POL-TWO", "patient_id": "AADHAAR-9988", "rohini_code": "890001", "admission_date": "12-Nov-2026", "claimed_amount": 50000.0}
    assert dedup.check_duplicate(c1)["multi_policy_detected"] is False
    r2 = dedup.check_duplicate(c2)
    assert r2["multi_policy_detected"] is True
    assert r2["risk_level"] == "HIGH_CONTRIBUTION_CHECK"
    print(f"  [PASS] Cross-Policy Same-Person Stacking Detected ({len(r2['concurrent_policies'])} policies linked)")


def test_room_tier_downgrade_and_split_stay():
    print("\n[2] Testing General Ward Policy vs Single Private Room & Multi-Room Split Stay...")
    # 2A. ₹10L Policy strictly limits to GENERAL_WARD (₹2,000/day), patient takes Single Private Room (₹6,000/day)
    claim_gw = {
        "id": "gw_test",
        "sum_insured": 1000000.0,  # 1% SI would be ₹10,000, MORE than ₹6,000!
        "eligible_room_tier": "GENERAL_WARD",
        "claimed_amount": 52000.0,
        "admission_date": "10-Nov-2026",
        "discharge_date": "12-Nov-2026",
        "diagnosis": "Acute Appendicitis"
    }
    items_gw = [
        {"s_no": 1, "description": "Single Private Room Charges (2 Days)", "normalized_category": "ROOM_NURSING", "quantity": 2, "amount": 12000.0},
        {"s_no": 2, "description": "Laparoscopic Appendectomy Surgery", "normalized_category": "SURGERY_OT", "quantity": 1, "amount": 40000.0}
    ]
    res_gw = statutory_adjudication_engine.adjudicate_claim(claim_gw, items_gw)
    prop = res_gw["room_rent_proportional_adjudication"]
    assert prop["is_room_tier_downgraded"] is True
    assert prop["is_room_limit_breached"] is True
    assert prop["eligible_daily_room_limit"] == 2000.0
    assert res_gw["financial_summary"]["net_admissible_amount"] < 52000.0
    print(f"  [PASS] General Ward Upgrade Caught even on ₹10L SI! Net Payable cut from ₹52,000 -> ₹{res_gw['financial_summary']['net_admissible_amount']:,.2f}")

    # 2B. Split Multi-Room Stay: 2 days General Ward + 2 days ICU = 4 nights vs 4-day LOS
    claim_split = {
        "id": "split_test",
        "sum_insured": 500000.0,
        "claimed_amount": 36000.0,
        "admission_date": "10-Nov-2026",
        "discharge_date": "14-Nov-2026",
        "diagnosis": "Pneumonia"
    }
    items_split = [
        {"s_no": 1, "description": "General Ward Bed Charges (2 Days)", "normalized_category": "ROOM_NURSING", "quantity": 2, "amount": 4000.0},
        {"s_no": 2, "description": "ICU Critical Care Bed (2 Days)", "normalized_category": "ICU_CCU", "quantity": 2, "amount": 18000.0}, # ₹9k/day < 2% SI (₹10k/d)
        {"s_no": 3, "description": "IV Antibiotic Therapy", "normalized_category": "PHARMACY_DRUGS", "quantity": 6, "amount": 14000.0}
    ]
    res_split = statutory_adjudication_engine.adjudicate_claim(claim_split, items_split)
    assert res_split["day_count_validation"]["billed_room_nights"] == 4
    assert res_split["day_count_validation"]["day_count_mismatch"] is False
    assert res_split["financial_summary"]["net_admissible_amount"] == 36000.0
    print("  [PASS] Multi-Room Split Stay (2d Ward + 2d ICU = 4 nights) verified at 2% ICU SI allowance!")


def test_diseases_accidents_mishaps_and_waiting_periods():
    print("\n[3] Testing Unknown Diseases, RTA Accidents, Intoxication, Mishaps & Waiting Periods...")
    # 3A. Unrecognized Rare Disease -> Must NOT default to Appendicitis!
    clin_unk = clinical_correlator.correlate("Relapsing Polychondritis (Rare)", [{"description": "Biologic Infusion", "amount": 45000.0}], 2)
    assert clin_unk["icd10_code"] == "UNMAPPED"
    assert clin_unk["requires_specialist_review"] is True
    print("  [PASS] Unrecognized Rare Disease flagged 'UNMAPPED' (no false Appendicitis fallback)")

    # 3B. Road Traffic Accident within 10 days of policy (<30-day wait) -> Wait WAIVED, MLC checked!
    claim_rta = {
        "id": "rta_10d",
        "sum_insured": 500000.0,
        "policy_vintage_years": 0.02,
        "policy_inception_days": 10,
        "claimed_amount": 45000.0,
        "admission_date": "10-Nov-2026",
        "discharge_date": "13-Nov-2026",
        "diagnosis": "T14.9 Road Traffic Accident Polytrauma"
    }
    res_rta = statutory_adjudication_engine.adjudicate_claim(claim_rta, [{"s_no": 1, "description": "ORIF Trauma Surgery & Wound Suturing", "normalized_category": "SURGERY_OT", "amount": 45000.0}])
    assert res_rta["waiting_periods"]["is_waiting_period_violated"] is False
    assert res_rta["waiting_periods"]["is_accident_waiver_applied"] is True
    assert res_rta["clinical_correlation"]["mlc_required_missing"] is True
    print("  [PASS] 10-Day Policy RTA Accident: 30-day waiting period WAIVED + Missing Police MLC/FIR flagged!")

    # 3C. Alcohol Intoxication Exclusion
    claim_alc = {
        "id": "alc_test", "sum_insured": 500000.0, "claimed_amount": 30000.0,
        "diagnosis": "Head Injury under Alcohol Intoxication", "clinical_notes": "BAC Positive on admission"
    }
    res_alc = statutory_adjudication_engine.adjudicate_claim(claim_alc, [{"s_no": 1, "description": "NCCT Brain", "amount": 30000.0}])
    assert res_alc["financial_summary"]["net_admissible_amount"] == 0.0
    assert any("POLICY_EXCLUSION_HIT" in r for r in res_alc["hard_rejection_reasons"])
    print("  [PASS] Intoxication Exclusion: Rejected at ₹0.00 admissible")

    # 3D. 24-Month Waiting Period on Cataract on 1-year-old policy + 0-day Day-Care Check
    claim_cat = {
        "id": "cat_wait", "sum_insured": 500000.0, "policy_vintage_years": 1.0, "policy_inception_days": 365,
        "claimed_amount": 35000.0, "admission_date": "14-Nov-2026", "discharge_date": "14-Nov-2026",
        "diagnosis": "H26.9 Cataract Right Eye"
    }
    res_cat = statutory_adjudication_engine.adjudicate_claim(claim_cat, [{"s_no": 1, "description": "Phacoemulsification with IOL", "amount": 35000.0}])
    assert res_cat["day_count_validation"]["daycare_exempt"] is True
    assert res_cat["waiting_periods"]["is_waiting_period_violated"] is True
    assert res_cat["financial_summary"]["net_admissible_amount"] == 0.0
    print("  [PASS] Day-Care 0-day Recognized + 24-Month Specific Illness Wait Caught on 1-Year Cataract Claim!")

    # 3E. Hospital Surgical Never-Event (Retained Sponge / Gossypiboma)
    clin_mishap = clinical_correlator.correlate(
        "T81.4 Post-Op Re-Exploration",
        [{"description": "Laparotomy for Retained Sponge / Gossypiboma removal", "amount": 60000.0}],
        actual_los_days=4
    )
    assert "retained sponge" in clin_mishap["hospital_never_event_alerts"]
    print("  [PASS] Hospital Surgical Never-Event ('retained sponge') detected for hospital liability!")

    # 3F. Co-Surgery + Cataract Sub-limit + Deductible + 20% Senior Co-Pay
    claim_math = {
        "id": "complex_math", "sum_insured": 500000.0, "policy_vintage_years": 5.0,
        "claimed_amount": 100000.0, "disease_sublimit_cap": 60000.0,
        "deductible_amount": 5000.0, "copay_percentage": 20.0, "diagnosis": "TKR & Hernia"
    }
    items_math = [
        {"s_no": 1, "description": "Total Knee Replacement", "normalized_category": "SURGERY_OT", "amount": 80000.0},
        {"s_no": 2, "description": "Inguinal Hernia Repair", "normalized_category": "SURGERY_OT", "amount": 20000.0},
    ]
    res_math = statutory_adjudication_engine.adjudicate_claim(claim_math, items_math)
    # Co-surgery cut: 50% of 20k = 10k -> 90k -> Sublimit cap 60k -> Minus 5k deductible = 55k -> 20% copay (-11k) = 44k!
    assert res_math["financial_summary"]["co_surgery_deductions"] == 10000.0
    assert res_math["financial_summary"]["net_admissible_amount"] == 44000.0
    print(f"  [PASS] Combined Co-Surgery + Sublimit + Deductible + 20% Co-Pay exact: ₹{res_math['financial_summary']['net_admissible_amount']:,.2f}")


def test_technical_crash_and_exif_preservation():
    print("\n[4] Testing Inverted Dates, Tiny Images, RGBA PNG & Upload EXIF Preservation...")
    # 4A. Inverted discharge < admission date + negative line amount
    claim_bad = {"id": "bad_dt", "sum_insured": 500000.0, "claimed_amount": 10000.0, "admission_date": "15-Nov-2026", "discharge_date": "10-Nov-2026"}
    res_bad = statutory_adjudication_engine.adjudicate_claim(claim_bad, [{"s_no": 1, "description": "Negative Refund Hack", "quantity": 1, "amount": -5000.0}])
    assert res_bad["day_count_validation"]["invalid_date_sequence"] is True
    assert len(res_bad["corrupt_line_alerts"]) == 1
    print("  [PASS] Inverted Discharge Date & Negative Value Fraud caught cleanly!")

    # 4B. Tiny 10x10 image & Transparent RGBA PNG (Must NOT crash!)
    ela = ELAAnalyzer()
    noise = NoiseInconsistencyAnalyzer()
    tiny = Image.new("RGB", (10, 10), color=(255, 255, 255))
    assert ela.analyze(tiny)["tamper_detected"] is False
    assert noise.analyze(tiny)["noise_tamper_detected"] is False

    rgba = Image.new("RGBA", (200, 200), color=(0, 0, 0, 0))
    draw = ImageDraw.Draw(rgba)
    draw.text((20, 20), "Apollo Stamp", fill=(0, 0, 180, 255))
    rgba_res = ela.analyze(rgba)
    assert rgba_res["tamper_detected"] is False  # Alpha composited cleanly onto white, not black!
    print("  [PASS] Tiny 10x10 Image & Transparent RGBA Stamp handled cleanly without crash or false alarm!")

    # 4C. Verify analyze-upload preserves EXIF software signature (no quality=90 pre-resave wiping!)
    buf = io.BytesIO()
    sample_img = Image.new("RGB", (400, 300), color=(252, 252, 250))
    exif = sample_img.getexif()
    exif[0x0131] = "Adobe Photoshop 2024 (Mac)"  # Software Tag
    sample_img.save(buf, format="JPEG", quality=92, exif=exif.tobytes())
    buf.seek(0)

    res_up = client.post("/api/v1/forensics/analyze-upload", files={"file": ("uploaded_edited.jpg", buf.getvalue(), "image/jpeg")})
    assert res_up.status_code == 200
    up_json = res_up.json()
    assert up_json["metadata_metrics"]["suspicious_editor"] is True
    assert "Photoshop" in (up_json["metadata_metrics"]["software"] or "")
    print(f"  [PASS] Upload Endpoint Preserved Original Photoshop EXIF Header: '{up_json['metadata_metrics']['software']}'!")


if __name__ == "__main__":
    print("=" * 75)
    print("INTELLICLAIM ADVERSARIAL EDGE-CASE & GAP VERIFICATION BATTERY")
    print("=" * 75)
    test_multi_policy_10_insurances()
    test_room_tier_downgrade_and_split_stay()
    test_diseases_accidents_mishaps_and_waiting_periods()
    test_technical_crash_and_exif_preservation()
    print("=" * 75)
    print("ALL 15+ ADVERSARIAL & EDGE-CASE TESTS PASSED (100% SUCCESS)!")
    print("=" * 75)
