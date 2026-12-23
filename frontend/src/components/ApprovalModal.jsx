import React, { useState, useEffect, useCallback } from 'react';
import { CheckCircle, X, Loader2, FileDown } from 'lucide-react';

export function ApprovalModal({
  isOpen,
  onClose,
  claimData,
  adjudicationData,
  selectedPresetId,
  apiBase,
  apiFetch,
  onSuccess
}) {
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [dispatchReceipt, setDispatchReceipt] = useState(null);
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);

  const handleClose = useCallback(() => {
    if (isSubmitting || isDownloadingPdf) return;
    setDispatchReceipt(null);
    setErrorMsg(null);
    onClose();
  }, [isSubmitting, isDownloadingPdf, onClose]);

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

  const billedAmount = claimData?.claimed_amount || 0;
  const netAdmissible = adjudicationData?.financial_summary?.net_admissible_amount ?? billedAmount;
  const totalDeductions = adjudicationData?.financial_summary?.total_deductions ?? 0;
  const hasDeductions = totalDeductions > 0;
  const fetcher = apiFetch || fetch;
  const isPreset = ['apollo_genuine', 'apollo_tampered', 'apollo_flattened'].includes(selectedPresetId);

  const handleDispatch = async () => {
    setIsSubmitting(true);
    setErrorMsg(null);
    try {
      const endpoint = isPreset
        ? `${apiBase}/claims/preset/${selectedPresetId}/dispatch-voucher`
        : `${apiBase}/claims/dispatch-custom-voucher`;

      const payload = isPreset
        ? {
            approved_amount: netAdmissible,
            patient_name: claimData?.patient_name,
            officer_stamp: 'IRDAI-ADJ-LEVEL-2',
          }
        : {
            workflow_id: claimData?.workflow_id,
            approved_amount: netAdmissible,
            claim_data: claimData,
            adjudication_data: adjudicationData,
          };

      const res = await fetcher(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Dispatch failed with HTTP ${res.status}`);
      }

      const receipt = await res.json();
      setDispatchReceipt(receipt);
      if (onSuccess && claimData?.workflow_id) {
        onSuccess({
          status: 'APPROVED',
          pipeline_decision: totalDeductions > 0 ? 'APPROVED_WITH_STATUTORY_CUTS' : 'AUTO_APPROVED_100_PERCENT',
          voucher_id: receipt.voucher_id,
        });
      }
    } catch (err) {
      setErrorMsg(err.message || 'Unable to dispatch voucher on server.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDownloadPdf = async () => {
    setIsDownloadingPdf(true);
    setErrorMsg(null);
    try {
      let response;
      if (isPreset) {
        response = await fetcher(`${apiBase}/claims/preset/${selectedPresetId}/settlement-letter`);
      } else {
        response = await fetcher(`${apiBase}/claims/generate-settlement-letter`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            workflow_id: claimData?.workflow_id,
            claim_data: claimData,
            adjudication_data: adjudicationData,
            voucher_id: dispatchReceipt?.voucher_id,
          }),
        });
      }

      if (!response.ok) {
        const errBody = await response.json().catch(() => ({}));
        throw new Error(errBody.detail || `Failed to download settlement letter (HTTP ${response.status})`);
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Settlement_Letter_${claimData?.policy_number || 'Claim'}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg('Failed to download PDF settlement letter: ' + err.message);
    } finally {
      setIsDownloadingPdf(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="icl-approval-modal-title"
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
          disabled={isSubmitting || isDownloadingPdf}
          aria-label="Close modal"
          className="absolute top-6 right-6 text-slate-400 hover:text-[#141414] transition-colors cursor-pointer disabled:opacity-40"
        >
          <X className="h-5 w-5" />
        </button>

        {!dispatchReceipt ? (
          <div>
            <div className="flex items-center gap-2.5 text-[#00875A] font-bold text-xl mb-2">
              <CheckCircle className="h-6 w-6" />
              <span id="icl-approval-modal-title" className="font-serif">Issue IRDAI Cashless Pre-Authorization</span>
            </div>
            <p className="text-xs text-slate-600 font-medium mb-4 leading-relaxed font-sans">
              Pre-authorization voucher computed in compliance with IRDAI 1-Hour SLA guidelines and statutory tariff rules.
            </p>
            
            {/* Official Voucher Summary Box */}
            <div className="bg-[#FAF8F4] p-4 rounded-2xl border border-[#EBE7DF] text-xs font-mono space-y-2 mb-5 text-[#141414]">
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">Claimant:</span>
                <span className="font-bold">{claimData?.patient_name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">Hospital:</span>
                <span className="font-bold truncate max-w-[260px]">{claimData?.hospital_name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">Stated Claimed Amount:</span>
                <span className="font-bold">₹{Number(billedAmount || 0).toLocaleString('en-IN')}.00</span>
              </div>

              {hasDeductions && (
                <div className="flex justify-between text-[#D9383A] pt-1 border-t border-[#EBE7DF]">
                  <span className="font-sans">Statutory Tariff Deductions:</span>
                  <span className="font-bold">-₹{Number(totalDeductions || 0).toLocaleString('en-IN')}.00</span>
                </div>
              )}

              <div className="flex justify-between text-[#00875A] pt-2 border-t border-[#EBE7DF] text-sm">
                <span className="font-serif font-bold">Net Admissible Amount:</span>
                <span className="font-serif font-bold text-base">₹{Number(netAdmissible || 0).toLocaleString('en-IN')}.00</span>
              </div>

              <div className="flex justify-between text-[11px] text-slate-500 pt-1 border-t border-[#EBE7DF]">
                <span className="font-sans">SLA Turnaround:</span>
                <span className="font-bold text-[#00875A] font-sans">
                  {claimData?.elapsed_minutes ? `${claimData.elapsed_minutes} Mins` : 'Within 1-Hour Mandate'}
                </span>
              </div>
            </div>

            {errorMsg && (
              <p className="text-xs text-[#D9383A] font-bold mb-3">{errorMsg}</p>
            )}

            <button
              onClick={handleDispatch}
              disabled={isSubmitting}
              className="w-full py-3 bg-[#00875A] hover:bg-[#00704A] disabled:bg-slate-300 text-white rounded-full text-xs font-bold shadow-sm transition-all cursor-pointer flex items-center justify-center gap-2 font-sans"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Transmitting to ABDM/HCX Gateway...</span>
                </>
              ) : (
                <span>Confirm & Dispatch Cashless Voucher</span>
              )}
            </button>
          </div>
        ) : (
          <div className="text-center py-2">
            <div className="h-12 w-12 bg-[#EBF7EE] text-[#00875A] rounded-full flex items-center justify-center mx-auto mb-3">
              <CheckCircle className="h-7 w-7 stroke-[2.2]" />
            </div>
            <h3 id="icl-approval-modal-title" className="font-serif font-bold text-xl text-[#141414] mb-1">
              Cashless Pre-Auth Dispatched
            </h3>
            <p className="text-xs text-slate-600 mb-4 font-sans leading-relaxed">
              Voucher successfully transmitted to hospital desk via ABDM / Health Claims Exchange network.
            </p>

            <div className="bg-[#FAF8F4] border border-[#EBE7DF] rounded-2xl p-4 text-xs font-mono text-left space-y-2 mb-5 text-[#141414]">
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">Voucher ID:</span>
                <span className="font-bold text-[#00875A]">{dispatchReceipt.voucher_id}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">Authorized Amount:</span>
                <span className="font-bold font-serif text-sm">₹{Number(netAdmissible || 0).toLocaleString('en-IN')}.00</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">Dispatched At:</span>
                <span className="font-bold">{dispatchReceipt.dispatched_at}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500 font-sans">Gateway Network:</span>
                <span className="font-bold">{dispatchReceipt.network_gateway}</span>
              </div>
            </div>

            {errorMsg && (
              <p className="text-xs text-[#D9383A] font-bold mb-3 text-left">{errorMsg}</p>
            )}

            <div className="flex flex-col gap-2.5">
              <button
                onClick={handleDownloadPdf}
                disabled={isDownloadingPdf}
                className="w-full py-3 bg-[#4F50FF] hover:bg-[#3D3EE6] disabled:bg-slate-300 text-white rounded-full text-xs font-bold shadow-sm transition-all cursor-pointer font-sans flex items-center justify-center gap-2"
              >
                {isDownloadingPdf ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>Generating Official Settlement PDF...</span>
                  </>
                ) : (
                  <>
                    <FileDown className="h-4 w-4" />
                    <span>Download Settlement Letter (PDF)</span>
                  </>
                )}
              </button>

              <button
                onClick={handleClose}
                className="w-full py-2.5 bg-white hover:bg-[#FAF8F4] text-[#141414] border border-[#DCD6C9] rounded-full text-xs font-bold shadow-sm transition-all cursor-pointer font-sans"
              >
                Done & Return to Workbench
              </button>
            </div>
          </div>
        )}

      </div>
    </div>
  );
}
