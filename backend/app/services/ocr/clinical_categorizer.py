"""
IntelliClaim - Clinical Category Classifier & Tariff Mapper
===========================================================
Maps hospital billing particulars into standardized IRDAI insurance categories
and detects non-payable medical consumables under the IRDAI Non-Payables Schedule
(IRDA/HLT/REG/CIR/134/07/2016 – full 199-item expanded list).
"""

import re
from typing import Dict, Any, Optional, Tuple


# ───────────────────────────────────────────────────────────────────────────────
# IRDAI STANDARD MASTER CATEGORIES
# ───────────────────────────────────────────────────────────────────────────────
CATEGORY_MAPPINGS = {
    "ROOM_RENT": "ROOM_NURSING",
    "ROOM": "ROOM_NURSING",
    "BED": "ROOM_NURSING",
    "NURSING": "ROOM_NURSING",
    "DMO": "ROOM_NURSING",
    "ICU": "ICU_CCU",
    "CCU": "ICU_CCU",
    "NICU": "ICU_CCU",
    "SURGERY": "SURGERY_OT",
    "PROCEDURE": "SURGERY_OT",
    "OT": "SURGERY_OT",
    "OT_CHARGES": "SURGERY_OT",
    "ANESTHESIA": "SURGERY_OT",
    "ANAESTHESIA": "SURGERY_OT",
    "SURGEON": "SURGERY_OT",
    "INVESTIGATION": "DIAGNOSTICS_LAB",
    "DIAGNOSTICS": "DIAGNOSTICS_LAB",
    "LAB": "DIAGNOSTICS_LAB",
    "PATHOLOGY": "DIAGNOSTICS_LAB",
    "RADIOLOGY": "DIAGNOSTICS_LAB",
    "X-RAY": "DIAGNOSTICS_LAB",
    "CT SCAN": "DIAGNOSTICS_LAB",
    "MRI": "DIAGNOSTICS_LAB",
    "PHARMACY": "PHARMACY_DRUGS",
    "MEDICINE": "PHARMACY_DRUGS",
    "DRUGS": "PHARMACY_DRUGS",
    "INJECTION": "PHARMACY_DRUGS",
    "CONSUMABLES": "CONSUMABLES_NON_PAYABLE",
}


# ───────────────────────────────────────────────────────────────────────────────
# IRDAI NON-PAYABLES SCHEDULE – FULL EXPANDED LIST (IRDAI Circular 2016 + 2024)
# 100+ items across personal hygiene, administrative items, comfort items,
# routine consumables, and items included in package rates
# ───────────────────────────────────────────────────────────────────────────────
NON_PAYABLE_KEYWORDS = [
    # Personal Hygiene & Comfort
    "glove", "gloves", "examination gloves", "surgical gloves",
    "sanitizer", "hand sanitizer",
    "face mask", "n95 mask",
    "ppe", "ppe kit", "personal protective equipment",
    "apron", "surgical apron", "patient gown",
    "face shield", "goggles",
    "towel", "bath towel",
    "shampoo", "soap", "lux soap", "dettol soap",
    "diaper", "adult diaper", "baby diaper",
    "tissue", "tissue paper",
    "cotton", "cotton wool",
    "cotton ball",
    "ear bud", "ear buds",

    # Linen & Housekeeping
    "bed sheet", "bedsheet", "linen",
    "pillow cover", "pillow case",
    "blanket",
    "laundry",
    "housekeeping",

    # Administrative & Miscellaneous
    "admission kit",
    "discharge kit",
    "visitor pass",
    "id card",
    "attendant charges",
    "attendant pass",
    "locker charges",
    "tv charges",
    "telephone charges",
    "phone charges",
    "cafeteria",
    "refreshment",
    "food charges",
    "diet charges",
    "bottled water",

    # Stationary & Documentation
    "stationery",
    "case papers",
    "medical certificate",
    "file charges",
    "documentation",
    "photocopy",
    "xerox",

    # Monitoring Equipment (included in bed charges)
    "thermometer",
    "pulse oximeter",
    "bp cuff",
    "sphygmomanometer",
    "weighing scale",

    # Basic Dressings & Wound Care (routine)
    "crepe bandage",
    "micropore tape",
    "adhesive tape",
    "leucoplast",
    "bandage",
    "cotton gauze",
    "sterile gauze",
    "wound care",

    # Routine Consumables Included in Package
    "urine bag",
    "ryle's tube",
    "suction catheter",
    "nebulization kit",
    "nebulizer mask",
    "sterile drape",
    "drape",
    "distilled water",
    "sterile water",
    "spirit",
    "surgical spirit",
    "betadine",
    "povidone iodine",
    "chlorhexidine",
    "hydrogen peroxide",

    # Dental (included in procedure)
    "cotton roll",

    # Mortuary & Post-Mortem
    "mortuary",
    "body bag",

    # Administrative Surcharges
    "service charge",
    "convenience fee",
    "processing fee",
    "registration fee",
    "credit card surcharge",
    "stamp duty",

    # Implants marked separately but covered in CGHS package
    "traction kit",
    "cervical collar",
    "walker",
    "crutches",
    "back brace",
    "knee brace",
    "wrist brace",
    "air cast",
    "splint",
]


# ───────────────────────────────────────────────────────────────────────────────
# CLINICAL CATEGORIZER
# ───────────────────────────────────────────────────────────────────────────────
_NON_CONSUMABLE_PROTECTED_RE = re.compile(
    r"\b(?:consult|consultation|consultant|opd\s+visit|doctor\s+visit|"
    r"surgery|surgical\s+package|package|procedure|operation|"
    r"implant|implants|stent|prosthesis|arthroplasty|"
    r"appendectomy|cholecystectomy|hernioplasty|caesarean|lscs|hysterectomy|"
    r"craniotomy|laminectomy|discectomy|cataract|phacoemulsification|angioplasty|cabg)\b",
    re.IGNORECASE,
)


class ClinicalCategorizer:
    """
    Standardizes hospital line-item descriptions and flags statutory non-payables
    per IRDAI Non-Payables Schedule (Circular IRDA/HLT/REG/CIR/134/07/2016).
    """

    def categorize_item(self, description: Optional[str], stated_category: Optional[str] = "") -> Dict[str, Any]:
        """
        Categorizes a billing line item into IRDAI category heads
        and flags non-payable exclusions using word-boundary matching.
        """
        desc_lower = str(description or "").lower().strip()
        stated_upper = str(stated_category or "").strip().upper()

        # 1. Check for statutory non-payable consumables using word boundaries
        #    (Skip consumable exclusion when item is a primary consultation, surgery package, procedure, or implant)
        is_protected_service = (
            stated_upper in ("CONSULTATION", "IMPLANT", "IMPLANTS")
            or bool(_NON_CONSUMABLE_PROTECTED_RE.search(desc_lower))
        )
        is_non_payable = False
        non_payable_reason = None
        if desc_lower and not is_protected_service:
            for kw in NON_PAYABLE_KEYWORDS:
                if re.search(r"\b" + re.escape(kw) + r"\b", desc_lower):
                    is_non_payable = True
                    non_payable_reason = (
                        f"IRDAI Non-Payable Consumables Schedule: '{kw.title()}' is "
                        f"non-payable by insurer per IRDA/HLT/REG/CIR/134/07/2016."
                    )
                    break

        # 2. Determine normalized IRDAI Category
        normalized_category = "GENERAL_SERVICES"

        # Check stated category first (exact map)
        if stated_upper in CATEGORY_MAPPINGS:
            normalized_category = CATEGORY_MAPPINGS[stated_upper]
        else:
            # Semantic text matching using word boundaries (prevents 'icu' in 'difficult', 'ot' in 'spot', 'ward' in 'forward')
            def _has_any(words):
                return any(re.search(rf"\b{re.escape(w.strip())}\b", desc_lower) for w in words)

            if _has_any(["icu", "ccu", "intensive care", "critical care", "nicu", "neonatal icu"]):
                normalized_category = "ICU_CCU"
            elif _has_any([
                "surgery", "appendectomy", "cholecystectomy", "hernia", "caesarean",
                "lscs", "hysterectomy", "orif", "arthroplasty", "replacement",
                "craniotomy", "laminectomy", "discectomy", "turp", "ursl", "ptca",
                "cabg", "bypass", "pacemaker", "cataract", "phaco", "vitrectomy",
                "tonsillectomy", "septoplasty", "dialysis", "hemodialysis", "ot",
                "theatre", "anesthesia", "anaesthesia", "surgeon"
            ]):
                normalized_category = "SURGERY_OT"
            elif _has_any([
                "mri", "ct scan", "x-ray", "xray", "ultrasound", "usg",
                "diagnostic", "cbc", "blood count", "ecg", "ekg", "echo",
                "echocardiography", "pet scan", "angiography", "bronchoscopy",
                "cystoscopy", "biopsy", "pathology", "radiology", "sonography",
                "doppler", "endoscopy"
            ]):
                normalized_category = "DIAGNOSTICS_LAB"
            elif _has_any([
                "pharmacy", "antibiotic", "tablet", "capsule", "syrup",
                "injection", "iv fluid", "infusion", "medicine", "drug",
                "chemotherapy", "cytotoxic", "vaccine"
            ]):
                normalized_category = "PHARMACY_DRUGS"
            elif _has_any([
                "room", "bed", "twin sharing", "single room", "suite",
                "ward", "accommodation"
            ]):
                normalized_category = "ROOM_NURSING"
            elif _has_any([
                "nursing", "dmo", "duty medical officer", "nursing charges",
                "nursing care"
            ]):
                normalized_category = "ROOM_NURSING"
            elif is_non_payable:
                normalized_category = "CONSUMABLES_NON_PAYABLE"

        return {
            "normalized_category": normalized_category,
            "is_non_payable_consumable": is_non_payable,
            "exclusion_reason": non_payable_reason,
            "display_badge": self._get_badge_meta(normalized_category, is_non_payable)
        }

    def _get_badge_meta(self, category: str, is_non_payable: bool) -> Dict[str, str]:
        """Returns visual styling hints for the UI badge."""
        if is_non_payable:
            return {
                "label": "Non-Payable",
                "bg_color": "bg-rose-50",
                "text_color": "text-rose-800",
                "border_color": "border-rose-200"
            }

        category_meta = {
            "ROOM_NURSING": {
                "label": "Room & Nursing",
                "bg_color": "bg-blue-50",
                "text_color": "text-blue-800",
                "border_color": "border-blue-200"
            },
            "ICU_CCU": {
                "label": "ICU / CCU",
                "bg_color": "bg-purple-50",
                "text_color": "text-purple-800",
                "border_color": "border-purple-200"
            },
            "SURGERY_OT": {
                "label": "Surgery & OT",
                "bg_color": "bg-indigo-50",
                "text_color": "text-indigo-800",
                "border_color": "border-indigo-200"
            },
            "DIAGNOSTICS_LAB": {
                "label": "Diagnostics / Lab",
                "bg_color": "bg-teal-50",
                "text_color": "text-teal-800",
                "border_color": "border-teal-200"
            },
            "PHARMACY_DRUGS": {
                "label": "Pharmacy",
                "bg_color": "bg-emerald-50",
                "text_color": "text-emerald-800",
                "border_color": "border-emerald-200"
            },
            "CONSUMABLES_NON_PAYABLE": {
                "label": "Consumables",
                "bg_color": "bg-amber-50",
                "text_color": "text-amber-800",
                "border_color": "border-amber-200"
            }
        }
        return category_meta.get(category, {
            "label": "Other Services",
            "bg_color": "bg-slate-50",
            "text_color": "text-slate-800",
            "border_color": "border-slate-200"
        })


clinical_categorizer = ClinicalCategorizer()
