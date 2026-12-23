import React from 'react';
import { ShieldAlert, ShieldCheck, UserCheck, Building, CopyCheck } from 'lucide-react';
import { SkeletonCard } from './SkeletonCard';
import { JargonTooltip } from './common/JargonTooltip';

export function ValidationPanel({ loading, validationData }) {
  if (loading || !validationData) {
    return (
      <div className="space-y-3 font-sans">
        <SkeletonCard lines={3} />
        <SkeletonCard lines={3} />
        <SkeletonCard lines={3} />
      </div>
    );
  }

  const { duplicate_detection, nmc_doctor_validation, rohini_hospital_validation, is_all_clear } = validationData;
  const hasAnyCheck = Boolean(duplicate_detection || nmc_doctor_validation || rohini_hospital_validation);

  if (!hasAnyCheck) {
    return null;
  }

  return (
    <div className="space-y-3 font-sans">
      
      {/* 1. Overall Verification Banner */}
      <div className={`rounded-2xl p-4 border shadow-sm ${
        is_all_clear
          ? "bg-[#EBF7EE] border-[#BDE8C6]"
          : "bg-[#FDF2F2] border-[#F9C6C7]"
      }`}>
        <div className="flex items-center gap-2 mb-1">
          {is_all_clear ? (
            <ShieldCheck className="h-5 w-5 text-[#00875A]" />
          ) : (
            <ShieldAlert className="h-5 w-5 text-[#D9383A]" />
          )}
          <span className="font-serif font-bold text-sm text-[#141414]">
            {is_all_clear ? "All Background Checks Passed" : "Background Check Alert"}
          </span>
        </div>
        <p className="text-xs text-slate-600 leading-relaxed font-sans">
          {is_all_clear
            ? "No duplicate claim found, treating doctor license is active, and hospital is in the cashless network."
            : "One or more background checks flagged an issue below. Review before approving payout."}
        </p>
      </div>

      {/* 2. Cross-Claim Deduplication Card */}
      {duplicate_detection && (
        <div className={`rounded-2xl p-4 border shadow-sm ${
          duplicate_detection.is_duplicate 
            ? "bg-[#FDF2F2] border-[#F9C6C7]" 
            : "bg-white border-[#EBE7DF]"
        }`}>
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-1.5">
              <CopyCheck className={`h-4 w-4 ${duplicate_detection.is_duplicate ? "text-[#D9383A]" : "text-[#4F50FF]"}`} />
              <span className="font-serif font-bold text-xs text-[#141414]">
                Cross-Claim Deduplication Engine
              </span>
            </div>
            <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
              duplicate_detection.is_duplicate
                ? "bg-[#FEE2E2] text-[#B91C1C] border-[#FCA5A5]"
                : "bg-[#EBF7EE] text-[#00875A] border-[#BDE8C6]"
            }`}>
              {duplicate_detection.is_duplicate ? "Duplicate Found" : "Unique Claim"}
            </span>
          </div>

          <div className="bg-[#FAF8F4] p-2.5 rounded-xl border border-[#EBE7DF] text-xs space-y-1 mb-2">
            <div className="flex items-center justify-between">
              <span className="text-slate-500 font-medium">SHA-256 Fingerprint:</span>
              <span className="font-mono font-bold text-[#141414] text-[11px]">
                {duplicate_detection.fingerprint}
              </span>
            </div>
            {duplicate_detection.prior_submission_id && (
              <div className="flex items-center justify-between text-[#D9383A] pt-1 border-t border-[#EBE7DF]">
                <span>Prior Submission:</span>
                <span className="font-mono font-bold">
                  {duplicate_detection.prior_submission_id} ({duplicate_detection.prior_submission_date})
                </span>
              </div>
            )}
          </div>

          <p className={`text-[11px] leading-relaxed font-medium p-2 rounded-lg border ${
            duplicate_detection.is_duplicate 
              ? "bg-[#FEE2E2]/60 text-[#991B1B] border-[#FCA5A5]" 
              : "bg-[#F6F4EE] text-slate-700 border-[#EBE7DF]"
          }`}>
            {duplicate_detection.advisory}
          </p>
        </div>
      )}

      {/* 3. NMC Doctor Registry Validation Card */}
      {nmc_doctor_validation && (
        <div className={`rounded-2xl p-4 border shadow-sm ${
          nmc_doctor_validation.risk_level === "CRITICAL"
            ? "bg-[#FDF2F2] border-[#F9C6C7]"
            : nmc_doctor_validation.risk_level === "HIGH"
            ? "bg-[#FFFDF7] border-[#F3E3B5]"
            : "bg-white border-[#EBE7DF]"
        }`}>
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-1.5">
              <UserCheck className={`h-4 w-4 ${
                nmc_doctor_validation.is_active ? "text-[#00875A]" : "text-[#D9383A]"
              }`} />
              <span className="font-serif font-bold text-xs text-[#141414]">
                <JargonTooltip term="NMC" /> Practitioner Registry
              </span>
            </div>
            <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
              nmc_doctor_validation.is_active
                ? "bg-[#EBF7EE] text-[#00875A] border-[#BDE8C6]"
                : "bg-[#FEE2E2] text-[#B91C1C] border-[#FCA5A5]"
            }`}>
              {nmc_doctor_validation.is_active ? "Active Registration" : "License Flagged"}
            </span>
          </div>

          <div className="bg-[#FAF8F4] p-2.5 rounded-xl border border-[#EBE7DF] text-xs space-y-1.5 mb-2">
            <div className="flex items-center justify-between">
              <span className="text-slate-500 font-medium">NMC Number:</span>
              <span className="font-mono font-bold text-[#141414]">
                {nmc_doctor_validation.nmc_number || "Not Found"}
              </span>
            </div>
            {nmc_doctor_validation.doctor_name && (
              <div className="flex items-center justify-between">
                <span className="text-slate-500 font-medium">Verified Physician:</span>
                <span className="font-serif font-bold text-[#141414]">
                  {nmc_doctor_validation.doctor_name}
                </span>
              </div>
            )}
            {nmc_doctor_validation.specialty && (
              <div className="flex items-center justify-between">
                <span className="text-slate-500 font-medium">Specialty & State:</span>
                <span className="font-sans font-semibold text-slate-700">
                  {nmc_doctor_validation.specialty} ({nmc_doctor_validation.state})
                </span>
              </div>
            )}
          </div>

          <p className={`text-[11px] leading-relaxed font-medium p-2 rounded-lg border ${
            nmc_doctor_validation.is_active 
              ? "bg-[#EBF7EE]/60 text-[#00875A] border-[#BDE8C6]" 
              : "bg-[#FEE2E2]/60 text-[#991B1B] border-[#FCA5A5]"
          }`}>
            {nmc_doctor_validation.advisory}
          </p>
        </div>
      )}

      {/* 4. ROHINI Hospital Network Accreditation Card */}
      {rohini_hospital_validation && (
        <div className={`rounded-2xl p-4 border shadow-sm ${
          rohini_hospital_validation.cashless_eligible 
            ? "bg-white border-[#EBE7DF]" 
            : "bg-[#FFFDF7] border-[#F3E3B5]"
        }`}>
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-1.5">
              <Building className={`h-4 w-4 ${
                rohini_hospital_validation.cashless_eligible ? "text-[#4F50FF]" : "text-[#B45309]"
              }`} />
              <span className="font-serif font-bold text-xs text-[#141414]">
                NHA <JargonTooltip term="ROHINI" /> Accreditation
              </span>
            </div>
            <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
              rohini_hospital_validation.cashless_eligible
                ? "bg-[#EFF6FF] text-[#1D4ED8] border-[#BFDBFE]"
                : "bg-[#FFFDF7] text-[#B45309] border-[#F3E3B5]"
            }`}>
              {rohini_hospital_validation.empanelment_status}
            </span>
          </div>

          <div className="bg-[#FAF8F4] p-2.5 rounded-xl border border-[#EBE7DF] text-xs space-y-1 mb-2">
            <div className="flex items-center justify-between">
              <span className="text-slate-500 font-medium">ROHINI ID:</span>
              <span className="font-mono font-bold text-[#141414]">
                {rohini_hospital_validation.rohini_code}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-500 font-medium">Cashless Pre-Auth:</span>
              <span className={`font-bold ${
                rohini_hospital_validation.cashless_eligible ? "text-[#00875A]" : "text-[#D9383A]"
              }`}>
                {rohini_hospital_validation.cashless_eligible ? "Eligible (Network Empanelled)" : "Ineligible (Reimbursement Only)"}
              </span>
            </div>
          </div>

          <p className="text-[11px] leading-relaxed font-medium bg-[#F6F4EE] text-slate-700 p-2 rounded-lg border border-[#EBE7DF]">
            {rohini_hospital_validation.advisory}
          </p>
        </div>
      )}

    </div>
  );
}
