import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ShieldCheck, TrendingDown, Clock, AlertTriangle, Building2,
  Download, Users, ListChecks
} from 'lucide-react';
import { PortalShell } from '../components/layout/PortalShell';
import { JargonTooltip } from '../components/common/JargonTooltip';
import { useAuth, API_BASE } from '../context/AuthContext';

export function AnalyticsDashboardPage() {
  const { apiFetch, roleId } = useAuth();
  const [analytics, setAnalytics] = useState({
    total: 0,
    approved: 0,
    cuts_applied: 0,
    escalated: 0,
    queried: 0,
    statutory_savings_inr: 0,
    blocked_fraud_exposure_inr: 0,
    avg_execution_latency_ms: 0,
    sla_compliance_pct: 100.0,
    hospital_watchlist: [],
  });
  const [loadError, setLoadError] = useState(null);

  useEffect(() => {
    let active = true;
    apiFetch(`${API_BASE}/hcx/analytics/summary`)
      .then((r) => {
        if (!r.ok) throw new Error(`Unable to load summary (HTTP ${r.status})`);
        return r.json();
      })
      .then((data) => {
        if (active && data && data.status === 'success') {
          setAnalytics(data);
          setLoadError(null);
        }
      })
      .catch((err) => {
        if (active) setLoadError(err.message || 'Unable to load summary right now.');
      });
    return () => {
      active = false;
    };
  }, [apiFetch]);

  // Neutralize spreadsheet formula injection
  const safeCsvCell = (value) => {
    const str = String(value ?? '');
    const neutralized = /^[=+\-@\t\r]/.test(str) ? `'${str}` : str;
    return `"${neutralized.replace(/"/g, '""')}"`;
  };

  const handleExportCsv = () => {
    const rows = [
      ['ROHINI Code', 'Hospital Name', 'Claims', 'Flagged Claims', 'Clean Rate %', 'Total Deductions INR', 'Flag'],
      ...(analytics.hospital_watchlist || []).map((h) => [
        safeCsvCell(h.rohini_code),
        safeCsvCell(h.name),
        h.total_claims,
        h.flagged_claims,
        h.clean_rate,
        h.total_deductions,
        safeCsvCell(h.flag),
      ]),
    ];
    const csv = rows.map((r) => r.join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `IntelliClaim_Hospital_Summary_${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <PortalShell>
      <div className="max-w-7xl mx-auto w-full px-5 md:px-10 py-8 space-y-6 font-sans">
        {loadError && (
          <div className="bg-[#FFF2F1] border border-[#FACAC4] text-[#991B1B] text-xs font-semibold rounded-2xl px-4 py-3">
            {loadError}
          </div>
        )}

        {/* Clean Hero Banner */}
        <section
          className="rounded-3xl p-7 sm:p-8 text-white grid grid-cols-1 lg:grid-cols-12 gap-6 items-center"
          style={{ backgroundColor: '#05404A' }}
        >
          <div className="lg:col-span-8 space-y-3">
            <span className="inline-block px-3 py-1 rounded-full bg-white/15 text-[10px] font-bold uppercase tracking-wider">
              Admin Overview
            </span>
            <h1 className="font-serif text-3xl sm:text-4xl font-normal">
              Claims & Savings Overview
            </h1>
            <p className="text-sm text-white/80 max-w-xl leading-relaxed">
              Live summary across {analytics.total} tracked claims: 1-hour decision speed, room-rent and tariff savings, and blocked fraud.
            </p>
            <div className="flex flex-wrap gap-2.5 pt-1">
              <button
                type="button"
                onClick={handleExportCsv}
                className="px-4 py-2.5 rounded-full bg-white text-[#05404A] hover:bg-[#E7F6F6] text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer"
              >
                <Download className="h-3.5 w-3.5" />
                <span>Export CSV</span>
              </button>
              {roleId === 'admin' && (
                <Link
                  to="/admin"
                  className="px-4 py-2.5 rounded-full bg-white/15 hover:bg-white/25 text-white text-xs font-bold inline-flex items-center gap-1.5"
                >
                  <Users className="h-3.5 w-3.5" />
                  <span>Users & Registries</span>
                </Link>
              )}
              <Link
                to="/queue"
                className="px-4 py-2.5 rounded-full bg-white/15 hover:bg-white/25 text-white text-xs font-bold inline-flex items-center gap-1.5"
              >
                <ListChecks className="h-3.5 w-3.5" />
                <span>View All Claims</span>
              </Link>
            </div>
          </div>

          <div className="lg:col-span-4 bg-white/10 rounded-2xl p-5 border border-white/15 space-y-1">
            <div className="text-xs text-white/75">Average Check Speed</div>
            <div className="font-serif text-4xl font-bold">{analytics.avg_execution_latency_ms} ms</div>
            <div className="text-[11px] text-[#A7F3D0] font-semibold">
              {analytics.sla_compliance_pct}% within 1-hour goal (<JargonTooltip term="IRDAI" darkBg />)
            </div>
          </div>
        </section>

        {/* 4 Summary Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white rounded-2xl p-6 border border-[#EAE7DD] space-y-1">
            <div className="flex items-center justify-between text-xs font-bold text-[#05404A]">
              <span>Room & Tariff Savings</span>
              <TrendingDown className="h-4 w-4" />
            </div>
            <div className="font-serif text-3xl font-bold text-[#18181D]">
              ₹{Math.round(analytics.statutory_savings_inr).toLocaleString('en-IN')}
            </div>
            <p className="text-xs text-slate-500">
              Across {analytics.cuts_applied} claim(s) with cuts applied
            </p>
          </div>

          <div className="bg-white rounded-2xl p-6 border border-[#EAE7DD] space-y-1">
            <div className="flex items-center justify-between text-xs font-bold text-[#D9383A]">
              <span>Blocked Fraud Amount</span>
              <AlertTriangle className="h-4 w-4" />
            </div>
            <div className="font-serif text-3xl font-bold text-[#18181D]">
              ₹{Math.round(analytics.blocked_fraud_exposure_inr).toLocaleString('en-IN')}
            </div>
            <p className="text-xs text-slate-500">
              {analytics.escalated} flagged / rejected claim(s)
            </p>
          </div>

          <div className="bg-white rounded-2xl p-6 border border-[#EAE7DD] space-y-1">
            <div className="flex items-center justify-between text-xs font-bold text-[#00875A]">
              <span>Approved Claims</span>
              <ShieldCheck className="h-4 w-4" />
            </div>
            <div className="font-serif text-3xl font-bold text-[#18181D]">{analytics.approved}</div>
            <p className="text-xs text-slate-500">Cleared cleanly with vouchers</p>
          </div>

          <div className="bg-white rounded-2xl p-6 border border-[#EAE7DD] space-y-1">
            <div className="flex items-center justify-between text-xs font-bold text-[#4F50FF]">
              <span>1-Hour Goal Met</span>
              <Clock className="h-4 w-4" />
            </div>
            <div className="font-serif text-3xl font-bold text-[#18181D]">{analytics.sla_compliance_pct}%</div>
            <p className="text-xs text-slate-500">Active claims inside <JargonTooltip term="SLA" /></p>
          </div>
        </div>

        {/* Hospital Performance */}
        <div className="bg-white rounded-3xl border border-[#EAE7DD] p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Building2 className="h-5 w-5 text-[#05404A]" />
              <h2 className="font-serif text-xl font-bold text-[#18181D]">
                Hospital Performance (<JargonTooltip term="ROHINI" />)
              </h2>
            </div>
            <span className="text-xs text-slate-400 font-semibold">Live Data</span>
          </div>

          <div className="space-y-3">
            {analytics.hospital_watchlist.length === 0 ? (
              <div className="text-xs text-slate-400 py-4">Loading hospital summary...</div>
            ) : (
              analytics.hospital_watchlist.map((h) => (
                <div key={h.rohini_code} className="bg-[#F7F5EB] rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div>
                    <div className="font-serif font-bold text-base text-[#18181D]">{h.name}</div>
                    <div className="font-mono text-xs text-slate-500 mt-0.5">
                      ROHINI: {h.rohini_code} • {h.total_claims} claim(s) • {h.flag}
                    </div>
                  </div>
                  <div className="flex items-center gap-3 min-w-[200px]">
                    <div className="flex-1 h-2 rounded-full bg-white overflow-hidden">
                      <div
                        className={`h-full rounded-full ${h.clean_rate >= 75 ? 'bg-[#00875A]' : 'bg-[#D9383A]'}`}
                        style={{ width: `${h.clean_rate}%` }}
                      />
                    </div>
                    <span className="font-mono text-xs font-bold text-[#18181D]">{h.clean_rate}% Clean</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </PortalShell>
  );
}
