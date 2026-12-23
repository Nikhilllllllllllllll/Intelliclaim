import React, { useState, useMemo, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Search, ShieldCheck, ArrowLeft, X,
  ShieldAlert, ChevronDown, HelpCircle, ListChecks, Clock
} from 'lucide-react';
import { Navbar } from '../components/layout/Navbar';
import { Footer } from '../components/layout/Footer';
import {
  GLOSSARY_TERMS,
  CLAIM_STATUS_GUIDE,
  SLA_URGENCY_GUIDE,
} from '../data/glossary';
import { useAuth } from '../context/AuthContext';

const ROLE_LABELS = {
  all: 'All Roles',
  hospital: 'Hospital Desk',
  officer: 'Claims Officer',
  siu: 'SIU Investigator',
  admin: 'Admin',
};

const ROLE_TAG_COLORS = {
  hospital: 'bg-[#FFF3EC] text-[#B83914] border-[#FFC0A3]',
  officer: 'bg-[#E9E8FD] text-[#3A3BE0] border-[#C7C8FA]',
  siu: 'bg-[#FFF8E6] text-[#925B00] border-[#F5D07A]',
  admin: 'bg-[#E7F6F6] text-[#05404A] border-[#9ED6DB]',
  all: 'bg-[#F3F4F6] text-slate-600 border-[#E5E7EB]',
};

/* Ordered strictly along the full Claim Lifecycle (Submission -> Queue -> Review -> Query/Reply -> SIU -> Archive & Safety) */
const SOP_PLAYBOOK = [
  // Stage 1: Submission & Entry Gate
  {
    id: 'signed-doc',
    stage: '1. Submission',
    roles: ['hospital', 'officer'],
    q: 'Why was a new claim blocked before entering the Claims Queue?',
    context: 'Stage 1 • Document & Identity Check',
    a: 'Every new claim must include the patient’s Signed Insurance Doc, and the patient’s name must match the hospital bill. If the form is missing or belongs to another person, IntelliClaim stops the claim right at submission so it never enters any queue.',
  },
  {
    id: 'hospital-multi-policy',
    stage: '1. Submission',
    roles: ['hospital'],
    q: 'Can a hospital submit a claim when a patient holds 2 or more health policies?',
    context: 'Stage 1 • Multiple Policies',
    a: 'Yes. On the Hospital Desk submission form, extra policies can be added alongside the primary policy so the insurer’s Claim Review Screen receives all policy details together.',
  },
  {
    id: 'whatsapp',
    stage: '1. Submission',
    roles: ['hospital', 'officer', 'siu'],
    q: 'A hospital bill arrived compressed over WhatsApp — will it falsely trigger tampering?',
    context: 'Stage 1 • Scan Quality Check',
    a: 'No. WhatsApp compresses an entire photo evenly at lower quality (Q=68). IntelliClaim checks whether compression is uniform across the page so harmless messaging scans are separated from edited rupee numbers or whiteout patches.',
  },

  // Stage 2: Queue & Prioritization
  {
    id: 'queue-priority',
    stage: '2. Queue',
    roles: ['officer', 'siu'],
    q: 'Which claim should I pick up first from Claims Queue?',
    context: 'Stage 2 • 1-Hour SLA Priority',
    a: 'Use the SLA Urgency Bar at the top right of Claims Queue. Click Urgent (<15m) first so waiting patients at hospital discharge get answered before the 1-hour deadline, then Moderate (15–30m), and finally Enough (30m+).',
  },
  {
    id: 'row-click',
    stage: '2. Queue',
    roles: ['officer', 'siu'],
    q: 'Why does clicking a claim row in Claims Queue not open the claim?',
    context: 'Stage 2 • Safe Navigation',
    a: 'To prevent opening the wrong patient’s bill by mistake, only clicking the Review button on the right side of a row opens the Claim Review Screen.',
  },

  // Stage 3: Review & Deductions
  {
    id: 'deduction-reasons',
    stage: '3. Review',
    roles: ['officer', 'admin'],
    q: 'What do the options inside Reason for Cut mean?',
    context: 'Stage 3 • Bill Breakdown Deductions',
    a: 'Inside Tab 2 (Bill Breakdown → Adjust Deductions), you can pick: Room Rent Limit (1% Cap) when the room exceeds 1% of Sum Insured per day; Non-Payable Consumable for disposables like gloves or cotton; Missing Hospital Discount for agreed network discounts; Package Rate Overcharge for rates above contract; Not Covered by Policy for excluded items; and Duplicate Charge Entry when a line is billed twice.',
  },
  {
    id: 'multi-policy-split',
    stage: '3. Review',
    roles: ['officer', 'admin'],
    q: 'When does the Multi-Policy Split card appear on Claim Review Screen?',
    context: 'Stage 3 • Payout Split',
    a: 'It appears automatically inside Tab 1 (Final Payable Summary) only when the hospital attached 2 or more policies. For standard health indemnity plans, payouts are split proportionately by Sum Insured so total payment stays within 100% of the actual medical bill.',
  },
  {
    id: 'diagnosis-pct',
    stage: '3. Review',
    roles: ['officer', 'siu'],
    q: 'Why does the diagnosis badge sometimes show only a code (like K80.20) with no % match?',
    context: 'Stage 3 • Honest Scoring',
    a: 'A percentage match is shown only when the backend runs a live treatment-vs-disease score on a newly uploaded bill. On saved summary claims without a calculated score, only the clean diagnosis code is shown so misleading numbers never appear.',
  },

  // Stage 4: Query & Hospital Reply
  {
    id: 'query-vs-siu',
    stage: '4. Query & Reply',
    roles: ['officer'],
    q: 'When should I click Raise Query vs Escalate to SIU?',
    context: 'Stage 4 • Decision Boundary',
    a: 'Click Raise Query when documents look genuine but are incomplete, blurry, or missing a lab report or implant sticker. Click Escalate to SIU when there are signs of fraud or tampering (edited rupee amounts, editing software tags, cancelled doctor NMC IDs, non-network facility alerts, or collusion).',
  },
  {
    id: 'after-query',
    stage: '4. Query & Reply',
    roles: ['officer', 'hospital'],
    q: 'What happens immediately after a query is sent to the hospital?',
    context: 'Stage 4 • Enquired Hospital / Needs Reply',
    a: 'The claim switches to Enquired Hospital on the Officer side (and Needs Reply on the Hospital Desk). Approval is paused until the hospital replies. Officers can click Update Query if they need to ask for another document before the hospital answers.',
  },
  {
    id: 'hospital-replied',
    stage: '4. Query & Reply',
    roles: ['officer', 'hospital'],
    q: 'How is a claim handled once the hospital replies (Hospital Replied)?',
    context: 'Stage 4 • Checking Hospital Proof',
    a: 'Officers open Tab 1 and compare What We Asked next to Hospital Reply and its attachment. Genuine and complete → Approve Cashless. Unclear or missing proof → Raise Query again. Suspicious proof (Phantom Billing, Fake Implant Sticker, Patient–Hospital Collusion, Wrong Patient/Dates, or Edited Document) → click the matching Quick SIU Flag.',
  },

  // Stage 5: Fraud Check & SIU Verdict
  {
    id: 'fa-vs-lab',
    stage: '5. Fraud Check',
    roles: ['officer', 'siu'],
    q: 'Why do Claims Officers see Fraud Alert Summary while SIU sees the full Forensic Lab?',
    context: 'Stage 5 • Role-Focused Views',
    a: 'Claims Officers only need clear answers: what looked wrong, where, the Fraud Confidence Score, and an Escalate to SIU button — without technical dark heatmaps. SIU Investigators get the full side-by-side Forensic Lab to inspect compression, noise layers, and software tags before giving the final legal verdict.',
  },
  {
    id: 'siu-verdicts',
    stage: '5. Fraud Check',
    roles: ['siu', 'admin'],
    q: 'What happens when SIU clicks Clear False Alarm vs Confirm Fraud & Reject?',
    context: 'Stage 5 • SIU Final Decision',
    a: 'Clear False Alarm removes the fraud hold and returns the claim to the Claims Officer marked Cleared by SIU for approval. Confirm Fraud & Reject permanently rejects the claim at ₹0 payable and moves it into Completed Records as Totally Rejected by SIU.',
  },

  // Stage 6: Settlement, Archive & Safety
  {
    id: 'completed-records',
    stage: '6. Archive & Safety',
    roles: ['all'],
    q: 'Where do Approved and Totally Rejected claims go?',
    context: 'Stage 6 • Completed Records',
    a: 'Finalized claims move out of active queues into Completed Records (and All Claims on the Hospital Desk) as locked, read-only records. Teams can search them, open details, download the approval PDF, or export CSV anytime without risking accidental edits.',
  },
  {
    id: 'lockout',
    stage: '6. Archive & Safety',
    roles: ['all'],
    q: 'Why did my login pause after repeated wrong passwords?',
    context: 'Stage 6 • Account Protection',
    a: 'To protect patient medical records from password guessing, accounts pause temporarily after repeated failed attempts. Wait briefly or ask your Operations Admin to reset your password safely.',
  },
];

const TERM_CATEGORIES = {
  all: 'All Terms',
  regulatory: 'Rules & Law',
  forensics: 'Image Forensics',
  clinical: 'Medical & Registries',
  privacy: 'Privacy & Portal',
};

const categorizeTerm = (key) => {
  if (['SLA', 'SLA Urgency Bar', 'IRDAI', 'Section 45', '1% SI Rule', 'Proportional Reduction', 'Contribution Clause', 'Waiting Period', 'Schedule I', 'Co-Pay', 'Deductible', 'Pre-Authorization'].includes(key)) {
    return 'regulatory';
  }
  if (['ELA', 'DQT', 'CLAHE', 'EXIF', 'SIU', 'Ombudsman Dossier', 'OCR', 'Fraud Confidence Score', 'Phantom Billing', 'Patient–Hospital Collusion'].includes(key)) {
    return 'forensics';
  }
  if (['ROHINI', 'NMC', 'ICD-10', 'CGHS', 'LOS', 'Posology', 'Never Event', 'MLC'].includes(key)) {
    return 'clinical';
  }
  return 'privacy';
};

const VERTICAL_SECTIONS = [
  { id: 'all', label: 'All Sections' },
  { id: 'statuses', label: 'Claim Statuses' },
  { id: 'sops', label: 'Common Situations' },
  { id: 'glossary', label: 'A–Z Dictionary' },
  { id: 'safety', label: 'Safety Rules' },
];

export function UserManualPage() {
  const { isAuthenticated, roleId } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [search, setSearch] = useState(() => searchParams.get('q') || '');
  const [activeSectionFilter, setActiveSectionFilter] = useState('all');
  const [openSopId, setOpenSopId] = useState('signed-doc');
  const [glossaryCategory, setGlossaryCategory] = useState('all');
  const [roleFilter, setRoleFilter] = useState(() =>
    isAuthenticated && roleId ? roleId : 'all'
  );

  useEffect(() => {
    if (isAuthenticated && roleId) {
      setRoleFilter(roleId);
    } else {
      setRoleFilter('all');
    }
  }, [isAuthenticated, roleId]);

  useEffect(() => {
    const qParam = searchParams.get('q');
    if (qParam !== null && qParam !== search) {
      setSearch(qParam);
    }
  }, [searchParams]);

  const handleSearchChange = (value) => {
    setSearch(value);
    if (value.trim()) {
      setSearchParams({ q: value }, { replace: true });
    } else {
      setSearchParams({}, { replace: true });
    }
  };

  const query = search.trim().toLowerCase();

  const filteredStatuses = useMemo(() => {
    if (!query) return CLAIM_STATUS_GUIDE;
    return CLAIM_STATUS_GUIDE.filter((s) =>
      [s.badge, s.meaning, s.nextStep].join(' ').toLowerCase().includes(query)
    );
  }, [query]);

  const filteredSops = useMemo(() => {
    const byRole = SOP_PLAYBOOK.filter(
      (s) => roleFilter === 'all' || s.roles.includes('all') || s.roles.includes(roleFilter)
    );
    if (!query) return byRole;
    return byRole.filter((s) =>
      [s.q, s.context, s.stage, s.a].join(' ').toLowerCase().includes(query)
    );
  }, [query, roleFilter]);

  const filteredTerms = useMemo(() => {
    const entries = Object.entries(GLOSSARY_TERMS).filter(([key]) =>
      glossaryCategory === 'all' ? true : categorizeTerm(key) === glossaryCategory
    );
    if (!query) return entries;
    return entries.filter(([key, val]) =>
      [key, val.title, val.meaning, val.why].join(' ').toLowerCase().includes(query)
    );
  }, [query, glossaryCategory]);

  const totalMatches = filteredStatuses.length + filteredSops.length + filteredTerms.length;
  const shouldShow = (sec) => activeSectionFilter === 'all' || activeSectionFilter === sec;

  const handleSelectSection = (id) => {
    setActiveSectionFilter(id);
    if (id !== 'all') {
      requestAnimationFrame(() => {
        const el = document.getElementById(id);
        if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    }
  };

  return (
    <div className="min-h-screen bg-[#F7F5EB] text-[#18181D] font-sans flex flex-col">
      <Navbar hideLogin />

      <div className="max-w-7xl mx-auto w-full px-5 md:px-10 pt-6 pb-14 flex-1">
        {/* Role Tour button above welcome box */}
        <div className="mb-4">
          {isAuthenticated ? (
            <Link
              to="/onboarding"
              className="px-4 py-2 rounded-full bg-white hover:bg-[#E9E8FD] border border-[#EAE7DD] hover:border-[#C7C8FA] text-[#3A3BE0] text-xs font-bold inline-flex items-center gap-1.5 shadow-sm transition-colors"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Role Tour</span>
            </Link>
          ) : (
            <Link
              to="/"
              className="px-4 py-2 rounded-full bg-white hover:bg-[#EAE7DD] border border-[#EAE7DD] text-[#18181D] text-xs font-bold inline-flex items-center gap-1.5 shadow-sm transition-colors"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Back to Home</span>
            </Link>
          )}
        </div>

        {/* Clean Welcome & Search Box (No horizontal section pills) */}
        <div className="bg-white rounded-[28px] border border-[#EAE7DD] p-7 sm:p-10 mb-7 shadow-sm">
          <span className="text-[11px] font-bold uppercase tracking-widest text-[#4F50FF]">
            USER MANUAL & REFERENCE GUIDE
          </span>
          <h1 className="font-serif text-3xl sm:text-5xl font-normal text-[#18181D] mt-2 mb-3">
            Everyday answers in <span className="italic text-[#4F50FF]">plain words.</span>
          </h1>
          <p className="text-sm text-[#52525B] max-w-2xl leading-relaxed">
            Search claim statuses, step-by-step situations across the full claim journey, and plain meanings for insurance, medical, and document-check words.
          </p>

          <div className="mt-6 max-w-2xl">
            <div className="relative">
              <Search className="h-4 w-4 text-slate-400 absolute left-4 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => handleSearchChange(e.target.value)}
                placeholder="Search anything (e.g. Hospital Replied, Signed Doc, Phantom Billing, Section 45)..."
                aria-label="Search User Manual"
                className="w-full pl-11 pr-10 py-3 rounded-full bg-[#F7F5EB] border border-[#DCD8CD] text-sm focus:outline-none focus:bg-white focus:border-[#4F50FF]"
              />
              {search && (
                <button
                  type="button"
                  onClick={() => handleSearchChange('')}
                  aria-label="Clear search"
                  className="absolute right-3.5 top-1/2 -translate-y-1/2 p-1 rounded-full text-slate-400 hover:text-[#18181D] hover:bg-[#EAE7DD] cursor-pointer"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>

            {query && (
              <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs text-[#52525B]">
                <span className="font-semibold text-[#18181D]">
                  {totalMatches} {totalMatches === 1 ? 'match' : 'matches'}
                </span>
                <span>across</span>
                <span className="px-2 py-0.5 rounded-full bg-[#EBF7EE] text-[#00875A] font-semibold">
                  {filteredStatuses.length} statuses
                </span>
                <span className="px-2 py-0.5 rounded-full bg-[#FFF8E6] text-[#92400E] font-semibold">
                  {filteredSops.length} guides
                </span>
                <span className="px-2 py-0.5 rounded-full bg-[#EAE7DD] text-[#18181D] font-semibold">
                  {filteredTerms.length} words
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Compact Vertical Filter Rail + Wide Content Area */}
        <div className="flex flex-col lg:flex-row gap-6 items-start">
          <aside className="w-full lg:w-[190px] shrink-0 lg:sticky lg:top-24">
            <div className="bg-white rounded-2xl border border-[#EAE7DD] p-2.5 flex flex-row lg:flex-col gap-1 overflow-x-auto">
              <div className="hidden lg:block text-[10px] font-bold uppercase tracking-wider text-slate-400 px-3 pt-1.5 pb-1">
                Sections
              </div>
              {VERTICAL_SECTIONS.map((item) => {
                const isActive = activeSectionFilter === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleSelectSection(item.id)}
                    className={`px-3 py-2 rounded-xl text-xs font-bold whitespace-nowrap text-left transition-all cursor-pointer ${
                      isActive
                        ? 'bg-[#18181D] text-white'
                        : 'text-[#52525B] hover:text-[#18181D] hover:bg-[#F7F5EB]'
                    }`}
                  >
                    {item.label}
                  </button>
                );
              })}
            </div>
          </aside>

          {/* Main Content Column */}
          <div className="flex-1 min-w-0 w-full space-y-12">
            {totalMatches === 0 && (
              <div className="bg-white rounded-2xl border border-[#EAE7DD] p-10 text-center">
                <p className="font-serif text-xl text-[#18181D] mb-2">
                  No manual entries match “{search}”
                </p>
                <p className="text-xs text-[#52525B] mb-5">
                  Try words like Looks Clean, Hospital Replied, Signed Doc, WhatsApp, Section 45, or Phantom Billing.
                </p>
                <button
                  type="button"
                  onClick={() => handleSearchChange('')}
                  className="px-5 py-2.5 rounded-full bg-[#4F50FF] text-white text-xs font-bold hover:bg-[#3C3DE6] transition-colors cursor-pointer"
                >
                  Clear Search
                </button>
              </div>
            )}

            {/* 1. Claim Statuses Explained */}
            {shouldShow('statuses') && filteredStatuses.length > 0 && (
              <section id="statuses" className="scroll-mt-24">
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-2">
                    <ListChecks className="h-5 w-5 text-[#4F50FF]" />
                    <h2 className="font-serif text-2xl sm:text-3xl text-[#18181D]">Claim Statuses Explained</h2>
                  </div>
                  <span className="text-xs font-mono text-slate-500">{filteredStatuses.length} statuses</span>
                </div>

                <div className="bg-white rounded-2xl border border-[#EAE7DD] overflow-hidden mb-4">
                  <div className="divide-y divide-[#F0EDE5]">
                    {filteredStatuses.map((st) => (
                      <div key={st.badge} className="p-4 sm:p-5 grid grid-cols-1 md:grid-cols-12 gap-3 items-start">
                        <div className="md:col-span-4">
                          <span className={`inline-block px-3 py-1 rounded-full text-xs font-bold border ${st.tone}`}>
                            {st.badge}
                          </span>
                        </div>
                        <div className="md:col-span-8 space-y-1 text-xs">
                          <p className="text-[#18181D] font-medium leading-relaxed">{st.meaning}</p>
                          <p className="text-[#52525B] leading-relaxed">
                            <strong className="text-[#18181D]">What happens next: </strong>
                            {st.nextStep}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="bg-white rounded-2xl border border-[#EAE7DD] p-4 sm:p-5 space-y-3">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#18181D]">
                    <Clock className="h-4 w-4 text-[#4F50FF]" />
                    <span>Urgency Timer Colors (1-Hour Decision Goal)</span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
                    {SLA_URGENCY_GUIDE.map((urg) => (
                      <div key={urg.label} className={`rounded-xl border px-3.5 py-2.5 text-xs ${urg.tone}`}>
                        <div className="font-bold">{urg.label}</div>
                        <div className="text-[11px] opacity-85 mt-0.5">{urg.time}</div>
                      </div>
                    ))}
                  </div>
                </div>
              </section>
            )}

            {/* 2. Common Situations — Ordered Across the Full Claim Lifecycle & Role-Aware */}
            {shouldShow('sops') && filteredSops.length > 0 && (
              <section id="sops" className="scroll-mt-24">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
                  <div className="flex items-center gap-2">
                    <HelpCircle className="h-5 w-5 text-[#4F50FF]" />
                    <h2 className="font-serif text-2xl sm:text-3xl text-[#18181D]">Common Situations (Full Claim Lifecycle)</h2>
                  </div>

                  {/* Role-aware toggle / compact role chips */}
                  <div className="flex flex-wrap items-center gap-1.5">
                    {Object.entries(ROLE_LABELS).map(([rId, label]) => (
                      <button
                        key={rId}
                        type="button"
                        onClick={() => setRoleFilter(rId)}
                        className={`px-3 py-1 rounded-full text-[11px] font-bold transition-all cursor-pointer whitespace-nowrap ${
                          roleFilter === rId
                            ? 'bg-[#4F50FF] text-white'
                            : 'bg-white border border-[#EAE7DD] text-[#52525B] hover:text-[#18181D]'
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </div>

                {isAuthenticated && roleId && roleFilter === roleId && (
                  <div className="mb-3 px-3.5 py-2 rounded-xl bg-[#E9E8FD]/60 border border-[#C7C8FA] text-xs text-[#3A3BE0] flex flex-wrap items-center justify-between gap-2">
                    <span>
                      Showing guides tailored for <strong>{ROLE_LABELS[roleId] || roleId}</strong> (plus shared rules).
                    </span>
                    <button
                      type="button"
                      onClick={() => setRoleFilter('all')}
                      className="font-bold underline cursor-pointer"
                    >
                      View All Roles
                    </button>
                  </div>
                )}

                <div className="space-y-2.5">
                  {filteredSops.map((item) => {
                    const isOpen = openSopId === item.id;
                    return (
                      <div
                        key={item.id}
                        className="bg-white rounded-2xl border border-[#EAE7DD] overflow-hidden transition-all"
                      >
                        <button
                          type="button"
                          onClick={() => setOpenSopId(isOpen ? null : item.id)}
                          className="w-full px-5 sm:px-6 py-4 flex items-center justify-between gap-4 text-left hover:bg-[#FAFAF6] transition-colors cursor-pointer"
                        >
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="text-[10px] font-bold uppercase tracking-wider text-[#4F50FF]">
                                {item.context}
                              </span>
                              {item.roles.filter((r) => r !== 'all').map((r) => (
                                <span
                                  key={r}
                                  className={`px-2 py-0.5 rounded-full text-[9px] font-bold border ${ROLE_TAG_COLORS[r] || ROLE_TAG_COLORS.all}`}
                                >
                                  {ROLE_LABELS[r] || r}
                                </span>
                              ))}
                              {item.roles.includes('all') && (
                                <span className={`px-2 py-0.5 rounded-full text-[9px] font-bold border ${ROLE_TAG_COLORS.all}`}>
                                  Everyone
                                </span>
                              )}
                            </div>
                            <span className="font-serif text-lg text-[#18181D] block">{item.q}</span>
                          </div>
                          <ChevronDown
                            className={`h-4 w-4 text-slate-500 shrink-0 transition-transform ${
                              isOpen ? 'rotate-180 text-[#4F50FF]' : ''
                            }`}
                          />
                        </button>
                        {isOpen && (
                          <div className="px-5 sm:px-6 pb-5 pt-2 text-xs sm:text-sm text-[#3F3F46] leading-relaxed border-t border-[#F5F2EA] bg-[#FCFBF7]">
                            {item.a}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </section>
            )}

            {/* 3. A–Z Dictionary */}
            {shouldShow('glossary') && (
              <section id="glossary" className="scroll-mt-24">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="h-5 w-5 text-[#4F50FF]" />
                    <h2 className="font-serif text-2xl sm:text-3xl text-[#18181D]">A–Z Dictionary</h2>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(TERM_CATEGORIES).map(([catId, label]) => (
                      <button
                        key={catId}
                        type="button"
                        onClick={() => setGlossaryCategory(catId)}
                        className={`px-3 py-1 rounded-full text-[11px] font-bold transition-all cursor-pointer ${
                          glossaryCategory === catId
                            ? 'bg-[#4F50FF] text-white'
                            : 'bg-white border border-[#EAE7DD] text-[#52525B] hover:text-[#18181D]'
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </div>

                {filteredTerms.length > 0 ? (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                    {filteredTerms.map(([term, info]) => (
                      <div key={term} className="bg-white rounded-2xl p-5 border border-[#EAE7DD]">
                        <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                          <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-[#E9E8FD] text-[#3A3BE0]">
                            {term}
                          </span>
                          <span className="font-serif font-bold text-sm text-[#18181D]">{info.title}</span>
                        </div>
                        <p className="text-xs text-[#3F3F46] leading-relaxed mb-2.5">{info.meaning}</p>
                        <div className="text-[11px] text-[#52525B] bg-[#F7F5EB] rounded-xl p-2.5 border border-[#EAE7DD]">
                          <strong>Why it matters:</strong> {info.why}
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="bg-white rounded-2xl p-6 border border-[#EAE7DD] text-xs text-slate-500">
                    No dictionary words match this filter and search text.
                  </div>
                )}
              </section>
            )}

            {/* 4. Safety Rules */}
            {shouldShow('safety') && (
              <section id="safety" className="scroll-mt-24 bg-white rounded-2xl border border-[#EAE7DD] p-6 sm:p-7 flex items-start gap-4">
                <ShieldAlert className="h-6 w-6 text-[#4F50FF] shrink-0 mt-0.5" />
                <div className="space-y-1.5">
                  <h2 className="font-serif text-2xl text-[#18181D]">Why Keyboard Shortcuts Are Turned Off</h2>
                  <p className="text-xs sm:text-sm text-[#52525B] leading-relaxed">
                    Every payout approval, hospital query, or fraud escalation requires a deliberate mouse click and a confirmation popup. Turning off background keyboard shortcuts ensures no stray key press can ever approve or reject money by mistake.
                  </p>
                </div>
              </section>
            )}
          </div>
        </div>
      </div>

      <Footer />
    </div>
  );
}
