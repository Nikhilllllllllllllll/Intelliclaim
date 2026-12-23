import React, { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Lock, Scale, ShieldCheck, Building2, Eye, EyeOff, Server,
  CheckCircle2, Clock, ArrowLeft, FileCheck2, Users, Layers, ShieldAlert
} from 'lucide-react';
import { Navbar } from '../components/layout/Navbar';
import { Footer } from '../components/layout/Footer';
import { JargonTooltip } from '../components/common/JargonTooltip';

const SAFETY_PILLARS = [
  {
    icon: Building2,
    title: 'Each Hospital Sees Only Its Own Claims',
    desc: 'Every hospital account is locked to its own ROHINI hospital ID. Hospital A can never open or search patient bills belonging to Hospital B.',
  },
  {
    icon: FileCheck2,
    title: 'Signed Form & Identity Check First',
    desc: 'A claim cannot enter the queue without the patient’s Signed Insurance Doc. If the name on the bill does not match the signed form, submission is blocked.',
  },
  {
    icon: EyeOff,
    title: 'Aadhaar & Phone Hidden by Default',
    desc: 'Personal details stay masked (XXXX-XXXX-8921) during normal bill checks to follow India’s privacy law (DPDP Act 2023).',
  },
  {
    icon: Users,
    title: 'Right View for Each Team',
    desc: 'Claims Officers see a plain-English Fraud Alert Summary, while full dark heatmap inspection stays restricted to SIU Investigators.',
  },
  {
    icon: ShieldAlert,
    title: 'No Accidental Keyboard Approvals',
    desc: 'Keyboard shortcuts are turned off across the app. Every payout approval, query, or fraud escalation needs a clear click and confirmation.',
  },
  {
    icon: ShieldCheck,
    title: 'Permanent Decision History',
    desc: 'Every approval, deduction edit, hospital query, reply, and SIU decision is saved with who did it and when — nothing can be quietly altered.',
  },
];

const NATIONAL_CHECKS = [
  {
    id: 'rohini',
    label: 'Hospital Check',
    code: 'ROHINI ID',
    full: 'Verified Network Hospital Registry',
    what: 'Confirms the hospital is a real, registered facility using its unique 13-digit Indian hospital code.',
    example: 'Recognized network hospitals pass automatically; unregistered or unknown clinics trigger an alert before payout.',
  },
  {
    id: 'nmc',
    label: 'Doctor Check',
    code: 'NMC Registry',
    full: 'Licensed Medical Doctor Check',
    what: 'Checks that the treating doctor’s registration number is active and has not been suspended or cancelled.',
    example: 'Stops fake bills that reuse a cancelled or stolen doctor license number.',
  },
  {
    id: 'icd10',
    label: 'Diagnosis Check',
    code: 'ICD-10',
    full: 'Disease & Treatment Match',
    what: 'Compares the billed medicines, surgeries, and stay length against the patient’s listed illness code.',
    example: 'Flags unusual billing — such as heavy charges or extra room nights that do not match the actual stay.',
  },
  {
    id: 'cghs',
    label: 'Fair Rate Check',
    code: 'CGHS Rates',
    full: 'Government Reference Prices',
    what: 'Compares hospital package charges against standard government reference rates to spot extreme overpricing.',
    example: 'Gives clear, fair rupee comparisons whenever a deduction needs to be explained to a hospital or patient.',
  },
];

const LIFECYCLE_GATES = [
  { step: '1', label: 'Hospital Upload', note: 'Bill + Signed Form sent privately' },
  { step: '2', label: 'Offline Check', note: 'Read & scanned on private servers' },
  { step: '3', label: 'Masked Review', note: 'Personal IDs hidden by default' },
  { step: '4', label: 'Locked Archive', note: 'Finished claims saved read-only' },
];

export function CompliancePage() {
  const location = useLocation();
  const [activeTab, setActiveTab] = useState('privacy');

  // Privacy Demo State
  const [piiUnmasked, setPiiUnmasked] = useState(false);

  // Room Rent Calculator State
  const [sumInsured, setSumInsured] = useState(500000);
  const [billedRoomRate, setBilledRoomRate] = useState(7000);
  const [daysStayed, setDaysStayed] = useState(3);
  const [policyAge, setPolicyAge] = useState('over3');
  const [activeCheck, setActiveCheck] = useState('rohini');

  const allowedDailyCap = Math.round(sumInsured * 0.01);
  const dailyExcess = Math.max(0, billedRoomRate - allowedDailyCap);
  const totalRoomCut = dailyExcess * daysStayed;
  const payableRatio = billedRoomRate > allowedDailyCap
    ? Math.round((allowedDailyCap / billedRoomRate) * 100)
    : 100;

  useEffect(() => {
    const hash = location.hash?.replace('#', '');
    if (hash === 'regulatory') {
      setActiveTab('regulatory');
      setTimeout(() => {
        document.getElementById('regulatory')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 60);
    } else {
      setActiveTab('privacy');
      if (hash === 'privacy') {
        setTimeout(() => {
          document.getElementById('privacy')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 60);
      }
    }
  }, [location.hash]);

  const currentCheck = NATIONAL_CHECKS.find((c) => c.id === activeCheck) || NATIONAL_CHECKS[0];

  return (
    <div className="min-h-screen bg-[#F7F5EB] text-[#18181D] font-sans flex flex-col">
      <Navbar hideLogin />

      <main className="max-w-6xl mx-auto w-full px-5 md:px-10 pt-6 pb-16 space-y-12 flex-1">
        {/* Back button above hero */}
        <div>
          <Link
            to="/"
            className="px-4 py-2 rounded-full bg-white hover:bg-[#EAE7DD] border border-[#EAE7DD] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 shadow-sm transition-colors"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Home</span>
          </Link>
        </div>

        {/* Clean Hero Header + Jump Tabs */}
        <section className="bg-white rounded-[28px] border border-[#EAE7DD] p-7 sm:p-10 shadow-sm space-y-6">
          <div className="max-w-3xl space-y-3">
            <span className="text-[11px] font-bold uppercase tracking-widest text-[#4F50FF]">
              PRIVACY & RULES
            </span>
            <h1 className="font-serif text-3xl sm:text-5xl font-normal text-[#18181D] leading-tight">
              Safe with patient data.{' '}
              <span className="italic text-[#4F50FF]">Fair under Indian law.</span>
            </h1>
            <p className="text-sm sm:text-base text-[#52525B] leading-relaxed">
              IntelliClaim protects sensitive patient papers by keeping every check private on internal servers, and calculates payouts using clear, transparent Indian insurance rules.
            </p>
          </div>

          <div className="flex flex-wrap gap-2.5 pt-1">
            <a
              href="#privacy"
              onClick={() => setActiveTab('privacy')}
              className={`px-5 py-2.5 rounded-full text-xs font-bold inline-flex items-center gap-2 transition-all ${
                activeTab === 'privacy'
                  ? 'bg-[#05404A] text-white shadow-sm'
                  : 'bg-[#F7F5EB] text-[#18181D] hover:bg-[#EAE7DD]'
              }`}
            >
              <Lock className="h-3.5 w-3.5" />
              <span>Privacy & Data Safety</span>
            </a>
            <a
              href="#regulatory"
              onClick={() => setActiveTab('regulatory')}
              className={`px-5 py-2.5 rounded-full text-xs font-bold inline-flex items-center gap-2 transition-all ${
                activeTab === 'regulatory'
                  ? 'bg-[#4F50FF] text-white shadow-sm'
                  : 'bg-[#F7F5EB] text-[#18181D] hover:bg-[#EAE7DD]'
              }`}
            >
              <Scale className="h-3.5 w-3.5" />
              <span>Rules & Standards</span>
            </a>
          </div>
        </section>

        {/* SECTION 1: PRIVACY & DATA SAFETY (#privacy) */}
        <section id="privacy" className="scroll-mt-24 space-y-6">
          <div className="flex items-center gap-3">
            <span className="h-10 w-10 rounded-2xl bg-[#E7F6F6] text-[#05404A] flex items-center justify-center shrink-0">
              <Lock className="h-5 w-5" />
            </span>
            <div>
              <div className="text-[11px] font-bold uppercase tracking-widest text-[#05404A]">
                PART 1 • PATIENT PRIVACY (DPDP ACT 2023)
              </div>
              <h2 className="font-serif text-2xl sm:text-3xl text-[#18181D]">
                Privacy & Data Safety
              </h2>
            </div>
          </div>

          {/* 4-Step Private Flow Strip */}
          <div className="bg-white rounded-3xl border border-[#EAE7DD] p-6 sm:p-7 space-y-4">
            <div className="flex items-center gap-2 text-sm font-bold text-[#18181D]">
              <Server className="h-4 w-4 text-[#05404A]" />
              <span>How Patient Documents Stay Private</span>
            </div>
            <p className="text-xs sm:text-sm text-[#52525B] leading-relaxed max-w-3xl">
              Hospital bills contain Aadhaar numbers, mobile numbers, and medical diagnoses. Every reading (<JargonTooltip term="OCR" context="Reads printed text from scans offline on private servers." />) and tamper check happens internally — patient files are never sent to public AI tools.
            </p>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 pt-1">
              {LIFECYCLE_GATES.map((g) => (
                <div key={g.step} className="rounded-2xl bg-[#F7F5EB] border border-[#EAE7DD] p-4 space-y-1">
                  <span className="inline-flex h-6 w-6 rounded-full bg-[#05404A] text-white text-[11px] font-bold items-center justify-center">
                    {g.step}
                  </span>
                  <div className="text-xs font-bold text-[#18181D] pt-1">{g.label}</div>
                  <div className="text-[11px] text-[#52525B] leading-snug">{g.note}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Live PII Masking Demo */}
          <div className="bg-[#E7F6F6] rounded-3xl border border-[#B8E3E7] p-6 sm:p-7 grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-6 space-y-3">
              <div className="text-xs font-bold uppercase tracking-wider text-[#05404A]">
                Try It Yourself • Privacy Switch
              </div>
              <h3 className="font-serif text-2xl text-[#18181D]">
                Personal details stay hidden until needed
              </h3>
              <p className="text-xs sm:text-sm text-[#3F3F46] leading-relaxed">
                During routine bill checks, Aadhaar and phone numbers stay masked automatically. Officers unmask them only briefly when double-checking a patient’s identity.
              </p>
              <button
                type="button"
                onClick={() => setPiiUnmasked((v) => !v)}
                className="px-4 py-2 rounded-full bg-white border border-[#9ED6DB] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 shadow-sm hover:bg-[#F7F5EB] cursor-pointer"
              >
                {piiUnmasked ? <Eye className="h-3.5 w-3.5 text-[#00875A]" /> : <EyeOff className="h-3.5 w-3.5 text-[#B45309]" />}
                <span>{piiUnmasked ? 'Showing Full Details (Click to Mask)' : 'Masked by Default (Click to Preview)'}</span>
              </button>
            </div>

            <div className="lg:col-span-6 bg-white rounded-2xl p-5 border border-[#C4E9EC] space-y-3 text-xs">
              <div className="flex items-center justify-between border-b border-[#F2EFE8] pb-2.5">
                <span className="text-slate-500">Patient Name</span>
                <span className="font-bold text-[#18181D]">
                  {piiUnmasked ? 'Kavita Deshpande' : 'K****a D********e'}
                </span>
              </div>
              <div className="flex items-center justify-between border-b border-[#F2EFE8] pb-2.5">
                <span className="text-slate-500">Aadhaar Number</span>
                <span className="font-mono font-bold text-[#18181D]">
                  {piiUnmasked ? '5412-9034-8921' : 'XXXX-XXXX-8921'}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500">Mobile Number</span>
                <span className="font-mono font-bold text-[#18181D]">
                  {piiUnmasked ? '+91 98204 98214' : '+91 XXXXX 98214'}
                </span>
              </div>
            </div>
          </div>

          {/* 6 Plain-English Privacy & Safety Pillars */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {SAFETY_PILLARS.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.title} className="bg-white rounded-2xl p-5 border border-[#EAE7DD] space-y-2">
                  <span className="h-9 w-9 rounded-xl bg-[#F7F5EB] text-[#05404A] flex items-center justify-center">
                    <Icon className="h-4 w-4" />
                  </span>
                  <div className="text-sm font-bold text-[#18181D]">{item.title}</div>
                  <p className="text-xs text-[#52525B] leading-relaxed">{item.desc}</p>
                </div>
              );
            })}
          </div>
        </section>

        {/* SECTION 2: RULES & STANDARDS (#regulatory) */}
        <section id="regulatory" className="scroll-mt-24 space-y-6 pt-4">
          <div className="flex items-center gap-3">
            <span className="h-10 w-10 rounded-2xl bg-[#E9E8FD] text-[#4F50FF] flex items-center justify-center shrink-0">
              <Scale className="h-5 w-5" />
            </span>
            <div>
              <div className="text-[11px] font-bold uppercase tracking-widest text-[#4F50FF]">
                PART 2 • INDIAN INSURANCE RULES
              </div>
              <h2 className="font-serif text-2xl sm:text-3xl text-[#18181D]">
                Regulatory Architecture
              </h2>
            </div>
          </div>

          {/* Interactive Room Rent Calculator + Policy Age + Multi-Policy */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
            {/* 1% Room Rent Rule Calculator */}
            <div className="lg:col-span-7 bg-white rounded-3xl p-6 sm:p-8 border border-[#EAE7DD] space-y-5">
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#4F50FF]">
                  Try It Yourself • Room Rent Limit
                </span>
                <h3 className="font-serif text-2xl text-[#18181D] mt-1">
                  See how the <JargonTooltip term="1% SI Rule" context="Most standard policies allow a daily room charge up to 1% of your total cover." /> affects a bill
                </h3>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
                <div>
                  <div className="font-bold text-slate-500 mb-1.5">Policy Cover</div>
                  <div className="flex flex-wrap gap-1.5">
                    {[300000, 500000, 1000000].map((val) => (
                      <button
                        key={val}
                        type="button"
                        onClick={() => setSumInsured(val)}
                        className={`px-3 py-1.5 rounded-full font-bold cursor-pointer transition-all ${
                          sumInsured === val
                            ? 'bg-[#4F50FF] text-white'
                            : 'bg-[#F7F5EB] text-[#18181D] hover:bg-[#EAE7DD]'
                        }`}
                      >
                        ₹{val / 100000}L
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="font-bold text-slate-500 mb-1.5">Room Charge / Day</div>
                  <div className="flex flex-wrap gap-1.5">
                    {[4000, 7000, 10000].map((rate) => (
                      <button
                        key={rate}
                        type="button"
                        onClick={() => setBilledRoomRate(rate)}
                        className={`px-3 py-1.5 rounded-full font-bold cursor-pointer transition-all ${
                          billedRoomRate === rate
                            ? 'bg-[#18181D] text-white'
                            : 'bg-[#F7F5EB] text-[#18181D] hover:bg-[#EAE7DD]'
                        }`}
                      >
                        ₹{rate.toLocaleString('en-IN')}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <div className="font-bold text-slate-500 mb-1.5">Days Stayed</div>
                  <div className="flex flex-wrap gap-1.5">
                    {[2, 3, 5].map((d) => (
                      <button
                        key={d}
                        type="button"
                        onClick={() => setDaysStayed(d)}
                        className={`px-3 py-1.5 rounded-full font-bold cursor-pointer transition-all ${
                          daysStayed === d
                            ? 'bg-[#05404A] text-white'
                            : 'bg-[#F7F5EB] text-[#18181D] hover:bg-[#EAE7DD]'
                        }`}
                      >
                        {d} days
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <div className="bg-[#F0F0FF] border border-[#C7C8FA] rounded-2xl p-4 grid grid-cols-3 gap-3 text-center">
                <div>
                  <div className="text-[10px] font-bold text-[#3A3BE0]">ALLOWED / DAY</div>
                  <div className="font-mono font-bold text-lg text-[#18181D] mt-0.5">
                    ₹{allowedDailyCap.toLocaleString('en-IN')}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] font-bold text-[#3A3BE0]">ROOM CUT ({daysStayed}D)</div>
                  <div className={`font-mono font-bold text-lg mt-0.5 ${totalRoomCut > 0 ? 'text-[#D9383A]' : 'text-[#00875A]'}`}>
                    {totalRoomCut > 0 ? `-₹${totalRoomCut.toLocaleString('en-IN')}` : '₹0'}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] font-bold text-[#3A3BE0]">PAYABLE RATIO</div>
                  <div className="font-mono font-bold text-lg text-[#18181D] mt-0.5">
                    {payableRatio}%
                  </div>
                </div>
              </div>

              <p className="text-xs text-[#52525B] leading-relaxed">
                {totalRoomCut > 0
                  ? `Because ₹${billedRoomRate.toLocaleString('en-IN')}/day is above the ₹${allowedDailyCap.toLocaleString('en-IN')}/day limit, linked doctor and surgery charges are also scaled to ${payableRatio}% automatically.`
                  : 'The room charge is within your policy limit — zero room-rent deduction applies.'}
              </p>
            </div>

            {/* Policy Age (Section 45) + 1-Hour Rule + Multi-Policy */}
            <div className="lg:col-span-5 flex flex-col gap-4">
              <div className="bg-white rounded-3xl p-6 border border-[#EAE7DD] space-y-4 flex-1">
                <div>
                  <span className="text-[11px] font-bold uppercase tracking-wider text-[#00875A]">
                    Patient Protection • Section 45
                  </span>
                  <h3 className="font-serif text-xl text-[#18181D] mt-1">
                    Why policy age matters
                  </h3>
                </div>

                <div className="flex bg-[#F7F5EB] p-1 rounded-full border border-[#EAE7DD] text-xs font-bold w-fit">
                  <button
                    type="button"
                    onClick={() => setPolicyAge('under3')}
                    className={`px-3.5 py-1.5 rounded-full cursor-pointer transition-all ${
                      policyAge === 'under3' ? 'bg-white text-[#18181D] shadow-sm' : 'text-slate-500'
                    }`}
                  >
                    Under 3 Years
                  </button>
                  <button
                    type="button"
                    onClick={() => setPolicyAge('over3')}
                    className={`px-3.5 py-1.5 rounded-full cursor-pointer transition-all ${
                      policyAge === 'over3' ? 'bg-[#00875A] text-white shadow-sm' : 'text-slate-500'
                    }`}
                  >
                    3+ Years Old
                  </button>
                </div>

                <div className={`rounded-2xl p-4 border text-xs leading-relaxed ${
                  policyAge === 'over3'
                    ? 'bg-[#EBF7EE] border-[#BDE8C6] text-[#065F46]'
                    : 'bg-[#FFFDF5] border-[#F3D798] text-[#78350F]'
                }`}>
                  {policyAge === 'over3'
                    ? 'After 3 continuous years, insurers cannot reject a claim for old illnesses or past form mistakes. Only proven bill forgery can be challenged.'
                    : 'During the first 3 years, standard waiting periods (30-day general and 24-month specific illness waits — always waived for accidents) still apply.'}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 gap-3">
                <div className="bg-white rounded-2xl p-4 border border-[#EAE7DD] flex items-start gap-3">
                  <Clock className="h-5 w-5 text-[#4F50FF] shrink-0 mt-0.5" />
                  <div className="text-xs text-[#52525B] leading-relaxed">
                    <strong className="text-[#18181D] block">1-Hour Decision Goal (IRDAI)</strong>
                    Every claim tracks remaining minutes so waiting patients at discharge get answered within 60 minutes.
                  </div>
                </div>
                <div className="bg-white rounded-2xl p-4 border border-[#EAE7DD] flex items-start gap-3">
                  <Layers className="h-5 w-5 text-[#4F50FF] shrink-0 mt-0.5" />
                  <div className="text-xs text-[#52525B] leading-relaxed">
                    <strong className="text-[#18181D] block">2+ Policies Split Fairly</strong>
                    When a hospital attaches multiple health policies, the payable bill splits automatically across them so total payout never exceeds the actual bill.
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* 4 National Registry Checks */}
          <div className="bg-white rounded-[28px] border border-[#EAE7DD] p-6 sm:p-8 shadow-sm space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <div className="text-[11px] font-bold uppercase tracking-widest text-[#FF6B3D]">
                  AUTOMATIC CHECKS ON EVERY CLAIM
                </div>
                <h3 className="font-serif text-2xl text-[#18181D] mt-0.5">
                  Four Indian Standards Built In
                </h3>
              </div>

              <div className="flex flex-wrap gap-1.5">
                {NATIONAL_CHECKS.map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveCheck(tab.id)}
                    className={`px-3.5 py-1.5 rounded-full text-xs font-bold transition-all cursor-pointer ${
                      activeCheck === tab.id
                        ? 'bg-[#18181D] text-white'
                        : 'bg-[#F7F5EB] text-[#52525B] hover:text-[#18181D]'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="bg-[#F7F5EB] rounded-2xl p-5 sm:p-6 border border-[#EAE7DD] grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
              <div className="md:col-span-7 space-y-1.5">
                <div className="flex items-center gap-2 text-xs font-bold text-[#4F50FF]">
                  <span className="px-2 py-0.5 rounded-full bg-white border border-[#C7C8FA] font-mono text-[10px]">
                    {currentCheck.code}
                  </span>
                  <span>{currentCheck.full}</span>
                </div>
                <p className="text-xs sm:text-sm text-[#3F3F46] leading-relaxed">
                  {currentCheck.what}
                </p>
              </div>
              <div className="md:col-span-5 bg-white rounded-xl p-4 border border-[#EAE7DD] text-xs">
                <div className="flex items-center gap-1.5 font-bold text-[#00875A] mb-1">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>Real Example</span>
                </div>
                <p className="text-[#52525B] leading-relaxed">{currentCheck.example}</p>
              </div>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
