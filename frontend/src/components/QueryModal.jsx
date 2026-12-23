import React, { useState, useEffect, useCallback } from 'react';
import { HelpCircle, X, Check, Loader2, Plus } from 'lucide-react';

const QUICK_REASONS = [
  {
    label: 'Missing Lab Report',
    text: 'Please share the lab / diagnostic report confirming the diagnosis so we can finish reviewing this claim.',
    docs: ['Lab / Diagnostic Report'],
  },
  {
    label: 'Unclear Room / Tariff',
    text: 'Please share a clear itemized break-up of room rent and tariff charges for each day of admission.',
    docs: ['Original Itemized Hospital Bill'],
  },
  {
    label: 'Missing Implant Sticker',
    text: 'Please upload the surgical implant barcode sticker and supplier invoice copy to verify the billed amount.',
    docs: ['Implant Barcode Sticker / Invoice'],
  },
  {
    label: 'Discharge Summary Needed',
    text: 'Please attach the signed discharge summary along with the treating doctor’s indoor notes.',
    docs: ['Signed Discharge Summary', 'Doctor / OT Notes'],
  },
  {
    label: 'Identity Proof Clarification',
    text: 'Please verify the patient name and attach a clear copy of the signed insurance form and patient ID.',
    docs: ['Patient ID / Signed Claim Form'],
  },
];

const CHECKLIST_GROUPS = [
  {
    title: 'Medical Records',
    items: ['Lab / Diagnostic Report', 'Signed Discharge Summary', 'Doctor / OT Notes'],
  },
  {
    title: 'Billing Proof',
    items: ['Original Itemized Hospital Bill', 'Implant Barcode Sticker / Invoice'],
  },
  {
    title: 'ID & Legal',
    items: ['Patient ID / Signed Claim Form', 'Police FIR / MLC Copy'],
  },
];

export function QueryModal({
  isOpen,
  onClose,
  forensicResult,
  claimData,
  apiBase,
  apiFetch,
  onSuccess,
}) {
  const [isSending, setIsSending] = useState(false);
  const [querySent, setQuerySent] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);
  const [noteText, setNoteText] = useState('');
  const [checklist, setChecklist] = useState([]);
  const [customItem, setCustomItem] = useState('');

  const isUpdate = String(claimData?.status || '').toUpperCase() === 'QUERIED';

  useEffect(() => {
    if (!isOpen) return;
    setQuerySent(false);
    setErrorMsg(null);
    setCustomItem('');

    if (isUpdate && claimData?.query_note) {
      setNoteText(claimData.query_note);
      setChecklist(Array.isArray(claimData.query_checklist) ? claimData.query_checklist : []);
    } else if (forensicResult?.flagged_reasons?.length > 0 && claimData?.status === 'ESCALATED') {
      setNoteText(
        `Please share the original hospital-issued bill copy to clarify these flags:\n- ${forensicResult.flagged_reasons.join('\n- ')}`
      );
      setChecklist(['Original Itemized Hospital Bill']);
    } else {
      setNoteText('');
      setChecklist([]);
    }
  }, [isOpen, isUpdate, claimData?.workflow_id, claimData?.query_note, forensicResult]);

  const handleClose = useCallback(() => {
    if (isSending) return;
    setQuerySent(false);
    setErrorMsg(null);
    onClose();
  }, [isSending, onClose]);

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

  const toggleCheck = (item) => {
    setChecklist((prev) => (prev.includes(item) ? prev.filter((i) => i !== item) : [...prev, item]));
  };

  const applyQuickReason = (reason) => {
    setNoteText((prev) => (prev.trim() ? `${prev.trim()}\n${reason.text}` : reason.text));
    setChecklist((prev) => {
      const next = [...prev];
      reason.docs.forEach((d) => {
        if (!next.includes(d)) next.push(d);
      });
      return next;
    });
    setErrorMsg(null);
  };

  const handleAddCustomItem = () => {
    const cleaned = customItem.trim();
    if (!cleaned) return;
    if (!checklist.includes(cleaned)) {
      setChecklist((prev) => [...prev, cleaned]);
    }
    setCustomItem('');
  };

  const extraSelectedItems = checklist.filter(
    (item) => !CHECKLIST_GROUPS.some((g) => g.items.includes(item))
  );

  const handleSend = async () => {
    if (!noteText.trim()) {
      setErrorMsg('Please write a short note or pick a quick reason above.');
      return;
    }
    const wfId = claimData?.workflow_id;
    if (!wfId) {
      setErrorMsg('Please open a live queued claim to send a query to the hospital.');
      return;
    }
    setIsSending(true);
    setErrorMsg(null);
    try {
      const fetcher = apiFetch || fetch;
      const res = await fetcher(`${apiBase}/hcx/claims/${encodeURIComponent(wfId)}/transition`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          action: 'QUERY',
          notes: noteText.trim(),
          checklist,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Failed with HTTP ${res.status}`);
      }
      const data = await res.json();
      if (onSuccess && data.claim) onSuccess(data.claim);
      setQuerySent(true);
    } catch (err) {
      setErrorMsg(err.message || 'Unable to send query right now.');
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="icl-query-modal-title"
      className="fixed inset-0 bg-black/45 backdrop-blur-sm z-50 flex items-center justify-center p-4 font-sans"
      onClick={handleClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="bg-white border border-[#EAE7DD] rounded-3xl max-w-xl w-full p-6 sm:p-7 shadow-2xl relative max-h-[90vh] overflow-y-auto"
      >
        <button
          type="button"
          onClick={handleClose}
          disabled={isSending}
          aria-label="Close popup"
          className="absolute top-5 right-5 h-8 w-8 rounded-full flex items-center justify-center text-slate-400 hover:text-[#18181D] hover:bg-[#F7F5EB] transition-colors cursor-pointer disabled:opacity-40"
        >
          <X className="h-4 w-4" />
        </button>

        {!querySent ? (
          <div className="space-y-4">
            {/* Header */}
            <div className="pr-8">
              <div className="flex items-center gap-2 text-[#B45309] mb-1">
                <span className="h-8 w-8 rounded-full bg-[#FFF8E6] border border-[#F3D798] flex items-center justify-center shrink-0">
                  <HelpCircle className="h-4 w-4" />
                </span>
                <h2 id="icl-query-modal-title" className="font-serif font-bold text-xl text-[#18181D]">
                  {isUpdate ? 'Update Query Sent to Hospital' : 'Ask Hospital for Clarification'}
                </h2>
              </div>
              <p className="text-xs text-slate-500 leading-relaxed pl-10">
                {claimData?.hospital_name
                  ? `This will go straight to ${claimData.hospital_name}’s Query Inbox${claimData?.workflow_id ? ` for ${claimData.workflow_id}` : ''}.`
                  : 'Pick a reason or write a clear message asking for the missing proof.'}
              </p>
            </div>

            {/* Quick-Pick Reason Chips */}
            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2">
                Quick Reasons
              </div>
              <div className="flex flex-wrap gap-1.5">
                {QUICK_REASONS.map((reason) => (
                  <button
                    key={reason.label}
                    type="button"
                    onClick={() => applyQuickReason(reason)}
                    className="px-3 py-1.5 rounded-full bg-[#F7F5EB] hover:bg-[#FFF8E6] hover:text-[#92400E] hover:border-[#F3D798] border border-[#EAE7DD] text-[11px] font-semibold text-[#18181D] transition-colors cursor-pointer"
                  >
                    + {reason.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Clean Message Box */}
            <div>
              <label
                htmlFor="icl-query-note"
                className="text-[11px] font-bold uppercase tracking-wider text-slate-400 block mb-1.5"
              >
                Message to Hospital Billing Desk
              </label>
              <textarea
                id="icl-query-note"
                rows={4}
                value={noteText}
                onChange={(e) => {
                  setNoteText(e.target.value);
                  if (errorMsg) setErrorMsg(null);
                }}
                placeholder="Write clearly what the hospital needs to check or upload..."
                className="w-full bg-[#FAFAF7] border border-[#DCD8CD] focus:border-[#4F50FF] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#4F50FF]/15 rounded-2xl p-3.5 text-sm text-[#18181D] placeholder:text-slate-400 resize-none leading-relaxed transition-all"
              />
            </div>

            {/* Grouped Documents Checklist */}
            <div className="bg-[#FAFAF7] border border-[#EAE7DD] rounded-2xl p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                  Documents Needed from Hospital
                </span>
                {checklist.length > 0 && (
                  <span className="px-2 py-0.5 rounded-full bg-[#FFF8E6] text-[#92400E] text-[10px] font-bold border border-[#F3D798]">
                    {checklist.length} selected
                  </span>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {CHECKLIST_GROUPS.map((group) => (
                  <div key={group.title} className="space-y-1.5">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                      {group.title}
                    </div>
                    {group.items.map((opt) => {
                      const active = checklist.includes(opt);
                      return (
                        <label
                          key={opt}
                          className={`flex items-start gap-2 text-xs px-2.5 py-2 rounded-xl border cursor-pointer transition-colors ${
                            active
                              ? 'bg-[#FFF8E6] border-[#F3D798] text-[#78350F] font-semibold'
                              : 'bg-white border-[#EAE7DD] text-[#3F3F46] hover:border-[#DCD8CD]'
                          }`}
                        >
                          <input
                            type="checkbox"
                            checked={active}
                            onChange={() => toggleCheck(opt)}
                            className="mt-0.5 accent-[#B45309]"
                          />
                          <span className="leading-snug">{opt}</span>
                        </label>
                      );
                    })}
                  </div>
                ))}
              </div>

              {/* Extra / Custom Selected Chips */}
              {extraSelectedItems.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {extraSelectedItems.map((item) => (
                    <button
                      key={item}
                      type="button"
                      onClick={() => toggleCheck(item)}
                      className="px-2.5 py-1 rounded-full bg-[#FFF8E6] border border-[#F3D798] text-[#78350F] text-[11px] font-semibold flex items-center gap-1 cursor-pointer"
                    >
                      <span>{item}</span>
                      <X className="h-3 w-3" />
                    </button>
                  ))}
                </div>
              )}

              {/* Add Custom Document Input */}
              <div className="flex gap-2 pt-1">
                <input
                  id="icl-query-custom-doc"
                  type="text"
                  aria-label="Add another document name"
                  value={customItem}
                  onChange={(e) => setCustomItem(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      handleAddCustomItem();
                    }
                  }}
                  placeholder="Need another document? Type name..."
                  className="flex-1 px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white text-xs text-[#18181D] focus:border-[#4F50FF] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={handleAddCustomItem}
                  className="px-3 py-2 rounded-xl bg-white hover:bg-[#F7F5EB] border border-[#DCD8CD] text-xs font-bold text-[#18181D] flex items-center gap-1 cursor-pointer shrink-0"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Add Item</span>
                </button>
              </div>
            </div>

            {errorMsg && (
              <div className="bg-[#FFF2F1] border border-[#FACAC4] text-[#991B1B] text-xs font-semibold px-3.5 py-2.5 rounded-xl">
                {errorMsg}
              </div>
            )}

            <div className="flex items-center justify-end gap-2.5 pt-1">
              <button
                type="button"
                onClick={handleClose}
                className="px-5 py-2.5 rounded-full border border-[#DCD8CD] hover:bg-[#F7F5EB] text-xs font-bold text-slate-700 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSend}
                disabled={isSending}
                className="px-6 py-2.5 bg-[#B45309] hover:bg-[#92400E] disabled:bg-slate-300 text-white rounded-full text-xs font-bold shadow-sm transition-all cursor-pointer flex items-center justify-center gap-2"
              >
                {isSending ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>Sending...</span>
                  </>
                ) : (
                  <span>{isUpdate ? 'Update Query' : 'Send Query to Hospital'}</span>
                )}
              </button>
            </div>
          </div>
        ) : (
          <div className="text-center py-4 space-y-2">
            <div className="h-12 w-12 bg-[#FFF8E6] text-[#B45309] border border-[#F3D798] rounded-full flex items-center justify-center mx-auto mb-2">
              <Check className="h-6 w-6 stroke-[2.5]" />
            </div>
            <h3 id="icl-query-modal-title" className="font-serif font-bold text-xl text-[#18181D]">
              {isUpdate ? 'Query Updated' : 'Query Sent to Hospital'}
            </h3>
            <p className="text-xs text-slate-600 max-w-sm mx-auto leading-relaxed">
              {claimData?.workflow_id
                ? `Claim ${claimData.workflow_id} is now marked as Enquired Hospital. Approval is paused until the hospital replies.`
                : 'Your query is ready for the hospital desk.'}
            </p>
            <div className="pt-3">
              <button
                type="button"
                onClick={handleClose}
                className="px-8 py-2.5 bg-[#18181D] hover:bg-black text-white rounded-full text-xs font-bold shadow-sm transition-all cursor-pointer"
              >
                Back to Claim
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
