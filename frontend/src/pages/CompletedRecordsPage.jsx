import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Archive, ArrowLeft, CheckCircle2, ShieldAlert, Search, RefreshCw,
  FileCheck2, ScrollText, ArrowUpRight, Download, X
} from 'lucide-react';
import { PortalShell } from '../components/layout/PortalShell';
import { useAuth, API_BASE } from '../context/AuthContext';

const csvSafe = (val) => {
  const s = String(val ?? '');
  const guarded = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
  return `"${guarded.replace(/"/g, '""')}"`;
};

export function CompletedRecordsPage() {
  const { activeRole, roleId, apiFetch, loadQueueClaim } = useAuth();
  const navigate = useNavigate();

  const isSiu = roleId === 'siu';
  const [records, setRecords] = useState([]);
  const [summary, setSummary] = useState({
    archived_count: 0,
    archived_approved_count: 0,
    archived_rejected_count: 0,
  });
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [tab, setTab] = useState('ALL'); // 'ALL' | 'APPROVED' | 'SIU_REJECTED'
  const [docPreview, setDocPreview] = useState(null);
  const [auditModal, setAuditModal] = useState(null); // { workflowId, events, loading }
  const [actionError, setActionError] = useState(null);

  const archiveReqIdRef = useRef(0);
  const archiveAbortRef = useRef(null);

  const fetchArchive = useCallback(
    async (overrideSearch, overrideTab) => {
      const reqId = ++archiveReqIdRef.current;
      archiveAbortRef.current?.abort();
      const controller = new AbortController();
      archiveAbortRef.current = controller;

      setLoading(true);
      setActionError(null);
      try {
        const sVal = overrideSearch !== undefined ? overrideSearch : search;
        const tVal = overrideTab !== undefined ? overrideTab : tab;
        const params = new URLSearchParams({ scope: 'archived' });
        if (sVal.trim()) params.append('search', sVal.trim());
        if (tVal && tVal !== 'ALL') params.append('filter_status', tVal);

        const res = await apiFetch(`${API_BASE}/hcx/claims/inbox?${params.toString()}`, {
          signal: controller.signal,
        });
        if (reqId !== archiveReqIdRef.current) return;
        if (!res.ok) {
          const errBody = await res.json().catch(() => ({}));
          throw new Error(errBody.detail || `Failed to load completed records (HTTP ${res.status})`);
        }
        const data = await res.json();
        if (reqId !== archiveReqIdRef.current) return;
        setRecords(data.claims || []);
        setSummary((prev) => ({ ...prev, ...(data.summary || {}) }));
      } catch (err) {
        if (err?.name === 'AbortError' || reqId !== archiveReqIdRef.current) return;
        setActionError(err.message || 'Could not load completed records right now.');
      } finally {
        if (reqId === archiveReqIdRef.current) {
          setLoading(false);
        }
      }
    },
    [apiFetch, search, tab]
  );

  useEffect(() => {
    fetchArchive();
    return () => {
      archiveAbortRef.current?.abort();
    };
  }, [tab]);

  useEffect(() => {
    if (!docPreview && !auditModal) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKeyDown = (e) => {
      if (e.key === 'Escape') {
        setDocPreview(null);
        setAuditModal(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = prevOverflow;
    };
  }, [docPreview, auditModal]);

  const handleOpenAudit = async (workflowId) => {
    setAuditModal({ workflowId, events: [], loading: true, error: null });
    try {
      const res = await apiFetch(`${API_BASE}/hcx/claims/${encodeURIComponent(workflowId)}/audit-trail`);
      if (res.ok) {
        const data = await res.json();
        setAuditModal({ workflowId, events: data.events || [], loading: false, error: null });
      } else {
        const errBody = await res.json().catch(() => ({}));
        setAuditModal({
          workflowId,
          events: [],
          loading: false,
          error: errBody.detail || `Could not load audit trail (HTTP ${res.status})`,
        });
      }
    } catch (err) {
      setAuditModal({
        workflowId,
        events: [],
        loading: false,
        error: err.message || 'Unable to load audit trail.',
      });
    }
  };

  const handleOpenRecord = async (claim) => {
    setActionError(null);
    const res = await loadQueueClaim(claim.workflow_id);
    if (!res?.ok) {
      if (!res?.stale) {
        setActionError(res?.error || `Could not open claim ${claim.workflow_id} right now.`);
      }
      return;
    }
    navigate(isSiu ? '/forensic-lab' : '/workspace');
  };

  const handleExportCsv = () => {
    const headers = [
      'Claim Ref No.',
      'Patient Name',
      'Policy Number',
      'Hospital',
      'Outcome',
      'Voucher ID',
      'Billed INR',
      'Final Payable INR',
      'Deductions INR',
      'Signed Doc Status',
      'Identity Check',
    ];
    const lines = [
      headers.map(csvSafe).join(','),
      ...records.map((r) => [
        r.workflow_id,
        r.patient_name,
        r.policy_number,
        r.hospital_name,
        r.status === 'REJECTED' ? 'Totally Rejected by SIU' : 'Approved',
        r.voucher_id || '',
        r.claimed_amount || 0,
        r.net_admissible_amount ?? 0,
        r.total_deductions ?? 0,
        r.signed_doc_status || '',
        r.identity_match_status || '',
      ].map(csvSafe).join(',')),
    ];
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `intelliclaim_completed_records_${tab.toLowerCase()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <PortalShell>
      <div className="max-w-7xl mx-auto w-full px-6 md:px-10 py-8 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider inline-flex items-center gap-1.5" style={{ color: activeRole.theme.accent }}>
              <Archive className="h-3.5 w-3.5" />
              <span>Closed & Locked Claim Ledger</span>
            </span>
            <h1 className="font-serif text-3xl sm:text-4xl text-[#18181D] mt-1">
              Completed Records
            </h1>
            <p className="text-xs text-slate-500 mt-1">
              Read-only record of finalized approvals and claims totally rejected by SIU. Active pending claims remain in Claims Queue.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 self-start sm:self-auto">
            <button
              type="button"
              onClick={() => navigate(roleId === 'hospital' ? '/hospital' : '/queue')}
              className="px-4 py-2.5 rounded-full bg-white border border-[#DCD8CD] hover:bg-[#F7F5EB] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 cursor-pointer"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>{roleId === 'hospital' ? 'Back to Hospital Desk' : 'Back to Claims Queue'}</span>
            </button>

            <button
              type="button"
              onClick={handleExportCsv}
              disabled={records.length === 0}
              className="px-4 py-2.5 rounded-full bg-white border border-[#DCD8CD] hover:bg-[#F7F5EB] disabled:opacity-50 text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Download className="h-3.5 w-3.5" style={{ color: activeRole.theme.accent }} />
              <span>Export CSV</span>
            </button>

            <button
              type="button"
              onClick={() => fetchArchive()}
              disabled={loading}
              className="px-4 py-2.5 rounded-full bg-white border border-[#DCD8CD] hover:bg-[#F7F5EB] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-60"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} style={{ color: activeRole.theme.accent }} />
              <span>Refresh</span>
            </button>
          </div>
        </div>

        {actionError && (
          <div className="bg-[#FFF2F1] border border-[#FACAC4] text-[#991B1B] text-xs font-semibold rounded-2xl px-4 py-3">
            {actionError}
          </div>
        )}

        {/* Summary KPI Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD]">
            <span className="text-[11px] font-bold uppercase text-slate-400">All Completed Records</span>
            <div className="font-serif text-3xl font-bold text-[#18181D] mt-1">{summary.archived_count || 0}</div>
          </div>
          <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD]">
            <span className="text-[11px] font-bold uppercase text-[#00875A]">Approved & Payout Issued</span>
            <div className="font-serif text-3xl font-bold text-[#00875A] mt-1">{summary.archived_approved_count || 0}</div>
          </div>
          <div className="bg-white rounded-2xl p-5 border border-[#EAE7DD]">
            <span className="text-[11px] font-bold uppercase text-[#991B1B]">Totally Rejected by SIU</span>
            <div className="font-serif text-3xl font-bold text-[#991B1B] mt-1">{summary.archived_rejected_count || 0}</div>
          </div>
        </div>

        {/* Clean Single-Row Toolbar */}
        <div className="bg-white rounded-2xl border border-[#EAE7DD] p-3 flex flex-col md:flex-row items-stretch md:items-center gap-2.5 shadow-sm">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              fetchArchive();
            }}
            className="relative flex-1 min-w-[220px]"
          >
            <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search patient, policy, hospital, or Claim Ref No...."
              className="w-full pl-10 pr-4 py-2 rounded-xl bg-[#FAFAF7] border border-[#DCD8CD] text-xs focus:outline-none focus:bg-white focus:border-[#4F50FF]"
            />
          </form>

          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { id: 'ALL', label: `All Finalized (${summary.archived_count || 0})` },
              { id: 'APPROVED', label: `Approved (${summary.archived_approved_count || 0})` },
              { id: 'SIU_REJECTED', label: `Totally Rejected (${summary.archived_rejected_count || 0})` },
            ].map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                style={tab === item.id ? { backgroundColor: activeRole.theme.softCard, color: '#18181D' } : {}}
                className={`px-3.5 py-2 rounded-xl text-xs font-bold cursor-pointer whitespace-nowrap transition-colors ${
                  tab === item.id ? '' : 'text-slate-500 hover:text-[#18181D] hover:bg-[#F7F5EB]'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>

        {/* Finalized Ledger Table */}
        <div className="bg-white rounded-3xl border border-[#EAE7DD] overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[980px] text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-[#EAE7DD] text-slate-400 font-bold text-[11px] uppercase tracking-wider bg-[#FAFAF7]">
                  <th className="py-3.5 px-4 whitespace-nowrap">Claim Ref No.</th>
                  <th className="py-3.5 px-4 whitespace-nowrap">Patient & Policy</th>
                  <th className="py-3.5 px-4 whitespace-nowrap">Signed Doc</th>
                  <th className="py-3.5 px-4">Hospital & Diagnosis</th>
                  <th className="py-3.5 px-4 text-right whitespace-nowrap">Billed / Final</th>
                  <th className="py-3.5 px-4 whitespace-nowrap">Outcome & Voucher</th>
                  <th className="py-3.5 px-4 text-right whitespace-nowrap">Records</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F2EFE8]">
                {records.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-12 text-center text-slate-400">
                      {loading ? 'Loading completed records...' : 'No finalized claims match your current filter.'}
                    </td>
                  </tr>
                ) : (
                  records.map((r) => {
                    const isRejected = String(r.status || '').toUpperCase() === 'REJECTED';
                    return (
                      <tr key={r.workflow_id} className="hover:bg-[#FAFAF7]/70 transition-colors">
                        <td className="py-4 px-4 whitespace-nowrap align-middle">
                          <div className="font-mono font-bold text-[#18181D]">{r.workflow_id}</div>
                          <div className="font-mono text-[10px] text-slate-400 mt-0.5">
                            {r.processed_at ? r.processed_at.substring(0, 16).replace('T', ' ') : 'Closed Record'}
                          </div>
                        </td>
                        <td className="py-4 px-4 whitespace-nowrap align-middle">
                          <div className="font-serif font-bold text-sm text-[#18181D]">{r.patient_name}</div>
                          <div className="font-mono text-[11px] text-slate-500 mt-0.5">{r.policy_number}</div>
                        </td>
                        <td className="py-4 px-4 whitespace-nowrap align-middle">
                          {r.signed_doc_storage_name || r.signed_doc_status === 'SEEDED_ON_FILE' ? (
                            <button
                              type="button"
                              onClick={() =>
                                setDocPreview({
                                  workflowId: r.workflow_id,
                                  mime: r.signed_doc_mime || '',
                                  hasFile: Boolean(r.signed_doc_storage_name),
                                  url: r.signed_doc_storage_name
                                    ? `${API_BASE}/hcx/claims/${encodeURIComponent(r.workflow_id)}/signed-doc`
                                    : null,
                                  identityNote: r.identity_match_note || '',
                                })
                              }
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#EBF7EE] text-[#00875A] hover:bg-[#DCF2E2] cursor-pointer whitespace-nowrap"
                            >
                              <FileCheck2 className="h-3 w-3" />
                              <span>{r.signed_doc_storage_name ? 'View Doc' : 'On File'}</span>
                            </button>
                          ) : (
                            <span className="text-[11px] text-slate-400">Not recorded</span>
                          )}
                        </td>
                        <td className="py-4 px-4 max-w-[260px] align-middle">
                          <div className="font-medium text-[#18181D] truncate">{r.hospital_name}</div>
                          <div className="text-[11px] text-slate-500 truncate mt-0.5">{r.diagnosis_title || r.diagnosis}</div>
                        </td>
                        <td className="py-4 px-4 text-right whitespace-nowrap align-middle">
                          <div className="font-mono font-bold text-[#18181D]">
                            ₹{Number(r.claimed_amount || 0).toLocaleString('en-IN')}.00
                          </div>
                          <div className={`font-mono text-[11px] font-semibold mt-0.5 ${isRejected ? 'text-[#991B1B]' : 'text-[#00875A]'}`}>
                            Final: ₹{Number(isRejected ? 0 : r.net_admissible_amount ?? 0).toLocaleString('en-IN')}.00
                          </div>
                        </td>
                        <td className="py-4 px-4 whitespace-nowrap align-middle">
                          {isRejected ? (
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#FFF2F1] text-[#991B1B] whitespace-nowrap">
                              <ShieldAlert className="h-3 w-3" /> Totally Rejected by SIU
                            </span>
                          ) : (
                            <div className="space-y-1">
                              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-[#EBF7EE] text-[#00875A] whitespace-nowrap">
                                <CheckCircle2 className="h-3 w-3" /> Approved
                              </span>
                              {r.voucher_id && (
                                <div className="font-mono text-[10px] text-slate-500">{r.voucher_id}</div>
                              )}
                            </div>
                          )}
                        </td>
                        <td className="py-4 px-4 text-right whitespace-nowrap align-middle">
                          <div className="inline-flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => handleOpenAudit(r.workflow_id)}
                              className="px-3 py-1.5 rounded-full border border-[#DCD8CD] hover:bg-[#F7F5EB] text-[11px] font-bold text-[#18181D] inline-flex items-center gap-1 cursor-pointer whitespace-nowrap"
                            >
                              <ScrollText className="h-3 w-3" />
                              <span>Audit</span>
                            </button>
                            {roleId !== 'hospital' && (
                              <button
                                type="button"
                                onClick={() => handleOpenRecord(r)}
                                className="px-3 py-1.5 rounded-full border border-transparent hover:border-[#DCD8CD] hover:bg-[#F7F5EB] text-[11px] font-bold inline-flex items-center gap-0.5 cursor-pointer whitespace-nowrap"
                                style={{ color: activeRole.theme.accent }}
                              >
                                <span>Open</span>
                                <ArrowUpRight className="h-3 w-3" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Signed Doc Preview Modal */}
      {docPreview && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="icl-archive-doc-title"
          className="fixed inset-0 z-50 bg-black/45 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setDocPreview(null)}
        >
          <div
            className="bg-white rounded-3xl border border-[#EAE7DD] max-w-3xl w-full max-h-[85vh] overflow-hidden shadow-2xl flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-6 py-4 border-b border-[#EAE7DD] flex items-center justify-between">
              <h2 id="icl-archive-doc-title" className="font-serif text-lg font-bold text-[#18181D]">
                Signed Insurance Document • {docPreview.workflowId}
              </h2>
              <button
                type="button"
                onClick={() => setDocPreview(null)}
                aria-label="Close document preview"
                className="h-8 w-8 rounded-full hover:bg-[#F7F5EB] flex items-center justify-center cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="p-6 overflow-auto flex-1 bg-[#FAFAF7] flex items-center justify-center min-h-[240px]">
              {docPreview.hasFile && docPreview.url ? (
                docPreview.mime === 'application/pdf' ? (
                  <iframe src={docPreview.url} title="Signed Insurance Document" className="w-full h-[60vh] rounded-xl border bg-white" />
                ) : (
                  <img src={docPreview.url} alt="Signed Insurance Document" className="max-h-[60vh] w-auto rounded-xl border bg-white" />
                )
              ) : (
                <div className="bg-white border border-[#EAE7DD] rounded-2xl p-6 text-center max-w-md space-y-1.5">
                  <FileCheck2 className="h-7 w-7 text-[#00875A] mx-auto" />
                  <p className="font-serif font-bold text-sm text-[#18181D]">Pre-seeded Sample Record</p>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    {docPreview.identityNote || 'Historical demo claim verified on file. Newly submitted claims display their exact uploaded PDF/image here.'}
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Immutable Audit Trail Modal */}
      {auditModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="icl-archive-audit-title"
          className="fixed inset-0 z-50 bg-black/45 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setAuditModal(null)}
        >
          <div
            className="bg-white rounded-3xl border border-[#EAE7DD] max-w-2xl w-full max-h-[80vh] overflow-hidden shadow-2xl flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-6 py-4 border-b border-[#EAE7DD] flex items-center justify-between">
              <div>
                <h2 id="icl-archive-audit-title" className="font-serif text-lg font-bold text-[#18181D]">
                  Audit History • {auditModal.workflowId}
                </h2>
                <p className="text-[11px] text-slate-500">Permanent read-only timeline saved with every claim action.</p>
              </div>
              <button
                type="button"
                onClick={() => setAuditModal(null)}
                aria-label="Close audit history"
                className="h-8 w-8 rounded-full hover:bg-[#F7F5EB] flex items-center justify-center cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="p-6 overflow-auto space-y-2.5 bg-[#FAFAF7]">
              {auditModal.loading ? (
                <p className="text-xs text-slate-500 text-center py-6">Loading audit trail...</p>
              ) : auditModal.error ? (
                <p className="text-xs text-[#991B1B] font-semibold text-center py-6">{auditModal.error}</p>
              ) : auditModal.events.length === 0 ? (
                <p className="text-xs text-slate-500 text-center py-6">No audit events recorded for this claim yet.</p>
              ) : (
                auditModal.events.map((ev) => (
                  <div key={ev.id} className="bg-white border border-[#EAE7DD] rounded-2xl p-3.5 text-xs">
                    <div className="flex items-center justify-between gap-2 font-mono text-[10px] text-slate-500">
                      <span className="font-bold text-[#18181D] uppercase">{ev.stage}</span>
                      <span>{ev.created_at}</span>
                    </div>
                    <p className="text-slate-700 mt-1 leading-relaxed">{ev.details}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </PortalShell>
  );
}
