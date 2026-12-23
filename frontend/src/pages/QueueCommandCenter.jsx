import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Search, RefreshCw, AlertTriangle, ShieldAlert,
  ArrowUpRight, ArrowLeft, Clock, MessageSquareReply, ShieldCheck, FileCheck2, X, Archive
} from 'lucide-react';
import { PortalShell } from '../components/layout/PortalShell';
import { JargonTooltip } from '../components/common/JargonTooltip';
import { useAuth, API_BASE } from '../context/AuthContext';

export function QueueCommandCenter() {
  const { activeRole, roleId, apiFetch, loadPresetClaim, loadQueueClaim } = useAuth();
  const navigate = useNavigate();

  const isSiu = roleId === 'siu';
  const [claims, setClaims] = useState([]);
  const [summary, setSummary] = useState({
    total: 0,
    approved: 0,
    cuts_applied: 0,
    escalated: 0,
    queried: 0,
    hospital_replied: 0,
    siu_cleared: 0,
    sla_compliance_pct: 100.0,
  });
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [filterStatus, setFilterStatus] = useState(isSiu ? 'ESCALATED' : 'ALL');
  const [slaBucket, setSlaBucket] = useState('ALL');
  const [docPreview, setDocPreview] = useState(null); // { workflowId, url, mime, filename, status }
  const [openError, setOpenError] = useState(null);

  const inboxReqIdRef = useRef(0);
  const inboxAbortRef = useRef(null);
  const searchTimerRef = useRef(null);
  const searchInitializedRef = useRef(false);

  const fetchInbox = useCallback(
    async (overrideSearch, overrideStatus, overrideSla) => {
      if (searchTimerRef.current) {
        clearTimeout(searchTimerRef.current);
        searchTimerRef.current = null;
      }
      const reqId = ++inboxReqIdRef.current;
      inboxAbortRef.current?.abort();
      const controller = new AbortController();
      inboxAbortRef.current = controller;

      setLoading(true);
      setOpenError(null);
      try {
        const sVal = overrideSearch !== undefined ? overrideSearch : search;
        const fVal = overrideStatus !== undefined ? overrideStatus : filterStatus;
        const bVal = overrideSla !== undefined ? overrideSla : slaBucket;
        const params = new URLSearchParams();
        if (sVal) params.append('search', sVal);
        if (fVal && fVal !== 'ALL') params.append('filter_status', fVal);
        if (bVal && bVal !== 'ALL') params.append('sla_bucket', bVal);
        const res = await apiFetch(`${API_BASE}/hcx/claims/inbox?${params.toString()}`, {
          signal: controller.signal,
        });
        if (reqId !== inboxReqIdRef.current) return;
        if (!res.ok) {
          const errBody = await res.json().catch(() => ({}));
          throw new Error(errBody.detail || `Unable to load claims queue (HTTP ${res.status})`);
        }
        const data = await res.json();
        if (reqId !== inboxReqIdRef.current) return;
        setClaims(data.claims || []);
        setSummary((prev) => ({ ...prev, ...(data.summary || {}) }));
      } catch (err) {
        if (err?.name === 'AbortError' || reqId !== inboxReqIdRef.current) return;
        setOpenError(err.message || 'Could not load claims queue right now.');
      } finally {
        if (reqId === inboxReqIdRef.current) {
          setLoading(false);
        }
      }
    },
    [apiFetch, search, filterStatus, slaBucket]
  );

  useEffect(() => {
    setFilterStatus(isSiu ? 'ESCALATED' : 'ALL');
    setSlaBucket('ALL');
  }, [isSiu]);

  useEffect(() => {
    fetchInbox();
    return () => {
      inboxAbortRef.current?.abort();
    };
  }, [filterStatus, slaBucket]);

  useEffect(() => {
    if (!searchInitializedRef.current) {
      searchInitializedRef.current = true;
      return undefined;
    }
    searchTimerRef.current = setTimeout(() => {
      fetchInbox();
    }, 280);
    return () => {
      if (searchTimerRef.current) {
        clearTimeout(searchTimerRef.current);
        searchTimerRef.current = null;
      }
    };
  }, [search]);

  useEffect(() => {
    if (!docPreview) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e) => {
      if (e.key === 'Escape') setDocPreview(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = prevOverflow;
    };
  }, [docPreview]);

  const handleOpenSignedDoc = (claim) => {
    setDocPreview({
      workflowId: claim.workflow_id,
      filename: claim.signed_doc_filename || `${claim.workflow_id}_signed_doc`,
      mime: claim.signed_doc_mime || '',
      status: claim.signed_doc_status || 'SEEDED_ON_FILE',
      hasFile: Boolean(claim.signed_doc_storage_name),
      identityStatus: claim.identity_match_status || 'MATCH',
      identityNote: claim.identity_match_note || '',
      url: claim.signed_doc_storage_name
        ? `${API_BASE}/hcx/claims/${encodeURIComponent(claim.workflow_id)}/signed-doc`
        : null,
    });
  };

  const handleOpenClaim = async (claim) => {
    setOpenError(null);
    let result;
    if (claim.workflow_id) {
      result = await loadQueueClaim(claim.workflow_id);
    } else {
      const targetPreset =
        claim.preset_key ||
        (claim.pipeline_decision?.includes('CUTS') || claim.pipeline_decision?.includes('ESCALATED')
          ? 'apollo_tampered'
          : 'apollo_genuine');
      result = await loadPresetClaim(targetPreset, claim);
    }
    if (!result?.ok) {
      setOpenError(result?.error || 'Could not open this claim right now. Please refresh and try again.');
      return;
    }
    navigate(isSiu ? '/forensic-lab' : '/workspace');
  };

  const getDecisionBadge = (claim) => {
    const decision = claim.pipeline_decision || '';
    const st = claim.status || '';
    const deductions = Number(claim.total_deductions || 0);

    if (st === 'HOSPITAL_REPLIED' || decision.includes('HOSPITAL_REPLIED')) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#E9E8FD] text-[#3A3BE0]">
          <MessageSquareReply className="h-3 w-3" /> Hospital Replied
        </span>
      );
    }
    if (decision.includes('SIU_CLEARED')) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#EBF7EE] text-[#00875A]">
          <ShieldCheck className="h-3 w-3 shrink-0" /> Cleared by SIU
        </span>
      );
    }
    if (st === 'QUERIED' || decision.includes('QUERIED')) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#FFF8E6] text-[#B45309]">
          <Clock className="h-3 w-3 shrink-0" /> Enquired Hospital
        </span>
      );
    }
    if (decision.includes('AUTO_APPROVED')) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#EBF7EE] text-[#00875A]">
          <span>Looks Clean ✅</span>
        </span>
      );
    }
    if (decision.includes('CONFIRMED_FORGERY') || st === 'REJECTED') {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#FFF2F1] text-[#991B1B]">
          <ShieldAlert className="h-3 w-3 shrink-0" /> Totally Rejected by SIU
        </span>
      );
    }
    if ((deductions > 0 || decision.includes('CUTS')) && !decision.includes('ESCALAT')) {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#FFF8E6] text-[#B45309] whitespace-nowrap">
          <AlertTriangle className="h-3 w-3 shrink-0" /> Deductions Applied
        </span>
      );
    }
    if (decision.includes('ESCALAT') || st === 'ESCALATED') {
      return (
        <span className="inline-flex flex-col items-start px-2.5 py-1 rounded-2xl text-[11px] font-bold leading-tight bg-[#FFF2F1] text-[#D9383A]">
          <span className="whitespace-nowrap">Suspicious 🚩</span>
          <span className="text-[10px] font-semibold text-[#B91C1C] whitespace-nowrap">(Requires Fraud Review)</span>
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#F3F4F6] text-slate-700">
        <Clock className="h-3 w-3" /> Under Review
      </span>
    );
  };

  const statusOptions = isSiu
    ? [
        { id: 'ESCALATED', label: 'Flagged & Rejected' },
        { id: 'ALL', label: 'All Queue Cases' },
      ]
    : [
        { id: 'ALL', label: 'All Pending Claims' },
        { id: 'APPROVED', label: '100% Clean (Ready)' },
        { id: 'SUSPICIOUS', label: 'Suspicious' },
        { id: 'CUTS', label: 'With Cuts' },
        { id: 'QUERIED', label: 'Enquired Hospital' },
        { id: 'HOSPITAL_REPLIED', label: `Hospital Replied (${summary.hospital_replied || 0})` },
        { id: 'SIU_CLEARED', label: `Cleared by SIU (${summary.siu_cleared || 0})` },
      ];

  const slaOptions = [
    { id: 'ALL', label: 'Any Time Left' },
    { id: 'SLA_URGENT', label: 'Urgent Review Required (<15m)' },
    { id: 'SLA_MODERATE', label: 'Review Soon (15–30m)' },
    { id: 'SLA_ENOUGH', label: 'Enough time to review (30m+)' },
  ];

  const hasActiveFilter = search.trim() !== '' || filterStatus !== (isSiu ? 'ESCALATED' : 'ALL') || slaBucket !== 'ALL';

  return (
    <PortalShell>
      <div className="max-w-7xl mx-auto w-full px-6 md:px-10 py-8 space-y-6">
        {roleId === 'admin' && (
          <div>
            <Link
              to="/analytics"
              className="px-4 py-2 rounded-full bg-white hover:bg-[#EAE7DD] border border-[#EAE7DD] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 shadow-sm whitespace-nowrap"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Back to Overview</span>
            </Link>
          </div>
        )}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider" style={{ color: activeRole.theme.accent }}>
              {isSiu ? 'FRAUD INVESTIGATION TEAM' : roleId === 'admin' ? 'ADMIN OVERSIGHT' : `${activeRole.label} OPERATIONS QUEUE`}
            </span>
            <h1 className="font-serif text-3xl sm:text-4xl font-normal text-[#18181D] mt-1">
              {isSiu ? 'Flagged Claims Queue' : 'Claims Queue'}
            </h1>
          </div>

          <div className="flex items-center gap-3 self-start sm:self-auto">
            {isSiu && (
              <button
                onClick={() => navigate('/siu-intel')}
                className="px-5 py-2.5 rounded-full bg-[#FFAE00] hover:bg-[#E59C00] text-[#18181D] text-xs font-bold cursor-pointer whitespace-nowrap"
              >
                Fraud Patterns →
              </button>
            )}

            <button
              type="button"
              onClick={() => navigate('/archive')}
              className="inline-flex flex-col items-center justify-center gap-1 px-4 py-2.5 rounded-2xl bg-white border border-[#DCD8CD] hover:border-[#4F50FF]/50 hover:bg-[#FBF9F4] text-[#18181D] shadow-sm transition-all cursor-pointer shrink-0"
            >
              <Archive className="h-4 w-4" style={{ color: activeRole.theme.accent }} />
              <span className="text-[11px] font-bold tracking-tight whitespace-nowrap">
                Completed ({summary.archived_count || 0})
              </span>
            </button>

            <button
              type="button"
              onClick={() => fetchInbox()}
              disabled={loading}
              aria-label="Refresh Queue"
              className="inline-flex flex-col items-center justify-center gap-1 px-4 py-2.5 rounded-2xl bg-white border border-[#DCD8CD] hover:border-[#4F50FF]/50 hover:bg-[#FBF9F4] text-[#18181D] shadow-sm transition-all cursor-pointer disabled:opacity-60 shrink-0"
            >
              <RefreshCw
                className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`}
                style={{ color: activeRole.theme.accent }}
              />
              <span className="text-[11px] font-bold tracking-tight whitespace-nowrap">
                Refresh Queue
              </span>
            </button>
          </div>
        </div>

        {openError && (
          <div className="bg-[#FFF2F1] border border-[#FACAC4] text-[#991B1B] text-xs font-semibold rounded-2xl px-4 py-3">
            {openError}
          </div>
        )}

        {/* Dynamic SQLite Queue KPI Cards */}
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD]">
            <span className="text-[11px] font-bold uppercase text-slate-400">Active Queue</span>
            <div className="font-serif text-3xl font-bold text-[#18181D] mt-1">{summary.total}</div>
          </div>
          <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD]">
            <span className="text-[11px] font-bold uppercase text-[#00875A]">Clean 100%</span>
            <div className="font-serif text-3xl font-bold text-[#00875A] mt-1">{summary.approved}</div>
          </div>
          <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD]">
            <span className="text-[11px] font-bold uppercase text-[#B45309]">Hospital Replies</span>
            <div className="font-serif text-3xl font-bold text-[#4F50FF] mt-1">{summary.hospital_replied || 0}</div>
          </div>
          <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD]">
            <span className="text-[11px] font-bold uppercase text-[#D9383A]">SIU Fraud Alerts</span>
            <div className="font-serif text-3xl font-bold text-[#D9383A] mt-1">{summary.escalated}</div>
          </div>

          {/* Clickable 3-Row SLA Urgency Breakdown Card */}
          <div className="col-span-2 lg:col-span-1 bg-white rounded-2xl p-4 border border-[#EAE7DD] flex flex-col justify-between gap-2">
            <div className="flex items-center justify-between text-[11px] font-bold text-slate-600">
              <JargonTooltip term="SLA Urgency Bar" showIcon />
              <span className="text-[10px] font-mono text-slate-400">/{summary.total || 0}</span>
            </div>
            {(() => {
              const totalCount = summary.total || 0;
              const tot = Math.max(totalCount, 1);
              const crit = summary.critical_sla_count || 0;
              const warn = summary.warning_sla_count || 0;
              const okCnt = summary.normal_sla_count ?? Math.max(0, totalCount - crit - warn);
              const rows = [
                { id: 'SLA_URGENT', label: 'Urgent (<15m)', count: crit, bar: 'bg-[#D9383A]', dot: 'bg-[#D9383A]', text: 'text-[#B91C1C]' },
                { id: 'SLA_MODERATE', label: 'Moderate (15–30m)', count: warn, bar: 'bg-[#F59E0B]', dot: 'bg-[#F59E0B]', text: 'text-[#92400E]' },
                { id: 'SLA_ENOUGH', label: 'Enough (30m+)', count: okCnt, bar: 'bg-[#00875A]', dot: 'bg-[#00875A]', text: 'text-[#047857]' },
              ];
              return (
                <div className="space-y-1.5">
                  {rows.map((r) => {
                    const isSelected = slaBucket === r.id;
                    return (
                      <button
                        key={r.id}
                        type="button"
                        onClick={() => setSlaBucket(isSelected ? 'ALL' : r.id)}
                        title={`Filter queue to ${r.label}`}
                        className={`w-full text-left rounded-lg px-1.5 py-0.5 transition-colors cursor-pointer ${
                          isSelected ? 'bg-[#F7F5EB] ring-1 ring-[#DCD8CD]' : 'hover:bg-[#FAFAF7]'
                        }`}
                      >
                        <div className="flex items-center justify-between text-[10px] font-bold">
                          <span className="inline-flex items-center gap-1 text-slate-700 truncate">
                            <span className={`h-1.5 w-1.5 rounded-full shrink-0 ${r.dot}`} />
                            <span className="truncate">{r.label}</span>
                          </span>
                          <span className={`font-mono shrink-0 ml-1 ${r.text}`}>{r.count}</span>
                        </div>
                        <div className="w-full h-1.5 rounded-full bg-[#EAE7DD] overflow-hidden mt-0.5">
                          {r.count > 0 && (
                            <div className={`h-full rounded-full ${r.bar}`} style={{ width: `${(r.count / tot) * 100}%` }} />
                          )}
                        </div>
                      </button>
                    );
                  })}
                </div>
              );
            })()}
          </div>
        </div>

        {/* Option A: Single Clean Toolbar Row (Search + Status Dropdown + Time Left Dropdown + Reset) */}
        <div className="bg-white rounded-2xl border border-[#EAE7DD] p-3 flex flex-col lg:flex-row items-stretch lg:items-center gap-2.5 shadow-sm">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              fetchInbox();
            }}
            className="relative flex-1 min-w-[220px]"
          >
            <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search patient, policy, ROHINI hospital, or Claim Ref No...."
              className="w-full pl-10 pr-4 py-2 rounded-xl bg-[#FAFAF7] border border-[#DCD8CD] text-xs focus:outline-none focus:bg-white focus:border-[#4F50FF]"
            />
          </form>

          <div className="flex flex-wrap sm:flex-nowrap items-center gap-2">
            <label className="flex items-center gap-1.5 text-[11px] font-bold text-slate-500 whitespace-nowrap bg-[#FAFAF7] border border-[#DCD8CD] rounded-xl px-3 py-2">
              <span>Status:</span>
              <select
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
                className="bg-transparent text-xs font-bold text-[#18181D] focus:outline-none cursor-pointer"
              >
                {statusOptions.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex items-center gap-1.5 text-[11px] font-bold text-slate-500 whitespace-nowrap bg-[#FAFAF7] border border-[#DCD8CD] rounded-xl px-3 py-2">
              <span>Time Left:</span>
              <select
                value={slaBucket}
                onChange={(e) => setSlaBucket(e.target.value)}
                className="bg-transparent text-xs font-bold text-[#18181D] focus:outline-none cursor-pointer"
              >
                {slaOptions.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.label}
                  </option>
                ))}
              </select>
            </label>

            {hasActiveFilter && (
              <button
                type="button"
                onClick={() => {
                  const defaultStatus = isSiu ? 'ESCALATED' : 'ALL';
                  setSearch('');
                  setFilterStatus(defaultStatus);
                  setSlaBucket('ALL');
                  fetchInbox('', defaultStatus, 'ALL');
                }}
                className="px-3 py-2 rounded-xl text-xs font-bold text-[#52525B] hover:text-[#18181D] hover:bg-[#F7F5EB] whitespace-nowrap cursor-pointer"
              >
                Reset
              </button>
            )}
          </div>
        </div>

        {/* Queue Table */}
        <div className="bg-white rounded-3xl border border-[#EAE7DD] overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#EAE7DD] text-slate-400 font-bold text-[11px] uppercase tracking-wider bg-[#FAFAF7]">
                  <th className="py-4 px-5">Claim Ref No.</th>
                  <th className="py-4 px-5">Patient & Policy</th>
                  <th className="py-4 px-5">Signed Insurance Doc</th>
                  <th className="py-4 px-5">Hospital & <JargonTooltip term="ICD-10" /> Diagnosis</th>
                  <th className="py-4 px-5 text-right">Billed / Admissible</th>
                  <th className="py-4 px-5">Review Status</th>
                  <th className="py-4 px-5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F2EFE8]">
                {claims.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-12 text-center text-slate-400">
                      {loading ? 'Loading live claims queue...' : 'No claims matched your filter.'}
                    </td>
                  </tr>
                ) : (
                  claims.map((claim) => (
                    <tr
                      key={claim.workflow_id}
                      className="hover:bg-[#F7F5EB]/50 transition-colors"
                    >
                      <td className="py-4 px-5">
                        <div className="font-mono font-bold text-[#18181D]">{claim.workflow_id}</div>
                        <div className="font-mono text-[10px] text-slate-400 mt-0.5">
                          {claim.processed_at ? claim.processed_at.substring(0, 16).replace('T', ' ') : 'ABDM HCX Feed'}
                        </div>
                        {(() => {
                          const st = String(claim.status || '').toUpperCase();
                          if (st === 'QUERIED') {
                            return (
                              <div className="mt-1.5 inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#FFF8E6] text-[#92400E] text-[10px] font-bold">
                                <Clock className="h-2.5 w-2.5 shrink-0" />
                                <span>Paused (Query)</span>
                              </div>
                            );
                          }
                          if (st === 'ESCALATED') {
                            return (
                              <div className="mt-1.5 inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[#FFF2F1] text-[#B91C1C] text-[10px] font-bold">
                                <ShieldAlert className="h-2.5 w-2.5 shrink-0" />
                                <span>Held (SIU)</span>
                              </div>
                            );
                          }
                          if (claim.sla_remaining_minutes == null) return null;
                          const rem = Math.max(0, Math.round(Number(claim.sla_remaining_minutes)));
                          const pct = Math.min(100, Math.round((rem / 60) * 100));
                          const tone = rem < 15 ? 'text-[#B91C1C]' : rem < 30 ? 'text-[#92400E]' : 'text-[#047857]';
                          const bar = rem < 15 ? 'bg-[#D9383A]' : rem < 30 ? 'bg-[#F59E0B]' : 'bg-[#00875A]';
                          return (
                            <div className="mt-1.5 flex items-center gap-1.5 max-w-[140px]">
                              <div className="flex-1 h-1.5 rounded-full bg-[#EAE7DD] overflow-hidden">
                                <div className={`h-full ${bar}`} style={{ width: `${pct}%` }} />
                              </div>
                              <span className={`font-mono text-[10px] font-bold whitespace-nowrap ${tone}`}>
                                {rem}m left
                              </span>
                            </div>
                          );
                        })()}
                      </td>
                      <td className="py-4 px-5">
                        <div className="font-serif font-bold text-sm text-[#18181D]">{claim.patient_name}</div>
                        <div className="font-mono text-[11px] text-slate-500">{claim.policy_number}</div>
                      </td>
                      <td className="py-4 px-5">
                        {claim.signed_doc_storage_name ? (
                          <button
                            type="button"
                            onClick={() => handleOpenSignedDoc(claim)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#EBF7EE] text-[#00875A] hover:bg-[#DCF2E2] cursor-pointer whitespace-nowrap"
                          >
                            <FileCheck2 className="h-3 w-3 shrink-0" />
                            <span>View Doc</span>
                          </button>
                        ) : claim.signed_doc_status === 'SEEDED_ON_FILE' ? (
                          <button
                            type="button"
                            onClick={() => handleOpenSignedDoc(claim)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#EBF7EE] text-[#00875A] hover:bg-[#DCF2E2] cursor-pointer whitespace-nowrap"
                          >
                            <FileCheck2 className="h-3 w-3 shrink-0" />
                            <span>On File</span>
                          </button>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#FFF2F1] text-[#D9383A] whitespace-nowrap">
                            Missing
                          </span>
                        )}
                        <div className="text-[10px] font-semibold mt-1 whitespace-nowrap text-slate-500">
                          {claim.identity_match_status === 'MATCH' ? (
                            <span className="text-[#047857]">Identity Matched</span>
                          ) : claim.identity_match_status === 'LIKELY_MATCH' ? (
                            <span className="text-[#92400E]">Check Name</span>
                          ) : claim.identity_match_status === 'MISMATCH' ? (
                            <span className="text-[#B91C1C]">Identity Mismatch</span>
                          ) : (
                            <span>Verify Visually</span>
                          )}
                        </div>
                      </td>
                      <td className="py-4 px-5 max-w-xs">
                        <div className="font-medium text-[#18181D] truncate">{claim.hospital_name}</div>
                        <div className="text-[11px] text-slate-500 truncate mt-0.5">
                          {claim.diagnosis_title || claim.diagnosis || 'Acute Inpatient Admission'}
                        </div>
                      </td>
                      <td className="py-4 px-5 text-right">
                        <div className="font-mono font-bold text-[#18181D]">
                          ₹{Number(claim.claimed_amount || 0).toLocaleString('en-IN')}.00
                        </div>
                        <div className="font-mono text-[11px] text-[#00875A] font-semibold">
                          Net: ₹{Number(claim.net_admissible_amount ?? claim.claimed_amount ?? 0).toLocaleString('en-IN')}.00
                        </div>
                      </td>
                      <td className="py-4 px-5">{getDecisionBadge(claim)}</td>
                      <td className="py-4 px-5 text-right">
                        <button
                          type="button"
                          onClick={() => handleOpenClaim(claim)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full text-xs font-bold hover:bg-[#F7F5EB] border border-transparent hover:border-[#DCD8CD] transition-all cursor-pointer"
                          style={{ color: activeRole.theme.accent }}
                        >
                          <span>{isSiu ? 'Inspect Lab' : 'Review'}</span>
                          <ArrowUpRight className="h-3.5 w-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {docPreview && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="icl-queue-doc-title"
          className="fixed inset-0 z-50 bg-black/45 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setDocPreview(null)}
        >
          <div
            className="bg-white rounded-3xl border border-[#EAE7DD] max-w-3xl w-full max-h-[85vh] overflow-hidden shadow-2xl flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-6 py-4 border-b border-[#EAE7DD] flex items-center justify-between gap-3">
              <div>
                <h2 id="icl-queue-doc-title" className="font-serif text-lg font-bold text-[#18181D]">
                  Signed Insurance Document • {docPreview.workflowId}
                </h2>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Identity check: <strong>{docPreview.identityStatus}</strong>
                  {docPreview.identityNote ? ` — ${docPreview.identityNote}` : ''}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setDocPreview(null)}
                aria-label="Close document preview"
                className="h-8 w-8 rounded-full hover:bg-[#F7F5EB] flex items-center justify-center text-slate-600 cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="p-6 overflow-auto flex-1 bg-[#FAFAF7] flex items-center justify-center min-h-[260px]">
              {docPreview.hasFile && docPreview.url ? (
                docPreview.mime === 'application/pdf' ? (
                  <iframe
                    src={docPreview.url}
                    title="Signed Insurance Document"
                    className="w-full h-[60vh] rounded-xl border border-[#EAE7DD] bg-white"
                  />
                ) : (
                  <img
                    src={docPreview.url}
                    alt="Signed Insurance Document"
                    className="max-h-[60vh] w-auto rounded-xl border border-[#EAE7DD] bg-white shadow-sm"
                  />
                )
              ) : (
                <div className="bg-white border border-[#EAE7DD] rounded-2xl p-6 text-center max-w-md space-y-1.5">
                  <FileCheck2 className="h-7 w-7 text-[#00875A] mx-auto" />
                  <p className="font-serif font-bold text-sm text-[#18181D]">Pre-seeded Sample Record</p>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    This historical demo claim is marked verified on file. Newly submitted claims from the Hospital Desk display their actual uploaded Signed Insurance Claim Form / Policy Card right here.
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </PortalShell>
  );
}
