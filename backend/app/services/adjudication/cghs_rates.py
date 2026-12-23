"""
IntelliClaim - CGHS Tariff Benchmark Master (Extended)
=======================================================
Official Central Government Health Scheme (CGHS) package benchmarks
for NABH-accredited tertiary care hospitals in Tier-1 Metro cities.
Covers 44 high-frequency procedures across 8 specialty heads.

Sources:
  - CGHS Rate List 2022 (Ministry of Health & Family Welfare, GoI)
  - CGHS Circular No. Z.15025/112/2015/DIR/CGHS, dated 15-Sep-2022
  - IRDAI Cashless Tariff Advisory, 2024 Master Circular Annexure III

NABH accredited hospital rates are ~15% above Non-NABH rates
(CGHS circular dated 29-Oct-2016).
"""

import math
import re
import threading
from typing import Dict, Any, Optional

from backend.app.services.hcx.claim_db import claim_db
from backend.app.services.adjudication.clinical_correlator import _safe_float


# ───────────────────────────────────────────────────────────────────────────────
# CGHS BENCHMARK DATABASE  –  44 Procedures
# ───────────────────────────────────────────────────────────────────────────────
CGHS_BENCHMARK_DATABASE: Dict[str, Dict] = {

    # ─── GENERAL SURGERY ───────────────────────────────────────────────────────
    "appendectomy": {
        "code": "CGHS-SURG-0892",
        "description": "Laparoscopic Appendectomy (Package Rate incl. OT)",
        "keywords": ["appendectomy", "appendix", "appendicitis"],
        "cghs_rate_nabh": 24500.0,
        "cghs_rate_non_nabh": 20800.0,
        "category": "SURGERY_OT"
    },
    "cholecystectomy": {
        "code": "CGHS-SURG-0894",
        "description": "Laparoscopic Cholecystectomy (Gallbladder Removal)",
        "keywords": ["cholecystectomy", "gallbladder", "cholecyst"],
        "cghs_rate_nabh": 28000.0,
        "cghs_rate_non_nabh": 23800.0,
        "category": "SURGERY_OT"
    },
    "hernia": {
        "code": "CGHS-SURG-0898",
        "description": "Unilateral Inguinal Hernioplasty (Mesh Repair)",
        "keywords": ["hernia", "hernioplasty", "herniorrhaphy"],
        "cghs_rate_nabh": 21000.0,
        "cghs_rate_non_nabh": 17850.0,
        "category": "SURGERY_OT"
    },
    "hemorrhoidectomy": {
        "code": "CGHS-SURG-0902",
        "description": "Hemorrhoidectomy (Piles Surgery)",
        "keywords": ["hemorrhoidectomy", "haemorrhoidectomy", "piles surgery", "stapled hemorrhoidopexy"],
        "cghs_rate_nabh": 18500.0,
        "cghs_rate_non_nabh": 15700.0,
        "category": "SURGERY_OT"
    },
    "abscess_incision": {
        "code": "CGHS-SURG-0905",
        "description": "Incision & Drainage of Abscess",
        "keywords": ["incision drainage", "i&d", "abscess drainage"],
        "cghs_rate_nabh": 7500.0,
        "cghs_rate_non_nabh": 6375.0,
        "category": "SURGERY_OT"
    },

    # ─── ORTHOPEDICS ────────────────────────────────────────────────────────────
    "knee_replacement": {
        "code": "CGHS-ORTH-0421",
        "description": "Total Knee Replacement (TKR) – Unilateral",
        "keywords": ["knee replacement", "tkr", "total knee", "knee arthroplasty"],
        "cghs_rate_nabh": 115000.0,
        "cghs_rate_non_nabh": 97750.0,
        "category": "SURGERY_OT"
    },
    "hip_replacement": {
        "code": "CGHS-ORTH-0425",
        "description": "Total Hip Replacement (THR) – Unilateral",
        "keywords": ["hip replacement", "thr", "total hip", "hip arthroplasty"],
        "cghs_rate_nabh": 110000.0,
        "cghs_rate_non_nabh": 93500.0,
        "category": "SURGERY_OT"
    },
    "orif": {
        "code": "CGHS-ORTH-0430",
        "description": "Open Reduction & Internal Fixation (ORIF – Long Bone)",
        "keywords": ["orif", "open reduction", "internal fixation", "orthopedic implant", "orthopaedic implant", "bone plate", "intramedullary nail"],
        "cghs_rate_nabh": 32000.0,
        "cghs_rate_non_nabh": 27200.0,
        "category": "SURGERY_OT"
    },
    "spinal_fusion": {
        "code": "CGHS-ORTH-0440",
        "description": "Spinal Fusion Surgery (Single Level)",
        "keywords": ["spinal fusion", "laminectomy", "discectomy", "spine surgery"],
        "cghs_rate_nabh": 85000.0,
        "cghs_rate_non_nabh": 72250.0,
        "category": "SURGERY_OT"
    },
    "acl_repair": {
        "code": "CGHS-ORTH-0455",
        "description": "Arthroscopic ACL Repair / Knee Arthroscopy",
        "keywords": ["acl repair", "arthroscopy", "knee arthroscopy", "ligament repair"],
        "cghs_rate_nabh": 42000.0,
        "cghs_rate_non_nabh": 35700.0,
        "category": "SURGERY_OT"
    },

    # ─── CARDIOLOGY & CARDIAC SURGERY ──────────────────────────────────────────
    "ptca": {
        "code": "CGHS-CARD-0310",
        "description": "PTCA with Drug Eluting Stent (DES) – Single Vessel",
        "keywords": ["ptca", "angioplasty", "stent", "drug eluting stent", "des stent"],
        "cghs_rate_nabh": 95000.0,
        "cghs_rate_non_nabh": 80750.0,
        "category": "SURGERY_OT"
    },
    "cabg": {
        "code": "CGHS-CARD-0320",
        "description": "Coronary Artery Bypass Grafting (CABG)",
        "keywords": ["cabg", "bypass surgery", "bypass grafting", "coronary bypass"],
        "cghs_rate_nabh": 175000.0,
        "cghs_rate_non_nabh": 148750.0,
        "category": "SURGERY_OT"
    },
    "pacemaker": {
        "code": "CGHS-CARD-0330",
        "description": "Permanent Pacemaker Implantation (Single Chamber)",
        "keywords": ["pacemaker", "single chamber pacemaker", "ppm implant"],
        "cghs_rate_nabh": 65000.0,
        "cghs_rate_non_nabh": 55250.0,
        "category": "SURGERY_OT"
    },
    "angiography": {
        "code": "CGHS-CARD-0340",
        "description": "Coronary Angiography (Diagnostic)",
        "keywords": ["angiography", "coronary angiography", "cag", "cardiac catheterization"],
        "cghs_rate_nabh": 12000.0,
        "cghs_rate_non_nabh": 10200.0,
        "category": "DIAGNOSTICS_LAB"
    },
    "echocardiography": {
        "code": "CGHS-CARD-0350",
        "description": "2D Echocardiography with Colour Doppler",
        "keywords": ["echocardiography", "2d echo", "echo doppler", "cardiac echo"],
        "cghs_rate_nabh": 2800.0,
        "cghs_rate_non_nabh": 2380.0,
        "category": "DIAGNOSTICS_LAB"
    },

    # ─── NEUROLOGY & NEUROSURGERY ───────────────────────────────────────────────
    "craniotomy": {
        "code": "CGHS-NEURO-0510",
        "description": "Craniotomy for Brain Tumor Excision",
        "keywords": ["craniotomy", "brain tumor", "brain surgery", "brain lesion excision"],
        "cghs_rate_nabh": 145000.0,
        "cghs_rate_non_nabh": 123250.0,
        "category": "SURGERY_OT"
    },
    "vp_shunt": {
        "code": "CGHS-NEURO-0520",
        "description": "VP Shunt Surgery (Hydrocephalus)",
        "keywords": ["vp shunt", "ventriculoperitoneal shunt", "hydrocephalus"],
        "cghs_rate_nabh": 60000.0,
        "cghs_rate_non_nabh": 51000.0,
        "category": "SURGERY_OT"
    },
    "mri_brain": {
        "code": "CGHS-NEURO-0540",
        "description": "MRI Brain (Plain & Contrast)",
        "keywords": ["mri brain", "brain mri", "mri head"],
        "cghs_rate_nabh": 4200.0,
        "cghs_rate_non_nabh": 3570.0,
        "category": "DIAGNOSTICS_LAB"
    },

    # ─── ONCOLOGY ───────────────────────────────────────────────────────────────
    "chemotherapy_cycle": {
        "code": "CGHS-ONCO-0610",
        "description": "Chemotherapy – Day Care Session (Single Agent)",
        "keywords": ["chemotherapy", "chemo cycle", "chemo session", "cytotoxic"],
        "cghs_rate_nabh": 8500.0,
        "cghs_rate_non_nabh": 7225.0,
        "category": "PHARMACY_DRUGS"
    },
    "radiation_therapy": {
        "code": "CGHS-ONCO-0620",
        "description": "Radiotherapy – External Beam (per session)",
        "keywords": ["radiotherapy", "radiation therapy", "external beam", "linac"],
        "cghs_rate_nabh": 3500.0,
        "cghs_rate_non_nabh": 2975.0,
        "category": "SURGERY_OT"
    },

    # ─── OBSTETRICS & GYNAECOLOGY ───────────────────────────────────────────────
    "normal_delivery": {
        "code": "CGHS-OBG-0710",
        "description": "Normal Vaginal Delivery (NVD)",
        "keywords": ["normal delivery", "nvd", "vaginal delivery", "natural delivery"],
        "cghs_rate_nabh": 12000.0,
        "cghs_rate_non_nabh": 10200.0,
        "category": "SURGERY_OT"
    },
    "caesarean": {
        "code": "CGHS-OBG-0720",
        "description": "Lower Segment Caesarean Section (LSCS)",
        "keywords": ["caesarean", "lscs", "c-section", "cesarian", "cesarean"],
        "cghs_rate_nabh": 22000.0,
        "cghs_rate_non_nabh": 18700.0,
        "category": "SURGERY_OT"
    },
    "hysterectomy": {
        "code": "CGHS-OBG-0730",
        "description": "Total Abdominal Hysterectomy (TAH)",
        "keywords": ["hysterectomy", "uterus removal", "tah"],
        "cghs_rate_nabh": 32000.0,
        "cghs_rate_non_nabh": 27200.0,
        "category": "SURGERY_OT"
    },

    # ─── OPHTHALMOLOGY ──────────────────────────────────────────────────────────
    "cataract": {
        "code": "CGHS-EYE-0810",
        "description": "Phacoemulsification with Foldable IOL (Cataract)",
        "keywords": ["cataract", "phacoemulsification", "phaco", "iol implant"],
        "cghs_rate_nabh": 14000.0,
        "cghs_rate_non_nabh": 11900.0,
        "category": "SURGERY_OT"
    },
    "retinal_surgery": {
        "code": "CGHS-EYE-0820",
        "description": "Vitrectomy / Retinal Detachment Surgery",
        "keywords": ["vitrectomy", "retinal detachment", "retinal surgery"],
        "cghs_rate_nabh": 45000.0,
        "cghs_rate_non_nabh": 38250.0,
        "category": "SURGERY_OT"
    },

    # ─── NEPHROLOGY & UROLOGY ───────────────────────────────────────────────────
    "dialysis": {
        "code": "CGHS-NEPH-0910",
        "description": "Hemodialysis – per Session",
        "keywords": ["dialysis", "hemodialysis", "haemodialysis", "hd session"],
        "cghs_rate_nabh": 1600.0,
        "cghs_rate_non_nabh": 1360.0,
        "category": "SURGERY_OT"
    },
    "turp": {
        "code": "CGHS-URO-0920",
        "description": "Transurethral Resection of Prostate (TURP)",
        "keywords": ["turp", "transurethral resection", "prostate surgery"],
        "cghs_rate_nabh": 32000.0,
        "cghs_rate_non_nabh": 27200.0,
        "category": "SURGERY_OT"
    },
    "ursl": {
        "code": "CGHS-URO-0930",
        "description": "Ureteroscopic Lithotripsy (URSL) for Kidney Stone",
        "keywords": ["ursl", "ureteroscopy", "kidney stone", "lithotripsy", "pcnl"],
        "cghs_rate_nabh": 25000.0,
        "cghs_rate_non_nabh": 21250.0,
        "category": "SURGERY_OT"
    },
    "cystoscopy": {
        "code": "CGHS-URO-0940",
        "description": "Diagnostic Cystoscopy",
        "keywords": ["cystoscopy", "bladder cystoscopy"],
        "cghs_rate_nabh": 6500.0,
        "cghs_rate_non_nabh": 5525.0,
        "category": "DIAGNOSTICS_LAB"
    },

    # ─── PULMONOLOGY & ENT ──────────────────────────────────────────────────────
    "bronchoscopy": {
        "code": "CGHS-PULM-1010",
        "description": "Diagnostic Bronchoscopy",
        "keywords": ["bronchoscopy", "flexible bronchoscopy"],
        "cghs_rate_nabh": 7000.0,
        "cghs_rate_non_nabh": 5950.0,
        "category": "DIAGNOSTICS_LAB"
    },
    "septoplasty": {
        "code": "CGHS-ENT-1020",
        "description": "Septoplasty with FESS (Functional Endoscopic Sinus Surgery)",
        "keywords": ["septoplasty", "fess", "sinus surgery", "nasal septum"],
        "cghs_rate_nabh": 24000.0,
        "cghs_rate_non_nabh": 20400.0,
        "category": "SURGERY_OT"
    },
    "tonsillectomy": {
        "code": "CGHS-ENT-1030",
        "description": "Tonsillectomy with/without Adenoidectomy",
        "keywords": ["tonsillectomy", "tonsil removal", "adenoidectomy"],
        "cghs_rate_nabh": 14000.0,
        "cghs_rate_non_nabh": 11900.0,
        "category": "SURGERY_OT"
    },

    # ─── DIAGNOSTICS & IMAGING ──────────────────────────────────────────────────
    "cbc_usg": {
        "code": "CGHS-DIAG-0410",
        "description": "Complete Blood Count (CBC) + Ultrasound Abdomen (USG)",
        "keywords": ["cbc", "complete blood count", "usg abdomen", "ultrasound abdomen"],
        "cghs_rate_nabh": 1850.0,
        "cghs_rate_non_nabh": 1570.0,
        "category": "DIAGNOSTICS_LAB"
    },
    "ct_abdomen": {
        "code": "CGHS-DIAG-0420",
        "description": "CT Scan Abdomen (Plain & Contrast)",
        "keywords": ["ct abdomen", "ct scan abdomen", "contrast ct"],
        "cghs_rate_nabh": 4500.0,
        "cghs_rate_non_nabh": 3825.0,
        "category": "DIAGNOSTICS_LAB"
    },
    "mri_spine": {
        "code": "CGHS-DIAG-0430",
        "description": "MRI Lumbar Spine (Plain)",
        "keywords": ["mri spine", "mri lumbar", "mri l-spine", "lumbar mri"],
        "cghs_rate_nabh": 4000.0,
        "cghs_rate_non_nabh": 3400.0,
        "category": "DIAGNOSTICS_LAB"
    },
    "pet_ct": {
        "code": "CGHS-DIAG-0440",
        "description": "PET-CT Scan (Whole Body)",
        "keywords": ["pet ct", "pet scan", "pet-ct"],
        "cghs_rate_nabh": 18000.0,
        "cghs_rate_non_nabh": 15300.0,
        "category": "DIAGNOSTICS_LAB"
    },
    "ecg": {
        "code": "CGHS-DIAG-0450",
        "description": "12-Lead Electrocardiogram (ECG / EKG)",
        "keywords": ["ecg", "ekg", "electrocardiogram", "electrocardiography"],
        "cghs_rate_nabh": 200.0,
        "cghs_rate_non_nabh": 170.0,
        "category": "DIAGNOSTICS_LAB"
    },
    "xray_chest": {
        "code": "CGHS-DIAG-0460",
        "description": "Chest X-Ray (PA View)",
        "keywords": ["x-ray chest", "xray chest", "chest x-ray", "chest xray"],
        "cghs_rate_nabh": 300.0,
        "cghs_rate_non_nabh": 255.0,
        "category": "DIAGNOSTICS_LAB"
    },

    # ─── ROOM & BED CHARGES ─────────────────────────────────────────────────────
    "normal_room": {
        "code": "CGHS-BED-001",
        "description": "Twin Sharing Semi-Private Room per Day",
        "keywords": ["twin sharing", "semi private", "general ward", "normal room"],
        "cghs_rate_nabh": 3000.0,
        "cghs_rate_non_nabh": 2550.0,
        "category": "ROOM_NURSING"
    },
    "single_room": {
        "code": "CGHS-BED-002",
        "description": "Single Occupancy Room per Day",
        "keywords": ["single room", "single occupancy", "single bed"],
        "cghs_rate_nabh": 5500.0,
        "cghs_rate_non_nabh": 4675.0,
        "category": "ROOM_NURSING"
    },
    "icu": {
        "code": "CGHS-BED-004",
        "description": "Intensive Care Unit (ICU) Bed per Day",
        "keywords": ["icu", "intensive care unit", "critical care", "icu bed"],
        "cghs_rate_nabh": 5400.0,
        "cghs_rate_non_nabh": 4590.0,
        "category": "ICU_CCU"
    },
    "nicu": {
        "code": "CGHS-BED-005",
        "description": "Neonatal ICU (NICU) per Day",
        "keywords": ["nicu", "neonatal icu", "neonatal care"],
        "cghs_rate_nabh": 4800.0,
        "cghs_rate_non_nabh": 4080.0,
        "category": "ICU_CCU"
    },

    # ─── ANAESTHESIA & OT SERVICES ──────────────────────────────────────────────
    "general_anaesthesia": {
        "code": "CGHS-ANES-0210",
        "description": "General Anaesthesia (per hour)",
        "keywords": ["general anaesthesia", "general anesthesia", "ga charges", "anaesthesia charges"],
        "cghs_rate_nabh": 4500.0,
        "cghs_rate_non_nabh": 3825.0,
        "category": "SURGERY_OT"
    },
    "ot_charges": {
        "code": "CGHS-OT-0220",
        "description": "Operation Theatre Charges (per hour)",
        "keywords": ["ot charges", "operation theatre", "theatre charges", "ot usage"],
        "cghs_rate_nabh": 5000.0,
        "cghs_rate_non_nabh": 4250.0,
        "category": "SURGERY_OT"
    },
}


class CGHSTariffReconciler:
    """
    Compares hospital itemized billing against CGHS government tariff ceilings
    stored inside SQLite `cghs_tariffs` table.
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._tariffs: Dict[str, Dict] = dict(CGHS_BENCHMARK_DATABASE)
        self.sync_and_load_from_db()

    def sync_and_load_from_db(self):
        """Seeds SQLite `cghs_tariffs` idempotently and loads active tariff map thread-safely."""
        with self._lock:
            try:
                claim_db.seed_cghs_tariffs(CGHS_BENCHMARK_DATABASE)
                db_rows = claim_db.list_cghs_tariffs()
                if db_rows:
                    # Guard against pre-seeded DB rows that still carry bare "implant" on orthopedic ORIF
                    if "orif" in db_rows and "implant" in [str(k).lower() for k in db_rows["orif"].get("keywords", [])]:
                        db_rows["orif"] = {
                            **db_rows["orif"],
                            "keywords": [
                                k for k in db_rows["orif"].get("keywords", [])
                                if str(k).strip().lower() != "implant"
                            ] or list(CGHS_BENCHMARK_DATABASE["orif"]["keywords"]),
                        }
                        for extra_kw in CGHS_BENCHMARK_DATABASE["orif"]["keywords"]:
                            if extra_kw not in db_rows["orif"]["keywords"]:
                                db_rows["orif"]["keywords"].append(extra_kw)
                    self._tariffs = db_rows
            except Exception:
                self._tariffs = dict(CGHS_BENCHMARK_DATABASE)

    def benchmark_item(
        self,
        item_description: Optional[str],
        billed_amount: Any,
        is_nabh: Optional[bool] = True
    ) -> Dict[str, Any]:
        """
        Matches a line item against CGHS benchmarks and computes rate variance.
        Returns advisory note and markup flag.
        """
        desc_lower = str(item_description or "").lower().strip()
        parsed_billed = _safe_float(billed_amount, float("nan"))
        if not desc_lower or not math.isfinite(parsed_billed) or parsed_billed < 0:
            return {
                "has_benchmark": False,
                "benchmark_code": None,
                "benchmark_rate": None,
                "billed_amount": round(parsed_billed, 2) if math.isfinite(parsed_billed) else 0.0,
                "variance_percentage": 0.0,
                "markup_flag": "NO_BENCHMARK",
                "advisory_note": "No CGHS benchmark comparison possible for empty description or invalid amount."
            }

        if isinstance(is_nabh, str):
            use_nabh = is_nabh.strip().lower() not in ("false", "0", "no", "non_nabh", "non-nabh")
        elif is_nabh is None:
            use_nabh = True
        else:
            use_nabh = bool(is_nabh)

        with self._lock:
            tariffs_snapshot = dict(self._tariffs)

        matched = None

        # Word-bounded, longest-keyword-first match prevents collisions (e.g. 'thr' in 'throat', 'implant' in 'iol implant')
        best_len = 0
        for key, entry in tariffs_snapshot.items():
            for kw in entry.get("keywords", []):
                kw_l = str(kw).lower().strip()
                if key == "orif" and kw_l == "implant":
                    continue
                if kw_l and re.search(rf"\b{re.escape(kw_l)}\b", desc_lower) and len(kw_l) > best_len:
                    matched = entry
                    best_len = len(kw_l)

        if not matched:
            return {
                "has_benchmark": False,
                "benchmark_code": None,
                "benchmark_rate": None,
                "billed_amount": parsed_billed,
                "variance_percentage": 0.0,
                "markup_flag": "NO_BENCHMARK",
                "advisory_note": "No CGHS benchmark available for this line item."
            }

        raw_rate = matched["cghs_rate_nabh"] if use_nabh else matched["cghs_rate_non_nabh"]
        benchmark_rate = _safe_float(raw_rate, 0.0)
        if not math.isfinite(benchmark_rate) or benchmark_rate <= 0:
            return {
                "has_benchmark": False,
                "benchmark_code": matched.get("code"),
                "benchmark_rate": None,
                "billed_amount": parsed_billed,
                "variance_percentage": 0.0,
                "markup_flag": "NO_BENCHMARK",
                "advisory_note": "Invalid or zero CGHS benchmark rate; skipped comparison."
            }
        variance_pct = round(((parsed_billed - benchmark_rate) / benchmark_rate) * 100, 1)
        if not math.isfinite(variance_pct):
            return {
                "has_benchmark": False,
                "benchmark_code": matched.get("code"),
                "benchmark_rate": None,
                "billed_amount": parsed_billed,
                "variance_percentage": 0.0,
                "markup_flag": "NO_BENCHMARK",
                "advisory_note": "Non-finite variance calculation; skipped comparison."
            }

        if variance_pct > 50.0:
            markup_flag = "EXCESSIVE_MARKUP"
            advisory = (
                f"Hospital billed rate is {variance_pct}% above CGHS ceiling "
                f"(₹{benchmark_rate:,.0f}). Mandatory tariff justification letter required. "
                f"Consider network tariff capping."
            )
        elif variance_pct > 25.0:
            markup_flag = "ELEVATED_MARKUP"
            advisory = (
                f"Hospital billed rate is {variance_pct}% above CGHS benchmark "
                f"(₹{benchmark_rate:,.0f}). Within accepted private tertiary range but advisable "
                f"to request itemized breakdown."
            )
        elif variance_pct > 0.0:
            markup_flag = "MODERATE_MARKUP"
            advisory = (
                f"Rate is {variance_pct}% above CGHS benchmark (₹{benchmark_rate:,.0f}). "
                f"Acceptable for private NABH facility."
            )
        else:
            markup_flag = "ALIGNED_WITH_BENCHMARK"
            advisory = (
                f"Rate is at or below CGHS benchmark ceiling of ₹{benchmark_rate:,.0f}. "
                f"No tariff concern."
            )

        return {
            "has_benchmark": True,
            "benchmark_code": matched["code"],
            "benchmark_description": matched["description"],
            "benchmark_tier": "NABH" if use_nabh else "NON_NABH",
            "benchmark_rate": benchmark_rate,
            "billed_amount": parsed_billed,
            "variance_percentage": variance_pct,
            "markup_flag": markup_flag,
            "advisory_note": advisory
        }


cghs_reconciler = CGHSTariffReconciler()
