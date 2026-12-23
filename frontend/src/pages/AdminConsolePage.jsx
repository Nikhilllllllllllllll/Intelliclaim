import React, { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Users, Database, ScrollText, ShieldCheck, KeyRound, PlusCircle,
  CheckCircle2, ArrowLeft, AlertTriangle
} from 'lucide-react';
import { PortalShell } from '../components/layout/PortalShell';
import { useAuth, API_BASE } from '../context/AuthContext';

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

export function AdminConsolePage() {
  const { apiFetch, userProfile } = useAuth();
  const [tab, setTab] = useState('users'); // 'users' | 'registries' | 'audit'
  const [users, setUsers] = useState([]);
  const [registries, setRegistries] = useState({ doctors: [], hospitals: [], cghs_tariffs: {} });
  const [auditEvents, setAuditEvents] = useState([]);
  const [notice, setNotice] = useState(null);
  const [busyKey, setBusyKey] = useState(null);

  // Password reset modal inline state
  const [resetUserId, setResetUserId] = useState(null);
  const [newPassword, setNewPassword] = useState('');

  // Quick Add Registry Forms
  const [newDoc, setNewDoc] = useState({ nmc_number: '', doctor_name: '', state: 'Tamil Nadu', specialty: 'General Surgery', is_active: true });
  const [newHosp, setNewHosp] = useState({ rohini_code: '', name: '', city: 'Chennai', state: 'Tamil Nadu', active_network: true });

  const loadAll = useCallback(async () => {
    try {
      const [uRes, rRes, aRes] = await Promise.all([
        apiFetch(`${API_BASE}/admin/users`),
        apiFetch(`${API_BASE}/admin/registries`),
        apiFetch(`${API_BASE}/admin/audit-logs`),
      ]);
      const errors = [];
      if (uRes.ok) {
        const uData = await uRes.json();
        setUsers(uData.users || []);
      } else {
        const d = await uRes.json().catch(() => ({}));
        errors.push(d.detail || `Users HTTP ${uRes.status}`);
      }
      if (rRes.ok) {
        const rData = await rRes.json();
        setRegistries({
          doctors: rData.doctors || [],
          hospitals: rData.hospitals || [],
          cghs_tariffs: rData.cghs_tariffs || {},
        });
      } else {
        const d = await rRes.json().catch(() => ({}));
        errors.push(d.detail || `Registries HTTP ${rRes.status}`);
      }
      if (aRes.ok) {
        const aData = await aRes.json();
        setAuditEvents(aData.events || []);
      } else {
        const d = await aRes.json().catch(() => ({}));
        errors.push(d.detail || `Audit logs HTTP ${aRes.status}`);
      }
      if (errors.length > 0) {
        setNotice({ type: 'error', text: `Some admin data could not be loaded: ${errors.join('; ')}` });
      }
    } catch (err) {
      setNotice({ type: 'error', text: err.message || 'Could not load admin settings right now.' });
    }
  }, [apiFetch]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleToggleUser = async (userId) => {
    if (busyKey) return;
    setBusyKey(`user:${userId}`);
    setNotice(null);
    try {
      const res = await apiFetch(`${API_BASE}/admin/users/${encodeURIComponent(userId)}/toggle-active`, { method: 'POST' });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice({ type: 'error', text: d.detail || `Unable to update account (HTTP ${res.status})` });
        return;
      }
      setNotice({ type: 'success', text: `Account ${userId} updated (${d.user.is_active ? 'Active' : 'Suspended'}).` });
      await loadAll();
    } catch (err) {
      setNotice({ type: 'error', text: err.message || 'Account update failed.' });
    } finally {
      setBusyKey(null);
    }
  };

  const handlePasswordRotate = async (e) => {
    e.preventDefault();
    if (!resetUserId || busyKey) return;
    setBusyKey(`pw:${resetUserId}`);
    setNotice(null);
    try {
      const res = await apiFetch(`${API_BASE}/admin/users/${encodeURIComponent(resetUserId)}/reset-password`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ new_password: newPassword }),
      });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice({ type: 'error', text: d.detail || `Password reset failed (HTTP ${res.status})` });
        return;
      }
      setNotice({ type: 'success', text: d.message });
      setResetUserId(null);
      setNewPassword('');
    } catch (err) {
      setNotice({ type: 'error', text: err.message || 'Password reset failed.' });
    } finally {
      setBusyKey(null);
    }
  };

  const handleSaveDoctor = async (e) => {
    e.preventDefault();
    if (busyKey) return;
    setBusyKey('save:doctor');
    setNotice(null);
    try {
      const res = await apiFetch(`${API_BASE}/admin/registries/doctor`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newDoc),
      });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice({ type: 'error', text: d.detail || `Failed to save doctor (HTTP ${res.status})` });
        return;
      }
      setNotice({ type: 'success', text: `NMC practitioner ${newDoc.nmc_number} saved.` });
      setNewDoc({ nmc_number: '', doctor_name: '', state: 'Tamil Nadu', specialty: 'General Surgery', is_active: true });
      await loadAll();
    } catch (err) {
      setNotice({ type: 'error', text: err.message || 'Unable to save NMC practitioner.' });
    } finally {
      setBusyKey(null);
    }
  };

  const handleToggleDoctor = async (doc) => {
    if (busyKey) return;
    setBusyKey(`doc:${doc.nmc_number}`);
    setNotice(null);
    try {
      const res = await apiFetch(`${API_BASE}/admin/registries/doctor`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...doc, is_active: !doc.is_active }),
      });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice({ type: 'error', text: d.detail || `Doctor status update failed (HTTP ${res.status})` });
        return;
      }
      setNotice({ type: 'success', text: `Doctor ${doc.nmc_number} marked ${!doc.is_active ? 'Active' : 'Suspended'}.` });
      await loadAll();
    } catch (err) {
      setNotice({ type: 'error', text: err.message || 'Unable to update doctor status.' });
    } finally {
      setBusyKey(null);
    }
  };

  const handleSaveHospital = async (e) => {
    e.preventDefault();
    if (busyKey) return;
    setBusyKey('save:hospital');
    setNotice(null);
    try {
      const res = await apiFetch(`${API_BASE}/admin/registries/hospital`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...newHosp,
          hospital_type: 'NABH_TERTIARY',
          empanelment_status: newHosp.active_network ? 'ACTIVE' : 'NOT_EMPANELLED',
        }),
      });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice({ type: 'error', text: d.detail || `Failed to save hospital (HTTP ${res.status})` });
        return;
      }
      setNotice({ type: 'success', text: `ROHINI hospital ${newHosp.rohini_code} saved.` });
      setNewHosp({ rohini_code: '', name: '', city: 'Chennai', state: 'Tamil Nadu', active_network: true });
      await loadAll();
    } catch (err) {
      setNotice({ type: 'error', text: err.message || 'Unable to save ROHINI hospital.' });
    } finally {
      setBusyKey(null);
    }
  };

  const handleToggleHospital = async (h) => {
    if (busyKey) return;
    setBusyKey(`hosp:${h.rohini_code}`);
    setNotice(null);
    try {
      const nextActive = !h.active_network;
      const res = await apiFetch(`${API_BASE}/admin/registries/hospital`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          rohini_code: h.rohini_code,
          name: h.name,
          city: h.city || 'Unknown',
          state: h.state || 'Unknown',
          hospital_type: h.hospital_type || 'GENERAL',
          active_network: nextActive,
          empanelment_status: nextActive ? 'ACTIVE' : 'SUSPENDED',
        }),
      });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice({ type: 'error', text: d.detail || `Hospital status update failed (HTTP ${res.status})` });
        return;
      }
      setNotice({ type: 'success', text: `Hospital ${h.rohini_code} marked ${nextActive ? 'Empanelled' : 'Suspended'}.` });
      await loadAll();
    } catch (err) {
      setNotice({ type: 'error', text: err.message || 'Unable to update hospital status.' });
    } finally {
      setBusyKey(null);
    }
  };

  const [cghsSearch, setCghsSearch] = useState('');
  const [cghsForm, setCghsForm] = useState({
    procedure_key: '',
    code: '',
    description: '',
    cghs_rate_nabh: '',
    cghs_rate_non_nabh: '',
    category: 'Surgical',
  });

  const cghsEntries = Object.entries(registries.cghs_tariffs || {}).filter(([key, val]) => {
    const q = cghsSearch.trim().toLowerCase();
    if (!q) return true;
    return (
      key.toLowerCase().includes(q) ||
      String(val?.code || '').toLowerCase().includes(q) ||
      String(val?.description || '').toLowerCase().includes(q) ||
      String(val?.category || '').toLowerCase().includes(q)
    );
  });

  const handleSaveCghs = async (e) => {
    e.preventDefault();
    if (busyKey) return;
    setBusyKey('save:cghs');
    setNotice(null);
    try {
      const res = await apiFetch(`${API_BASE}/admin/registries/cghs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          procedure_key: cghsForm.procedure_key.trim(),
          code: cghsForm.code.trim(),
          description: cghsForm.description.trim(),
          cghs_rate_nabh: Number(cghsForm.cghs_rate_nabh),
          cghs_rate_non_nabh: Number(cghsForm.cghs_rate_non_nabh),
          category: cghsForm.category.trim() || 'General',
        }),
      });
      const d = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice({ type: 'error', text: d.detail || `CGHS tariff save failed (HTTP ${res.status})` });
        return;
      }
      setNotice({ type: 'success', text: `CGHS benchmark ${d.procedure_key} saved.` });
      setCghsForm({
        procedure_key: '',
        code: '',
        description: '',
        cghs_rate_nabh: '',
        cghs_rate_non_nabh: '',
        category: 'Surgical',
      });
      await loadAll();
    } catch (err) {
      setNotice({ type: 'error', text: err.message || 'Unable to save CGHS rate.' });
    } finally {
      setBusyKey(null);
    }
  };

  return (
    <PortalShell>
      <div className="max-w-7xl mx-auto w-full px-5 md:px-10 py-7 space-y-5 font-sans">
        {/* Back button positioned above the banner */}
        <div>
          <Link
            to="/analytics"
            className="px-4 py-2 rounded-full bg-white hover:bg-[#EAE7DD] border border-[#EAE7DD] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 shadow-sm whitespace-nowrap"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Overview</span>
          </Link>
        </div>

        {/* Teal Header with Single-Row Tabs */}
        <div className="bg-[#05404A] text-white rounded-3xl p-6 sm:p-7 flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div className="space-y-2">
            <span className="text-[10px] font-bold uppercase tracking-wider px-3 py-1 rounded-full bg-white/15 inline-block">
              Admin Settings & Records
            </span>
            <h1 className="font-serif text-3xl sm:text-4xl">Staff, Registries & Activity Log</h1>
            <p className="text-xs text-white/80 max-w-xl leading-relaxed">
              Manage staff logins, doctor and hospital lists, government reference rates, and view saved claim actions.
            </p>
          </div>
          <div className="flex items-center gap-1.5 bg-white/10 p-1.5 rounded-full overflow-x-auto shrink-0 self-start lg:self-center">
            {[
              { id: 'users', label: `Staff Accounts (${users.length})`, icon: Users },
              { id: 'registries', label: 'Registries & Rates', icon: Database },
              { id: 'audit', label: `Activity Log (${auditEvents.length})`, icon: ScrollText },
            ].map((t) => {
              const Icon = t.icon;
              return (
                <button
                  key={t.id}
                  onClick={() => setTab(t.id)}
                  className={`px-4 py-2 rounded-full text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer transition-all whitespace-nowrap ${
                    tab === t.id ? 'bg-white text-[#05404A]' : 'text-white/85 hover:bg-white/10'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" />
                  <span>{t.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {notice && (
          <div className={`rounded-2xl p-4 text-xs font-semibold border flex items-center gap-2 ${notice.type === 'success' ? 'bg-[#EBF7EE] border-[#BDE8C6] text-[#00875A]' : 'bg-[#FFF2F1] border-[#FACAC4] text-[#991B1B]'}`}>
            {notice.type === 'success' ? (
              <CheckCircle2 className="h-4 w-4 shrink-0" />
            ) : (
              <AlertTriangle className="h-4 w-4 shrink-0" />
            )}
            <span>{notice.text}</span>
          </div>
        )}

        {/* TAB 1: USERS */}
        {tab === 'users' && (
          <div className="space-y-4">
            <div className="bg-white rounded-3xl border border-[#EAE7DD] overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="bg-[#FAFAF7] border-b border-[#EAE7DD] text-[11px] font-bold uppercase text-slate-400">
                      <th className="py-3.5 px-5">User ID</th>
                      <th className="py-3.5 px-5">Name & Role</th>
                      <th className="py-3.5 px-5">Email & Hospital ID</th>
                      <th className="py-3.5 px-5">Status</th>
                      <th className="py-3.5 px-5 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F2EFE8]">
                    {users.map((u) => (
                      <tr key={u.user_id}>
                        <td className="py-4 px-5 font-mono font-bold text-[#18181D]">{u.user_id}</td>
                        <td className="py-4 px-5">
                          <div className="font-serif font-bold text-sm text-[#18181D]">{u.persona_name}</div>
                          <div className="text-[11px] text-slate-500 uppercase font-bold">{u.role} • {u.persona_title}</div>
                        </td>
                        <td className="py-4 px-5 font-mono">
                          <div>{u.email}</div>
                          {u.rohini_code && <div className="text-[11px] text-[#05404A]">ROHINI: {u.rohini_code}</div>}
                        </td>
                        <td className="py-4 px-5">
                          <span className={`px-2.5 py-1 rounded-full text-[11px] font-bold ${u.is_active ? 'bg-[#EBF7EE] text-[#00875A]' : 'bg-[#FFF2F1] text-[#D9383A]'}`}>
                            {u.is_active ? 'Active' : 'Suspended'}
                          </span>
                        </td>
                        <td className="py-4 px-5 text-right space-x-2">
                          <button
                            type="button"
                            disabled={Boolean(busyKey)}
                            onClick={() => setResetUserId(u.user_id)}
                            className="px-3 py-1.5 rounded-full border border-[#DCD8CD] hover:bg-[#F7F5EB] text-[11px] font-bold inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
                          >
                            <KeyRound className="h-3 w-3" /> Reset Password
                          </button>
                          {u.user_id !== userProfile?.user_id && (
                            <button
                              type="button"
                              disabled={Boolean(busyKey)}
                              onClick={() => handleToggleUser(u.user_id)}
                              className="px-3 py-1.5 rounded-full bg-[#05404A] hover:bg-[#032D35] text-white text-[11px] font-bold cursor-pointer disabled:opacity-50"
                            >
                              {busyKey === `user:${u.user_id}` ? 'Updating...' : u.is_active ? 'Suspend' : 'Activate'}
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {resetUserId && (
              <form onSubmit={handlePasswordRotate} className="bg-white rounded-2xl border border-[#05404A] p-5 flex flex-col sm:flex-row items-end gap-3">
                <div className="flex-1 w-full">
                  <label htmlFor="admin-reset-password" className="block text-xs font-bold text-[#18181D] mb-1">
                    New Password for {resetUserId} (12+ chars, upper/lower/number)
                  </label>
                  <input
                    id="admin-reset-password"
                    type="password"
                    required
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Enter new strong password"
                    className="w-full px-3.5 py-2 rounded-xl border border-[#DCD8CD] text-xs"
                  />
                </div>
                <button
                  type="submit"
                  disabled={Boolean(busyKey)}
                  className="px-5 py-2.5 rounded-full bg-[#05404A] text-white text-xs font-bold cursor-pointer disabled:opacity-50"
                >
                  {busyKey === `pw:${resetUserId}` ? 'Saving...' : 'Save Password'}
                </button>
                <button
                  type="button"
                  disabled={Boolean(busyKey)}
                  onClick={() => setResetUserId(null)}
                  className="px-4 py-2.5 rounded-full border border-[#DCD8CD] text-xs font-bold cursor-pointer disabled:opacity-50"
                >
                  Cancel
                </button>
              </form>
            )}
          </div>
        )}

        {/* TAB 2: REGISTRIES */}
        {tab === 'registries' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Doctors */}
            <div className="bg-white rounded-3xl border border-[#EAE7DD] p-6 space-y-4">
              <h2 className="font-serif text-xl font-bold text-[#18181D]">Doctors List (NMC)</h2>
              <form onSubmit={handleSaveDoctor} className="grid grid-cols-2 gap-2.5 text-xs bg-[#FAF8F4] p-4 rounded-2xl border border-[#EAE7DD]">
                <input aria-label="NMC registration number" required placeholder="NMC ID (e.g. 99201-DL)" value={newDoc.nmc_number} onChange={(e) => setNewDoc({ ...newDoc, nmc_number: e.target.value })} className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white" />
                <input aria-label="Doctor full name" required placeholder="Doctor Full Name" value={newDoc.doctor_name} onChange={(e) => setNewDoc({ ...newDoc, doctor_name: e.target.value })} className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white" />
                <input aria-label="Doctor specialty" placeholder="Specialty" value={newDoc.specialty} onChange={(e) => setNewDoc({ ...newDoc, specialty: e.target.value })} className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white" />
                <button
                  type="submit"
                  disabled={Boolean(busyKey)}
                  className="px-4 py-2 rounded-full bg-[#05404A] text-white font-bold inline-flex items-center justify-center gap-1 cursor-pointer disabled:opacity-50"
                >
                  <PlusCircle className="h-3.5 w-3.5" /> {busyKey === 'save:doctor' ? 'Saving...' : 'Add / Update NMC'}
                </button>
              </form>
              <div className="space-y-2 max-h-80 overflow-y-auto">
                {registries.doctors.map((d) => (
                  <div key={d.nmc_number} className="bg-[#F7F5EB] rounded-xl p-3 flex items-center justify-between text-xs">
                    <div>
                      <span className="font-mono font-bold text-[#18181D]">{d.nmc_number}</span> • <span className="font-semibold">{d.doctor_name}</span>
                      <span className="block text-[11px] text-slate-500">{d.specialty} ({d.state})</span>
                    </div>
                    <button
                      type="button"
                      disabled={Boolean(busyKey)}
                      onClick={() => handleToggleDoctor(d)}
                      className={`px-3 py-1 rounded-full text-[11px] font-bold cursor-pointer disabled:opacity-50 ${d.is_active ? 'bg-[#EBF7EE] text-[#00875A]' : 'bg-[#FFF2F1] text-[#D9383A]'}`}
                    >
                      {busyKey === `doc:${d.nmc_number}` ? 'Saving...' : d.is_active ? 'Active' : 'Suspended'}
                    </button>
                  </div>
                ))}
              </div>
            </div>

            {/* Hospitals */}
            <div className="bg-white rounded-3xl border border-[#EAE7DD] p-6 space-y-4">
              <h2 className="font-serif text-xl font-bold text-[#18181D]">Network Hospitals (ROHINI)</h2>
              <form onSubmit={handleSaveHospital} className="grid grid-cols-2 gap-2.5 text-xs bg-[#FAF8F4] p-4 rounded-2xl border border-[#EAE7DD]">
                <input aria-label="13-digit ROHINI hospital code" required placeholder="13-digit ROHINI Code" value={newHosp.rohini_code} onChange={(e) => setNewHosp({ ...newHosp, rohini_code: e.target.value })} className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white" />
                <input aria-label="Hospital name" required placeholder="Hospital Name" value={newHosp.name} onChange={(e) => setNewHosp({ ...newHosp, name: e.target.value })} className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white" />
                <input aria-label="Hospital city" placeholder="City" value={newHosp.city} onChange={(e) => setNewHosp({ ...newHosp, city: e.target.value })} className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white" />
                <button
                  type="submit"
                  disabled={Boolean(busyKey)}
                  className="px-4 py-2 rounded-full bg-[#05404A] text-white font-bold inline-flex items-center justify-center gap-1 cursor-pointer disabled:opacity-50"
                >
                  <PlusCircle className="h-3.5 w-3.5" /> {busyKey === 'save:hospital' ? 'Saving...' : 'Add / Update ROHINI'}
                </button>
              </form>
              <div className="space-y-2 max-h-80 overflow-y-auto">
                {registries.hospitals.map((h) => (
                  <div key={h.rohini_code} className="bg-[#F7F5EB] rounded-xl p-3 flex items-center justify-between text-xs">
                    <div>
                      <span className="font-mono font-bold text-[#18181D]">{h.rohini_code}</span> • <span className="font-semibold">{h.name}</span>
                      <span className="block text-[11px] text-slate-500">{h.city}, {h.state} • {h.empanelment_status}</span>
                    </div>
                    <button
                      type="button"
                      disabled={Boolean(busyKey)}
                      onClick={() => handleToggleHospital(h)}
                      className={`px-3 py-1 rounded-full text-[11px] font-bold cursor-pointer disabled:opacity-50 ${h.active_network ? 'bg-[#EBF7EE] text-[#00875A]' : 'bg-[#FFF2F1] text-[#D9383A]'}`}
                    >
                      {busyKey === `hosp:${h.rohini_code}` ? 'Saving...' : h.active_network ? 'Empanelled' : 'Suspended'}
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="lg:col-span-2 bg-white rounded-3xl border border-[#EAE7DD] p-6 space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="font-serif text-xl text-[#18181D] flex items-center gap-2">
                    <Database className="h-4 w-4 text-[#05404A]" />
                    <span>Reference Rates (CGHS) — {Object.keys(registries.cghs_tariffs || {}).length} items</span>
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Government benchmark ceiling rates used for automatic line-item price checks across claims.
                  </p>
                </div>
                <input
                  type="text"
                  value={cghsSearch}
                  onChange={(e) => setCghsSearch(e.target.value)}
                  placeholder="Search CGHS code, procedure, category..."
                  className="px-3.5 py-2 rounded-xl border border-[#DCD8CD] text-xs w-full sm:w-72"
                />
              </div>

              <form onSubmit={handleSaveCghs} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-2.5 bg-[#FAFAF7] p-4 rounded-2xl border border-[#EAE7DD]">
                <input
                  type="text"
                  required
                  value={cghsForm.procedure_key}
                  onChange={(e) => setCghsForm({ ...cghsForm, procedure_key: e.target.value })}
                  placeholder="Key (e.g. appendectomy)"
                  className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white text-xs"
                />
                <input
                  type="text"
                  required
                  value={cghsForm.code}
                  onChange={(e) => setCghsForm({ ...cghsForm, code: e.target.value })}
                  placeholder="Code (e.g. CGHS-S01)"
                  className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white text-xs"
                />
                <input
                  type="text"
                  required
                  value={cghsForm.description}
                  onChange={(e) => setCghsForm({ ...cghsForm, description: e.target.value })}
                  placeholder="Procedure description"
                  className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white text-xs lg:col-span-2"
                />
                <input
                  type="text"
                  required
                  value={cghsForm.category}
                  onChange={(e) => setCghsForm({ ...cghsForm, category: e.target.value })}
                  placeholder="Category (e.g. Surgical)"
                  className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white text-xs"
                />
                <input
                  type="number"
                  required
                  min="1"
                  step="0.01"
                  value={cghsForm.cghs_rate_nabh}
                  onChange={(e) => setCghsForm({ ...cghsForm, cghs_rate_nabh: e.target.value })}
                  placeholder="NABH Rate (INR)"
                  className="px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white text-xs"
                />
                <div className="sm:col-span-2 lg:col-span-6 flex flex-wrap items-center justify-end gap-2">
                  <input
                    type="number"
                    required
                    min="1"
                    step="0.01"
                    value={cghsForm.cghs_rate_non_nabh}
                    onChange={(e) => setCghsForm({ ...cghsForm, cghs_rate_non_nabh: e.target.value })}
                    placeholder="Non-NABH Rate (INR)"
                    className="w-full sm:w-44 px-3 py-2 rounded-xl border border-[#DCD8CD] bg-white text-xs"
                  />
                  {cghsForm.procedure_key && (
                    <button
                      type="button"
                      onClick={() =>
                        setCghsForm({
                          procedure_key: '',
                          code: '',
                          description: '',
                          cghs_rate_nabh: '',
                          cghs_rate_non_nabh: '',
                          category: 'Surgical',
                        })
                      }
                      className="px-3.5 py-2 rounded-full border border-[#DCD8CD] bg-white hover:bg-[#F7F5EB] text-xs font-bold cursor-pointer"
                    >
                      Clear
                    </button>
                  )}
                  <button
                    type="submit"
                    disabled={Boolean(busyKey)}
                    className="px-4 py-2 rounded-full bg-[#05404A] hover:bg-[#032D35] text-white text-xs font-bold shrink-0 inline-flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <PlusCircle className="h-3.5 w-3.5" />
                    <span>{busyKey === 'save:cghs' ? 'Saving...' : 'Save CGHS Rate'}</span>
                  </button>
                </div>
              </form>

              <div className="max-h-80 overflow-y-auto border border-[#EAE7DD] rounded-2xl">
                <table className="w-full text-left text-xs border-collapse">
                  <thead className="sticky top-0 bg-[#FAFAF7] border-b border-[#EAE7DD] text-[11px] font-bold uppercase text-slate-400">
                    <tr>
                      <th className="py-3 px-4">Code & Key</th>
                      <th className="py-3 px-4">Procedure & Category</th>
                      <th className="py-3 px-4">NABH Rate</th>
                      <th className="py-3 px-4">Non-NABH Rate</th>
                      <th className="py-3 px-4 text-right">Edit</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#F2EFE8]">
                    {cghsEntries.map(([key, item]) => (
                      <tr key={key} className="hover:bg-[#FAFAF7]/70">
                        <td className="py-3 px-4 font-mono">
                          <div className="font-bold text-[#18181D]">{item.code}</div>
                          <div className="text-[11px] text-slate-500">{key}</div>
                        </td>
                        <td className="py-3 px-4">
                          <div className="font-semibold text-[#18181D]">{item.description}</div>
                          <div className="text-[11px] text-slate-500 uppercase">{item.category}</div>
                        </td>
                        <td className="py-3 px-4 font-mono font-bold text-[#05404A]">
                          ₹{Number(item.cghs_rate_nabh || 0).toLocaleString('en-IN')}
                        </td>
                        <td className="py-3 px-4 font-mono text-slate-700">
                          ₹{Number(item.cghs_rate_non_nabh || 0).toLocaleString('en-IN')}
                        </td>
                        <td className="py-3 px-4 text-right">
                          <button
                            type="button"
                            onClick={() =>
                              setCghsForm({
                                procedure_key: key,
                                code: item.code || '',
                                description: item.description || '',
                                cghs_rate_nabh: String(item.cghs_rate_nabh || ''),
                                cghs_rate_non_nabh: String(item.cghs_rate_non_nabh || ''),
                                category: item.category || 'General',
                              })
                            }
                            className="px-3 py-1 rounded-full border border-[#DCD8CD] hover:bg-[#F7F5EB] text-[11px] font-bold cursor-pointer"
                          >
                            Edit Rate
                          </button>
                        </td>
                      </tr>
                    ))}
                    {cghsEntries.length === 0 && (
                      <tr>
                        <td colSpan={5} className="py-6 px-4 text-center text-slate-500">
                          No CGHS tariff procedures match your filter.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* TAB 3: GLOBAL AUDIT LEDGER */}
        {tab === 'audit' && (
          <div className="bg-white rounded-3xl border border-[#EAE7DD] overflow-hidden">
            <div className="px-6 py-4 border-b border-[#EAE7DD] flex items-center justify-between">
              <span className="font-serif text-xl font-bold text-[#18181D]">Recent System Activity</span>
              <span className="text-xs text-[#00875A] font-semibold inline-flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5" /> Saved & Locked
              </span>
            </div>
            <div className="overflow-x-auto max-h-[520px]">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-[#FAFAF7] border-b border-[#EAE7DD] text-[11px] font-bold uppercase text-slate-400">
                    <th className="py-3 px-5">Time</th>
                    <th className="py-3 px-5">Claim Ref No.</th>
                    <th className="py-3 px-5">Action</th>
                    <th className="py-3 px-5">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F2EFE8]">
                  {auditEvents.map((ev) => (
                    <tr key={ev.id}>
                      <td className="py-3 px-5 font-mono text-[11px] text-slate-500 whitespace-nowrap">{ev.created_at}</td>
                      <td className="py-3 px-5 font-mono font-bold text-[#18181D]">{ev.workflow_id}</td>
                      <td className="py-3 px-5">
                        <span className="px-2.5 py-0.5 rounded-full bg-[#E7F6F6] text-[#05404A] font-bold text-[10px] whitespace-nowrap">
                          {friendlyStage(ev.stage)}
                        </span>
                      </td>
                      <td className="py-3 px-5 text-[#3F3F46]">{ev.details}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </PortalShell>
  );
}
