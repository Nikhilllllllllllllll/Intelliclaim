"""
IntelliClaim - Multi-Policy Coordination, Contribution & Benefit Stacking Engine
================================================================================
Handles scenarios where a claimant holds multiple active policies (e.g., 10 policies
across Term Life, Personal Accident, Critical Illness, and Health Indemnity) and files
concurrent claims for the same hospitalization, disease, or accident event.

Implements IRDAI Guidelines:
1. Benefit-Based Policies (Term Life, Personal Accident, Critical Illness):
   - Non-indemnity lump-sum payouts are legally 100% stackable across all active
     policies held by the person (subject to policy status, exclusions, & Section 45).
   - Supports Personal Accident Disability Schedule (100% Death/Double Loss, 50% Single Limb/Eye).
2. Indemnity Health Policies (Hospitalization Bills):
   - Enforces the IRDAI Contribution Clause: combined compensation across all applied
     health indemnity policies CANNOT exceed 100% of the net admissible hospital bill.
   - Computes exact pro-rata rupee share per applied policy based on each policy's
     Sum Insured weight and tracks spillover / already-settled exhaustion (₹0 payable
     once 100% of admissible medical expenses are reimbursed).
"""

import math
from typing import Dict, Any, List

from backend.app.services.adjudication.clinical_correlator import _safe_float


BENEFIT_BASED_TYPES = {"LIFE_TERM", "LIFE_ENDOWMENT", "CRITICAL_ILLNESS", "PERSONAL_ACCIDENT", "HOSPITAL_CASH"}
INDEMNITY_TYPES = {"HEALTH_INDEMNITY", "TOP_UP_HEALTH", "GROUP_MEDICLAIM"}

PA_DISABILITY_RATIOS = {
    "ACCIDENTAL_DEATH": 1.00,
    "PERMANENT_TOTAL_DISABILITY": 1.00,
    "LOSS_TWO_LIMBS_OR_TWO_EYES": 1.00,
    "LOSS_ONE_LIMB_AND_ONE_EYE": 1.00,
    "LOSS_ONE_LIMB_OR_ONE_EYE": 0.50,
    "PERMANENT_PARTIAL_DISABILITY": 0.25,
    "HOSPITALIZATION_ONLY": 0.00
}


class MultiPolicyCoordinationEngine:
    """
    Recognizes concurrent multi-policy claims for the same person/event and
    calculates exact compensation payable per policy.
    """

    def evaluate_multi_policy_payout(
        self,
        net_admissible_medical_bill: float,
        applied_policies: List[Dict[str, Any]],
        event_type: str = "DISEASE",  # "DISEASE" | "ACCIDENT" | "DEATH" | "CRITICAL_ILLNESS"
        pa_injury_outcome: str = "HOSPITALIZATION_ONLY",
        already_settled_indemnity_amount: float = 0.0
    ) -> Dict[str, Any]:
        """
        Evaluates compensation across 1 to N (e.g., 10) policies held by a person.
        Each item in `applied_policies` accepts:
          - policy_number (str)
          - insurer_name (str)
          - policy_type: HEALTH_INDEMNITY | LIFE_TERM | PERSONAL_ACCIDENT | CRITICAL_ILLNESS | HOSPITAL_CASH
          - sum_insured (float)
          - active_years (float)
          - claim_applied (bool, default True)
          - claim_event_valid (bool, optional — e.g., excluded/fraudulent if False)
        """
        safe_bill = max(0.0, _safe_float(net_admissible_medical_bill, 0.0))
        safe_settled = max(0.0, _safe_float(already_settled_indemnity_amount, 0.0))
        valid_policies_in = [p for p in (applied_policies or []) if isinstance(p, dict)]

        if not valid_policies_in:
            return {
                "is_multi_policy_event": False,
                "total_policies_linked": 0,
                "total_policies_in_portfolio": 0,
                "applied_policies_count": 0,
                "unapplied_policies_count": 0,
                "admissible_medical_bill_cap": safe_bill,
                "total_indemnity_compensation": 0.0,
                "total_fixed_benefit_compensation": 0.0,
                "total_compensation_across_policies": 0.0,
                "per_policy_allocations": [],
                "advisory": "No policy records supplied."
            }

        indemnity_queue = []
        benefit_queue = []
        not_applied_list = []

        for p in valid_policies_in:
            p_type = str(p.get("policy_type") or "HEALTH_INDEMNITY").upper()
            is_applied = p.get("claim_applied", True)
            if not is_applied:
                not_applied_list.append(p)
                continue
            if p_type in BENEFIT_BASED_TYPES:
                benefit_queue.append(p)
            else:
                indemnity_queue.append(p)

        allocations = []
        remaining_medical_liability = max(0.0, round(safe_bill - safe_settled, 2))

        # ─────────────────────────────────────────────────────────────────────
        # 1. INDEMNITY HEALTH POLICIES — IRDAI Pro-Rata Contribution Split
        # ─────────────────────────────────────────────────────────────────────
        if indemnity_queue:
            valid_indemnity = [p for p in indemnity_queue if p.get("claim_event_valid", True)]
            total_indemnity_si = sum(max(0.0, _safe_float(p.get("sum_insured"), 0.0)) for p in valid_indemnity)

            # Cap combined indemnity payout across all active policies at remaining medical bill
            cap_pool = remaining_medical_liability

            # Initial pro-rata pass keyed by index (prevents duplicate/missing policy_number collisions)
            pro_rata_raw: Dict[int, float] = {}
            valid_indices = [idx for idx, p in enumerate(indemnity_queue) if p.get("claim_event_valid", True)]
            for idx in valid_indices:
                p = indemnity_queue[idx]
                si = max(0.0, _safe_float(p.get("sum_insured"), 0.0))
                if remaining_medical_liability <= 0 or total_indemnity_si <= 0:
                    pro_rata_raw[idx] = 0.0
                else:
                    share = cap_pool * (si / total_indemnity_si)
                    pro_rata_raw[idx] = min(si, share)

            # Redistribute any spillover if a smaller policy hit its SI ceiling
            distributed = sum(pro_rata_raw.values())
            leftover = max(0.0, cap_pool - distributed)
            if leftover > 0.001:
                for idx in valid_indices:
                    p = indemnity_queue[idx]
                    si = max(0.0, _safe_float(p.get("sum_insured"), 0.0))
                    headroom = si - pro_rata_raw[idx]
                    if headroom > 0:
                        add = min(leftover, headroom)
                        pro_rata_raw[idx] += add
                        leftover -= add
                    if leftover <= 0.001:
                        break

            # Largest-remainder 1-paisa distribution so 3-way splits don't drop ₹0.01 while strictly staying <= cap_pool
            paise_alloc: Dict[int, int] = {}
            if remaining_medical_liability > 0 and valid_indices:
                cap_paise = int(round(cap_pool * 100.0))
                si_paise_map = {
                    idx: int(math.floor(max(0.0, _safe_float(indemnity_queue[idx].get("sum_insured"), 0.0)) * 100.0 + 1e-9))
                    for idx in valid_indices
                }
                remainders: List[tuple] = []
                for idx in valid_indices:
                    exact_p = pro_rata_raw.get(idx, 0.0) * 100.0
                    fl_p = min(si_paise_map[idx], int(math.floor(exact_p + 1e-9)))
                    paise_alloc[idx] = fl_p
                    remainders.append((exact_p - fl_p, -idx, idx))

                target_paise = min(cap_paise, int(round(sum(pro_rata_raw.values()) * 100.0)))
                leftover_paise = max(0, target_paise - sum(paise_alloc.values()))
                if leftover_paise > 0:
                    remainders.sort(reverse=True)
                    for _rem, _neg_i, idx in remainders:
                        if leftover_paise <= 0:
                            break
                        if paise_alloc[idx] < si_paise_map[idx]:
                            paise_alloc[idx] += 1
                            leftover_paise -= 1

            # Track running rounded total so combined indemnity payout never exceeds cap_pool by even ₹0.01
            rounded_running = 0.0
            for idx, p in enumerate(indemnity_queue):
                p_num = p.get("policy_number") or "POL-UNK"
                si = max(0.0, _safe_float(p.get("sum_insured"), 0.0))
                insurer = p.get("insurer_name") or "Health Insurer"

                if not p.get("claim_event_valid", True):
                    allocations.append({
                        "policy_number": p_num,
                        "insurer_name": insurer,
                        "policy_category": "INDEMNITY_HEALTH",
                        "sum_insured": si,
                        "compensation_payable": 0.0,
                        "payout_status": "REJECTED_POLICY_EXCLUSION",
                        "reason": p.get("exclusion_reason", "Claim rejected due to policy waiting period or exclusion.")
                    })
                    continue

                if remaining_medical_liability <= 0:
                    allocations.append({
                        "policy_number": p_num,
                        "insurer_name": insurer,
                        "policy_category": "INDEMNITY_HEALTH",
                        "sum_insured": si,
                        "compensation_payable": 0.0,
                        "payout_status": "ZERO_BILL_ALREADY_SATISFIED",
                        "reason": (
                            f"₹0 payable under IRDAI Contribution Clause: Full admissible medical bill "
                            f"(₹{safe_bill:,.2f}) already settled via prior indemnity policies."
                        )
                    })
                else:
                    pay_amt = round(paise_alloc.get(idx, 0) / 100.0, 2)
                    max_left = round(max(0.0, cap_pool - rounded_running), 2)
                    if pay_amt > max_left:
                        pay_amt = max_left
                    rounded_running = round(rounded_running + pay_amt, 2)
                    weight_pct = round((si / total_indemnity_si) * 100, 1) if total_indemnity_si > 0 else 0.0
                    allocations.append({
                        "policy_number": p_num,
                        "insurer_name": insurer,
                        "policy_category": "INDEMNITY_HEALTH",
                        "sum_insured": si,
                        "contribution_weight_pct": weight_pct,
                        "compensation_payable": pay_amt,
                        "payout_status": "CONTRIBUTION_SPLIT_APPROVED" if len(valid_indemnity) > 1 else "INDEMNITY_APPROVED",
                        "reason": (
                            f"IRDAI Contribution Share ({weight_pct}% of active indemnity pool) towards "
                            f"₹{safe_bill:,.2f} admissible hospital bill."
                            if len(valid_indemnity) > 1 else
                            f"Single active indemnity policy covers ₹{pay_amt:,.2f} (up to Sum Insured ₹{si:,.2f})."
                        )
                    })

        # ─────────────────────────────────────────────────────────────────────
        # 2. FIXED BENEFIT POLICIES (Life / PA / CI) — Stackable Across All N Policies
        # ─────────────────────────────────────────────────────────────────────
        for p in benefit_queue:
            p_num = p.get("policy_number") or "POL-UNK"
            p_type = str(p.get("policy_type") or "LIFE_TERM").upper()
            si = max(0.0, _safe_float(p.get("sum_insured"), 0.0))
            insurer = p.get("insurer_name") or "Life / Accident Insurer"

            if not p.get("claim_event_valid", True):
                allocations.append({
                    "policy_number": p_num,
                    "insurer_name": insurer,
                    "policy_category": p_type,
                    "sum_insured": si,
                    "compensation_payable": 0.0,
                    "payout_status": "REJECTED_NON_TRIGGER_OR_EXCLUSION",
                    "reason": p.get("exclusion_reason", "Benefit trigger condition not met.")
                })
                continue

            payable = 0.0
            status_tag = "STACKABLE_BENEFIT_PAID"
            reason = ""

            if p_type in {"LIFE_TERM", "LIFE_ENDOWMENT"}:
                if event_type == "DEATH":
                    payable = si
                    reason = (
                        f"Life Insurance Pays 100% Sum Assured (₹{si:,.2f}). Fixed-benefit life policies "
                        f"stack independently — all valid life policies pay out regardless of other active insurers."
                    )
                else:
                    payable = 0.0
                    status_tag = "NO_PAYOUT_SURVIVOR_ALIVE"
                    reason = (
                        "Life Insurance pays only upon death (or via attached Critical Illness/Disability rider). "
                        "₹0 payable under base Life cover for survival hospitalization."
                    )
            elif p_type == "PERSONAL_ACCIDENT":
                if event_type in {"ACCIDENT", "DEATH"} and pa_injury_outcome in PA_DISABILITY_RATIOS:
                    ratio = PA_DISABILITY_RATIOS[pa_injury_outcome]
                    if event_type == "DEATH" and pa_injury_outcome == "HOSPITALIZATION_ONLY":
                        ratio = 1.0
                    payable = round(si * ratio, 2)
                    if payable > 0:
                        reason = (
                            f"Personal Accident pays {int(ratio*100)}% of Sum Insured (₹{payable:,.2f}) "
                            f"for '{pa_injury_outcome.replace('_', ' ')}'. Stackable alongside all other PA & Health policies."
                        )
                    else:
                        status_tag = "NO_DISABILITY_PAYOUT_MEDICAL_ONLY"
                        reason = "Base PA lumpsum triggers only on Accidental Death or Permanent Disability (use Medical Expense rider if active)."
                else:
                    status_tag = "NON_ACCIDENTAL_EVENT"
                    reason = "Personal Accident policy does not trigger for natural disease illness."
            elif p_type == "CRITICAL_ILLNESS":
                ci_triggered = (
                    (event_type == "CRITICAL_ILLNESS" and p.get("critical_illness_triggered", True))
                    or (event_type == "DISEASE" and p.get("critical_illness_triggered") is True)
                )
                if ci_triggered:
                    payable = si
                    reason = (
                        f"Critical Illness Lump-Sum (₹{si:,.2f}) pays 100% independently upon diagnosis confirmation, "
                        f"regardless of other health/life payouts."
                    )
                else:
                    status_tag = "CONDITION_NOT_LISTED"
                    reason = "Diagnosis does not match defined Critical Illness schedule (₹0 payable)."
            elif p_type == "HOSPITAL_CASH":
                los_days = max(1, int(_safe_float(p.get("los_days"), 2.0)))
                daily_cash = max(0.0, _safe_float(p.get("daily_cash_benefit"), 2000.0))
                payable = round(los_days * daily_cash, 2)
                reason = f"Daily Hospital Cash benefit pays ₹{daily_cash:,.0f}/day × {los_days} days = ₹{payable:,.2f} independent of bills."

            allocations.append({
                "policy_number": p_num,
                "insurer_name": insurer,
                "policy_category": p_type,
                "sum_insured": si,
                "compensation_payable": payable,
                "payout_status": status_tag,
                "reason": reason
            })

        # Unapplied policies summary
        for p in not_applied_list:
            allocations.append({
                "policy_number": p.get("policy_number") or "POL-UNK",
                "insurer_name": p.get("insurer_name") or "Unapplied Insurer",
                "policy_category": str(p.get("policy_type") or "LIFE_TERM").upper(),
                "sum_insured": max(0.0, _safe_float(p.get("sum_insured"), 0.0)),
                "compensation_payable": 0.0,
                "payout_status": "NOT_APPLIED_BY_CLAIMANT",
                "reason": "Policy active in holder portfolio but claimant has not submitted a claim here yet."
            })

        total_indemnity_paid = round(
            sum(a["compensation_payable"] for a in allocations if a["policy_category"] == "INDEMNITY_HEALTH"),
            2
        )
        total_benefit_paid = round(
            sum(a["compensation_payable"] for a in allocations if a["policy_category"] != "INDEMNITY_HEALTH"),
            2
        )
        grand_total = round(total_indemnity_paid + total_benefit_paid, 2)

        return {
            "is_multi_policy_event": len(valid_policies_in) > 1,
            "total_policies_in_portfolio": len(valid_policies_in),
            "applied_policies_count": len(indemnity_queue) + len(benefit_queue),
            "unapplied_policies_count": len(not_applied_list),
            "admissible_medical_bill_cap": safe_bill,
            "total_indemnity_compensation": total_indemnity_paid,
            "total_fixed_benefit_compensation": total_benefit_paid,
            "total_compensation_across_policies": grand_total,
            "per_policy_allocations": allocations,
            "advisory": (
                f"Detected {len(indemnity_queue) + len(benefit_queue)} concurrent claim applications out of "
                f"{len(valid_policies_in)} linked policies. Health Indemnity capped at ₹{safe_bill:,.2f} "
                f"(IRDAI Contribution Rule); Fixed-Benefit policies evaluated independently."
            )
        }


multi_policy_engine = MultiPolicyCoordinationEngine()
