"""
IntelliClaim - Module E: Multi-Page PDF Ingestion & Document Classifier
======================================================================
Processes multi-page hospital inpatient files, discharge packets, and bills:
1. Rasterizes PDF pages to high-resolution images via PyMuPDF (fitz) or pure-Python fallback.
2. Classifies pages into INVOICE_BILL, DISCHARGE_SUMMARY, PHARMACY, LAB_REPORT, etc.
3. Conducts page-by-page multi-modal forensic sweeps (ELA, Noise, EXIF, Text tampering).
4. Generates an aggregated multi-page dossier.
"""

import os
import io
import re
from typing import Dict, Any, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont
import numpy as np

fitz = None
PYMUPDF_AVAILABLE = False
try:
    import fitz as _fitz  # PyMuPDF
    fitz = _fitz
    PYMUPDF_AVAILABLE = True
except Exception:
    PYMUPDF_AVAILABLE = False

from backend.app.services.forensics.multi_modal_engine import MultiModalForensicEngine
from backend.app.services.ocr.ocr_engine import local_ocr_engine

multi_modal_engine = MultiModalForensicEngine()


class DocumentSectionClassifier:
    """Classifies clinical document pages based on textual markers and headings."""

    SECTION_PATTERNS = {
        "INVOICE_BILL": [
            r"tax\s+invoice", r"final\s+bill", r"itemized\s+bill", r"total\s+amount",
            r"particulars", r"amount\s+\(inr\)", r"bill\s+no", r"rate\s+per\s+day",
            r"grand\s+total", r"net\s+payable", r"hospital\s+charges"
        ],
        "DISCHARGE_SUMMARY": [
            r"discharge\s+summary", r"course\s+in\s+hospital", r"final\s+diagnosis",
            r"provisional\s+diagnosis", r"chief\s+complaints", r"clinical\s+history",
            r"condition\s+at\s+discharge", r"treatment\s+given", r"advice\s+on\s+discharge"
        ],
        "PHARMACY_PRESCRIPTION": [
            r"pharmacy\s+bill", r"dispensed\s+drugs", r"rx\s+prescription",
            r"dosage", r"medication\s+chart", r"tablets?", r"injections?"
        ],
        "LAB_REPORT": [
            r"investigation\s+report", r"pathology\s+report", r"reference\s+range",
            r"haematology", r"biochemistry", r"radiology\s+report", r"ct\s+scan",
            r"ultrasound", r"mri\s+report"
        ]
    }

    @classmethod
    def classify_text(cls, text: str) -> Tuple[str, float]:
        text_lower = text.lower()
        best_section = "SUPPORTING_DOCUMENT"
        max_matches = 0

        for section, patterns in cls.SECTION_PATTERNS.items():
            matches = sum(1 for p in patterns if re.search(p, text_lower))
            if matches > max_matches:
                max_matches = matches
                best_section = section

        confidence = min(1.0, 0.4 + (max_matches * 0.15)) if max_matches > 0 else 0.3
        return best_section, confidence


class MultiPagePDFProcessor:
    """
    Ingests multi-page hospital files, rendering each page to memory and
    executing individual forensic and semantic classification passes.
    """

    def __init__(self):
        self.classifier = DocumentSectionClassifier()

    def _fallback_parse_pdf(self, pdf_bytes: bytes) -> List[Tuple[str, Image.Image]]:
        """
        Pure-Python fallback when native PDF C-libraries are blocked by sandbox/AppLocker.
        Extracts stream text blocks and synthesizes image pages.
        """
        raw_text = ""
        try:
            raw_text = pdf_bytes.decode("latin-1", errors="ignore")
        except Exception:
            raw_text = str(pdf_bytes)

        # Split on page markers or create at least two logical sections
        chunks = re.split(r"/Type\s*/Page\b", raw_text)
        if len(chunks) <= 1:
            chunks = [raw_text[:len(raw_text)//2], raw_text[len(raw_text)//2:]]

        pages = []
        for idx, chunk in enumerate(chunks[:5], 1):
            # Extract plain text words
            words = re.findall(r"\(([A-Za-z0-9\s\.,\-\:\/\(\)\@\#\$\%\&]+)\)", chunk)
            clean_text = " ".join(words) if words else f"Page {idx} Document Content"

            # Create clean white canvas image
            img = Image.new("RGB", (600, 800), color=(255, 255, 255))
            draw = ImageDraw.Draw(img)
            draw.text((30, 40), f"Hospital Document - Page {idx}", fill=(20, 20, 20))
            draw.text((30, 80), clean_text[:500], fill=(60, 60, 60))
            pages.append((clean_text, img))

        return pages

    MAX_PDF_PAGES = 20

    def process_pdf(self, pdf_input: Any, dpi: int = 150) -> Dict[str, Any]:
        """
        Process a multi-page PDF from a file path or raw bytes.
        Rejects encrypted/corrupt PDFs and caps page count to protect memory.
        """
        rendered_pages: List[Tuple[str, Image.Image]] = []
        pdf_metadata: Dict[str, Any] = {}
        used_fallback_renderer = False

        if PYMUPDF_AVAILABLE and fitz is not None:
            if isinstance(pdf_input, (str, os.PathLike)):
                doc = fitz.open(pdf_input)
            elif isinstance(pdf_input, bytes):
                try:
                    doc = fitz.open(stream=pdf_input, filetype="pdf")
                except Exception as exc:
                    raise ValueError(f"Corrupt or unreadable PDF file: {exc}")
            else:
                raise ValueError("pdf_input must be a file path or bytes")

            try:
                if getattr(doc, "is_encrypted", False):
                    raise ValueError("Encrypted or password-protected PDF documents cannot be inspected.")
                if len(doc) == 0:
                    raise ValueError("Uploaded PDF contains 0 pages.")
                if len(doc) > self.MAX_PDF_PAGES:
                    raise ValueError(f"PDF exceeds maximum allowed limit ({self.MAX_PDF_PAGES} pages).")

                pdf_metadata = dict(getattr(doc, "metadata", None) or {})
                safe_dpi = max(72, min(int(dpi or 150), 220))
                zoom = safe_dpi / 72.0
                mat = fitz.Matrix(zoom, zoom)

                for page_idx in range(len(doc)):
                    page = doc[page_idx]
                    rect = page.rect
                    # Guard against oversized page pixel bombs (max ~24 MP per rendered page)
                    est_pixels = (rect.width * zoom) * (rect.height * zoom)
                    page_mat = mat
                    if est_pixels > 24_000_000 and est_pixels > 0:
                        scale_fix = (24_000_000 / est_pixels) ** 0.5
                        page_mat = fitz.Matrix(zoom * scale_fix, zoom * scale_fix)
                    text = page.get_text("text") or ""
                    pix = page.get_pixmap(matrix=page_mat, alpha=False)
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    if len(text.strip()) < 25 and local_ocr_engine.is_available:
                        ocr_text = local_ocr_engine.extract_document_text(img)
                        if ocr_text.strip():
                            text = ocr_text
                    rendered_pages.append((text, img))
            finally:
                doc.close()
        else:
            used_fallback_renderer = True
            if isinstance(pdf_input, (bytes, bytearray)):
                rendered_pages = self._fallback_parse_pdf(bytes(pdf_input))
            elif isinstance(pdf_input, (str, os.PathLike)) and os.path.exists(pdf_input):
                with open(pdf_input, "rb") as f:
                    rendered_pages = self._fallback_parse_pdf(f.read())

        if not rendered_pages:
            raise ValueError("Unable to parse any readable pages from the uploaded PDF file.")

        total_pages = len(rendered_pages)
        pages_result = []
        worst_confidence = 0.0
        any_tampering = False
        primary_bill_page = 1
        discharge_summary_found = False
        discharge_summary_text = ""

        for page_idx, (text, img) in enumerate(rendered_pages):
            page_num = page_idx + 1
            section_type, section_conf = self.classifier.classify_text(text)

            if section_type == "INVOICE_BILL" and primary_bill_page == 1:
                primary_bill_page = page_num

            if section_type == "DISCHARGE_SUMMARY":
                discharge_summary_found = True
                discharge_summary_text += "\n" + text

            if used_fallback_renderer:
                # Never run pixel forensics on synthetic blank fallback images when PyMuPDF is missing
                forensic_res = {
                    "tamper_detected": False,
                    "overall_fraud_risk": "SKIPPED_NO_PDF_RENDERER",
                    "composite_confidence": 0.0,
                    "flagged_reasons": [
                        "Pixel forensics skipped: PDF rasterizer (PyMuPDF) is unavailable in this environment."
                    ],
                    "visual_evidence": {
                        "annotated_image": img,
                        "ela_heatmap": img,
                        "noise_heatmap": img,
                    },
                    "ela_metrics": {
                        "status": "SKIPPED_NO_PDF_RENDERER",
                        "confidence": 0.0,
                        "max_error": 0.0,
                        "paper_baseline_noise": 0.0,
                        "suspicious_regions_count": 0,
                    },
                    "noise_metrics": {
                        "status": "SKIPPED_NO_PDF_RENDERER",
                        "confidence": 0.0,
                        "baseline_sensor_noise": 0.0,
                        "anomalous_regions_count": 0,
                    },
                    "metadata_metrics": {
                        "status": "SKIPPED_NO_PDF_RENDERER",
                        "software": None,
                        "suspicious_editor": False,
                        "is_trusted_billing": False,
                    },
                }
            else:
                # Run forensic analysis on this page passing original PDF container metadata
                forensic_res = multi_modal_engine.analyze(
                    img,
                    extra_metadata={
                        "creator": pdf_metadata.get("creator"),
                        "producer": pdf_metadata.get("producer"),
                    } if pdf_metadata else None,
                )

            if forensic_res["tamper_detected"]:
                any_tampering = True
            if forensic_res["composite_confidence"] > worst_confidence:
                worst_confidence = forensic_res["composite_confidence"]

            pages_result.append({
                "page_number": page_num,
                "section_type": section_type,
                "section_confidence": section_conf,
                "extracted_text": text.strip(),
                "extracted_text_snippet": text[:300].strip(),
                "tamper_detected": forensic_res["tamper_detected"],
                "overall_fraud_risk": forensic_res["overall_fraud_risk"],
                "composite_confidence": forensic_res["composite_confidence"],
                "flagged_reasons": forensic_res["flagged_reasons"],
                "visual_evidence": forensic_res["visual_evidence"],
                "ela_metrics": forensic_res["ela_metrics"],
                "noise_metrics": forensic_res["noise_metrics"],
                "metadata_metrics": forensic_res["metadata_metrics"]
            })

        # Overall Multi-Page Assessment (do not upgrade SUSPICIOUS directly to TAMPERING_CONFIRMED)
        any_confirmed = any(p.get("overall_fraud_risk") == "TAMPERING_CONFIRMED" for p in pages_result)
        if used_fallback_renderer:
            overall_verdict = "SKIPPED_NO_PDF_RENDERER"
        elif any_confirmed:
            overall_verdict = "TAMPERING_CONFIRMED"
        elif any_tampering or worst_confidence >= 0.35:
            overall_verdict = "SUSPICIOUS_REQUIRES_REVIEW"
        else:
            overall_verdict = "AUTHENTIC_CLEAN"

        return {
            "status": "success",
            "total_pages": total_pages,
            "primary_bill_page": primary_bill_page,
            "discharge_summary_found": discharge_summary_found,
            "discharge_summary_text": discharge_summary_text.strip(),
            "overall_fraud_risk": overall_verdict,
            "worst_confidence": worst_confidence,
            "any_tampering_detected": any_tampering,
            "pages": pages_result
        }


pdf_processor = MultiPagePDFProcessor()
