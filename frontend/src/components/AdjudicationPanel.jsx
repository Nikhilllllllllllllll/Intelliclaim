import React, { useState } from 'react';
import { Scale, TrendingUp, Calendar, ShieldCheck, Stethoscope, FileDown, AlertTriangle } from 'lucide-react';
import { SkeletonCard } from './SkeletonCard';
import { JargonTooltip } from './common/JargonTooltip';
import { API_BASE, useAuth } from '../context/AuthContext';

export function AdjudicationPanel({
  loading,
  claimData,
  adjudicationData,
  selectedPresetId
}) {
  const { apiFetch } = useAuth();
  const [pdfDownloading, setPdfDownloading] = useState(false);
  const [pdfError, setPdfError] = useState(null);
  if (loading) {
    return (
      <div className="space-y-3">
        <SkeletonCard lines={4} />
        <SkeletonCard lines={3} />
        <SkeletonCard lines={3} />
      </div>
    );
  }
  if (!adjudicationData) {
    return (
      <div className="bg-white rounded-2xl p-6 border border-[#EAE7DD] text-xs text-slate-600 space-y-1.5">
        <div className="font-serif font-bold text-sm text-[#18181D]">No Detailed Rule Breakdown Saved Yet</div>
        <p className="leading-relaxed">
          {claimData?.advisory || 'Open the bill line items or patient verification tab to review this claim.'}
        </p>
      </div>
    );
  }

  const billedAmount = claimData?.claimed_amount || 0;
  const fin = adjudicationData?.financial_summary || {};
  const netAdmissible = fin.net_admissible_amount ?? billedAmount;
  const totalDeductions = fin.total_deductions ?? 0;
  const roomRentDeductions = fin.room_rent_deductions ?? 0;
  const consumablesDed = fin.consumables_deductions ?? 0;
  const coSurgeryDed = fin.co_surgery_deductions ?? 0;
  const sublimitDed = fin.sublimit_deductions ?? 0;
  const deductibleApplied = fin.deductible_applied ?? 0;
  const copayDed = fin.copay_deductions ?? 0;
  const hardRejects = adjudicationData?.hard_rejection_reasons || [];
  const corruptAlerts = adjudicationData?.corrupt_line_alerts || [];
  const hasDeductions = totalDeductions > 0;
  const dayCount = adjudicationData?.day_count_validation;
  const isPreset = ['apollo_genuine', 'apollo_tampered', 'apollo_flattened'].includes(selectedPresetId);

  const handleDownloadLetter = async () => {
    setPdfDownloading(true);
    setPdfError(null);
    try {
      const res = isPreset
        ? await apiFetch(`${API_BASE}/claims/preset/${selectedPresetId}/settlement-letter`)
        : await apiFetch(`${API_BASE}/claims/generate-settlement-letter`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              workflow_id: claimData?.workflow_id,
              claim_data: claimData,
              adjudication_data: adjudicationData,
              voucher_id: claimData?.voucher_id,
            }),
          });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Could not download letter (HTTP ${res.status})`);
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Settlement_Letter_${claimData?.policy_number || 'Claim'}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setPdfError(err.message || 'Unable to download settlement letter right now.');
    } finally {
      setPdfDownloading(false);
    }
  };

  return (
    <div className="space-y-4 font-sans">
      {hardRejects.length > 0 && (
        <div className="bg-[#FFF2F1] border border-[#FACAC4] rounded-2xl p-4 text-xs text-[#991B1B] space-y-1.5">
          <div className="font-serif font-bold text-sm text-[#D9383A] flex items-center gap-1.5">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>Statutory Hard Rejection Triggered (₹0 Admissible)</span>
          </div>
          {hardRejects.map((hr, idx) => (
            <div key={idx} className="font-medium">• {hr}</div>
          ))}
        </div>
      )}

      {corruptAlerts.length > 0 && (
        <div className="bg-[#FFF8E6] border border-[#F3D798] rounded-2xl p-4 text-xs text-[#92400E] space-y-1">
          <div className="font-bold">Anomalous Billing Value Alerts:</div>
          {corruptAlerts.map((ca, idx) => (
            <div key={idx}>• {ca}</div>
          ))}
        </div>
      )}
      
      {adjudicationData?.is_summary_from_sqlite && !adjudicationData?.clinical_correlation && claimData?.advisory && (
        <div className="bg-white rounded-2xl p-4 border border-[#EAE7DD] text-xs text-[#3F3F46] space-y-1">
          <div className="font-bold text-[11px] uppercase tracking-wider text-slate-400">Saved Review Note</div>
          <p className="leading-relaxed">{claimData.advisory}</p>
        </div>
      )}

      {/* 1. Pure White Settlement Voucher Summary Card */}
      <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD] shadow-sm">
        <div className="flex items-center justify-between text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-2">
          <span>Final Payout Summary</span>
          <span className="font-mono">
            <JargonTooltip term="IRDAI" /> Guidelines
          </span>
        </div>

        <div className="flex items-baseline justify-between mb-3">
          <div>
            <span className="text-xs font-medium text-slate-500 block">Final Payable Amount</span>
            <span className="font-serif text-3xl font-bold text-[#18181D] tracking-tight">
              ₹{Number(netAdmissible || 0).toLocaleString('en-IN')}.00
            </span>
          </div>

          <div className="text-right">
            <span
              className={`px-3 py-1 rounded-full text-xs font-bold ${
                hasDeductions
                  ? 'bg-[#FFF2F1] text-[#D9383A]'
                  : 'bg-[#EBF7EE] text-[#00875A]'
              }`}
            >
              {hasDeductions ? `-₹${Number(totalDeductions || 0).toLocaleString('en-IN')}.00 Deducted` : 'Full Amount Payable'}
            </span>
          </div>
        </div>

        <div className="space-y-2 pt-3 border-t border-[#F2EFE8] text-xs">
          <div className="flex items-center justify-between">
            <span className="text-slate-600 font-medium">Hospital Bill Amount:</span>
            <span className="font-mono font-bold text-[#18181D]">
              ₹{Number(billedAmount || 0).toLocaleString('en-IN')}.00
            </span>
          </div>

          {hasDeductions && (
            <>
              {roomRentDeductions > 0 && (
                <div className="flex items-center justify-between text-[#D9383A]">
                  <span className="font-medium">
                    <JargonTooltip term="1% SI Rule" /> Cut:
                  </span>
                  <span className="font-mono font-bold">-₹{Number(roomRentDeductions || 0).toLocaleString('en-IN')}.00</span>
                </div>
              )}
              {consumablesDed > 0 && (
                <div className="flex items-center justify-between text-[#B45309]">
                  <span className="font-medium">IRDAI Non-Payable Consumables:</span>
                  <span className="font-mono font-bold">-₹{Number(consumablesDed || 0).toLocaleString('en-IN')}.00</span>
                </div>
              )}
              {coSurgeryDed > 0 && (
                <div className="flex items-center justify-between text-[#B45309]">
                  <span className="font-medium">Co-Surgery 50% Reduction:</span>
                  <span className="font-mono font-bold">-₹{Number(coSurgeryDed || 0).toLocaleString('en-IN')}.00</span>
                </div>
              )}
              {sublimitDed > 0 && (
                <div className="flex items-center justify-between text-[#D9383A]">
                  <span className="font-medium">Disease Sub-Limit Cap Deduction:</span>
                  <span className="font-mono font-bold">-₹{Number(sublimitDed || 0).toLocaleString('en-IN')}.00</span>
                </div>
              )}
              {deductibleApplied > 0 && (
                <div className="flex items-center justify-between text-[#B45309]">
                  <span className="font-medium">Policy Deductible:</span>
                  <span className="font-mono font-bold">-₹{Number(deductibleApplied || 0).toLocaleString('en-IN')}.00</span>
                </div>
              )}
              {copayDed > 0 && (
                <div className="flex items-center justify-between text-[#B45309]">
                  <span className="font-medium">Co-Pay Deduction ({fin.copay_percentage}%):</span>
                  <span className="font-mono font-bold">-₹{Number(copayDed || 0).toLocaleString('en-IN')}.00</span>
                </div>
              )}
              {roomRentDeductions === 0 && consumablesDed === 0 && coSurgeryDed === 0 && sublimitDed === 0 && deductibleApplied === 0 && copayDed === 0 && (
                <div className="flex items-center justify-between text-[#D9383A]">
                  <span className="font-medium">Total Deductions Applied:</span>
                  <span className="font-mono font-bold">-₹{Number(totalDeductions || 0).toLocaleString('en-IN')}.00</span>
                </div>
              )}
              <div className="flex items-center justify-between text-[#00875A]">
                <span className="font-bold">Payable Ratio:</span>
                <span className="font-mono font-bold">
                  {fin.admissible_percentage}% of Billed
                </span>
              </div>
            </>
          )}
        </div>

        {/* Download Official PDF Settlement Letter (Authenticated Fetch) */}
        <div className="pt-4 mt-3 border-t border-[#F2EFE8] flex items-center justify-between">
          <span className="text-[11px] font-mono text-slate-400">
            <JargonTooltip term="ABDM HCX" /> Authorized
          </span>
          <button
            onClick={handleDownloadLetter}
            disabled={pdfDownloading}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full text-xs font-bold bg-[#4F50FF] hover:bg-[#3C3DE6] text-white shadow-sm transition-all cursor-pointer disabled:opacity-60"
          >
            <FileDown className="h-3.5 w-3.5" />
            <span>{pdfDownloading ? 'Generating PDF...' : 'Download Letter (PDF)'}</span>
          </button>
        </div>

        {pdfError && (
          <div className="mt-3 rounded-xl bg-[#FFF2F1] border border-[#FACAC4] px-3.5 py-2.5 text-xs font-semibold text-[#991B1B]">
            {pdfError}
          </div>
        )}
      </div>

      {/* 2. 1% Room Rent Proportional Capping Explainer */}
      {adjudicationData?.room_rent_proportional_adjudication && (
        <div
          className={`rounded-2xl p-5 border ${
            adjudicationData.room_rent_proportional_adjudication.is_room_limit_breached
              ? 'bg-[#FFFDF5] border-[#F3D798]'
              : 'bg-white border-[#BDE8C6]'
          }`}
        >
          <div className="flex items-center justify-between mb-2.5">
            <div className="flex items-center gap-2">
              <Scale
                className={`h-4 w-4 ${
                  adjudicationData.room_rent_proportional_adjudication.is_room_limit_breached
                    ? 'text-[#B45309]'
                    : 'text-[#00875A]'
                }`}
              />
              <span className="font-serif font-bold text-sm text-[#18181D]">
                <JargonTooltip term="1% SI Rule">1% Room Rent Limit Check</JargonTooltip>
              </span>
            </div>
            <span className="text-xs font-mono font-bold text-slate-500">
              Cap: ₹{Number(adjudicationData.room_rent_proportional_adjudication.eligible_daily_room_limit || 0).toLocaleString('en-IN')}/day
            </span>
          </div>

          {adjudicationData.room_rent_proportional_adjudication.is_room_limit_breached ? (
            <div className="space-y-3 text-xs">
              <ul className="list-disc pl-5 space-y-1 text-[#92400E]">
                <li>
                  <strong>Daily Room Rate Charged:</strong> ₹{Number(adjudicationData.room_rent_proportional_adjudication.billed_daily_rate || 0).toLocaleString('en-IN')}/day exceeds eligible limit.
                </li>
                <li>
                  <strong>Direct Room Excess Cut:</strong> -₹{Number(adjudicationData.room_rent_proportional_adjudication.excess_room_rent_deduction || 0).toLocaleString('en-IN')}.00 deducted.
                </li>
                <li>
                  <strong><JargonTooltip term="Proportional Reduction" /> Factor:</strong> {(Number(adjudicationData.room_rent_proportional_adjudication.proportional_factor ?? 1) * 100).toFixed(1)}% applied to associated OT/Surgeon fees.
                </li>
              </ul>

              {(adjudicationData.room_rent_proportional_adjudication.deduction_breakdown_items || []).length > 0 && (
                <div className="space-y-1.5 pt-2 border-t border-[#F3D798]">
                  {adjudicationData.room_rent_proportional_adjudication.deduction_breakdown_items.map((it) => (
                    <div key={it.s_no} className="bg-white p-2.5 rounded-xl border border-[#F3D798] flex items-center justify-between text-xs">
                      <span className="font-medium text-[#18181D] truncate max-w-[200px]">{it.description}</span>
                      <div className="text-right font-mono">
                        <span className="text-[#D9383A] font-bold block">-₹{Number(it.proportional_deduction || 0).toLocaleString('en-IN')}</span>
                        <span className="text-[10px] text-slate-500">Payable: ₹{Number(it.admissible_amount || 0).toLocaleString('en-IN')}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <p className="text-xs text-[#00875A] font-medium leading-relaxed">
              ✓ Billed Room Rent (₹{Number(adjudicationData.room_rent_proportional_adjudication.billed_daily_rate || 0).toLocaleString('en-IN')}/day) stays comfortably under the policy allowance (₹{Number(adjudicationData.room_rent_proportional_adjudication.eligible_daily_room_limit || 0).toLocaleString('en-IN')}/day). Full associated charges payable.
            </p>
          )}
        </div>
      )}

      {/* 3. Length of Stay (LOS) Cross-Validation */}
      {dayCount && (
        <div
          className={`rounded-2xl p-5 border ${
            dayCount.day_count_mismatch ? 'bg-[#FFFDF5] border-[#F3D798]' : 'bg-white border-[#EAE7DD]'
          }`}
        >
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2">
              <Calendar className={`h-4 w-4 ${dayCount.day_count_mismatch ? 'text-[#B45309]' : 'text-[#00875A]'}`} />
              <span className="font-serif font-bold text-sm text-[#18181D]">
                <JargonTooltip term="LOS">Length of Stay (LOS)</JargonTooltip> Cross-Check
              </span>
            </div>
            <span
              className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full ${
                dayCount.day_count_mismatch ? 'bg-[#FFF2F1] text-[#D9383A]' : 'bg-[#EBF7EE] text-[#00875A]'
              }`}
            >
              {dayCount.day_count_mismatch ? 'Discrepancy Found' : 'Verified'}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs mb-2.5">
            <div className="bg-[#F7F5EB] p-2.5 rounded-xl">
              <span className="text-[10px] text-slate-500 block">Discharge Stay</span>
              <span className="font-mono font-bold text-[#18181D]">{dayCount.actual_los_days} Days</span>
            </div>
            <div className="bg-[#F7F5EB] p-2.5 rounded-xl">
              <span className="text-[10px] text-slate-500 block">Billed Room Nights</span>
              <span className={`font-mono font-bold ${dayCount.day_count_mismatch ? 'text-[#D9383A]' : 'text-[#00875A]'}`}>
                {dayCount.billed_room_nights} Nights
              </span>
            </div>
          </div>

          <p className="text-xs text-[#52525B] leading-relaxed">{dayCount.advisory}</p>
        </div>
      )}

      {/* 4. Diagnosis & Treatment Note */}
      {adjudicationData?.clinical_correlation && (
        <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD]">
          <div className="flex items-center justify-between gap-2 mb-2.5">
            <div className="flex items-center gap-2">
              <Stethoscope className="h-4 w-4 text-[#4F50FF]" />
              <span className="font-serif font-bold text-sm text-[#18181D]">
                Diagnosis & Treatment Note
              </span>
            </div>
            <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-[#E9E8FD] text-[#3A3BE0] shrink-0">
              <JargonTooltip term="ICD-10">{adjudicationData.clinical_correlation.icd10_code}</JargonTooltip>
              {Number.isFinite(adjudicationData.clinical_correlation.coherence_score)
                ? ` • ${Math.round(adjudicationData.clinical_correlation.coherence_score * 100)}% Match`
                : ''}
            </span>
          </div>

          <p className="text-xs font-serif font-bold text-[#18181D] mb-2">
            Diagnosis: {adjudicationData.clinical_correlation.diagnosis_title}
          </p>
          <p className="text-xs text-[#52525B] leading-relaxed bg-[#F7F5EB] p-3 rounded-xl">
            {adjudicationData.clinical_correlation.advisory}
          </p>
        </div>
      )}

      {adjudicationData?.cghs_tariff_benchmarking?.length > 0 && (
        <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD]">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-[#4F50FF]" />
              <span className="font-serif font-bold text-sm text-[#18181D]">
                <JargonTooltip term="CGHS">CGHS</JargonTooltip> Reference Rate Check
              </span>
            </div>
            <span className="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-[#F7F5EB] text-slate-600">NABH Metro</span>
          </div>
          <div className="space-y-2.5">
            {adjudicationData.cghs_tariff_benchmarking.map((cghs) => (
              <div key={cghs.s_no} className="bg-[#F7F5EB] p-3 rounded-xl space-y-1.5 text-xs">
                <div className="flex items-center justify-between font-bold text-[#18181D]">
                  <span>{cghs.item_description}</span>
                  <span className={cghs.variance_percentage > 20 ? 'text-[#B45309]' : 'text-[#00875A]'}>
                    +{cghs.variance_percentage}%
                  </span>
                </div>
                <div className="flex items-center justify-between text-[11px] text-slate-600 font-mono">
                  <span>Billed: ₹{Number(cghs.billed_amount || 0).toLocaleString('en-IN')}</span>
                  <span>CGHS Benchmark: ₹{Number(cghs.cghs_benchmark_rate || 0).toLocaleString('en-IN')}</span>
                </div>
                <p className="text-[11px] text-slate-500 leading-snug">{cghs.advisory_note}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 5. Section 45 & Waiting Period Rules */}
      {adjudicationData?.waiting_periods && (
        <div className={`rounded-2xl p-4 border ${adjudicationData.waiting_periods.is_waiting_period_violated ? 'bg-[#FFF2F1] border-[#FACAC4]' : 'bg-white border-[#EAE7DD]'}`}>
          <div className="flex items-center justify-between text-xs font-bold mb-1">
            <JargonTooltip term="Waiting Period" showIcon>
              Waiting Period Compliance ({adjudicationData.waiting_periods.policy_inception_days} days cover)
            </JargonTooltip>
            <span className={`px-2 py-0.5 rounded-full text-[10px] ${adjudicationData.waiting_periods.is_waiting_period_violated ? 'bg-[#D9383A] text-white' : 'bg-[#EBF7EE] text-[#00875A]'}`}>
              {adjudicationData.waiting_periods.is_waiting_period_violated ? 'Violated' : 'Cleared'}
            </span>
          </div>
          <p className="text-xs text-[#52525B] leading-relaxed">{adjudicationData.waiting_periods.advisory}</p>
        </div>
      )}

      {adjudicationData?.section_45_moratorium && (
        <div className="bg-[#FFFDF5] rounded-2xl p-4 border border-[#F3D798]">
          <div className="flex items-center gap-2 text-xs font-bold text-[#92400E] mb-1">
            <ShieldCheck className="h-4 w-4 text-[#D97706]" />
            <JargonTooltip term="Section 45" showIcon>
              {adjudicationData.section_45_moratorium.is_incontestable
                ? 'Section 45 Incontestable Guarantee'
                : 'Policy Vintage & Waiting Period Status'}
            </JargonTooltip>
          </div>
          <p className="text-xs text-[#78350F] leading-relaxed">
            {adjudicationData.section_45_moratorium.legal_status}
          </p>
        </div>
      )}

    </div>
  );
}
