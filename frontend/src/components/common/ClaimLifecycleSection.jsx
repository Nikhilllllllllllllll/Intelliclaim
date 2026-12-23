import React, { useState, useEffect, useRef } from 'react';
import {
  ScanLine, ShieldAlert, Scale, MousePointerClick, CheckCircle2,
  FileCheck2, Eye, ChevronUp, ChevronDown
} from 'lucide-react';
import { JargonTooltip } from './JargonTooltip';

export function ClaimLifecycleSection() {
  const [activeStage, setActiveStage] = useState(0);
  const [scanView, setScanView] = useState('ela'); // Stage 2 interactive toggle
  const [outcomeMode, setOutcomeMode] = useState('approve'); // Stage 5 interactive toggle
  const stageRefs = useRef([]);

  const lifecycleStages = [
    {
      id: 'stage-1',
      badge: 'STAGE 01 • HOSPITAL DESK UPLOAD',
      icon: ScanLine,
      title: 'The hospital uploads the discharge bill locally',
      plainDesc: (
        <>
          Before the patient checks out, the hospital{' '}
          <JargonTooltip term="TPA" context="Here, TPA desk coordinators upload the discharge summary and itemized bill directly into IntelliClaim instead of emailing scattered PDFs.">
            TPA
          </JargonTooltip>{' '}
          desk sends the bill either as structured{' '}
          <JargonTooltip term="ABDM HCX" context="Electronic hospital billing packet sent directly through India's national digital health claim exchange.">
            ABDM HCX
          </JargonTooltip>{' '}
          data or a scanned PDF. Our offline{' '}
          <JargonTooltip term="OCR" context="Reads printed prices, medicines, and dates directly on your private server without ever uploading patient records to public clouds.">
            OCR
          </JargonTooltip>{' '}
          reads every line right away while masking Aadhaar details.
        </>
      ),
      previewTitle: 'Offline Intake & Aadhaar Privacy Screen',
      previewTag: '00:02s Elapsed',
    },
    {
      id: 'stage-2',
      badge: 'STAGE 02 • VISUAL PHOTO CHECK',
      icon: ShieldAlert,
      title: 'Hidden image checks inspect every pixel before math runs',
      plainDesc: (
        <>
          If a dishonest clinic edits a room charge from ₹3,000 to ₹48,000 using editing software, ordinary software misses it. IntelliClaim checks{' '}
          <JargonTooltip term="ELA" context="Highlights edited digits on the scanned bill in bright contrast so fake rupee totals cannot hide behind identical fonts.">
            ELA
          </JargonTooltip>{' '}
          compression patterns,{' '}
          <JargonTooltip term="CLAHE" context="Balances dim phone lighting or shadows on uploaded scans so whiteout covers and pasted boxes become clearly visible.">
            CLAHE
          </JargonTooltip>{' '}
          surface noise, and hidden{' '}
          <JargonTooltip term="EXIF" context="Reveals whether the hospital PDF came straight from a clinic billing machine or passed through photo-editing software.">
            EXIF
          </JargonTooltip>{' '}
          file stamps automatically.
        </>
      ),
      previewTitle: 'Pixel Tamper Inspection Mode',
      previewTag: '00:05s Elapsed',
    },
    {
      id: 'stage-3',
      badge: 'STAGE 03 • INDIAN LAW & REGISTRY CHECKS',
      icon: Scale,
      title: 'Policy caps and verified medical registries check every line',
      plainDesc: (
        <>
          Next, IntelliClaim checks Indian rules cleanly in rupees: the{' '}
          <JargonTooltip term="1% SI Rule" context="Checks whether the billed daily room bed stays within 1% of the patient's Sum Insured coverage (for example, ₹5,000/day on a ₹5L policy).">
            1% SI Rule
          </JargonTooltip>{' '}
          for room rent, non-payable{' '}
          <JargonTooltip term="Schedule I" context="Separates excluded disposables like gloves, cotton, or admission kits clearly with rupee breakdowns.">
            Schedule I
          </JargonTooltip>{' '}
          supplies, hospital{' '}
          <JargonTooltip term="ROHINI" context="Confirms this 13-digit hospital code actually belongs to a verified network clinic before any money is cleared.">
            ROHINI
          </JargonTooltip>{' '}
          ID, doctor{' '}
          <JargonTooltip term="NMC" context="Cross-checks the surgeon's active license so cancelled or fake doctors are caught instantly.">
            NMC
          </JargonTooltip>{' '}
          license, and{' '}
          <JargonTooltip term="Section 45" context="Protects patients whose policies have run 3+ years continuously from unfair non-disclosure rejections.">
            Section 45
          </JargonTooltip>{' '}
          protection.
        </>
      ),
      previewTitle: 'Transparent Statutory Rule Calculation',
      previewTag: '00:08s Elapsed',
    },
    {
      id: 'stage-4',
      badge: 'STAGE 04 • PLAIN-ENGLISH OFFICER REVIEW',
      icon: MousePointerClick,
      title: 'The Claims Officer sees clear reasons — with zero accidental hotkeys',
      plainDesc: (
        <>
          Instead of a confusing AI score, the reviewer reads crisp bullet points right beside the bill photo while tracking the 1-hour{' '}
          <JargonTooltip term="SLA" context="Shows a live countdown so officers clear urgent patient discharges well within the 60-minute IRDAI limit.">
            SLA
          </JargonTooltip>{' '}
          countdown and{' '}
          <JargonTooltip term="PII" context="Keeps patient Aadhaar and mobile contacts masked by default to follow India's DPDP data privacy law.">
            PII
          </JargonTooltip>{' '}
          masking. Keyboard shortcuts stay turned off so a stray keystroke can never clear money accidentally.
        </>
      ),
      previewTitle: 'Claim Review Screen',
      previewTag: '00:45s Review',
    },
    {
      id: 'stage-5',
      badge: 'STAGE 05 • INSTANT VOUCHER OR FRAUD LOCK',
      icon: FileCheck2,
      title: 'Clean families go home fast; altered scans freeze safely for SIU',
      plainDesc: (
        <>
          Clean bills receive an official cashless voucher ID back at the hospital desk so the family walks home relieved. Incomplete bills trigger an exact document checklist. Confirmed tampering freezes payout and routes straight to the{' '}
          <JargonTooltip term="SIU" context="Receives only high-risk tampered cases along with zoomed pixel heatmaps and legal proof dossiers.">
            SIU
          </JargonTooltip>{' '}
          team.
        </>
      ),
      previewTitle: 'Closed-Loop Final Action',
      previewTag: 'Complete',
    },
  ];

  // Observe visible stage during scroll so left progress & pinned right preview stay synchronized
  useEffect(() => {
    if (typeof window === 'undefined' || !('IntersectionObserver' in window)) return;

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const idx = Number(entry.target.getAttribute('data-stage-index'));
            if (!Number.isNaN(idx)) {
              setActiveStage(idx);
            }
          }
        });
      },
      {
        rootMargin: '-28% 0px -42% 0px',
        threshold: 0.15,
      }
    );

    stageRefs.current.forEach((el) => {
      if (el) observer.observe(el);
    });

    return () => observer.disconnect();
  }, []);

  const scrollToStage = (idx) => {
    const clamped = Math.max(0, Math.min(lifecycleStages.length - 1, idx));
    setActiveStage(clamped);
    const targetEl = stageRefs.current[clamped];
    if (targetEl) {
      targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  const renderInteractiveStageVisual = () => {
    if (activeStage === 0) {
      return (
        <div className="space-y-3">
          <div className="bg-[#F7F5EB] rounded-2xl p-4 border border-[#EAE7DD] space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold text-[#FF6B3D] uppercase tracking-wider">Hospital Intake Scan</span>
              <span className="px-2.5 py-0.5 rounded-full bg-[#EBF7EE] text-[#00875A] text-[10px] font-bold">
                100% Local Offline Server
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              <div className="bg-white rounded-xl p-3 border border-[#EAE7DD]">
                <div className="text-[10px] text-slate-400 font-bold">PATIENT IDENTITY</div>
                <div className="font-mono font-bold text-[#18181D] mt-0.5">Aadhaar: XXXX-8921</div>
                <div className="text-[11px] text-[#00875A] mt-0.5 font-semibold">Auto-Masked (<JargonTooltip term="DPDP" context="Privacy protection applied at upload time before any reviewer opens the bill." />)</div>
              </div>
              <div className="bg-white rounded-xl p-3 border border-[#EAE7DD]">
                <div className="text-[10px] text-slate-400 font-bold">EXTRACTED LINES</div>
                <div className="font-serif font-bold text-[#18181D] mt-0.5">14 Bill Rows Read</div>
                <div className="text-[11px] text-[#52525B] mt-0.5">Room, Lab, Pharmacy & GST</div>
              </div>
            </div>
          </div>
          <p className="text-xs text-[#52525B] leading-relaxed">
            Zero patient photos leave your private network — <JargonTooltip term="OCR" context="Extracts bill tables right inside your organization's backend." /> completes in under 2 seconds.
          </p>
        </div>
      );
    }

    if (activeStage === 1) {
      return (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-[#18181D]">Toggle Scan Layer:</span>
            <div className="flex bg-[#F7F5EB] p-1 rounded-full border border-[#DCD8CD] text-[11px] font-bold">
              <button
                type="button"
                onClick={() => setScanView('original')}
                className={`px-3 py-1 rounded-full transition-all cursor-pointer ${
                  scanView === 'original' ? 'bg-white text-[#18181D] shadow-sm' : 'text-slate-500'
                }`}
              >
                Normal View
              </button>
              <button
                type="button"
                onClick={() => setScanView('ela')}
                className={`px-3 py-1 rounded-full transition-all cursor-pointer ${
                  scanView === 'ela' ? 'bg-[#D9383A] text-white shadow-sm' : 'text-slate-500'
                }`}
              >
                Forensic Heatmap
              </button>
            </div>
          </div>

          <div className={`rounded-2xl p-4 border transition-all ${
            scanView === 'ela' ? 'bg-[#18181D] text-white border-[#3F3F46]' : 'bg-[#F7F5EB] text-[#18181D] border-[#EAE7DD]'
          }`}>
            <div className="flex items-center justify-between text-xs pb-2.5 border-b border-current/10">
              <span className="font-semibold">Twin Sharing Bed Total</span>
              <span className={`font-mono font-bold px-2 py-0.5 rounded ${
                scanView === 'ela' ? 'bg-[#FF6B3D] text-white' : 'text-[#18181D]'
              }`}>
                ₹48,000.00
              </span>
            </div>
            <div className="mt-3 text-xs leading-relaxed">
              {scanView === 'original' ? (
                <p className="text-[#52525B]">
                  To the naked eye, the font and rupee alignment look completely normal — traditional OCR reads ₹48,000 without suspecting a thing.
                </p>
              ) : (
                <p className="text-[#FECACA]">
                  <strong>Forensic Alert (<JargonTooltip term="ELA" darkBg context="Highlights changed JPEG pixel blocks so overlaid rupees glow differently from untouched rows." />):</strong> Compression delta spike detected right behind the digits “48,000” — Photoshop layer pasted over an original ₹3,000 charge.
                </p>
              )}
            </div>
          </div>
        </div>
      );
    }

    if (activeStage === 2) {
      return (
        <div className="space-y-3">
          <div className="bg-[#F7F5EB] rounded-2xl p-4 border border-[#EAE7DD] space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-bold text-[#18181D]">Sample Policy: ₹5,00,000 Cover</span>
              <span className="px-2.5 py-0.5 rounded-full bg-[#E9E8FD] text-[#3A3BE0] text-[10px] font-bold">IRDAI Math Active</span>
            </div>
            <div className="grid grid-cols-3 gap-2 text-center text-[11px]">
              <div className="bg-white rounded-xl p-2.5 border border-[#EAE7DD]">
                <div className="text-slate-400 font-bold">ALLOWED CAP</div>
                <div className="font-mono font-bold text-[#00875A] mt-0.5">₹5,000/day</div>
              </div>
              <div className="bg-white rounded-xl p-2.5 border border-[#EAE7DD]">
                <div className="text-slate-400 font-bold">HOSPITAL ID</div>
                <div className="font-mono font-bold text-[#18181D] mt-0.5">ROHINI Verified</div>
              </div>
              <div className="bg-white rounded-xl p-2.5 border border-[#EAE7DD]">
                <div className="text-slate-400 font-bold">SURGEON ID</div>
                <div className="font-mono font-bold text-[#18181D] mt-0.5">NMC Active</div>
              </div>
            </div>
            <div className="text-xs text-[#3F3F46] pt-1">
              Policy has 4.2 years tenure → <JargonTooltip term="Section 45" context="Stops arbitrary non-disclosure rejection on policies older than 3 years unless deliberate forgery is proved." /> patient protection is automatically respected.
            </div>
          </div>
        </div>
      );
    }

    if (activeStage === 3) {
      return (
        <div className="space-y-3">
          <div className="bg-[#FFF4F2] border border-[#FACAC4] rounded-2xl p-4 space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-bold text-[#D9383A] inline-flex items-center gap-1.5">
                <Eye className="h-3.5 w-3.5" /> Plain-English Finding Note
              </span>
              <span className="font-mono text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-white text-[#D9383A] border border-[#FACAC4]">
                SLA: 42m Left
              </span>
            </div>
            <ul className="list-disc pl-4 space-y-1 text-xs text-[#7F1D1D]">
              <li>Room billed 7 nights against a 2-day discharge stay (<JargonTooltip term="LOS" context="Hospital admission/discharge timestamps mismatch the billed room days." /> mismatch).</li>
              <li>Non-medical <JargonTooltip term="Schedule I" context="Gloves & patient kit items moved clearly into non-payable deductions." /> items separated transparently.</li>
            </ul>
            <div className="bg-white rounded-xl p-2.5 border border-[#F5B7B1] text-[11px] text-[#52525B]">
              <strong>Deliberate Click Safety:</strong> Hotkeys stay disabled — every payout or escalation requires a deliberate pointer click + confirmation popup.
            </div>
          </div>
        </div>
      );
    }

    return (
      <div className="space-y-3">
        <div className="flex flex-wrap gap-1.5">
          {[
            { id: 'approve', label: 'Clean Bill → Approve', color: '#00875A' },
            { id: 'query', label: 'Missing Page → Query', color: '#D97706' },
            { id: 'siu', label: 'Edited PDF → SIU Lab', color: '#D9383A' },
          ].map((btn) => (
            <button
              key={btn.id}
              type="button"
              onClick={() => setOutcomeMode(btn.id)}
              style={outcomeMode === btn.id ? { backgroundColor: btn.color, color: '#FFFFFF' } : {}}
              className={`px-3 py-1.5 rounded-full text-[11px] font-bold transition-all cursor-pointer border ${
                outcomeMode === btn.id ? 'border-transparent shadow-sm' : 'bg-[#F7F5EB] border-[#DCD8CD] text-[#18181D]'
              }`}
            >
              {btn.label}
            </button>
          ))}
        </div>

        <div className="bg-[#F7F5EB] rounded-2xl p-4 border border-[#EAE7DD] text-xs space-y-2">
          {outcomeMode === 'approve' && (
            <>
              <div className="font-bold text-[#00875A] flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4" />
                Pre-Auth Voucher Issued Instantly (HCX-2026-9041)
              </div>
              <p className="text-[#3F3F46] leading-relaxed">
                Hospital billing desk receives a clean settlement letter and cashless clearance voucher immediately — the family leaves without waiting hours at discharge.
              </p>
            </>
          )}
          {outcomeMode === 'query' && (
            <>
              <div className="font-bold text-[#B45309]">Structured Query Sent Back to Hospital Desk</div>
              <p className="text-[#3F3F46] leading-relaxed">
                Instead of vague rejection emails, the hospital gets an exact item list asking only for the missing implant invoice or itemized breakup.
              </p>
            </>
          )}
          {outcomeMode === 'siu' && (
            <>
              <div className="font-bold text-[#D9383A]">Payout Frozen & Escalated to SIU Forensics</div>
              <p className="text-[#3F3F46] leading-relaxed">
                Investigators receive zoomed tamper proof, EXIF software headers, and an exportable legal <JargonTooltip term="Ombudsman Dossier" context="Protects the insurer cleanly if a confirmed forgery denial is reviewed before the Insurance Ombudsman." />.
              </p>
            </>
          )}
        </div>
      </div>
    );
  };

  return (
    <section id="claim-lifecycle" className="space-y-8">
      <div className="space-y-3">
        <span className="text-[11px] font-bold uppercase tracking-widest text-[#4F50FF]">
          CLAIM LIFECYCLE
        </span>
        <h2 className="font-serif text-3xl sm:text-4xl text-[#18181D]">
          How a Claim Journeys Through <span className="italic text-[#4F50FF]">IntelliClaim</span>
        </h2>
        <p className="text-sm text-[#52525B] max-w-2xl leading-relaxed">
          Scroll down slowly to trace one hospital discharge bill step by step — bringing each stage into clear focus one at a time alongside the live interactive card on the right.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-start">
        {/* Left Scrollytelling Column: Reveals one active stage at a time as mouse scrolls down */}
        <div className="lg:col-span-6 space-y-6">
          {lifecycleStages.map((stage, idx) => {
            const Icon = stage.icon;
            const isActive = idx === activeStage;
            return (
              <div
                key={stage.id}
                ref={(el) => {
                  stageRefs.current[idx] = el;
                }}
                data-stage-index={idx}
                onClick={() => scrollToStage(idx)}
                className={`rounded-3xl p-6 sm:p-7 border transition-all duration-500 cursor-pointer ${
                  isActive
                    ? 'bg-white border-[#4F50FF]/45 shadow-[0_14px_40px_rgba(79,80,255,0.08)] opacity-100 scale-100'
                    : 'bg-white/60 border-[#EAE7DD] opacity-40 hover:opacity-75 scale-[0.985]'
                }`}
              >
                <div className="flex items-center justify-between mb-3.5">
                  <span className={`text-[11px] font-bold uppercase tracking-wider ${
                    isActive ? 'text-[#4F50FF]' : 'text-slate-400'
                  }`}>
                    {stage.badge}
                  </span>
                  <span className={`h-9 w-9 rounded-xl flex items-center justify-center shrink-0 transition-colors ${
                    isActive ? 'bg-[#4F50FF] text-white' : 'bg-[#EAE7DD] text-slate-500'
                  }`}>
                    <Icon className="h-4 w-4" />
                  </span>
                </div>

                <h3 className="font-serif text-xl sm:text-2xl font-normal text-[#18181D] mb-2.5 leading-snug">
                  {stage.title}
                </h3>

                <p className="text-xs sm:text-sm text-[#52525B] leading-relaxed">
                  {stage.plainDesc}
                </p>
              </div>
            );
          })}
        </div>

        {/* Right Sticky Interactive Stage Visualizer (Tracks viewport cleanly during scroll) */}
        <div className="lg:col-span-6 lg:sticky lg:top-20 self-start">
          <div className="bg-white rounded-[28px] border border-[#EAE7DD] shadow-[0_12px_40px_rgba(24,24,29,0.05)] p-6 sm:p-8 space-y-6">
            <div className="flex items-center justify-between border-b border-[#F2EFE8] pb-4">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-widest text-[#4F50FF] block">
                  STEP {activeStage + 1} OF {lifecycleStages.length} • {lifecycleStages[activeStage].previewTag}
                </span>
                <h4 className="font-serif text-xl text-[#18181D] mt-0.5">
                  {lifecycleStages[activeStage].previewTitle}
                </h4>
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => scrollToStage(activeStage - 1)}
                  disabled={activeStage === 0}
                  aria-label="Previous claim stage"
                  className="p-2 rounded-full border border-[#DCD8CD] hover:bg-[#F7F5EB] disabled:opacity-35 cursor-pointer"
                >
                  <ChevronUp className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => scrollToStage(activeStage + 1)}
                  disabled={activeStage === lifecycleStages.length - 1}
                  aria-label="Next claim stage"
                  className="p-2 rounded-full border border-[#DCD8CD] hover:bg-[#F7F5EB] disabled:opacity-35 cursor-pointer"
                >
                  <ChevronDown className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>

            <div key={activeStage} className="min-h-[210px] flex flex-col justify-center">
              {renderInteractiveStageVisual()}
            </div>

            <div className="pt-3 border-t border-[#F2EFE8] flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                {lifecycleStages.map((s, idx) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => scrollToStage(idx)}
                    aria-label={`Jump to stage ${idx + 1}`}
                    className={`h-2 rounded-full transition-all cursor-pointer ${
                      idx === activeStage ? 'w-8 bg-[#4F50FF]' : 'w-2.5 bg-[#DCD8CD] hover:bg-slate-400'
                    }`}
                  />
                ))}
              </div>
              <span className="text-[11px] font-medium text-slate-400">
                Scroll left cards or click dots
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
