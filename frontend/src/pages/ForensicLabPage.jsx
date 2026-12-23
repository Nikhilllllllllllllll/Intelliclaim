import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity, Shield, AlertTriangle, CheckCircle, Download, Upload,
  ZoomIn, ZoomOut, RotateCcw, ArrowLeft, FileCheck, Layers, ShieldX, ShieldCheck, AlertOctagon
} from 'lucide-react';
import { PortalShell } from '../components/layout/PortalShell';
import { JargonTooltip } from '../components/common/JargonTooltip';
import { EscalateModal } from '../components/EscalateModal';
import { useAuth, API_BASE } from '../context/AuthContext';

export function ForensicLabPage() {
  const {
    activeRole,
    roleId,
    selectedPresetId,
    claimData,
    forensicResult,
    adjudicationData,
    validationData,
    claimLoading,
    apiFetch,
    loadPresetClaim,
    loadQueueClaim,
    uploadCustomDocument,
    refreshActiveWorkflowState
  } = useAuth();

  const [layer, setLayer] = useState('ela'); // 'annotated' | 'ela' | 'noise'
  const [syncZoom, setSyncZoom] = useState(1.0);
  const [billZoom, setBillZoom] = useState(1.0);
  const [selectedPageNum, setSelectedPageNum] = useState(1);
  const [flaggedCases, setFlaggedCases] = useState([]);
  const [siuNotes, setSiuNotes] = useState('');
  const [verdictBusy, setVerdictBusy] = useState(false);
  const [verdictMsg, setVerdictMsg] = useState(null);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [showOfficerEscalate, setShowOfficerEscalate] = useState(false);

  const [confirmAction, setConfirmAction] = useState(null);

  const loadFlaggedCases = useCallback(
    async (signal) => {
      try {
        const res = await apiFetch(`${API_BASE}/hcx/claims/inbox?filter_status=ESCALATED`, signal ? { signal } : {});
        if (!res.ok) return null;
        const d = await res.json();
        return d?.claims || [];
      } catch (err) {
        if (err?.name === 'AbortError') return null;
        return null;
      }
    },
    [apiFetch]
  );

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    loadFlaggedCases(controller.signal).then((list) => {
      if (active && Array.isArray(list)) setFlaggedCases(list);
    });
    return () => {
      active = false;
      controller.abort();
    };
  }, [loadFlaggedCases]);

  useEffect(() => {
    if (!confirmAction) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e) => {
      if (e.key === 'Escape' && !verdictBusy) setConfirmAction(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = prevOverflow;
    };
  }, [confirmAction, verdictBusy]);

  const multiPages = forensicResult?.multi_page_dossier || [];
  const hasMultiPage = multiPages.length > 1;
  const isOfficer = roleId === 'officer';
  const isSeededMatchedBill = Boolean(claimData?.workflow_id && String(claimData.workflow_id).startsWith('HCX-CLAIM-2026-'));

  const originalSrc = (() => {
    if (isSeededMatchedBill) {
      return `${API_BASE}/hcx/claims/${encodeURIComponent(claimData.workflow_id)}/bill-doc`;
    }
    if (hasMultiPage) {
      const pg = multiPages.find((p) => p.page_number === selectedPageNum);
      if (pg?.annotated_thumbnail) return pg.annotated_thumbnail;
    }
    return forensicResult?.visual_evidence?.annotated_image;
  })();

  const forensicSrc = (() => {
    if (!forensicResult?.visual_evidence) return null;
    if (layer === 'ela') return forensicResult.visual_evidence.ela_heatmap;
    if (layer === 'noise') return forensicResult.visual_evidence.noise_heatmap;
    return originalSrc;
  })();

  const handleLabUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setSelectedPageNum(1);
    setVerdictMsg(null);
    const res = await uploadCustomDocument(file, false);
    if (res && !res.ok && !res.stale) {
      setVerdictMsg({ type: 'error', text: res.error || 'Could not analyze uploaded document.' });
    }
    e.target.value = '';
  };

  const handleCaseSelect = async (val) => {
    setSelectedPageNum(1);
    setVerdictMsg(null);
    const res = ['apollo_genuine', 'apollo_tampered', 'apollo_flattened'].includes(val)
      ? await loadPresetClaim(val)
      : await loadQueueClaim(val);
    if (res && !res.ok && !res.stale) {
      setVerdictMsg({ type: 'error', text: res.error || 'Unable to load selected case.' });
    }
  };

  const handleExportDossierPdf = async () => {
    setDownloadingPdf(true);
    setVerdictMsg(null);
    try {
      const res = await apiFetch(`${API_BASE}/forensics/ombudsman-dossier`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          workflow_id: claimData?.workflow_id,
          claim_data: claimData || {},
          forensic_result: {
            overall_fraud_risk: forensicResult?.overall_fraud_risk,
            composite_confidence: forensicResult?.composite_confidence,
            flagged_reasons: forensicResult?.flagged_reasons || [],
            ela_metrics: forensicResult?.ela_metrics || {},
            noise_metrics: forensicResult?.noise_metrics || {},
            metadata_metrics: forensicResult?.metadata_metrics || {},
          },
          validation_data: validationData || {},
          adjudication_data: adjudicationData || {},
        }),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Export failed (HTTP ${res.status})`);
      }
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Fraud_Report_${claimData?.policy_number || selectedPresetId || 'Claim'}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setVerdictMsg({ type: 'error', text: err.message });
    } finally {
      setDownloadingPdf(false);
    }
  };

  const requestSiuDisposition = (action) => {
    if (!claimData?.workflow_id) {
      setVerdictMsg({ type: 'error', text: 'Select a live queued DB workflow from the dropdown to record a formal SIU disposition.' });
      return;
    }
    setConfirmAction(action);
  };

  const handleSiuDisposition = async (action) => {
    setConfirmAction(null);
    const wfId = claimData?.workflow_id;
    if (!wfId) {
      setVerdictMsg({ type: 'error', text: 'Select a live queued DB workflow from the dropdown to record a formal SIU disposition.' });
      return;
    }
    setVerdictBusy(true);
    setVerdictMsg(null);
    try {
      const defaultNote =
        action === 'CONFIRM_FRAUD'
          ? 'Confirmed forgery / statutory fraud evidence across forensic & registry audit.'
          : 'False positive cleared after SIU spectral & EXIF inspection; returned for officer adjudication.';
      const res = await apiFetch(`${API_BASE}/hcx/claims/${encodeURIComponent(wfId)}/transition`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action,
          notes: siuNotes.trim() || defaultNote,
        }),
      });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(d.detail || `Failed (HTTP ${res.status})`);
      refreshActiveWorkflowState(d.claim);
      setSiuNotes('');
      const refreshedList = await loadFlaggedCases();
      if (Array.isArray(refreshedList)) setFlaggedCases(refreshedList);
      setVerdictMsg({
        type: 'success',
        text:
          action === 'CONFIRM_FRAUD'
            ? `Case ${wfId} permanently REJECTED as confirmed fraud.`
            : `Case ${wfId} cleared and returned to Claims Officer queue.`,
      });
    } catch (err) {
      setVerdictMsg({ type: 'error', text: err.message });
    } finally {
      setVerdictBusy(false);
    }
  };

  if (isOfficer) {
    const risk = forensicResult?.overall_fraud_risk || 'NOT_RUN';
    const claimStatusUpper = String(claimData?.status || '').toUpperCase();
    const isSiuCleared = String(claimData?.pipeline_decision || '').includes('SIU_CLEARED');
    const isAlreadyEscalated = claimStatusUpper === 'ESCALATED';
    const isApprovedClaim = claimStatusUpper === 'APPROVED';
    const isRejectedClaim = claimStatusUpper === 'REJECTED';
    const isLockedOrFinal = isAlreadyEscalated || isApprovedClaim || isRejectedClaim;
    const isClean = isSiuCleared || risk === 'AUTHENTIC_CLEAN';
    const isNotRun = !isSiuCleared && risk === 'NOT_RUN';
    const isFlagged = !isClean && !isNotRun;
    const rawConf = forensicResult?.composite_confidence;
    const confidencePct = Number.isFinite(rawConf)
      ? Math.round(rawConf * 100)
      : isFlagged
        ? 85
        : isClean
          ? 12
          : 0;
    const issues = Array.isArray(forensicResult?.flagged_reasons) ? forensicResult.flagged_reasons : [];
    const doctorIssue = validationData?.nmc_doctor_validation && !validationData.nmc_doctor_validation.is_active
      ? validationData.nmc_doctor_validation.advisory
      : null;
    const hospitalIssue = validationData?.rohini_hospital_validation && !validationData.rohini_hospital_validation.is_network_hospital
      ? validationData.rohini_hospital_validation.advisory
      : null;
    const combinedIssues = [
      ...issues,
      ...(doctorIssue ? [doctorIssue] : []),
      ...(hospitalIssue ? [hospitalIssue] : []),
    ];

    const whereDetected = claimData?.workflow_id
      ? `${claimData.patient_name || 'Patient'} • ${claimData.hospital_name || 'Hospital'} (${claimData.workflow_id})`
      : 'Currently opened claim document';

    const whySendText = isSiuCleared
      ? 'This bill was already reviewed and cleared by the SIU Fraud Team. You may finish reviewing and approve it from the Claim Review Screen.'
      : isAlreadyEscalated
        ? 'This claim is already locked and sent to the SIU Fraud Team for full forensic inspection. Do not approve payout until SIU finishes.'
        : isFlagged
          ? 'The document check spotted strong signs that parts of this bill may have been edited or altered. As a Claims Officer, do not approve this payout — send it to the SIU Fraud Team so investigators can run the full forensic check.'
          : combinedIssues.length > 0
            ? 'One or more doctor/hospital verification warnings were raised. Send this claim to the SIU Fraud Team if the papers cannot be clarified by the hospital.'
            : isNotRun
              ? 'An automated bill tamper scan has not been run on this claim yet. Review the bill manually or escalate to SIU if anything looks edited.'
              : 'No editing or tampering was found on this bill. You do not need to send it to SIU unless you notice another mismatch during review.';

    return (
      <PortalShell>
        <div className="max-w-3xl mx-auto w-full px-5 md:px-8 py-8 flex-1 space-y-5 font-sans">
          <div className="flex items-center justify-between gap-3">
            <Link
              to="/workspace"
              className="px-3.5 py-2 rounded-full bg-white hover:bg-[#EAE7DD] border border-[#EAE7DD] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Back to Claim</span>
            </Link>
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Fraud Alert Summary
            </span>
          </div>

          <div className="bg-white rounded-3xl border border-[#EAE7DD] p-6 sm:p-8 space-y-6 shadow-sm">
            {/* Status Header */}
            <div className="space-y-1.5">
              <div className="text-xs font-semibold text-slate-500">{whereDetected}</div>
              <h1 className="font-serif text-2xl sm:text-3xl text-[#18181D]">
                {isSiuCleared
                  ? 'Cleared by SIU Fraud Team'
                  : isFlagged
                    ? 'Possible Bill Tampering Found'
                    : isNotRun
                      ? 'Bill Check Not Run Yet'
                      : 'No Signs of Editing Found'}
              </h1>
            </div>

            {/* Fraud Confidence Score */}
            <div
              className={`rounded-2xl p-5 border space-y-2.5 ${
                isFlagged
                  ? 'bg-[#FFF5F4] border-[#FACAC4]'
                  : isClean
                    ? 'bg-[#F0FDF4] border-[#BDE8C6]'
                    : 'bg-[#FAFAF7] border-[#EAE7DD]'
              }`}
            >
              <div className="flex items-baseline justify-between gap-3">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Fraud Confidence Score
                </span>
                <span
                  className={`font-serif font-bold text-3xl ${
                    isFlagged ? 'text-[#D9383A]' : isClean ? 'text-[#00875A]' : 'text-[#18181D]'
                  }`}
                >
                  {isNotRun ? '—' : `${confidencePct}%`}
                </span>
              </div>
              {!isNotRun && (
                <div className="h-2.5 w-full rounded-full bg-white/80 overflow-hidden border border-black/5">
                  <div
                    className={`h-full rounded-full transition-all ${
                      isFlagged ? 'bg-[#D9383A]' : 'bg-[#00875A]'
                    }`}
                    style={{ width: `${Math.min(100, Math.max(4, confidencePct))}%` }}
                  />
                </div>
              )}
              <p className="text-[11px] text-slate-600 leading-relaxed">
                {isFlagged
                  ? 'Higher score means stronger chance this bill was edited. Detailed heatmap inspection is restricted to SIU Investigators.'
                  : isClean
                    ? 'Low score means the bill looks consistent and unedited.'
                    : 'No automated score available for this claim yet.'}
              </p>
            </div>

            {/* What Issue Was Detected & Where */}
            <div className="space-y-2.5">
              <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
                What Was Detected & Where
              </div>
              {combinedIssues.length > 0 ? (
                <ul className="space-y-2 text-xs">
                  {combinedIssues.map((msg, idx) => (
                    <li
                      key={idx}
                      className="bg-[#FFF4F2] border border-[#FACAC4] text-[#991B1B] p-3.5 rounded-xl flex items-start gap-2.5 leading-relaxed font-medium"
                    >
                      <AlertTriangle className="h-4 w-4 text-[#D9383A] shrink-0 mt-0.5" />
                      <span>{msg}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="bg-[#F0FDF4] border border-[#BDE8C6] text-[#00875A] p-3.5 rounded-xl text-xs flex items-center gap-2 font-semibold">
                  <CheckCircle className="h-4 w-4 shrink-0" />
                  <span>No edited numbers, software tags, or suspicious patches detected on this bill.</span>
                </div>
              )}
            </div>

            {/* Why It Should Be Sent to SIU */}
            <div className="bg-[#F7F5EB] border border-[#EAE7DD] rounded-2xl p-4 space-y-1">
              <div className="text-[11px] font-bold uppercase tracking-wider text-[#18181D]">
                Why This Matters / Recommended Step
              </div>
              <p className="text-xs text-[#3F3F46] leading-relaxed">{whySendText}</p>
            </div>

            {/* SIU-only notice + Escalate action (hidden/locked when already ESCALATED, APPROVED, or REJECTED) */}
            <div className="pt-2 border-t border-[#F0EDE5] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <span className="text-[11px] text-slate-500">
                Full forensic heatmap lab is available only to <strong>SIU Investigators</strong>.
              </span>
              {isLockedOrFinal ? (
                <span
                  className={`px-4 py-2 rounded-full text-xs font-bold border inline-flex items-center justify-center gap-1.5 shrink-0 ${
                    isApprovedClaim
                      ? 'bg-[#EBF7EE] text-[#00875A] border-[#BDE8C6]'
                      : 'bg-[#FFF2F1] text-[#991B1B] border-[#FACAC4]'
                  }`}
                >
                  <AlertOctagon className="h-3.5 w-3.5" />
                  <span>
                    {isAlreadyEscalated
                      ? 'Held by SIU — Locked'
                      : isApprovedClaim
                        ? 'Approved — Closed'
                        : 'Rejected by SIU — Closed'}
                  </span>
                </span>
              ) : (
                <button
                  type="button"
                  onClick={() => setShowOfficerEscalate(true)}
                  className="px-5 py-2.5 rounded-full bg-[#D9383A] hover:bg-[#B91C1C] text-white text-xs font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer shrink-0"
                >
                  <AlertOctagon className="h-4 w-4" />
                  <span>Escalate to SIU</span>
                </button>
              )}
            </div>
          </div>
        </div>

        <EscalateModal
          isOpen={showOfficerEscalate}
          onClose={() => setShowOfficerEscalate(false)}
          adjudicationData={adjudicationData}
          forensicResult={forensicResult}
          validationData={validationData}
          claimData={claimData}
          apiBase={API_BASE}
          apiFetch={apiFetch}
          onSuccess={refreshActiveWorkflowState}
        />
      </PortalShell>
    );
  }

  return (
    <PortalShell>
      <div className="max-w-[1600px] mx-auto w-full px-5 md:px-10 py-6 space-y-5 flex-1">
        {/* Back button positioned outside & above the Bill Forensic Check header */}
        <div>
          <Link
            to={isOfficer ? '/workspace' : '/queue'}
            className="px-4 py-2 rounded-full bg-white hover:bg-[#EAE7DD] border border-[#EAE7DD] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 shadow-sm whitespace-nowrap"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>{roleId === 'siu' ? 'Claims Queue' : isOfficer ? 'Back to Claim' : 'Queue'}</span>
          </Link>
        </div>

        {/* Top Lab Control Header */}
        <div className="bg-white rounded-3xl border border-[#EAE7DD] p-5 flex flex-col xl:flex-row xl:items-center justify-between gap-4">
          <div>
            <span className="text-[10px] font-bold uppercase tracking-wider" style={{ color: activeRole.theme.accent }}>
              {claimData?.workflow_id ? `${claimData.workflow_id} • ${claimData.patient_name || ''}` : 'BILL TAMPER CHECK'}
            </span>
            <h1 className="font-serif text-2xl sm:text-3xl text-[#18181D]">
              Bill Forensic Check
            </h1>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {/* Case Selector & Upload: SIU Investigators only */}
            {roleId === 'siu' && (
              <>
                <select
                  aria-label="Select case to inspect"
                  value={selectedPresetId}
                  onChange={(e) => {
                    if (e.target.value) handleCaseSelect(e.target.value);
                  }}
                  className="px-3.5 py-2 rounded-full bg-[#F7F5EB] border border-[#DCD8CD] text-xs font-bold text-[#18181D] cursor-pointer max-w-[260px]"
                >
                  <option value="">Select a case to inspect…</option>
                  {flaggedCases.length > 0 && (
                    <optgroup label="Live Escalated Queue">
                      {flaggedCases.map((fc) => (
                        <option key={fc.workflow_id} value={fc.workflow_id}>
                          {fc.workflow_id} • {fc.patient_name}
                        </option>
                      ))}
                    </optgroup>
                  )}
                  <optgroup label="Forensic Reference Baselines">
                    <option value="apollo_tampered">Photoshop Spliced Baseline</option>
                    <option value="apollo_flattened">WhatsApp Q=68 Flattened Shield</option>
                    <option value="apollo_genuine">Clean Authentic Baseline</option>
                  </optgroup>
                </select>

                <label className="px-4 py-2 rounded-full border border-[#DCD8CD] hover:bg-[#F7F5EB] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 cursor-pointer">
                  <Upload className="h-3.5 w-3.5" style={{ color: activeRole.theme.accent }} />
                  <span>Inspect Upload</span>
                  <input type="file" accept=".jpg,.jpeg,.png,.pdf,.webp,.bmp,.tiff" onChange={handleLabUpload} className="hidden" />
                </label>
              </>
            )}

            {/* Synchronized Zoom (zooms both bills together) */}
            <div className="flex items-center gap-1 bg-[#F7F5EB] p-1 rounded-full border border-[#EAE7DD]">
              <button
                onClick={() => {
                  const next = Math.max(0.6, Math.round((syncZoom - 0.15) * 100) / 100);
                  setSyncZoom(next);
                  setBillZoom(next);
                }}
                className="p-1.5 rounded-full hover:bg-white cursor-pointer"
                title="Zoom Out Both"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <span className="font-mono text-xs font-bold w-11 text-center">{Math.round(syncZoom * 100)}%</span>
              <button
                onClick={() => {
                  const next = Math.min(2.4, Math.round((syncZoom + 0.15) * 100) / 100);
                  setSyncZoom(next);
                  setBillZoom(next);
                }}
                className="p-1.5 rounded-full hover:bg-white cursor-pointer"
                title="Zoom In Both"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
              <button
                onClick={() => {
                  setSyncZoom(1.0);
                  setBillZoom(1.0);
                }}
                className="p-1.5 rounded-full hover:bg-white cursor-pointer"
                title="Reset Zoom"
              >
                <RotateCcw className="h-3 w-3" />
              </button>
            </div>

            <button
              onClick={handleExportDossierPdf}
              disabled={downloadingPdf || !forensicResult}
              className="px-4 py-2 rounded-full bg-[#18181D] hover:bg-black text-white text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              <span>{downloadingPdf ? 'Creating PDF...' : 'Fraud Report PDF'}</span>
            </button>
          </div>
        </div>

        {/* Multi-Page PDF Filmstrip Switcher */}
        {hasMultiPage && (
          <div className="bg-white rounded-2xl border border-[#EAE7DD] px-5 py-3 flex items-center gap-2 overflow-x-auto">
            <Layers className="h-4 w-4 text-[#C98200] shrink-0" />
            <span className="text-[11px] font-bold uppercase text-slate-500">Multi-Page Packet:</span>
            {multiPages.map((pg) => (
              <button
                key={pg.page_number}
                onClick={() => setSelectedPageNum(pg.page_number)}
                className={`px-3 py-1.5 rounded-full text-xs font-bold cursor-pointer ${
                  selectedPageNum === pg.page_number
                    ? 'bg-[#18181D] text-white'
                    : 'bg-[#F7F5EB] text-[#18181D] border border-[#EAE7DD]'
                }`}
              >
                P.{pg.page_number} ({pg.section_type.replace('_', ' ')})
              </button>
            ))}
          </div>
        )}

        {/* Synchronized Side-by-Side Comparison Canvas */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-white rounded-3xl border border-[#EAE7DD] overflow-hidden flex flex-col h-[500px]">
            <div className="px-5 py-2.5 border-b border-[#EAE7DD] flex items-center justify-between gap-2">
              <span className="font-serif font-bold text-sm text-[#18181D]">
                1. Submitted Bill {hasMultiPage ? `(Page ${selectedPageNum})` : ''}
              </span>
              <div className="flex items-center gap-1 bg-[#F7F5EB] p-1 rounded-full border border-[#EAE7DD]">
                <button
                  type="button"
                  onClick={() => setBillZoom((z) => Math.max(0.6, Math.round((z - 0.15) * 100) / 100))}
                  className="p-1 rounded-full hover:bg-white cursor-pointer"
                  title="Zoom Out Bill"
                >
                  <ZoomOut className="h-3.5 w-3.5" />
                </button>
                <span className="font-mono text-[11px] font-bold w-10 text-center">
                  {Math.round(billZoom * 100)}%
                </span>
                <button
                  type="button"
                  onClick={() => setBillZoom((z) => Math.min(2.4, Math.round((z + 0.15) * 100) / 100))}
                  className="p-1 rounded-full hover:bg-white cursor-pointer"
                  title="Zoom In Bill"
                >
                  <ZoomIn className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => setBillZoom(1.0)}
                  className="p-1 rounded-full hover:bg-white cursor-pointer"
                  title="Reset Bill Zoom"
                >
                  <RotateCcw className="h-3 w-3" />
                </button>
              </div>
            </div>
            <div className="flex-1 overflow-auto p-5 bg-[#F2EFE8]">
              {claimLoading ? (
                <div className="h-full flex items-center justify-center">
                  <span className="text-xs font-bold text-slate-600">Loading bill...</span>
                </div>
              ) : originalSrc ? (
                <div
                  className="mx-auto bg-white rounded-lg shadow transition-[width] duration-150"
                  style={{ width: `${Math.round(billZoom * 460)}px`, maxWidth: 'none' }}
                >
                  <img src={originalSrc} alt="Original Claim Scan" className="w-full h-auto block rounded-lg" />
                </div>
              ) : null}
            </div>
          </div>

          <div className="bg-white rounded-3xl border border-[#EAE7DD] overflow-hidden flex flex-col h-[500px]">
            <div className="px-5 py-2.5 border-b border-[#EAE7DD] flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1 bg-[#F7F5EB] p-1 rounded-full border border-[#EAE7DD]">
                <button
                  onClick={() => setLayer('ela')}
                  className={`px-3 py-1 rounded-full text-xs font-bold cursor-pointer flex items-center gap-1 ${layer === 'ela' ? 'bg-[#18181D] text-white' : 'text-slate-600'}`}
                >
                  <Activity className="h-3 w-3" />
                  <span><JargonTooltip term="ELA">Edit Heatmap</JargonTooltip></span>
                </button>
                <button
                  onClick={() => setLayer('noise')}
                  className={`px-3 py-1 rounded-full text-xs font-bold cursor-pointer flex items-center gap-1 ${layer === 'noise' ? 'bg-[#18181D] text-white' : 'text-slate-600'}`}
                >
                  <Shield className="h-3 w-3" />
                  <span><JargonTooltip term="CLAHE">Whiteout View</JargonTooltip></span>
                </button>
                <button
                  onClick={() => setLayer('annotated')}
                  className={`px-3 py-1 rounded-full text-xs font-bold cursor-pointer ${layer === 'annotated' ? 'bg-[#18181D] text-white' : 'text-slate-600'}`}
                >
                  Marked Spots
                </button>
              </div>

              {forensicResult && (
                <span
                  className={`px-3 py-1 rounded-full text-xs font-bold ${
                    forensicResult.overall_fraud_risk === 'AUTHENTIC_CLEAN'
                      ? 'bg-[#EBF7EE] text-[#00875A]'
                      : forensicResult.overall_fraud_risk === 'NOT_RUN'
                        ? 'bg-[#FFF8E6] text-[#92400E]'
                        : 'bg-[#FFF2F1] text-[#D9383A]'
                  }`}
                >
                  {forensicResult.overall_fraud_risk === 'AUTHENTIC_CLEAN'
                    ? 'Clean & Authentic'
                    : forensicResult.overall_fraud_risk === 'NOT_RUN'
                      ? 'Scan Not Run Yet'
                      : `Tampering (${((forensicResult.composite_confidence ?? 0) * 100).toFixed(1)}%)`}
                </span>
              )}
            </div>

            <div className="flex-1 overflow-auto p-5 bg-[#18181D]">
              {claimLoading ? (
                <div className="h-full flex items-center justify-center">
                  <span className="text-xs font-bold text-white/75">Loading check image...</span>
                </div>
              ) : forensicSrc ? (
                <div
                  className="mx-auto rounded-lg overflow-hidden transition-[width] duration-150"
                  style={{ width: `${Math.round(syncZoom * 460)}px`, maxWidth: 'none' }}
                >
                  <img src={forensicSrc} alt="Forensic Heatmap Layer" className="w-full h-auto block" />
                </div>
              ) : null}
            </div>
          </div>
        </div>

        {/* SIU Official Verdict Bar (SIU Investigators only) */}
        {roleId === 'siu' && (
          <div className="bg-white rounded-3xl border border-[#F5D07A] p-5 space-y-2">
            <div className="text-[11px] font-bold uppercase tracking-wider text-[#925B00]">
              Your Final Fraud Decision {claimData?.workflow_id ? `• ${claimData.workflow_id}` : ''}
            </div>
            <div className="flex flex-col lg:flex-row lg:items-center gap-3">
              <input
                type="text"
                aria-label="SIU investigation notes"
                value={siuNotes}
                onChange={(e) => setSiuNotes(e.target.value)}
                placeholder="Write what you found and why you are clearing or rejecting this bill..."
                className="flex-1 h-10 px-4 rounded-full border border-[#DCD8CD] text-xs bg-[#FAFAF7] focus:bg-white focus:border-[#C98200] focus:outline-none"
              />
              <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                <button
                  onClick={() => requestSiuDisposition('CLEAR_TO_OFFICER')}
                  disabled={verdictBusy}
                  className="h-10 px-5 rounded-full bg-[#EBF7EE] hover:bg-[#D1FAE5] text-[#00875A] border border-[#BDE8C6] text-xs font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50 whitespace-nowrap"
                >
                  <ShieldCheck className="h-4 w-4 shrink-0" />
                  <span>Clear & Send to Officer</span>
                </button>
                <button
                  onClick={() => requestSiuDisposition('CONFIRM_FRAUD')}
                  disabled={verdictBusy}
                  className="h-10 px-5 rounded-full bg-[#D9383A] hover:bg-[#B91C1C] text-white text-xs font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50 whitespace-nowrap"
                >
                  <ShieldX className="h-4 w-4 shrink-0" />
                  <span>Confirm Fraud (₹0)</span>
                </button>
              </div>
            </div>
            {verdictMsg && (
              <p className={`text-xs font-semibold pt-1 ${verdictMsg.type === 'success' ? 'text-[#00875A]' : 'text-[#D9383A]'}`}>
                {verdictMsg.text}
              </p>
            )}
          </div>
        )}

        {confirmAction && (
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="icl-siu-confirm-title"
            className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#0B0E1D]/60 backdrop-blur-sm"
            onClick={() => {
              if (!verdictBusy) setConfirmAction(null);
            }}
          >
            <div
              onClick={(e) => e.stopPropagation()}
              className="w-full max-w-md bg-white rounded-3xl border border-[#EAE7DD] p-6 space-y-4 shadow-2xl"
            >
              <h3 id="icl-siu-confirm-title" className="font-serif font-bold text-lg text-[#18181D]">
                {confirmAction === 'CONFIRM_FRAUD'
                  ? 'Confirm Permanent Fraud Rejection?'
                  : 'Clear Claim Back to Claims Officer?'}
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                {confirmAction === 'CONFIRM_FRAUD'
                  ? `This will permanently reject claim ${claimData?.workflow_id} at ₹0 payable and lock it against any edits or approval.`
                  : `This will lift the fraud hold on claim ${claimData?.workflow_id} and unlock it for the Claims Officer to review.`}
              </p>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setConfirmAction(null)}
                  className="px-4 py-2 rounded-full border border-[#DCD8CD] text-xs font-bold text-slate-700 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={verdictBusy}
                  onClick={() => handleSiuDisposition(confirmAction)}
                  className={`px-5 py-2 rounded-full text-xs font-bold text-white cursor-pointer disabled:opacity-50 ${
                    confirmAction === 'CONFIRM_FRAUD'
                      ? 'bg-[#D9383A] hover:bg-[#B91C1C]'
                      : 'bg-[#00875A] hover:bg-[#00704A]'
                  }`}
                >
                  {confirmAction === 'CONFIRM_FRAUD' ? 'Yes, Reject at ₹0' : 'Yes, Clear to Officer'}
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Bottom Plain-English Checks + Issues Found */}
        {forensicResult?.ela_metrics && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-5 grid grid-cols-2 gap-4">
              <div className="bg-white rounded-2xl p-4 border border-[#EAE7DD]">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Edit Check
                </span>
                <div className={`font-serif font-bold text-lg mt-1 leading-snug ${(forensicResult.ela_metrics.suspicious_regions_count || 0) > 0 ? 'text-[#D9383A]' : 'text-[#00875A]'}`}>
                  {(forensicResult.ela_metrics.suspicious_regions_count || 0) > 0 ? 'Signs of Editing' : 'No Signs of Editing'}
                </div>
                <span className="text-[11px] text-slate-500 block mt-0.5">
                  {forensicResult.ela_metrics.suspicious_regions_count || 0} unusual spot(s) • <JargonTooltip term="ELA">ELA</JargonTooltip> {forensicResult.ela_metrics.max_error ?? 0}
                </span>
              </div>

              <div className="bg-white rounded-2xl p-4 border border-[#EAE7DD]">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Whiteout Check
                </span>
                <div className={`font-serif font-bold text-lg mt-1 leading-snug ${(forensicResult.noise_metrics?.anomalous_regions_count || 0) > 0 ? 'text-[#B45309]' : 'text-[#00875A]'}`}>
                  {(forensicResult.noise_metrics?.anomalous_regions_count || 0) > 0
                    ? `${forensicResult.noise_metrics.anomalous_regions_count} Area Found`
                    : 'None Found'}
                </div>
                <span className="text-[11px] text-slate-500 block mt-0.5">
                  <JargonTooltip term="CLAHE">Noise</JargonTooltip> baseline {forensicResult.noise_metrics?.baseline_sensor_noise ?? '—'}
                </span>
              </div>

              <div className="bg-white rounded-2xl p-4 border border-[#EAE7DD]">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Editing Software
                </span>
                <div className={`font-serif font-bold text-base mt-1 leading-snug truncate ${forensicResult.metadata_metrics?.suspicious_editor ? 'text-[#D9383A]' : 'text-[#00875A]'}`}>
                  {forensicResult.metadata_metrics?.software || 'Original Scanner'}
                </div>
                <span className="text-[11px] text-slate-500 block mt-0.5">
                  {forensicResult.metadata_metrics?.suspicious_editor ? 'Detected inside file details' : 'No editing app found'}
                </span>
              </div>

              <div className="bg-white rounded-2xl p-4 border border-[#EAE7DD]">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  Image Quality
                </span>
                <div className="font-serif font-bold text-lg mt-1 leading-snug text-[#18181D]">
                  {(() => {
                    const q = forensicResult.ela_metrics?.dqt_estimated_quality || forensicResult.ela_metrics?.effective_quality || 90;
                    return q >= 80 ? `High (${q}/100)` : `Compressed (${q}/100)`;
                  })()}
                </div>
                <span className="text-[11px] text-slate-500 block mt-0.5">
                  <JargonTooltip term="DQT">JPEG</JargonTooltip> quality check
                </span>
              </div>
            </div>

            <div className="lg:col-span-7 bg-white rounded-2xl p-6 border border-[#EAE7DD]">
              <div className="flex items-center gap-2 mb-3">
                <FileCheck className="h-5 w-5 text-[#4F50FF]" />
                <h3 className="font-serif font-bold text-lg text-[#18181D]">
                  Issues Found on This Bill
                </h3>
              </div>

              {(forensicResult.flagged_reasons || []).length > 0 ? (
                <ul className="space-y-2.5 text-xs">
                  {forensicResult.flagged_reasons.map((r, i) => (
                    <li key={i} className="bg-[#FFF4F2] border border-[#FACAC4] text-[#991B1B] p-3.5 rounded-xl flex items-start gap-2.5 leading-relaxed font-medium">
                      <AlertTriangle className="h-4 w-4 text-[#D9383A] shrink-0 mt-0.5" />
                      <span>{r}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="bg-[#EBF7EE] border border-[#BDE8C6] text-[#00875A] p-4 rounded-xl text-xs flex items-center gap-2.5 font-semibold">
                  <CheckCircle className="h-5 w-5 shrink-0" />
                  <span>No signs of editing or tampering were found on this bill.</span>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </PortalShell>
  );
}
