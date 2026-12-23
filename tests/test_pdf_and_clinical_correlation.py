"""
IntelliClaim - Module E: Multi-Page PDF & Clinical Correlation Test Suite
========================================================================
Tests:
1. Multi-Page PDF Processing (Rasterization + Section Classification + Page-by-Page Forensics)
2. Clinical Correlation & ICD-10 Diagnosis Cross-Check (Medical Necessity Validation)
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.services.ocr.pdf_processor import pdf_processor
from backend.app.services.adjudication.clinical_correlator import clinical_correlator

fitz = None
try:
    import fitz as _fitz
    fitz = _fitz
except Exception:
    fitz = None


def create_synthetic_multipage_pdf() -> bytes:
    """Generates a 2-page hospital claim PDF: Page 1 = Final Bill, Page 2 = Discharge Summary."""
    if fitz is not None:
        try:
            doc = fitz.open()

            # Page 1: Tax Invoice & Itemized Hospital Bill
            page1 = doc.new_page(width=595, height=842)
            p1_text = (
                "APOLLO HOSPITALS ENTERPRISE LTD.\n"
                "GREAMS ROAD, CHENNAI - 600006\n"
                "FINAL TAX INVOICE & ITEMIZED BILL\n\n"
                "Bill No: APH-2026-98124          Date: 14-Nov-2026\n"
                "Patient Name: Amit Kumar         Age/Gender: 42 Y / Male\n"
                "Policy No: STAR-HLT-9821482       ROHINI Code: 8900012345678\n\n"
                "PARTICULARS                      QTY   RATE PER DAY   AMOUNT (INR)\n"
                "-------------------------------------------------------------------\n"
                "1. Twin Sharing Room Rent         2     Rs. 1,500.00   Rs. 3,000.00\n"
                "2. Laparoscopic Appendectomy      1     Rs. 32,000.00  Rs. 32,000.00\n"
                "3. OT & Anaesthesia Charges       1     Rs. 8,000.00   Rs. 8,000.00\n"
                "4. Diagnostics & Lab Panel        1     Rs. 4,000.00   Rs. 4,000.00\n"
                "5. Routine Consumables & IV       1     Rs. 3,000.00   Rs. 3,000.00\n"
                "-------------------------------------------------------------------\n"
                "TOTAL AMOUNT CLAIMED:                            Rs. 50,000.00\n"
            )
            page1.insert_text((50, 60), p1_text, fontsize=10)

            # Page 2: Clinical Discharge Summary
            page2 = doc.new_page(width=595, height=842)
            p2_text = (
                "APOLLO HOSPITALS ENTERPRISE LTD.\n"
                "INPATIENT CLINICAL DISCHARGE SUMMARY\n\n"
                "Patient: Amit Kumar               UHID: 100982148\n"
                "Admit Date: 12-Nov-2026           Discharge Date: 14-Nov-2026\n"
                "Treating Clinician: Dr. S. K. Narayanan (NMC: 48921-TN)\n\n"
                "FINAL DIAGNOSIS:\n"
                "Acute Appendicitis with Local Peritonitis (ICD-10: K35.80)\n\n"
                "CHIEF COMPLAINTS & CLINICAL HISTORY:\n"
                "Patient presented with severe right lower quadrant pain, nausea, and fever.\n\n"
                "PROCEDURE PERFORMED:\n"
                "Emergency Laparoscopic Appendectomy under General Anaesthesia on 12-Nov-2026.\n\n"
                "COURSE IN HOSPITAL & CONDITION AT DISCHARGE:\n"
                "Post-operative recovery uneventful. Discharged in stable condition.\n"
            )
            page2.insert_text((50, 60), p2_text, fontsize=10)

            pdf_bytes = doc.write()
            doc.close()
            return pdf_bytes
        except Exception:
            pass

    # Standard pure-text PDF format fallback
    return (
        b"%PDF-1.4\n"
        b"1 0 obj <</Type /Catalog /Pages 2 0 R>> endobj\n"
        b"2 0 obj <</Type /Pages /Kids [3 0 R 4 0 R] /Count 2>> endobj\n"
        b"3 0 obj <</Type /Page /Parent 2 0 R /Contents 5 0 R>> endobj\n"
        b"4 0 obj <</Type /Page /Parent 2 0 R /Contents 6 0 R>> endobj\n"
        b"5 0 obj <</Length 180>> stream\n"
        b"BT (APOLLO HOSPITALS FINAL TAX INVOICE ITEMIZED BILL TOTAL AMOUNT CLAIMED 50000) Tj ET\n"
        b"endstream endobj\n"
        b"6 0 obj <</Length 220>> stream\n"
        b"BT (INPATIENT CLINICAL DISCHARGE SUMMARY FINAL DIAGNOSIS ACUTE APPENDICITIS K35.80 COURSE IN HOSPITAL) Tj ET\n"
        b"endstream endobj\n"
        b"xref\n0 7\n0000000000 65535 f\n"
        b"trailer <</Size 7 /Root 1 0 R>>\nstartxref\n500\n%%EOF\n"
    )


def test_multipage_pdf_processing():
    print("Testing Multi-Page PDF Processing Engine...")
    pdf_bytes = create_synthetic_multipage_pdf()
    assert len(pdf_bytes) > 100, "Synthetic PDF creation failed"

    res = pdf_processor.process_pdf(pdf_bytes)
    assert res["status"] == "success"
    assert res["total_pages"] >= 2
    assert res["discharge_summary_found"] is True

    # Validate Page 1 classification
    p1 = res["pages"][0]
    assert p1["page_number"] == 1
    assert p1["section_type"] == "INVOICE_BILL"
    assert p1["visual_evidence"]["annotated_image"] is not None
    print(f"  [PASS] Page 1: Type={p1['section_type']}, Conf={p1['section_confidence']:.2f}, Risk={p1['overall_fraud_risk']}")

    # Validate Page 2 classification
    p2 = res["pages"][1]
    assert p2["page_number"] == 2
    assert p2["section_type"] == "DISCHARGE_SUMMARY"
    print(f"  [PASS] Page 2: Type={p2['section_type']}, Conf={p2['section_confidence']:.2f}, Risk={p2['overall_fraud_risk']}")

    assert res["overall_fraud_risk"] == "AUTHENTIC_CLEAN"
    print(f"  [PASS] Multi-Page Aggregation: Total Pages={res['total_pages']}, Verdict={res['overall_fraud_risk']}")


def test_clinical_correlation_engine():
    print("\nTesting Clinical Correlation & ICD-10 Diagnosis Validator...")

    # Scenario A: Medically Indicated & Coherent (Appendicitis -> Laparoscopic Appendectomy)
    items_valid = [
        {"s_no": 1, "description": "Twin Sharing Room Rent", "category": "ROOM_RENT", "amount": 3000.0},
        {"s_no": 2, "description": "Laparoscopic Appendectomy Procedure Charges", "category": "SURGERY_OT", "amount": 32000.0},
        {"s_no": 3, "description": "OT & Anaesthesia Charges", "category": "SURGERY_OT", "amount": 8000.0}
    ]
    res_a = clinical_correlator.correlate("Acute Appendicitis (ICD-10: K35.80)", items_valid, actual_los_days=2)
    assert res_a["is_clinically_coherent"] is True
    assert res_a["has_expected_procedure"] is True
    assert res_a["icd10_code"] == "K35.80"
    assert len(res_a["incongruent_flags"]) == 0
    print(f"  [PASS] Coherent Diagnosis Test: ICD-10={res_a['icd10_code']}, Coherence={res_a['coherence_score']*100:.0f}%, Coherent={res_a['is_clinically_coherent']}")

    # Scenario B: Clinical Mismatch / Incompatible Billed Item Sneaked In
    items_mismatch = [
        {"s_no": 1, "description": "Twin Sharing Room Rent", "category": "ROOM_RENT", "amount": 3000.0},
        {"s_no": 2, "description": "Laparoscopic Appendectomy Procedure Charges", "category": "SURGERY_OT", "amount": 32000.0},
        {"s_no": 3, "description": "Drug Eluting Coronary Stent Implantation", "category": "IMPLANTS", "amount": 65000.0}  # Incongruent!
    ]
    res_b = clinical_correlator.correlate("Acute Appendicitis (ICD-10: K35.80)", items_mismatch, actual_los_days=2)
    assert res_b["is_clinically_coherent"] is False
    assert len(res_b["incongruent_flags"]) == 1
    assert "stent" in res_b["incongruent_flags"][0]["flagged_token"]
    print(f"  [PASS] Clinical Incompatibility Caught: Flagged Token='{res_b['incongruent_flags'][0]['flagged_token']}', Item='{res_b['incongruent_flags'][0]['description']}'")

    # Scenario C: Acute Myocardial Infarction (I21.9) with PTCA & Stenting
    items_cardiac = [
        {"s_no": 1, "description": "Coronary Angiography and PTCA with Stenting", "category": "SURGERY_OT", "amount": 145000.0},
        {"s_no": 2, "description": "ICU Monitoring and Heparin Infusion", "category": "ICU_CCU", "amount": 25000.0}
    ]
    res_c = clinical_correlator.correlate("Acute Myocardial Infarction (CAD) I21.9", items_cardiac, actual_los_days=3)
    assert res_c["is_clinically_coherent"] is True
    assert res_c["icd10_code"] == "I21.9"
    assert res_c["has_expected_procedure"] is True
    print(f"  [PASS] Cardiac Pathway Test: ICD-10={res_c['icd10_code']} ({res_c['diagnosis_title']}), Coherent={res_c['is_clinically_coherent']}")


if __name__ == "__main__":
    print("=" * 65)
    print("INTELLICLAIM MODULE E: MULTI-PAGE PDF & CLINICAL CORRELATION SUITE")
    print("=" * 65)
    test_multipage_pdf_processing()
    test_clinical_correlation_engine()
    print("=" * 65)
    print("ALL MODULE E TESTS PASSED (100% SUCCESS)")
    print("=" * 65)
