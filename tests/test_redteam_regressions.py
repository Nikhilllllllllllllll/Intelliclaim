"""
IntelliClaim - Red-Team Adversarial Regression Suite
=====================================================
Empirically proves that every gap, bypass, crash, data-drop, SQLite leak,
auth hole, and PDF/HCX/logic bug identified in the Red-Team audit is fixed.
"""

import os
import sys
import io
import json
import hmac
import hashlib
import base64
import sqlite3
import tempfile
import numpy as np
from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo
import fitz
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.app.main import app, _rate_limit_store
from backend.app.core.security import MAX_UPLOAD_BYTES, clear_login_failures, get_auth_secret_key
from tests._test_auth_helper import get_test_credentials, login_test_headers
from backend.app.services.ocr.table_extractor import table_extractor
from backend.app.services.ocr.pdf_processor import pdf_processor
from backend.app.services.forensics.multi_modal_engine import MultiModalForensicEngine
from backend.app.services.forensics.metadata_inspector import MetadataInspector
from backend.app.services.adjudication.statutory_rules import statutory_adjudication_engine
from backend.app.services.adjudication.multi_policy_engine import multi_policy_engine
from backend.app.services.adjudication.settlement_letter_generator import settlement_letter_generator
from backend.app.services.adjudication.module_d_validators import (
    ClaimDeduplicationEngine,
    _SUBMITTED_CLAIMS_REGISTRY,
    _PERSON_EVENT_REGISTRY,
)
from backend.app.services.hcx.hcx_protocol import hcx_adapter
from backend.app.services.hcx.claim_db import ClaimDatabase, claim_db

client = TestClient(app)


def _login_role(role: str = "officer") -> dict:
    return login_test_headers(client, role=role)


def test_1_auth_rbac_and_hcx_crypto_hardening():
    _rate_limit_store.clear()
    # Unauthenticated private endpoints must return 401
    assert client.get("/api/v1/hcx/claims/history").status_code == 401
    assert client.get("/api/v1/claims/presets").status_code == 401
    assert client.post("/api/v1/forensics/analyze-preset/apollo_genuine").status_code == 401

    # Wrong password rejected & legacy weak demo credentials retired
    off_email, _ = get_test_credentials("officer")
    bad_login = client.post("/api/v1/auth/login", json={"email": off_email, "password": "wrong"})
    assert bad_login.status_code == 401
    retired_login = client.post("/api/v1/auth/login", json={"email": "officer.lead@intelliclaim.in", "password": "wrong-legacy-attempt"})
    assert retired_login.status_code == 401

    # Role boundary check: hospital user cannot approve vouchers or view DB summary
    hosp_hdrs = _login_role("hospital")
    assert client.post("/api/v1/claims/preset/apollo_genuine/dispatch-voucher", headers=hosp_hdrs).status_code == 403
    assert client.get("/api/v1/hcx/database/summary", headers=hosp_hdrs).status_code == 403

    # HCX JWS fail-closed: junk, alg=none, short signature all rejected
    assert hcx_adapter.verify_hcx_signature("hacker.forged.payload")["is_valid"] is False
    none_hdr = base64.urlsafe_b64encode(b'{"alg":"none"}').rstrip(b"=").decode()
    pay = base64.urlsafe_b64encode(b'{"sub":"evil"}').rstrip(b"=").decode()
    sig = base64.urlsafe_b64encode(b"z" * 32).rstrip(b"=").decode()
    assert hcx_adapter.verify_hcx_signature(f"{none_hdr}.{pay}.{sig}")["is_valid"] is False

    # Valid HS256 cryptographic verification succeeds (with exp)
    import time
    exp_ts = int(time.time()) + 300
    secret = "hcx-test-secret"
    hs_hdr = base64.urlsafe_b64encode(b'{"alg":"HS256"}').rstrip(b"=").decode()
    hs_pay = base64.urlsafe_b64encode(json.dumps({"sub": "hcx", "exp": exp_ts}).encode()).rstrip(b"=").decode()
    signing_in = f"{hs_hdr}.{hs_pay}".encode("ascii")
    hs_sig = base64.urlsafe_b64encode(hmac.new(secret.encode(), signing_in, hashlib.sha256).digest()).rstrip(b"=").decode()
    assert hcx_adapter.verify_hcx_signature(f"{hs_hdr}.{hs_pay}.{hs_sig}", hmac_secret=secret)["crypto_verified"] is True

    # Unverified RS256, JWE, missing-exp HS256, and empty-secret HS256 must fail closed
    rs_hdr = base64.urlsafe_b64encode(b'{"alg":"RS256"}').rstrip(b"=").decode()
    assert hcx_adapter.verify_hcx_signature(f"{rs_hdr}.{hs_pay}.{sig}")["is_valid"] is False
    jwe_hdr = base64.urlsafe_b64encode(b'{"alg":"RSA-OAEP-256","enc":"A256GCM"}').rstrip(b"=").decode()
    assert hcx_adapter.verify_hcx_signature(f"{jwe_hdr}.abcdefgh.ijklmnop.qrstuvwx.yz123456")["is_valid"] is False
    assert hcx_adapter.verify_hcx_signature(f"{hs_hdr}.{pay}.{sig}", hmac_secret=secret)["is_valid"] is False
    assert hcx_adapter.verify_hcx_signature(f"{hs_hdr}.{hs_pay}.{hs_sig}", hmac_secret="")["is_valid"] is False

    # Invalid X-HCX-Signature on /claim/submit rejected with 401
    off_hdrs = _login_role("officer")
    bad_hcx = client.post(
        "/api/v1/hcx/claim/submit",
        headers={**off_hdrs, "X-HCX-Signature": "hacker.forged.payload"},
        json={"policy_number": "P1"},
    )
    assert bad_hcx.status_code == 401


def test_2_sqlite_connection_closure_and_persistent_dedup():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = os.path.join(tmpdir, "isolated.db")
        tdb = ClaimDatabase(db_path=db_file)
        tdb.record_claim_fingerprint({
            "fingerprint": "fp-persist-999",
            "person_event_key": "pe-persist-999",
            "policy_number": "POL-PERSIST-999",
            "submitted_at": "26-Nov-2026",
        })
        assert tdb.get_fingerprint("fp-persist-999") is not None
        assert len(tdb.get_claims_by_person_event("pe-persist-999")) == 1

        # Verify custom analytics aggregation works cleanly
        analytics = tdb.get_analytics_summary()
        assert analytics["total"] >= 5
        assert len(analytics["hospital_watchlist"]) >= 2

    # Persistent dedup works cleanly even after clearing RAM dicts
    dedup = ClaimDeduplicationEngine()
    _SUBMITTED_CLAIMS_REGISTRY.clear()
    _PERSON_EVENT_REGISTRY.clear()
    claim_db.delete_fingerprints_for_policies(["POL-DEDUP-RESTART-1"])
    try:
        c = {
            "policy_number": "POL-DEDUP-RESTART-1",
            "rohini_code": "8900012345678",
            "admission_date": "25-Dec-2026",
            "claimed_amount": 42000.0,
            "patient_name": "Restart Persistence Patient",
        }
        assert dedup.check_duplicate(c)["is_duplicate"] is False
        _SUBMITTED_CLAIMS_REGISTRY.clear()
        _PERSON_EVENT_REGISTRY.clear()
        res_after_restart = dedup.check_duplicate(c)
        assert res_after_restart["is_duplicate"] is True
    finally:
        claim_db.delete_fingerprints_for_policies(["POL-DEDUP-RESTART-1"])


def test_3_forensics_evasions_png_metadata_and_corrupt_pdf():
    with tempfile.TemporaryDirectory() as tmpdir:
        # 3A: Off-white #F4F4F0 whiteout patch + JPEG Q=68 on grainy scan must be caught
        base = np.full((600, 800, 3), 245, dtype=np.uint8)
        yy, xx = np.indices((600, 800), dtype=np.int64)
        grain = (((yy * 73856093) ^ (xx * 19349663) ^ ((yy + 17) * (xx + 31))) % 13) - 6
        noise = np.repeat(grain[:, :, None], 3, axis=2).astype(np.int16)
        arr = np.clip(base.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr)
        draw = ImageDraw.Draw(img)
        draw.rectangle([100, 200, 260, 235], fill=(244, 244, 240))
        draw.text((110, 210), "Rs. 48,000.00", fill=(20, 20, 20))
        q68_path = os.path.join(tmpdir, "offwhite_q68.jpg")
        img.save(q68_path, "JPEG", quality=68)

        f_eng = MultiModalForensicEngine()
        res_q68 = f_eng.analyze_document(q68_path)
        assert res_q68["tamper_detected"] is True
        assert res_q68["noise_metrics"]["anomalous_regions_count"] > 0

        # 3B: PNG Software tEXt Photoshop chunk caught
        png_path = os.path.join(tmpdir, "photoshop_png.png")
        meta = PngInfo()
        meta.add_text("Software", "Adobe Photoshop 2024 (Macintosh)")
        img.save(png_path, "PNG", pnginfo=meta)
        m_res = MetadataInspector().analyze(png_path)
        assert m_res["suspicious_editor_detected"] is True
        assert "Photoshop" in m_res["software"]

        # 3C: Corrupt PDF rejected cleanly by PDFProcessor + HTTP 400 at router
        corrupt_rejected = False
        try:
            pdf_processor.process_pdf(b"%PDF-1.4\nCORRUPT_GARBAGE")
        except ValueError:
            corrupt_rejected = True
        assert corrupt_rejected is True

        off_hdrs = _login_role("officer")
        r_corrupt = client.post(
            "/api/v1/forensics/analyze-upload",
            headers=off_hdrs,
            files={"file": ("corrupt.pdf", b"%PDF-1.4\nCORRUPT_GARBAGE", "application/pdf")},
        )
        assert r_corrupt.status_code == 400


def test_4_ocr_city_hospital_retention_and_discounts():
    ocr_lines = [
        {"text": "1. Mumbai Ambulance Charges Rs. 3,000.00", "box": {"x": 0, "y": 0, "width": 100, "height": 20}},
        {"text": "2. Fortis Consumable Kit Charges Rs. 1,500.00", "box": {"x": 0, "y": 30, "width": 100, "height": 20}},
        {"text": "3. Lab Tests CBC Panel Rs. 1,000.00", "box": {"x": 0, "y": 60, "width": 100, "height": 20}},
        {"text": "4. Special Discount Credit Rs. -500.00", "box": {"x": 0, "y": 90, "width": 100, "height": 20}},
        {"text": "FORTIS MEMORIAL HOSPITAL, CHENNAI", "box": {"x": 0, "y": 0, "width": 200, "height": 20}},
    ]
    parsed = table_extractor.extract_from_ocr_lines(ocr_lines)
    descs = [p["description"] for p in parsed]
    assert len(parsed) == 4, f"Expected all 4 billing rows (skipping hospital header), got: {descs}"
    assert any("Mumbai Ambulance" in d for d in descs)
    assert any("Fortis Consumable" in d for d in descs)
    disc_row = next(p for p in parsed if "Discount" in p["description"])
    assert disc_row["amount"] == -500.0
    assert disc_row["is_discount_credit"] is True


def test_5_adjudication_hcx_multipolicy_and_pdf_truth():
    # 5A: Co-surgery + 1% room breach must NEVER exceed 100% of secondary surgery amount
    adj_co = statutory_adjudication_engine.adjudicate_claim(
        {"id": "CO-1", "sum_insured": 500000.0, "claimed_amount": 84000.0, "policy_vintage_years": 4.0, "admission_date": "10-Nov-2026", "discharge_date": "12-Nov-2026", "diagnosis": "K35.80"},
        [
            {"s_no": 1, "description": "Suite Room Charges (2 Days)", "normalized_category": "ROOM_NURSING", "quantity": 2, "amount": 24000.0},
            {"s_no": 2, "description": "Primary Surgery Appendectomy", "normalized_category": "SURGERY_OT", "quantity": 1, "amount": 40000.0},
            {"s_no": 3, "description": "Secondary Surgery Hernia Repair", "normalized_category": "SURGERY_OT", "quantity": 1, "amount": 20000.0},
        ],
    )
    sec_line = adj_co["line_by_line_analysis"][2]
    assert sec_line["deduction_amount"] <= sec_line["billed_amount"]

    # 5B: room_tier_eligible key compatibility
    adj_tier = statutory_adjudication_engine.adjudicate_claim(
        {"id": "T-1", "sum_insured": 1000000.0, "claimed_amount": 16000.0, "room_tier_eligible": "GENERAL_WARD", "policy_vintage_years": 4.0},
        [{"s_no": 1, "description": "Deluxe Private Room (2 Days)", "normalized_category": "ROOM_NURSING", "quantity": 2, "amount": 16000.0}],
    )
    assert adj_tier["room_rent_proportional_adjudication"]["is_room_tier_downgraded"] is True
    assert adj_tier["financial_summary"]["net_admissible_amount"] == 4000.0

    # 5C: Critical Illness must NOT trigger on generic DISEASE without CI trigger
    mp_ci = multi_policy_engine.evaluate_multi_policy_payout(
        net_admissible_medical_bill=15000.0,
        applied_policies=[{"policy_number": "CI-999", "insurer_name": "HDFC Life", "policy_type": "CRITICAL_ILLNESS", "sum_insured": 2500000.0}],
        event_type="DISEASE",
    )
    assert mp_ci["total_compensation_across_policies"] == 0.0

    # 5D: HCX pipeline categorizes Gloves & Suite proportional penalty properly
    hcx_norm = hcx_adapter.parse_and_normalize({
        "sender_code": "H1", "recipient_code": "I1", "patient_id": "P1", "patient_name": "Test", "policy_number": "POL-HCX-NEW",
        "hospital_name": "Apollo", "rohini_code": "8900012345678", "treating_doctor_name": "Dr. S. K. Narayanan", "nmc_registration_number": "48921-TN",
        "admission_date": "10-Nov-2026", "discharge_date": "12-Nov-2026", "sum_insured": 500000.0, "total_claimed_amount": 53000.0,
        "items": [
            {"sequence": 1, "description": "Suite Room Rent (2 Days)", "category": "ROOM_RENT", "quantity": 2, "unit_price": 10000.0, "total_amount": 20000.0},
            {"sequence": 2, "description": "Laparoscopic Appendectomy", "category": "SURGERY", "quantity": 1, "unit_price": 30000.0, "total_amount": 30000.0},
            {"sequence": 3, "description": "Surgical Gloves & Sanitizer", "category": "PHARMACY", "quantity": 1, "unit_price": 3000.0, "total_amount": 3000.0},
        ],
    })
    adj_hcx = statutory_adjudication_engine.adjudicate_claim(hcx_norm["claim_data"], hcx_norm["line_items"])
    assert adj_hcx["financial_summary"]["consumables_deductions"] == 3000.0
    assert adj_hcx["room_rent_proportional_adjudication"]["associated_charges_proportional_deduction"] > 0

    # 5E: Safe formatted currency string + negation-aware exclusion
    adj_str = statutory_adjudication_engine.adjudicate_claim(
        {"claimed_amount": "Rs. 50,000.00", "sum_insured": "500,000", "diagnosis": "K35.80", "clinical_notes": "Patient denies alcohol use; non-alcoholic."},
        [{"s_no": 1, "description": "Laparoscopic Appendectomy", "normalized_category": "SURGERY_OT", "quantity": 1, "amount": 50000.0}],
    )
    assert adj_str["hard_rejection_reasons"] == []
    assert adj_str["financial_summary"]["net_admissible_amount"] == 50000.0

    # 5F: Settlement PDF on rejected <3yr policy reflects REJECTED & <36m & 38 pathways
    pdf_bytes = settlement_letter_generator.generate_pdf(
        {"patient_name": "Reject Case", "policy_number": "POL-REJ", "policy_vintage_years": 0.5, "claimed_amount": 80000.0},
        {
            "hard_rejection_reasons": ["WAITING_PERIOD_30D_EXCLUSION"],
            "section_45_moratorium": {"is_incontestable": False, "policy_vintage_years": 0.5},
            "financial_summary": {"total_billed_amount": 80000.0, "total_deductions": 80000.0, "net_admissible_amount": 0.0},
        },
        voucher_id="REJECTED-NO-VOUCHER",
    )
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    txt = doc[0].get_text("text")
    doc.close()
    assert "APPROVED & DISPATCHED" not in txt
    assert "REJECTED / ON HOLD" in txt
    assert "exceeds 36 months" not in txt
    assert "Rejection Basis: WAITING_PERIOD_30D_EXCLUSION" in txt

    # Clean approval PDF states 38 inpatient pathways and APPROVED status
    clean_pdf = settlement_letter_generator.generate_pdf(
        {"patient_name": "Clean Case", "policy_number": "POL-CLN", "policy_vintage_years": 4.2, "claimed_amount": 50000.0},
        {
            "hard_rejection_reasons": [],
            "section_45_moratorium": {"is_incontestable": True, "policy_vintage_years": 4.2},
            "financial_summary": {"total_billed_amount": 50000.0, "total_deductions": 0.0, "net_admissible_amount": 50000.0},
        },
        voucher_id="ICL-CLN-001",
    )
    clean_doc = fitz.open(stream=clean_pdf, filetype="pdf")
    clean_txt = clean_doc[0].get_text("text")
    clean_doc.close()
    assert "38 inpatient pathways" in clean_txt
    assert "Status: APPROVED & DISPATCHED" in clean_txt


def test_6_workflow_transition_and_rejected_dispatch_guard():
    off_hdrs = _login_role("officer")
    # Cannot approve custom/rejected ₹0 claim
    bad_disp = client.post(
        "/api/v1/claims/dispatch-custom-voucher",
        headers=off_hdrs,
        json={"claim_data": {"patient_name": "Rej"}, "adjudication_data": {"hard_rejection_reasons": ["EXCLUSION"], "financial_summary": {"net_admissible_amount": 0.0}}},
    )
    assert bad_disp.status_code == 400

    # Oversized upload rejected cleanly with 413
    oversized = b"A" * (MAX_UPLOAD_BYTES + 1024)
    r_big = client.post(
        "/api/v1/forensics/analyze-upload",
        headers=off_hdrs,
        files={"file": ("huge.jpg", oversized, "image/jpeg")},
    )
    assert r_big.status_code == 413

    # Workflow transition persists in SQLite & reverts cleanly
    orig = client.get("/api/v1/hcx/claims/HCX-CLAIM-2026-002", headers=off_hdrs).json()["claim"]
    r_tr = client.post(
        "/api/v1/hcx/claims/HCX-CLAIM-2026-002/transition",
        headers=off_hdrs,
        json={"action": "QUERY", "notes": "Red-Team transition persistence check"},
    )
    assert r_tr.status_code == 200
    assert r_tr.json()["new_status"] == "QUERIED"
    after = client.get("/api/v1/hcx/claims/HCX-CLAIM-2026-002", headers=off_hdrs).json()["claim"]
    assert after["status"] == "QUERIED"
    # Restore original status
    claim_db.transition_claim_status(
        "HCX-CLAIM-2026-002",
        orig.get("status", "ADJUDICATED_WITH_CUTS"),
        orig.get("pipeline_decision", "APPROVED_WITH_STATUTORY_CUTS"),
        "test_restore",
        "Restored post test",
        voucher_id=orig.get("voucher_id"),
    )


def test_7_deep_security_hardening():
    _rate_limit_store.clear()
    clear_login_failures()

    # 7A: Security response headers present & 7 authorized whitelist users active (legacy retired)
    r_health = client.get("/health")
    assert r_health.headers.get("X-Content-Type-Options") == "nosniff"
    assert r_health.headers.get("X-Frame-Options") == "DENY"

    whitelist = claim_db.list_users_public()
    assert len(whitelist) == 7
    assert {u["user_id"] for u in whitelist} == {
        "USR-OFF-001", "USR-SIU-002", "USR-HSP-003", "USR-ADM-004",
        "USR-OFF-005", "USR-SIU-006", "USR-HSP-007",
    }
    legacy_attempt = client.post("/api/v1/auth/login", json={"email": "meera.nair@intelliclaim.in", "password": "legacy-check"})
    assert legacy_attempt.status_code == 401

    # 7B: Cross-hospital IDOR & ROHINI spoofing blocked (403 Forbidden)
    hosp_hdrs = _login_role("hospital")
    # Own facility claim (Apollo 8900012345678) allowed
    assert client.get("/api/v1/hcx/claims/HCX-CLAIM-2026-001", headers=hosp_hdrs).status_code == 200
    assert client.get("/api/v1/hcx/claim/status/HCX-CLAIM-2026-001", headers=hosp_hdrs).status_code == 200
    assert client.get("/api/v1/hcx/claims/HCX-CLAIM-2026-001/line-items", headers=hosp_hdrs).status_code == 200
    # Foreign facility claim (City Care 8900000000001) blocked on all single-claim lookups
    assert client.get("/api/v1/hcx/claims/HCX-CLAIM-2026-003", headers=hosp_hdrs).status_code == 403
    assert client.get("/api/v1/hcx/claim/status/HCX-CLAIM-2026-003", headers=hosp_hdrs).status_code == 403
    assert client.get("/api/v1/hcx/claims/HCX-CLAIM-2026-003/line-items", headers=hosp_hdrs).status_code == 403
    # Hospital inbox summary counts scoped solely to own ROHINI code
    inbox = client.get("/api/v1/hcx/claims/inbox", headers=hosp_hdrs).json()
    assert inbox["summary"]["total"] == len(inbox["claims"])
    assert all(c["rohini_code"] == "8900012345678" for c in inbox["claims"])
    # Hospital cannot submit HCX claim under foreign ROHINI
    r_spoof = client.post(
        "/api/v1/hcx/claim/submit",
        headers=hosp_hdrs,
        json={"policy_number": "STAR-HLT-9821482", "rohini_code": "8900000000001", "total_claimed_amount": 10000},
    )
    assert r_spoof.status_code == 403

    # 7C: Server-side JWT logout revocation immediately kills captured Bearer token
    off_hdrs = _login_role("officer")
    assert client.get("/api/v1/auth/me", headers=off_hdrs).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=off_hdrs).status_code == 200
    assert client.get("/api/v1/auth/me", headers=off_hdrs).status_code == 401
    assert client.get("/api/v1/claims/presets", headers=off_hdrs).status_code == 401

    # 7D: Login brute-force lockout triggers 429 after 5 failed attempts
    clear_login_failures()
    siu_email, _ = get_test_credentials("siu")
    for _ in range(5):
        bad = client.post("/api/v1/auth/login", json={"email": siu_email, "password": "wrong-password"})
        assert bad.status_code == 401
    locked = client.post("/api/v1/auth/login", json={"email": siu_email, "password": "wrong-password"})
    assert locked.status_code == 429
    assert "Retry-After" in locked.headers
    clear_login_failures()

    # 7E: Upload magic-bytes / extension check, PDF filename header sanitization, & DB voucher truth
    fresh_off = _login_role("officer")
    r_svg = client.post(
        "/api/v1/forensics/analyze-upload",
        headers=fresh_off,
        files={"file": ("evil.svg", b"<svg onload='alert(1)'/>", "image/svg+xml")},
    )
    assert r_svg.status_code == 400
    r_fakepdf = client.post(
        "/api/v1/forensics/analyze-upload",
        headers=fresh_off,
        files={"file": ("fake.pdf", b"NOT-A-REAL-PDF", "application/pdf")},
    )
    assert r_fakepdf.status_code == 400

    r_pdf = client.post(
        "/api/v1/claims/generate-settlement-letter",
        headers=fresh_off,
        json={"claim_data": {"policy_number": 'POL"\r\nX-Inject: 1/../../bad', "claimed_amount": 10000}},
    )
    assert r_pdf.status_code == 200
    disp = r_pdf.headers.get("Content-Disposition", "")
    assert "\r" not in disp and "\n" not in disp and "/" not in disp and ".." not in disp

    # Cannot forge approval on an already-rejected DB claim via dispatch-custom-voucher
    r_bypass = client.post(
        "/api/v1/claims/dispatch-custom-voucher",
        headers=fresh_off,
        json={
            "workflow_id": "HCX-CLAIM-2026-004",
            "claim_data": {"workflow_id": "HCX-CLAIM-2026-004"},
            "adjudication_data": {"hard_rejection_reasons": [], "financial_summary": {"net_admissible_amount": 88000.0}},
        },
    )
    assert r_bypass.status_code == 400

    # 7F: HCX JTI replay blocked (forged sig does NOT poison jti!) & production weak secret fails closed
    import time
    jti_secret = "hcx-replay-secret"
    j_hdr = base64.urlsafe_b64encode(b'{"alg":"HS256"}').rstrip(b"=").decode()
    j_pay = base64.urlsafe_b64encode(json.dumps({"jti": "hcx-unique-jti-001", "iss": "HOSP-1", "exp": int(time.time()) + 300}).encode()).rstrip(b"=").decode()
    j_sig = base64.urlsafe_b64encode(hmac.new(jti_secret.encode(), f"{j_hdr}.{j_pay}".encode("ascii"), hashlib.sha256).digest()).rstrip(b"=").decode()
    forged_sig = base64.urlsafe_b64encode(b"f" * 32).rstrip(b"=").decode()
    jws_tok = f"{j_hdr}.{j_pay}.{j_sig}"
    with claim_db._get_connection() as conn:
        conn.execute("DELETE FROM hcx_replay_guard WHERE jti = 'hcx-unique-jti-001'")
        conn.commit()
    assert hcx_adapter.verify_hcx_signature(f"{j_hdr}.{j_pay}.{forged_sig}", hmac_secret=jti_secret)["is_valid"] is False
    assert hcx_adapter.verify_hcx_signature(jws_tok, hmac_secret=jti_secret)["is_valid"] is True
    assert hcx_adapter.verify_hcx_signature(jws_tok, hmac_secret=jti_secret)["is_valid"] is False

    old_env = os.environ.get("APP_ENV")
    old_secret = os.environ.get("AUTH_SECRET_KEY")
    try:
        os.environ["APP_ENV"] = "production"
        os.environ.pop("AUTH_SECRET_KEY", None)
        raised = False
        try:
            get_auth_secret_key()
        except RuntimeError:
            raised = True
        assert raised is True
    finally:
        if old_env is None:
            os.environ.pop("APP_ENV", None)
        else:
            os.environ["APP_ENV"] = old_env
        if old_secret is not None:
            os.environ["AUTH_SECRET_KEY"] = old_secret


def test_8_multi_role_workflows_and_admin_governance():
    off_hdrs = _login_role("officer")
    siu_hdrs = _login_role("siu")
    hosp_hdrs = _login_role("hospital")
    adm_hdrs = _login_role("admin")

    # 8A: Escalated workflow blocks Officer direct APPROVE until SIU clears
    r_block = client.post(
        "/api/v1/hcx/claims/HCX-CLAIM-2026-004/transition",
        headers=off_hdrs,
        json={"action": "APPROVE", "notes": "Attempting blocked direct approval"},
    )
    assert r_block.status_code == 400

    # 8B: Query -> Hospital Clarification Reply -> Audit Trail -> Officer Line Adjustment -> SIU Clear/Fraud on disposable claim
    wf_test = "WF-ROLE-LOOP-9001"
    claim_db.save_claim({
        "workflow_id": wf_test,
        "correlation_id": "CORR-LOOP-9001",
        "policy_number": "STAR-HLT-9821482",
        "patient_name": "Loop Test Patient",
        "hospital_name": "Apollo Hospitals Enterprise Ltd., Greams Road",
        "rohini_code": "8900012345678",
        "treating_doctor": "Dr. S. K. Narayanan (NMC: 48921-TN)",
        "billed_amount": 30000.0,
        "claimed_amount": 30000.0,
        "net_admissible_amount": 25000.0,
        "total_deductions": 5000.0,
        "pipeline_decision": "APPROVED_WITH_STATUTORY_CUTS",
        "status": "ADJUDICATED_WITH_CUTS",
        "line_items": [
            {"s_no": 1, "description": "Room Charges", "category": "ROOM_NURSING", "amount": 10000.0},
            {"s_no": 2, "description": "Lab Tests", "category": "INVESTIGATION", "amount": 20000.0},
        ],
        "statutory_adjudication": {
            "financial_summary": {"total_billed_amount": 30000.0, "total_deductions": 5000.0, "net_admissible_amount": 25000.0},
            "line_by_line_analysis": [
                {"s_no": 1, "description": "Room Charges", "category": "ROOM_NURSING", "billed_amount": 10000.0, "deduction_amount": 5000.0, "admissible_amount": 5000.0},
                {"s_no": 2, "description": "Lab Tests", "category": "INVESTIGATION", "billed_amount": 20000.0, "deduction_amount": 0.0, "admissible_amount": 20000.0},
            ],
        },
    })
    try:
        # Officer raises structured query
        r_q = client.post(
            f"/api/v1/hcx/claims/{wf_test}/transition",
            headers=off_hdrs,
            json={"action": "QUERY", "notes": "Need signed discharge sheet", "checklist": ["Discharge Summary"]},
        )
        assert r_q.status_code == 200 and r_q.json()["new_status"] == "QUERIED"

        # Foreign/other role cannot submit hospital REPLY
        assert client.post(
            f"/api/v1/hcx/claims/{wf_test}/transition",
            headers=off_hdrs,
            json={"action": "REPLY", "notes": "Spoof reply"},
        ).status_code == 403

        # Hospital desk submits clarification proof via multipart /reply
        r_rep = client.post(
            f"/api/v1/hcx/claims/{wf_test}/reply",
            headers=hosp_hdrs,
            data={"notes": "Signed discharge summary attached"},
            files={"file": ("clarification.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF", "application/pdf")},
        )
        assert r_rep.status_code == 200
        assert r_rep.json()["claim"]["status"] == "HOSPITAL_REPLIED"

        # Officer adjusts deductions & SQLite recalculates totals cleanly
        r_adj = client.post(
            f"/api/v1/hcx/claims/{wf_test}/adjust-lines",
            headers=off_hdrs,
            json={"adjustments": [{"s_no": 1, "deduction_amount": 2000.0, "officer_note": "Waived partial fee"}], "summary_note": "Clarification accepted"},
        )
        assert r_adj.status_code == 200
        assert r_adj.json()["claim"]["total_deductions"] == 2000.0
        assert r_adj.json()["claim"]["net_admissible_amount"] == 28000.0

        # Officer cannot issue CONFIRM_FRAUD or CLEAR_TO_OFFICER (SIU/Admin only)
        assert client.post(
            f"/api/v1/hcx/claims/{wf_test}/transition",
            headers=off_hdrs,
            json={"action": "CONFIRM_FRAUD", "notes": "Unauthorized"},
        ).status_code == 403

        # Officer cannot wipe DB via /claims/seed; admin force=True blocked without ALLOW_DB_RESET=true
        assert client.post("/api/v1/hcx/claims/seed", headers=off_hdrs).status_code == 403
        assert client.post("/api/v1/hcx/claims/seed?force=true", headers=adm_hdrs).status_code == 403

        # Entry gates: missing signed doc -> 400; mismatched identity on registered policy -> 422 (zero persistence)
        no_doc_res = client.post(
            "/api/v1/hcx/claim/submit",
            headers=hosp_hdrs,
            json={
                "workflow_id": wf_test,
                "policy_number": "STAR-HLT-9821482",
                "rohini_code": "8900012345678",
                "patient_id": "ABHA-NO-DOC-CHECK",
                "patient_name": "Amit Kumar",
                "total_claimed_amount": 1000.0,
                "items": [{"sequence": 1, "description": "Room Rent", "category": "ROOM_RENT", "quantity": 1, "unit_price": 1000.0, "total_amount": 1000.0}],
            },
        )
        assert no_doc_res.status_code == 400

        mismatch_res = client.post(
            "/api/v1/hcx/claim/submit",
            headers=hosp_hdrs,
            json={
                "workflow_id": wf_test,
                "policy_number": "STAR-HLT-9821482",
                "rohini_code": "8900012345678",
                "patient_id": "ABHA-MISMATCH-CHECK",
                "patient_name": "Different Person",
                "signed_doc_ref": "signed_claim_form.pdf",
                "total_claimed_amount": 1000.0,
                "items": [{"sequence": 1, "description": "Room Rent", "category": "ROOM_RENT", "quantity": 1, "unit_price": 1000.0, "total_amount": 1000.0}],
            },
        )
        assert mismatch_res.status_code == 422

        # Caller-supplied workflow_id cannot overwrite an existing claim (valid identity + signed doc)
        overwrite_res = client.post(
            "/api/v1/hcx/claim/submit",
            headers=hosp_hdrs,
            json={
                "workflow_id": wf_test,
                "policy_number": "STAR-HLT-9821482",
                "rohini_code": "8900012345678",
                "patient_id": "ABHA-OVERWRITE-CHECK",
                "patient_name": "Amit Kumar",
                "signed_doc_ref": "signed_claim_form.pdf",
                "total_claimed_amount": 1000.0,
                "items": [{"sequence": 1, "description": "Room Rent", "category": "ROOM_RENT", "quantity": 1, "unit_price": 1000.0, "total_amount": 1000.0}],
            },
        )
        assert overwrite_res.status_code == 200
        new_wf_id = overwrite_res.json()["adjudication_summary"]["workflow_id"]
        assert new_wf_id != wf_test
        assert claim_db.get_claim(wf_test)["patient_name"] == "Loop Test Patient"
        with claim_db._get_connection() as conn:
            conn.execute("DELETE FROM hcx_claims WHERE workflow_id = ?", (new_wf_id,))
            conn.commit()
        claim_db.delete_fingerprints_for_person_event(
            ClaimDeduplicationEngine._compute_person_event_key("ABHA-OVERWRITE-CHECK", "8900012345678", "12-Nov-2026")
        )

        # Escalate -> CLEAR_TO_OFFICER (valid only from ESCALATED) -> CONFIRM_FRAUD
        r_esc = client.post(
            f"/api/v1/hcx/claims/{wf_test}/transition",
            headers=off_hdrs,
            json={"action": "ESCALATE", "notes": "Suspicious invoice"},
        )
        assert r_esc.status_code == 200 and r_esc.json()["new_status"] == "ESCALATED"

        # Line adjustment and dispatch-custom-voucher must be blocked while ESCALATED
        assert client.post(
            f"/api/v1/hcx/claims/{wf_test}/adjust-lines",
            headers=off_hdrs,
            json={"adjustments": [{"s_no": 1, "deduction_amount": 0.0}], "summary_note": "Bypass attempt"},
        ).status_code == 400
        assert client.post(
            "/api/v1/claims/dispatch-custom-voucher",
            headers=off_hdrs,
            json={"workflow_id": wf_test, "claim_data": {"workflow_id": wf_test}},
        ).status_code == 400

        r_clr = client.post(
            f"/api/v1/hcx/claims/{wf_test}/transition",
            headers=siu_hdrs,
            json={"action": "CLEAR_TO_OFFICER", "notes": "Scan genuine"},
        )
        assert r_clr.status_code == 200 and r_clr.json()["new_status"] == "UNDER_REVIEW"

        r_frd = client.post(
            f"/api/v1/hcx/claims/{wf_test}/transition",
            headers=siu_hdrs,
            json={"action": "CONFIRM_FRAUD", "notes": "Confirmed tampered invoice"},
        )
        assert r_frd.status_code == 200
        assert r_frd.json()["new_status"] == "REJECTED"
        assert r_frd.json()["claim"]["net_admissible_amount"] == 0.0
        assert any("SIU_CONFIRMED_FORGERY" in r for r in (r_frd.json()["claim"].get("statutory_adjudication") or {}).get("hard_rejection_reasons", []))

        # Post-CONFIRM_FRAUD bypasses must ALL be blocked
        assert client.post(
            f"/api/v1/hcx/claims/{wf_test}/adjust-lines",
            headers=off_hdrs,
            json={"adjustments": [{"s_no": 1, "deduction_amount": 0.0}], "summary_note": "Resurrect rejected"},
        ).status_code == 400
        assert client.post(
            f"/api/v1/hcx/claims/{wf_test}/transition",
            headers=off_hdrs,
            json={"action": "APPROVE", "notes": "Approve rejected"},
        ).status_code == 400
        assert client.post(
            "/api/v1/claims/dispatch-custom-voucher",
            headers=off_hdrs,
            json={"workflow_id": wf_test, "claim_data": {"workflow_id": wf_test}},
        ).status_code == 400

        # Chronological audit trail recorded all stages
        trail = client.get(f"/api/v1/hcx/claims/{wf_test}/audit-trail", headers=off_hdrs).json()["events"]
        stages = [e["stage"] for e in trail]
        assert "OFFICER_QUERIED" in stages and "HOSPITAL_REPLIED" in stages and "SIU_CONFIRMED_FRAUD" in stages

        # 8C: SIU Intelligence & Ombudsman PDF Dossier
        assert client.get("/api/v1/hcx/siu/intelligence", headers=hosp_hdrs).status_code == 403
        intel = client.get("/api/v1/hcx/siu/intelligence", headers=siu_hdrs).json()
        assert intel["status"] == "success" and intel["flagged_count"] >= 1

        omb_pdf = client.post(
            "/api/v1/forensics/ombudsman-dossier",
            headers=siu_hdrs,
            json={
                "claim_data": {"patient_name": "Loop Test Patient", "policy_number": "STAR-HLT-9821482", "claimed_amount": 30000.0},
                "forensic_result": {"overall_fraud_risk": "TAMPERING_CONFIRMED", "composite_confidence": 0.92, "flagged_reasons": ["ELA anomaly detected"]},
            },
        )
        assert omb_pdf.status_code == 200 and omb_pdf.content.startswith(b"%PDF")

        # 8D: Admin Governance RBAC (Officer/SIU/Hospital blocked with 403, Admin 200)
        assert client.get("/api/v1/admin/users", headers=off_hdrs).status_code == 403
        assert client.get("/api/v1/admin/users", headers=siu_hdrs).status_code == 403
        adm_users = client.get("/api/v1/admin/users", headers=adm_hdrs).json()
        assert adm_users["count"] == 7

        assert client.get("/api/v1/admin/registries", headers=adm_hdrs).status_code == 200
        assert client.get("/api/v1/admin/audit-logs", headers=adm_hdrs).status_code == 200
    finally:
        with claim_db._get_connection() as conn:
            conn.execute("DELETE FROM hcx_claims WHERE workflow_id = ?", (wf_test,))
            conn.commit()


if __name__ == "__main__":
    test_1_auth_rbac_and_hcx_crypto_hardening()
    test_2_sqlite_connection_closure_and_persistent_dedup()
    test_3_forensics_evasions_png_metadata_and_corrupt_pdf()
    test_4_ocr_city_hospital_retention_and_discounts()
    test_5_adjudication_hcx_multipolicy_and_pdf_truth()
    test_6_workflow_transition_and_rejected_dispatch_guard()
    test_7_deep_security_hardening()
    test_8_multi_role_workflows_and_admin_governance()
    print("ALL RED-TEAM REGRESSION TESTS PASSED!")
