"""
IntelliClaim - Statutory Adjudication & Tariff Rule Engine (v2 Comprehensive)
=============================================================================
Implements Indian health insurance statutory settlement rules:
1. IRDAI Master Circular 2024 Health Moratorium (5-Year / 60-Month Rule; note Section 45 3-year rule applies to life insurance).
2. IRDAI Waiting Periods: 30-Day Initial Wait (Waived for Accidents) & 24-Month Slow Illnesses.
3. Room Eligibility Tier Enforcement (General Ward vs Twin Sharing vs Private) + 1%/2% SI Proportional Capping.
4. Multi-Room Split Stay Auditing & Inverted/Corrupt Date Guards.
5. IRDAI Approved Day-Care Procedures (0-Day Stay Valid).
6. Co-Surgery Scaling (100% Primary / 50% Secondary), Disease Sub-Limits, Deductibles, & Senior Co-Pay %.
7. IRDAI Non-Payables Consumables Schedule & CGHS Benchmark Reconciliation.
8. Multi-Policy Contribution Split & Fixed Benefit (Life/PA) Stacking Coordination.
"""

import re
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

from backend.app.services.adjudication.cghs_rates import cghs_reconciler
from backend.app.services.adjudication.clinical_correlator import clinical_correlator, _safe_float
from backend.app.services.adjudication.multi_policy_engine import multi_policy_engine


# ───────────────────────────────────────────────────────────────────────────────
# CONSTANTS & POLICY TIER SCHEDULES
# ───────────────────────────────────────────────────────────────────────────────

_DATE_FORMATS = [
    "%d-%b-%Y", "%d/%m/%Y", "%d-%m-%Y",
    "%Y-%m-%d", "%d %b %Y", "%d.%m.%Y"
]

ROOM_TIER_ORDER = {
    "GENERAL_WARD": 1,
    "TWIN_SHARING": 2,
    "SINGLE_PRIVATE": 3,
    "DELUXE": 4,
    "SUITE": 5
}

ROOM_TIER_DEFAULT_CAP = {
    "GENERAL_WARD": 2000.0,
    "TWIN_SHARING": 3500.0,
    "SINGLE_PRIVATE": 6000.0,
    "DELUXE": 10000.0,
    "SUITE": 15000.0
}

DAYCARE_KEYWORDS = [
    "cataract", "phaco", "dialysis", "hemodialysis", "chemotherapy",
    "radiotherapy", "ursl", "lithotripsy", "tonsillectomy", "angiography",
    "arthroscopy", "endoscopy", "daycare", "day care"
]

WAITING_24M_ILLNESS_KEYWORDS = [
    "cataract", "hernia", "hernioplasty", "knee replacement", "tkr", "osteoarthritis",
    "gallbladder", "cholecystitis", "cholecystectomy", "kidney stone", "ursl", "calculus",
    "bph", "prostate", "turp", "pivd", "disc herniation", "fibroid", "hysterectomy",
    "hemorrhoid", "piles", "tonsillitis", "tonsillectomy"
]


def _parse_date(date_str: str) -> Optional[datetime]:
    """Try multiple date format patterns and return a datetime or None."""
    if not date_str:
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except ValueError:
            continue
    return None


def _analyze_stay_dates(admission_date: str, discharge_date: str) -> Tuple[Optional[int], bool, str]:
    """
    Compute Length of Stay (LOS) in days and detect inverted/invalid date sequences.
    Returns (los_days, is_invalid_sequence, error_note).
    """
    adm = _parse_date(admission_date)
    dis = _parse_date(discharge_date)
    if not adm or not dis:
        return None, False, ""
    if dis < adm:
        return (dis - adm).days, True, (
            f"INVALID DATE SEQUENCE: Discharge date ({discharge_date}) precedes Admission date ({admission_date})."
        )
    return (dis - adm).days, False, ""


def _detect_billed_room_tier(desc: str) -> Tuple[Optional[str], bool]:
    """Detects billed room tier name and whether the bed is ICU/CCU."""
    dl = desc.lower()
    if any(k in dl for k in ["icu", "ccu", "intensive care", "critical care", "nicu", "hdu"]):
        return "ICU_CCU", True
    if any(k in dl for k in ["suite", "presidential", "executive room"]):
        return "SUITE", False
    if any(k in dl for k in ["deluxe", "super deluxe"]):
        return "DELUXE", False
    if any(k in dl for k in ["single", "private room", "private ward", "single private"]):
        return "SINGLE_PRIVATE", False
    if any(k in dl for k in ["twin", "semi private", "semi-private", "double sharing"]):
        return "TWIN_SHARING", False
    if any(k in dl for k in ["general ward", "general bed", "common ward"]):
        return "GENERAL_WARD", False
    return None, False


# ───────────────────────────────────────────────────────────────────────────────
# STATUTORY ADJUDICATION ENGINE
# ───────────────────────────────────────────────────────────────────────────────

class StatutoryAdjudicationEngine:
    """
    Automated adjudication calculator under IRDAI Master Circular & Indian Policy Terms.
    """

    def adjudicate_claim(
        self,
        claim_data: Optional[Dict[str, Any]],
        line_items: Optional[List[Dict[str, Any]]]
    ) -> Dict[str, Any]:
        """
        Executes complete statutory calculation across waiting periods, Section 45,
        room tiers & 1%/2% limits, split stays, co-surgery, sub-limits, co-pay, and multi-policy splits.
        """
        claim_data = claim_data or {}
        line_items = [i for i in (line_items or []) if isinstance(i, dict)]

        sum_insured = max(0.0, _safe_float(claim_data.get("sum_insured"), 500000.0))
        header_claimed = max(0.0, _safe_float(claim_data.get("claimed_amount"), 0.0))
        # Derive total billed from reconciled line items including verified negative discount credits
        gross_items_sum = sum(
            max(0.0, _safe_float(i.get("amount"), 0.0))
            for i in line_items
            if not i.get("is_discount_credit")
        )
        discount_credits_sum = sum(
            abs(_safe_float(i.get("amount"), 0.0))
            for i in line_items
            if i.get("is_discount_credit") and _safe_float(i.get("amount"), 0.0) < 0
        )
        items_sum = round(max(0.0, gross_items_sum - discount_credits_sum), 2)
        has_positive_items = bool(line_items and gross_items_sum > 0)
        if has_positive_items:
            total_billed = items_sum
            missing_claimed_amount = False
        elif header_claimed > 0:
            total_billed = header_claimed
            missing_claimed_amount = False
        else:
            total_billed = 0.0
            missing_claimed_amount = True

        raw_vintage = claim_data.get("policy_vintage_years")
        is_vintage_known = raw_vintage is not None and str(raw_vintage).strip() != ""
        vintage_years = max(0.0, _safe_float(raw_vintage, 0.0)) if is_vintage_known else 0.0
        raw_days = claim_data.get("policy_inception_days")
        is_days_known = raw_days is not None and str(raw_days).strip() != ""
        policy_days = (
            int(max(0.0, _safe_float(raw_days, 0.0)))
            if is_days_known
            else (int(round(vintage_years * 365)) if is_vintage_known else -1)
        )
        admission_date = str(claim_data.get("admission_date") or "")
        discharge_date = str(claim_data.get("discharge_date") or "")
        diag_text = str(claim_data.get("diagnosis") or claim_data.get("description") or "Acute Appendicitis")

        # Financial sanity guard for negative line item amounts or invalid sum insured
        corrupt_line_alerts = []
        for itm in line_items:
            amt = _safe_float(itm.get("amount"), 0.0)
            qty = _safe_float(itm.get("quantity"), 1.0)
            if qty < 0 or (amt < 0 and not itm.get("is_discount_credit")) or (itm.get("is_discount_credit") and amt > 0):
                corrupt_line_alerts.append(
                    f"ANOMALOUS NEGATIVE VALUE on Item #{itm.get('s_no')} ({itm.get('description')}): Qty={qty}, Amt=₹{amt}"
                )

        # ─────────────────────────────────────────────────────────────────────
        # 1. IRDAI Health Insurance Moratorium Check (5-Year / 60-Month Rule)
        #    (Note: Section 45 3-year rule applies to LIFE insurance, not health)
        # ─────────────────────────────────────────────────────────────────────
        moratorium_years_required = 5.0
        is_moratorium_active = is_vintage_known and vintage_years >= moratorium_years_required
        sec_45_summary = {
            "is_incontestable": is_moratorium_active,
            "is_vintage_known": is_vintage_known,
            "moratorium_years_required": moratorium_years_required,
            "policy_vintage_years": vintage_years if is_vintage_known else None,
            "statutory_mandate": "IRDAI Master Circular 2024 — Health Moratorium (5-Year / 60-Month Rule)",
            "legal_status": (
                "POLICY MORATORIUM ACTIVE: Continuous cover >= 60 months (5 years). "
                "Claim cannot be questioned for non-disclosure or pre-existing disease "
                "except for established fraud or permanent exclusions."
                if is_moratorium_active else
                (
                    "POLICY INCEPTION MISSING: Policy age was not supplied; moratorium and "
                    "waiting-period eligibility must be verified manually before final payout."
                    if not is_vintage_known else
                    "STANDARD REVIEWABLE POLICY: Vintage < 5 years (60 months). "
                    "Standard underwriting, disclosure, and waiting-period clauses apply."
                )
            )
        }

        # ─────────────────────────────────────────────────────────────────────
        # 2. Clinical Correlation & Diagnosis Pathway Validation
        # ─────────────────────────────────────────────────────────────────────
        actual_los, date_seq_invalid, date_err_msg = _analyze_stay_dates(admission_date, discharge_date)
        effective_los_for_clinical = actual_los if (actual_los is not None and actual_los >= 0) else 2

        clinical_summary = clinical_correlator.correlate(
            diagnosis_text=diag_text,
            line_items=line_items,
            actual_los_days=effective_los_for_clinical,
            clinical_notes=str(claim_data.get("clinical_notes", "")),
            mlc_or_fir_number=claim_data.get("mlc_number") or claim_data.get("fir_number")
        )
        is_accident = clinical_summary.get("is_accident", False) or (
            str(claim_data.get("event_type", "")).upper() == "ACCIDENT"
        )

        # ─────────────────────────────────────────────────────────────────────
        # 3. Waiting Period Engine (30-Day Initial Wait + 24-Month Slow Illnesses)
        # ─────────────────────────────────────────────────────────────────────
        waiting_period_violated = False
        waiting_period_reason = "All waiting periods satisfied."
        diag_and_items_l = (diag_text + " " + " ".join(str(i.get("description") or "") for i in line_items)).lower()
        # Negation-filtered clinical context for 24-month named condition checks (avoids 'rule out hernia' / 'ruled out')
        non_diag_items_txt = " ".join(
            str(i.get("description") or "")
            for i in line_items
            if str(i.get("normalized_category") or i.get("category") or "").upper() not in ("DIAGNOSTICS_LAB", "INVESTIGATION", "DIAGNOSTICS")
        )
        diag_context_24m = " ".join(
            part for part in (
                diag_text,
                str(clinical_summary.get("diagnosis_title") or ""),
                str(claim_data.get("clinical_notes") or ""),
                non_diag_items_txt,
            ) if part
        )

        if policy_days < 0:
            waiting_period_reason = "POLICY_INCEPTION_UNKNOWN: Verify policy start date manually to confirm waiting periods."
        elif policy_days < 30:
            if is_accident:
                waiting_period_reason = "Policy age < 30 days, but 30-Day Initial Waiting Period is WAIVED for Accidental Injury."
            else:
                waiting_period_violated = True
                waiting_period_reason = (
                    f"WAITING_PERIOD_30D_EXCLUSION: Policy is only {policy_days} day(s) old. "
                    f"Non-accidental hospitalizations require >30 days continuous cover under IRDAI rules."
                )
        elif policy_days < 730 and not is_accident:
            hit_24m = [
                kw for kw in WAITING_24M_ILLNESS_KEYWORDS
                if clinical_correlator._has_unnegated_keyword(diag_context_24m, kw)
            ]
            if hit_24m:
                waiting_period_violated = True
                waiting_period_reason = (
                    f"WAITING_PERIOD_24M_SPECIFIC_ILLNESS: Policy vintage ({round(policy_days/365, 1)} yrs) is under 24 months. "
                    f"Named condition '{hit_24m[0]}' falls under the 2-year slow-growing illness waiting period."
                )

        waiting_period_summary = {
            "policy_inception_days": policy_days if policy_days >= 0 else None,
            "is_accident_waiver_applied": is_accident and 0 <= policy_days < 30,
            "is_waiting_period_violated": waiting_period_violated,
            "advisory": waiting_period_reason
        }

        # ─────────────────────────────────────────────────────────────────────
        # 4. Day-Count & Day-Care Validation (Supports Split Multi-Room Stays)
        # ─────────────────────────────────────────────────────────────────────
        is_daycare_procedure = any(kw in diag_and_items_l for kw in DAYCARE_KEYWORDS)
        day_count_validation = {
            "admission_date": admission_date,
            "discharge_date": discharge_date,
            "actual_los_days": actual_los,
            "billed_room_nights": None,
            "day_count_mismatch": False,
            "invalid_date_sequence": date_seq_invalid,
            "daycare_exempt": is_daycare_procedure,
            "excess_billed_nights": 0,
            "advisory": date_err_msg if date_seq_invalid else "Day-count validation not applicable (no room item or unparseable dates)."
        }

        # Locate ALL genuine room/bed tariff rows (strict word boundaries; exclude linen/consumables/nursing)
        _bed_row_re = re.compile(
            r"\b(room\s*rent|room\s*charges?|bed\s*charges?|ward\s*charges?|room\s*bed|room\s*tariff|"
            r"twin\s*sharing|single\s*private|semi\s*private|general\s*ward|deluxe\s*room|suite\s*room|"
            r"icu\s*bed|icu\s*charges?|ccu|hdu|nicu)\b",
            re.IGNORECASE,
        )
        _non_bed_terms = (
            "bedsheet", "bed sheet", "freshener", "consumable", "linen",
            "pillow", "blanket", "towel", "gown", "nursing", "dmo",
            "kit", "cover", "disinfectant", "spray", "saniti",
        )
        room_items = []
        for itm in line_items:
            if itm.get("is_non_payable_consumable", False) or itm.get("is_discount_credit", False):
                continue
            desc = str(itm.get("description") or "").lower()
            cat = str(itm.get("normalized_category") or "")
            if any(t in desc for t in _non_bed_terms):
                continue
            is_bed_row = bool(_bed_row_re.search(desc)) or cat == "ICU_CCU"
            if is_bed_row:
                room_items.append(itm)

        # Fallback: if legacy item 1 was labeled ROOM_NURSING cleanly (excluding consumables/nursing)
        if not room_items:
            for itm in line_items:
                if itm.get("is_non_payable_consumable", False) or itm.get("is_discount_credit", False):
                    continue
                desc_l = str(itm.get("description") or "").lower()
                if itm.get("normalized_category") == "ROOM_NURSING" and not any(t in desc_l for t in _non_bed_terms):
                    room_items.append(itm)

        # ─────────────────────────────────────────────────────────────────────
        # 5. Room Eligibility Tier + 1%/2% SI Proportional Deduction Calculator
        # ─────────────────────────────────────────────────────────────────────
        eligible_tier = claim_data.get("eligible_room_tier") or claim_data.get("room_tier_eligible")  # e.g., "GENERAL_WARD", "TWIN_SHARING", or None
        explicit_tier_cap = claim_data.get("policy_room_tier_rate_cap")

        # Check ICU & Routine caps
        default_routine_si_cap = round(sum_insured * 0.01, 2)
        default_icu_si_cap = round(sum_insured * 0.02, 2)

        total_direct_room_excess = 0.0
        worst_prop_factor = 1.0
        billed_nights_sum = 0
        tier_upgrade_violated = False
        tier_breach_details = []
        primary_billed_rate = 0.0
        primary_eligible_cap = default_routine_si_cap
        any_icu_item = False
        room_row_meta: Dict[int, Dict[str, Any]] = {}
        room_row_caps_by_sno: Dict[Any, float] = {}

        for r_itm in room_items:
            qty = max(_safe_float(r_itm.get("quantity"), 1.0), 1.0)
            billed_nights_sum += int(qty)
            r_amt = max(0.0, _safe_float(r_itm.get("amount"), 0.0))
            daily_rate = round(r_amt / qty, 2)
            billed_tier, is_icu_row = _detect_billed_room_tier(str(r_itm.get("description") or ""))
            if is_icu_row:
                any_icu_item = True

            # Determine applicable daily cap for this specific bed row
            si_cap = default_icu_si_cap if is_icu_row else default_routine_si_cap
            tier_cap = si_cap
            row_tier_violated = False

            if not is_icu_row and eligible_tier and eligible_tier in ROOM_TIER_ORDER:
                el_rank = ROOM_TIER_ORDER[eligible_tier]
                bi_rank = ROOM_TIER_ORDER.get(billed_tier or "", el_rank)
                parsed_tier_cap = _safe_float(explicit_tier_cap, 0.0)
                base_tier_rate = parsed_tier_cap if parsed_tier_cap > 0 else ROOM_TIER_DEFAULT_CAP[eligible_tier]
                tier_cap = min(si_cap, base_tier_rate)

                if bi_rank > el_rank:
                    tier_upgrade_violated = True
                    row_tier_violated = True
                    tier_breach_details.append(
                        f"Policy requires '{eligible_tier}' (₹{base_tier_rate:,.0f}/day), "
                        f"but patient opted for '{billed_tier}' (₹{daily_rate:,.0f}/day)."
                    )

            effective_cap = tier_cap
            room_row_meta[id(r_itm)] = {
                "effective_cap": effective_cap,
                "daily_rate": daily_rate,
                "is_icu_row": is_icu_row,
                "billed_tier": billed_tier,
                "tier_violated": row_tier_violated,
            }
            if r_itm.get("s_no") is not None:
                room_row_caps_by_sno[r_itm.get("s_no")] = effective_cap

            if primary_billed_rate == 0.0:
                primary_billed_rate = daily_rate
                primary_eligible_cap = effective_cap

            if daily_rate > effective_cap and daily_rate > 0:
                item_excess = round(r_amt - (effective_cap * qty), 2)
                total_direct_room_excess += max(0.0, item_excess)
                # Standard IRDAI rules do NOT apply proportionate deductions on surgery/OT for ICU excess
                if not is_icu_row:
                    row_factor = round(effective_cap / daily_rate, 4)
                    if row_factor < worst_prop_factor:
                        worst_prop_factor = row_factor

        room_limit_breached = (total_direct_room_excess > 0) or tier_upgrade_violated

        # Complete Day-Count cross check
        if date_seq_invalid:
            day_count_validation["day_count_mismatch"] = True
        elif room_items:
            day_count_validation["billed_room_nights"] = billed_nights_sum
            if actual_los is not None:
                if actual_los == 0 and is_daycare_procedure:
                    day_count_validation["advisory"] = (
                        f"Day-Care Exemption Applied: 0-day hospitalization accepted for IRDAI approved day-care procedure."
                    )
                elif actual_los == 0 and not is_daycare_procedure:
                    day_count_validation["requires_medical_review"] = True
                    day_count_validation["advisory"] = (
                        "STAY_BELOW_24H_WARNING: Admission and discharge fall on the same day (<24 hours) for a non-daycare condition. Verify minimum 24-hour inpatient criteria."
                    )
                elif billed_nights_sum > actual_los:
                    excess_nights = billed_nights_sum - actual_los
                    day_count_validation["day_count_mismatch"] = True
                    day_count_validation["excess_billed_nights"] = excess_nights
                    day_count_validation["advisory"] = (
                        f"DAY-COUNT DISCREPANCY: Billed {billed_nights_sum} room nights across room rows but "
                        f"admission-to-discharge LOS is only {actual_los} day(s). "
                        f"Excess {excess_nights} night(s) should be queried/deducted."
                    )
                else:
                    day_count_validation["advisory"] = (
                        f"Day-count validated: Billed {billed_nights_sum} nights matches "
                        f"{actual_los}-day LOS. No discrepancy."
                    )

        room_deduction_summary = {
            "eligible_daily_room_limit": primary_eligible_cap,
            "eligible_room_tier": eligible_tier or "1%_SI_CAP_ONLY",
            "is_room_tier_downgraded": tier_upgrade_violated,
            "room_tier_breach_details": tier_breach_details,
            "is_icu_bed": any_icu_item,
            "room_capping_percentage": "2% SI (ICU)" if any_icu_item else "1% SI / Tier Cap",
            "is_room_limit_breached": room_limit_breached,
            "billed_daily_rate": primary_billed_rate,
            "excess_room_rent_deduction": round(total_direct_room_excess, 2),
            "proportional_factor": worst_prop_factor,
            "associated_charges_proportional_deduction": 0.0,
            "deduction_breakdown_items": []
        }

        if room_limit_breached and worst_prop_factor < 1.0:
            deduction_pct = round((1.0 - worst_prop_factor) * 100, 1)
            associated_deduction_total = 0.0
            associated_breakdown = []

            for itm in line_items:
                if id(itm) in room_row_meta or itm.get("is_non_payable_consumable", False) or itm.get("is_discount_credit", False):
                    continue
                cat = itm.get("normalized_category", "")
                desc = itm.get("description", "")
                amount = max(0.0, _safe_float(itm.get("amount"), 0.0))

                if cat in ["SURGERY_OT", "ROOM_NURSING"]:
                    deducted_for_item = round(amount * (1.0 - worst_prop_factor), 2)
                    associated_deduction_total += deducted_for_item
                    associated_breakdown.append({
                        "s_no": itm.get("s_no"),
                        "description": desc,
                        "billed_amount": amount,
                        "proportional_deduction": deducted_for_item,
                        "admissible_amount": round(amount - deducted_for_item, 2),
                        "penalty_percentage": deduction_pct
                    })

            room_deduction_summary["associated_charges_proportional_deduction"] = round(associated_deduction_total, 2)
            room_deduction_summary["deduction_breakdown_items"] = associated_breakdown

        # ─────────────────────────────────────────────────────────────────────
        # 6. Co-Surgery 50% Secondary Scaling (Applied sequentially after room cut)
        # ─────────────────────────────────────────────────────────────────────
        co_surgery_deduction = 0.0
        co_surgery_items = []
        assoc_prop_map = {b["s_no"]: b["proportional_deduction"] for b in room_deduction_summary["deduction_breakdown_items"]}
        _non_cosurgery_terms = (
            "ot charges", "operation theatre", "anaesthesia", "anesthesia",
            "surgeon fee", "assistant surgeon", "surgical package",
            "biopsy", "dialysis", "implant", "stent", "mesh", "prosthesis",
        )
        surgery_only_items = [
            itm for itm in line_items
            if itm.get("normalized_category") == "SURGERY_OT"
            and not itm.get("is_non_payable_consumable", False)
            and not itm.get("is_discount_credit", False)
            and not any(k in str(itm.get("description") or "").lower() for k in _non_cosurgery_terms)
        ]
        if len(surgery_only_items) > 1:
            # Sort descending: largest is primary (100%), secondary surgical procedures scaled 50% on post-room admissible value
            sorted_surgeries = sorted(surgery_only_items, key=lambda x: _safe_float(x.get("amount"), 0.0), reverse=True)
            for sec_itm in sorted_surgeries[1:]:
                sec_amt = max(0.0, _safe_float(sec_itm.get("amount"), 0.0))
                already_cut = assoc_prop_map.get(sec_itm.get("s_no"), 0.0)
                remaining_after_prop = max(0.0, sec_amt - already_cut)
                sec_cut = round(remaining_after_prop * 0.50, 2)
                co_surgery_deduction += sec_cut
                co_surgery_items.append({
                    "s_no": sec_itm.get("s_no"),
                    "description": sec_itm.get("description"),
                    "billed_amount": sec_amt,
                    "co_surgery_deduction": sec_cut
                })

        # ─────────────────────────────────────────────────────────────────────
        # 7. IRDAI Non-Payables Consumables Schedule
        # ─────────────────────────────────────────────────────────────────────
        consumables_deduction_total = 0.0
        consumables_items = []
        for itm in line_items:
            if itm.get("is_discount_credit", False):
                continue
            if itm.get("is_non_payable_consumable", False):
                amt = max(0.0, _safe_float(itm.get("amount"), 0.0))
                consumables_deduction_total += amt
                consumables_items.append({
                    "s_no": itm.get("s_no"),
                    "description": itm.get("description"),
                    "amount": amt,
                    "reason": itm.get("exclusion_reason")
                })

        # ─────────────────────────────────────────────────────────────────────
        # 8. CGHS Benchmark Rate Reconciliation (use per-unit rate & hospital NABH flag)
        # ─────────────────────────────────────────────────────────────────────
        cghs_reconciliation_list = []
        raw_nabh = claim_data.get("is_nabh")
        if raw_nabh is not None:
            if isinstance(raw_nabh, str):
                is_nabh_flag = raw_nabh.strip().lower() not in ("false", "0", "no", "non_nabh", "non-nabh")
            else:
                is_nabh_flag = bool(raw_nabh)
        else:
            hosp_type = str(claim_data.get("hospital_type") or "").upper()
            is_nabh_flag = False if ("NON_NABH" in hosp_type or "NON-NABH" in hosp_type or hosp_type == "GENERAL") else True

        for itm in line_items:
            if itm.get("is_discount_credit", False):
                continue
            line_amt = _safe_float(itm.get("amount"), 0.0)
            qty = max(1.0, _safe_float(itm.get("quantity"), 1.0))
            unit_amt = _safe_float(itm.get("unit_price"), 0.0)
            compare_rate = unit_amt if (qty > 1 and unit_amt > 0) else (line_amt / qty if qty > 1 else line_amt)
            res_cghs = cghs_reconciler.benchmark_item(
                itm.get("description", ""),
                compare_rate,
                is_nabh=is_nabh_flag
            )
            if res_cghs["has_benchmark"]:
                cghs_reconciliation_list.append({
                    "s_no": itm.get("s_no"),
                    "item_description": itm.get("description"),
                    "billed_amount": compare_rate,
                    "line_total_amount": line_amt,
                    "quantity": qty,
                    "cghs_benchmark_rate": res_cghs["benchmark_rate"],
                    "variance_percentage": res_cghs["variance_percentage"],
                    "markup_flag": res_cghs["markup_flag"],
                    "advisory_note": res_cghs["advisory_note"]
                })

        # ─────────────────────────────────────────────────────────────────────
        # 9. Disease Sub-Limits, Deductible & Co-Pay Final Settlement Math
        # ─────────────────────────────────────────────────────────────────────
        total_room_deductions = (
            room_deduction_summary["excess_room_rent_deduction"] +
            room_deduction_summary["associated_charges_proportional_deduction"]
        )
        base_deductions = total_room_deductions + consumables_deduction_total + co_surgery_deduction
        after_tariff = max(0.0, total_billed - base_deductions)

        # Optional Disease Sub-limit cap (e.g., Cataract ₹40,000 cap if policy enforces sublimit)
        sublimit_cap = claim_data.get("disease_sublimit_cap")
        sublimit_deduction = 0.0
        if sublimit_cap is not None and str(sublimit_cap).strip() != "":
            cap_val = _safe_float(sublimit_cap, -1.0)
            if cap_val >= 0 and after_tariff > cap_val:
                sublimit_deduction = round(after_tariff - cap_val, 2)
                after_tariff = cap_val

        # Optional Aggregate Deductible
        deductible_amt = max(0.0, _safe_float(claim_data.get("deductible_amount"), 0.0))
        deductible_cut = min(after_tariff, deductible_amt)
        after_deductible = max(0.0, after_tariff - deductible_cut)

        # Mandatory Co-Pay % (e.g., 10% or 20% Senior Citizen Co-Pay)
        copay_pct = max(0.0, min(100.0, _safe_float(claim_data.get("copay_percentage"), 0.0)))
        copay_deduction = round(after_deductible * (copay_pct / 100.0), 2)
        net_admissible_amount = max(0.0, round(after_deductible - copay_deduction, 2))

        # Check Hard Rejections (Missing Amount, Waiting Period Violation, Statutory Exclusion, Never-Event, or Zero Sum Insured)
        hard_rejection_reasons = []
        if missing_claimed_amount:
            hard_rejection_reasons.append(
                "MISSING_CLAIMED_AMOUNT: Neither itemized billing lines nor a positive claimed amount were supplied."
            )
        if sum_insured <= 0:
            hard_rejection_reasons.append("ZERO_SUM_INSURED: Policy Sum Insured is ₹0.")
        if waiting_period_violated:
            hard_rejection_reasons.append(waiting_period_reason)
        if clinical_summary.get("exclusion_alerts"):
            hard_rejection_reasons.append(
                f"POLICY_EXCLUSION_HIT: Excluded keywords found ({', '.join(clinical_summary['exclusion_alerts'])})."
            )
        if clinical_summary.get("hospital_never_event_alerts"):
            hard_rejection_reasons.append(
                f"HOSPITAL_NEVER_EVENT_LIABILITY: Surgical/iatrogenic never-event detected ({', '.join(clinical_summary['hospital_never_event_alerts'])}). Inadmissible for insurer payout; hold for hospital liability recovery."
            )

        if hard_rejection_reasons:
            net_admissible_amount = 0.0
            total_deductions = total_billed
        else:
            # Cap at policy Sum Insured
            if net_admissible_amount > sum_insured and sum_insured > 0:
                net_admissible_amount = sum_insured
            total_deductions = round(max(0.0, total_billed - net_admissible_amount), 2)

        admissible_pct = round((net_admissible_amount / total_billed) * 100, 1) if total_billed > 0 else 0.0

        # ─────────────────────────────────────────────────────────────────────
        # 10. Multi-Policy Coordination & IRDAI Contribution Split (when N > 1)
        # ─────────────────────────────────────────────────────────────────────
        multi_policy_summary = None
        if claim_data.get("applied_policies"):
            multi_policy_summary = multi_policy_engine.evaluate_multi_policy_payout(
                net_admissible_medical_bill=net_admissible_amount,
                applied_policies=claim_data["applied_policies"],
                event_type=str(claim_data.get("event_type") or ("ACCIDENT" if is_accident else "DISEASE")).upper(),
                pa_injury_outcome=str(claim_data.get("pa_injury_outcome") or "HOSPITALIZATION_ONLY").upper(),
                already_settled_indemnity_amount=max(0.0, _safe_float(claim_data.get("already_settled_indemnity_amount"), 0.0))
            )

        # ─────────────────────────────────────────────────────────────────────
        # 11. Build Comprehensive Per-Line Bullets + Custom Officer Notes
        # ─────────────────────────────────────────────────────────────────────
        line_by_line_analysis = []
        assoc_map = {b["s_no"]: b for b in room_deduction_summary["deduction_breakdown_items"]}
        cosurg_map = {c["s_no"]: c for c in co_surgery_items}
        cghs_map = {c["s_no"]: c for c in cghs_reconciliation_list}

        for itm in line_items:
            s_no = itm.get("s_no")
            amt = _safe_float(itm.get("amount"), 0.0)
            bullets = []
            ded_amt = 0.0
            status_tag = "CLEAR"
            note = "Verified as eligible inpatient medical expense with no statutory reduction."

            if itm.get("is_discount_credit") and amt < 0:
                bullets.append(
                    f"Verified hospital discount credit (-₹{abs(amt):,.2f}) subtracted from gross billed total."
                )
                line_by_line_analysis.append({
                    "s_no": s_no,
                    "description": itm.get("description"),
                    "billed_amount": amt,
                    "deduction_amount": 0.0,
                    "admissible_amount": round(amt, 2),
                    "status": "DISCOUNT_CREDIT",
                    "finding_bullets": bullets,
                    "officer_note": "Hospital discount / concession applied cleanly prior to statutory adjudication."
                })
                continue

            if itm.get("is_flagged_modified"):
                bullets.append("Forensic Flag: Digital splicing / compression anomaly detected in bill image.")
                status_tag = "FORENSIC_FLAGGED"

            r_meta = room_row_meta.get(id(itm))
            if r_meta is not None and room_limit_breached:
                qty_r = max(_safe_float(itm.get("quantity"), 1.0), 1.0)
                daily_r = round(amt / qty_r, 2)
                item_cap = r_meta.get("effective_cap", room_row_caps_by_sno.get(s_no, primary_eligible_cap))
                if daily_r > item_cap:
                    room_cut = round(amt - (item_cap * qty_r), 2)
                    ded_amt += max(0.0, room_cut)
                    status_tag = "PROPORTIONAL_CUT"
                    if r_meta.get("is_icu_row"):
                        bullets.append(
                            f"ICU Cap Breach: Billed ₹{daily_r:,.0f}/day exceeds 2% SI ICU cap (₹{item_cap:,.0f}/day)."
                        )
                        note = (
                            f"Deduct ₹{room_cut:,.2f} directly for ICU tariff exceeding 2% SI cap "
                            f"(ICU excess does not trigger proportional cuts on surgery/OT)."
                        )
                    else:
                        if r_meta.get("tier_violated"):
                            bullets.append(
                                f"Room Tier Breach: Policy limits stay to '{eligible_tier}', but billed rate is ₹{daily_r:,.0f}/day (cap ₹{item_cap:,.0f}/day)."
                            )
                        else:
                            bullets.append(
                                f"Room Cap Breach: Billed ₹{daily_r:,.0f}/day exceeds 1% SI / Tier cap (₹{item_cap:,.0f}/day)."
                            )
                        note = (
                            f"Deduct ₹{room_cut:,.2f} directly for excess room tariff. This breach triggers a "
                            f"{round((1 - worst_prop_factor) * 100, 1)}% proportional cut on associated surgical & OT fees."
                        )
                    if day_count_validation["day_count_mismatch"]:
                        bullets.append(
                            f"Stay Mismatch: {day_count_validation['billed_room_nights']} billed nights vs. {day_count_validation['actual_los_days']}-day discharge stay."
                        )
            elif s_no in assoc_map:
                b_info = assoc_map[s_no]
                ded_amt += b_info["proportional_deduction"]
                status_tag = "PROPORTIONAL_CUT"
                bullets.append(
                    f"Proportional Scaling Applied: Reduced by {b_info['penalty_percentage']}% (-₹{b_info['proportional_deduction']:,.2f}) "
                    f"because room stayed above policy eligibility."
                )
                note = (
                    f"IRDAI Rule 4(b) requires proportionate reduction on surgeon/OT fees when room tier/cap is exceeded. "
                    f"Admissible amount reduced to ₹{b_info['admissible_amount']:,.2f}."
                )
            elif itm.get("is_non_payable_consumable"):
                ded_amt += amt
                status_tag = "IRDAI_EXCLUDED"
                bullets.append(f"IRDAI Non-Payable: {itm.get('exclusion_reason', 'Personal/non-medical item')}.")
                note = f"100% disallowed under IRDAI Schedule I non-payable consumables list (-₹{amt:,.2f})."

            if s_no in cosurg_map:
                c_cut = cosurg_map[s_no]["co_surgery_deduction"]
                ded_amt += c_cut
                status_tag = "CO_SURGERY_SCALED"
                bullets.append(f"Multi-Procedure Co-Surgery Rule: Secondary surgery scaled to 50% (-₹{c_cut:,.2f}).")
                note = "Indian co-surgery standard reimburses 100% for primary procedure and 50% for secondary procedure in same sitting."

            if s_no in cghs_map:
                c_info = cghs_map[s_no]
                if c_info["variance_percentage"] > 20:
                    bullets.append(
                        f"CGHS Benchmark Alert: +{c_info['variance_percentage']}% above NABH Metro benchmark (₹{c_info['cghs_benchmark_rate']:,.0f})."
                    )
                else:
                    bullets.append(f"CGHS Aligned: Within NABH Metro benchmark (₹{c_info['cghs_benchmark_rate']:,.0f}).")

            if not bullets:
                bullets.append("No statutory exclusions, room cap breaches, or clinical discrepancies found.")

            ded_amt = min(max(0.0, amt), round(ded_amt, 2))
            line_by_line_analysis.append({
                "s_no": s_no,
                "description": itm.get("description"),
                "billed_amount": amt,
                "deduction_amount": round(ded_amt, 2),
                "admissible_amount": max(0.0, round(amt - ded_amt, 2)),
                "status": status_tag,
                "finding_bullets": bullets,
                "officer_note": note
            })

        return {
            "status": "success",
            "claim_id": claim_data.get("id"),
            "section_45_moratorium": sec_45_summary,
            "waiting_periods": waiting_period_summary,
            "day_count_validation": day_count_validation,
            "clinical_correlation": clinical_summary,
            "line_by_line_analysis": line_by_line_analysis,
            "corrupt_line_alerts": corrupt_line_alerts,
            "hard_rejection_reasons": hard_rejection_reasons,
            "multi_policy_coordination": multi_policy_summary,
            "financial_summary": {
                "total_billed_amount": total_billed,
                "total_deductions": total_deductions,
                "net_admissible_amount": net_admissible_amount,
                "admissible_percentage": admissible_pct,
                "room_rent_deductions": round(total_room_deductions, 2),
                "consumables_deductions": round(consumables_deduction_total, 2),
                "co_surgery_deductions": round(co_surgery_deduction, 2),
                "sublimit_deductions": round(sublimit_deduction, 2),
                "deductible_applied": round(deductible_cut, 2),
                "copay_percentage": copay_pct,
                "copay_deductions": round(copay_deduction, 2)
            },
            "room_rent_proportional_adjudication": room_deduction_summary,
            "non_payable_consumables": {
                "deduction_total": consumables_deduction_total,
                "items": consumables_items
            },
            "cghs_tariff_benchmarking": cghs_reconciliation_list
        }


statutory_adjudication_engine = StatutoryAdjudicationEngine()
