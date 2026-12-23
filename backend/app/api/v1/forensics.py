"""
IntelliClaim - Forensic API Router
==================================
Endpoints for running Multi-Modal Error Level Analysis,
Noise Inconsistency Analysis, Metadata Inspection, and Multi-Page PDF Ingestion.
"""

import os
import io
import re
import base64
from typing import Dict, Any
from fastapi import APIRouter, Depends, UploadFile, File, Body, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from PIL import Image

from backend.app.core.security import get_current_user, require_roles, read_upload_bounded, get_client_ip
from backend.app.services.forensics.multi_modal_engine import MultiModalForensicEngine
from backend.app.services.ocr.pdf_processor import pdf_processor
from backend.app.services.adjudication.settlement_letter_generator import settlement_letter_generator
from backend.app.services.hcx.claim_db import claim_db

if Image.MAX_IMAGE_PIXELS is None or Image.MAX_IMAGE_PIXELS > 40_000_000:
    Image.MAX_IMAGE_PIXELS = 40_000_000

router = APIRouter()
forensic_engine = MultiModalForensicEngine()

SAMPLE_BILLS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tests", "sample_bills"))

PRESET_FILE_MAP = {
    "apollo_genuine": "apollo_bill_genuine.jpg",
    "apollo_tampered": "apollo_bill_tampered.jpg",
    "apollo_flattened": "apollo_bill_flattened.jpg"
}


def pil_to_base64(img: Image.Image) -> str:
    """Converts PIL Image to base64 data URL string."""
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    encoded = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{encoded}"


@router.post("/analyze-preset/{preset_id}")
async def analyze_preset(preset_id: str, current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """
    Execute complete multi-modal forensic inspection on a preset sample bill.
    """
    if preset_id not in PRESET_FILE_MAP:
        raise HTTPException(status_code=404, detail=f"Preset '{preset_id}' not found. Available: {list(PRESET_FILE_MAP.keys())}")

    filename = PRESET_FILE_MAP[preset_id]
    filepath = os.path.join(SAMPLE_BILLS_DIR, filename)

    if not os.path.exists(filepath):
        from tests.generate_test_bills import generate_bills
        from tests.test_multi_modal_forensics import create_flattened_tampered_bill
        generate_bills(SAMPLE_BILLS_DIR)
        create_flattened_tampered_bill(
            os.path.join(SAMPLE_BILLS_DIR, "apollo_bill_tampered.jpg"),
            os.path.join(SAMPLE_BILLS_DIR, "apollo_bill_flattened.jpg")
        )

    res = forensic_engine.analyze_document(filepath)

    return {
        "status": "success",
        "preset_id": preset_id,
        "tamper_detected": res["tamper_detected"],
        "overall_fraud_risk": res["overall_fraud_risk"],
        "composite_confidence": res["composite_confidence"],
        "flagged_reasons": res["flagged_reasons"],
        "ela_metrics": res["ela_metrics"],
        "noise_metrics": res["noise_metrics"],
        "metadata_metrics": res["metadata_metrics"],
        "visual_evidence": {
            "annotated_image": pil_to_base64(res["visual_evidence"]["annotated_image"]),
            "ela_heatmap": pil_to_base64(res["visual_evidence"]["ela_heatmap"]),
            "noise_heatmap": pil_to_base64(res["visual_evidence"]["noise_heatmap"])
        }
    }


@router.post("/analyze-upload")
async def analyze_upload(
    file: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Accepts an uploaded document file (PDF / JPG / PNG), executes multi-modal forensics,
    and returns comprehensive anomaly maps and metrics. Supports multi-page PDFs cleanly.
    """
    try:
        contents = await read_upload_bounded(file)
        filename_lower = file.filename.lower() if file.filename else ""

        if filename_lower.endswith(".pdf"):
            if not contents.startswith(b"%PDF"):
                raise HTTPException(status_code=400, detail="Invalid PDF header signature.")
            try:
                pdf_res = await run_in_threadpool(pdf_processor.process_pdf, contents)
            except ValueError as ve:
                raise HTTPException(status_code=400, detail=str(ve))
            primary_idx = max(0, pdf_res["primary_bill_page"] - 1)
            primary_page = pdf_res["pages"][primary_idx] if pdf_res["pages"] else None

            if not primary_page:
                raise HTTPException(status_code=400, detail="Empty PDF document.")

            return {
                "status": "success",
                "filename": file.filename,
                "is_pdf": True,
                "total_pages": pdf_res["total_pages"],
                "primary_bill_page": pdf_res["primary_bill_page"],
                "discharge_summary_found": pdf_res["discharge_summary_found"],
                "tamper_detected": pdf_res["any_tampering_detected"],
                "overall_fraud_risk": pdf_res["overall_fraud_risk"],
                "composite_confidence": pdf_res["worst_confidence"],
                "flagged_reasons": primary_page["flagged_reasons"],
                "ela_metrics": primary_page["ela_metrics"],
                "noise_metrics": primary_page["noise_metrics"],
                "metadata_metrics": primary_page["metadata_metrics"],
                "visual_evidence": {
                    "annotated_image": pil_to_base64(primary_page["visual_evidence"]["annotated_image"]),
                    "ela_heatmap": pil_to_base64(primary_page["visual_evidence"]["ela_heatmap"]),
                    "noise_heatmap": pil_to_base64(primary_page["visual_evidence"]["noise_heatmap"])
                },
                "multi_page_dossier": [
                    {
                        "page_number": p["page_number"],
                        "section_type": p["section_type"],
                        "tamper_detected": p["tamper_detected"],
                        "overall_fraud_risk": p["overall_fraud_risk"],
                        "composite_confidence": p["composite_confidence"],
                        "annotated_thumbnail": pil_to_base64(p["visual_evidence"]["annotated_image"])
                    }
                    for p in pdf_res["pages"]
                ]
            }

        # Single image upload: preserve raw bytes & original EXIF/DQT metadata intact!
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        ext = os.path.splitext(filename_lower)[1] if filename_lower else ""
        if ext not in [".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"]:
            raise HTTPException(status_code=400, detail=f"Unsupported file format '{ext or 'unknown'}'. Allowed: JPG, PNG, PDF, WEBP, BMP, TIFF.")

        # Validate image decodability & enforce pixel decompression bomb guard
        if Image.MAX_IMAGE_PIXELS is None or Image.MAX_IMAGE_PIXELS > 40_000_000:
            Image.MAX_IMAGE_PIXELS = 40_000_000
        try:
            with Image.open(io.BytesIO(contents)) as probe:
                probe.verify()
        except Image.DecompressionBombError:
            raise HTTPException(status_code=400, detail="Image pixel dimensions exceed safe processing cap (40 MP).")
        except Exception:
            raise HTTPException(status_code=400, detail="Corrupt or unsupported image file uploaded.")

        # Run forensics directly in memory off the main event loop (no temp file left on disk)
        res = await run_in_threadpool(forensic_engine.analyze, contents)

        return {
            "status": "success",
            "filename": file.filename,
            "is_pdf": False,
            "total_pages": 1,
            "tamper_detected": res["tamper_detected"],
            "overall_fraud_risk": res["overall_fraud_risk"],
            "composite_confidence": res["composite_confidence"],
            "flagged_reasons": res["flagged_reasons"],
            "ela_metrics": res["ela_metrics"],
            "noise_metrics": res["noise_metrics"],
            "metadata_metrics": res["metadata_metrics"],
            "visual_evidence": {
                "annotated_image": pil_to_base64(res["visual_evidence"]["annotated_image"]),
                "ela_heatmap": pil_to_base64(res["visual_evidence"]["ela_heatmap"]),
                "noise_heatmap": pil_to_base64(res["visual_evidence"]["noise_heatmap"])
            }
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Forensic analysis failed due to an internal processing error.")


@router.post("/ombudsman-dossier")
async def export_ombudsman_forensic_dossier(
    request: Request,
    payload: Dict[str, Any] = Body(...),
    current_user: Dict[str, Any] = Depends(require_roles("siu", "officer")),
):
    """
    Generates downloadable official Insurance Ombudsman Legal Forensic Evidence Dossier PDF.
    When `workflow_id` is supplied, hydrates authoritative claim & forensic data from SQLite.
    """
    client_claim = payload.get("claim_data") or {}
    workflow_id = str(payload.get("workflow_id") or client_claim.get("workflow_id") or "").strip()

    if workflow_id:
        db_rec = claim_db.get_claim(workflow_id)
        if not db_rec:
            raise HTTPException(status_code=404, detail=f"Claim workflow '{workflow_id}' not found.")
        claim_data = {
            **(db_rec.get("claim_data") or {}),
            "workflow_id": db_rec["workflow_id"],
            "patient_name": db_rec.get("patient_name"),
            "policy_number": db_rec.get("policy_number"),
            "hospital_name": db_rec.get("hospital_name"),
            "rohini_code": db_rec.get("rohini_code"),
            "treating_doctor": db_rec.get("treating_doctor") or (db_rec.get("claim_data") or {}).get("treating_doctor"),
            "claimed_amount": db_rec.get("claimed_amount") or db_rec.get("billed_amount") or 0.0,
        }
        forensic_result = db_rec.get("forensic_summary") or payload.get("forensic_result") or {}
        validation_data = db_rec.get("registries") or {}
        adjudication_data = db_rec.get("statutory_adjudication") or {}
    else:
        claim_data = client_claim
        forensic_result = payload.get("forensic_result") or {}
        validation_data = payload.get("validation_data") or {}
        adjudication_data = payload.get("adjudication_data") or {}

    pdf_bytes = settlement_letter_generator.generate_ombudsman_dossier_pdf(
        claim_data=claim_data,
        forensic_result=forensic_result,
        validation_data=validation_data,
        adjudication_data=adjudication_data,
    )
    claim_db.log_system_event(
        event_type="PHI_OMBUDSMAN_DOSSIER_EXPORT",
        actor_id=current_user.get("uid"),
        actor_email=current_user.get("email"),
        actor_role=current_user.get("role"),
        target_id=workflow_id or str(claim_data.get("policy_number") or "AD_HOC"),
        ip_address=get_client_ip(request),
        details=f"Exported SIU Ombudsman Forensic Dossier PDF ({len(pdf_bytes)} bytes).",
    )
    raw_pol = str(claim_data.get("policy_number") or claim_data.get("workflow_id") or "DOSSIER")
    safe_pol = re.sub(r"[^A-Za-z0-9_-]", "_", raw_pol).strip("_") or "DOSSIER"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="Ombudsman_Forensic_Dossier_{safe_pol}.pdf"'
        },
    )
