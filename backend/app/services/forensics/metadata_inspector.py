"""
IntelliClaim - Document Metadata & Software Artifact Inspector
==============================================================
Extracts EXIF, Creator Tool, and Software Signatures from medical bill
images and PDFs to detect manipulation in image editing suites.
"""

import io
import os
import re
from typing import Dict, Any, Optional
from PIL import Image, ExifTags


class MetadataInspector:
    """
    Examines file headers, EXIF tags, and creator signatures to identify
    whether a document was exported from billing software or modified in Photoshop.
    """

    SUSPICIOUS_SOFTWARE_KEYWORDS = [
        "photoshop", "gimp", "canva", "illustrator", "paint.net",
        "coreldraw", "pixlr", "picsart", "snapseed", "lightroom",
        "microsoft paint", "photo editor", "inkscape"
    ]

    TRUSTED_BILLING_SIGNATURES = [
        "tally", "sap", "oracle", "medanta-his", "apollo-his",
        "weasyprint", "reportlab", "crystal reports", "quickbooks",
        "epic systems", "cerner"
    ]

    def analyze(self, image_input: Any, extra_metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Inspect EXIF, PNG text/XMP chunks, WebP metadata, and optional PDF container metadata.
        Accepts a file path (str), raw bytes, or an in-memory PIL Image without writing temp files.
        """
        findings = {
            "has_exif": False,
            "has_metadata": False,
            "software": None,
            "camera_make": None,
            "camera_model": None,
            "datetime_original": None,
            "datetime_modified": None,
            "suspicious_editor_detected": False,
            "matched_editor": None,
            "is_trusted_billing_system": False,
            "forensic_risk": "NOT_RUN"
        }

        def _inspect_pil_image(img: Image.Image) -> None:
            # 1. Inspect PNG tEXt / iTXt / XMP / WebP info dictionary
            img_info = getattr(img, "info", {}) or {}
            for k in ("Software", "Creator", "CreationTool", "Producer", "XML:com.adobe.xmp", "Comment", "Description", "software", "creator"):
                v = img_info.get(k)
                if isinstance(v, (bytes, bytearray)):
                    v = v.decode("utf-8", errors="ignore")
                if v and str(v).strip():
                    software_candidates.append(str(v).strip())
                    findings["has_metadata"] = True

            # 2. Inspect JPEG / TIFF EXIF dictionary via public img.getexif() + EXIF SubIFD
            exif_obj = None
            try:
                exif_obj = img.getexif()
            except Exception:
                exif_obj = None

            if exif_obj:
                merged_exif = dict(exif_obj.items())
                try:
                    sub_ifd = exif_obj.get_ifd(0x8769)
                    if sub_ifd:
                        merged_exif.update(sub_ifd)
                except Exception:
                    pass

                if merged_exif:
                    findings["has_exif"] = True
                    findings["has_metadata"] = True
                    readable_exif = {}
                    for tag_id, value in merged_exif.items():
                        tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                        readable_exif[tag_name] = value

                    exif_soft = str(readable_exif.get("Software", "")).strip()
                    if exif_soft:
                        software_candidates.insert(0, exif_soft)

                    findings["camera_make"] = str(readable_exif.get("Make", "")).strip() or None
                    findings["camera_model"] = str(readable_exif.get("Model", "")).strip() or None
                    findings["datetime_original"] = str(readable_exif.get("DateTimeOriginal", "")).strip() or None
                    findings["datetime_modified"] = str(readable_exif.get("DateTime", "")).strip() or None

        try:
            software_candidates = []
            if isinstance(image_input, (str, os.PathLike)):
                with Image.open(image_input) as img:
                    _inspect_pil_image(img)
            elif isinstance(image_input, (bytes, bytearray)):
                with io.BytesIO(image_input) as bio:
                    with Image.open(bio) as img:
                        _inspect_pil_image(img)
            elif isinstance(image_input, Image.Image):
                _inspect_pil_image(image_input)
            else:
                raise ValueError(f"Unsupported metadata input type: {type(image_input)}")

            # 3. Inspect PDF container creator / producer metadata if supplied
            if extra_metadata:
                for k in ("creator", "producer", "software"):
                    v = extra_metadata.get(k)
                    if v and str(v).strip():
                        software_candidates.append(str(v).strip())
                        findings["has_metadata"] = True

            if not software_candidates and not findings["has_metadata"]:
                findings["forensic_risk"] = "NORMAL"
                return findings

            findings["forensic_risk"] = "NORMAL"
            for cand in software_candidates:
                if not findings["software"]:
                    findings["software"] = cand[:120]
                cand_lower = cand.lower()
                for kw in self.SUSPICIOUS_SOFTWARE_KEYWORDS:
                    # Use word boundaries so 'canva' never falsely matches 'canvas'
                    if re.search(rf"\b{re.escape(kw)}\b", cand_lower):
                        findings["suspicious_editor_detected"] = True
                        findings["matched_editor"] = cand[:120]
                        findings["software"] = cand[:120]
                        findings["forensic_risk"] = "HIGH"
                        break
                for tb in self.TRUSTED_BILLING_SIGNATURES:
                    # Word boundaries prevent 'sap' from falsely matching 'WhatsApp'
                    if re.search(rf"\b{re.escape(tb)}\b", cand_lower):
                        findings["is_trusted_billing_system"] = True
                        break
                if findings["suspicious_editor_detected"]:
                    break

        except Exception as e:
            findings["error"] = str(e)
            findings["forensic_risk"] = "ERROR"

        return findings
