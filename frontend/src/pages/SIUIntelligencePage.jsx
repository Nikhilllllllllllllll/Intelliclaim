import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ShieldAlert, Stethoscope, Building2, Users, ArrowRight, ArrowLeft, Fingerprint } from 'lucide-react';
import { PortalShell } from '../components/layout/PortalShell';
import { JargonTooltip } from '../components/common/JargonTooltip';
import { useAuth, API_BASE } from '../context/AuthContext';

export function SIUIntelligencePage() {
  const { apiFetch, loadQueueClaim } = useAuth();
  const navigate = useNavigate();
  const [intel, setIntel] = useState(null);
  const [loading, setLoading] = useState(true);

  const [errorMsg, setErrorMsg] = useState(null);

  useEffect(() => {
    let active = true;
    apiFetch(`${API_BASE}/hcx/siu/intelligence`)
      .then((r) => {
        if (!r.ok) throw new Error(`Unable to load intelligence report (HTTP ${r.status})`);
        return r.json();
      })
      .then((d) => {
        if (active && d && d.status === 'success') setIntel(d);
      })
      .catch((err) => {
        if (active) setErrorMsg(err.message || 'Unable to load fraud intelligence right now.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [apiFetch]);

  const handleInspect = async (wfId) => {
    setErrorMsg(null);
    const res = await loadQueueClaim(wfId);
    if (!res?.ok) {
      setErrorMsg(res?.error || 'Could not open that flagged claim right now.');
      return;
    }
    navigate('/forensic-lab');
  };

  return (
    <PortalShell>
      <div className="max-w-7xl mx-auto w-full px-6 md:px-10 py-7 space-y-5">
        <div>
          <button
            type="button"
            onClick={() => navigate('/queue')}
            className="px-4 py-2 rounded-full bg-white hover:bg-[#EAE7DD] border border-[#EAE7DD] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 shadow-sm cursor-pointer"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Claims Queue</span>
          </button>
        </div>

        {errorMsg && (
          <div className="bg-[#FFF2F1] border border-[#FACAC4] text-[#991B1B] text-xs font-semibold rounded-2xl px-4 py-3">
            {errorMsg}
          </div>
        )}
        <div className="bg-[#FFEFCC] border border-[#F5D07A] rounded-3xl p-7 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#925B00]">
              FRAUD PATTERNS & LINKED CLAIMS
            </span>
            <h1 className="font-serif text-3xl sm:text-4xl text-[#18181D] mt-1">
              Linked Claims & Fraud Patterns
            </h1>
            <p className="text-xs text-[#3F3F46] mt-1 max-w-2xl leading-relaxed">
              Checks saved claims across hospitals, doctors, and repeat bill prints to catch overbilling, suspended doctor licenses, or duplicate claims.
            </p>
          </div>
          <div className="flex gap-3">
            <div className="bg-white rounded-2xl px-4 py-3 border border-[#F5D07A]">
              <div className="text-[10px] font-bold uppercase text-slate-400">Flagged Cases</div>
              <div className="font-serif text-2xl font-bold text-[#D9383A]">{intel?.flagged_count ?? '—'}</div>
            </div>
            <div className="bg-white rounded-2xl px-4 py-3 border border-[#F5D07A]">
              <div className="text-[10px] font-bold uppercase text-slate-400">Bills Checked</div>
              <div className="font-serif text-2xl font-bold text-[#18181D]">{intel?.dedup_fingerprints_indexed ?? '—'}</div>
            </div>
          </div>
        </div>

        {loading ? (
          <div className="bg-white rounded-3xl p-10 text-center text-xs font-semibold text-slate-500 border border-[#EAE7DD]">
            Checking linked claims and doctor records...
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Doctors with Flagged Claims */}
            <div className="lg:col-span-6 bg-white rounded-3xl border border-[#EAE7DD] p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-serif text-xl font-bold text-[#18181D] flex items-center gap-2">
                  <Stethoscope className="h-5 w-5 text-[#C98200]" />
                  <span>Doctors with Flagged Claims (<JargonTooltip term="NMC" />)</span>
                </h2>
              </div>
              <div className="space-y-3">
                {(intel?.doctor_risk_rings || []).map((doc) => (
                  <div key={doc.doctor} className="bg-[#FAF8F4] rounded-2xl p-4 border border-[#EAE7DD] flex items-center justify-between gap-3">
                    <div>
                      <div className="font-serif font-bold text-sm text-[#18181D]">{doc.doctor}</div>
                      <div className="text-[11px] font-mono text-slate-500 mt-0.5">
                        {doc.total} claim(s) • Flagged: {doc.flagged} • Amount: ₹{Math.round(doc.exposure_inr).toLocaleString('en-IN')}
                      </div>
                    </div>
                    <span className={`px-3 py-1 rounded-full text-[11px] font-bold ${doc.flagged > 0 ? 'bg-[#FFF2F1] text-[#D9383A]' : 'bg-[#EBF7EE] text-[#00875A]'}`}>
                      {doc.flagged > 0 ? 'Needs Check' : 'Clean'}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Hospitals with Flagged Claims */}
            <div className="lg:col-span-6 bg-white rounded-3xl border border-[#EAE7DD] p-6 space-y-4">
              <h2 className="font-serif text-xl font-bold text-[#18181D] flex items-center gap-2">
                <Building2 className="h-5 w-5 text-[#C98200]" />
                <span>Hospitals with Flagged Claims (<JargonTooltip term="ROHINI" />)</span>
              </h2>
              <div className="space-y-3">
                {(intel?.hospital_risk_rings || []).map((h) => (
                  <div key={h.rohini_code} className="bg-[#FAF8F4] rounded-2xl p-4 border border-[#EAE7DD] flex items-center justify-between gap-3">
                    <div>
                      <div className="font-serif font-bold text-sm text-[#18181D]">{h.hospital_name}</div>
                      <div className="text-[11px] font-mono text-slate-500 mt-0.5">
                        ROHINI: {h.rohini_code} • Flagged: {h.flagged}/{h.total} • ₹{Math.round(h.exposure_inr).toLocaleString('en-IN')}
                      </div>
                    </div>
                    <span className={`px-3 py-1 rounded-full text-[11px] font-bold ${h.flagged > 0 ? 'bg-[#FFF8E6] text-[#B45309]' : 'bg-[#EBF7EE] text-[#00875A]'}`}>
                      {h.flagged > 0 ? 'Watch' : 'Verified'}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Same Patient with Multiple Claims */}
            {(intel?.multi_claim_patients || []).length > 0 && (
              <div className="lg:col-span-12 bg-white rounded-3xl border border-[#EAE7DD] p-6 space-y-3">
                <h2 className="font-serif text-xl font-bold text-[#18181D] flex items-center gap-2">
                  <Fingerprint className="h-5 w-5 text-[#D9383A]" />
                  <span>Same Patient with Multiple Claims</span>
                </h2>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {intel.multi_claim_patients.map((mp) => (
                    <div key={mp.patient_name} className="bg-[#FFF4F2] border border-[#FACAC4] rounded-2xl p-4 text-xs">
                      <div className="font-bold text-[#991B1B] flex items-center gap-1.5">
                        <Users className="h-4 w-4" /> {mp.patient_name} ({mp.claim_count} claims)
                      </div>
                      <div className="font-mono text-[11px] text-[#7F1D1D] mt-1">{mp.workflows.join(', ')}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Flagged Claims Jump List */}
            <div className="lg:col-span-12 bg-white rounded-3xl border border-[#EAE7DD] p-6 space-y-3">
              <h2 className="font-serif text-xl font-bold text-[#18181D] flex items-center gap-2">
                <ShieldAlert className="h-5 w-5 text-[#D9383A]" />
                <span>Flagged Claims Ready to Check</span>
              </h2>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {(intel?.flagged_claims || []).map((c) => (
                  <div key={c.workflow_id} className="bg-[#FAF8F4] rounded-2xl p-4 border border-[#EAE7DD] flex flex-col justify-between gap-3">
                    <div>
                      <div className="font-mono text-xs font-bold text-[#D9383A]">{c.workflow_id}</div>
                      <div className="font-serif font-bold text-base text-[#18181D]">{c.patient_name}</div>
                      <div className="text-[11px] text-slate-600">{c.hospital_name}</div>
                      <div className="text-[11px] text-[#991B1B] mt-1.5 font-medium line-clamp-2">{c.advisory}</div>
                    </div>
                    <button
                      onClick={() => handleInspect(c.workflow_id)}
                      className="w-full py-2 rounded-full bg-[#18181D] hover:bg-black text-white text-xs font-bold inline-flex items-center justify-center gap-1.5 cursor-pointer"
                    >
                      <span>Open in Fraud Lab</span>
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </PortalShell>
  );
}
