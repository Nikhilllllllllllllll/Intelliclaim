import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import { ROLE_CONFIG } from '../config/roles';

const AuthContext = createContext(null);

export const API_BASE = import.meta.env.VITE_API_BASE || '/api/v1';

export function AuthProvider({ children }) {
  const [userProfile, setUserProfile] = useState(null);
  const [roleId, setRoleId] = useState(() => localStorage.getItem('intelliclaim_role') || 'officer');
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [authLoading, setAuthLoading] = useState(true);
  const [hasSeenOnboarding, setHasSeenOnboarding] = useState(() => localStorage.getItem('intelliclaim_onboarded') === 'true');
  const [loginModalOpen, setLoginModalOpen] = useState(false);
  const [loginPreferredRole, setLoginPreferredRole] = useState('officer');

  const openLoginModal = useCallback((preferredRole) => {
    if (preferredRole && ROLE_CONFIG[preferredRole]) {
      setLoginPreferredRole(preferredRole);
    }
    setLoginModalOpen(true);
  }, []);

  const closeLoginModal = useCallback(() => {
    setLoginModalOpen(false);
  }, []);

  // Shared active workspace claim state across Queue, Workspace & Forensic Lab
  const [selectedPresetId, setSelectedPresetId] = useState('');
  const [activeInboxClaim, setActiveInboxClaim] = useState(null);
  const [presets, setPresets] = useState([]);
  const [claimData, setClaimData] = useState(null);
  const [forensicResult, setForensicResult] = useState(null);
  const [lineItemsData, setLineItemsData] = useState(null);
  const [adjudicationData, setAdjudicationData] = useState(null);
  const [validationData, setValidationData] = useState(null);
  const [claimLoading, setClaimLoading] = useState(false);

  const activeRole = ROLE_CONFIG[roleId] || ROLE_CONFIG.officer;
  const loadRequestIdRef = useRef(0);
  const isAuthenticatedRef = useRef(isAuthenticated);
  isAuthenticatedRef.current = isAuthenticated;
  const loggingOutRef = useRef(false);

  useEffect(() => {
    if (authLoading) return;
    if (isAuthenticated) {
      localStorage.setItem('intelliclaim_role', roleId);
    } else {
      localStorage.removeItem('intelliclaim_role');
    }
  }, [roleId, isAuthenticated, authLoading]);

  const logout = useCallback(async () => {
    loadRequestIdRef.current += 1;
    localStorage.removeItem('intelliclaim_token');
    localStorage.removeItem('intelliclaim_user');
    localStorage.removeItem('intelliclaim_role');
    localStorage.removeItem('intelliclaim_onboarded');
    localStorage.setItem('intelliclaim_auth', 'false');
    setUserProfile(null);
    setIsAuthenticated(false);
    setRoleId('officer');
    setHasSeenOnboarding(false);
    setLoginPreferredRole('officer');
    setPresets([]);
    setClaimData(null);
    setSelectedPresetId('');
    setActiveInboxClaim(null);
    setForensicResult(null);
    setLineItemsData(null);
    setAdjudicationData(null);
    setValidationData(null);
    setClaimLoading(false);
    try {
      await fetch(`${API_BASE}/auth/logout`, { method: 'POST', credentials: 'include' });
    } catch {
      // Ignore network errors on logout
    }
  }, []);

  const apiFetch = useCallback(
    async (pathOrUrl, options = {}) => {
      const headers = new Headers(options.headers || {});
      const isAbsolute = /^https?:\/\//i.test(pathOrUrl);
      const url = isAbsolute || pathOrUrl.startsWith('/') ? pathOrUrl : `${API_BASE}/${pathOrUrl}`;
      let sameOrigin = !isAbsolute;
      if (isAbsolute) {
        try {
          sameOrigin = new URL(url).origin === window.location.origin;
        } catch {
          sameOrigin = false;
        }
      }
      const res = await fetch(url, {
        ...options,
        headers,
        credentials: sameOrigin ? 'include' : 'omit',
      });
      if (res.status === 401 && isAuthenticatedRef.current && sameOrigin && !loggingOutRef.current) {
        loggingOutRef.current = true;
        try {
          await logout();
        } finally {
          loggingOutRef.current = false;
        }
      }
      return res;
    },
    [logout]
  );

  const loadPresetClaim = useCallback(
    async (presetId, inboxOverrides = null) => {
      const reqId = ++loadRequestIdRef.current;
      setSelectedPresetId(presetId);
      setActiveInboxClaim(inboxOverrides);
      setClaimLoading(true);
      try {
        const [claimRes, forenRes, itemsRes, adjRes, valRes] = await Promise.all([
          apiFetch(`${API_BASE}/claims/preset/${presetId}`),
          apiFetch(`${API_BASE}/forensics/analyze-preset/${presetId}`, { method: 'POST' }),
          apiFetch(`${API_BASE}/claims/preset/${presetId}/line-items`),
          apiFetch(`${API_BASE}/claims/preset/${presetId}/adjudication`),
          apiFetch(`${API_BASE}/claims/preset/${presetId}/validation`),
        ]);

        if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };

        if (!claimRes.ok || !forenRes.ok || !itemsRes.ok || !adjRes.ok || !valRes.ok) {
          throw new Error('Failed to load claim workspace data');
        }

        const [cData, fData, lData, aData, vData] = await Promise.all([
          claimRes.json(),
          forenRes.json(),
          itemsRes.json(),
          adjRes.json(),
          valRes.json(),
        ]);

        if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };

        const mergedClaim = inboxOverrides ? { ...cData, ...inboxOverrides } : cData;
        setClaimData(mergedClaim);
        setForensicResult(fData);
        setLineItemsData(lData);
        setAdjudicationData(aData);
        setValidationData(vData);
        return { ok: true };
      } catch (err) {
        if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };
        console.error('Error loading claim workspace data:', err);
        return { ok: false, error: err.message || 'Unable to load claim' };
      } finally {
        if (reqId === loadRequestIdRef.current) {
          setClaimLoading(false);
        }
      }
    },
    [apiFetch]
  );

  // Load actual SQLite queued HCX / Uploaded claim without overwriting with Apollo preset data!
  const loadQueueClaim = useCallback(
    async (workflowId) => {
      const reqId = ++loadRequestIdRef.current;
      setClaimLoading(true);
      try {
        const res = await apiFetch(`${API_BASE}/hcx/claims/${encodeURIComponent(workflowId)}`);
        if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };
        if (!res.ok) throw new Error(`Failed to load queued claim ${workflowId}`);
        const body = await res.json();
        if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };
        const rec = body.claim;
        if (!rec) throw new Error('Claim payload missing');

        // Only load sample Apollo visuals when this queued claim genuinely points to a demo preset.
        // Never graft sample Apollo bill images or fake 'AUTHENTIC_CLEAN' verdicts onto real claims!
        const isPresetBackedClaim =
          rec.preset_key && ['apollo_genuine', 'apollo_tampered', 'apollo_flattened'].includes(rec.preset_key);

        let fData = null;
        if (isPresetBackedClaim) {
          try {
            const fRes = await apiFetch(`${API_BASE}/forensics/analyze-preset/${rec.preset_key}`, { method: 'POST' });
            if (fRes.ok) fData = await fRes.json();
          } catch {
            fData = null;
          }
          if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };
          if (rec.forensic_summary && fData) {
            fData = {
              ...fData,
              ...rec.forensic_summary,
              visual_evidence: fData.visual_evidence,
            };
          }
        } else if (rec.forensic_summary) {
          fData = {
            ...rec.forensic_summary,
            visual_evidence: rec.forensic_summary.visual_evidence || null,
          };
        } else {
          fData = {
            tamper_detected: false,
            overall_fraud_risk: 'NOT_RUN',
            scan_status: 'NOT_RUN',
            composite_confidence: null,
            flagged_reasons: [],
            visual_evidence: null,
          };
        }

        const billedNum = Number(rec.claimed_amount || rec.billed_amount || 0);
        const netNum = Number(rec.net_admissible_amount ?? billedNum);
        const dedNum = Number(rec.total_deductions ?? Math.max(0, billedNum - netNum));
        const admPct = billedNum > 0 ? Math.round((netNum / billedNum) * 1000) / 10 : 100;

        const storedAdj = rec.statutory_adjudication
          ? {
              ...rec.statutory_adjudication,
              clinical_correlation:
                rec.statutory_adjudication.clinical_correlation ||
                (rec.diagnosis_title || rec.diagnosis
                  ? {
                      icd10_code: rec.diagnosis || '—',
                      diagnosis_title: rec.diagnosis_title || rec.diagnosis || 'Inpatient Admission',
                      coherence_score: null,
                      is_clinically_coherent: !String(rec.pipeline_decision || '').includes('ESCALAT'),
                      advisory: rec.advisory || 'Summary loaded from saved claim record.',
                      matched_procedures: [],
                      incongruent_flags: [],
                    }
                  : null),
            }
          : {
          claim_id: rec.workflow_id,
          financial_summary: {
            total_billed_amount: billedNum,
            net_admissible_amount: netNum,
            total_deductions: dedNum,
            room_rent_deductions: 0,
            consumables_deductions: 0,
            co_surgery_deductions: 0,
            sublimit_deductions: 0,
            deductible_applied: 0,
            copay_deductions: 0,
            admissible_percentage: admPct,
          },
          clinical_correlation: rec.diagnosis_title || rec.diagnosis
            ? {
                icd10_code: rec.diagnosis || '—',
                diagnosis_title: rec.diagnosis_title || rec.diagnosis || 'Inpatient Admission',
                coherence_score: null,
                is_clinically_coherent: !String(rec.pipeline_decision || '').includes('ESCALAT'),
                advisory: rec.advisory || 'Summary loaded from saved claim record.',
                matched_procedures: [],
                incongruent_flags: [],
              }
            : null,
          hard_rejection_reasons: String(rec.status || '').toUpperCase() === 'REJECTED'
            ? [rec.advisory || 'Rejected by SIU investigation.']
            : [],
          corrupt_line_alerts: [],
          advisory: rec.advisory || '',
          is_summary_from_sqlite: true,
        };
        const storedLines = rec.line_items_data || {
          status: 'success',
          extraction_mode: 'ABDM_HCX_SQLITE',
          line_items: (rec.line_items || []).map((item, idx) => ({
            s_no: item.s_no || idx + 1,
            description: item.description,
            category_badge: {
              label: (item.normalized_category || item.category || 'GENERAL').replace('_', ' '),
              bg_color: 'bg-[#F7F5EB]',
              text_color: 'text-[#18181D]',
              border_color: 'border-[#EAE7DD]',
            },
            quantity: item.quantity || 1,
            unit_price: item.unit_price || item.amount || 0,
            amount: item.amount || 0,
            deduction_amount: Number(item.deduction_amount || 0),
            is_non_payable_consumable: Boolean(item.is_non_payable),
            is_flagged_modified: false,
            officer_note: item.officer_note || '',
          })),
          reconciliation_summary: {
            stated_grand_total: rec.claimed_amount || rec.billed_amount || 0,
            computed_line_items_sum: (rec.line_items || []).reduce((acc, it) => acc + Number(it.amount || 0), 0) || rec.claimed_amount || 0,
            is_arithmetically_consistent: true,
          },
        };

        const reg = rec.registries || {};
        const normVal = {
          status: 'success',
          claim_id: rec.workflow_id,
          is_all_clear: Boolean(reg.is_all_clear),
          duplicate_detection: reg.duplicate_detection || reg.deduplication || null,
          nmc_doctor_validation: reg.nmc_doctor_validation || reg.nmc_doctor || null,
          rohini_hospital_validation: reg.rohini_hospital_validation || reg.rohini_hospital || null,
        };

        const builtClaimData = {
          ...(rec.claim_data || {}),
          id: rec.workflow_id,
          workflow_id: rec.workflow_id,
          preset_key: rec.preset_key || null,
          patient_name: rec.patient_name,
          patient_age: rec.patient_age || rec.claim_data?.patient_age || null,
          patient_gender: rec.patient_gender || rec.claim_data?.patient_gender || '—',
          masked_aadhaar: rec.claim_data?.masked_aadhaar || 'Not provided',
          masked_phone: rec.claim_data?.masked_phone || 'Not provided',
          policy_number: rec.policy_number,
          policy_name: rec.policy_name || rec.claim_data?.policy_name || 'Standard Health Cover',
          policy_vintage_years:
            storedAdj?.section_45_moratorium?.policy_vintage_years ??
            rec.claim_data?.policy_vintage_years ??
            null,
          sum_insured: rec.sum_insured || rec.claim_data?.sum_insured || 0,
          claimed_amount: rec.claimed_amount || rec.billed_amount || 0,
          net_admissible_amount: rec.net_admissible_amount ?? storedAdj?.financial_summary?.net_admissible_amount ?? 0,
          total_deductions: rec.total_deductions ?? storedAdj?.financial_summary?.total_deductions ?? 0,
          hospital_name: rec.hospital_name,
          rohini_code: rec.rohini_code,
          treating_doctor: rec.treating_doctor || rec.claim_data?.treating_doctor || 'Not provided',
          admission_date: rec.admission_date || rec.claim_data?.admission_date || '—',
          discharge_date: rec.discharge_date || rec.claim_data?.discharge_date || '—',
          diagnosis: rec.diagnosis_title || rec.diagnosis || 'Acute Inpatient Admission',
          sla_remaining_minutes: rec.sla_remaining_minutes || 35,
          pipeline_decision: rec.pipeline_decision,
          status: rec.status,
          voucher_id: rec.voucher_id,
          advisory: rec.advisory || rec.claim_data?.advisory || '',
          query_note: rec.query_note || '',
          query_checklist: Array.isArray(rec.query_checklist) ? rec.query_checklist : [],
          queried_at: rec.queried_at || null,
          hospital_reply_note: rec.hospital_reply_note || '',
          hospital_reply_attachment: rec.hospital_reply_attachment || null,
          siu_verdict: rec.siu_verdict || null,
          siu_notes: rec.siu_notes || '',
        };

        if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };

        setSelectedPresetId(rec.workflow_id);
        setActiveInboxClaim(rec);
        setClaimData(builtClaimData);
        setForensicResult(fData);
        setLineItemsData(storedLines);
        setAdjudicationData(storedAdj);
        setValidationData(normVal);
        return { ok: true };
      } catch (err) {
        if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };
        console.error('Error loading queued claim:', err);
        return { ok: false, error: err.message || 'Unable to load queued claim' };
      } finally {
        if (reqId === loadRequestIdRef.current) {
          setClaimLoading(false);
        }
      }
    },
    [apiFetch]
  );

  const fetchPresetsAndLoadInitial = useCallback(async () => {
    try {
      const res = await apiFetch(`${API_BASE}/claims/presets`);
      if (res.ok) {
        const data = await res.json();
        setPresets(data);
      }
    } catch (err) {
      console.error('Failed to fetch initial presets:', err);
    }
  }, [apiFetch]);

  // Verify HttpOnly session cookie server-side on app load (no raw JWT stored in localStorage)
  useEffect(() => {
    let cancelled = false;
    localStorage.removeItem('intelliclaim_token');

    async function hydrateSession() {
      try {
        const res = await fetch(`${API_BASE}/auth/me`, { credentials: 'include' });
        if (!res.ok) {
          localStorage.removeItem('intelliclaim_user');
          localStorage.setItem('intelliclaim_auth', 'false');
          if (!cancelled) {
            setUserProfile(null);
            setIsAuthenticated(false);
          }
          return;
        }
        const data = await res.json();
        const user = data.user || null;
        if (!cancelled && user) {
          setUserProfile(user);
          setRoleId(user.role in ROLE_CONFIG ? user.role : 'officer');
          setIsAuthenticated(true);
          localStorage.setItem('intelliclaim_user', JSON.stringify(user));
          localStorage.setItem('intelliclaim_auth', 'true');
        }
      } catch {
        localStorage.removeItem('intelliclaim_user');
        localStorage.setItem('intelliclaim_auth', 'false');
        if (!cancelled) {
          setUserProfile(null);
          setIsAuthenticated(false);
        }
      } finally {
        if (!cancelled) {
          setAuthLoading(false);
        }
      }
    }
    hydrateSession();
    return () => {
      cancelled = true;
    };
  }, []);

  const uploadCustomDocument = async (file, persistToInbox = true) => {
    const reqId = ++loadRequestIdRef.current;
    setClaimLoading(true);
    const formData = new FormData();
    formData.append('file', file);
    formData.append('persist_to_inbox', persistToInbox ? 'true' : 'false');
    try {
      const res = await apiFetch(`${API_BASE}/claims/analyze-upload`, {
        method: 'POST',
        body: formData,
      });
      if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || 'Document upload analysis failed');
      }
      const data = await res.json();
      if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };
      setForensicResult(data.forensic_result);
      setSelectedPresetId(data.workflow_id || 'custom');
      setClaimData(data.claim_data);
      setLineItemsData(data.line_items_data);
      setAdjudicationData(data.adjudication_data);
      setValidationData(data.validation_data);
      return { ok: true, data };
    } catch (err) {
      if (reqId !== loadRequestIdRef.current) return { ok: false, stale: true };
      console.error(err);
      return { ok: false, error: err.message };
    } finally {
      if (reqId === loadRequestIdRef.current) {
        setClaimLoading(false);
      }
    }
  };

  const loginWithCredentials = async (email, password) => {
    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ email, password }),
      });
      const rawText = await res.text();
      let data = {};
      if (rawText) {
        try {
          data = JSON.parse(rawText);
        } catch {
          data = {};
        }
      }
      if (!res.ok) {
        return {
          ok: false,
          error:
            data.detail ||
            (res.status >= 500
              ? 'Authentication service is unavailable (ensure the backend server is running on port 8000).'
              : 'Invalid email or password'),
        };
      }
      if (!data.user) {
        return { ok: false, error: 'Unexpected empty response from authentication service.' };
      }
      const nextRole = data.user.role in ROLE_CONFIG ? data.user.role : 'officer';
      localStorage.removeItem('intelliclaim_token');
      localStorage.setItem('intelliclaim_user', JSON.stringify(data.user));
      localStorage.setItem('intelliclaim_role', nextRole);
      localStorage.setItem('intelliclaim_auth', 'true');
      setPresets([]);
      setUserProfile(data.user);
      setRoleId(nextRole);
      setIsAuthenticated(true);
      setAuthLoading(false);
      return { ok: true, user: data.user };
    } catch (err) {
      return { ok: false, error: err.message || 'Authentication service unreachable' };
    }
  };

  const refreshActiveWorkflowState = (updatedClaim) => {
    if (!updatedClaim) return;
    setClaimData((prev) => ({
      ...prev,
      status: updatedClaim.status,
      pipeline_decision: updatedClaim.pipeline_decision,
      voucher_id: updatedClaim.voucher_id,
      ...(updatedClaim.advisory !== undefined ? { advisory: updatedClaim.advisory } : {}),
      ...(updatedClaim.query_note !== undefined ? { query_note: updatedClaim.query_note } : {}),
      ...(updatedClaim.query_checklist !== undefined ? { query_checklist: updatedClaim.query_checklist } : {}),
      ...(updatedClaim.queried_at !== undefined ? { queried_at: updatedClaim.queried_at } : {}),
      ...(updatedClaim.hospital_reply_note !== undefined ? { hospital_reply_note: updatedClaim.hospital_reply_note } : {}),
      ...(updatedClaim.hospital_reply_attachment !== undefined ? { hospital_reply_attachment: updatedClaim.hospital_reply_attachment } : {}),
      ...(updatedClaim.siu_verdict !== undefined ? { siu_verdict: updatedClaim.siu_verdict } : {}),
      ...(updatedClaim.siu_notes !== undefined ? { siu_notes: updatedClaim.siu_notes } : {}),
    }));
  };

  const markOnboardingComplete = () => {
    setHasSeenOnboarding(true);
    localStorage.setItem('intelliclaim_onboarded', 'true');
  };

  return (
    <AuthContext.Provider
      value={{
        roleId,
        activeRole,
        userProfile,
        isAuthenticated,
        authLoading,
        hasSeenOnboarding,
        loginModalOpen,
        loginPreferredRole,
        openLoginModal,
        closeLoginModal,
        apiFetch,
        loginWithCredentials,
        logout,
        markOnboardingComplete,
        presets,
        selectedPresetId,
        activeInboxClaim,
        claimData,
        forensicResult,
        lineItemsData,
        adjudicationData,
        validationData,
        claimLoading,
        loadPresetClaim,
        loadQueueClaim,
        uploadCustomDocument,
        refreshActiveWorkflowState,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
