"""
IntelliClaim - Official Statutory Adjudication & Settlement Letter Generator
=============================================================================
Generates official, print-ready 1-page A4 PDF settlement letters containing:
1. Insurer & TPA corporate header with IRDAI regulatory citations.
2. Patient, Policy, Hospital ROHINI, and Clinical ICD-10 particulars.
3. Itemized statutory tariff deductions table (1% Room Rent, Proportional scaling).
4. Section 45 incontestability confirmation.
5. Official Cashless Pre-Auth Voucher and digital authorization timestamp.
"""

import io
import datetime
import uuid
from typing import Dict, Any, List, Optional, Tuple

from backend.app.services.adjudication.clinical_correlator import ICD10_CLINICAL_PATHWAYS, _safe_float

try:
    import fitz  # PyMuPDF
    HAS_FITZ = True
except Exception:
    HAS_FITZ = False

from PIL import Image, ImageDraw, ImageFont


class SettlementLetterGenerator:
    """Generates official legal settlement authorization letters in PDF format."""

    def generate_pdf(self, claim_data: Dict[str, Any], adjudication_data: Optional[Dict[str, Any]] = None, voucher_id: Optional[str] = None) -> bytes:
        """
        Builds a high-resolution, vector-crisp A4 settlement letter PDF.
        Falls back to PIL-to-PDF if PyMuPDF C-extensions are restricted.
        """
        if HAS_FITZ:
            try:
                return self._generate_with_fitz(claim_data, adjudication_data, voucher_id)
            except Exception as e:
                print(f"[WARN] fitz PDF generation failed ({e}), using image fallback")
        return self._generate_with_pil(claim_data, adjudication_data, voucher_id)

    @staticmethod
    def _pdf_safe_text(value: Any, default: str = "Not provided", max_len: int = 96) -> str:
        """Sanitizes text for Latin-1 built-in PDF fonts: strips newlines (prevents visual spoofing) & renders ₹ cleanly as Rs."""
        raw = str(value).strip() if value is not None else ""
        if not raw:
            raw = default
        cleaned = (
            raw.replace("\r", " ")
            .replace("\n", " ")
            .replace("\t", " ")
            .replace("₹", "Rs. ")
            .replace("—", "-")
            .replace("–", "-")
            .replace("•", "|")
        )
        cleaned = " ".join(cleaned.split())
        # Keep printable ASCII / Latin-1 characters cleanly so Helvetica never renders blank boxes
        cleaned = "".join(ch if 32 <= ord(ch) <= 255 else " " for ch in cleaned)
        return cleaned[:max_len]

    @staticmethod
    def _load_pil_fonts() -> Tuple[Any, Any]:
        """Loads a legible TrueType or scalable default font for Pillow PDF fallbacks."""
        for fname in ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
            try:
                return ImageFont.truetype(fname, 24), ImageFont.truetype(fname, 19)
            except Exception:
                continue
        try:
            return ImageFont.load_default(size=22), ImageFont.load_default(size=18)
        except TypeError:
            fallback = ImageFont.load_default()
            return fallback, fallback

    @classmethod
    def _resolve_settlement_status(
        cls,
        claim_data: Dict[str, Any],
        adjudication_data: Optional[Dict[str, Any]],
        voucher_id: Optional[str],
    ) -> Dict[str, Any]:
        """Derives truthful financial determination and workflow status (never prints APPROVED for held/queried/escalated claims)."""
        claimed = max(0.0, _safe_float(claim_data.get("claimed_amount", claim_data.get("billed_amount", 0.0)), 0.0))
        fin = adjudication_data.get("financial_summary", {}) if adjudication_data else {}
        admissible = max(0.0, _safe_float(fin.get("net_admissible_amount", claim_data.get("net_admissible_amount", claimed)), 0.0))
        deductions = max(0.0, _safe_float(fin.get("total_deductions", claim_data.get("total_deductions", 0.0)), 0.0))
        hard_rejects = (adjudication_data or {}).get("hard_rejection_reasons", []) or []

        claim_status = str(claim_data.get("status") or "").strip().upper()
        pipeline_decision = str(
            claim_data.get("pipeline_decision")
            or (adjudication_data or {}).get("pipeline_decision")
            or ""
        ).strip().upper()
        forensic_tamper = bool(
            (claim_data.get("forensic_summary") or {}).get("tamper_detected")
            or ((adjudication_data or {}).get("forensic_summary") or {}).get("tamper_detected")
        )
        siu_cleared = str(claim_data.get("siu_verdict") or "").strip().upper() == "CLEARED_FALSE_ALARM"

        rejected_statuses = {"REJECTED", "AUTO_REJECTED", "DENIED", "CANCELLED", "TAMPERING_CONFIRMED"}
        hold_statuses = {
            "QUERIED", "ON_HOLD", "ESCALATED", "UNDER_REVIEW", "PENDING",
            "PENDING_REVIEW", "HOSPITAL_REPLIED", "ADJUDICATED_WITH_CUTS",
            "SUSPICIOUS_REQUIRES_REVIEW",
        }
        blocked_decision_tokens = (
            "REJECTED", "AUTO_REJECTED", "ESCALATED", "SIU_CONFIRMED",
            "INELIGIBLE", "HOLD_", "QUERIED", "PENDING",
            "TAMPERING_CONFIRMED", "SUSPICIOUS",
        )

        is_rejected = (
            bool(hard_rejects)
            or admissible <= 0.0
            or claim_status in rejected_statuses
            or "REJECT" in pipeline_decision
            or "TAMPERING_CONFIRMED" in pipeline_decision
        )
        is_on_hold = (not is_rejected) and (
            claim_status in hold_statuses
            or any(tok in pipeline_decision for tok in blocked_decision_tokens)
            or (forensic_tamper and not siu_cleared)
        )

        if is_rejected:
            default_voucher = "REJECTED-NO-VOUCHER"
        elif is_on_hold:
            default_voucher = "PENDING-VERIFICATION"
        else:
            default_voucher = f"ICL-AUTH-HCX-{uuid.uuid4().hex[:8].upper()}"

        voucher = cls._pdf_safe_text(
            voucher_id or claim_data.get("voucher_id") or default_voucher,
            default=default_voucher,
            max_len=48,
        )

        if is_rejected:
            status_txt = "Status: REJECTED / ON HOLD - STATUTORY REVIEW OR EXCLUSION TRIGGERED"
            status_col = (0.75, 0.1, 0.1)
            pil_col = (180, 30, 30)
        elif is_on_hold:
            state_lbl = cls._pdf_safe_text(claim_status or pipeline_decision or "ON_HOLD", "ON_HOLD", 28)
            status_txt = f"Status: ON HOLD / PENDING REVIEW ({state_lbl}) - NOT DISPATCHED"
            status_col = (0.75, 0.35, 0.0)
            pil_col = (180, 95, 0)
        elif deductions > 0:
            status_txt = "Status: APPROVED WITH STATUTORY DEDUCTIONS (IRDAI 1-HOUR MANDATE)"
            status_col = (0.7, 0.4, 0.0)
            pil_col = (0, 120, 70)
        else:
            status_txt = "Status: APPROVED & DISPATCHED TO HOSPITAL DESK (IRDAI 1-HOUR MANDATE)"
            status_col = (0.0, 0.5, 0.2)
            pil_col = (0, 130, 50)

        return {
            "claimed": claimed,
            "admissible": admissible,
            "deductions": deductions,
            "hard_rejects": hard_rejects,
            "is_rejected": is_rejected,
            "is_on_hold": is_on_hold,
            "is_not_approved": is_rejected or is_on_hold,
            "voucher": voucher,
            "status_txt": status_txt,
            "status_col": status_col,
            "pil_col": pil_col,
        }

    def _generate_with_fitz(self, claim_data: Dict[str, Any], adjudication_data: Optional[Dict[str, Any]] = None, voucher_id: Optional[str] = None) -> bytes:
        """Renders vector A4 PDF using PyMuPDF (fitz)."""
        doc = fitz.open()
        try:
            page = doc.new_page(width=595.3, height=841.9)  # standard A4 portrait points

            st = self._resolve_settlement_status(claim_data, adjudication_data, voucher_id)
            claimed = st["claimed"]
            admissible = st["admissible"]
            deductions = st["deductions"]
            hard_rejects = st["hard_rejects"]
            is_rejected = st["is_rejected"]
            is_not_approved = st["is_not_approved"]
            voucher = st["voucher"]

            sec45 = (adjudication_data or {}).get("section_45_moratorium", {})
            raw_v = sec45.get("policy_vintage_years")
            if raw_v is None:
                raw_v = claim_data.get("policy_vintage_years")
            has_vintage = raw_v is not None and str(raw_v).strip() != ""
            vintage = _safe_float(raw_v, 0.0) if has_vintage else 0.0
            is_incontestable = bool(sec45.get("is_incontestable", has_vintage and vintage >= 5.0))
            pathway_count = len(ICD10_CLINICAL_PATHWAYS)

            date_str = datetime.datetime.now().strftime("%d-%b-%Y")

            # 1. Header Banner
            banner_rect = fitz.Rect(36, 36, 559, 105)
            page.draw_rect(banner_rect, color=(0.31, 0.31, 1.0), fill=(0.95, 0.96, 1.0), width=1.5)
            page.insert_text((50, 62), "INTELLICLAIM HEALTH ASSURANCE TPA", fontsize=16, fontname="helv", color=(0.1, 0.1, 0.5))
            page.insert_text((50, 78), "Official Statutory Pre-Authorization & Cashless Settlement Letter", fontsize=11, fontname="helv", color=(0.2, 0.2, 0.2))
            page.insert_text((50, 94), f"ABDM HCX Gateway v1.2  |  Ref: {voucher}  |  Date: {date_str}", fontsize=9, fontname="helv", color=(0.4, 0.4, 0.4))

            # 2. Patient & Policy Particulars Box (no fabricated Amit Kumar / Apollo defaults)
            part_rect = fitz.Rect(36, 115, 559, 210)
            page.draw_rect(part_rect, color=(0.85, 0.83, 0.80), fill=(0.98, 0.98, 0.96), width=1.0)
            page.insert_text((48, 132), "PATIENT & POLICY INFORMATION", fontsize=10, fontname="helv", color=(0.2, 0.2, 0.2))

            p_name = self._pdf_safe_text(claim_data.get("patient_name"), "Not provided", 32)
            p_num = self._pdf_safe_text(claim_data.get("policy_number"), "Not provided", 32)
            h_name = self._pdf_safe_text(claim_data.get("hospital_name"), "Not provided", 32)
            rohini = self._pdf_safe_text(claim_data.get("rohini_code"), "Not provided", 28)
            doc_name = self._pdf_safe_text(claim_data.get("treating_doctor"), "Not provided", 32)
            diag = self._pdf_safe_text(claim_data.get("diagnosis"), "Not provided", 32)

            page.insert_text((48, 150), f"Insured Patient  : {p_name}", fontsize=9, fontname="helv")
            page.insert_text((310, 150), f"Policy Number : {p_num}", fontsize=9, fontname="helv")
            page.insert_text((48, 168), f"Hospital Facility : {h_name}", fontsize=9, fontname="helv")
            page.insert_text((310, 168), f"ROHINI Code   : {rohini}", fontsize=9, fontname="helv")
            page.insert_text((48, 186), f"Treating Clinician: {doc_name}", fontsize=9, fontname="helv")
            page.insert_text((310, 186), f"Diagnosis     : {diag}", fontsize=9, fontname="helv")

            # 3. Itemized Settlement Table
            tbl_top = 225
            page.draw_rect(fitz.Rect(36, tbl_top, 559, tbl_top + 22), color=(0.85, 0.83, 0.80), fill=(0.92, 0.92, 0.90))
            page.insert_text((45, tbl_top + 15), "BILLING COMPONENT", fontsize=9, fontname="helv", color=(0.2, 0.2, 0.2))
            page.insert_text((240, tbl_top + 15), "CLAIMED (INR)", fontsize=9, fontname="helv", color=(0.2, 0.2, 0.2))
            page.insert_text((345, tbl_top + 15), "DEDUCTIONS (INR)", fontsize=9, fontname="helv", color=(0.2, 0.2, 0.2))
            page.insert_text((455, tbl_top + 15), "ADMISSIBLE (INR)", fontsize=9, fontname="helv", color=(0.2, 0.2, 0.2))

            raw_lines = (adjudication_data or {}).get("line_by_line_analysis") or []
            rows: List[tuple] = []
            if raw_lines:
                for item in raw_lines[:6]:
                    desc = self._pdf_safe_text(item.get("description"), "Hospital Line Item", 34)
                    b_amt = float(item.get("billed_amount", 0.0) or 0.0)
                    d_amt = float(item.get("deduction_amount", 0.0) or 0.0)
                    a_amt = float(item.get("admissible_amount", max(0.0, b_amt - d_amt)) or 0.0)
                    rows.append((desc, b_amt, d_amt, a_amt))
                if len(raw_lines) > 6:
                    rest = raw_lines[6:]
                    b_rest = sum(float(r.get("billed_amount", 0.0) or 0.0) for r in rest)
                    d_rest = sum(float(r.get("deduction_amount", 0.0) or 0.0) for r in rest)
                    a_rest = sum(float(r.get("admissible_amount", 0.0) or 0.0) for r in rest)
                    rows.append((f"+ {len(rest)} additional itemized row(s)", b_rest, d_rest, a_rest))
            else:
                rows = [
                    ("Consolidated Inpatient Medical Charges", claimed, deductions, admissible),
                ]

            curr_y = tbl_top + 22
            for title, b_amt, d_amt, a_amt in rows:
                page.draw_rect(fitz.Rect(36, curr_y, 559, curr_y + 24), color=(0.9, 0.9, 0.9), width=0.5)
                page.insert_text((45, curr_y + 16), title, fontsize=8.5, fontname="helv")
                page.insert_text((250, curr_y + 16), f"{b_amt:,.2f}", fontsize=9, fontname="helv")
                page.insert_text((360, curr_y + 16), f"{d_amt:,.2f}", fontsize=9, fontname="helv", color=(0.7, 0.1, 0.1) if d_amt > 0 else (0.4, 0.4, 0.4))
                page.insert_text((465, curr_y + 16), f"{a_amt:,.2f}", fontsize=9, fontname="helv", color=(0.7, 0.1, 0.1) if is_rejected else (0.0, 0.5, 0.2))
                curr_y += 24

            # Total Bar
            page.draw_rect(fitz.Rect(36, curr_y, 559, curr_y + 28), color=(0.85, 0.2, 0.2) if is_not_approved else (0.31, 0.31, 1.0), fill=(1.0, 0.95, 0.95) if is_not_approved else (0.95, 0.96, 1.0), width=1.0)
            page.insert_text((45, curr_y + 18), "NET ADMISSIBLE CLAIM DETERMINATION" if is_not_approved else "NET CASHLESS PRE-AUTHORIZED TOTAL", fontsize=10, fontname="helv", color=(0.6, 0.1, 0.1) if is_not_approved else (0.1, 0.1, 0.5))
            page.insert_text((245, curr_y + 18), f"Rs. {claimed:,.2f}", fontsize=10, fontname="helv")
            page.insert_text((350, curr_y + 18), f"-Rs. {deductions:,.2f}", fontsize=10, fontname="helv", color=(0.7, 0.1, 0.1))
            page.insert_text((455, curr_y + 18), f"Rs. {admissible:,.2f}", fontsize=11, fontname="helv", color=(0.7, 0.1, 0.1) if is_rejected else (0.0, 0.5, 0.2))

            # 4. Statutory Legal Disclosures (Fact-driven, aligned with IRDAI 2024 5-Year Health Moratorium)
            disc_y = curr_y + 36
            page.draw_rect(fitz.Rect(36, disc_y, 559, disc_y + 118), color=(0.9, 0.85, 0.75), fill=(0.99, 0.98, 0.94), width=1.0)
            page.insert_text((48, disc_y + 18), "STATUTORY & REGULATORY ADJUDICATION DISCLOSURE", fontsize=9, fontname="helv", color=(0.5, 0.3, 0.0))

            room_adj = (adjudication_data or {}).get("room_rent_proportional_adjudication", {})
            if room_adj.get("is_room_limit_breached"):
                c1 = f"1. IRDAI Room Rent Cap: Billed rate Rs. {room_adj.get('billed_daily_rate', 0):,.0f}/day exceeded eligible Rs. {room_adj.get('eligible_daily_room_limit', 0):,.0f}/day;"
                c2 = f"   proportional scaling ({round((1 - float(room_adj.get('proportional_factor', 1.0))) * 100, 1)}%) applied per Ombudsman Regulations."
            else:
                c1 = "1. IRDAI Room Rent Cap: Room charges comply with policy room eligibility & daily limit."
                c2 = "   No proportional surgical/OT deduction applied."

            if is_incontestable:
                c3 = f"2. IRDAI 2024 Health Moratorium: Policy vintage ({vintage:.1f} yrs) >= 60 months; moratorium active."
            elif has_vintage:
                c3 = f"2. Policy Vintage & Waiting Clauses: Policy age is {vintage:.1f} yrs (< 60 months); standard review/waiting rules apply."
            else:
                c3 = "2. Policy Vintage: Not provided; verify policy start date manually before waiving waiting clauses."

            c4 = f"3. Clinical Correlation: Diagnosis checked against {pathway_count} inpatient pathways (ICD-10)."
            if hard_rejects:
                c4 = f"3. Rejection Basis: {self._pdf_safe_text(hard_rejects[0], 'Rule triggered', 88)}"

            page.insert_text((48, disc_y + 36), c1, fontsize=8, fontname="helv")
            page.insert_text((48, disc_y + 48), c2, fontsize=8, fontname="helv")
            page.insert_text((48, disc_y + 64), c3, fontsize=8, fontname="helv")
            page.insert_text((48, disc_y + 80), c4, fontsize=8, fontname="helv", color=(0.7, 0.1, 0.1) if hard_rejects else (0.2, 0.2, 0.2))

            # 5. Voucher & Signature Box
            sign_y = disc_y + 130
            page.draw_rect(fitz.Rect(36, sign_y, 559, sign_y + 80), color=(0.85, 0.83, 0.80), fill=(1.0, 1.0, 1.0), width=1.0)
            page.insert_text((48, sign_y + 22), "CLAIM DETERMINATION REFERENCE" if is_not_approved else "CASHLESS SETTLEMENT VOUCHER CODE", fontsize=9, fontname="helv", color=(0.4, 0.4, 0.4))
            page.insert_text((48, sign_y + 42), voucher, fontsize=13, fontname="helv", color=(0.75, 0.1, 0.1) if is_not_approved else (0.1, 0.1, 0.8))

            page.insert_text((48, sign_y + 60), st["status_txt"], fontsize=8, fontname="helv", color=st["status_col"])

            page.insert_text((360, sign_y + 22), "INTELLICLAIM AI CLAIMS COPILOT", fontsize=9, fontname="helv", color=(0.2, 0.2, 0.2))
            page.insert_text((360, sign_y + 42), "Digital Authentication Sign-off", fontsize=9, fontname="helv", color=(0.4, 0.4, 0.4))
            page.insert_text((360, sign_y + 60), f"Timestamp: {datetime.datetime.now().strftime('%d-%b-%Y %H:%M:%S')}", fontsize=8, fontname="helv")

            # Footer
            page.insert_text((160, 815), "System-generated under National Health Authority (NHA) ABDM HCX Guidelines.", fontsize=8, fontname="helv", color=(0.5, 0.5, 0.5))

            return doc.tobytes()
        finally:
            doc.close()

    def _generate_with_pil(self, claim_data: Dict[str, Any], adjudication_data: Optional[Dict[str, Any]] = None, voucher_id: Optional[str] = None) -> bytes:
        """Renders rasterized A4 PDF using Pillow when fitz C-library is restricted."""
        w, h = 1240, 1754  # A4 at 150 DPI
        img = Image.new("RGB", (w, h), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        font_hdr, font_body = self._load_pil_fonts()

        st = self._resolve_settlement_status(claim_data, adjudication_data, voucher_id)
        claimed = st["claimed"]
        admissible = st["admissible"]
        deductions = st["deductions"]
        is_not_approved = st["is_not_approved"]
        voucher = st["voucher"]
        hdr_color = st["pil_col"]

        # Banner
        draw.rectangle([70, 70, w - 70, 220], outline=(80, 80, 255), fill=(240, 245, 255), width=3)
        draw.text((95, 90), "INTELLICLAIM HEALTH ASSURANCE TPA", fill=(20, 20, 100), font=font_hdr)
        draw.text((95, 130), "Official Statutory Pre-Authorization & Cashless Settlement Letter", fill=(40, 40, 40), font=font_body)
        draw.text((95, 170), f"Ref: {voucher}  |  Admissible: Rs. {admissible:,.2f}", fill=hdr_color, font=font_body)

        # Particulars (no fake Amit Kumar / Apollo defaults)
        draw.rectangle([70, 240, w - 70, 490], outline=(200, 200, 200), fill=(250, 250, 245), width=2)
        draw.text((95, 258), "PATIENT & POLICY INFORMATION", fill=(30, 30, 30), font=font_hdr)
        draw.text((95, 300), f"Patient: {self._pdf_safe_text(claim_data.get('patient_name'), 'Not provided', 36)}", fill=(50, 50, 50), font=font_body)
        draw.text((650, 300), f"Policy: {self._pdf_safe_text(claim_data.get('policy_number'), 'Not provided', 32)}", fill=(50, 50, 50), font=font_body)
        draw.text((95, 345), f"Hospital: {self._pdf_safe_text(claim_data.get('hospital_name'), 'Not provided', 36)}", fill=(50, 50, 50), font=font_body)
        draw.text((650, 345), f"ROHINI: {self._pdf_safe_text(claim_data.get('rohini_code'), 'Not provided', 28)}", fill=(50, 50, 50), font=font_body)
        draw.text((95, 390), f"Diagnosis: {self._pdf_safe_text(claim_data.get('diagnosis'), 'Not provided', 44)}", fill=(50, 50, 50), font=font_body)
        draw.text((95, 435), f"Billed: Rs. {claimed:,.2f}  |  Deductions: -Rs. {deductions:,.2f}  |  Net: Rs. {admissible:,.2f}", fill=hdr_color, font=font_body)

        sec45 = (adjudication_data or {}).get("section_45_moratorium", {})
        raw_v = sec45.get("policy_vintage_years")
        if raw_v is None:
            raw_v = claim_data.get("policy_vintage_years")
        has_vintage = raw_v is not None and str(raw_v).strip() != ""
        vintage = _safe_float(raw_v, 0.0) if has_vintage else 0.0
        is_incontestable = bool(sec45.get("is_incontestable", has_vintage and vintage >= 5.0))
        pathway_count = len(ICD10_CLINICAL_PATHWAYS)

        # Legal
        draw.rectangle([70, 520, w - 70, 820], outline=(230, 210, 180), fill=(254, 252, 240), width=2)
        draw.text((95, 542), "STATUTORY & REGULATORY ADJUDICATION DISCLOSURE", fill=(120, 70, 0), font=font_hdr)
        draw.text((95, 590), "1. IRDAI Room Rent & Tariff rules applied dynamically to billed items.", fill=(60, 60, 60), font=font_body)
        if is_incontestable:
            sec45_txt = f"2. IRDAI 2024 Health Moratorium: Policy vintage ({vintage:.1f} yrs) >= 60 months."
        elif has_vintage:
            sec45_txt = f"2. Policy Vintage ({vintage:.1f} yrs < 60 months): Standard waiting period rules apply."
        else:
            sec45_txt = "2. Policy Vintage: Not provided; verify inception date manually."
        draw.text((95, 635), sec45_txt, fill=(60, 60, 60), font=font_body)
        draw.text((95, 680), f"3. Clinical Correlation: Diagnosis checked against {pathway_count} acute inpatient pathways.", fill=(60, 60, 60), font=font_body)
        draw.text((95, 725), f"4. {st['status_txt']} | Ref: {voucher}", fill=(180, 20, 20) if is_not_approved else (0, 100, 200), font=font_body)

        pdf_buffer = io.BytesIO()
        img.save(pdf_buffer, format="PDF", resolution=150.0)
        return pdf_buffer.getvalue()

    def generate_ombudsman_dossier_pdf(
        self,
        claim_data: Dict[str, Any],
        forensic_result: Optional[Dict[str, Any]] = None,
        validation_data: Optional[Dict[str, Any]] = None,
        adjudication_data: Optional[Dict[str, Any]] = None,
    ) -> bytes:
        """Generates a formal SIU Ombudsman Legal Forensic Evidence Dossier PDF."""
        claim_data = claim_data or {}
        forensic = forensic_result or {}
        val = validation_data or {}
        adj = adjudication_data or {}
        findings = forensic.get("flagged_reasons") or []
        risk = forensic.get("overall_fraud_risk", "UNKNOWN")
        conf_pct = round(_safe_float(forensic.get("composite_confidence"), 0.0) * 100.0, 1)
        ela = forensic.get("ela_metrics") or {}
        noise = forensic.get("noise_metrics") or {}
        meta = forensic.get("metadata_metrics") or {}
        dossier_id = f"ICL-OMB-{uuid.uuid4().hex[:8].upper()}"

        if HAS_FITZ:
            doc = None
            try:
                doc = fitz.open()
                page = doc.new_page(width=595.3, height=841.9)
                page.draw_rect(fitz.Rect(36, 36, 559, 108), color=(0.82, 0.22, 0.22), fill=(1.0, 0.96, 0.96), width=1.5)
                page.insert_text((50, 60), "INTELLICLAIM SIU | OMBUDSMAN FORENSIC EVIDENCE DOSSIER", fontsize=14, fontname="helv", color=(0.65, 0.1, 0.1))
                page.insert_text((50, 78), f"Dossier Ref: {dossier_id}  |  Verdict: {self._pdf_safe_text(risk, 'UNKNOWN', 32)} ({conf_pct}% Confidence)", fontsize=10, fontname="helv", color=(0.2, 0.2, 0.2))
                page.insert_text((50, 96), f"Generated: {datetime.datetime.now().strftime('%d-%b-%Y %H:%M:%S')}  |  IRDAI 2024 Health Moratorium Review", fontsize=8.5, fontname="helv", color=(0.4, 0.4, 0.4))

                page.draw_rect(fitz.Rect(36, 120, 559, 212), color=(0.85, 0.83, 0.80), fill=(0.98, 0.98, 0.96), width=1.0)
                page.insert_text((48, 138), "SUBJECT CLAIM & HOSPITAL IDENTIFIERS", fontsize=9.5, fontname="helv", color=(0.2, 0.2, 0.2))
                page.insert_text((48, 156), f"Patient: {self._pdf_safe_text(claim_data.get('patient_name'), 'N/A', 32)}", fontsize=9, fontname="helv")
                page.insert_text((310, 156), f"Policy #: {self._pdf_safe_text(claim_data.get('policy_number'), 'N/A', 28)}", fontsize=9, fontname="helv")
                page.insert_text((48, 174), f"Hospital: {self._pdf_safe_text(claim_data.get('hospital_name'), 'N/A', 32)}", fontsize=9, fontname="helv")
                page.insert_text((310, 174), f"ROHINI ID: {self._pdf_safe_text(claim_data.get('rohini_code'), 'N/A', 24)}", fontsize=9, fontname="helv")
                page.insert_text((48, 192), f"Workflow ID: {self._pdf_safe_text(claim_data.get('workflow_id', claim_data.get('id')), 'N/A', 28)}", fontsize=9, fontname="helv")
                page.insert_text((310, 192), f"Claimed INR: Rs. {float(claim_data.get('claimed_amount', 0.0) or 0.0):,.2f}", fontsize=9, fontname="helv")

                page.draw_rect(fitz.Rect(36, 224, 559, 326), color=(0.85, 0.83, 0.80), fill=(1.0, 1.0, 1.0), width=1.0)
                page.insert_text((48, 242), "MULTI-MODAL PIXEL & METADATA TELEMETRY", fontsize=9.5, fontname="helv", color=(0.15, 0.15, 0.5))
                page.insert_text((48, 262), f"1. Error Level Analysis (ELA): Peak Error={ela.get('max_error', 0)} | Suspicious Blocks={ela.get('suspicious_regions_count', 0)}", fontsize=9, fontname="helv")
                page.insert_text((48, 280), f"2. CLAHE Noise Residual Shield: Baseline Std={noise.get('baseline_sensor_noise', 0)} | Whiteout Patches={noise.get('anomalous_regions_count', 0)}", fontsize=9, fontname="helv")
                page.insert_text((48, 298), f"3. Container Metadata / EXIF: Software='{self._pdf_safe_text(meta.get('software'), 'Clean/None', 38)}' | Editor Flag={bool(meta.get('suspicious_editor'))}", fontsize=9, fontname="helv")
                page.insert_text((48, 316), f"4. DQT Calibration: {ela.get('dqt_estimated_quality') or ela.get('effective_quality') or 'N/A'} | NMC Active={val.get('nmc_doctor_validation', {}).get('is_active', 'N/A')}", fontsize=9, fontname="helv")

                page.draw_rect(fitz.Rect(36, 338, 559, 620), color=(0.88, 0.86, 0.82), fill=(0.99, 0.99, 0.98), width=1.0)
                page.insert_text((48, 358), "ITEMIZED LEGAL & FORENSIC EVIDENTIARY FINDINGS", fontsize=9.5, fontname="helv", color=(0.65, 0.1, 0.1))
                y = 382
                bullet_list = list(findings) if findings else ["No compression, whiteout, or editing software anomalies detected in this document."]
                for hr in (adj.get("hard_rejection_reasons") or []):
                    bullet_list.append(f"Statutory Rule Triggered: {hr}")
                for idx, item in enumerate(bullet_list[:10], 1):
                    line_txt = f"{idx}. {self._pdf_safe_text(item, 'Finding', 90)}"
                    page.insert_text((48, y), line_txt, fontsize=8.5, fontname="helv", color=(0.2, 0.2, 0.2))
                    y += 22

                page.insert_text((48, 800), "Prepared for Insurance Ombudsman Arbitration & SIU Investigation Record - IntelliClaim AI Copilot", fontsize=8, fontname="helv", color=(0.5, 0.5, 0.5))
                return doc.tobytes()
            except Exception:
                pass
            finally:
                if doc is not None:
                    doc.close()

        # Pillow fallback if PyMuPDF fails
        w, h = 1240, 1754
        img = Image.new("RGB", (w, h), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        font_hdr, font_body = self._load_pil_fonts()
        safe_pol = self._pdf_safe_text(claim_data.get("policy_number"), "N/A", 32)
        safe_risk = self._pdf_safe_text(risk, "UNKNOWN", 32)
        draw.rectangle([70, 70, w - 70, 210], outline=(200, 40, 40), fill=(255, 245, 245), width=3)
        draw.text((95, 95), "INTELLICLAIM SIU - OMBUDSMAN FORENSIC EVIDENCE DOSSIER", fill=(160, 20, 20), font=font_hdr)
        draw.text((95, 145), f"Dossier: {dossier_id} | Risk: {safe_risk} ({conf_pct}%) | Policy: {safe_pol}", fill=(40, 40, 40), font=font_body)
        y = 260
        for idx, item in enumerate(findings or ["Clean document verification."], 1):
            draw.text((95, y), f"{idx}. {self._pdf_safe_text(item, 'Finding', 95)}", fill=(30, 30, 30), font=font_body)
            y += 42
        buf = io.BytesIO()
        img.save(buf, format="PDF", resolution=150.0)
        return buf.getvalue()


settlement_letter_generator = SettlementLetterGenerator()
