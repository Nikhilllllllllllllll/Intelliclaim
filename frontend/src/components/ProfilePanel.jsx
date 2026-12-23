import React from 'react';
import { Building2, Scale, Calendar } from 'lucide-react';
import { SkeletonCard } from './SkeletonCard';
import { JargonTooltip } from './common/JargonTooltip';

export function ProfilePanel({ loading, claimData, piiMasked, validationData, adjudicationData, forensicResult }) {
  if (loading || !claimData) {
    return (
      <div className="space-y-3.5">
        <SkeletonCard lines={3} />
        <SkeletonCard lines={2} />
        <SkeletonCard lines={3} />
        <SkeletonCard lines={4} />
      </div>
    );
  }

  const patientInitials = claimData.patient_name
    ? claimData.patient_name.split(' ').map(n => n[0]).join('')
    : 'PT';

  const vintageNum = claimData.policy_vintage_years != null ? Number(claimData.policy_vintage_years) : null;
  const hasVintage = vintageNum !== null && Number.isFinite(vintageNum);
  const ageText = claimData.patient_age != null && claimData.patient_age !== '' ? `${claimData.patient_age} Years` : null;
  const genderText = claimData.patient_gender && claimData.patient_gender !== '—' ? claimData.patient_gender : null;
  const demographicsLabel = [ageText, genderText].filter(Boolean).join(' • ') || 'Age & gender not provided';
  const claimedNum = Number(claimData.claimed_amount || 0);
  const sumInsuredNum = Number(claimData.sum_insured || 0);

  return (
    <div className="space-y-4 font-sans">
      
      {/* 1. Patient Identity Card (Pure White) */}
      <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD] shadow-sm">
        <div className="flex items-center gap-3 mb-3">
          <div className="h-11 w-11 rounded-full bg-[#4F50FF] text-white font-serif font-bold text-sm flex items-center justify-center shrink-0">
            {patientInitials}
          </div>
          <div>
            <h4 className="font-serif text-lg font-bold text-[#18181D] leading-tight">
              {piiMasked
                ? `${(claimData.patient_name || 'Patient').split(' ').map((w) => (w.length > 2 ? `${w[0]}***${w.slice(-1)}` : w)).join(' ')}`
                : (claimData.patient_name || 'Patient Record')}
            </h4>
            <p className="text-xs font-semibold text-slate-500 font-sans">
              {demographicsLabel}
            </p>
          </div>
        </div>

        <div className="space-y-2 text-xs pt-3 border-t border-[#F2EFE8]">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-slate-500">Aadhaar:</span>
            <span className="font-mono font-bold text-[#18181D]">
              {piiMasked
                ? (claimData.masked_aadhaar || 'Not provided')
                : (claimData.unmasked_aadhaar || claimData.masked_aadhaar || 'Not provided')}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-slate-500">Mobile Number:</span>
            <span className="font-mono font-bold text-[#18181D]">
              {piiMasked
                ? (claimData.masked_phone || 'Not provided')
                : (claimData.unmasked_phone || claimData.masked_phone || 'Not provided')}
            </span>
          </div>
        </div>
      </div>

      {/* 2. Financial Coverage Card (Pure White) */}
      <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD] shadow-sm">
        <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-1">
          Claimed Amount
        </div>
        <div className="font-serif text-3xl font-bold text-[#18181D] tracking-tight mb-3">
          ₹{claimedNum.toLocaleString('en-IN')}.00
        </div>

        <div className="bg-[#F7F5EB] rounded-xl p-3 space-y-2">
          <div className="flex items-center justify-between text-xs">
            <span className="font-medium text-slate-600">Policy Sum Insured:</span>
            <span className="font-mono font-bold text-[#18181D]">
              ₹{sumInsuredNum.toLocaleString('en-IN')}.00
            </span>
          </div>
          <div className="flex items-center justify-between text-xs">
            <span className="font-medium text-slate-600">Available Balance:</span>
            <span className="font-mono font-bold text-[#00875A]">
              ₹{Math.max(0, sumInsuredNum - claimedNum).toLocaleString('en-IN')}.00
            </span>
          </div>
        </div>
      </div>

      {/* 3. Policy & Section 45 Moratorium Card */}
      <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD] shadow-sm">
        <div className="flex items-center justify-between mb-1.5">
          <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">
            Policy Details
          </span>
          <Scale className="h-4 w-4 text-[#4F50FF]" />
        </div>
        <div className="font-serif text-sm font-bold text-[#18181D] truncate">
          {claimData.policy_name}
        </div>
        <div className="font-mono text-xs font-semibold text-slate-500 mb-3">
          #{claimData.policy_number}
        </div>

        <div className="bg-[#FAFAF7] border border-[#EAE7DD] rounded-xl p-3 text-xs">
          <div className="font-bold text-[#18181D]">
            {hasVintage
              ? vintageNum >= 3.0
                ? `Active for ${vintageNum} Years — Protected Policy`
                : `Active for ${vintageNum} Years — Waiting Rules May Apply`
              : 'Policy Age: Not Provided'}
          </div>
          <p className="text-slate-600 text-[11px] leading-relaxed mt-0.5">
            {hasVintage
              ? vintageNum >= 3.0
                ? 'Policies active for 3+ continuous years are protected against unfair rejection for past illnesses.'
                : 'Standard waiting periods apply for policies active under 3 years.'
              : 'Confirm policy start date before rejecting any condition under waiting period rules.'}
          </p>
        </div>
      </div>

      {/* 4. Hospital & Doctor Card */}
      <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD] shadow-sm">
        <div className="flex items-center justify-between mb-1.5">
          <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">
            Hospital & Doctor
          </span>
          <Building2 className="h-4 w-4 text-slate-400" />
        </div>
        <div className="font-serif text-sm font-bold text-[#18181D] leading-tight mb-2">
          {claimData.hospital_name}
        </div>
        <div className="flex items-center justify-between text-xs mb-3">
          <span className="text-slate-500 font-medium">Hospital ID (<JargonTooltip term="ROHINI" />):</span>
          <span className="font-mono font-bold text-[#1D4ED8] bg-[#EFF6FF] border border-[#BFDBFE] px-2.5 py-0.5 rounded-full">
            {claimData.rohini_code}
          </span>
        </div>

        <div className="bg-[#F7F5EB] rounded-xl p-3 space-y-2 text-xs text-slate-600">
          <div className="flex items-center gap-1.5 font-medium">
            <Calendar className="h-3.5 w-3.5 text-slate-400" />
            <span>Admitted: {claimData.admission_date} → Discharged: {claimData.discharge_date}</span>
          </div>
          <div className="pt-1.5 border-t border-[#EAE7DD]">
            Treating Doctor: <span className="font-bold text-[#18181D]">{claimData.treating_doctor}</span>
          </div>
        </div>
      </div>

    </div>
  );
}
