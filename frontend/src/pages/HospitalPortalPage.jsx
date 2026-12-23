import React, { useState, useEffect, useMemo } from 'react';
import {
  Upload, CheckCircle2, AlertTriangle, FileDown, Building2, Clock,
  MessageSquareReply, ChevronDown, ChevronUp, RefreshCw, Search, X,
  FileText, ShieldCheck
} from 'lucide-react';
import { PortalShell } from '../components/layout/PortalShell';
import { JargonTooltip } from '../components/common/JargonTooltip';
import { useAuth, API_BASE } from '../context/AuthContext';

const formatFileSize = (bytes) => {
  if (!Number.isFinite(bytes) || bytes <= 0) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
};

const formatDateForApi = (isoDate) => {
  if (!isoDate) return '';
  const parts = isoDate.split('-');
  if (parts.length !== 3) return isoDate;
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const y = parts[0];
  const m = months[Math.max(0, Math.min(11, parseInt(parts[1], 10) - 1))];
  const d = parts[2];
  return `${d}-${m}-${y}`;
};

const friendlyStage = (stage) => {
  const s = String(stage || '').toUpperCase();
  if (s.includes('QUERIED')) return 'Insurer Sent Query';
  if (s.includes('HOSPITAL_REPLIED')) return 'Hospital Replied';
  if (s.includes('APPROVED')) return 'Claim Approved';
  if (s.includes('ESCALATED')) return 'Sent for Fraud Check';
  if (s.includes('REJECTED')) return 'Totally Rejected by SIU';
  if (s.includes('SIU_CLEARED')) return 'Cleared by SIU';
  if (s.includes('ADJUST')) return 'Deductions Updated';
  if (s.includes('SUBMIT') || s.includes('INGEST')) return 'Claim Submitted';
  return stage || 'Update';
};

const getClaimBadge = (c) => {
  const status = String(c.status || '').toUpperCase();
  const dec = String(c.pipeline_decision || '').toUpperCase();
  if (status === 'APPROVED') {
    return { key: 'approved', label: 'Approved', tone: 'bg-[#EBF7EE] text-[#00875A] border-[#BDE8C6]' };
  }
  if (status === 'REJECTED') {
    return { key: 'rejected', label: 'Totally Rejected by SIU', tone: 'bg-[#FEE2E2] text-[#991B1B] border-[#FACAC4]' };
  }
  if (status === 'QUERIED' || dec.includes('QUERIED')) {
    return { key: 'queried', label: 'Needs Reply', tone: 'bg-[#FFF8E6] text-[#B45309] border-[#F3D798]' };
  }
  if (status === 'HOSPITAL_REPLIED') {
    return { key: 'under_review', label: 'Hospital Replied', tone: 'bg-[#E9E8FD] text-[#3A3BE0] border-[#C7C8FA]' };
  }
  if (status === 'ESCALATED' || dec.includes('ESCALATED')) {
    return { key: 'under_review', label: 'Suspicious 🚩', tone: 'bg-[#FFF2F1] text-[#D9383A] border-[#FACAC4]' };
  }
  if (status === 'ADJUDICATED_WITH_CUTS') {
    return { key: 'under_review', label: 'Deductions Applied', tone: 'bg-[#FFFDF5] text-[#92400E] border-[#F3D798]' };
  }
  if (dec.includes('SIU_CLEARED')) {
    return { key: 'under_review', label: 'Cleared by SIU', tone: 'bg-[#EBF7EE] text-[#00875A] border-[#BDE8C6]' };
  }
  if (Number(c.total_deductions || 0) === 0 && dec.includes('AUTO_APPROVED')) {
    return { key: 'under_review', label: 'Looks Clean ✅', tone: 'bg-[#EBF7EE] text-[#00875A] border-[#BDE8C6]' };
  }
  return { key: 'under_review', label: 'Under Review', tone: 'bg-[#F3F4F6] text-slate-700 border-[#E5E7EB]' };
};

export function HospitalPortalPage() {
  const { apiFetch, userProfile } = useAuth();
  const [activeTab, setActiveTab] = useState('submit'); // 'submit' | 'queries' | 'claims'
  const [facilityClaims, setFacilityClaims] = useState([]);
  const [loadingClaims, setLoadingClaims] = useState(false);

  // Submission state
  const [uploadNotice, setUploadNotice] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [billFile, setBillFile] = useState(null);
  const [signedDocFile, setSignedDocFile] = useState(null);
  const [extraPolicies, setExtraPolicies] = useState([]);
  const [showExtras, setShowExtras] = useState(false);
  const [dragTarget, setDragTarget] = useState(null); // null | 'bill' | 'signed'

  const [form, setForm] = useState({
    patientName: '',
    policyNumber: '',
    treatingDoctor: '',
    admissionDate: '',
    dischargeDate: '',
    roomTier: 'SINGLE_PRIVATE',
    diagnosis: '',
    chkBill: false,
    chkSigned: false,
    chkMatch: false,
  });

  // Queries tab state
  const [replyTarget, setReplyTarget] = useState(null);
  const [replyTrail, setReplyTrail] = useState([]);
  const [replyText, setReplyText] = useState('');
  const [replyFile, setReplyFile] = useState(null);
  const [replySending, setReplySending] = useState(false);
  const [replyStatusMsg, setReplyStatusMsg] = useState(null);

  // All Claims tab state
  const [claimsSearch, setClaimsSearch] = useState('');
  const [claimsFilter, setClaimsFilter] = useState('all'); // 'all' | 'queried' | 'under_review' | 'approved' | 'rejected'
  const [expandedClaimId, setExpandedClaimId] = useState(null);
  const [downloadingId, setDownloadingId] = useState(null);
  const [pdfDownloadErr, setPdfDownloadErr] = useState(null);
  const [docPreviewErr, setDocPreviewErr] = useState(null);

  const dateOrderInvalid = Boolean(
    form.admissionDate && form.dischargeDate && form.dischargeDate < form.admissionDate
  );

  const handleOpenClaimDoc = async (workflowId, docKind) => {
    setDocPreviewErr(null);
    const endpoint =
      docKind === 'signed'
        ? `${API_BASE}/hcx/claims/${encodeURIComponent(workflowId)}/signed-doc`
        : `${API_BASE}/hcx/claims/${encodeURIComponent(workflowId)}/bill-doc`;
    try {
      const res = await apiFetch(endpoint);
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        throw new Error(d.detail || `Document not available (HTTP ${res.status})`);
      }
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener,noreferrer');
      setTimeout(() => window.URL.revokeObjectURL(url), 60000);
    } catch (err) {
      setDocPreviewErr({ workflowId, text: err.message });
    }
  };

  const fetchFacilitySubmissions = async () => {
    setLoadingClaims(true);
    try {
      const res = await apiFetch(`${API_BASE}/hcx/claims/inbox?scope=all`);
      if (res.ok) {
        const data = await res.json();
        setFacilityClaims(data.claims || []);
      }
    } catch (err) {
      console.error(err);
    } finally {
      setLoadingClaims(false);
    }
  };

  useEffect(() => {
    fetchFacilitySubmissions();
  }, []);

  const userRohini = userProfile?.rohini_code || facilityClaims[0]?.rohini_code || 'EMPANELLED';
  const facilityTitle =
    facilityClaims[0]?.hospital_name ||
    userProfile?.persona_title?.split('•')?.[1]?.trim() ||
    userProfile?.persona_name ||
    'Network Hospital';

  const stats = useMemo(() => {
    let queried = 0;
    let underReview = 0;
    let approved = 0;
    let rejected = 0;
    facilityClaims.forEach((c) => {
      const b = getClaimBadge(c);
      if (b.key === 'queried') queried += 1;
      else if (b.key === 'approved') approved += 1;
      else if (b.key === 'rejected') rejected += 1;
      else underReview += 1;
    });
    return { total: facilityClaims.length, queried, underReview, approved, rejected };
  }, [facilityClaims]);

  const queriedClaims = useMemo(
    () => facilityClaims.filter((c) => getClaimBadge(c).key === 'queried'),
    [facilityClaims]
  );

  const filteredClaims = useMemo(() => {
    const q = claimsSearch.trim().toLowerCase();
    return facilityClaims.filter((c) => {
      if (claimsFilter !== 'all' && getClaimBadge(c).key !== claimsFilter) return false;
      if (!q) return true;
      return [c.workflow_id, c.patient_name, c.policy_number, c.diagnosis_title, c.diagnosis]
        .join(' ')
        .toLowerCase()
        .includes(q);
    });
  }, [facilityClaims, claimsSearch, claimsFilter]);

  const setBillSelection = (file) => {
    setBillFile(file || null);
    setForm((prev) => ({ ...prev, chkBill: Boolean(file) }));
  };

  const setSignedSelection = (file) => {
    setSignedDocFile(file || null);
    setForm((prev) => ({ ...prev, chkSigned: Boolean(file) }));
  };

  const handleDropFile = (e, kind) => {
    e.preventDefault();
    setDragTarget(null);
    const f = e.dataTransfer?.files?.[0];
    if (!f) return;
    if (kind === 'bill') setBillSelection(f);
    else setSignedSelection(f);
  };

  const openQueryResolver = async (claim) => {
    setReplyTarget(claim);
    setReplyText('');
    setReplyFile(null);
    setReplyStatusMsg(null);
    setActiveTab('queries');
    try {
      const res = await apiFetch(`${API_BASE}/hcx/claims/${encodeURIComponent(claim.workflow_id)}/audit-trail`);
      if (res.ok) {
        const d = await res.json();
        setReplyTrail(d.events || []);
      }
    } catch {
      setReplyTrail([]);
    }
  };

  const handleReplySubmit = async (e) => {
    e.preventDefault();
    if (!replyTarget || !replyText.trim()) return;
    const sentId = replyTarget.workflow_id;
    setReplySending(true);
    setReplyStatusMsg(null);
    try {
      const fd = new FormData();
      fd.append('notes', replyText.trim());
      if (replyFile) fd.append('file', replyFile);
      const res = await apiFetch(
        `${API_BASE}/hcx/claims/${encodeURIComponent(sentId)}/reply`,
        { method: 'POST', body: fd }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || `Failed (HTTP ${res.status})`);
      }
      setReplyStatusMsg({
        type: 'success',
        text: `Reply sent for ${sentId}. The claim is now back with the insurer for review.`,
      });
      setReplyTarget(null);
      setReplyTrail([]);
      setReplyText('');
      setReplyFile(null);
      await fetchFacilitySubmissions();
    } catch (err) {
      setReplyStatusMsg({ type: 'error', text: err.message });
    } finally {
      setReplySending(false);
    }
  };

  const handleBillSubmit = async () => {
    if (!form.patientName.trim()) {
      setUploadNotice({
        type: 'error',
        message: 'Please enter the exact Patient Name before submitting.',
      });
      return;
    }
    if (dateOrderInvalid) {
      setUploadNotice({
        type: 'error',
        message: 'Discharge date cannot be earlier than the admission date. Please check both dates.',
      });
      return;
    }
    if (!billFile) {
      setUploadNotice({
        type: 'error',
        message: 'Please upload (1) Hospital Bill / Discharge Summary.',
      });
      return;
    }
    if (!signedDocFile) {
      setUploadNotice({
        type: 'error',
        message: 'Claim not submitted: (2) Signed Insurance Doc is mandatory. No claim can enter the system without it.',
      });
      return;
    }
    if (!form.chkBill || !form.chkSigned || !form.chkMatch) {
      setUploadNotice({
        type: 'error',
        message: 'Please tick all 3 quick check boxes before submitting.',
      });
      return;
    }

    setUploading(true);
    setUploadNotice(null);
    try {
      const fd = new FormData();
      fd.append('file', billFile);
      fd.append('signed_insurance_doc', signedDocFile);
      fd.append('persist_to_inbox', 'true');
      fd.append('patient_name', form.patientName.trim());
      if (form.policyNumber.trim()) fd.append('policy_number', form.policyNumber.trim());
      const validExtras = extraPolicies.filter((p) => p.policy_number.trim());
      if (validExtras.length > 0) {
        fd.append(
          'additional_policies_json',
          JSON.stringify(
            validExtras.map((p) => ({
              policy_number: p.policy_number.trim(),
              insurer_name: p.insurer_name.trim() || 'Secondary Insurer',
              policy_type: p.policy_type || 'HEALTH_INDEMNITY',
              sum_insured: Number(p.sum_insured || 0),
            }))
          )
        );
      }
      if (form.treatingDoctor.trim()) fd.append('treating_doctor', form.treatingDoctor.trim());
      if (form.admissionDate) fd.append('admission_date', formatDateForApi(form.admissionDate));
      if (form.dischargeDate) fd.append('discharge_date', formatDateForApi(form.dischargeDate));
      if (form.roomTier) fd.append('room_tier', form.roomTier);
      if (form.diagnosis.trim()) fd.append('diagnosis', form.diagnosis.trim());

      const res = await apiFetch(`${API_BASE}/claims/analyze-upload`, { method: 'POST', body: fd });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setUploadNotice({
          type: 'error',
          message: data.detail || `Submission blocked (HTTP ${res.status}). Nothing was saved.`,
        });
        return;
      }

      await fetchFacilitySubmissions();

      const foren = data.forensic_result || {};
      const val = data.validation_data || {};
      const adj = data.adjudication_data || {};
      const netAdm = adj?.financial_summary?.net_admissible_amount ?? 0;
      const isHeld = foren.tamper_detected || !val.is_all_clear || netAdm <= 0;

      setUploadNotice({
        type: isHeld ? 'hold' : 'success',
        ackId: data.workflow_id,
        timestamp: new Date().toLocaleTimeString('en-IN'),
        message: isHeld
          ? `Claim received and flagged for review: ${foren.flagged_reasons?.[0] || adj?.hard_rejection_reasons?.[0] || 'Needs insurer check'}.`
          : `Claim submitted cleanly with Signed Insurance Doc! Estimated payable amount: ₹${netAdm.toLocaleString('en-IN')}.`,
      });
      setBillFile(null);
      setSignedDocFile(null);
      setExtraPolicies([]);
      setShowExtras(false);
      setForm({
        patientName: '',
        policyNumber: '',
        treatingDoctor: '',
        admissionDate: '',
        dischargeDate: '',
        roomTier: 'SINGLE_PRIVATE',
        diagnosis: '',
        chkBill: false,
        chkSigned: false,
        chkMatch: false,
      });
    } catch (err) {
      setUploadNotice({ type: 'error', message: err.message });
    } finally {
      setUploading(false);
    }
  };

  const handleDownloadClaimPdf = async (claim) => {
    setDownloadingId(claim.workflow_id);
    setPdfDownloadErr(null);
    try {
      const res = await apiFetch(`${API_BASE}/claims/generate-settlement-letter`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          workflow_id: claim.workflow_id,
          claim_data: {
            ...(claim.claim_data || {}),
            workflow_id: claim.workflow_id,
            patient_name: claim.patient_name,
            policy_number: claim.policy_number,
            hospital_name: claim.hospital_name,
            rohini_code: claim.rohini_code,
            treating_doctor: claim.treating_doctor,
            diagnosis: claim.diagnosis_title || claim.diagnosis,
            claimed_amount: claim.claimed_amount || claim.billed_amount,
            net_admissible_amount: claim.net_admissible_amount,
            total_deductions: claim.total_deductions,
          },
          adjudication_data: claim.statutory_adjudication || null,
          voucher_id: claim.voucher_id,
        }),
      });
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Could not download approval letter (HTTP ${res.status})`);
      }
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Approval_Letter_${claim.policy_number || claim.workflow_id}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setPdfDownloadErr({
        workflowId: claim.workflow_id,
        text: err.message || 'Unable to download approval PDF right now.',
      });
    } finally {
      setDownloadingId(null);
    }
  };

  return (
    <PortalShell>
      <div className="max-w-6xl mx-auto w-full px-5 md:px-10 py-7 space-y-5 font-sans">
        {/* 1. Slim Orange Hero Banner with Single-Row Tab Bar */}
        <section
          className="rounded-3xl px-6 py-6 sm:px-8 sm:py-7 flex flex-col lg:flex-row lg:items-center justify-between gap-5"
          style={{ backgroundColor: '#FFDECC' }}
        >
          <div className="space-y-2">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white text-[11px] font-bold text-[#B83914]">
              <Building2 className="h-3.5 w-3.5 shrink-0" />
              <span>
                {facilityTitle} • <JargonTooltip term="ROHINI" />: {userRohini}
              </span>
            </div>
            <h1 className="font-serif text-3xl sm:text-4xl text-[#18181D]">
              Hospital Cashless Desk
            </h1>
            <p className="text-xs sm:text-sm text-[#3F3F46] max-w-xl leading-relaxed">
              Submit new claims, answer insurer questions in one place, and download approval letters.
            </p>
          </div>

          {/* Single-row non-wrapping tab bar */}
          <div className="flex items-center gap-1.5 bg-white/85 p-1.5 rounded-full border border-[#FFC0A3] overflow-x-auto shrink-0 self-start lg:self-center">
            {[
              { id: 'submit', label: 'Submit Claim' },
              { id: 'queries', label: `Queries to Answer (${stats.queried})` },
              { id: 'claims', label: `All Claims (${stats.total})` },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setActiveTab(tab.id);
                  if (tab.id !== 'queries') setReplyStatusMsg(null);
                }}
                className={`px-4 py-2 rounded-full text-xs font-bold whitespace-nowrap transition-all cursor-pointer ${
                  activeTab === tab.id
                    ? 'bg-[#FF6B3D] text-white shadow-sm'
                    : 'text-[#78350F] hover:bg-white'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </section>

        {/* 2. Summary Strip + Refresh */}
        <div className="grid grid-cols-2 lg:grid-cols-12 gap-3 items-stretch">
          <button
            type="button"
            onClick={() => {
              setClaimsFilter('all');
              setActiveTab('claims');
            }}
            className="lg:col-span-3 bg-white rounded-2xl border border-[#EAE7DD] hover:border-[#DCD8CD] px-5 py-4 text-left transition-all cursor-pointer"
          >
            <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Total Claims</div>
            <div className="font-serif text-3xl text-[#18181D] mt-0.5">{stats.total}</div>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('queries')}
            className="lg:col-span-3 bg-white rounded-2xl border border-[#EAE7DD] hover:border-[#F3D798] px-5 py-4 text-left transition-all cursor-pointer"
          >
            <div className="text-[10px] font-bold uppercase tracking-wider text-[#B45309]">Needs Reply</div>
            <div className="font-serif text-3xl text-[#B45309] mt-0.5">{stats.queried}</div>
          </button>

          <button
            type="button"
            onClick={() => {
              setClaimsFilter('under_review');
              setActiveTab('claims');
            }}
            className="lg:col-span-3 bg-white rounded-2xl border border-[#EAE7DD] hover:border-[#C7C8FA] px-5 py-4 text-left transition-all cursor-pointer"
          >
            <div className="text-[10px] font-bold uppercase tracking-wider text-[#4F50FF]">Under Review</div>
            <div className="font-serif text-3xl text-[#4F50FF] mt-0.5">{stats.underReview}</div>
          </button>

          <div className="lg:col-span-3 flex gap-2.5">
            <button
              type="button"
              onClick={() => {
                setClaimsFilter('approved');
                setActiveTab('claims');
              }}
              className="flex-1 bg-white rounded-2xl border border-[#EAE7DD] hover:border-[#BDE8C6] px-5 py-4 text-left transition-all cursor-pointer"
            >
              <div className="text-[10px] font-bold uppercase tracking-wider text-[#00875A]">Approved</div>
              <div className="font-serif text-3xl text-[#00875A] mt-0.5">{stats.approved}</div>
            </button>

            <button
              type="button"
              onClick={fetchFacilitySubmissions}
              disabled={loadingClaims}
              title="Refresh claims"
              className="px-3.5 bg-white rounded-2xl border border-[#EAE7DD] hover:bg-[#F7F5EB] text-[#18181D] flex flex-col items-center justify-center gap-1 text-[10px] font-bold cursor-pointer shrink-0 disabled:opacity-60"
            >
              <RefreshCw className={`h-4 w-4 text-[#FF6B3D] ${loadingClaims ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </button>
          </div>
        </div>

        {/* TAB 1: SUBMIT NEW CLAIM */}
        {activeTab === 'submit' && (
          <div className="bg-white rounded-3xl border border-[#EAE7DD] p-6 sm:p-8 space-y-7">
            {/* Step 1: Patient & Admission Details */}
            <div className="space-y-4">
              <div className="flex items-center gap-2.5 border-b border-[#F2EFE8] pb-3">
                <span className="h-6 w-6 rounded-full bg-[#FF6B3D] text-white text-xs font-bold flex items-center justify-center shrink-0">
                  1
                </span>
                <div>
                  <h2 className="font-serif text-xl text-[#18181D]">Patient & Admission Details</h2>
                  <p className="text-xs text-slate-500">Fill in patient details matching the hospital bill and signed form.</p>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                <div>
                  <label htmlFor="hp-patient-name" className="block font-bold text-slate-700 mb-1">
                    Patient Name <span className="text-[#D9383A]">*</span>
                  </label>
                  <input
                    id="hp-patient-name"
                    type="text"
                    value={form.patientName}
                    onChange={(e) => setForm({ ...form, patientName: e.target.value })}
                    placeholder="Full name as on policy & bill"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#DCD8CD] focus:border-[#FF6B3D] focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor="hp-policy-number" className="block font-bold text-slate-700 mb-1">Policy Number</label>
                  <input
                    id="hp-policy-number"
                    type="text"
                    value={form.policyNumber}
                    onChange={(e) => setForm({ ...form, policyNumber: e.target.value })}
                    placeholder="e.g. STAR-HLT-2024-8842"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#DCD8CD] focus:border-[#FF6B3D] focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor="hp-treating-doctor" className="block font-bold text-slate-700 mb-1">Doctor Name & NMC ID</label>
                  <input
                    id="hp-treating-doctor"
                    type="text"
                    value={form.treatingDoctor}
                    onChange={(e) => setForm({ ...form, treatingDoctor: e.target.value })}
                    placeholder="e.g. Dr. Priya Mehta (72340-MH)"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#DCD8CD] focus:border-[#FF6B3D] focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor="hp-admission-date" className="block font-bold text-slate-700 mb-1">Admission Date</label>
                  <input
                    id="hp-admission-date"
                    type="date"
                    value={form.admissionDate}
                    onChange={(e) => setForm({ ...form, admissionDate: e.target.value })}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#DCD8CD] bg-white focus:border-[#FF6B3D] focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor="hp-discharge-date" className="block font-bold text-slate-700 mb-1">Discharge Date</label>
                  <input
                    id="hp-discharge-date"
                    type="date"
                    min={form.admissionDate || undefined}
                    value={form.dischargeDate}
                    onChange={(e) => setForm({ ...form, dischargeDate: e.target.value })}
                    className={`w-full px-3.5 py-2.5 rounded-xl border bg-white focus:outline-none ${
                      dateOrderInvalid
                        ? 'border-[#D9383A] focus:border-[#D9383A]'
                        : 'border-[#DCD8CD] focus:border-[#FF6B3D]'
                    }`}
                  />
                  {dateOrderInvalid && (
                    <p className="text-[11px] font-semibold text-[#D9383A] mt-1">
                      Discharge date cannot be earlier than admission date.
                    </p>
                  )}
                </div>
                <div>
                  <label htmlFor="hp-room-tier" className="block font-bold text-slate-700 mb-1">Room Type</label>
                  <select
                    id="hp-room-tier"
                    value={form.roomTier}
                    onChange={(e) => setForm({ ...form, roomTier: e.target.value })}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#DCD8CD] bg-white focus:border-[#FF6B3D] focus:outline-none"
                  >
                    <option value="GENERAL_WARD">General Ward</option>
                    <option value="TWIN_SHARING">Twin Sharing</option>
                    <option value="SINGLE_PRIVATE">Single Private</option>
                    <option value="DELUXE">Deluxe Room</option>
                    <option value="SUITE">Suite</option>
                  </select>
                </div>
                <div className="md:col-span-3">
                  <label htmlFor="hp-diagnosis" className="block font-bold text-slate-700 mb-1">Diagnosis / Treatment (ICD-10 or plain name)</label>
                  <input
                    id="hp-diagnosis"
                    type="text"
                    value={form.diagnosis}
                    onChange={(e) => setForm({ ...form, diagnosis: e.target.value })}
                    placeholder="e.g. K35.80 Acute Appendicitis or Cataract Surgery"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#DCD8CD] focus:border-[#FF6B3D] focus:outline-none"
                  />
                </div>
              </div>

              {/* Optional Multiple Policies */}
              <div className="bg-[#FAFAF7] border border-[#EAE7DD] rounded-2xl p-4 space-y-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-bold text-[#18181D]">Does the patient have another health policy? (Optional)</span>
                    <span className="block text-[11px] text-slate-500">
                      Add extra policies here so the insurer can split the payout automatically.
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setShowExtras(true);
                      setExtraPolicies((prev) => [
                        ...prev,
                        { policy_number: '', insurer_name: '', policy_type: 'HEALTH_INDEMNITY', sum_insured: 500000 },
                      ]);
                    }}
                    className="px-3.5 py-1.5 rounded-full bg-white border border-[#DCD8CD] hover:bg-[#F7F5EB] font-bold text-[#18181D] cursor-pointer whitespace-nowrap"
                  >
                    + Add Another Policy
                  </button>
                </div>

                {showExtras && extraPolicies.map((pol, idx) => (
                  <div key={idx} className="grid grid-cols-1 sm:grid-cols-12 gap-2 items-center bg-white p-3 rounded-xl border border-[#EAE7DD]">
                    <input
                      type="text"
                      placeholder="Policy Number"
                      value={pol.policy_number}
                      onChange={(e) => {
                        const val = e.target.value;
                        setExtraPolicies((prev) => prev.map((it, i) => (i === idx ? { ...it, policy_number: val } : it)));
                      }}
                      className="sm:col-span-3 px-3 py-2 rounded-lg border border-[#DCD8CD]"
                    />
                    <input
                      type="text"
                      placeholder="Insurer (e.g. HDFC Ergo)"
                      value={pol.insurer_name}
                      onChange={(e) => {
                        const val = e.target.value;
                        setExtraPolicies((prev) => prev.map((it, i) => (i === idx ? { ...it, insurer_name: val } : it)));
                      }}
                      className="sm:col-span-3 px-3 py-2 rounded-lg border border-[#DCD8CD]"
                    />
                    <select
                      value={pol.policy_type}
                      onChange={(e) => {
                        const val = e.target.value;
                        setExtraPolicies((prev) => prev.map((it, i) => (i === idx ? { ...it, policy_type: val } : it)));
                      }}
                      className="sm:col-span-3 px-2.5 py-2 rounded-lg border border-[#DCD8CD] bg-white"
                    >
                      <option value="HEALTH_INDEMNITY">Health Indemnity / Top-Up</option>
                      <option value="CRITICAL_ILLNESS">Critical Illness</option>
                      <option value="PERSONAL_ACCIDENT">Personal Accident</option>
                    </select>
                    <input
                      type="number"
                      min="0"
                      placeholder="Cover ₹"
                      value={pol.sum_insured}
                      onChange={(e) => {
                        const val = e.target.value;
                        setExtraPolicies((prev) => prev.map((it, i) => (i === idx ? { ...it, sum_insured: val } : it)));
                      }}
                      className="sm:col-span-2 px-3 py-2 rounded-lg border border-[#DCD8CD] font-mono"
                    />
                    <button
                      type="button"
                      onClick={() => setExtraPolicies((prev) => prev.filter((_, i) => i !== idx))}
                      className="sm:col-span-1 text-[11px] font-bold text-[#D9383A] hover:underline cursor-pointer"
                    >
                      Remove
                    </button>
                  </div>
                ))}
              </div>
            </div>

            {/* Step 2: Upload Required Documents */}
            <div className="space-y-4">
              <div className="flex items-center gap-2.5 border-b border-[#F2EFE8] pb-3">
                <span className="h-6 w-6 rounded-full bg-[#FF6B3D] text-white text-xs font-bold flex items-center justify-center shrink-0">
                  2
                </span>
                <div>
                  <h2 className="font-serif text-xl text-[#18181D]">Upload Required Documents</h2>
                  <p className="text-xs text-slate-500">PDF, JPG, or PNG files (max 10 MB each). Both documents are mandatory.</p>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Hospital Bill Dropzone */}
                <div
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragTarget('bill');
                  }}
                  onDragLeave={() => setDragTarget(null)}
                  onDrop={(e) => handleDropFile(e, 'bill')}
                  className={`rounded-2xl border-2 border-dashed p-5 transition-colors ${
                    billFile
                      ? 'border-[#00875A] bg-[#F0FDF4]'
                      : dragTarget === 'bill'
                        ? 'border-[#FF6B3D] bg-[#FFF3EC]'
                        : 'border-[#DCD8CD] bg-[#FAFAF7] hover:border-[#FF6B3D]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="space-y-1 min-w-0">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-slate-600 block">
                        1. Hospital Bill / Discharge Summary *
                      </span>
                      {billFile ? (
                        <div className="flex items-center gap-2 text-xs font-bold text-[#00875A]">
                          <FileText className="h-4 w-4 shrink-0" />
                          <span className="truncate">{billFile.name}</span>
                          <span className="font-mono text-[11px] text-slate-500 shrink-0">
                            ({formatFileSize(billFile.size)})
                          </span>
                        </div>
                      ) : (
                        <label className="text-xs font-semibold text-[#18181D] cursor-pointer hover:text-[#FF6B3D] block pt-1">
                          Drag & drop here, or <span className="underline">browse file</span>
                          <input
                            type="file"
                            accept=".pdf,.jpg,.jpeg,.png"
                            onChange={(e) => {
                              setBillSelection(e.target.files?.[0] || null);
                              e.target.value = '';
                            }}
                            className="hidden"
                          />
                        </label>
                      )}
                    </div>
                    {billFile && (
                      <button
                        type="button"
                        onClick={() => setBillSelection(null)}
                        aria-label="Remove hospital bill"
                        className="h-7 w-7 rounded-full bg-white border border-[#EAE7DD] hover:bg-[#FFF2F1] text-slate-500 hover:text-[#D9383A] flex items-center justify-center shrink-0 cursor-pointer"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>

                {/* Signed Insurance Doc Dropzone */}
                <div
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragTarget('signed');
                  }}
                  onDragLeave={() => setDragTarget(null)}
                  onDrop={(e) => handleDropFile(e, 'signed')}
                  className={`rounded-2xl border-2 border-dashed p-5 transition-colors ${
                    signedDocFile
                      ? 'border-[#00875A] bg-[#F0FDF4]'
                      : dragTarget === 'signed'
                        ? 'border-[#D9383A] bg-[#FFF2F1]'
                        : 'border-[#D9383A]/45 bg-[#FFF5F4]/60 hover:border-[#D9383A]'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="space-y-1 min-w-0">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-[#991B1B] block">
                        2. Signed Insurance Doc / Policy Card + ID *
                      </span>
                      {signedDocFile ? (
                        <div className="flex items-center gap-2 text-xs font-bold text-[#00875A]">
                          <FileText className="h-4 w-4 shrink-0" />
                          <span className="truncate">{signedDocFile.name}</span>
                          <span className="font-mono text-[11px] text-slate-500 shrink-0">
                            ({formatFileSize(signedDocFile.size)})
                          </span>
                        </div>
                      ) : (
                        <label className="text-xs font-semibold text-[#18181D] cursor-pointer hover:text-[#D9383A] block pt-1">
                          Mandatory — drag & drop or <span className="underline">browse file</span>
                          <input
                            type="file"
                            accept=".pdf,.jpg,.jpeg,.png,.webp"
                            onChange={(e) => {
                              setSignedSelection(e.target.files?.[0] || null);
                              e.target.value = '';
                            }}
                            className="hidden"
                          />
                        </label>
                      )}
                    </div>
                    {signedDocFile && (
                      <button
                        type="button"
                        onClick={() => setSignedSelection(null)}
                        aria-label="Remove signed insurance doc"
                        className="h-7 w-7 rounded-full bg-white border border-[#EAE7DD] hover:bg-[#FFF2F1] text-slate-500 hover:text-[#D9383A] flex items-center justify-center shrink-0 cursor-pointer"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {/* Step 3: Quick Check & Submit */}
            <div className="space-y-4">
              <div className="flex items-center gap-2.5 border-b border-[#F2EFE8] pb-3">
                <span className="h-6 w-6 rounded-full bg-[#FF6B3D] text-white text-xs font-bold flex items-center justify-center shrink-0">
                  3
                </span>
                <div>
                  <h2 className="font-serif text-xl text-[#18181D]">Quick Check & Submit</h2>
                  <p className="text-xs text-slate-500">Confirm everything is clear before sending the claim for review.</p>
                </div>
              </div>

              <div className="bg-[#FFF9F6] border border-[#FFD2BC] rounded-2xl p-4 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs font-semibold text-[#78350F]">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={form.chkBill}
                    onChange={(e) => setForm({ ...form, chkBill: e.target.checked })}
                    className="accent-[#FF6B3D]"
                  />
                  <span>Hospital bill attached clearly</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={form.chkSigned}
                    onChange={(e) => setForm({ ...form, chkSigned: e.target.checked })}
                    className="accent-[#FF6B3D]"
                  />
                  <span>Signed Insurance Doc attached</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={form.chkMatch}
                    onChange={(e) => setForm({ ...form, chkMatch: e.target.checked })}
                    className="accent-[#FF6B3D]"
                  />
                  <span>Patient name & policy verified</span>
                </label>
              </div>

              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pt-1">
                <span className="text-xs text-slate-500 inline-flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-[#00875A] shrink-0" />
                  <span>Only claims from your hospital appear here. Identity is checked before entry.</span>
                </span>
                <button
                  type="button"
                  disabled={uploading}
                  onClick={handleBillSubmit}
                  className="px-7 py-3 rounded-full bg-[#FF6B3D] hover:bg-[#E55427] text-white text-sm font-bold shadow-sm disabled:opacity-60 transition-colors cursor-pointer inline-flex items-center justify-center gap-2 shrink-0"
                >
                  <Upload className="h-4 w-4" />
                  <span>{uploading ? 'Checking & Submitting...' : 'Submit Claim'}</span>
                </button>
              </div>

              {uploadNotice && (
                <div
                  className={`rounded-2xl p-4 flex flex-wrap items-center justify-between gap-2 text-xs border ${
                    uploadNotice.type === 'success'
                      ? 'bg-[#F0FDF4] border-[#BDE8C6] text-[#00875A]'
                      : 'bg-[#FFF2F1] border-[#FACAC4] text-[#991B1B]'
                  }`}
                >
                  <div className="flex items-center gap-2 font-semibold">
                    {uploadNotice.type === 'success' ? (
                      <CheckCircle2 className="h-5 w-5 shrink-0" />
                    ) : (
                      <AlertTriangle className="h-5 w-5 shrink-0 text-[#D9383A]" />
                    )}
                    <span>
                      {uploadNotice.type === 'hold' && <strong>Flagged for Review: </strong>}
                      {uploadNotice.message}
                      {uploadNotice.ackId && (
                        <> Claim Ref No.: <strong className="font-mono">{uploadNotice.ackId}</strong></>
                      )}
                    </span>
                  </div>
                  {uploadNotice.timestamp && <span className="font-mono text-[11px]">{uploadNotice.timestamp}</span>}
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 2: QUERIES TO ANSWER */}
        {activeTab === 'queries' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            <div className="lg:col-span-5 bg-white rounded-3xl border border-[#EAE7DD] p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-serif text-xl text-[#18181D]">Queries to Answer</h2>
                <button
                  type="button"
                  onClick={fetchFacilitySubmissions}
                  disabled={loadingClaims}
                  className="text-[11px] font-bold text-[#FF6B3D] inline-flex items-center gap-1 hover:underline cursor-pointer"
                >
                  <RefreshCw className={`h-3 w-3 ${loadingClaims ? 'animate-spin' : ''}`} />
                  <span>Refresh</span>
                </button>
              </div>

              {queriedClaims.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-500 bg-[#F7F5EB] rounded-2xl">
                  No open questions from the insurer right now.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {queriedClaims.map((q) => (
                    <button
                      key={q.workflow_id}
                      type="button"
                      onClick={() => openQueryResolver(q)}
                      className={`w-full text-left p-4 rounded-2xl border transition-all cursor-pointer ${
                        replyTarget?.workflow_id === q.workflow_id
                          ? 'bg-[#FFF3EC] border-[#FF6B3D]'
                          : 'bg-[#FAF8F4] border-[#EAE7DD] hover:border-[#FF6B3D]'
                      }`}
                    >
                      <div className="flex items-center justify-between text-xs font-bold gap-2">
                        <span className="font-mono text-[#18181D]">{q.workflow_id}</span>
                        <span className="px-2 py-0.5 rounded-full bg-[#FFF8E6] border border-[#F3D798] text-[#B45309] text-[10px] shrink-0">
                          Needs Reply
                        </span>
                      </div>
                      <div className="font-serif font-bold text-sm text-[#18181D] mt-1">{q.patient_name}</div>
                      <div className="text-[11px] text-[#92400E] mt-1 line-clamp-2">
                        {q.query_note || q.last_action_notes || 'Please share the requested supporting documents.'}
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="lg:col-span-7 bg-white rounded-3xl border border-[#EAE7DD] p-6">
              {replyStatusMsg && !replyTarget && (
                <div
                  className={`mb-4 rounded-2xl p-4 flex items-center gap-2.5 text-xs font-semibold border ${
                    replyStatusMsg.type === 'success'
                      ? 'bg-[#F0FDF4] border-[#BDE8C6] text-[#00875A]'
                      : 'bg-[#FFF2F1] border-[#FACAC4] text-[#991B1B]'
                  }`}
                >
                  {replyStatusMsg.type === 'success' ? (
                    <CheckCircle2 className="h-5 w-5 shrink-0" />
                  ) : (
                    <AlertTriangle className="h-5 w-5 shrink-0" />
                  )}
                  <span>{replyStatusMsg.text}</span>
                </div>
              )}

              {!replyTarget ? (
                <div className="flex flex-col items-center justify-center text-center py-12 text-slate-500 text-xs space-y-2">
                  <MessageSquareReply className="h-8 w-8 text-[#FF6B3D]" />
                  <p>
                    {queriedClaims.length > 0
                      ? 'Pick a claim on the left to read the insurer’s question and send your reply.'
                      : 'You are all caught up — no insurer questions are waiting for a reply.'}
                  </p>
                </div>
              ) : (
                <form onSubmit={handleReplySubmit} className="space-y-4">
                  <div className="border-b border-[#F2EFE8] pb-3">
                    <span className="font-mono text-xs font-bold text-[#FF6B3D]">{replyTarget.workflow_id}</span>
                    <h3 className="font-serif text-xl text-[#18181D]">
                      {replyTarget.patient_name} • {replyTarget.policy_number}
                    </h3>
                  </div>

                  <div className="bg-[#FFFDF5] border border-[#F3D798] rounded-2xl p-4 text-xs space-y-2">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-[#92400E]">
                      What the Insurer Asked
                    </div>
                    <p className="text-[#18181D] whitespace-pre-line leading-relaxed">
                      {replyTarget.query_note || replyTarget.last_action_notes || 'Please supply the missing documents.'}
                    </p>
                    {Array.isArray(replyTarget.query_checklist) && replyTarget.query_checklist.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {replyTarget.query_checklist.map((docItem, idx) => (
                          <span
                            key={idx}
                            className="px-2.5 py-1 rounded-full bg-white border border-[#F3D798] text-[#78350F] text-[11px] font-semibold"
                          >
                            • {docItem}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  {replyTrail.length > 0 && (
                    <div className="bg-[#FAFAF7] rounded-2xl p-3.5 text-[11px] space-y-1.5 max-h-32 overflow-y-auto border border-[#EAE7DD]">
                      <div className="font-bold text-slate-400 uppercase tracking-wider text-[10px]">
                        Claim Updates
                      </div>
                      {replyTrail.map((ev) => (
                        <div key={ev.id} className="text-[#3F3F46] leading-snug">
                          <span className="font-bold text-[#18181D]">{friendlyStage(ev.stage)}: </span>
                          <span>{ev.details}</span>
                        </div>
                      ))}
                    </div>
                  )}

                  <div>
                    <label htmlFor="hp-reply-text" className="block text-xs font-bold text-[#18181D] mb-1.5">Your Reply Note</label>
                    <textarea
                      id="hp-reply-text"
                      rows={3}
                      required
                      value={replyText}
                      onChange={(e) => setReplyText(e.target.value)}
                      placeholder="Write a clear explanation or confirm which proof you are attaching..."
                      className="w-full p-3.5 rounded-2xl border border-[#DCD8CD] text-xs focus:border-[#FF6B3D] focus:outline-none"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <label className="block text-xs font-bold text-[#18181D]">
                      Attach Supporting Proof (PDF / Image, Optional)
                    </label>
                    <div
                      onDragOver={(e) => {
                        e.preventDefault();
                        setDragTarget('reply');
                      }}
                      onDragLeave={() => setDragTarget(null)}
                      onDrop={(e) => {
                        e.preventDefault();
                        setDragTarget(null);
                        const f = e.dataTransfer?.files?.[0];
                        if (f) setReplyFile(f);
                      }}
                      className={`rounded-2xl border-2 border-dashed p-4 transition-colors ${
                        replyFile
                          ? 'border-[#00875A] bg-[#F0FDF4]'
                          : dragTarget === 'reply'
                            ? 'border-[#FF6B3D] bg-[#FFF3EC]'
                            : 'border-[#DCD8CD] bg-[#FAFAF7] hover:border-[#FF6B3D]'
                      }`}
                    >
                      {replyFile ? (
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <div className="flex items-center gap-2 font-bold text-[#00875A] min-w-0">
                            <FileText className="h-4 w-4 shrink-0" />
                            <span className="truncate">{replyFile.name}</span>
                            <span className="font-mono text-[11px] text-slate-500 shrink-0">
                              ({formatFileSize(replyFile.size)})
                            </span>
                          </div>
                          <button
                            type="button"
                            onClick={() => setReplyFile(null)}
                            aria-label="Remove proof attachment"
                            className="h-7 w-7 rounded-full bg-white border border-[#EAE7DD] hover:bg-[#FFF2F1] text-slate-500 hover:text-[#D9383A] flex items-center justify-center shrink-0 cursor-pointer"
                          >
                            <X className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      ) : (
                        <label className="flex flex-wrap items-center justify-between gap-2 text-xs cursor-pointer">
                          <span className="font-semibold text-[#18181D] inline-flex items-center gap-2">
                            <Upload className="h-4 w-4 text-[#FF6B3D]" />
                            <span>Drag & drop proof here, or <span className="underline">browse file</span></span>
                          </span>
                          <span className="text-[11px] text-slate-500">PDF, JPG, PNG (max 10 MB)</span>
                          <input
                            type="file"
                            accept=".pdf,.jpg,.jpeg,.png,.webp"
                            onChange={(e) => {
                              setReplyFile(e.target.files?.[0] || null);
                              e.target.value = '';
                            }}
                            className="hidden"
                          />
                        </label>
                      )}
                    </div>
                  </div>

                  {replyStatusMsg && (
                    <div
                      className={`p-3 rounded-xl text-xs font-semibold ${
                        replyStatusMsg.type === 'success'
                          ? 'bg-[#F0FDF4] text-[#00875A]'
                          : 'bg-[#FFF2F1] text-[#991B1B]'
                      }`}
                    >
                      {replyStatusMsg.text}
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={replySending}
                    className="px-6 py-3 rounded-full bg-[#FF6B3D] hover:bg-[#E55427] text-white text-xs font-bold cursor-pointer disabled:opacity-60"
                  >
                    {replySending ? 'Sending Reply...' : 'Send Reply'}
                  </button>
                </form>
              )}
            </div>
          </div>
        )}

        {/* TAB 3: ALL CLAIMS */}
        {activeTab === 'claims' && (
          <div className="bg-white rounded-3xl border border-[#EAE7DD] overflow-hidden shadow-sm">
            {pdfDownloadErr && (
              <div className="bg-[#FFF2F1] border-b border-[#FACAC4] px-5 py-3 text-xs font-semibold text-[#991B1B] flex items-center justify-between gap-2">
                <span>
                  Approval PDF download failed for <strong>{pdfDownloadErr.workflowId}</strong>: {pdfDownloadErr.text}
                </span>
                <button
                  type="button"
                  onClick={() => setPdfDownloadErr(null)}
                  aria-label="Dismiss error"
                  className="text-[#991B1B] hover:opacity-75 cursor-pointer"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            )}
            {/* Search & Filter Toolbar */}
            <div className="px-5 py-4 border-b border-[#EAE7DD] flex flex-col lg:flex-row lg:items-center justify-between gap-3">
              <div className="relative flex-1 max-w-md">
                <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={claimsSearch}
                  onChange={(e) => setClaimsSearch(e.target.value)}
                  placeholder="Search patient, policy, or Claim Ref No...."
                  className="w-full pl-10 pr-8 py-2 rounded-full bg-[#F7F5EB] border border-[#DCD8CD] text-xs focus:outline-none focus:bg-white focus:border-[#FF6B3D]"
                />
                {claimsSearch && (
                  <button
                    type="button"
                    onClick={() => setClaimsSearch('')}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-[#18181D] cursor-pointer"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                {[
                  { id: 'all', label: `All (${stats.total})` },
                  { id: 'queried', label: `Needs Reply (${stats.queried})` },
                  { id: 'under_review', label: `Under Review (${stats.underReview})` },
                  { id: 'approved', label: `Approved (${stats.approved})` },
                  { id: 'rejected', label: `Rejected (${stats.rejected})` },
                ].map((f) => (
                  <button
                    key={f.id}
                    type="button"
                    onClick={() => setClaimsFilter(f.id)}
                    className={`px-3 py-1.5 rounded-full text-[11px] font-bold transition-all cursor-pointer whitespace-nowrap ${
                      claimsFilter === f.id
                        ? 'bg-[#18181D] text-white'
                        : 'bg-[#F7F5EB] text-[#52525B] hover:text-[#18181D]'
                    }`}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="bg-[#FAFAF7] border-b border-[#EAE7DD] text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    <th className="py-3.5 px-5">Claim Ref No.</th>
                    <th className="py-3.5 px-5">Patient & Policy</th>
                    <th className="py-3.5 px-4">Signed Doc</th>
                    <th className="py-3.5 px-5 text-right">Billed / Payable</th>
                    <th className="py-3.5 px-5">Status</th>
                    <th className="py-3.5 px-5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F2EFE8]">
                  {filteredClaims.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-10 text-center text-xs text-slate-500">
                        No claims match your search or selected filter.
                      </td>
                    </tr>
                  ) : (
                    filteredClaims.map((c) => {
                      const badge = getClaimBadge(c);
                      const isApproved = badge.key === 'approved';
                      const isQueried = badge.key === 'queried';
                      const isExpanded = expandedClaimId === c.workflow_id;
                      const lines = c.statutory_adjudication?.line_by_line_analysis || c.line_items || [];

                      return (
                        <React.Fragment key={c.workflow_id}>
                          <tr
                            onClick={() => setExpandedClaimId(isExpanded ? null : c.workflow_id)}
                            className="hover:bg-[#FFF9F6] cursor-pointer"
                          >
                            <td className="py-4 px-5 font-mono font-bold text-[#18181D]">
                              <div className="flex items-center gap-1.5">
                                {isExpanded ? (
                                  <ChevronUp className="h-3.5 w-3.5 text-[#FF6B3D] shrink-0" />
                                ) : (
                                  <ChevronDown className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                                )}
                                <span>{c.workflow_id}</span>
                              </div>
                            </td>
                            <td className="py-4 px-5">
                              <div className="font-serif font-bold text-sm text-[#18181D]">{c.patient_name}</div>
                              <div className="font-mono text-[11px] text-slate-500">{c.policy_number}</div>
                            </td>
                            <td className="py-4 px-4">
                              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#EBF7EE] text-[#00875A] text-[10px] font-bold">
                                ✓ On File
                              </span>
                            </td>
                            <td className="py-4 px-5 text-right font-mono">
                              <div className="font-semibold text-[#18181D]">
                                ₹{Number(c.claimed_amount || c.billed_amount || 0).toLocaleString('en-IN')}.00
                              </div>
                              <div className={`text-[11px] font-bold ${isApproved ? 'text-[#00875A]' : badge.key === 'rejected' ? 'text-[#991B1B]' : 'text-slate-500'}`}>
                                Payable: ₹{Number(c.net_admissible_amount ?? c.claimed_amount ?? 0).toLocaleString('en-IN')}.00
                              </div>
                            </td>
                            <td className="py-4 px-5">
                              <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold border ${badge.tone}`}>
                                {isQueried && <Clock className="h-3 w-3" />}
                                {isApproved && <CheckCircle2 className="h-3 w-3" />}
                                {badge.label}
                              </span>
                              {isApproved && c.voucher_id && (
                                <div className="font-mono text-[10px] text-slate-500 mt-1">{c.voucher_id}</div>
                              )}
                            </td>
                            <td className="py-4 px-5 text-right" onClick={(e) => e.stopPropagation()}>
                              {isApproved ? (
                                <button
                                  type="button"
                                  onClick={() => handleDownloadClaimPdf(c)}
                                  disabled={downloadingId === c.workflow_id}
                                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-bold bg-[#FF6B3D] hover:bg-[#E55427] text-white cursor-pointer disabled:opacity-60"
                                >
                                  <FileDown className="h-3.5 w-3.5" />
                                  <span>{downloadingId === c.workflow_id ? 'Downloading...' : 'Approval PDF'}</span>
                                </button>
                              ) : isQueried ? (
                                <button
                                  type="button"
                                  onClick={() => openQueryResolver(c)}
                                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-bold bg-[#FFF8E6] border border-[#F3D798] text-[#B45309] hover:bg-[#FDE68A] cursor-pointer"
                                >
                                  <MessageSquareReply className="h-3.5 w-3.5" />
                                  <span>Answer Query</span>
                                </button>
                              ) : (
                                <span className="text-[11px] text-slate-400">
                                  {badge.key === 'rejected' ? 'Closed' : 'With Insurer'}
                                </span>
                              )}
                            </td>
                          </tr>
                          {isExpanded && (
                            <tr className="bg-[#FAF8F4]">
                              <td colSpan={6} className="px-6 py-4 space-y-3">
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <div className="text-xs font-bold text-[#18181D]">
                                    Bill Breakdown & Cuts (Total Cuts: ₹{Number(c.total_deductions || 0).toLocaleString('en-IN')})
                                  </div>
                                  <div className="flex flex-wrap items-center gap-2">
                                    <button
                                      type="button"
                                      onClick={() => handleOpenClaimDoc(c.workflow_id, 'bill')}
                                      className="px-3 py-1 rounded-full bg-white hover:bg-[#FFF3EC] border border-[#DCD8CD] hover:border-[#FF6B3D] text-[11px] font-bold text-[#18181D] inline-flex items-center gap-1 cursor-pointer"
                                    >
                                      <FileText className="h-3 w-3 text-[#FF6B3D]" />
                                      <span>View Bill</span>
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => handleOpenClaimDoc(c.workflow_id, 'signed')}
                                      className="px-3 py-1 rounded-full bg-white hover:bg-[#F0FDF4] border border-[#DCD8CD] hover:border-[#00875A] text-[11px] font-bold text-[#18181D] inline-flex items-center gap-1 cursor-pointer"
                                    >
                                      <ShieldCheck className="h-3 w-3 text-[#00875A]" />
                                      <span>View Signed Doc</span>
                                    </button>
                                  </div>
                                </div>

                                {docPreviewErr?.workflowId === c.workflow_id && (
                                  <p className="text-[11px] font-semibold text-[#D9383A]">
                                    {docPreviewErr.text}
                                  </p>
                                )}
                                {lines.length > 0 ? (
                                  <div className="space-y-1.5">
                                    {lines.map((ln, idx) => (
                                      <div
                                        key={idx}
                                        className="bg-white border border-[#EAE7DD] rounded-xl px-3.5 py-2 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[11px]"
                                      >
                                        <div>
                                          <span className="font-bold text-[#18181D]">{ln.description}</span>
                                          {ln.officer_note && (
                                            <span className="block text-slate-500">{ln.officer_note}</span>
                                          )}
                                        </div>
                                        <div className="font-mono flex items-center gap-4 shrink-0">
                                          <span>Billed: ₹{Number(ln.billed_amount ?? ln.amount ?? 0).toLocaleString('en-IN')}</span>
                                          <span className="text-[#D9383A]">
                                            Cut: -₹{Number(ln.deduction_amount ?? 0).toLocaleString('en-IN')}
                                          </span>
                                        </div>
                                      </div>
                                    ))}
                                  </div>
                                ) : (
                                  <p className="text-[11px] text-slate-500">{c.advisory || 'No row details saved yet.'}</p>
                                )}
                              </td>
                            </tr>
                          )}
                        </React.Fragment>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </PortalShell>
  );
}
