import React, { useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  ArrowRight, ArrowDown, ScanLine, ShieldAlert, Scale, Workflow
} from 'lucide-react';
import { Navbar } from '../components/layout/Navbar';
import { Footer } from '../components/layout/Footer';
import { JargonTooltip } from '../components/common/JargonTooltip';
import { ROLE_CONFIG } from '../config/roles';

/** Minimal hairline animated arrow connecting adjacent pipeline cards horizontally or vertically. */
function FlowConnector({ direction = 'right', className = '' }) {
  const isDown = direction === 'down';
  return (
    <div
      aria-hidden="true"
      className={`flex items-center justify-center shrink-0 select-none ${className}`}
    >
      {isDown ? (
        <svg width="18" height="30" viewBox="0 0 18 30" fill="none">
          <path d="M9 2V24" stroke="#D5D1C5" strokeWidth="1.5" strokeLinecap="round" />
          <path
            d="M9 2V24"
            stroke="#4F50FF"
            strokeWidth="1.65"
            strokeLinecap="round"
            strokeDasharray="8 28"
            className="icl-flow-dash"
          />
          <path
            d="M4.5 19.5L9 24.5L13.5 19.5"
            stroke="#4F50FF"
            strokeWidth="1.65"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="icl-arrowhead-y"
          />
        </svg>
      ) : (
        <svg width="32" height="18" viewBox="0 0 32 18" fill="none">
          <path d="M2 9H26" stroke="#D5D1C5" strokeWidth="1.5" strokeLinecap="round" />
          <path
            d="M2 9H26"
            stroke="#4F50FF"
            strokeWidth="1.65"
            strokeLinecap="round"
            strokeDasharray="8 28"
            className="icl-flow-dash"
          />
          <path
            d="M21 4.5L26.5 9L21 13.5"
            stroke="#4F50FF"
            strokeWidth="1.65"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="icl-arrowhead-x"
          />
        </svg>
      )}
    </div>
  );
}

/** Smooth Z-pattern hairline S-bridge routing desktop flow from Stage 2 bottom into Stage 3 top. */
function PipelineRowBridge() {
  return (
    <div aria-hidden="true" className="hidden lg:block relative h-14 w-full select-none">
      <div className="absolute inset-y-0 left-[20%] right-[20%]">
        <div className="absolute top-0 right-0 w-1/2 h-[calc(50%+0.75px)] border-r-[1.5px] border-b-[1.5px] border-[#D5D1C5] rounded-br-2xl" />
        <div className="absolute top-[calc(50%-0.75px)] bottom-[5px] left-0 w-1/2 border-l-[1.5px] border-t-[1.5px] border-[#D5D1C5] rounded-tl-2xl" />

        <div className="absolute top-[calc(50%-0.75px)] left-4 right-4 h-[1.5px] overflow-hidden">
          <div className="icl-bridge-beam absolute inset-y-0 left-full w-24 bg-gradient-to-r from-transparent via-[#4F50FF] to-transparent" />
        </div>

        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 bg-[#F7F5EB] px-2 flex items-center justify-center">
          <svg width="16" height="14" viewBox="0 0 16 14" fill="none" className="icl-arrowhead-left">
            <path d="M13 7H3" stroke="#4F50FF" strokeWidth="1.6" strokeLinecap="round" />
            <path d="M7.5 2.5L3 7L7.5 11.5" stroke="#4F50FF" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>

        <div className="absolute bottom-0 left-[0.75px] -translate-x-1/2 flex items-center justify-center">
          <svg width="14" height="10" viewBox="0 0 14 10" fill="none" className="icl-arrowhead-y">
            <path d="M2.5 2.5L7 7.5L11.5 2.5" stroke="#4F50FF" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>
      </div>
    </div>
  );
}

const ROLE_CARD_CONTENT = {
  hospital: {
    side: 'left',
    image: '/images/role-hospital.png',
    alt: 'Hospital TPA desk staff assisting a patient at reception',
    objectClass: 'object-cover object-center',
    ringColors: { '--icl-ring-c1': '#FF6B3D', '--icl-ring-c2': '#FF9770', '--icl-ring-c3': '#FFD8CC' },
    hoverTint: 'to-[#FFF4EE]/85',
    subtitle: 'Hospital Billing & Discharge Staff',
    summary: 'The hospital desk that prepares patient bills and coordinates cashless approval before discharge.',
    tasks: [
      { label: 'Submit & Pre-Check Bills', desc: 'Upload scanned bills and discharge papers while catching missing details early.' },
      { label: 'Reply & Download Vouchers', desc: 'Answer insurer queries fast and download approval letters so families can go home.' },
    ],
  },
  admin: {
    ringColors: { '--icl-ring-c1': '#05404A', '--icl-ring-c2': '#0E8A9E', '--icl-ring-c3': '#A7EBF4' },
    hoverTint: 'to-[#EBF9FA]/85',
    subtitle: 'Operations Leadership & Auditors',
    summary: 'Company leaders and compliance managers who oversee claims speed, financial savings, and system access.',
    tasks: [
      { label: 'Track Company Speed & Savings', desc: 'Monitor 1-hour approval performance, stopped overbilling, and download reports.' },
      { label: 'Manage Staff & Verified Registries', desc: 'Control login accounts, verify hospital and doctor databases, and audit past claim decisions.' },
    ],
  },
  siu: {
    ringColors: { '--icl-ring-c1': '#C98200', '--icl-ring-c2': '#FFAE00', '--icl-ring-c3': '#FFE7A3' },
    hoverTint: 'to-[#FFF8E5]/85',
    subtitle: 'Special Fraud Investigation Team',
    summary: 'Fraud specialists who step in only when the system spots suspicious edits, fake doctors, or billing scams.',
    tasks: [
      { label: 'Inspect Tampered Documents', desc: 'Zoom into edited rupee amounts, digital whiteouts, and photo-altered scans before payout.' },
      { label: 'Uncover Repeated Fraud Rings', desc: 'Spot suspicious clusters across clinics or doctors and export court-ready proof dossiers.' },
    ],
  },
  officer: {
    side: 'right',
    image: '/images/role-officer.jpg',
    alt: 'Claims officers reviewing denial reports and checklists at dual monitors',
    objectClass: 'object-cover object-top',
    ringColors: { '--icl-ring-c1': '#4F50FF', '--icl-ring-c2': '#8A8CFF', '--icl-ring-c3': '#CFD6FF' },
    hoverTint: 'to-[#EEF0FF]/90',
    subtitle: 'Insurance Claim Reviewer',
    summary: 'Front-line insurance reviewers who verify each hospital bill line-by-line and decide the final payout.',
    tasks: [
      { label: 'Clear Urgent Discharges on Time', desc: 'Review incoming cashless bills sorted by urgency so patients are not kept waiting past 1 hour.' },
      { label: 'Approve Fairly & Explain Deductions', desc: 'Check room-rent rules, apply multi-policy splits, query missing bills, or issue approval vouchers.' },
    ],
  },
};

export function HomePage() {
  const { hash } = useLocation();

  useEffect(() => {
    if (hash === '#how-it-works') {
      document.getElementById('how-it-works')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, [hash]);

  const pipelineStages = [
    {
      step: 'INGEST & OCR',
      icon: ScanLine,
      tags: ['Local PyMuPDF & RapidOCR', 'Zero Cloud Uploads', 'Instant Aadhaar Masking'],
      title: 'Local Offline Bill Parsing',
      desc: (
        <>
          Accepts <JargonTooltip term="ABDM HCX" context="Direct digital claim bills sent from hospitals without messy email attachments." /> electronic bills or multi-page hospital PDFs via offline <JargonTooltip term="OCR" context="Reads typed prices and items cleanly on your own servers so patient Aadhaar never leaves." /> — ensuring personal patient data stays strictly inside your private servers.
        </>
      ),
    },
    {
      step: 'PIXEL FORENSICS',
      icon: ShieldAlert,
      tags: ['ELA & CLAHE Analysis', 'WhatsApp DQT Calibration', 'EXIF Audit'],
      title: 'Multi-Modal Tamper Shield',
      desc: (
        <>
          Combines <JargonTooltip term="ELA" context="Spots altered rupees by comparing subtle JPEG compression differences across the bill photo." />, <JargonTooltip term="CLAHE" context="Levels lighting shadows so digital whiteout patches stand out." />, WhatsApp <JargonTooltip term="DQT" context="Prevents false alarms on harmless WhatsApp-compressed patient uploads." /> calibration, and <JargonTooltip term="EXIF" context="Flags scans saved inside photo-editing apps instead of real clinic scanners." /> checks before payout.
        </>
      ),
    },
    {
      step: 'IRDAI COMPLIANCE',
      icon: Scale,
      tags: ['1% SI Room-Rent Caps', 'Schedule I Consumables', '38 ICD-10 Pathways'],
      title: 'Statutory & Clinical Math',
      desc: (
        <>
          Automatically calculates <JargonTooltip term="1% SI Rule" context="Checks daily hospital bed limits strictly by policy Sum Insured rules." /> caps, co-surgery splits, <JargonTooltip term="Schedule I" context="Lists non-medical gloves, cotton, and kits clearly for transparent review." /> consumables, 38 <JargonTooltip term="ICD-10" context="Matches medicines and tests against the patient's medical diagnosis." /> pathways, and <JargonTooltip term="Section 45" context="Protects policies running 3+ continuous years from unfair rejections." /> rules.
        </>
      ),
    },
    {
      step: 'CLOSED-LOOP ACTION',
      icon: Workflow,
      tags: ['1-Click Cashless Voucher', 'Direct Hospital Queries', 'Suspicious 🚩(Requires Fraud Review)'],
      title: 'Zero-Gap Team Resolution',
      desc: (
        <>
          Issues instant cashless vouchers on verified clean claims, sends itemized query checklists straight back to hospital billing desks, and routes suspected tampering to{' '}
          <span className="whitespace-nowrap">
            <JargonTooltip term="SIU" context="Specialist fraud investigators examine tampered documents with legal proof tools." />.
          </span>
        </>
      ),
    },
  ];

  const renderPipelineCard = (stage) => {
    const Icon = stage.icon;
    return (
      <div
        key={stage.step}
        className="group icl-card-elevate relative hover:z-30 bg-white rounded-[24px] p-6 sm:p-8 border border-[#EAE7DD] flex flex-col justify-between min-h-[248px] shadow-sm"
      >
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 rounded-[inherit] overflow-hidden">
          <div className="absolute inset-0 bg-gradient-to-br from-transparent via-transparent to-[#F5F6FF]/75 opacity-0 group-hover:opacity-100 transition-opacity duration-500 ease-out" />
        </div>
        <div aria-hidden="true" className="pointer-events-none absolute -inset-px rounded-[inherit] z-20">
          <div className="icl-border-ring" />
        </div>

        <div className="relative z-10 flex flex-col h-full justify-between gap-6">
          <div>
            <div className="flex items-center justify-between gap-4 pb-4 mb-5 border-b border-[#EFECE4]">
              <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#4F50FF]">
                {stage.step}
              </span>
              <span className="h-8 w-8 rounded-[9px] border border-[#E7E4DA] bg-[#FAF9F5] text-[#3F3F46] group-hover:border-[#4F50FF]/35 group-hover:bg-[#F5F6FF] group-hover:text-[#4F50FF] flex items-center justify-center shrink-0 transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)]">
                <Icon className="h-4 w-4" strokeWidth={1.75} />
              </span>
            </div>

            <h3 className="font-sans text-[21px] sm:text-[23px] font-semibold text-[#141418] tracking-[-0.022em] leading-[1.26] mb-3">
              {stage.title}
            </h3>
            <p className="text-[13.5px] sm:text-[14.5px] text-[#52525B] leading-[1.7] max-w-[60ch]">
              {stage.desc}
            </p>
          </div>

          {stage.tags && (
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 pt-4 border-t border-[#EFECE4]">
              {stage.tags.map((tag) => (
                <span
                  key={tag}
                  className="inline-flex items-center gap-2 text-[12px] font-medium text-[#27272A] tracking-[-0.005em]"
                >
                  <span
                    aria-hidden="true"
                    className="h-1.5 w-1.5 rounded-[1px] bg-[#4F50FF]/75 group-hover:bg-[#4F50FF] shrink-0 transition-colors duration-300"
                  />
                  <span>{tag}</span>
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
    );
  };

  const renderRoleCard = (role) => {
    const info = ROLE_CARD_CONTENT[role.id];
    const hasImage = Boolean(info?.image);
    const isImageRight = info?.side === 'right';

    return (
      <div
        key={role.id}
        className={`group icl-card-elevate hover:z-30 bg-white rounded-[24px] border border-[#DFDDF0] shadow-[0_6px_24px_rgba(24,24,29,0.04)] flex flex-col sm:flex-row relative ${
          isImageRight ? 'sm:flex-row-reverse' : ''
        }`}
      >
        {/* Ambient subtle hover background wash beneath content */}
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 rounded-[inherit] overflow-hidden">
          <div
            className={`absolute inset-0 bg-gradient-to-br from-transparent via-transparent ${info.hoverTint} opacity-0 group-hover:opacity-100 transition-opacity duration-500 ease-out`}
          />
        </div>
        {/* Full-perimeter animated gradient boundary covering static 1px border on hover */}
        <div aria-hidden="true" className="pointer-events-none absolute -inset-px rounded-[inherit] z-20">
          <div className="icl-border-ring" style={info.ringColors} />
        </div>

        {hasImage && (
          <div className="shrink-0 sm:w-[42%] p-3 sm:p-3.5 relative z-10 flex">
            <div className="w-full h-52 sm:h-full min-h-[210px] rounded-2xl overflow-hidden bg-[#F7F5EB]">
              <img
                src={info.image}
                alt={info.alt}
                className={`w-full h-full transition-transform duration-600 ease-[cubic-bezier(0.22,1,0.36,1)] group-hover:scale-[1.05] ${info.objectClass}`}
              />
            </div>
          </div>
        )}

        <div className="flex-1 p-6 sm:p-7 flex flex-col justify-center gap-4 relative z-10">
          <div className="space-y-2.5">
            <span
              className="inline-block px-3 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider"
              style={{ backgroundColor: role.theme.softCard, color: role.theme.badgeText }}
            >
              {info.subtitle}
            </span>

            <h3 className="font-serif text-2xl font-normal text-[#18181D] leading-snug">
              {role.label}
            </h3>

            <p className="text-xs sm:text-[13px] text-[#52525B] leading-relaxed">
              {info.summary}
            </p>
          </div>

          <div className={`grid gap-2.5 ${hasImage ? 'grid-cols-1' : 'grid-cols-1 sm:grid-cols-2'}`}>
            {info.tasks.map((task) => (
              <div
                key={task.label}
                className="rounded-xl bg-[#F9F8F3]/90 group-hover:bg-white/95 border border-[#EAE7DD] p-3.5 transition-all duration-300 ease-out"
              >
                <div className="flex items-center gap-2 text-xs font-bold text-[#18181D] mb-1">
                  <span className="h-2 w-2 rounded-full shrink-0" style={{ backgroundColor: role.theme.accent }} />
                  <span>{task.label}</span>
                </div>
                <p className="text-[11px] sm:text-xs text-[#52525B] leading-relaxed">
                  {task.desc}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-[#F7F5EB] text-[#18181D] font-sans flex flex-col">
      <Navbar blendBottom />

      {/* 1. FULL-SCREEN RESPONSIVE HERO COVER (Navbar 67px + Hero calc(100dvh - 67px) = 100% viewport fit) */}
      <section className="relative w-full h-[calc(100dvh-67px)] min-h-[460px] flex flex-col items-center justify-end overflow-hidden">
        <img
          src="/images/hero-family.jpg"
          alt="Happy family spending time together outdoors"
          className="absolute inset-0 w-full h-full object-cover object-[center_20%] sm:object-[center_22%]"
        />

        {/* Balanced full-width vignette + deep bottom focus scrim for centered readability */}
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-gradient-to-t from-[#0C0D14]/88 via-[#0C0D14]/45 via-50% to-[#0C0D14]/10"
        />

        <div className="relative z-10 w-full max-w-5xl mx-auto px-5 sm:px-10 pb-16 sm:pb-24 md:pb-28 pt-12 flex flex-col items-center justify-center text-center">
          <h1 className="w-full text-center font-serif text-[32px] sm:text-5xl lg:text-[56px] xl:text-[62px] font-normal text-white leading-[1.08] tracking-tight mb-3 sm:mb-4 drop-shadow-[0_4px_20px_rgba(0,0,0,0.45)]">
            Health claims made <span className="italic text-[#C7CEFF]">for real life.</span>
          </h1>

          <p className="text-xs sm:text-base text-[#F7F5EB]/95 leading-relaxed max-w-3xl mx-auto text-center mb-6 sm:mb-7 drop-shadow-[0_2px_12px_rgba(0,0,0,0.5)]">
            Behind every hospital bill is a family waiting to go home. IntelliClaim reads discharge bills, checks IRDAI statutory limits, and catches silent document tampering in seconds.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-3 sm:gap-4 w-full sm:w-auto mx-auto">
            <Link
              to="/about"
              className="group icl-btn-gradient w-full sm:w-auto min-w-[180px] px-7 py-3 rounded-full text-white text-sm font-bold shadow-lg shadow-[#121216]/30 inline-flex items-center justify-center gap-2"
            >
              <span>Know About Us</span>
              <ArrowRight className="h-4 w-4 transition-transform duration-300 group-hover:translate-x-1" />
            </Link>

            <a
              href="#how-it-works"
              className="group icl-btn-light-slide w-full sm:w-auto min-w-[172px] px-6 py-3 rounded-full text-[#18181D] border border-white/50 text-sm font-bold shadow-lg shadow-[#121216]/20 inline-flex items-center justify-center gap-2"
            >
              <span>How It Works</span>
              <ArrowDown className="h-4 w-4 text-[#4F50FF] transition-transform duration-300 group-hover:translate-y-0.5" />
            </a>
          </div>
        </div>
      </section>

      {/* 2. HOW INTELLICLAIM WORKS — Perfectly Aligned Hover Boxes with Color Slide Gradients */}
      <section id="how-it-works" className="scroll-mt-20 px-5 sm:px-6 md:px-12 py-16 sm:py-20 md:py-28 max-w-7xl mx-auto w-full">
        <div className="text-center mb-12 sm:mb-16 space-y-4 sm:space-y-5 max-w-5xl mx-auto">
          <div className="text-xs font-bold uppercase tracking-widest text-[#4F50FF]">
            How It Works
          </div>
          <h2 className="font-serif text-3xl sm:text-4xl md:text-5xl font-normal text-[#18181D] tracking-tight leading-tight">
            From hospital upload to verified payout in four clear steps
          </h2>
          <p className="text-sm sm:text-base text-[#52525B] max-w-3xl mx-auto leading-relaxed pt-1">
            Every decision combines document forensics, offline medical OCR, and statutory policy logic — explained in plain language instead of opaque black-box scores.
          </p>
        </div>

        {/* 2-Row Asymmetric Bento Flow (7+5 / 5+7) Linked by Animated Flow Arrows */}
        <div className="flex flex-col">
          <div className="grid grid-cols-1 lg:grid-cols-[7fr_auto_5fr] gap-y-2 lg:gap-x-3 items-stretch">
            {renderPipelineCard(pipelineStages[0])}
            <FlowConnector direction="right" className="hidden lg:flex" />
            <FlowConnector direction="down" className="flex lg:hidden py-1.5" />
            {renderPipelineCard(pipelineStages[1])}
          </div>

          <PipelineRowBridge />
          <FlowConnector direction="down" className="flex lg:hidden py-3" />

          <div className="grid grid-cols-1 lg:grid-cols-[5fr_auto_7fr] gap-y-2 lg:gap-x-3 items-stretch">
            {renderPipelineCard(pipelineStages[2])}
            <FlowConnector direction="right" className="hidden lg:flex" />
            <FlowConnector direction="down" className="flex lg:hidden py-1.5" />
            {renderPipelineCard(pipelineStages[3])}
          </div>
        </div>
      </section>

      {/* 3. FOUR PURPOSE-BUILT WORKSPACES — Aligned 2x2 Rectangles with Color Slide Gradients */}
      <section className="bg-[#E8E8FF] py-16 sm:py-20 md:py-24 px-5 sm:px-6 md:px-12 mt-4">
        <div className="max-w-7xl mx-auto">
          <div className="text-center mb-12 sm:mb-14 space-y-4 sm:space-y-5 max-w-5xl mx-auto">
            <div className="text-xs font-bold uppercase tracking-widest text-[#1E22AA]">
              Role Architecture
            </div>
            <h2 className="font-serif text-3xl sm:text-4xl md:text-5xl font-normal text-[#18181D] tracking-tight leading-tight">
              Four distinct workspaces crafted for <span className="italic text-[#4F50FF]">how teams actually work</span>
            </h2>
            <p className="text-sm sm:text-base text-[#52525B] max-w-3xl mx-auto leading-relaxed pt-1">
              Each person involved in a patient’s cashless claim logs into tools built strictly for their exact job — explained clearly without guesswork.
            </p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
            {renderRoleCard(ROLE_CONFIG.hospital)}
            {renderRoleCard(ROLE_CONFIG.admin)}
            {renderRoleCard(ROLE_CONFIG.siu)}
            {renderRoleCard(ROLE_CONFIG.officer)}
          </div>
        </div>
      </section>

      <Footer />
    </div>
  );
}
