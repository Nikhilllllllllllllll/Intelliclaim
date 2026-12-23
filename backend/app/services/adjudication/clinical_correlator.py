"""
IntelliClaim - Clinical Correlation & ICD-10 Diagnosis Validator (Expanded)
==========================================================================
Cross-examines declared clinical diagnosis from Discharge Summaries
against itemized hospital billing rows to catch unbundled or irrelevant charges.
Enforces IRDAI 2024 Master Circular Rule 4(a) on Medically Necessary Treatment.
Covers 38 comprehensive inpatient care pathways across Indian tertiary hospitals.
"""

import math
import re
from typing import Dict, Any, List, Optional, Tuple


def safe_float(val: Any, default: float = 0.0) -> float:
    """Safely converts formatted currency strings (e.g., 'Rs. 50,000.00') or numbers to finite float."""
    if val is None or isinstance(val, bool) or val == "":
        return default
    if isinstance(val, (int, float)):
        f = float(val)
        return f if math.isfinite(f) else default
    s = str(val).strip()
    if not s:
        return default
    is_neg = s.startswith("-") or bool(re.search(r"(?:^|Rs\.?|INR|₹)\s*-", s, re.IGNORECASE))
    cleaned = re.sub(r"[^\d.]", "", s).strip(".")
    if not cleaned:
        return default
    if cleaned.count(".") > 1:
        parts = cleaned.split(".")
        cleaned = "".join(parts[:-1]) + "." + parts[-1]
    try:
        out = float(cleaned)
        if not math.isfinite(out):
            return default
        return -out if is_neg else out
    except ValueError:
        return default


_safe_float = safe_float


_TOPICAL_ANTISEPTIC_RE = re.compile(
    r"\b(?:"
    r"(?:ethyl|isopropyl|rubbing)?\s*(?:alcohol|spirit)\s+(?:swabs?|preps?|pads?|wipes?|rubs?|saniti[sz]ers?|disinfectants?)"
    r"|rubbing\s+alcohol"
    r"|alcohol\s+hand\s+rub"
    r"|(?:alcohol[-\s]+based\s+)?hand\s+rub"
    r"|isopropyl(?:\s+alcohol)?"
    r"|(?:hand\s+)?saniti[sz]er"
    r"|antiseptic(?:\s+(?:solution|wipe|swab))?"
    r"|povidone(?:\s+iodine)?"
    r"|chlorhexidine"
    r"|disinfectant"
    r")\b",
    re.IGNORECASE,
)


# Clinical knowledge graph mapping ICD-10 codes to expected care pathways
ICD10_CLINICAL_PATHWAYS: Dict[str, Dict[str, Any]] = {
    "K35.80": {
        "title": "Acute Appendicitis, other and unspecified",
        "keywords": ["appendicitis", "appendix", "appendectomy", "k35"],
        "expected_procedures": ["appendectomy", "laparoscopic appendectomy", "lap appendectomy", "open appendectomy"],
        "expected_categories": ["SURGERY_OT", "ROOM_RENT", "PHARMACY", "DIAGNOSTICS_LAB", "CONSULTATION"],
        "incongruent_keywords": ["stent", "angioplasty", "cataract", "knee replacement", "arthroscopy", "pacemaker", "dialysis", "chemotherapy"],
        "typical_los_days": (1, 4),
        "typical_room_type": ["TWIN_SHARING", "GENERAL_WARD", "SINGLE_PRIVATE"]
    },
    "I21.9": {
        "title": "Acute Myocardial Infarction, unspecified",
        "keywords": ["myocardial infarction", "heart attack", "coronary", "cad", "i21", "nste-acs", "stemi"],
        "expected_procedures": ["coronary angiography", "ptca", "angioplasty", "stenting", "thrombolysis"],
        "expected_categories": ["ICU_CCU", "SURGERY_OT", "PHARMACY", "DIAGNOSTICS_LAB", "CONSULTATION"],
        "incongruent_keywords": ["appendectomy", "cholecystectomy", "cataract", "tonsillectomy", "knee replacement", "caesarean"],
        "typical_los_days": (2, 7),
        "typical_room_type": ["ICU", "CCU", "STEP_DOWN_ICU"]
    },
    "M17.11": {
        "title": "Unilateral primary osteoarthritis, right knee",
        "keywords": ["osteoarthritis", "knee", "tkr", "arthroplasty", "m17"],
        "expected_procedures": ["total knee replacement", "tkr", "knee arthroplasty", "arthroscopy"],
        "expected_categories": ["SURGERY_OT", "IMPLANTS", "ROOM_RENT", "PHARMACY", "PHYSIOTHERAPY"],
        "incongruent_keywords": ["stent", "angiography", "dialysis", "appendectomy", "chemotherapy", "ventilator"],
        "typical_los_days": (3, 6),
        "typical_room_type": ["SINGLE_PRIVATE", "TWIN_SHARING"]
    },
    "K80.0": {
        "title": "Calculus of gallbladder with acute cholecystitis",
        "keywords": ["cholecystitis", "gallbladder", "gall stones", "cholecystectomy", "k80"],
        "expected_procedures": ["laparoscopic cholecystectomy", "open cholecystectomy"],
        "expected_categories": ["SURGERY_OT", "ROOM_RENT", "PHARMACY", "DIAGNOSTICS_LAB"],
        "incongruent_keywords": ["stent", "cataract", "knee", "dialysis", "craniotomy"],
        "typical_los_days": (2, 5),
        "typical_room_type": ["TWIN_SHARING", "SINGLE_PRIVATE"]
    },
    "A09": {
        "title": "Infectious gastroenteritis and colitis, unspecified",
        "keywords": ["gastroenteritis", "acute gastroenteritis", "age", "dehydration", "loose stools", "a09"],
        "expected_procedures": ["iv fluid resuscitation", "supportive care", "rehydration"],
        "expected_categories": ["ROOM_RENT", "PHARMACY", "DIAGNOSTICS_LAB", "CONSULTATION"],
        "incongruent_keywords": ["surgery", "ot charges", "stent", "implants", "laparoscopy", "anaesthesia"],
        "typical_los_days": (1, 3),
        "typical_room_type": ["GENERAL_WARD", "TWIN_SHARING"]
    },
    "O82": {
        "title": "Encounter for caesarean delivery",
        "keywords": ["caesarean", "c-section", "lscs", "delivery", "obstetric", "o82"],
        "expected_procedures": ["lower segment caesarean section", "lscs", "caesarean delivery"],
        "expected_categories": ["SURGERY_OT", "ROOM_RENT", "PHARMACY", "PAEDIATRIC_CARE"],
        "incongruent_keywords": ["cardiac", "stent", "orthopaedic", "neurosurgery", "dialysis"],
        "typical_los_days": (3, 5),
        "typical_room_type": ["SINGLE_PRIVATE", "DELUXE"]
    },
    "A90": {
        "title": "Dengue Fever with thrombocytopenia",
        "keywords": ["dengue", "dengue hemorrhagic", "thrombocytopenia", "platelet count", "a90"],
        "expected_procedures": ["platelet transfusion", "iv fluid therapy", "vital monitoring"],
        "expected_categories": ["ROOM_RENT", "DIAGNOSTICS_LAB", "PHARMACY", "BLOOD_BANK"],
        "incongruent_keywords": ["surgery", "implant", "cataract", "hernia", "angioplasty"],
        "typical_los_days": (3, 6),
        "typical_room_type": ["GENERAL_WARD", "TWIN_SHARING", "ICU_CCU"]
    },
    "B54": {
        "title": "Unspecified malaria (Plasmodium vivax / falciparum)",
        "keywords": ["malaria", "plasmodium", "artesunate", "falciparum", "vivax", "b54"],
        "expected_procedures": ["antimalarial iv therapy", "fever workup", "parasite smear"],
        "expected_categories": ["ROOM_RENT", "DIAGNOSTICS_LAB", "PHARMACY"],
        "incongruent_keywords": ["surgery", "stent", "replacement", "arthroplasty"],
        "typical_los_days": (2, 5),
        "typical_room_type": ["GENERAL_WARD", "TWIN_SHARING"]
    },
    "A41.9": {
        "title": "Sepsis, unspecified organism (Septic Shock)",
        "keywords": ["sepsis", "septic shock", "bacteremia", "multi-organ", "a41"],
        "expected_procedures": ["blood culture", "broad spectrum iv antibiotics", "vasopressor support", "icu care"],
        "expected_categories": ["ICU_CCU", "DIAGNOSTICS_LAB", "PHARMACY"],
        "incongruent_keywords": ["cosmetic", "cataract", "routine delivery"],
        "typical_los_days": (4, 14),
        "typical_room_type": ["ICU_CCU"]
    },
    "K85.9": {
        "title": "Acute Pancreatitis, unspecified",
        "keywords": ["pancreatitis", "amylase", "lipase", "acute pancreatitis", "k85"],
        "expected_procedures": ["ct abdomen", "aggressive iv hydration", "bowel rest", "analgesia"],
        "expected_categories": ["ROOM_RENT", "DIAGNOSTICS_LAB", "PHARMACY", "ICU_CCU"],
        "incongruent_keywords": ["cataract", "stent", "knee replacement", "tonsillectomy"],
        "typical_los_days": (3, 8),
        "typical_room_type": ["TWIN_SHARING", "ICU_CCU"]
    },
    "K40.90": {
        "title": "Unilateral Inguinal Hernia, without obstruction or gangrene",
        "keywords": ["inguinal hernia", "hernia repair", "hernioplasty", "mesh repair", "k40"],
        "expected_procedures": ["inguinal hernioplasty", "open mesh repair", "laparoscopic tepp", "tapp"],
        "expected_categories": ["SURGERY_OT", "IMPLANTS", "ROOM_RENT", "PHARMACY"],
        "incongruent_keywords": ["cardiac", "stent", "angioplasty", "dialysis"],
        "typical_los_days": (1, 3),
        "typical_room_type": ["TWIN_SHARING", "SINGLE_PRIVATE"]
    },
    "H26.9": {
        "title": "Cataract, unspecified",
        "keywords": ["cataract", "lens opacity", "phaco", "iol", "h26"],
        "expected_procedures": ["phacoemulsification", "intraocular lens implantation", "iol"],
        "expected_categories": ["DAYCARE", "IMPLANTS", "SURGERY_OT"],
        "incongruent_keywords": ["icu", "ventilator", "laparoscopy", "dialysis"],
        "typical_los_days": (0, 1),
        "typical_room_type": ["DAYCARE", "TWIN_SHARING"]
    },
    "I63.9": {
        "title": "Cerebral infarction, unspecified (Ischemic Stroke)",
        "keywords": ["ischemic stroke", "cva", "infarction", "hemiplegia", "i63"],
        "expected_procedures": ["mri brain", "thrombolysis", "neuro intensive care", "antiplatelet therapy"],
        "expected_categories": ["ICU_CCU", "DIAGNOSTICS_LAB", "PHARMACY", "PHYSIOTHERAPY"],
        "incongruent_keywords": ["appendectomy", "knee replacement", "cataract"],
        "typical_los_days": (4, 10),
        "typical_room_type": ["ICU_CCU", "STEP_DOWN_ICU"]
    },
    "N18.9": {
        "title": "Chronic Kidney Disease, stage 5 (End-Stage Renal Disease)",
        "keywords": ["chronic kidney disease", "ckd", "esrd", "dialysis", "creatinine", "n18"],
        "expected_procedures": ["hemodialysis", "av fistula dialysis", "erythropoietin"],
        "expected_categories": ["DIALYSIS", "PHARMACY", "DIAGNOSTICS_LAB"],
        "incongruent_keywords": ["cataract", "tonsillectomy", "cosmetic"],
        "typical_los_days": (1, 3),
        "typical_room_type": ["DAYCARE", "GENERAL_WARD"]
    },
    "N20.1": {
        "title": "Calculus of ureter (Ureteric Stone)",
        "keywords": ["ureteric calculus", "ureteric stone", "hydronephrosis", "ursl", "n20"],
        "expected_procedures": ["ureteroscopy", "ursl", "dj stenting", "laser lithotripsy"],
        "expected_categories": ["SURGERY_OT", "IMPLANTS", "ROOM_RENT", "DIAGNOSTICS_LAB"],
        "incongruent_keywords": ["cardiac", "stent coronary", "knee replacement"],
        "typical_los_days": (1, 2),
        "typical_room_type": ["TWIN_SHARING", "DAYCARE"]
    },
    "S72.0": {
        "title": "Fracture of neck of femur (Hip Fracture)",
        "keywords": ["femur fracture", "neck of femur", "hip fracture", "hemiarthroplasty", "s72"],
        "expected_procedures": ["bipolar hemiarthroplasty", "dhs fixation", "cannulated screw fixation"],
        "expected_categories": ["SURGERY_OT", "IMPLANTS", "ROOM_RENT", "PHARMACY"],
        "incongruent_keywords": ["cataract", "appendectomy", "dialysis"],
        "typical_los_days": (4, 8),
        "typical_room_type": ["SINGLE_PRIVATE", "TWIN_SHARING"]
    },
    "M51.2": {
        "title": "Other specified intervertebral disc displacement (Lumbar PIVD)",
        "keywords": ["pivd", "disc herniation", "sciatica", "lumbar discectomy", "m51"],
        "expected_procedures": ["microdiscectomy", "lumbar laminectomy", "discectomy"],
        "expected_categories": ["SURGERY_OT", "ROOM_RENT", "PHARMACY", "PHYSIOTHERAPY"],
        "incongruent_keywords": ["cardiac stent", "cataract", "cholecystectomy"],
        "typical_los_days": (2, 5),
        "typical_room_type": ["SINGLE_PRIVATE", "TWIN_SHARING"]
    },
    "E11.1": {
        "title": "Type 2 diabetes mellitus with ketoacidosis",
        "keywords": ["dka", "diabetic ketoacidosis", "hyperglycemia", "e11"],
        "expected_procedures": ["regular insulin infusion", "electrolyte correction", "arterial blood gas"],
        "expected_categories": ["ICU_CCU", "DIAGNOSTICS_LAB", "PHARMACY"],
        "incongruent_keywords": ["surgical implants", "cosmetic", "cataract"],
        "typical_los_days": (2, 5),
        "typical_room_type": ["ICU_CCU", "TWIN_SHARING"]
    },
    "J18.9": {
        "title": "Pneumonia, unspecified organism",
        "keywords": ["pneumonia", "lower respiratory tract infection", "lrti", "consolidation", "j18"],
        "expected_procedures": ["chest x-ray", "iv antibiotic therapy", "oxygen therapy", "nebulization"],
        "expected_categories": ["ROOM_RENT", "DIAGNOSTICS_LAB", "PHARMACY"],
        "incongruent_keywords": ["surgery", "ot charges", "stent", "arthroscopy"],
        "typical_los_days": (3, 7),
        "typical_room_type": ["GENERAL_WARD", "TWIN_SHARING"]
    },
    "J45.9": {
        "title": "Asthma, unspecified (Acute Severe Asthma)",
        "keywords": ["asthma", "bronchospasm", "status asthmaticus", "wheezing", "j45"],
        "expected_procedures": ["bronchodilator nebulization", "iv hydrocortisone", "oxygen therapy"],
        "expected_categories": ["ROOM_RENT", "PHARMACY", "DIAGNOSTICS_LAB"],
        "incongruent_keywords": ["surgery", "implants", "orthopaedic", "stent"],
        "typical_los_days": (1, 3),
        "typical_room_type": ["GENERAL_WARD", "TWIN_SHARING"]
    },
    "J44.1": {
        "title": "COPD with acute exacerbation",
        "keywords": ["copd", "emphysema", "chronic bronchitis", "co2 retention", "j44"],
        "expected_procedures": ["bipap non-invasive ventilation", "nebulization", "steroid therapy"],
        "expected_categories": ["ICU_CCU", "ROOM_RENT", "PHARMACY", "DIAGNOSTICS_LAB"],
        "incongruent_keywords": ["surgery", "knee replacement", "cataract"],
        "typical_los_days": (3, 7),
        "typical_room_type": ["STEP_DOWN_ICU", "TWIN_SHARING"]
    },
    "N40.1": {
        "title": "Benign prostatic hyperplasia with lower urinary tract symptoms",
        "keywords": ["bph", "prostate enlargement", "turp", "retention of urine", "n40"],
        "expected_procedures": ["transurethral resection of prostate", "turp", "laser prostatectomy"],
        "expected_categories": ["SURGERY_OT", "ROOM_RENT", "PHARMACY"],
        "incongruent_keywords": ["cardiac", "stent", "cataract", "orthopaedic"],
        "typical_los_days": (2, 4),
        "typical_room_type": ["TWIN_SHARING", "SINGLE_PRIVATE"]
    },
    "M16.9": {
        "title": "Osteoarthritis of hip, unspecified",
        "keywords": ["hip osteoarthritis", "thr", "total hip replacement", "m16"],
        "expected_procedures": ["total hip replacement", "thr", "hip arthroplasty"],
        "expected_categories": ["SURGERY_OT", "IMPLANTS", "ROOM_RENT", "PHARMACY"],
        "incongruent_keywords": ["stent", "angiography", "cataract", "dialysis"],
        "typical_los_days": (4, 7),
        "typical_room_type": ["SINGLE_PRIVATE", "TWIN_SHARING"]
    },
    "J35.0": {
        "title": "Chronic tonsillitis",
        "keywords": ["tonsillitis", "tonsillectomy", "tonsillar hypertrophy", "j35"],
        "expected_procedures": ["tonsillectomy", "adenotonsillectomy"],
        "expected_categories": ["SURGERY_OT", "ROOM_RENT", "PHARMACY"],
        "incongruent_keywords": ["icu", "stent", "laparoscopy", "knee replacement"],
        "typical_los_days": (1, 2),
        "typical_room_type": ["DAYCARE", "TWIN_SHARING"]
    },
    "K25.0": {
        "title": "Acute gastric ulcer with hemorrhage",
        "keywords": ["gastric ulcer", "hematemesis", "upper gi bleed", "k25"],
        "expected_procedures": ["upper gi endoscopy", "endoscopic hemoclip application", "iv ppi infusion"],
        "expected_categories": ["DIAGNOSTICS_LAB", "SURGERY_OT", "ROOM_RENT", "PHARMACY"],
        "incongruent_keywords": ["knee replacement", "cataract", "tonsillectomy"],
        "typical_los_days": (2, 5),
        "typical_room_type": ["ICU_CCU", "TWIN_SHARING"]
    },
    "I50.9": {
        "title": "Heart failure, unspecified (Congestive Cardiac Failure)",
        "keywords": ["heart failure", "ccf", "pulmonary edema", "bnp", "i50"],
        "expected_procedures": ["echocardiography", "iv furosemide diuresis", "fluid management"],
        "expected_categories": ["ICU_CCU", "ROOM_RENT", "DIAGNOSTICS_LAB", "PHARMACY"],
        "incongruent_keywords": ["laparoscopy", "cataract", "hernioplasty"],
        "typical_los_days": (3, 7),
        "typical_room_type": ["ICU_CCU", "TWIN_SHARING"]
    },
    "C50.9": {
        "title": "Malignant neoplasm of breast, unspecified",
        "keywords": ["breast cancer", "carcinoma breast", "mastectomy", "c50"],
        "expected_procedures": ["modified radical mastectomy", "mrm", "axillary lymph node dissection", "lumpectomy"],
        "expected_categories": ["SURGERY_OT", "ROOM_RENT", "PHARMACY", "DIAGNOSTICS_LAB"],
        "incongruent_keywords": ["coronary stent", "knee replacement", "cataract"],
        "typical_los_days": (3, 6),
        "typical_room_type": ["SINGLE_PRIVATE", "TWIN_SHARING"]
    },
    "D25.9": {
        "title": "Leiomyoma of uterus, unspecified (Uterine Fibroid)",
        "keywords": ["uterine fibroid", "leiomyoma", "hysterectomy", "myomectomy", "d25"],
        "expected_procedures": ["total abdominal hysterectomy", "tah", "laparoscopic hysterectomy", "myomectomy"],
        "expected_categories": ["SURGERY_OT", "ROOM_RENT", "PHARMACY"],
        "incongruent_keywords": ["stent", "angiography", "cataract", "knee replacement"],
        "typical_los_days": (2, 4),
        "typical_room_type": ["TWIN_SHARING", "SINGLE_PRIVATE"]
    },
    "S06.0": {
        "title": "Concussion / Mild Traumatic Brain Injury",
        "keywords": ["head injury", "concussion", "tbi", "neurological monitoring", "s06"],
        "expected_procedures": ["ncct brain", "gcs monitoring", "anti-edema measures"],
        "expected_categories": ["ICU_CCU", "DIAGNOSTICS_LAB", "ROOM_RENT", "PHARMACY"],
        "incongruent_keywords": ["cataract", "hernia", "tonsillectomy"],
        "typical_los_days": (2, 4),
        "typical_room_type": ["ICU_CCU", "TWIN_SHARING"]
    },
    "K56.6": {
        "title": "Other and unspecified intestinal obstruction",
        "keywords": ["intestinal obstruction", "bowel obstruction", "laparotomy", "k56"],
        "expected_procedures": ["exploratory laparotomy", "adhesiolysis", "nasogastric decompression"],
        "expected_categories": ["SURGERY_OT", "ICU_CCU", "ROOM_RENT", "PHARMACY"],
        "incongruent_keywords": ["cataract", "knee replacement", "tonsillectomy"],
        "typical_los_days": (4, 10),
        "typical_room_type": ["ICU_CCU", "TWIN_SHARING"]
    },
    "L03.9": {
        "title": "Cellulitis, unspecified",
        "keywords": ["cellulitis", "erysipelas", "skin infection", "wound debridement", "l03"],
        "expected_procedures": ["wound debridement", "iv antibiotic therapy", "blood sugar control"],
        "expected_categories": ["ROOM_RENT", "PHARMACY", "DIAGNOSTICS_LAB", "SURGERY_OT"],
        "incongruent_keywords": ["coronary stent", "cataract", "hysterectomy"],
        "typical_los_days": (3, 7),
        "typical_room_type": ["GENERAL_WARD", "TWIN_SHARING"]
    },
    "N39.0": {
        "title": "Urinary tract infection, site not specified (Urosepsis)",
        "keywords": ["uti", "urinary tract infection", "pyelonephritis", "urosepsis", "n39"],
        "expected_procedures": ["urine culture", "iv cephalosporin", "ultrasound kub"],
        "expected_categories": ["ROOM_RENT", "DIAGNOSTICS_LAB", "PHARMACY"],
        "incongruent_keywords": ["surgery", "ot charges", "stent coronary", "implants"],
        "typical_los_days": (2, 5),
        "typical_room_type": ["GENERAL_WARD", "TWIN_SHARING"]
    },
    "T14.9": {
        "title": "Road Traffic Accident (RTA) & Polytrauma Injury",
        "keywords": ["rta", "road traffic accident", "polytrauma", "vehicular accident", "trauma", "t14"],
        "expected_procedures": ["wound suturing", "orif", "debridement", "ct trauma", "stabilization", "tetanus"],
        "expected_categories": ["ICU_CCU", "SURGERY_OT", "DIAGNOSTICS_LAB", "PHARMACY", "ROOM_RENT"],
        "incongruent_keywords": ["cataract", "caesarean", "dialysis", "chemotherapy"],
        "typical_los_days": (2, 10),
        "typical_room_type": ["ICU_CCU", "TWIN_SHARING"],
        "is_accident": True
    },
    "T30.0": {
        "title": "Thermal / Chemical Burns (Second or Third Degree)",
        "keywords": ["burn", "burns", "scald", "thermal injury", "chemical burn", "t30"],
        "expected_procedures": ["burn dressing", "debridement", "skin grafting", "iv resuscitation"],
        "expected_categories": ["ICU_CCU", "SURGERY_OT", "PHARMACY", "ROOM_RENT"],
        "incongruent_keywords": ["cataract", "tonsillectomy", "stent coronary"],
        "typical_los_days": (3, 14),
        "typical_room_type": ["ICU_CCU", "SINGLE_PRIVATE"],
        "is_accident": True
    },
    "T63.0": {
        "title": "Snakebite Envenomation / Accidental Poisoning Emergency",
        "keywords": ["snakebite", "snake bite", "envenomation", "poisoning", "toxic ingestion", "t63"],
        "expected_procedures": ["anti-snake venom", "asv", "gastric lavage", "icu monitoring", "ventilator"],
        "expected_categories": ["ICU_CCU", "PHARMACY", "DIAGNOSTICS_LAB"],
        "incongruent_keywords": ["knee replacement", "cataract", "hernia"],
        "typical_los_days": (2, 6),
        "typical_room_type": ["ICU_CCU"],
        "is_accident": True
    },
    "S52.5": {
        "title": "Fracture of lower end of radius / forearm (Accidental Fall)",
        "keywords": ["radius fracture", "forearm fracture", "colles fracture", "wrist fracture", "s52"],
        "expected_procedures": ["orif", "closed reduction", "pop cast", "k-wire fixation"],
        "expected_categories": ["SURGERY_OT", "IMPLANTS", "DIAGNOSTICS_LAB", "ROOM_RENT"],
        "incongruent_keywords": ["coronary stent", "dialysis", "chemotherapy"],
        "typical_los_days": (1, 3),
        "typical_room_type": ["DAYCARE", "GENERAL_WARD", "TWIN_SHARING"],
        "is_accident": True
    },
    "I82.4": {
        "title": "Acute Deep Vein Thrombosis (DVT) / Post-Op Complication",
        "keywords": ["dvt", "deep vein thrombosis", "pulmonary embolism", "thromboembolism", "i82"],
        "expected_procedures": ["venous doppler", "lmwh enoxaparin", "anticoagulation therapy"],
        "expected_categories": ["DIAGNOSTICS_LAB", "PHARMACY", "ROOM_RENT"],
        "incongruent_keywords": ["cataract", "cosmetic", "tonsillectomy"],
        "typical_los_days": (3, 7),
        "typical_room_type": ["TWIN_SHARING", "ICU_CCU"]
    },
    "T81.4": {
        "title": "Post-Procedural Infection / In-Hospital Surgical Complication",
        "keywords": ["post-operative infection", "surgical site infection", "ssi", "gossypiboma", "retained sponge", "t81"],
        "expected_procedures": ["re-exploration", "wound debridement", "culture sensitivity", "iv antibiotics"],
        "expected_categories": ["SURGERY_OT", "PHARMACY", "DIAGNOSTICS_LAB", "ROOM_RENT"],
        "incongruent_keywords": ["cataract", "normal delivery"],
        "typical_los_days": (3, 10),
        "typical_room_type": ["SINGLE_PRIVATE", "ICU_CCU"]
    }
}

EXCLUSION_RISK_KEYWORDS = [
    "alcohol", "intoxication", "ethanol", "drunk driving", "bac positive",
    "substance abuse", "narcotic abuse", "self-inflicted", "suicide attempt",
    "cosmetic surgery", "aesthetic rhinoplasty", "liposuction", "infertility", "ivf"
]

HOSPITAL_NEVER_EVENT_KEYWORDS = [
    "retained sponge", "gossypiboma", "retained gauze", "retained instrument",
    "wrong site surgery", "wrong patient procedure", "incompatible blood transfusion",
    "iatrogenic error", "hospital negligence", "unsterile instrument"
]


class ClinicalCorrelationEngine:
    """
    Validates clinical alignment between hospital diagnosis, itemized billing rows,
    and drug posology quantities against inpatient length of stay.
    """

    def infer_or_match_diagnosis(self, diagnosis_string: Optional[str]) -> Optional[Tuple[str, Dict[str, Any]]]:
        """Matches a diagnosis string or ICD-10 code using word boundaries to avoid substring collisions."""
        diag_lower = str(diagnosis_string or "").lower().strip()
        if not diag_lower:
            return None

        # 1. Direct ICD-10 code match (word-bounded)
        for code, pathway in ICD10_CLINICAL_PATHWAYS.items():
            if re.search(rf"\b{re.escape(code.lower())}\b", diag_lower):
                return code, pathway

        # 2. Keyword match (word-bounded, preferring longest/most specific phrase)
        best_match: Optional[Tuple[str, Dict[str, Any]]] = None
        best_len = 0
        for code, pathway in ICD10_CLINICAL_PATHWAYS.items():
            for kw in pathway["keywords"]:
                if re.search(rf"\b{re.escape(kw.lower())}\b", diag_lower) and len(kw) > best_len:
                    best_match = (code, pathway)
                    best_len = len(kw)

        return best_match

    @staticmethod
    def _has_unnegated_keyword(text: Optional[str], kw: str) -> bool:
        """Matches keyword only when NOT negated by pre- or post-context in the same clause."""
        raw_text = str(text or "")
        if not raw_text:
            return False
        pattern = re.compile(rf"(?<!non-)\b{re.escape(kw)}\b", re.IGNORECASE)
        neg_prefix = re.compile(
            r"(?:^|\b)(?:no|not|denies|denied|deny|negative\s+for|negative|never|without|"
            r"ruled\s+out|rule\s+out|r/o|to\s+exclude|suspected|absent|nil|non)\b(?:\s+\w+){0,4}\s*$",
            re.IGNORECASE,
        )
        neg_suffix = re.compile(
            r"^\s*(?:\w+\s+){0,3}(?:ruled\s+out|negative|absent|excluded|not\s+found|not\s+seen)\b",
            re.IGNORECASE,
        )
        for m in pattern.finditer(raw_text):
            ctx = raw_text[max(0, m.start() - 48):m.start()]
            # Restrict context to current sentence/clause so prior sentence negation never hides later positive
            clause = re.split(r"[.;\n]", ctx)[-1]
            post_ctx = raw_text[m.end():min(len(raw_text), m.end() + 48)]
            post_clause = re.split(r"[.;\n]", post_ctx)[0]
            if not neg_prefix.search(clause) and not neg_suffix.search(post_clause):
                return True
        return False

    def correlate(
        self,
        diagnosis_text: Optional[str],
        line_items: Optional[List[Dict[str, Any]]],
        actual_los_days: int = 2,
        clinical_notes: Optional[str] = "",
        mlc_or_fir_number: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Cross-evaluates line items against clinical diagnosis, accident/MLC rules,
        statutory exclusions (intoxication/cosmetic), hospital surgical never-events,
        and medication quantities against inpatient length of stay.
        """
        safe_diag = str(diagnosis_text or "")
        safe_notes = str(clinical_notes or "")
        safe_items = [i for i in (line_items or []) if isinstance(i, dict)]
        safe_los = max(0, int(_safe_float(actual_los_days, 2.0)))

        combined_text = f"{safe_diag} {safe_notes}".lower()
        # Strip benign topical antiseptic terms (alcohol swab, hand rub, etc.) before checking alcohol/ethanol
        combined_text_no_topical = _TOPICAL_ANTISEPTIC_RE.sub(" ", combined_text)

        # 0. Scan for Statutory Policy Exclusions (Negation-aware) & In-Hospital Surgical Never-Events
        exclusion_alerts = [
            kw for kw in EXCLUSION_RISK_KEYWORDS
            if self._has_unnegated_keyword(
                combined_text_no_topical if kw in ("alcohol", "ethanol") else combined_text,
                kw,
            )
        ]
        never_event_alerts = [
            kw for kw in HOSPITAL_NEVER_EVENT_KEYWORDS
            if self._has_unnegated_keyword(combined_text, kw)
        ]
        for item in safe_items:
            d_l = str(item.get("description") or "").lower()
            d_l_no_topical = _TOPICAL_ANTISEPTIC_RE.sub(" ", d_l)
            for kw in EXCLUSION_RISK_KEYWORDS:
                target_txt = d_l_no_topical if kw in ("alcohol", "ethanol") else d_l
                if self._has_unnegated_keyword(target_txt, kw) and kw not in exclusion_alerts:
                    exclusion_alerts.append(kw)
            for kw in HOSPITAL_NEVER_EVENT_KEYWORDS:
                if self._has_unnegated_keyword(d_l, kw) and kw not in never_event_alerts:
                    never_event_alerts.append(kw)

        match = self.infer_or_match_diagnosis(safe_diag)
        if not match:
            # Explicit UNMAPPED pathway instead of silently defaulting to Appendicitis!
            return {
                "is_clinically_coherent": False,
                "requires_specialist_review": True,
                "is_unmapped_diagnosis": True,
                "is_accident": bool(re.search(r"\b(?:accident|trauma|rta|fracture|burn)\b", combined_text)),
                "mlc_required_missing": False,
                "exclusion_alerts": exclusion_alerts,
                "hospital_never_event_alerts": never_event_alerts,
                "coherence_score": 0.40,
                "icd10_code": "UNMAPPED",
                "diagnosis_title": safe_diag or "Unspecified Clinical Diagnosis",
                "expected_procedures": [],
                "matched_procedures": [],
                "has_expected_procedure": False,
                "incongruent_flags": [],
                "medication_volume_alerts": [],
                "los_assessment": {
                    "actual_los_days": safe_los,
                    "benchmark_typical_los": "Requires Medical Officer Review",
                    "is_los_clinically_reasonable": True
                },
                "advisory": (
                    f"UNMAPPED CLINICAL PATHWAY: Diagnosis '{safe_diag}' is outside the 38 standard automated "
                    f"ICD-10 templates. Do not auto-reject — route to Insurer Medical Officer for clinical review."
                )
            }

        code, pathway = match
        is_accident = bool(pathway.get("is_accident", False)) or bool(
            re.search(r"\b(?:rta|road\s+traffic|accident|accidental)\b", combined_text)
        )
        mlc_required_missing = is_accident and not (
            mlc_or_fir_number or bool(re.search(r"\b(?:mlc|fir|medico-legal|police)\b", combined_text))
        )

        incongruent_flags = []
        matched_procedures = []
        medication_volume_alerts = []
        has_expected_procedure = False

        for item in safe_items:
            raw_desc = str(item.get("description") or "")
            desc = raw_desc.lower()
            amt = _safe_float(item.get("amount"), 0.0)
            qty = _safe_float(item.get("quantity"), 1.0)
            cat = str(item.get("normalized_category") or item.get("category") or "").upper()

            # 1. Check if line item satisfies expected procedure (word-bounded so 'iol' never matches 'biological')
            for proc in pathway["expected_procedures"]:
                if re.search(rf"\b{re.escape(proc)}\b", desc):
                    has_expected_procedure = True
                    matched_procedures.append({
                        "description": raw_desc,
                        "matched_standard_procedure": proc,
                        "amount": amt
                    })
                    break

            # 2. Check for incongruent / suspect charges
            for bad_kw in pathway["incongruent_keywords"]:
                if re.search(r"\b" + re.escape(bad_kw) + r"\b", desc):
                    incongruent_flags.append({
                        "description": item.get("description"),
                        "amount": amt,
                        "flagged_token": bad_kw,
                        "reason": f"Item '{item.get('description')}' is clinically incompatible with diagnosis '{pathway['title']}' ({code})."
                    })
                    break

            # 3. Check for abnormal medication quantities vs Length of Stay (IRDAI Posology Check)
            if cat in ["PHARMACY", "PHARMACY_DRUGS"] or re.search(r"\b(?:inj|injection|vial|ampoule|tablet|tablets)\b", desc):
                max_reasonable_qty = max(safe_los * 4, 8)
                if qty > max_reasonable_qty:
                    medication_volume_alerts.append({
                        "description": raw_desc,
                        "billed_quantity": qty,
                        "max_expected_for_los": max_reasonable_qty,
                        "advisory": f"Billed {qty} units of '{raw_desc}' for a {safe_los}-day stay exceeds daily posology limit (>4 units/day)."
                    })

        # Check LOS consistency with clinical condition
        min_los, max_los = pathway["typical_los_days"]
        los_consistent = min_los <= safe_los <= (max_los + 2)

        is_coherent = (
            (len(incongruent_flags) == 0)
            and has_expected_procedure
            and (len(exclusion_alerts) == 0)
            and (len(never_event_alerts) == 0)
        )
        coherence_score = 0.95 if is_coherent else (0.50 if has_expected_procedure else 0.25)

        if exclusion_alerts:
            advisory = (
                f"STATUTORY POLICY EXCLUSION ALERT: Clinical notes contain excluded condition markers "
                f"({', '.join(exclusion_alerts)}). Policy terms exclude alcohol/intoxication, self-harm, or cosmetic billing."
            )
        elif never_event_alerts:
            advisory = (
                f"HOSPITAL MISHAP / SURGICAL NEVER-EVENT ALERT: Detected marker ({', '.join(never_event_alerts)}). "
                f"Hospital cannot bill the patient/insurer twice to fix its own iatrogenic surgical error. Hold payout & initiate hospital liability recovery."
            )
        elif mlc_required_missing:
            advisory = (
                f"ACCIDENT MLC / FIR CHECK: Accident trauma diagnosed ({pathway['title']}). "
                f"30-day waiting period waived, but Medico-Legal Certificate (MLC) or Police FIR is required before final cashless settlement."
            )
        elif is_coherent:
            proc_names = ', '.join(p['matched_standard_procedure'] for p in matched_procedures) or "Clinical management"
            advisory = (
                f"Clinical correlation verified (Score: {int(coherence_score * 100)}%). "
                f"Billed procedures ({proc_names}) are standard medical protocol for ICD-10 {code} ({pathway['title']})."
            )
        else:
            if incongruent_flags:
                reasons = [f["reason"] for f in incongruent_flags]
                advisory = (
                    f"CLINICAL MISMATCH DETECTED: {len(incongruent_flags)} billed item(s) appear medically "
                    f"incompatible with declared diagnosis ICD-10 {code}: " + "; ".join(reasons)
                )
            else:
                advisory = (
                    f"Clinical advisory: Expected procedure for {pathway['title']} was not clearly identified "
                    f"in itemized billing rows. Request operative notes."
                )

        return {
            "is_clinically_coherent": is_coherent,
            "requires_specialist_review": not is_coherent or mlc_required_missing,
            "is_unmapped_diagnosis": False,
            "is_accident": is_accident,
            "mlc_required_missing": mlc_required_missing,
            "exclusion_alerts": exclusion_alerts,
            "hospital_never_event_alerts": never_event_alerts,
            "coherence_score": coherence_score,
            "icd10_code": code,
            "diagnosis_title": pathway["title"],
            "expected_procedures": pathway["expected_procedures"],
            "matched_procedures": matched_procedures,
            "has_expected_procedure": has_expected_procedure,
            "incongruent_flags": incongruent_flags,
            "medication_volume_alerts": medication_volume_alerts,
            "los_assessment": {
                "actual_los_days": safe_los,
                "benchmark_typical_los": f"{min_los}-{max_los} days",
                "is_los_clinically_reasonable": los_consistent
            },
            "advisory": advisory
        }


clinical_correlator = ClinicalCorrelationEngine()
