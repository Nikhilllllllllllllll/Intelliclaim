"""
IntelliClaim - Offline RapidOCR & Normalized Relational SQLite Test Suite
========================================================================
Tests:
1. Real Offline RapidOCR ONNX extraction on novel arbitrary hospital bills
2. Currency OCR normalization (multi-dot misreads), header entity parsing & GST isolation
3. Scanned Image-Only PDF (zero embedded text layer) classification via PyMuPDF + RapidOCR
4. Unified Upload Endpoint (`POST /api/v1/claims/analyze-upload`) end-to-end
5. Normalized Relational SQLite schema (`PRAGMA foreign_keys = ON`, FK constraints & ON DELETE CASCADE)
6. DB-backed NMC Doctor, ROHINI Hospital, CGHS Tariff lookup & `/hcx/database/summary`
"""

import os
import sys
import io
import sqlite3
import tempfile
from PIL import Image, ImageDraw, ImageFont
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import fitz
from backend.app.main import app, _rate_limit_store
from backend.app.services.ocr.ocr_engine import local_ocr_engine
from backend.app.services.ocr.table_extractor import table_extractor
from backend.app.services.ocr.pdf_processor import pdf_processor
from backend.app.services.adjudication.module_d_validators import (
    nmc_validator, rohini_validator, registry_cache
)
from backend.app.services.adjudication.cghs_rates import cghs_reconciler, CGHS_BENCHMARK_DATABASE
from backend.app.services.hcx.claim_db import claim_db

from tests._test_auth_helper import login_test_headers

client = TestClient(app)
client.headers.update(login_test_headers(client, role="officer"))


def _create_novel_hospital_bill_image(save_path: str) -> str:
    """Draws a crisp novel hospital bill completely distinct from Apollo presets."""
    w, h = 1100, 900
    img = Image.new("RGB", (w, h), color=(253, 253, 251))
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype("arial.ttf", 20)
        font_bold = ImageFont.truetype("arialbd.ttf", 22)
    except Exception:
        font = ImageFont.load_default()
        font_bold = font

    draw.rectangle([(30, 30), (w - 30, h - 30)], outline=(140, 150, 170), width=2)
    draw.text((50, 50), "MAX SUPER SPECIALITY HOSPITAL, SAKET", fill=(10, 45, 95), font=font_bold)
    draw.text((50, 82), "ROHINI CODE: 8900044556677 | NEW DELHI", fill=(70, 70, 80), font=font)
    draw.text((50, 125), "Patient Name : MEERA VERMA", fill=(20, 20, 20), font=font)
    draw.text((580, 125), "Policy No : NIVA-MAX-5590", fill=(20, 20, 20), font=font)
    draw.text((50, 160), "Treating Doctor : Dr. Rajan Khanna (NMC: 19211-DL)", fill=(20, 20, 20), font=font)
    draw.text((50, 195), "Admission Date : 10-Nov-2026", fill=(20, 20, 20), font=font)
    draw.text((580, 195), "Discharge Date : 13-Nov-2026", fill=(20, 20, 20), font=font)

    draw.line([(40, 240), (w - 40, 240)], fill=(10, 45, 95), width=2)
    draw.text((50, 255), "Particulars / Medical Services", fill=(10, 45, 95), font=font_bold)
    draw.text((820, 255), "Amount (INR)", fill=(10, 45, 95), font=font_bold)
    draw.line([(40, 290), (w - 40, 290)], fill=(180, 180, 180), width=1)

    rows = [
        ("Single Room Bed Charges (3 Days)", "Rs. 12,000.00"),
        ("Cardiology Consultation Charges", "Rs. 2,500.00"),
        ("PPE Gloves & Personal Gown Kit", "Rs. 1,500.00"),
        ("CGST Service Tax 5 Percent", "Rs. 800.00"),
    ]
    y = 315
    for desc, amt in rows:
        draw.text((50, y), desc, fill=(25, 25, 25), font=font)
        draw.text((820, y), amt, fill=(25, 25, 25), font=font)
        y += 50

    draw.line([(40, y + 10), (w - 40, y + 10)], fill=(10, 45, 95), width=2)
    draw.text((500, y + 30), "GRAND TOTAL:", fill=(10, 45, 95), font=font_bold)
    draw.text((820, y + 30), "Rs. 16,800.00", fill=(180, 20, 20), font=font_bold)

    img.save(save_path, format="PNG")
    return save_path


def test_offline_rapidocr_arbitrary_bill():
    print("Testing Real Offline RapidOCR on Novel Arbitrary Hospital Bill...")
    assert local_ocr_engine.is_available is True, "RapidOCR must be installed and available"

    # Also verify currency misread normalization
    assert table_extractor.parse_currency("Rs 50.000.00") == 50000.0
    assert table_extractor.parse_currency("Rs. 2,000.00") == 2000.0

    os.makedirs("tests/sample_bills", exist_ok=True)
    novel_path = "tests/sample_bills/novel_max_hospital_test.png"
    _create_novel_hospital_bill_image(novel_path)

    res = table_extractor.extract_table(novel_path)
    assert res["extraction_mode"] == "LOCAL_RAPIDOCR_ONNX"
    assert len(res["line_items"]) >= 3, f"Expected >= 3 OCR rows extracted, got {res['line_items']}"

    meta = res.get("extracted_metadata", {})
    assert meta.get("rohini_code") == "8900044556677", f"Expected ROHINI 8900044556677, got {meta}"
    assert "rajan" in (meta.get("treating_doctor") or "").lower()
    assert "meera" in (meta.get("patient_name") or "").lower()

    reconcil = res["reconciliation_summary"]
    assert reconcil["non_payable_deductions"] >= 1500.0, "PPE Gloves & Kit should be flagged as non-payable"
    assert reconcil["tax_summary"]["statutory_tax_total"] >= 800.0, "CGST should be isolated in tax summary"
    print(f"  [PASS] RapidOCR Extracted {len(res['line_items'])} rows | Sum=Rs.{reconcil['computed_line_items_sum']:.2f} | Latency={res['ocr_latency_ms']}ms")


def test_scanned_image_only_pdf_ocr():
    print("\nTesting Scanned Image-Only PDF (No Text Layer) via RapidOCR Fallback...")
    novel_img = "tests/sample_bills/novel_max_hospital_test.png"
    doc = fitz.open()
    page = doc.new_page(width=1100, height=900)
    page.insert_image(fitz.Rect(0, 0, 1100, 900), filename=novel_img)
    pdf_bytes = doc.tobytes()
    doc.close()

    res = pdf_processor.process_pdf(pdf_bytes)
    assert res["total_pages"] == 1
    p1 = res["pages"][0]
    assert len(p1.get("extracted_text", "")) > 40, "Scanned PDF should extract real text via RapidOCR"
    assert "max" in p1["extracted_text"].lower() or "rohini" in p1["extracted_text"].lower()
    print(f"  [PASS] Scanned Image PDF Classified={p1['section_type']} | OCR Text Chars={len(p1['extracted_text'])}")


def test_unified_claims_upload_endpoint():
    print("\nTesting Unified Upload Pipeline (POST /api/v1/claims/analyze-upload)...")
    novel_img = "tests/sample_bills/novel_max_hospital_test.png"
    with open(novel_img, "rb") as f:
        res = client.post(
            "/api/v1/claims/analyze-upload",
            files={"file": ("max_bill_scan.png", f, "image/png")},
            data={"sum_insured": "500000", "policy_type": "HEALTH_INDEMNITY"}
        )

    assert res.status_code == 200, f"Upload endpoint failed: {res.text}"
    body = res.json()
    assert body["status"] == "success"
    assert body["line_items_data"]["extraction_mode"] == "LOCAL_RAPIDOCR_ONNX"
    assert body["validation_data"]["rohini_hospital_validation"]["is_valid_rohini"] is True
    assert "Max Super Speciality" in body["validation_data"]["rohini_hospital_validation"]["hospital_name"]
    assert body["validation_data"]["nmc_doctor_validation"]["doctor_name"] == "Dr. Rajan Khanna"
    assert body["adjudication_data"]["financial_summary"]["net_admissible_amount"] >= 0
    print(f"  [PASS] /claims/analyze-upload verified: Hospital={body['validation_data']['rohini_hospital_validation']['hospital_name']}, Items={len(body['line_items_data']['line_items'])}")


def test_normalized_sqlite_schema_and_validators():
    print("\nTesting Normalized Relational SQLite Schema & Foreign Key Integrity...")
    summary = claim_db.get_database_summary()
    assert summary["foreign_keys_enabled"] is True, "PRAGMA foreign_keys must be enabled"

    tables = summary["tables"]
    assert tables["hospitals"] >= 4
    assert tables["doctors"] >= 5
    assert tables["cghs_tariffs"] == len(CGHS_BENCHMARK_DATABASE)
    assert tables["policyholders"] >= 5
    assert tables["policies"] >= 6
    assert tables["hcx_claims"] >= 5
    assert tables["claim_line_items"] >= 5

    # Verify DB-backed Module D validators & CGHS reconciler
    registry_cache.clear()
    doc_check = nmc_validator.validate("Dr. S. K. Narayanan (NMC: 48921-TN)")
    assert doc_check["is_active"] is True
    assert "SQLITE" in doc_check["registry_source"]

    hosp_check = rohini_validator.validate("8900044556677")
    assert hosp_check["is_network_hospital"] is True
    assert "SQLITE" in hosp_check["registry_source"]

    cghs_check = cghs_reconciler.benchmark_item("Laparoscopic Appendectomy", 24500.0)
    assert cghs_check["has_benchmark"] is True
    assert cghs_check["benchmark_rate"] == 24500.0

    # Verify FK constraint enforcement + ON DELETE CASCADE cleanly
    with claim_db._get_connection() as conn:
        # 1. Invalid FK parent in policies must fail with IntegrityError
        fk_failed = False
        try:
            conn.execute(
                "INSERT INTO policies (policy_number, holder_id, sum_insured) VALUES (?, ?, ?)",
                ("BAD-POL-FK", "NON_EXISTENT_HOLDER", 100000.0)
            )
            conn.commit()
        except sqlite3.IntegrityError:
            fk_failed = True
            conn.rollback()
        assert fk_failed is True, "Foreign key constraint on policies -> policyholders failed to block invalid insert"

        # 2. Cascade delete on synthetic temporary workflow claim must delete child line_items & audit events
        tmp_wf = "HCX-FK-CASCADE-TEST"
        try:
            conn.execute("DELETE FROM hcx_claims WHERE workflow_id = ?", (tmp_wf,))
            conn.execute(
                """
                INSERT INTO hcx_claims (workflow_id, policy_number, patient_name, hospital_name, claimed_amount, audit_payload)
                VALUES (?, 'STAR-HLT-9821482', 'FK Test', 'Apollo', 1000.0, '{"workflow_id": "HCX-FK-CASCADE-TEST"}')
                """,
                (tmp_wf,)
            )
            conn.execute(
                """
                INSERT INTO claim_line_items (workflow_id, s_no, description, category, amount)
                VALUES (?, 1, 'FK Cascade Line Test', 'ROOM_NURSING', 1000.0)
                """,
                (tmp_wf,)
            )
            conn.execute(
                "INSERT INTO claim_audit_events (workflow_id, stage, details) VALUES (?, 'TEST', 'FK test')",
                (tmp_wf,)
            )
            conn.commit()

            assert conn.execute("SELECT COUNT(*) FROM claim_line_items WHERE workflow_id = ?", (tmp_wf,)).fetchone()[0] == 1
        finally:
            conn.execute("DELETE FROM hcx_claims WHERE workflow_id = ?", (tmp_wf,))
            conn.commit()
        assert conn.execute("SELECT COUNT(*) FROM claim_line_items WHERE workflow_id = ?", (tmp_wf,)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM claim_audit_events WHERE workflow_id = ?", (tmp_wf,)).fetchone()[0] == 0

    # Verify new API database summary endpoint
    r_db = client.get("/api/v1/hcx/database/summary")
    assert r_db.status_code == 200
    assert r_db.json()["foreign_keys_enabled"] is True

    r_lines = client.get("/api/v1/hcx/claims/HCX-CLAIM-2026-001/line-items")
    assert r_lines.status_code == 200
    assert r_lines.json()["count"] >= 2

    print(f"  [PASS] SQLite Foreign Keys + Cascade + 9 Tables Verified | Hospitals={tables['hospitals']}, Doctors={tables['doctors']}, CGHS={tables['cghs_tariffs']}, LineItems={tables['claim_line_items']}")


if __name__ == "__main__":
    print("=" * 75)
    print("INTELLICLAIM UPGRADE 1 & 2: OFFLINE RAPIDOCR + NORMALIZED SQLITE TESTS")
    print("=" * 75)
    test_offline_rapidocr_arbitrary_bill()
    test_scanned_image_only_pdf_ocr()
    test_unified_claims_upload_endpoint()
    test_normalized_sqlite_schema_and_validators()
    print("=" * 75)
    print("ALL UPGRADE 1 & 2 TESTS PASSED (100% SUCCESS)!")
    print("=" * 75)
