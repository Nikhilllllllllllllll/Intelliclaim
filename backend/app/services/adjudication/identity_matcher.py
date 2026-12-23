"""
IntelliClaim - Patient Identity Match & Impersonation Guard
===========================================================
Verifies that the patient named on a claim submission / uploaded hospital bill
matches the registered policyholder (or listed family floater member) before
any claim is accepted or persisted into SQLite.
"""

import difflib
import re
import unicodedata
from typing import Any, Dict, List, Optional

_HONORIFICS = {
    "mr", "mrs", "ms", "miss", "dr", "prof", "shri", "smt", "kumari", "master", "baby", "late"
}


def normalize_person_name(raw_name: Optional[str]) -> str:
    """Normalizes patient names across Latin & regional Indic scripts while removing titles and punctuation."""
    if not raw_name:
        return ""
    norm = unicodedata.normalize("NFKC", str(raw_name))
    chars = []
    for ch in norm:
        if ch.isalpha() or unicodedata.category(ch) in ("Mn", "Mc") or ch.isspace():
            chars.append(ch)
        else:
            chars.append(" ")
    cleaned = "".join(chars).lower()
    tokens = [t for t in cleaned.split() if t and t not in _HONORIFICS]
    return " ".join(tokens)


def _names_match_level(name_a: str, name_b: str) -> str:
    """Returns 'MATCH', 'LIKELY_MATCH', or 'MISMATCH' for two normalized names."""
    if not name_a or not name_b:
        return "MISSING"
    if name_a == name_b:
        return "MATCH"

    toks_a = name_a.split()
    toks_b = name_b.split()
    set_a = set(toks_a)
    set_b = set(toks_b)

    # Exact word set match (handles reversed order: "Sharma Rajesh" vs "Rajesh Sharma")
    if set_a == set_b:
        return "MATCH"

    # Initial or high-similarity first-name match with shared last name (e.g., "R Sharma" or minor typo)
    if len(toks_a) >= 2 and len(toks_b) >= 2 and toks_a[-1] == toks_b[-1]:
        first_a, first_b = toks_a[0], toks_b[0]
        if (len(first_a) == 1 and first_b.startswith(first_a)) or (
            len(first_b) == 1 and first_a.startswith(first_b)
        ):
            return "LIKELY_MATCH"
        if difflib.SequenceMatcher(None, first_a, first_b).ratio() >= 0.85:
            return "LIKELY_MATCH"

    # Middle-name extended overlap only when BOTH first and last names match
    if (
        len(toks_a) >= 2
        and len(toks_b) >= 2
        and toks_a[0] == toks_b[0]
        and toks_a[-1] == toks_b[-1]
        and (set_a.issubset(set_b) or set_b.issubset(set_a))
    ):
        return "LIKELY_MATCH"

    return "MISMATCH"


def _extract_last4(value: Optional[str]) -> str:
    """Extracts last 4 digits from standard/masked Aadhaar patterns or explicit 4-digit suffixes."""
    if not value:
        return ""
    s = str(value).strip()
    # Masked Aadhaar (XXXX-XXXX-8921 / **** **** 8921) or full 12-digit Aadhaar
    m_masked = re.search(r"(?:[xX*]{4}[\s\-]?[xX*]{4}|\d{4}[\s\-]?\d{4})[\s\-]?(\d{4})\b", s)
    if m_masked:
        return m_masked.group(1)
    # Explicit Aadhaar / UID context
    m_ctx = re.search(r"\b(?:aadhaar|aadhar|uidai|uid)\b[^0-9]{0,16}(\d{4})\b", s, re.IGNORECASE)
    if m_ctx:
        return m_ctx.group(1)
    # Exact 4-digit field (when caller supplies just the last 4 digits directly)
    m_exact = re.fullmatch(r"\d{4}", s)
    if m_exact:
        return m_exact.group(0)
    return ""


def match_patient_identity(
    submitted_name: Optional[str],
    policy_record: Optional[Dict[str, Any]],
    ocr_name: Optional[str] = None,
    submitted_aadhaar: Optional[str] = None,
    public_safe_error: bool = False,
) -> Dict[str, Any]:
    """
    Cross-checks patient name (and Aadhaar last-4 digits when supplied) against:
      1. The registered policyholder (+ family floater members when configured)
      2. Any OCR-extracted patient name read directly off the hospital bill

    Returns dict with:
      - status: 'MATCH' | 'LIKELY_MATCH' | 'UNVERIFIED_NEW_POLICY' | 'MISMATCH'
      - is_mismatch: bool (True => hard block at entry; claim MUST NOT be persisted)
      - reason: plain-English explanation
    """
    norm_sub = normalize_person_name(submitted_name)
    norm_ocr = normalize_person_name(ocr_name)

    # First check: if both form name and OCR-extracted bill name exist and clearly belong to different people
    if norm_sub and norm_ocr and norm_ocr not in ("uploaded claimant", "anonymous claimant", "patient"):
        sub_vs_ocr = _names_match_level(norm_sub, norm_ocr)
        if sub_vs_ocr == "MISMATCH":
            return {
                "status": "MISMATCH",
                "is_mismatch": True,
                "reason": (
                    "Patient name entered on the claim does not match the patient name printed on the uploaded hospital bill."
                    if public_safe_error
                    else f"Identity mismatch: submitted name '{submitted_name}' does not match bill name '{ocr_name}'."
                ),
            }

    # Check Aadhaar last-4 digits when both claim & registered policy provide them
    if policy_record and submitted_aadhaar:
        pol_last4 = _extract_last4(policy_record.get("masked_aadhaar"))
        sub_last4 = _extract_last4(submitted_aadhaar)
        if pol_last4 and sub_last4 and pol_last4 != sub_last4:
            return {
                "status": "MISMATCH",
                "is_mismatch": True,
                "reason": "Patient Aadhaar last 4 digits do not match the registered policyholder record.",
            }

    # If no registered policy exists in DB yet, accept only when OCR/form didn't disagree
    if not policy_record:
        if not norm_sub and not norm_ocr:
            return {
                "status": "MISMATCH",
                "is_mismatch": True,
                "reason": "Patient name is required to verify identity before entering the claim into the system.",
            }
        return {
            "status": "UNVERIFIED_NEW_POLICY",
            "is_mismatch": False,
            "reason": "Policy not yet listed in local master table; signed insurance document attached for officer review.",
        }

    # Build allowed names list (primary holder + any family floater members)
    allowed_raw: List[str] = []
    if policy_record.get("patient_name"):
        allowed_raw.append(str(policy_record["patient_name"]))
    for m in policy_record.get("family_members") or []:
        if m:
            allowed_raw.append(str(m))
    allowed_norm = [normalize_person_name(n) for n in allowed_raw if normalize_person_name(n)]

    # Decide which candidate name(s) must match the registered policy
    candidates = []
    if norm_sub:
        candidates.append(("submitted", submitted_name, norm_sub))
    if norm_ocr and norm_ocr not in ("uploaded claimant", "anonymous claimant", "patient"):
        candidates.append(("bill OCR", ocr_name, norm_ocr))

    if not candidates:
        return {
            "status": "MISMATCH",
            "is_mismatch": True,
            "reason": (
                "Patient name is required and must match the registered policy record."
                if public_safe_error
                else "Patient name missing: cannot verify claim against registered policyholder."
            ),
        }

    worst_status = "MATCH"
    for source_label, raw_cand, norm_cand in candidates:
        best = "MISMATCH"
        for target_norm in allowed_norm:
            lvl = _names_match_level(norm_cand, target_norm)
            if lvl == "MATCH":
                best = "MATCH"
                break
            if lvl == "LIKELY_MATCH":
                best = "LIKELY_MATCH"
        if best == "MISMATCH":
            return {
                "status": "MISMATCH",
                "is_mismatch": True,
                "reason": (
                    "Patient details on this claim do not match the registered policy record. Claim rejected at entry and not stored."
                    if public_safe_error
                    else f"Identity mismatch: {source_label} name '{raw_cand}' does not match registered policyholder '{policy_record.get('patient_name')}'."
                ),
            }
        if best == "LIKELY_MATCH":
            worst_status = "LIKELY_MATCH"

    if worst_status == "LIKELY_MATCH":
        return {
            "status": "LIKELY_MATCH",
            "is_mismatch": False,
            "reason": "Patient name closely matches registered policyholder (minor spelling/initial difference — verify visually against signed doc).",
        }
    return {
        "status": "MATCH",
        "is_mismatch": False,
        "reason": "Patient identity matches the registered policy record.",
    }
