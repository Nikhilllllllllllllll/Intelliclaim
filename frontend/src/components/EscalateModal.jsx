import React, { useState, useEffect, useCallback } from 'react';
import { AlertOctagon, X, Check, Loader2 } from 'lucide-react';

export function EscalateModal({
  isOpen,
  onClose,
  adjudicationData,
  forensicResult,
  validationData,
  claimData,
  initialReason = '',
  apiBase,
  apiFetch,
  onSuccess,
}) {
  const [isEscalating, setIsEscalating] = useState(false);
  const [isEscalated, setIsEscalated] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);

  const handleClose = useCallback(() => {
    if (isEscalating) return;
    setIsEscalated(false);
    setErrorMsg(null);
    onClose();
  }, [isEscalating, onClose]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e) => {
      if (e.key === 'Escape') handleClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = prevOverflow;
    };
  }, [isOpen, handleClose]);

  if (!isOpen) return null;

  const roomRentDeductions = adjudicationData?.financial_summary?.room_rent_deductions ?? 0;
  const evidenceBullets = [];
  if (initialReason && initialReason.trim()) {
    evidenceBullets.push(`Officer Flagged Reason: ${initialReason.trim()}`);
  }
  if (forensicResult?.flagged_reasons?.length > 0) {
    forensicResult.flagged_reasons.forEach((r) => evidenceBullets.push(r));
  }
  if (validationData?.nmc_doctor_validation && !validationData.nmc_doctor_validation.is_active) {
    evidenceBullets.push(validationData.nmc_doctor_validation.advisory);
  }
  if (validationData?.rohini_hospital_validation && !validationData.rohini_hospital_validation.is_network_hospital) {
    evidenceBullets.push(validationData.rohini_hospital_validation.advisory);
  }
  if (adjudicationData?.hard_rejection_reasons?.length > 0) {
    adjudicationData.hard_rejection_reasons.forEach((hr) => evidenceBullets.push(hr));
  }
  if (roomRentDeductions > 0) {
    evidenceBullets.push(
      `Statutory 1% Room Rent Proportional Cut: ₹${Number(roomRentDeductions || 0).toLocaleString('en-IN')}.00`
    );
  }
  if (evidenceBullets.length === 0) {
    evidenceBullets.push('Manual SIU clinical & forensic audit requested by Claims Officer.');
  }

  const handleEscalate = async () => {
    const wfId = claimData?.workflow_id;
    if (!wfId) {
      setErrorMsg('Please open a live queued claim (not a sample demo) to escalate to the Fraud Team.');
      return;
    }
    setIsEscalating(true);
    setErrorMsg(null);
    try {
      const fetcher = apiFetch || fetch;
      const res = await fetcher(`${apiBase}/hcx/claims/${encodeURIComponent(wfId)}/transition`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          action: 'ESCALATE',
          notes: evidenceBullets.join(' | '),
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Failed with HTTP ${res.status}`);
      }
      const data = await res.json();
      if (onSuccess && data.claim) onSuccess(data.claim);
      setIsEscalated(true);
    } catch (err) {
      setErrorMsg(err.message || 'Unable to escalate case to SIU.');
    } finally {
      setIsEscalating(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="icl-escalate-modal-title"
      onClick={handleClose}
      className="fixed inset-0 bg-black/40 backdrop-blur-sm z-50 flex items-center justify-center p-4 font-sans"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="bg-white border border-[#EBE7DF] rounded-3xl max-w-lg w-full p-7 shadow-2xl relative"
      >
        <button
          type="button"
          onClick={handleClose}
          disabled={isEscalating}
          aria-label="Close modal"
          className="absolute top-6 right-6 text-slate-400 hover:text-[#141414] transition-colors cursor-pointer disabled:opacity-40"
        >
          <X className="h-5 w-5" />
        </button>

        {!isEscalated ? (
          <div>
            <div className="flex items-center gap-2.5 text-[#D9383A] font-bold text-xl mb-2">
              <AlertOctagon className="h-6 w-6" />
              <span id="icl-escalate-modal-title" className="font-serif">Escalate to Special Fraud Investigation Unit (SIU)</span>
            </div>
            <p className="text-xs text-slate-600 font-medium mb-3.5 leading-relaxed font-sans">
              This claim will be routed to the SIU Fraud Queue with verified forensic & statutory audit findings attached.
            </p>
            <div className="bg-[#FDF2F2] border border-[#F9C6C7] p-4 rounded-2xl text-xs text-[#991B1B] mb-4 space-y-1.5 font-semibold max-h-48 overflow-y-auto">
              <div className="font-bold text-[#7F1D1D] font-serif text-sm">Attached Fraud Review Evidence:</div>
              {evidenceBullets.map((b, idx) => (
                <div key={idx}>• {b}</div>
              ))}
            </div>
            {errorMsg && <p className="text-xs text-[#D9383A] font-bold mb-3">{errorMsg}</p>}
            <button
              onClick={handleEscalate}
              disabled={isEscalating}
              className="w-full py-3 bg-[#E11D48] hover:bg-[#BE123C] disabled:bg-slate-300 text-white rounded-full text-xs font-bold shadow-sm transition-all cursor-pointer flex items-center justify-center gap-2 font-sans"
            >
              {isEscalating ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Flagging as Suspicious...</span>
                </>
              ) : (
                <span>Suspicious 🚩(Requires Fraud Review)</span>
              )}
            </button>
          </div>
        ) : (
          <div className="text-center py-2">
            <div className="h-12 w-12 bg-[#FEE2E2] text-[#D9383A] rounded-full flex items-center justify-center mx-auto mb-3">
              <Check className="h-7 w-7 stroke-[2.2]" />
            </div>
            <h3 id="icl-escalate-modal-title" className="font-serif font-bold text-xl text-[#141414] mb-1">
              Escalated to SIU Division
            </h3>
            <p className="text-xs text-slate-600 mb-4 font-sans leading-relaxed">
              {claimData?.workflow_id
                ? `Claim ${claimData.workflow_id} has been sent to the SIU Fraud Team and locked for review.`
                : 'Evidence summary logged for SIU Fraud Team review.'}
            </p>
            <button
              onClick={handleClose}
              className="w-full py-3 bg-[#141414] hover:bg-black text-white rounded-full text-xs font-bold shadow-sm transition-all cursor-pointer font-sans"
            >
              Done & Return to Workbench
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
