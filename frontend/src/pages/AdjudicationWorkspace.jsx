import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  FileText, ZoomIn, ZoomOut, RotateCcw, Eye, EyeOff,
  Clock, Layers, AlertTriangle, CheckCircle, HelpCircle, AlertOctagon, ArrowRight, ArrowLeft,
  SlidersHorizontal, Calculator, ScrollText, ShieldCheck
} from 'lucide-react';
import { PortalShell } from '../components/layout/PortalShell';
import { AdjudicationPanel } from '../components/AdjudicationPanel';
import { LineItemsPanel } from '../components/LineItemsPanel';
import { ProfilePanel } from '../components/ProfilePanel';
import { ValidationPanel } from '../components/ValidationPanel';
import { ApprovalModal } from '../components/ApprovalModal';
import { QueryModal } from '../components/QueryModal';
import { EscalateModal } from '../components/EscalateModal';
import { ErrorBoundary } from '../components/ErrorBoundary';
import { JargonTooltip } from '../components/common/JargonTooltip';
import { useAuth, API_BASE } from '../context/AuthContext';

function inferMultiPolicyEventType(claimData, adjudicationData) {
  const explicit = String(claimData?.event_type || '').toUpperCase();
  if (['DISEASE', 'ACCIDENT', 'DEATH', 'CRITICAL_ILLNESS'].includes(explicit)) {
    return explicit;
  }
  const text = `${claimData?.diagnosis || ''} ${adjudicationData?.clinical_correlation?.diagnosis_title || ''} ${claimData?.advisory || ''}`;
  if (/\b(death|deceased|fatal|expired)\b/i.test(text)) return 'DEATH';
  if (/\b(accident|rta|road traffic|trauma|fracture|injury|burn|fall|mlc)\b/i.test(text)) return 'ACCIDENT';
  if (/\b(cancer|carcinoma|stroke|myocardial|heart attack|cabg|bypass|renal failure|transplant|paralysis)\b/i.test(text)) {
    return 'CRITICAL_ILLNESS';
  }
  return 'DISEASE';
}

export function AdjudicationWorkspace() {
  const navigate = useNavigate();
  const {
    activeRole,
    roleId,
    selectedPresetId,
    claimData,
    forensicResult,
    lineItemsData,
    adjudicationData,
    validationData,
    claimLoading,
    apiFetch,
    loadQueueClaim,
    refreshActiveWorkflowState
  } = useAuth();

  const [zoomLevel, setZoomLevel] = useState(1.0);
  const [selectedPageNum, setSelectedPageNum] = useState(1);
  const [piiMasked, setPiiMasked] = useState(true);
  const [centerTab, setCenterTab] = useState('adjudication'); // 'adjudication' | 'items' | 'story'
  const [leftDocTab, setLeftDocTab] = useState('bill'); // 'bill' | 'signed'
  const [modalType, setModalType] = useState(null); // 'approve' | 'query' | 'escalate'
  const [siuReasonPrefill, setSiuReasonPrefill] = useState('');
  const [slaSecondsRemaining, setSlaSecondsRemaining] = useState(42 * 60);

  // Officer Audit Trail, Line Adjustments & Multi-Policy Calculator States
  const [auditEvents, setAuditEvents] = useState([]);
  const [showAdjuster, setShowAdjuster] = useState(false);
  const [draftEdits, setDraftEdits] = useState({});
  const [adjustSummaryNote, setAdjustSummaryNote] = useState('');
  const [adjustSaving, setAdjustSaving] = useState(false);
  const [adjustNotice, setAdjustNotice] = useState(null);

  const [policiesInput, setPoliciesInput] = useState([]);
  const [multiEventType, setMultiEventType] = useState('DISEASE');
  const [multiResult, setMultiResult] = useState(null);

  const isFinalized = ['APPROVED', 'REJECTED'].includes(String(claimData?.status || '').toUpperCase());
  const isApproved = String(claimData?.status || '').toUpperCase() === 'APPROVED';
  const isRejected = String(claimData?.status || '').toUpperCase() === 'REJECTED';
  const isEscalatedLocked = String(claimData?.status || '').toUpperCase() === 'ESCALATED';
  const isQueried = String(claimData?.status || '').toUpperCase() === 'QUERIED';
  const isHospitalReplied = String(claimData?.status || '').toUpperCase() === 'HOSPITAL_REPLIED';
  const netAdmissible = adjudicationData?.financial_summary?.net_admissible_amount ?? claimData?.net_admissible_amount ?? claimData?.claimed_amount ?? 0;

  useEffect(() => {
    if (claimData?.sla_remaining_minutes != null) {
      setSlaSecondsRemaining(claimData.sla_remaining_minutes * 60);
    }
    setSelectedPageNum(1);
    setLeftDocTab('bill');
    setShowAdjuster(false);
    setAdjustNotice(null);
    setMultiResult(null);
    setAuditEvents([]);
    setMultiEventType(inferMultiPolicyEventType(claimData, adjudicationData));

    const extras = Array.isArray(claimData?.additional_policies) ? claimData.additional_policies : [];
    if (extras.length > 0) {
      const combinedPolicies = [
        {
          policy_number: claimData?.policy_number || 'POL-PRIMARY',
          insurer_name: claimData?.policy_name || 'Primary Policy',
          policy_type: claimData?.policy_type || 'HEALTH_INDEMNITY',
          sum_insured: Number(claimData?.sum_insured || 500000),
        },
        ...extras.map((ep, i) => ({
          policy_number: ep.policy_number || `POL-EXTRA-${i + 1}`,
          insurer_name: ep.insurer_name || `Secondary Insurer #${i + 1}`,
          policy_type: ep.policy_type || 'HEALTH_INDEMNITY',
          sum_insured: Number(ep.sum_insured || 500000),
        })),
      ];
      setPoliciesInput(combinedPolicies);
    } else {
      setPoliciesInput([]);
    }
  }, [claimData?.workflow_id, claimData?.sla_remaining_minutes]);

  useEffect(() => {
    let active = true;
    const wfId = claimData?.workflow_id;
    if (!wfId) {
      setAuditEvents([]);
      return undefined;
    }
    setAuditEvents([]);
    apiFetch(`${API_BASE}/hcx/claims/${encodeURIComponent(wfId)}/audit-trail`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (active && d?.events) setAuditEvents(d.events);
      })
      .catch(() => {
        if (active) setAuditEvents([]);
      });
    return () => {
      active = false;
    };
  }, [claimData?.workflow_id, claimData?.status, apiFetch]);

  useEffect(() => {
    let active = true;
    if (policiesInput.length === 0) {
      setMultiResult(null);
      return undefined;
    }
    setMultiResult(null);
    apiFetch(`${API_BASE}/claims/evaluate-multi-policy`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        net_admissible_medical_bill: Number(netAdmissible || 0),
        applied_policies: policiesInput,
        event_type: multiEventType,
      }),
    })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (active && d) setMultiResult(d);
      })
      .catch(() => {
        if (active) setMultiResult(null);
      });
    return () => {
      active = false;
    };
  }, [claimData?.workflow_id, netAdmissible, policiesInput, multiEventType, apiFetch]);

  useEffect(() => {
    if (isFinalized || isQueried || isEscalatedLocked) return undefined;
    const timer = setInterval(() => {
      setSlaSecondsRemaining((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [isFinalized, isQueried, isEscalatedLocked]);

  const formatSla = (secs) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  const hasMultiPage = forensicResult?.multi_page_dossier && forensicResult.multi_page_dossier.length > 1;
  const isSeededMatchedBill = Boolean(claimData?.workflow_id && String(claimData.workflow_id).startsWith('HCX-CLAIM-2026-'));
  const displayImage = (() => {
    if (isSeededMatchedBill) {
      return `${API_BASE}/hcx/claims/${encodeURIComponent(claimData.workflow_id)}/bill-doc`;
    }
    if (!forensicResult) return null;
    if (hasMultiPage) {
      const pg = forensicResult.multi_page_dossier.find((p) => p.page_number === selectedPageNum);
      if (pg?.annotated_thumbnail) return pg.annotated_thumbnail;
    }
    return forensicResult.visual_evidence?.annotated_image;
  })();

  const isSiuCleared = String(claimData?.pipeline_decision || '').includes('SIU_CLEARED');
  const isScanNotRun = !isSiuCleared && forensicResult?.overall_fraud_risk === 'NOT_RUN';
  const isTampered =
    Boolean(
      forensicResult &&
        forensicResult.overall_fraud_risk &&
        forensicResult.overall_fraud_risk !== 'AUTHENTIC_CLEAN' &&
        forensicResult.overall_fraud_risk !== 'NOT_RUN'
    ) && !isSiuCleared;
  const hardRejects = adjudicationData?.hard_rejection_reasons || [];
  const hasHardRejection = hardRejects.length > 0;
  const isBlockedFromApproval = isTampered || isEscalatedLocked || isQueried || hasHardRejection || netAdmissible <= 0;
  const canApprove = roleId === 'officer' && !isBlockedFromApproval;

  const openLineAdjuster = () => {
    const lines = adjudicationData?.line_by_line_analysis || lineItemsData?.line_items || [];
    const init = {};
    lines.forEach((ln, idx) => {
      const sNo = ln.s_no || idx + 1;
      init[sNo] = {
        description: ln.description,
        amount: Number(ln.billed_amount ?? ln.amount ?? 0),
        deduction_amount: Number(ln.deduction_amount ?? 0),
        deduction_reason: 'custom',
        officer_note: ln.officer_note || '',
      };
    });
    setDraftEdits(init);
    setShowAdjuster(true);
    setAdjustNotice(null);
  };

  const DEDUCTION_REASONS = [
    { id: 'custom', label: 'Custom / Manual Note', note: '' },
    { id: 'room_cap', label: 'Room Rent Limit (1% Cap)', note: 'Deducted: exceeds daily 1% Sum Insured room rent limit.' },
    { id: 'non_payable', label: 'Non-Payable Consumable', note: 'Deducted: non-payable consumable item per IRDAI guidelines.' },
    { id: 'missing_discount', label: 'Missing Hospital Discount', note: 'Deducted: agreed network hospital discount applied.' },
    { id: 'tariff_overcharge', label: 'Package Rate Overcharge', note: 'Deducted: billed higher than agreed hospital package tariff.' },
    { id: 'not_covered', label: 'Not Covered by Policy', note: 'Deducted: item or service excluded under policy terms.' },
    { id: 'duplicate', label: 'Duplicate Charge Entry', note: 'Deducted: duplicate charge billed more than once.' },
  ];

  const SIU_REPLY_TAGS = [
    { label: 'Phantom Billing', detail: 'Phantom Billing — Hospital reply claims tests, stay, or implants that do not match clinical evidence.' },
    { label: 'Fake Implant Sticker', detail: 'Fake Implant Sticker — Barcode sticker or supplier invoice looks copied, altered, or unverified.' },
    { label: 'Patient–Hospital Collusion', detail: 'Patient–Hospital Collusion — Possible joint exaggeration of stay, diagnosis, or billed charges.' },
    { label: 'Wrong Patient / Dates', detail: 'Wrong Patient / Dates — Reply documents belong to a different patient or mismatched admission dates.' },
    { label: 'Edited / Forged Document', detail: 'Edited / Forged Document — Uploaded clarification sheet appears altered or forged.' },
  ];

  const handleSaveLineAdjustments = async () => {
    const wfId = claimData?.workflow_id;
    if (!wfId) return;
    setAdjustSaving(true);
    setAdjustNotice(null);
    try {
      const adjustments = Object.entries(draftEdits).map(([sNo, row]) => ({
        s_no: Number(sNo),
        deduction_amount: Number(row.deduction_amount || 0),
        officer_note: row.officer_note || '',
      }));
      const res = await apiFetch(`${API_BASE}/hcx/claims/${encodeURIComponent(wfId)}/adjust-lines`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          adjustments,
          summary_note: adjustSummaryNote.trim() || 'Officer manual statutory adjustment',
        }),
      });
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        throw new Error(d.detail || `Failed (HTTP ${res.status})`);
      }
      await loadQueueClaim(wfId);
      setShowAdjuster(false);
      setAdjustNotice('Cuts updated and saved.');
    } catch (err) {
      setAdjustNotice(`Adjustment failed: ${err.message}`);
    } finally {
      setAdjustSaving(false);
    }
  };

  if (!claimData && !claimLoading) {
    return (
      <PortalShell hideOfficerNav>
        <div className="flex-1 max-w-3xl mx-auto w-full px-6 py-12 flex flex-col justify-center">
          <div className="mb-4">
            <button
              type="button"
              onClick={() => navigate(-1)}
              className="px-4 py-2 rounded-full bg-white hover:bg-[#EAE7DD] border border-[#EAE7DD] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 shadow-sm cursor-pointer"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Back</span>
            </button>
          </div>
          <div className="w-full bg-white rounded-3xl border border-[#EAE7DD] p-8 sm:p-10 shadow-sm space-y-5 text-center">
            <div
              className="mx-auto h-12 w-12 rounded-2xl flex items-center justify-center"
              style={{ backgroundColor: activeRole.theme.softCard }}
            >
              <FileText className="h-6 w-6" style={{ color: activeRole.theme.accent }} />
            </div>
            <div className="space-y-2">
              <h1 className="font-serif text-2xl sm:text-3xl text-[#18181D]">No Claim Selected Yet</h1>
              <p className="text-xs sm:text-sm text-slate-600 max-w-lg mx-auto leading-relaxed">
                Open <strong>Claims Queue</strong> and click the <strong>Review</strong> button next to any claim to load its bill, policy rules, and verification checks here. No random or sample bill is opened automatically.
              </p>
            </div>

            <div className="flex flex-wrap items-center justify-center gap-3 pt-1">
              <Link
                to="/queue"
                className="px-5 py-2.5 rounded-full text-white text-xs font-bold inline-flex items-center gap-1.5 shadow-sm transition-opacity hover:opacity-90"
                style={{ backgroundColor: activeRole.theme.accent }}
              >
                <span>Go to Claims Queue</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
        </div>
      </PortalShell>
    );
  }

  return (
    <PortalShell>
      {/* 50/50 2-Pane Split Claim Review Screen */}
      <div className="flex-1 max-w-[1600px] mx-auto w-full p-4 md:p-6 grid grid-cols-1 lg:grid-cols-12 gap-6">

        {/* LEFT PANE: DOCUMENT CANVAS */}
        <div className="lg:col-span-6 bg-white rounded-3xl border border-[#EAE7DD] flex flex-col overflow-hidden min-h-[540px] lg:h-[calc(100vh-116px)] shadow-sm">
          <div className="border-b border-[#EAE7DD] px-5 py-3 flex flex-wrap items-center justify-between gap-2 bg-white shrink-0">
            <div className="flex items-center gap-2.5">
              <FileText className="h-4 w-4" style={{ color: activeRole.theme.accent }} />
              <span className="font-serif font-bold text-base text-[#18181D]">
                {claimData?.workflow_id ? `Claim ${claimData.workflow_id}` : 'Claim Document'}
              </span>
            </div>

            <div className="flex items-center gap-2">
              <div className="flex items-center gap-1 bg-[#F7F5EB] p-1 rounded-full border border-[#EAE7DD]">
                <button
                  onClick={() => setZoomLevel((z) => Math.max(0.6, Math.round((z - 0.15) * 100) / 100))}
                  className="p-1 rounded-full hover:bg-white text-slate-700 cursor-pointer"
                  title="Zoom Out"
                >
                  <ZoomOut className="h-3.5 w-3.5" />
                </button>
                <span className="text-[11px] font-mono font-bold w-10 text-center text-[#18181D]">
                  {Math.round(zoomLevel * 100)}%
                </span>
                <button
                  onClick={() => setZoomLevel((z) => Math.min(2.2, Math.round((z + 0.15) * 100) / 100))}
                  className="p-1 rounded-full hover:bg-white text-slate-700 cursor-pointer"
                  title="Zoom In"
                >
                  <ZoomIn className="h-3.5 w-3.5" />
                </button>
                <button
                  onClick={() => setZoomLevel(1.0)}
                  className="p-1 rounded-full hover:bg-white text-slate-700 cursor-pointer"
                  title="Reset Zoom"
                >
                  <RotateCcw className="h-3 w-3" />
                </button>
              </div>
            </div>
          </div>

          {claimData?.workflow_id && (
            <div className="border-b border-[#EAE7DD] bg-[#FAFAF7] px-5 py-2 flex items-center justify-end gap-2 shrink-0">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setLeftDocTab('bill')}
                  className={`px-3 py-1 rounded-full text-xs font-bold cursor-pointer transition-colors ${
                    leftDocTab === 'bill' ? 'bg-[#18181D] text-white' : 'bg-white border border-[#EAE7DD] text-slate-600'
                  }`}
                >
                  Hospital Bill
                </button>
                <button
                  type="button"
                  onClick={() => setLeftDocTab('signed')}
                  className={`px-3 py-1 rounded-full text-xs font-bold cursor-pointer transition-colors ${
                    leftDocTab === 'signed' ? 'bg-[#18181D] text-white' : 'bg-white border border-[#EAE7DD] text-slate-600'
                  }`}
                >
                  Signed Insurance Doc
                </button>
              </div>
            </div>
          )}

          {hasMultiPage && leftDocTab === 'bill' && (
            <div className="border-b border-[#EAE7DD] bg-[#F7F5EB] px-5 py-2 flex items-center gap-2 overflow-x-auto shrink-0">
              <Layers className="h-3.5 w-3.5 text-slate-500" />
              <span className="text-[10px] font-bold uppercase text-slate-500">Packet Pages:</span>
              {forensicResult.multi_page_dossier.map((pg) => (
                <button
                  key={pg.page_number}
                  onClick={() => setSelectedPageNum(pg.page_number)}
                  className={`px-3 py-1 rounded-full text-xs font-bold transition-all cursor-pointer ${
                    selectedPageNum === pg.page_number
                      ? 'bg-[#18181D] text-white'
                      : 'bg-white text-slate-600 border border-[#EAE7DD]'
                  }`}
                >
                  P.{pg.page_number} ({pg.section_type.replace('_', ' ')})
                </button>
              ))}
            </div>
          )}

          <div className="flex-1 overflow-auto p-6 bg-[#F2EFE8] flex items-start justify-center">
            {leftDocTab === 'signed' && claimData?.workflow_id ? (
              claimData?.signed_doc_storage_name ? (
                claimData?.signed_doc_mime === 'application/pdf' ? (
                  <iframe
                    src={`${API_BASE}/hcx/claims/${encodeURIComponent(claimData.workflow_id)}/signed-doc`}
                    title="Signed Insurance Claim Document"
                    className="w-full h-full min-h-[460px] rounded-xl border border-[#EAE7DD] bg-white"
                  />
                ) : (
                  <div
                    className="transition-transform duration-150 origin-top rounded-xl shadow-[0_12px_36px_rgba(24,24,29,0.1)] bg-white overflow-hidden"
                    style={{ transform: `scale(${zoomLevel})` }}
                  >
                    <img
                      src={`${API_BASE}/hcx/claims/${encodeURIComponent(claimData.workflow_id)}/signed-doc`}
                      alt="Signed Insurance Claim Document"
                      className="max-w-[540px] w-full h-auto block select-none"
                    />
                  </div>
                )
              ) : (
                <div className="self-center max-w-sm text-center bg-white border border-[#EAE7DD] rounded-2xl p-6 space-y-2 shadow-sm">
                  <ShieldCheck className="h-6 w-6 text-[#00875A] mx-auto" />
                  <p className="font-serif font-bold text-sm text-[#18181D]">On File (Pre-seeded Claim)</p>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    {claimData?.identity_match_note || 'This historical demo claim is marked verified on file. Newly submitted claims show their actual uploaded Signed Insurance Document here.'}
                  </p>
                </div>
              )
            ) : claimLoading ? (
              <div className="self-center text-xs font-bold text-slate-600">Scanning document & running OCR...</div>
            ) : displayImage ? (
              <div
                className="transition-transform duration-150 origin-top rounded-xl shadow-[0_12px_36px_rgba(24,24,29,0.1)] bg-white overflow-hidden"
                style={{ transform: `scale(${zoomLevel})` }}
              >
                <img src={displayImage} alt="Hospital Bill Canvas" className="max-w-[540px] w-full h-auto block select-none" />
              </div>
            ) : isScanNotRun ? (
              <div className="self-center max-w-sm text-center bg-white border border-[#EAE7DD] rounded-2xl p-6 space-y-2 shadow-sm">
                <p className="font-serif font-bold text-sm text-[#18181D]">No scanned bill attached yet</p>
                <p className="text-xs text-slate-600 leading-relaxed">
                  This electronic claim has not been run through our forgery scanner yet. Upload the hospital bill photo or PDF above to verify it directly — no sample image is substituted.
                </p>
              </div>
            ) : (
              <div className="self-center text-xs text-slate-500">Select a claim from the Queue or upload a bill.</div>
            )}
          </div>
        </div>

        {/* RIGHT PANE: OFFICER COCKPIT */}
        <div className="lg:col-span-6 bg-white rounded-3xl border border-[#EAE7DD] flex flex-col overflow-hidden min-h-[580px] lg:h-[calc(100vh-116px)] shadow-sm">
          {isSiuCleared && (
            <div className="bg-[#EBF7EE] border-b border-[#BDE8C6] px-5 py-2.5 flex items-center gap-2 text-xs text-[#00875A] font-semibold shrink-0">
              <ShieldCheck className="h-4 w-4 shrink-0" />
              <span>Cleared by SIU Investigators — Officer adjudication unlocked.</span>
            </div>
          )}

          {isScanNotRun && (
            <div className="bg-[#FFF8E6] border-b border-[#F3D798] px-5 py-2.5 flex items-center gap-2 text-xs text-[#92400E] font-semibold shrink-0">
              <AlertTriangle className="h-4 w-4 text-[#C98200] shrink-0" />
              <span>Forgery scan not run yet — upload the hospital bill image/PDF or verify manually before approval.</span>
            </div>
          )}

          {isTampered && (
            <div className="bg-[#FFF2F1] border-b border-[#FACAC4] px-5 py-2.5 flex items-center justify-between gap-3 shrink-0">
              <div className="flex items-center gap-2 text-xs text-[#991B1B] font-semibold">
                <AlertTriangle className="h-4 w-4 text-[#D9383A] shrink-0" />
                <span>
                  Forensic Shield flagged tampering ({forensicResult.composite_confidence != null ? `${(forensicResult.composite_confidence * 100).toFixed(0)}% confidence` : 'review required'}).
                </span>
              </div>
              <Link
                to="/forensic-lab"
                className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-[#D9383A] hover:bg-[#B91C1C] text-white text-[11px] font-bold shrink-0"
              >
                <span>{roleId === 'officer' ? 'View Fraud Summary' : 'Open Forensic Lab'}</span>
                <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          )}

          <div className="border-b border-[#EAE7DD] px-5 py-3 flex flex-wrap items-center justify-between gap-2 bg-white shrink-0">
            <div className="flex items-center gap-1 bg-[#F7F5EB] p-1 rounded-full border border-[#EAE7DD]">
              {[
                { id: 'adjudication', label: '1. Final Payable Summary' },
                { id: 'items', label: `2. Bill Breakdown (${lineItemsData?.line_items?.length || 0})` },
                { id: 'story', label: '3. Patient & History' }
              ].map((t) => (
                <button
                  key={t.id}
                  onClick={() => setCenterTab(t.id)}
                  className={`px-3.5 py-1.5 rounded-full text-xs font-bold transition-all cursor-pointer ${
                    centerTab === t.id ? 'bg-white text-[#18181D] shadow-sm' : 'text-slate-500 hover:text-[#18181D]'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={() => setPiiMasked(!piiMasked)}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-[#DCD8CD] hover:bg-[#F7F5EB] text-[11px] font-bold text-[#18181D] cursor-pointer"
              >
                {piiMasked ? <EyeOff className="h-3.5 w-3.5 text-[#B45309]" /> : <Eye className="h-3.5 w-3.5 text-[#00875A]" />}
                <JargonTooltip term="DPDP">{piiMasked ? 'PII Masked' : 'PII Visible'}</JargonTooltip>
              </button>

              {isFinalized ? (
                <div className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-[11px] font-bold ${isRejected ? 'bg-[#FFF2F1] text-[#991B1B]' : 'bg-[#EBF7EE] text-[#00875A]'}`}>
                  <ShieldCheck className="h-3.5 w-3.5" />
                  <span>{isRejected ? 'Closed · Rejected' : 'Closed · Approved'}</span>
                </div>
              ) : isEscalatedLocked ? (
                <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#FFF2F1] text-[#D9383A] text-[11px] font-bold">
                  <AlertOctagon className="h-3.5 w-3.5" />
                  <span>Held (SIU)</span>
                </div>
              ) : isQueried ? (
                <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#FFF8E6] text-[#B45309] text-[11px] font-bold">
                  <Clock className="h-3.5 w-3.5" />
                  <span>Paused (Query)</span>
                </div>
              ) : (
                <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#EBF7EE] text-[#00875A] text-[11px] font-mono font-bold">
                  <Clock className="h-3.5 w-3.5" />
                  <JargonTooltip term="SLA">SLA {formatSla(slaSecondsRemaining)}</JargonTooltip>
                </div>
              )}
            </div>
          </div>

          {/* Always-Visible Quick Verification Strip */}
          {claimData && (() => {
            const nmc = validationData?.nmc_doctor_validation;
            const hosp = validationData?.rohini_hospital_validation;
            const dup = validationData?.duplicate_detection;
            const idStatus = claimData?.identity_match_status;
            const pills = [
              {
                label: nmc == null ? 'Doctor: Not Checked' : nmc.is_active ? 'Doctor Verified ✓' : 'Doctor Alert ⚠',
                tone: nmc == null ? 'bg-[#F3F4F6] text-slate-600' : nmc.is_active ? 'bg-[#EBF7EE] text-[#00875A]' : 'bg-[#FFF2F1] text-[#D9383A]',
              },
              {
                label: hosp == null ? 'Hospital: Not Checked' : hosp.is_network_hospital ? 'Hospital In Network ✓' : 'Non-Network Facility ⚠',
                tone: hosp == null ? 'bg-[#F3F4F6] text-slate-600' : hosp.is_network_hospital ? 'bg-[#EBF7EE] text-[#00875A]' : 'bg-[#FFF2F1] text-[#D9383A]',
              },
              {
                label: dup == null ? 'Duplicate: Not Checked' : dup.is_duplicate ? 'Duplicate Bill ⚠' : 'No Duplicate Bill ✓',
                tone: dup == null ? 'bg-[#F3F4F6] text-slate-600' : dup.is_duplicate ? 'bg-[#FFF2F1] text-[#D9383A]' : 'bg-[#EBF7EE] text-[#00875A]',
              },
              {
                label: idStatus === 'MISMATCH' ? 'Identity Mismatch ⚠' : idStatus === 'LIKELY_MATCH' ? 'Check Name Match' : 'Identity Matched ✓',
                tone: idStatus === 'MISMATCH' ? 'bg-[#FFF2F1] text-[#D9383A]' : idStatus === 'LIKELY_MATCH' ? 'bg-[#FFF8E6] text-[#92400E]' : 'bg-[#EBF7EE] text-[#00875A]',
              },
            ];
            return (
              <div className="border-b border-[#EAE7DD] bg-[#FAFAF7] px-5 py-2 grid grid-cols-2 sm:grid-cols-4 gap-2 shrink-0">
                {pills.map((p, idx) => (
                  <span
                    key={idx}
                    className={`px-2.5 py-1 rounded-full text-[10px] font-bold whitespace-nowrap text-center ${p.tone}`}
                  >
                    {p.label}
                  </span>
                ))}
              </div>
            );
          })()}

          <div className="flex-1 overflow-y-auto p-5 bg-[#F7F5EB] space-y-4">
            <ErrorBoundary title="Workspace Analysis Error">
              {centerTab === 'adjudication' && (
                <>
                  {/* Enquired Hospital Status Card (waiting for hospital proof) */}
                  {isQueried && (
                    <div className="bg-[#FFFDF5] rounded-2xl border border-[#F3D798] p-4 space-y-2.5 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2 text-[#92400E] font-serif font-bold text-sm">
                          <Clock className="h-4 w-4 text-[#B45309] shrink-0" />
                          <span>Waiting for Hospital Reply</span>
                        </div>
                        <span className="px-2.5 py-0.5 rounded-full bg-[#FFF8E6] border border-[#F3D798] text-[#92400E] text-[10px] font-bold">
                          Enquired Hospital
                        </span>
                      </div>
                      <div className="bg-white rounded-xl border border-[#F5E6B8] p-3 space-y-1.5">
                        <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                          What We Asked
                        </div>
                        <p className="text-[#18181D] leading-relaxed font-medium">
                          {claimData?.query_note || claimData?.advisory || 'Clarification sent to the hospital billing desk.'}
                        </p>
                      </div>
                      {Array.isArray(claimData?.query_checklist) && claimData.query_checklist.length > 0 && (
                        <div className="space-y-1">
                          <div className="text-[10px] font-bold uppercase tracking-wider text-[#92400E]">
                            Documents Requested
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {claimData.query_checklist.map((docItem, idx) => (
                              <span
                                key={idx}
                                className="px-2.5 py-1 rounded-full bg-white border border-[#F3D798] text-[#78350F] text-[11px] font-semibold"
                              >
                                • {docItem}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                      <p className="text-[11px] text-[#92400E]">
                        Approval is paused until the hospital uploads the requested proof and replies.
                      </p>
                    </div>
                  )}

                  {/* Hospital Replied Comparison Card (What We Asked vs What Hospital Replied) */}
                  {isHospitalReplied && (
                    <div className="bg-white rounded-2xl border border-[#C7C8FA] p-4 space-y-3 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2 text-[#18181D] font-serif font-bold text-sm">
                          <CheckCircle className="h-4 w-4 text-[#4F50FF] shrink-0" />
                          <span>Hospital Replied — Ready for Your Check</span>
                        </div>
                        <span className="px-2.5 py-0.5 rounded-full bg-[#E9E8FD] text-[#3A3BE0] text-[10px] font-bold">
                          Hospital Replied
                        </span>
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <div className="bg-[#FFFDF5] border border-[#F3D798] rounded-xl p-3 space-y-1.5">
                          <div className="text-[10px] font-bold uppercase tracking-wider text-[#92400E]">
                            1. What We Asked
                          </div>
                          <p className="text-[#18181D] leading-relaxed">
                            {claimData?.query_note || 'Clarification requested from the hospital.'}
                          </p>
                          {Array.isArray(claimData?.query_checklist) && claimData.query_checklist.length > 0 && (
                            <div className="flex flex-wrap gap-1 pt-1">
                              {claimData.query_checklist.map((docItem, idx) => (
                                <span
                                  key={idx}
                                  className="px-2 py-0.5 rounded-full bg-white border border-[#F3D798] text-[#78350F] text-[10px] font-semibold"
                                >
                                  {docItem}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                        <div className="bg-[#F0FDF4] border border-[#BDE8C6] rounded-xl p-3 space-y-1.5">
                          <div className="text-[10px] font-bold uppercase tracking-wider text-[#00875A]">
                            2. Hospital Reply
                          </div>
                          <p className="text-[#18181D] leading-relaxed font-medium">
                            {claimData?.hospital_reply_note || 'Hospital submitted updated clarification details.'}
                          </p>
                          {claimData?.hospital_reply_attachment && (
                            <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-white border border-[#BDE8C6] text-[#00875A] text-[10px] font-bold mt-1">
                              <FileText className="h-3 w-3 shrink-0" />
                              <span className="truncate max-w-[230px]">{claimData.hospital_reply_attachment}</span>
                            </div>
                          )}
                        </div>
                      </div>
                      <div className="bg-[#F7F5EB] rounded-xl px-3 py-2 text-[11px] text-slate-600 leading-relaxed">
                        <strong className="text-[#18181D]">Check before deciding:</strong> Genuine & complete → Approve Cashless · Unclear or missing proof → Raise Query · Fake bill, ghost charges, or collusion → Escalate to SIU.
                      </div>
                      {roleId === 'officer' && !isFinalized && (
                        <div className="space-y-1.5 pt-0.5">
                          <div className="text-[10px] font-bold uppercase tracking-wider text-[#991B1B]">
                            Spot fraud in this reply? Quick-flag to SIU:
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            {SIU_REPLY_TAGS.map((tag) => (
                              <button
                                key={tag.label}
                                type="button"
                                onClick={() => {
                                  setSiuReasonPrefill(tag.detail);
                                  setModalType('escalate');
                                }}
                                className="px-2.5 py-1 rounded-full bg-[#FFF2F1] hover:bg-[#FEE2E2] border border-[#FACAC4] text-[#991B1B] text-[11px] font-bold transition-colors cursor-pointer"
                              >
                                🚩 {tag.label}
                              </button>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  <AdjudicationPanel
                    loading={claimLoading}
                    claimData={claimData}
                    adjudicationData={adjudicationData}
                    selectedPresetId={selectedPresetId}
                  />

                  {/* Automatic Multi-Policy Split — Shown ONLY when hospital attached 2+ policies */}
                  {Array.isArray(claimData?.additional_policies) && claimData.additional_policies.length > 0 && (
                    <div className="bg-white rounded-2xl border border-[#C7C8FA] p-4 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-serif font-bold text-sm text-[#18181D] flex items-center gap-1.5">
                          <Calculator className="h-4 w-4 text-[#4F50FF]" />
                          <span>Multi-Policy Split</span>
                        </span>
                        <div className="flex items-center gap-2">
                          <label htmlFor="icl-multi-event-type" className="sr-only">Claim event type</label>
                          <select
                            id="icl-multi-event-type"
                            value={multiEventType}
                            onChange={(e) => setMultiEventType(e.target.value)}
                            className="px-2.5 py-1 rounded-full border border-[#DCD8CD] bg-[#FAFAF7] text-[10px] font-bold text-[#18181D] cursor-pointer"
                          >
                            <option value="DISEASE">Illness / Disease</option>
                            <option value="ACCIDENT">Accident / Trauma</option>
                            <option value="CRITICAL_ILLNESS">Critical Illness</option>
                            <option value="DEATH">Fatality / Death</option>
                          </select>
                          <span className="px-2.5 py-0.5 rounded-full bg-[#E9E8FD] text-[#3A3BE0] text-[10px] font-bold">
                            {claimData.additional_policies.length + 1} Policies Attached
                          </span>
                        </div>
                      </div>

                      {multiResult ? (
                        <div className="bg-[#F0F0FF] border border-[#C7C8FA] rounded-xl p-3 space-y-2 text-xs">
                          <div className="flex items-center justify-between font-bold text-[#3A3BE0]">
                            <span>Auto-calculated split on ₹{Number(netAdmissible).toLocaleString('en-IN')}</span>
                            <span className="font-mono">
                              ₹{Number(multiResult.total_compensation_across_policies ?? multiResult.total_indemnity_compensation ?? 0).toLocaleString('en-IN')}
                            </span>
                          </div>
                          <div className="space-y-1.5">
                            {(multiResult.per_policy_allocations || []).map((pp, i) => (
                              <div key={i} className="bg-white rounded-lg px-3 py-2 flex items-center justify-between text-[11px]">
                                <div>
                                  <span className="font-bold text-[#18181D]">{pp.insurer_name}</span>
                                  <span className="text-slate-500 ml-1.5 font-mono">{pp.policy_number}</span>
                                </div>
                                <span className="font-mono font-bold text-[#00875A]">
                                  ₹{Number(pp.compensation_payable || 0).toLocaleString('en-IN')}
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      ) : (
                        <p className="text-xs text-slate-500">Calculating split across attached policies...</p>
                      )}
                    </div>
                  )}
                </>
              )}

              {centerTab === 'items' && (
                <>
                  {claimData?.workflow_id && !isFinalized && !isEscalatedLocked && roleId === 'officer' && (
                    <div className="bg-white rounded-2xl border border-[#EAE7DD] p-4 flex flex-col gap-3">
                      <div className="flex items-center justify-between">
                        <span className="font-serif font-bold text-sm text-[#18181D] flex items-center gap-1.5">
                          <SlidersHorizontal className="h-4 w-4 text-[#4F50FF]" />
                          Edit Bill Deductions
                        </span>
                        <button
                          onClick={showAdjuster ? () => setShowAdjuster(false) : openLineAdjuster}
                          className="px-3.5 py-1.5 rounded-full bg-[#E9E8FD] text-[#3A3BE0] text-xs font-bold cursor-pointer"
                        >
                          {showAdjuster ? 'Cancel Editing' : 'Adjust Deductions'}
                        </button>
                      </div>

                      {adjustNotice && (
                        <div
                          className={`text-xs font-semibold ${
                            String(adjustNotice).toLowerCase().includes('fail') ||
                            String(adjustNotice).toLowerCase().includes('error')
                              ? 'text-[#D9383A]'
                              : 'text-[#00875A]'
                          }`}
                        >
                          {adjustNotice}
                        </div>
                      )}

                      {showAdjuster && (
                        <div className="space-y-2.5 pt-2 border-t border-[#F2EFE8] text-xs">
                          {Object.entries(draftEdits).map(([sNo, row]) => (
                            <div key={sNo} className="bg-[#FAF8F4] p-3 rounded-xl border border-[#EAE7DD] space-y-2">
                              <div className="flex flex-wrap items-baseline justify-between gap-2">
                                <span className="font-semibold text-[#18181D]">
                                  {sNo}. {row.description}
                                </span>
                                <span className="text-[11px] font-mono text-slate-500">
                                  Billed ₹{Number(row.amount || 0).toLocaleString('en-IN')}
                                </span>
                              </div>
                              <div className="grid grid-cols-1 sm:grid-cols-12 gap-2 items-end">
                                <div className="sm:col-span-4">
                                  <label className="block text-[10px] font-semibold text-slate-500 mb-0.5">Reason for Cut</label>
                                  <select
                                    value={row.deduction_reason || 'custom'}
                                    onChange={(e) => {
                                      const picked = DEDUCTION_REASONS.find((r) => r.id === e.target.value);
                                      setDraftEdits({
                                        ...draftEdits,
                                        [sNo]: {
                                          ...row,
                                          deduction_reason: e.target.value,
                                          officer_note: picked && picked.note ? picked.note : row.officer_note,
                                        },
                                      });
                                    }}
                                    className="w-full px-2 py-1.5 rounded-lg border border-[#DCD8CD] bg-white text-[11px] font-medium text-[#18181D]"
                                  >
                                    {DEDUCTION_REASONS.map((r) => (
                                      <option key={r.id} value={r.id}>{r.label}</option>
                                    ))}
                                  </select>
                                </div>
                                <div className="sm:col-span-3">
                                  <label className="block text-[10px] font-semibold text-slate-500 mb-0.5">Cut ₹</label>
                                  <input
                                    type="number"
                                    min="0"
                                    max={Math.max(row.amount, 0)}
                                    value={row.deduction_amount}
                                    onChange={(e) =>
                                      setDraftEdits({
                                        ...draftEdits,
                                        [sNo]: { ...row, deduction_amount: e.target.value },
                                      })
                                    }
                                    className="w-full px-2 py-1.5 rounded-lg border border-[#DCD8CD] font-mono bg-white"
                                  />
                                </div>
                                <div className="sm:col-span-5">
                                  <label className="block text-[10px] font-semibold text-slate-500 mb-0.5">Officer Note</label>
                                  <input
                                    type="text"
                                    value={row.officer_note}
                                    onChange={(e) =>
                                      setDraftEdits({
                                        ...draftEdits,
                                        [sNo]: { ...row, officer_note: e.target.value },
                                      })
                                    }
                                    placeholder="Explain this deduction..."
                                    className="w-full px-2 py-1.5 rounded-lg border border-[#DCD8CD] bg-white"
                                  />
                                </div>
                              </div>
                            </div>
                          ))}
                          <input
                            type="text"
                            placeholder="Overall adjustment summary note for audit log..."
                            value={adjustSummaryNote}
                            onChange={(e) => setAdjustSummaryNote(e.target.value)}
                            className="w-full px-3 py-2 rounded-xl border border-[#DCD8CD] text-xs"
                          />
                          <button
                            onClick={handleSaveLineAdjustments}
                            disabled={adjustSaving}
                            className="px-5 py-2 rounded-full bg-[#4F50FF] text-white text-xs font-bold cursor-pointer disabled:opacity-50"
                          >
                            {adjustSaving ? 'Saving...' : 'Save & Recalculate'}
                          </button>
                        </div>
                      )}
                    </div>
                  )}

                  <LineItemsPanel
                    loading={claimLoading}
                    lineItemsData={lineItemsData}
                    adjudicationData={adjudicationData}
                    claimData={claimData}
                  />
                </>
              )}

              {centerTab === 'story' && (
                <div className="space-y-4">
                  <ProfilePanel
                    loading={claimLoading}
                    claimData={claimData}
                    piiMasked={piiMasked}
                    validationData={validationData}
                    adjudicationData={adjudicationData}
                    forensicResult={forensicResult}
                  />
                  <ValidationPanel loading={claimLoading} validationData={validationData} />

                  {Array.isArray(claimData?.additional_policies) && claimData.additional_policies.length > 0 && (
                    <div className="bg-white rounded-2xl border border-[#EAE7DD] p-4 space-y-2 text-xs">
                      <div className="font-bold text-[#18181D]">
                        Additional Policies Attached ({claimData.additional_policies.length})
                      </div>
                      <div className="space-y-1.5">
                        {claimData.additional_policies.map((ep, idx) => (
                          <div key={idx} className="bg-[#FAFAF7] border border-[#EAE7DD] rounded-xl px-3 py-2 flex items-center justify-between">
                            <div>
                              <span className="font-bold text-[#18181D]">{ep.insurer_name}</span>
                              <span className="text-slate-500 font-mono ml-2">{ep.policy_number}</span>
                            </div>
                            <span className="font-mono font-bold text-[#05404A]">
                              ₹{Number(ep.sum_insured || 0).toLocaleString('en-IN')}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {auditEvents.length > 0 && (
                    <div className="bg-white rounded-2xl border border-[#EAE7DD] p-4 space-y-2.5 text-xs">
                      <div className="font-serif font-bold text-sm text-[#18181D] flex items-center gap-1.5">
                        <ScrollText className="h-4 w-4 text-[#4F50FF]" />
                        <span>Claim Activity Timeline ({auditEvents.length})</span>
                      </div>
                      <div className="space-y-2 max-h-48 overflow-y-auto">
                        {auditEvents.map((ev) => (
                          <div key={ev.id} className="bg-[#FAFAF7] border border-[#EAE7DD] rounded-xl px-3 py-2">
                            <div className="flex items-center justify-between gap-2 font-mono text-[10px] text-slate-500">
                              <span className="font-bold text-[#18181D] uppercase">{ev.stage}</span>
                              <span>{ev.created_at}</span>
                            </div>
                            <p className="text-[11px] text-[#3F3F46] mt-0.5 leading-snug">{ev.details}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </ErrorBoundary>
          </div>

          <div className="border-t border-[#EAE7DD] bg-white px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shrink-0">
            {isFinalized ? (
              <>
                <div className="text-xs">
                  <span className="text-slate-500 block text-[10px] uppercase font-bold">Closed Record (Read-Only)</span>
                  {isApproved ? (
                    <span className="font-serif font-bold text-sm text-[#00875A]">
                      Approved & Payout Issued{claimData?.voucher_id ? ` · Voucher ${claimData.voucher_id}` : ''}
                    </span>
                  ) : (
                    <span className="font-serif font-bold text-sm text-[#991B1B]">
                      Totally Rejected by SIU · ₹0 Payable
                    </span>
                  )}
                </div>
                <Link
                  to="/archive"
                  className="px-5 py-2.5 rounded-full bg-[#F7F5EB] hover:bg-[#EAE7DD] border border-[#DCD8CD] text-[#18181D] text-xs font-bold inline-flex items-center gap-1.5"
                >
                  <span>← Back to Completed Records</span>
                </Link>
              </>
            ) : roleId === 'admin' ? (
              <>
                <div className="text-xs">
                  <span className="text-slate-500 block text-[10px] uppercase font-bold">Read-Only Oversight View</span>
                  <span className="font-serif font-bold text-sm text-[#05404A]">
                    Admin monitors claims — Officer handles approve, query, and SIU escalation
                  </span>
                </div>
                <Link
                  to="/queue"
                  className="px-5 py-2.5 rounded-full bg-[#F7F5EB] hover:bg-[#EAE7DD] border border-[#DCD8CD] text-[#18181D] text-xs font-bold inline-flex items-center gap-1.5 whitespace-nowrap"
                >
                  <span>← Back to Claims Queue</span>
                </Link>
              </>
            ) : (
              <>
                <div className="text-xs">
                  {isQueried ? (
                    <span className="font-serif font-bold text-sm text-[#B45309]">Waiting for Hospital Reply</span>
                  ) : !isBlockedFromApproval ? (
                    <span className="font-serif font-bold text-sm text-[#00875A]">Ready for Cashless Approval</span>
                  ) : isEscalatedLocked ? (
                    <span className="font-serif font-bold text-sm text-[#D9383A]">Locked — Awaiting SIU Clearance</span>
                  ) : hasHardRejection || netAdmissible <= 0 ? (
                    <span className="font-serif font-bold text-sm text-[#D9383A]">₹0 Payable — Do Not Approve</span>
                  ) : (
                    <span className="font-serif font-bold text-sm text-[#D9383A]">Hold Payout — Raise Query or Escalate to SIU</span>
                  )}
                </div>

                <div className="flex items-center gap-2.5">
                  {isEscalatedLocked ? (
                    <span className="px-4 py-2 rounded-full bg-[#FFF2F1] text-[#991B1B] border border-[#FACAC4] text-xs font-bold inline-flex items-center gap-1.5">
                      <AlertOctagon className="h-3.5 w-3.5 text-[#D9383A]" />
                      <span>Held by SIU — Read Only</span>
                    </span>
                  ) : (
                    <>
                      {canApprove && (
                        <button
                          onClick={() => setModalType('approve')}
                          className="px-5 py-2.5 rounded-full bg-[#00875A] hover:bg-[#00704A] text-white text-xs font-bold flex items-center gap-1.5 shadow-sm cursor-pointer"
                        >
                          <CheckCircle className="h-4 w-4" />
                          <span>Approve Cashless</span>
                        </button>
                      )}

                      <button
                        onClick={() => setModalType('query')}
                        className="px-4 py-2.5 rounded-full bg-white hover:bg-[#FFF8E6] text-[#B45309] border border-[#F3D798] text-xs font-bold flex items-center gap-1.5 cursor-pointer whitespace-nowrap"
                      >
                        <HelpCircle className="h-4 w-4" />
                        <span>{isQueried ? 'Update Query' : 'Raise Query'}</span>
                      </button>

                      <button
                        onClick={() => {
                          setSiuReasonPrefill('');
                          setModalType('escalate');
                        }}
                        className="px-4 py-2.5 rounded-full bg-[#D9383A] hover:bg-[#B91C1C] text-white text-xs font-bold flex items-center gap-1.5 shadow-sm cursor-pointer whitespace-nowrap"
                      >
                        <AlertOctagon className="h-4 w-4" />
                        <span>Escalate to <JargonTooltip term="SIU" darkBg /></span>
                      </button>
                    </>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      </div>

      <ApprovalModal
        isOpen={modalType === 'approve'}
        onClose={() => setModalType(null)}
        claimData={claimData}
        adjudicationData={adjudicationData}
        selectedPresetId={selectedPresetId}
        apiBase={API_BASE}
        apiFetch={apiFetch}
        onSuccess={refreshActiveWorkflowState}
      />
      <QueryModal
        isOpen={modalType === 'query'}
        onClose={() => setModalType(null)}
        forensicResult={forensicResult}
        claimData={claimData}
        apiBase={API_BASE}
        apiFetch={apiFetch}
        onSuccess={refreshActiveWorkflowState}
      />
      <EscalateModal
        isOpen={modalType === 'escalate'}
        onClose={() => {
          setModalType(null);
          setSiuReasonPrefill('');
        }}
        adjudicationData={adjudicationData}
        forensicResult={forensicResult}
        validationData={validationData}
        claimData={claimData}
        initialReason={siuReasonPrefill}
        apiBase={API_BASE}
        apiFetch={apiFetch}
        onSuccess={refreshActiveWorkflowState}
      />
    </PortalShell>
  );
}
