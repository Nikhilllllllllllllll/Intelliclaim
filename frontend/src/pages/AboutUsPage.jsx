import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ShieldCheck, Cpu, Scale, Lock, FileCheck2, EyeOff, ArrowRight, BookOpen, Clock, HeartHandshake
} from 'lucide-react';
import { Navbar } from '../components/layout/Navbar';
import { Footer } from '../components/layout/Footer';
import { JargonTooltip } from '../components/common/JargonTooltip';
import { ClaimLifecycleSection } from '../components/common/ClaimLifecycleSection';

const STORY_TIMELINE = [
  {
    id: 'before',
    step: 'BEFORE',
    label: 'The 4-Hour Wait',
    title: 'A family packs their bags — then waits endlessly at the billing desk',
    desc: 'Traditionally, a hospital emails a multi-page scanned bill. Overworked coordinators re-type fees into spreadsheets while patients sit in corridors unsure why discharge approval is stuck.',
    stat: '35–70 mins average check time per revision',
    tone: '#D97706',
  },
  {
    id: 'intake',
    step: 'STEP 01',
    label: 'Local Intake',
    title: 'Hospital bills read cleanly inside private servers in 2 seconds',
    desc: 'Whether received via hospital portal upload or ABDM HCX electronic data, IntelliClaim reads every room fee, test, and medicine locally — keeping Aadhaar masked and off public AI clouds.',
    stat: '< 2s local OCR extraction',
    tone: '#FF6B3D',
  },
  {
    id: 'forensics',
    step: 'STEP 02',
    label: 'Photo Check',
    title: 'Four pixel tests spot subtle edits before humans trust the numbers',
    desc: 'Edited digits, digital whiteout rectangles, or stripped metadata show up on visual heatmaps — while harmless WhatsApp photo compression is calibrated so clean scans are never unfairly blamed.',
    stat: '4 independent tamper layers checked',
    tone: '#4F50FF',
  },
  {
    id: 'math',
    step: 'STEP 03',
    label: 'Fair Law Math',
    title: 'Every rupee rule cited transparently in everyday language',
    desc: 'Instead of vague scores, officers see exact room-rent caps, hospital registry checks, doctor verification, and policy protections spelled out line by line.',
    stat: '100% clause-backed rupee breakdown',
    tone: '#05404A',
  },
  {
    id: 'discharge',
    step: 'OUTCOME',
    label: 'Calm Discharge',
    title: 'Honest families go home smoothly; forged bills stay safely locked',
    desc: 'Genuine patients walk out with fast cashless vouchers. Altered scans pause quietly for Special Investigation Unit review with legal-ready evidence.',
    stat: 'Within the 1-hour IRDAI discharge deadline',
    tone: '#00875A',
  },
];

const COMPROMISE_PILLARS = [
  {
    id: 'offline',
    icon: Cpu,
    title: 'Zero External Cloud Leaks',
    short: 'Medical files stay strictly on your own servers.',
    detail: 'Patient discharge papers, Aadhaar details, and hospital invoices are sensitive under Indian privacy law. IntelliClaim runs optical text reading and pixel forensics completely locally — zero hospital documents leave for external third-party AI APIs.',
    example: 'Even if your hospital or insurer runs completely disconnected from public LLM services, every forensic check and line parser keeps working smoothly.',
  },
  {
    id: 'math',
    icon: FileCheck2,
    title: 'Plain Reasons, Never Black Boxes',
    short: 'Every rupee deduction cites a real policy rule.',
    detail: 'Insurance decisions affect families directly and can be challenged before an Insurance Ombudsman. We never reject or cut a bill based on a hidden probability number — every line item shows clear rupee math and highlighted image regions.',
    example: 'Instead of "Risk: 84%", an officer reads: "Daily room billed at ₹7,000 exceeds ₹5,000 (1% policy limit) for a confirmed 2-day admission."',
  },
  {
    id: 'safety',
    icon: EyeOff,
    title: 'Deliberate Human Clicks Only',
    short: 'No stray keystroke can approve or escalate money.',
    detail: 'Claims reviewers juggle hospital calls, policy wording, and billing tables simultaneously. We intentionally disabled all single-letter keyboard shortcuts across every approval, query, and fraud action.',
    example: 'Every payout decision requires a deliberate pointer click plus an explicit confirmation modal before issuing any cashless voucher.',
  },
  {
    id: 'indian',
    icon: Scale,
    title: 'Built Natively for Indian Claims',
    short: 'Designed around IRDAI circulars, not foreign hospital codes.',
    detail: 'Foreign insurance software assumes standardized Western billing codes. Indian hospitals issue wildly varied printed and scanned itemized sheets — IntelliClaim normalizes local billing terms and enforces Indian statutory law automatically.',
    example: 'Built-in support for IRDAI 1-hour timelines, Section 45 3-year protections, Schedule I consumables, ROHINI clinic IDs, and NMC doctor registries.',
  },
];

export function AboutUsPage() {
  const [activeTimelineIdx, setActiveTimelineIdx] = useState(0);
  const [activePillarId, setActivePillarId] = useState('offline');

  const currentStory = STORY_TIMELINE[activeTimelineIdx];
  const currentPillar = COMPROMISE_PILLARS.find((p) => p.id === activePillarId) || COMPROMISE_PILLARS[0];
  const PillarIcon = currentPillar.icon;

  return (
    <div className="min-h-screen bg-[#F7F5EB] text-[#18181D] font-sans flex flex-col">
      <Navbar />

      <main className="max-w-6xl mx-auto w-full px-6 md:px-10 py-12 space-y-14 flex-1">
        {/* 1. Narrative Hero + Quick Context */}
        <section className="bg-white rounded-[28px] border border-[#EAE7DD] p-8 sm:p-12 shadow-sm">
          <div className="max-w-3xl">
            <span className="text-[11px] font-bold uppercase tracking-widest text-[#4F50FF]">
              ABOUT INTELLICLAIM
            </span>
            <h1 className="font-serif text-4xl sm:text-5xl lg:text-[52px] font-normal text-[#18181D] mt-2.5 mb-5 leading-[1.08]">
              Built to bring fairness and speed back to{' '}
              <span className="italic text-[#4F50FF]">hospital discharges.</span>
            </h1>
            <p className="text-sm sm:text-base text-[#52525B] leading-relaxed mb-7">
              Across India, families wait hours at hospital counters while teams check room-rent limits by hand, squint at blurry scans for tampered rupee totals, and trade scattered clarification emails. IntelliClaim brings{' '}
              <JargonTooltip term="TPA" context="Helps Third-Party Administrators approve honest cashless bills within the 1-hour discharge window." />{' '}
              reviewers, fraud specialists, and hospital desks into one calm, explainable platform.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link
                to="/compliance"
                className="px-6 py-3 rounded-full bg-[#4F50FF] hover:bg-[#3C3DE6] text-white text-xs font-bold inline-flex items-center gap-2 transition-colors"
              >
                <span>Privacy & Regulatory Standards</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
              <Link
                to="/manual"
                className="px-5 py-3 rounded-full bg-[#F7F5EB] hover:bg-[#EAE7DD] text-[#18181D] text-xs font-bold inline-flex items-center gap-2 transition-colors"
              >
                <BookOpen className="h-3.5 w-3.5 text-[#4F50FF]" />
                <span>Reference User Manual</span>
              </Link>
            </div>
          </div>
        </section>

        {/* 2. Interactive Timeline Story ("How a Discharge Goes From Wait to Relief") */}
        <section className="space-y-6">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
            <div>
              <span className="text-[11px] font-bold uppercase tracking-widest text-[#4F50FF]">
                OUR STORY IN PRACTICE
              </span>
              <h2 className="font-serif text-3xl sm:text-4xl text-[#18181D] mt-1">
                From billing desk bottleneck to <span className="italic text-[#4F50FF]">calm resolution</span>
              </h2>
            </div>
            <span className="text-xs text-[#52525B] inline-flex items-center gap-1.5">
              <Clock className="h-3.5 w-3.5 text-[#4F50FF]" />
              Click any step below to explore how discharge improves
            </span>
          </div>

          <div className="bg-white rounded-[28px] border border-[#EAE7DD] p-6 sm:p-8 shadow-sm space-y-6">
            {/* Clickable Timeline Tabs */}
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
              {STORY_TIMELINE.map((item, idx) => {
                const isActive = idx === activeTimelineIdx;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setActiveTimelineIdx(idx)}
                    style={isActive ? { borderColor: item.tone, backgroundColor: '#F7F5EB' } : {}}
                    className={`p-3.5 rounded-2xl border text-left transition-all cursor-pointer ${
                      isActive
                        ? 'shadow-sm border-2'
                        : 'border-[#EAE7DD] hover:border-[#D4D0C5] bg-white'
                    }`}
                  >
                    <span
                      className="text-[10px] font-bold uppercase tracking-wider block"
                      style={{ color: isActive ? item.tone : '#71717A' }}
                    >
                      {item.step}
                    </span>
                    <span className="text-xs font-bold text-[#18181D] mt-0.5 block">
                      {item.label}
                    </span>
                  </button>
                );
              })}
            </div>

            {/* Active Timeline Detail Panel */}
            <div className="bg-[#F7F5EB] rounded-2xl p-6 sm:p-8 border border-[#EAE7DD] grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
              <div className="md:col-span-8 space-y-2.5">
                <h3 className="font-serif text-2xl sm:text-3xl text-[#18181D] leading-snug">
                  {currentStory.title}
                </h3>
                <p className="text-sm text-[#52525B] leading-relaxed">
                  {currentStory.desc}
                </p>
              </div>
              <div className="md:col-span-4 bg-white rounded-2xl p-5 border border-[#EAE7DD] text-center space-y-1.5">
                <HeartHandshake className="h-6 w-6 mx-auto" style={{ color: currentStory.tone }} />
                <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  KEY SHIFT
                </div>
                <div className="text-xs sm:text-sm font-bold text-[#18181D]">
                  {currentStory.stat}
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* 3. Interactive Pillars Selector ("Four Things We Refuse to Compromise On") */}
        <section className="space-y-6">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-widest text-[#4F50FF]">
              ENGINEERING PHILOSOPHY
            </span>
            <h2 className="font-serif text-3xl sm:text-4xl text-[#18181D] mt-1">
              Four promises we never compromise on
            </h2>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
            <div className="lg:col-span-5 grid grid-cols-1 gap-3">
              {COMPROMISE_PILLARS.map((pillar) => {
                const Icon = pillar.icon;
                const isSelected = pillar.id === activePillarId;
                return (
                  <button
                    key={pillar.id}
                    type="button"
                    onClick={() => setActivePillarId(pillar.id)}
                    className={`p-4 rounded-2xl border text-left transition-all cursor-pointer flex items-start gap-3.5 ${
                      isSelected
                        ? 'bg-[#4F50FF] text-white border-[#4F50FF] shadow-sm'
                        : 'bg-white text-[#18181D] border-[#EAE7DD] hover:border-[#C7C8FA]'
                    }`}
                  >
                    <span
                      className={`h-9 w-9 rounded-xl flex items-center justify-center shrink-0 mt-0.5 ${
                        isSelected ? 'bg-white/20 text-white' : 'bg-[#E9E8FD] text-[#4F50FF]'
                      }`}
                    >
                      <Icon className="h-4 w-4" />
                    </span>
                    <div>
                      <div className="text-xs sm:text-sm font-bold">{pillar.title}</div>
                      <div className={`text-xs mt-0.5 ${isSelected ? 'text-white/85' : 'text-[#52525B]'}`}>
                        {pillar.short}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="lg:col-span-7 bg-[#E8E8FF] rounded-[28px] border border-[#D8D6EE] p-7 sm:p-9 flex flex-col justify-between">
              <div className="space-y-4">
                <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white text-[#3A3BE0] text-[11px] font-bold">
                  <PillarIcon className="h-3.5 w-3.5" />
                  <span>SELECTED PRINCIPLE</span>
                </div>
                <h3 className="font-serif text-3xl text-[#18181D] leading-tight">
                  {currentPillar.title}
                </h3>
                <p className="text-sm text-[#3F3F46] leading-relaxed">
                  {currentPillar.detail}
                </p>
              </div>

              <div className="mt-6 bg-white rounded-2xl p-4 sm:p-5 border border-[#D8D6EE]">
                <div className="text-[10px] font-bold uppercase tracking-wider text-[#4F50FF] mb-1">
                  REAL-WORLD EXAMPLE
                </div>
                <p className="text-xs text-[#3F3F46] leading-relaxed">
                  {currentPillar.example}
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* 4. Interactive Claim Lifecycle Section (Replaces Live Reasoning Example) */}
        <ClaimLifecycleSection />

        {/* 5. Clean Gateway Bridge to Combined Compliance Page (/compliance Option B) */}
        <section className="grid grid-cols-1 md:grid-cols-2 gap-5">
          <Link
            to="/compliance#privacy"
            className="bg-white rounded-2xl p-6 border border-[#EAE7DD] hover:border-[#4F50FF]/50 transition-all group flex items-start justify-between gap-4"
          >
            <div className="space-y-1.5">
              <div className="inline-flex items-center gap-2 text-xs font-bold text-[#05404A]">
                <Lock className="h-4 w-4" />
                <span>DATA PRIVACY & DPDP ACT 2023</span>
              </div>
              <h3 className="font-serif text-xl text-[#18181D] group-hover:text-[#4F50FF] transition-colors">
                How patient Aadhaar and hospital files stay protected
              </h3>
              <p className="text-xs text-[#52525B] leading-relaxed">
                Explore offline OCR processing, live PII masking toggles, role isolation, and audit logs.
              </p>
            </div>
            <ArrowRight className="h-4 w-4 text-slate-400 group-hover:text-[#4F50FF] shrink-0 mt-1" />
          </Link>

          <Link
            to="/compliance#regulatory"
            className="bg-white rounded-2xl p-6 border border-[#EAE7DD] hover:border-[#4F50FF]/50 transition-all group flex items-start justify-between gap-4"
          >
            <div className="space-y-1.5">
              <div className="inline-flex items-center gap-2 text-xs font-bold text-[#4F50FF]">
                <ShieldCheck className="h-4 w-4" />
                <span>REGULATORY & EXCHANGE ARCHITECTURE</span>
              </div>
              <h3 className="font-serif text-xl text-[#18181D] group-hover:text-[#4F50FF] transition-colors">
                Try the live IRDAI room-cap math & Section 45 explorer
              </h3>
              <p className="text-xs text-[#52525B] leading-relaxed">
                Test 1% daily limits interactively alongside ABDM HCX exchange and Indian medical registries.
              </p>
            </div>
            <ArrowRight className="h-4 w-4 text-slate-400 group-hover:text-[#4F50FF] shrink-0 mt-1" />
          </Link>
        </section>
      </main>

      <Footer />
    </div>
  );
}
