import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Map, Zap, CheckSquare, CheckCircle2, ArrowRight, ArrowLeft,
  Compass, ShieldAlert
} from 'lucide-react';
import { PortalShell } from '../components/layout/PortalShell';
import { useAuth } from '../context/AuthContext';

/**
 * Renders either a real screenshot (imageSrc) OR clean SVG layout blocks,
 * overlaid with curved SVG callout arrows pointing from numbered side cards
 * directly to the exact feature/button.
 */
function VisualScreenMapCard({ screen, accent, softBg }) {
  const [subTabIdx, setSubTabIdx] = useState(0);
  const [activePin, setActivePin] = useState(0);

  const hasSubTabs = Array.isArray(screen.subTabs) && screen.subTabs.length > 0;
  const view = hasSubTabs ? screen.subTabs[subTabIdx] || screen.subTabs[0] : screen;

  useEffect(() => {
    setSubTabIdx(0);
    setActivePin(0);
  }, [screen.id]);

  useEffect(() => {
    setActivePin(0);
  }, [subTabIdx]);

  const pin = view.pins[activePin] || view.pins[0];
  const vbWidth = view.vbWidth || 1000;
  const vbHeight = view.vbHeight || 420;
  const imgX = view.imgX ?? 210;
  const imgY = view.imgY ?? 22;
  const imgW = view.imgW ?? 580;
  const imgH = view.imgH ?? 360;

  return (
    <div className="bg-white rounded-3xl border border-[#EAE7DD] p-5 sm:p-7 space-y-5 shadow-sm">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <span
            className="inline-block px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider mb-1.5"
            style={{ backgroundColor: softBg, color: accent }}
          >
            {screen.stepLabel}
          </span>
          <h2 className="font-serif text-2xl sm:text-3xl text-[#18181D]">{screen.name}</h2>
          <p className="text-xs sm:text-sm text-[#52525B] mt-1 max-w-2xl leading-relaxed">
            {screen.summary}
          </p>
        </div>

        <Link
          to={screen.route}
          className="px-4 py-2 rounded-full border border-[#D4D0C5] hover:bg-[#F7F5EB] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 shrink-0 self-start sm:self-center"
        >
          <span>{screen.openLabel || 'Open Screen'}</span>
          <ArrowRight className="h-3.5 w-3.5" style={{ color: accent }} />
        </Link>
      </div>

      {/* Optional 2-tab screenshot switcher (used for Claim Review Screen Tab 1 vs Tab 2) */}
      {hasSubTabs && (
        <div className="flex flex-wrap gap-2 bg-[#F7F5EB] p-1.5 rounded-xl border border-[#EAE7DD] w-fit">
          {screen.subTabs.map((st, idx) => (
            <button
              key={st.label}
              type="button"
              onClick={() => setSubTabIdx(idx)}
              style={idx === subTabIdx ? { backgroundColor: '#FFFFFF', color: '#18181D' } : {}}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-bold cursor-pointer transition-all ${
                idx === subTabIdx ? 'shadow-sm border border-[#EAE7DD]' : 'text-[#52525B] hover:text-[#18181D]'
              }`}
            >
              {st.label}
            </button>
          ))}
        </div>
      )}

      {/* Annotated Screenshot / Diagram Canvas with Curved SVG Callout Arrows */}
      <div className="relative bg-[#F7F5EB] rounded-2xl border border-[#EAE7DD] p-3 sm:p-5 overflow-x-auto">
        <svg
          viewBox={`0 0 ${vbWidth} ${vbHeight}`}
          className="w-full min-w-[780px] h-auto block select-none"
          role="img"
          aria-label={`${screen.name} annotated map`}
        >
          <defs>
            <marker
              id={`arrow-${screen.id}-${subTabIdx}`}
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill={accent} />
            </marker>
            <marker
              id={`arrow-muted-${screen.id}-${subTabIdx}`}
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="5.2"
              markerHeight="5.2"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#94A3B8" />
            </marker>
            <clipPath id={`clip-${screen.id}-${subTabIdx}`}>
              <rect x={imgX} y={imgY} width={imgW} height={imgH} rx="14" />
            </clipPath>
          </defs>

          {view.imageSrc ? (
            <>
              <rect
                x={imgX - 2}
                y={imgY - 2}
                width={imgW + 4}
                height={imgH + 4}
                rx="15"
                fill="#FFFFFF"
                stroke="#DCD8CD"
                strokeWidth="1.5"
              />
              <image
                href={view.imageSrc}
                x={imgX}
                y={imgY}
                width={imgW}
                height={imgH}
                preserveAspectRatio="xMidYMid meet"
                clipPath={`url(#clip-${screen.id}-${subTabIdx})`}
              />
            </>
          ) : (
            <>
              <rect x="215" y="28" width="490" height="324" rx="18" fill="#FFFFFF" stroke="#DCD8CD" strokeWidth="1.5" />
              <rect x="215" y="28" width="490" height="32" rx="18" fill="#FAFAF7" />
              <rect x="215" y="46" width="490" height="14" fill="#FAFAF7" />
              <line x1="215" y1="60" x2="705" y2="60" stroke="#EAE7DD" strokeWidth="1" />
              <circle cx="235" cy="44" r="4" fill="#FACAC4" />
              <circle cx="249" cy="44" r="4" fill="#F3D798" />
              <circle cx="263" cy="44" r="4" fill="#BDE8C6" />
              <text x="460" y="48" textAnchor="middle" fontSize="11" fontWeight="700" fill="#52525B">
                {view.mockTitle}
              </text>
              {(view.blocks || []).map((blk, i) => (
                <g key={i}>
                  <rect
                    x={blk.x}
                    y={blk.y}
                    width={blk.w}
                    height={blk.h}
                    rx={blk.rx || 10}
                    fill={blk.fill || '#F7F5EB'}
                    stroke={blk.stroke || '#EAE7DD'}
                    strokeWidth="1"
                  />
                  {blk.label && (
                    <text
                      x={blk.x + blk.w / 2}
                      y={blk.y + blk.h / 2 + 4}
                      textAnchor="middle"
                      fontSize={blk.fontSize || 10}
                      fontWeight={blk.bold ? '700' : '600'}
                      fill={blk.textColor || '#18181D'}
                    >
                      {blk.label}
                    </text>
                  )}
                </g>
              ))}
            </>
          )}

          {/* Curved Arrows from Side Callout Pills to Target Pins */}
          {view.pins.map((p, idx) => {
            const isActive = idx === activePin;
            const strokeColor = isActive ? accent : '#64748B';
            const cardW = p.cardW || 184;
            const cardH = p.cardH || 44;
            return (
              <g key={p.num} onClick={() => setActivePin(idx)} className="cursor-pointer">
                <path
                  d={p.curve}
                  fill="none"
                  stroke={strokeColor}
                  strokeWidth={isActive ? 2.6 : 1.5}
                  strokeDasharray={isActive ? 'none' : '4 3'}
                  opacity={isActive ? 1 : 0.72}
                  markerEnd={`url(#${isActive ? 'arrow' : 'arrow-muted'}-${screen.id}-${subTabIdx})`}
                />

                <rect
                  x={p.cardX}
                  y={p.cardY}
                  width={cardW}
                  height={cardH}
                  rx="11"
                  fill={isActive ? softBg : '#FFFFFF'}
                  stroke={isActive ? accent : '#DCD8CD'}
                  strokeWidth={isActive ? 2 : 1.2}
                />
                <circle
                  cx={p.cardX + 17}
                  cy={p.cardY + cardH / 2}
                  r="9.5"
                  fill={isActive ? accent : '#EAE7DD'}
                />
                <text
                  x={p.cardX + 17}
                  y={p.cardY + cardH / 2 + 3.5}
                  textAnchor="middle"
                  fontSize="9.5"
                  fontWeight="800"
                  fill={isActive ? '#FFFFFF' : '#18181D'}
                >
                  {p.num}
                </text>
                <text
                  x={p.cardX + 33}
                  y={p.cardY + 18}
                  fontSize="10.2"
                  fontWeight="700"
                  fill="#18181D"
                >
                  {p.title}
                </text>
                <text
                  x={p.cardX + 33}
                  y={p.cardY + 32}
                  fontSize="9"
                  fill="#52525B"
                >
                  {p.short}
                </text>

                <circle
                  cx={p.tx}
                  cy={p.ty}
                  r={isActive ? 11 : 8.5}
                  fill={isActive ? accent : '#FFFFFF'}
                  stroke={isActive ? '#FFFFFF' : strokeColor}
                  strokeWidth="2.2"
                />
                <text
                  x={p.tx}
                  y={p.ty + 3.2}
                  textAnchor="middle"
                  fontSize="9.5"
                  fontWeight="800"
                  fill={isActive ? '#FFFFFF' : '#18181D'}
                >
                  {p.num}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Active Pin Tip */}
      {pin && (
        <div
          className="rounded-2xl p-4 sm:p-5 border flex flex-col sm:flex-row sm:items-center gap-3"
          style={{ backgroundColor: softBg, borderColor: '#EAE7DD' }}
        >
          <span
            className="h-8 w-8 rounded-full text-white text-xs font-extrabold flex items-center justify-center shrink-0"
            style={{ backgroundColor: accent }}
          >
            {pin.num}
          </span>
          <div className="text-xs sm:text-sm space-y-0.5 leading-relaxed">
            <div className="font-bold text-[#18181D]">{pin.title}</div>
            <p className="text-[#3F3F46]">{pin.tip}</p>
          </div>
          <span className="text-[11px] text-slate-500 sm:ml-auto shrink-0">
            Click any pin or arrow
          </span>
        </div>
      )}
    </div>
  );
}

const PERSONA_TOURS = {
  officer: {
    introBadge: 'CLAIMS OFFICER ROLE TOUR',
    welcomeTitle: 'Welcome to your Claim Review Screen',
    welcomeDesc:
      'Explore real screenshots of every screen you use daily. Click any numbered arrow to see what that feature does and when to click it.',
    screens: [
      {
        id: 'off-queue',
        stepLabel: 'Step 1 • Start Here',
        name: 'Claims Queue',
        route: '/queue',
        summary: 'All pending claims in one place — sorted by urgency, search, and clear status tags.',
        imageSrc: '/tour/officer/claims-queue.png',
        vbWidth: 1000,
        vbHeight: 444,
        imgX: 210,
        imgY: 22,
        imgW: 580,
        imgH: 400,
        pins: [
          { num: 1, title: 'Search Bar', short: 'Find any claim fast', cardX: 8, cardY: 142, tx: 350, ty: 171, curve: 'M 192 164 Q 260 140 340 168', tip: 'Search by patient name, policy number, ROHINI hospital code, or Claim Ref No.' },
          { num: 2, title: 'Signed Insurance Doc', short: 'Identity verified', cardX: 8, cardY: 230, tx: 374, ty: 248, curve: 'M 192 252 Q 280 280 364 252', tip: 'Shows whether the patient’s original signed insurance form is on file and matched to the bill.' },
          { num: 3, title: 'Completed Archive', short: 'Approved & Rejected', cardX: 808, cardY: 22, tx: 694, ty: 49, curve: 'M 808 44 Q 752 16 704 45', tip: 'Opens Completed Records where all finished Approved and Totally Rejected claims live read-only.' },
          { num: 4, title: 'Refresh Queue', short: 'Pull latest updates', cardX: 808, cardY: 78, tx: 748, ty: 49, curve: 'M 808 100 Q 790 66 758 53', tip: 'Refreshes the queue, urgency bars, and counters with newly submitted claims and hospital replies.' },
          { num: 5, title: 'SLA Urgency Bar', short: 'Red claims first', cardX: 808, cardY: 134, tx: 718, ty: 112, curve: 'M 808 156 Q 765 130 729 116', tip: 'Click Urgent (<15m), Moderate (15–30m), or Enough (30m+) to filter claims by time left.' },
          { num: 6, title: 'Status & Time Filters', short: 'Narrow down quickly', cardX: 808, cardY: 190, tx: 655, ty: 171, curve: 'M 808 212 Q 730 198 666 174', tip: 'Filter by review status (Looks Clean, Enquired Hospital, Suspicious, etc.) or remaining time.' },
          { num: 7, title: 'Review Button', short: 'Opens Claim Review', cardX: 808, cardY: 246, tx: 744, ty: 248, curve: 'M 808 268 Q 780 264 755 251', tip: 'Only clicking the Review button opens that claim — clicking anywhere else on the row does nothing.' },
        ],
      },
      {
        id: 'off-work',
        stepLabel: 'Step 2 • Main Desk',
        name: 'Claim Review Screen',
        route: '/queue',
        openLabel: 'Pick a Claim',
        summary: 'Review the hospital bill and signed form on the left, check payouts and line cuts on the right, and decide cleanly at the bottom.',
        subTabs: [
          {
            label: 'Tab 1: Final Payable Summary',
            imageSrc: '/tour/officer/claim-review-tab1.png',
            vbWidth: 1000,
            vbHeight: 420,
            imgX: 210,
            imgY: 32,
            imgW: 580,
            imgH: 346,
            pins: [
              { num: 1, title: 'Hospital Bill', short: 'Uploaded invoice', cardX: 8, cardY: 42, tx: 410, ty: 65, curve: 'M 192 64 Q 305 26 399 61', tip: 'Displays the hospital’s itemized bill so you can check every charge side by side.' },
              { num: 2, title: 'Signed Insurance Doc', short: 'Original claim form', cardX: 8, cardY: 106, tx: 460, ty: 65, curve: 'M 192 128 Q 330 100 449 69', tip: 'Switch to verify the patient’s original signed insurance document and identity.' },
              { num: 3, title: 'Final Payable Summary', short: 'Tab 1 total & note', cardX: 8, cardY: 174, tx: 545, ty: 48, curve: 'M 192 196 Q 360 155 535 53', tip: 'Shows the net payable rupee amount, diagnosis note, Hospital Reply card, or Multi-Policy Split.' },
              { num: 4, title: 'Bill Breakdown', short: 'Tab 2 line rows', cardX: 8, cardY: 240, tx: 603, ty: 48, curve: 'M 192 262 Q 390 220 593 53', tip: 'Lists every billed item, cuts applied, officer notes, and lets you adjust deductions.' },
              { num: 5, title: 'Patient & History', short: 'Tab 3 policy info', cardX: 8, cardY: 306, tx: 657, ty: 48, curve: 'M 192 328 Q 420 280 647 53', tip: 'Shows patient profile, sum insured balance, hospital details, and history timeline.' },
              { num: 6, title: 'PII Masking', short: 'Hide Aadhaar / phone', cardX: 808, cardY: 34, tx: 712, ty: 48, curve: 'M 808 56 Q 760 22 722 45', tip: 'Masks Aadhaar and phone numbers by default to follow India’s privacy law (DPDP Act).' },
              { num: 7, title: 'Download Letter', short: 'Official PDF copy', cardX: 808, cardY: 112, tx: 731, ty: 150, curve: 'M 808 134 Q 770 130 742 146', tip: 'Downloads a clean 1-page A4 settlement letter PDF summarizing approved rupees and rules.' },
              { num: 8, title: 'Approve Cashless', short: 'Issue voucher & pay', cardX: 808, cardY: 204, tx: 636, ty: 359, curve: 'M 808 226 Q 720 265 644 349', tip: 'Confirms final payout, generates a Voucher ID, and moves the claim to Completed Records.' },
              { num: 9, title: 'Raise Query', short: 'Ask missing proof', cardX: 808, cardY: 270, tx: 694, ty: 359, curve: 'M 808 292 Q 748 310 701 349', tip: 'Pauses approval and sends a clear message + document checklist to the Hospital Query Inbox.' },
              { num: 10, title: 'Escalate to SIU', short: 'Send to fraud team', cardX: 808, cardY: 336, tx: 748, ty: 359, curve: 'M 808 358 Q 780 368 759 361', tip: 'Locks payout and sends the claim with attached findings to SIU Fraud Investigators.' },
            ],
          },
          {
            label: 'Tab 2: Bill Breakdown',
            imageSrc: '/tour/officer/claim-review-tab2.png',
            vbWidth: 1000,
            vbHeight: 420,
            imgX: 210,
            imgY: 32,
            imgW: 580,
            imgH: 342,
            pins: [
              { num: 1, title: 'Hospital Bill', short: 'Left invoice pane', cardX: 8, cardY: 56, tx: 410, ty: 65, curve: 'M 192 78 Q 305 32 399 61', tip: 'Verify each line item against the printed hospital bill on the left.' },
              { num: 2, title: 'Signed Insurance Doc', short: 'Left signed form', cardX: 8, cardY: 132, tx: 460, ty: 65, curve: 'M 192 154 Q 330 112 449 69', tip: 'Switch anytime to verify patient name and signatures.' },
              { num: 3, title: 'Bill Breakdown Tab', short: 'Active line view', cardX: 808, cardY: 32, tx: 603, ty: 48, curve: 'M 808 54 Q 705 12 613 44', tip: 'Displays Total Sum Breakdown (bill total vs sum of rows) and line-by-line notes.' },
              { num: 4, title: 'Adjust Deductions', short: 'Reason for Cut menu', cardX: 808, cardY: 96, tx: 741, ty: 92, curve: 'M 808 118 Q 775 95 752 93', tip: 'Click to open per-row deduction inputs with a ready Reason for Cut dropdown and note field.' },
              { num: 5, title: 'Approve Cashless', short: 'Confirm & pay', cardX: 808, cardY: 204, tx: 636, ty: 355, curve: 'M 808 226 Q 720 265 644 345', tip: 'Authorizes the net payable amount after deductions are finalized.' },
              { num: 6, title: 'Raise Query', short: 'Request clarity', cardX: 808, cardY: 270, tx: 694, ty: 355, curve: 'M 808 292 Q 748 308 701 345', tip: 'Ask the hospital for missing item details, discounts, or lab reports.' },
              { num: 7, title: 'Escalate to SIU', short: 'Hold for fraud', cardX: 808, cardY: 336, tx: 748, ty: 355, curve: 'M 808 358 Q 780 365 759 357', tip: 'Freeze payout immediately if any row appears edited, fake, or duplicated illegally.' },
            ],
          },
        ],
      },
      {
        id: 'off-fraud',
        stepLabel: 'Step 3 • Fraud Alert',
        name: 'Fraud Alert Summary',
        route: '/queue',
        openLabel: 'Pick a Flagged Claim',
        summary: 'A clean summary showing the Fraud Confidence Score, exact issues found, and a working Escalate to SIU button.',
        imageSrc: '/tour/officer/fraud-alert-summary.png',
        vbWidth: 1000,
        vbHeight: 440,
        imgX: 290,
        imgY: 20,
        imgW: 420,
        imgH: 400,
        pins: [
          { num: 1, title: 'Confidence Score', short: 'Strength of fraud alert', cardX: 28, cardY: 124, tx: 395, ty: 146, curve: 'M 212 146 Q 305 110 384 143', tip: 'A higher percentage means stronger signs of bill editing. Officers do not need to read dark heatmaps.' },
          { num: 2, title: 'Exact Issues Found', short: 'Plain-English list', cardX: 786, cardY: 222, tx: 618, ty: 244, curve: 'M 786 244 Q 705 210 629 241', tip: 'Lists every suspicious edit, software signature, or cancelled doctor warning in simple language.' },
          { num: 3, title: 'Escalate to SIU', short: 'Opens Escalate popup', cardX: 786, cardY: 344, tx: 634, ty: 368, curve: 'M 786 366 Q 715 390 645 371', tip: 'Works just like on Claim Review Screen — opens the confirmation popup to route the claim to SIU.' },
        ],
      },
      {
        id: 'off-archive',
        stepLabel: 'Step 4 • Archive',
        name: 'Completed Records',
        route: '/archive',
        summary: 'Locked, read-only history of every Approved and Totally Rejected claim, ready for export or PDF download.',
        imageSrc: '/tour/officer/completed-records.png',
        vbWidth: 1000,
        vbHeight: 342,
        imgX: 210,
        imgY: 42,
        imgW: 580,
        imgH: 258,
        pins: [
          { num: 1, title: 'Export CSV', short: 'Spreadsheet report', cardX: 808, cardY: 26, tx: 698, ty: 76, curve: 'M 808 48 Q 748 28 707 70', tip: 'Downloads all listed completed records as a clean CSV spreadsheet for audits and reporting.' },
          { num: 2, title: 'Refresh Queue', short: 'Latest closed claims', cardX: 808, cardY: 88, tx: 755, ty: 76, curve: 'M 808 110 Q 792 84 766 78', tip: 'Pulls newly approved or rejected claims into the archive list immediately.' },
          { num: 3, title: 'Approved / Rejected', short: 'Final outcome badge', cardX: 8, cardY: 168, tx: 594, ty: 237, curve: 'M 192 190 Q 400 210 583 235', tip: 'Shows clearly whether the claim was Approved (green) or Totally Rejected by SIU (red).' },
          { num: 4, title: 'Voucher ID', short: 'Single auth reference', cardX: 8, cardY: 238, tx: 601, ty: 250, curve: 'M 192 260 Q 400 288 590 253', tip: 'Displays the single official Voucher ID issued on approval (blank if rejected at ₹0).' },
          { num: 5, title: 'Open Button', short: 'Read-only record view', cardX: 808, cardY: 222, tx: 752, ty: 241, curve: 'M 808 244 Q 780 245 763 242', tip: 'Opens the finished claim in read-only mode so you can review details without editing buttons.' },
        ],
      },
    ],
    decisions: [
      { tone: 'green', title: 'Looks Clean or Cuts Verified', action: 'Approve Cashless', desc: 'Patient details match, no editing alert is open, and rupee cuts (if any) are confirmed.' },
      { tone: 'amber', title: 'Genuine but Missing Proof', action: 'Raise Query', desc: 'A report, barcode sticker, or clear breakup is missing. Approval pauses until the hospital replies.' },
      { tone: 'red', title: 'Edited, Fake, or Collusion', action: 'Escalate to SIU', desc: 'Possible tampering, cancelled doctor, or fraud sign inside a reply. Payout locks immediately.' },
    ],
    tasks: [
      { title: 'Pick an urgent claim in Claims Queue', route: '/queue', desc: 'Click Urgent (<15m) on the SLA Urgency Bar and click Review.' },
      { title: 'Check a bill & adjust a deduction', route: '/queue', desc: 'Open Claims Queue, click Review on any claim, go to Tab 2 (Bill Breakdown), and try the Reason for Cut dropdown.' },
      { title: 'View Completed Records archive', route: '/archive', desc: 'Confirm approved claims show one voucher and stay read-only.' },
    ],
  },

  siu: {
    introBadge: 'SIU INVESTIGATOR ROLE TOUR',
    welcomeTitle: 'Welcome to the Fraud Investigation Desk',
    welcomeDesc:
      'Explore real screenshots of your three screens — triage flagged claims, inspect edited bills side by side, and spot repeat hospital or doctor patterns.',
    screens: [
      {
        id: 'siu-queue',
        stepLabel: 'Step 1 • Start Here',
        name: 'Flagged Claims Queue',
        route: '/queue',
        openLabel: 'Open Flagged Queue',
        summary: 'Shows escalated and suspicious claims ready for investigation, with urgency timers, filters, and quick links to Fraud Patterns.',
        imageSrc: '/tour/siu/flagged-queue.png',
        vbWidth: 1000,
        vbHeight: 390,
        imgX: 210,
        imgY: 34,
        imgW: 580,
        imgH: 322,
        pins: [
          { num: 1, title: 'Search Bar', short: 'Find any flagged case', cardX: 8, cardY: 158, tx: 361, ty: 185, curve: 'M 192 180 Q 275 152 350 182', tip: 'Search by patient name, policy number, ROHINI hospital ID, or Claim Ref No.' },
          { num: 2, title: 'Signed Insurance Doc', short: 'Identity verified', cardX: 8, cardY: 234, tx: 384, ty: 256, curve: 'M 192 256 Q 290 282 373 259', tip: 'Confirms the patient’s original signed insurance document was submitted and matched.' },
          { num: 3, title: 'Fraud Patterns', short: 'Linked claims view', cardX: 808, cardY: 18, tx: 633, ty: 63, curve: 'M 808 40 Q 715 16 643 58', tip: 'Opens Linked Claims & Fraud Patterns to check repeat doctors, hospitals, or duplicate bills.' },
          { num: 4, title: 'Completed & Refresh', short: 'Archive + live reload', cardX: 808, cardY: 74, tx: 715, ty: 63, curve: 'M 808 96 Q 765 68 726 64', tip: 'Open Completed Records for finished approvals/rejections, or refresh for newly escalated claims.' },
          { num: 5, title: 'SLA Urgency Bar', short: 'Red claims first', cardX: 808, cardY: 130, tx: 720, ty: 124, curve: 'M 808 152 Q 766 132 731 126', tip: 'Click Urgent (<15m), Moderate (15–30m), or Enough (30m+) to filter claims by time left.' },
          { num: 6, title: 'Status & Time Filters', short: 'Narrow queue fast', cardX: 808, cardY: 186, tx: 639, ty: 185, curve: 'M 808 208 Q 724 196 650 187', tip: 'Switch between Flagged & Rejected or All Queue Cases, and filter by time remaining.' },
          { num: 7, title: 'Inspect Lab', short: 'Opens forensic check', cardX: 808, cardY: 242, tx: 732, ty: 256, curve: 'M 808 264 Q 770 264 743 258', tip: 'Opens that exact claim’s bill inside Bill Forensic Check.' },
        ],
      },
      {
        id: 'siu-lab',
        stepLabel: 'Step 2 • Core Check',
        name: 'Bill Forensic Check',
        route: '/queue',
        openLabel: 'Pick a Flagged Claim',
        summary: 'Compare the submitted bill side by side with Edit Heatmap, Whiteout View, plain-English checks, and lock your final fraud verdict.',
        imageSrc: '/tour/siu/bill-forensic-check.png',
        vbWidth: 1000,
        vbHeight: 442,
        imgX: 230,
        imgY: 28,
        imgW: 540,
        imgH: 384,
        pins: [
          { num: 1, title: '← Claims Queue', short: 'Back to flagged list', cardX: 14, cardY: 24, tx: 265, ty: 41, curve: 'M 198 46 Q 230 22 255 39', tip: 'Return cleanly to Flagged Claims Queue anytime.' },
          { num: 2, title: 'Bill Zoom Controls', short: 'Zoom left bill only', cardX: 14, cardY: 96, tx: 465, ty: 105, curve: 'M 198 118 Q 335 76 454 102', tip: 'Zoom in, zoom out, or reset the submitted bill independently without clipping edges.' },
          { num: 3, title: '4 Plain Checks', short: 'Edit, Whiteout, App', cardX: 14, cardY: 326, tx: 338, ty: 354, curve: 'M 198 348 Q 270 374 327 357', tip: 'Shows Edit Check, Whiteout Check, Editing Software, and Image Quality in plain English.' },
          { num: 4, title: 'Sync Zoom & PDF', short: 'Both bills + report', cardX: 794, cardY: 42, tx: 705, ty: 70, curve: 'M 794 64 Q 750 48 716 68', tip: 'Zoom both panels together, or download the Fraud Report PDF for audit defense.' },
          { num: 5, title: 'Heatmap Layer Tabs', short: 'Edit / Whiteout / Spots', cardX: 794, cardY: 112, tx: 570, ty: 105, curve: 'M 794 134 Q 680 86 581 103', tip: 'Switch between Edit Heatmap, Whiteout View, and Marked Spots to verify edits.' },
          { num: 6, title: 'Final Decision Bar', short: 'Clear or Confirm ₹0', cardX: 794, cardY: 268, tx: 684, ty: 295, curve: 'M 794 290 Q 740 278 695 292', tip: 'Write your finding note, then click Clear & Send to Officer or Confirm Fraud (₹0).' },
          { num: 7, title: 'Issues Found', short: 'Clear alert list', cardX: 794, cardY: 342, tx: 586, ty: 354, curve: 'M 794 364 Q 690 388 597 357', tip: 'Lists every editing anomaly or software tag detected on this exact bill.' },
        ],
      },
      {
        id: 'siu-intel',
        stepLabel: 'Step 3 • Patterns',
        name: 'Linked Claims & Fraud Patterns',
        route: '/siu-intel',
        openLabel: 'Open Fraud Patterns',
        summary: 'Spot repeat doctors, hospitals, or duplicate bill prints across all saved claims.',
        imageSrc: '/tour/siu/fraud-patterns.png',
        vbWidth: 1000,
        vbHeight: 442,
        imgX: 254,
        imgY: 22,
        imgW: 492,
        imgH: 398,
        pins: [
          { num: 1, title: '← Claims Queue', short: 'Return to queue', cardX: 16, cardY: 22, tx: 293, ty: 38, curve: 'M 200 44 Q 248 22 283 36', tip: 'Jump back to Flagged Claims Queue anytime.' },
          { num: 2, title: 'Doctors Flagged', short: 'NMC license check', cardX: 16, cardY: 170, tx: 382, ty: 193, curve: 'M 200 192 Q 290 162 371 189', tip: 'Shows each doctor’s total claims, flagged count, amount, and Needs Check / Clean tag.' },
          { num: 3, title: 'Open in Fraud Lab', short: 'Direct case jump', cardX: 16, cardY: 358, tx: 357, ty: 384, curve: 'M 200 380 Q 280 404 346 387', tip: 'Opens that flagged claim directly inside Bill Forensic Check.' },
          { num: 4, title: 'Case Counters', short: 'Flagged & Checked', cardX: 786, cardY: 64, tx: 677, ty: 86, curve: 'M 786 86 Q 730 62 688 83', tip: 'Shows total flagged claims and how many bills have been scanned for repeat patterns.' },
          { num: 5, title: 'Hospitals Flagged', short: 'ROHINI watch list', cardX: 786, cardY: 172, tx: 618, ty: 193, curve: 'M 786 194 Q 705 164 629 190', tip: 'Highlights hospitals with Watch status versus Verified network facilities.' },
        ],
      },
    ],
    decisions: [
      { tone: 'green', title: 'Harmless WhatsApp / Scan', action: 'Clear & Send to Officer', desc: 'Removes the fraud hold and returns the claim to the Claims Officer marked Cleared by SIU.' },
      { tone: 'amber', title: 'Need More Investigation', action: 'Review Fraud Patterns', desc: 'Check whether the same doctor, hospital, or patient appears in other flagged claims first.' },
      { tone: 'red', title: 'Confirmed Forgery / Fraud', action: 'Confirm Fraud (₹0)', desc: 'Download the Fraud Report PDF and permanently lock the claim at ₹0 payable.' },
    ],
    tasks: [
      { title: 'Review Flagged Claims Queue', route: '/queue', desc: 'Check the urgent red cases and SLA Urgency Bar first.' },
      { title: 'Inspect a bill in Bill Forensic Check', route: '/queue', desc: 'Open Flagged Claims Queue, click Inspect Lab, and try Edit Heatmap, Whiteout View, and zoom.' },
      { title: 'Check Linked Claims & Fraud Patterns', route: '/siu-intel', desc: 'Review Doctors and Hospitals flagged for repeat issues.' },
    ],
  },

  hospital: {
    introBadge: 'HOSPITAL DESK ROLE TOUR',
    welcomeTitle: 'Welcome to your Hospital Cashless Desk',
    welcomeDesc:
      'Explore real screenshots of your three tabs — submit complete claims with the Signed Insurance Doc, reply to insurer questions, and download approval PDFs.',
    screens: [
      {
        id: 'hosp-submit',
        stepLabel: 'Step 1 • Submit',
        name: 'Submit Claim',
        route: '/hospital',
        openLabel: 'Open Hospital Desk',
        summary: 'Enter patient details, upload both required documents, tick the quick checks, and submit in three simple steps.',
        imageSrc: '/tour/hospital/submit-claim.png',
        vbWidth: 1000,
        vbHeight: 470,
        imgX: 294,
        imgY: 20,
        imgW: 413,
        imgH: 430,
        pins: [
          { num: 1, title: 'Summary Strip', short: 'Live claim counts', cardX: 16, cardY: 88, tx: 356, ty: 115, curve: 'M 200 110 Q 275 82 345 111', tip: 'Click Total Claims, Needs Reply, Under Review, or Approved to jump straight to that list.' },
          { num: 2, title: 'Patient & Dates', short: 'Mandatory name', cardX: 16, cardY: 172, tx: 385, ty: 196, curve: 'M 200 194 Q 290 165 374 192', tip: 'Enter the exact patient name, policy number, calendar dates, room type, and diagnosis.' },
          { num: 3, title: 'Hospital Bill', short: 'Drag & drop PDF/JPG', cardX: 16, cardY: 306, tx: 401, ty: 330, curve: 'M 200 328 Q 298 302 390 327', tip: 'Upload the itemized hospital bill or discharge summary (PDF, JPG, or PNG up to 10 MB).' },
          { num: 4, title: 'Tab Switcher', short: '3 desk tabs', cardX: 794, cardY: 38, tx: 608, ty: 63, curve: 'M 794 60 Q 705 26 619 59', tip: 'Switch cleanly between Submit Claim, Queries to Answer, and All Claims.' },
          { num: 5, title: 'Extra Policies', short: 'For 2+ health plans', cardX: 794, cardY: 242, tx: 641, ty: 269, curve: 'M 794 264 Q 720 236 652 265', tip: 'Add secondary or top-up policies here so the insurer can split payouts automatically.' },
          { num: 6, title: 'Signed Insurance Doc', short: 'Mandatory gate', cardX: 794, cardY: 308, tx: 591, ty: 330, curve: 'M 794 330 Q 695 304 602 327', tip: 'Without the patient’s signed form — or if names mismatch — the claim will not be submitted.' },
          { num: 7, title: 'Submit Claim', short: 'Runs identity check', cardX: 794, cardY: 388, tx: 641, ty: 411, curve: 'M 794 410 Q 720 426 652 414', tip: 'Once all 3 checkboxes are ticked, click Submit Claim to send it for insurer review.' },
        ],
      },
      {
        id: 'hosp-query',
        stepLabel: 'Step 2 • Reply Fast',
        name: 'Queries to Answer',
        route: '/hospital',
        openLabel: 'Open Hospital Desk',
        summary: 'See every claim where the insurer asked for extra proof, read the checklist pills, and reply with your file attached.',
        imageSrc: '/tour/hospital/queries-to-answer.png',
        vbWidth: 1000,
        vbHeight: 450,
        imgX: 251,
        imgY: 22,
        imgW: 498,
        imgH: 406,
        pins: [
          { num: 1, title: 'Open Queries List', short: 'Needs Reply items', cardX: 14, cardY: 176, tx: 351, ty: 201, curve: 'M 198 198 Q 272 170 340 197', tip: 'Click any claim card on the left to read the insurer’s full question and checklist.' },
          { num: 2, title: 'Refresh Queries', short: 'Check new asks', cardX: 14, cardY: 104, tx: 430, ty: 172, curve: 'M 198 126 Q 315 112 420 167', tip: 'Pulls newly raised questions from Claims Officers instantly.' },
          { num: 3, title: 'What Insurer Asked', short: 'Note & proof pills', cardX: 794, cardY: 196, tx: 590, ty: 229, curve: 'M 794 218 Q 690 185 601 225', tip: 'Shows the exact clarification message plus pill tags for each document needed.' },
          { num: 4, title: 'Reply & Proof', short: 'Explain & attach', cardX: 794, cardY: 294, tx: 575, ty: 322, curve: 'M 794 316 Q 685 288 586 319', tip: 'Type a clear explanation and optionally attach the PDF/photo requested by the Officer.' },
          { num: 5, title: 'Send Reply', short: 'Sends back to Officer', cardX: 794, cardY: 368, tx: 500, ty: 387, curve: 'M 794 390 Q 645 418 511 390', tip: 'Sends your reply straight back to the reviewing Officer and marks the claim Hospital Replied.' },
        ],
      },
      {
        id: 'hosp-claims',
        stepLabel: 'Step 3 • Track & Download',
        name: 'All Claims',
        route: '/hospital',
        openLabel: 'Open Hospital Desk',
        summary: 'Search and filter every claim from your hospital, expand rows to inspect cuts, answer queries, and download final approval PDFs.',
        imageSrc: '/tour/hospital/all-claims.png',
        vbWidth: 1000,
        vbHeight: 436,
        imgX: 240,
        imgY: 22,
        imgW: 521,
        imgH: 392,
        pins: [
          { num: 1, title: 'Search Box', short: 'Patient / Ref / Policy', cardX: 12, cardY: 158, tx: 355, ty: 187, curve: 'M 196 180 Q 275 152 344 183', tip: 'Find any submission quickly by patient name, policy number, or Claim Ref No.' },
          { num: 2, title: 'Signed Doc Column', short: '✓ On File status', cardX: 12, cardY: 232, tx: 469, ty: 249, curve: 'M 196 254 Q 335 282 458 252', tip: 'Confirms the patient’s Signed Insurance Doc was received and stored safely.' },
          { num: 3, title: 'Status & Voucher ID', short: 'Final auth code', cardX: 12, cardY: 344, tx: 605, ty: 371, curve: 'M 196 366 Q 400 398 594 374', tip: 'Approved claims display a green badge with their unique Voucher ID underneath.' },
          { num: 4, title: 'Status Filters', short: 'One-click filter pills', cardX: 794, cardY: 156, tx: 625, ty: 187, curve: 'M 794 178 Q 710 148 636 183', tip: 'Filter instantly by All, Needs Reply, Under Review, Approved, or Rejected.' },
          { num: 5, title: 'Answer Query', short: 'Jump to reply form', cardX: 794, cardY: 272, tx: 709, ty: 296, curve: 'M 794 294 Q 755 278 720 293', tip: 'Opens that claim directly inside Queries to Answer so you can reply fast.' },
          { num: 6, title: 'Approval PDF', short: 'For Approved claims', cardX: 794, cardY: 348, tx: 709, ty: 371, curve: 'M 794 370 Q 755 384 720 374', tip: 'Shown only on fully Approved claims — downloads the official approval letter for discharge.' },
        ],
      },
    ],
    decisions: [
      { tone: 'green', title: 'Claim Approved', action: 'Download Approval PDF', desc: 'Hand the official approval letter and Voucher ID to the patient family at discharge.' },
      { tone: 'amber', title: 'Insurer Sent a Query', action: 'Send Reply', desc: 'Open Queries to Answer, check the requested proof pills, and attach the missing file.' },
      { tone: 'red', title: 'Missing Signed Doc / Mismatch', action: 'Correct & Re-upload', desc: 'Make sure the patient name on the bill matches the Signed Insurance Doc before submitting.' },
    ],
    tasks: [
      { title: 'Walk through Submit Claim', route: '/hospital', desc: 'Check the 3-step form, calendar dates, and both mandatory upload boxes.' },
      { title: 'Open Queries to Answer', route: '/hospital', desc: 'Read a sample insurer question and see the checklist pill tags.' },
      { title: 'Check All Claims & Approval PDF', route: '/hospital', desc: 'Try searching, filtering by status, and expanding a row to view cuts.' },
    ],
  },

  admin: {
    introBadge: 'ADMIN ROLE TOUR',
    welcomeTitle: 'Welcome to Claims & Savings Overview',
    welcomeDesc:
      'Track turnaround speed, total savings, staff logins, live doctor, hospital, and reference rate lists, plus read-only claim oversight across every hospital.',
    screens: [
      {
        id: 'adm-analytics',
        stepLabel: 'Step 1 • Overview',
        name: 'Claims & Savings Overview',
        route: '/analytics',
        openLabel: 'Open Overview',
        summary: 'See savings from cuts, blocked fraud, 1-hour goal speed, hospital performance, and export the hospital report CSV.',
        imageSrc: '/tour/admin/overview.png',
        vbWidth: 1000,
        vbHeight: 422,
        imgX: 210,
        imgY: 20,
        imgW: 580,
        imgH: 382,
        pins: [
          { num: 1, title: 'Export CSV', short: 'Download summary file', cardX: 12, cardY: 50, tx: 271, ty: 118, curve: 'M 196 72 Q 242 66 266 112', tip: 'Downloads a clean spreadsheet summary of hospital claims, cuts, and clean percentages.' },
          { num: 2, title: 'Users & Registries', short: 'Manage staff & lists', cardX: 12, cardY: 118, tx: 338, ty: 128, curve: 'M 196 140 Q 268 158 330 132', tip: 'Opens Staff Accounts, Doctors List, Network Hospitals, CGHS rates, and the Activity Log.' },
          { num: 3, title: 'View All Claims', short: 'Open Claims Queue', cardX: 12, cardY: 186, tx: 412, ty: 132, curve: 'M 196 208 Q 305 186 404 136', tip: 'Opens the live Claims Queue in read-only oversight mode so you can inspect every claim.' },
          { num: 4, title: '4 Summary Cards', short: 'Savings, fraud & goal', cardX: 12, cardY: 256, tx: 268, ty: 190, curve: 'M 196 278 Q 238 242 262 197', tip: 'Shows Room & Tariff Savings, Blocked Fraud Amount, Approved Claims, and 1-Hour Goal Met.' },
          { num: 5, title: 'Average Check Speed', short: 'IRDAI 1-hour target', cardX: 804, cardY: 66, tx: 674, ty: 88, curve: 'M 804 88 Q 742 64 683 86', tip: 'Shows how fast automatic bill checks run against the 1-hour cashless decision target.' },
          { num: 6, title: 'Hospital Performance', short: 'Clean vs flagged bars', cardX: 804, cardY: 264, tx: 696, ty: 278, curve: 'M 804 286 Q 752 288 705 280', tip: 'Compares each ROHINI hospital’s clean percentage so you spot high-risk facilities fast.' },
        ],
      },
      {
        id: 'adm-console',
        stepLabel: 'Step 2 • Settings & Lists',
        name: 'Staff, Registries & Activity Log',
        route: '/admin',
        openLabel: 'Open Users & Registries',
        summary: 'Switch between Staff Accounts, Registries & Rates, and Activity Log from one clean header.',
        subTabs: [
          {
            label: 'Staff Accounts',
            imageSrc: '/tour/admin/staff-accounts.png',
            vbWidth: 1000,
            vbHeight: 422,
            imgX: 210,
            imgY: 20,
            imgW: 580,
            imgH: 381,
            pins: [
              { num: 1, title: '← Back to Overview', short: 'Return to metrics', cardX: 12, cardY: 22, tx: 234, ty: 39, curve: 'M 196 44 Q 214 38 226 40', tip: 'Takes you straight back to the Claims & Savings Overview page.' },
              { num: 2, title: '3 Single-Row Tabs', short: 'Staff, Lists & Log', cardX: 804, cardY: 62, tx: 752, ty: 92, curve: 'M 804 84 Q 780 76 758 89', tip: 'Switch cleanly between Staff Accounts, Registries & Rates, and Activity Log.' },
              { num: 3, title: 'Reset Password', short: 'Issue new login key', cardX: 804, cardY: 162, tx: 695, ty: 200, curve: 'M 804 184 Q 750 176 703 197', tip: 'Generates a fresh password immediately when a staff member gets locked out.' },
              { num: 4, title: 'Suspend / Activate', short: 'Block or restore access', cardX: 804, cardY: 244, tx: 744, ty: 264, curve: 'M 804 266 Q 775 266 752 265', tip: 'Turn off an inactive staff login instantly, or reactivate it anytime.' },
              { num: 5, title: 'Staff Status Badge', short: 'Active or Suspended', cardX: 804, cardY: 320, tx: 635, ty: 328, curve: 'M 804 342 Q 720 348 644 330', tip: 'Shows at a glance whether each Officer, Hospital, SIU, or Admin account can sign in.' },
            ],
          },
          {
            label: 'Registries & Rates',
            imageSrc: '/tour/admin/registries-rates.png',
            vbWidth: 1000,
            vbHeight: 468,
            imgX: 318,
            imgY: 20,
            imgW: 364,
            imgH: 424,
            pins: [
              { num: 1, title: 'Doctors List (NMC)', short: 'Add or flag doctors', cardX: 28, cardY: 112, cardW: 190, tx: 334, ty: 140, curve: 'M 218 134 Q 276 112 326 137', tip: 'Update doctor IDs or mark cancelled licenses so future claims auto-alert Officers.' },
              { num: 2, title: 'Network Hospitals', short: 'ROHINI list & status', cardX: 782, cardY: 112, cardW: 190, tx: 666, ty: 140, curve: 'M 782 134 Q 724 112 674 137', tip: 'Add empanelled hospitals or mark facilities suspended to block cashless approvals.' },
              { num: 3, title: 'Search CGHS', short: 'Find procedure fast', cardX: 782, cardY: 282, cardW: 190, tx: 654, ty: 325, curve: 'M 782 304 Q 718 292 661 321', tip: 'Search government reference ceiling rates by code, procedure name, or category.' },
              { num: 4, title: 'Save CGHS Rate', short: 'Add or update ceiling', cardX: 782, cardY: 342, cardW: 190, tx: 656, ty: 355, curve: 'M 782 364 Q 720 356 663 355', tip: 'Saves your new NABH or Non-NABH ceiling rate so bill checks use it right away.' },
              { num: 5, title: 'Edit Rate', short: 'Load row into form', cardX: 782, cardY: 402, cardW: 190, tx: 658, ty: 385, curve: 'M 782 424 Q 722 414 665 390', tip: 'Click Edit Rate on any procedure row to pre-fill the form and adjust its price limit.' },
            ],
          },
          {
            label: 'Activity Log',
            imageSrc: '/tour/admin/activity-log.png',
            vbWidth: 1000,
            vbHeight: 440,
            imgX: 225,
            imgY: 22,
            imgW: 550,
            imgH: 392,
            pins: [
              { num: 1, title: '← Back to Overview', short: 'Return to metrics', cardX: 14, cardY: 22, tx: 246, ty: 42, curve: 'M 198 44 Q 222 36 239 41', tip: 'Takes you straight back to the Claims & Savings Overview page.' },
              { num: 2, title: 'Action Badge', short: 'Plain-English event', cardX: 14, cardY: 208, tx: 378, ty: 230, curve: 'M 198 230 Q 288 214 370 229', tip: 'Shows what happened in clear words like Claim Approved, Deductions Updated, or Sent for Fraud Check.' },
              { num: 3, title: '3 Single-Row Tabs', short: 'Staff, Lists & Log', cardX: 800, cardY: 72, tx: 738, ty: 98, curve: 'M 800 94 Q 770 84 745 96', tip: 'Switch cleanly between Staff Accounts, Registries & Rates, and Activity Log.' },
              { num: 4, title: 'Saved & Locked', short: 'Read-only trail', cardX: 800, cardY: 142, tx: 722, ty: 157, curve: 'M 800 164 Q 762 156 730 157', tip: 'Every recorded action is permanently saved and cannot be deleted or edited.' },
              { num: 5, title: 'Event Details', short: 'Who, amount & reason', cardX: 800, cardY: 256, tx: 682, ty: 278, curve: 'M 800 278 Q 742 278 690 278', tip: 'Shows who acted, voucher number, admissible amount, or fraud reason notes.' },
            ],
          },
        ],
      },
      {
        id: 'adm-queue',
        stepLabel: 'Step 3 • Read-Only Oversight',
        name: 'Claims Queue',
        route: '/queue',
        openLabel: 'Open Claims Queue',
        summary: 'Monitor every active, queried, and flagged claim across hospitals. Opening a claim shows read-only oversight — approval, query, and SIU escalation stay restricted to Officers.',
        imageSrc: '/tour/admin/claims-queue.jpg',
        vbWidth: 1000,
        vbHeight: 448,
        imgX: 210,
        imgY: 22,
        imgW: 580,
        imgH: 405,
        pins: [
          { num: 1, title: 'Completed & Refresh', short: 'Archive & reload live', cardX: 804, cardY: 26, tx: 758, ty: 50, curve: 'M 804 48 Q 782 40 765 48', tip: 'Open Completed Records to inspect closed claims, or refresh the queue for latest updates.' },
          { num: 2, title: 'SLA Urgency Bar', short: 'Time-left breakdown', cardX: 804, cardY: 96, tx: 766, ty: 114, curve: 'M 804 118 Q 786 112 773 114', tip: 'Shows how many active claims are Urgent (<15m), Moderate (15–30m), or Enough (30m+).' },
          { num: 3, title: 'Status & Time Filters', short: 'Slice the queue', cardX: 804, cardY: 162, tx: 754, ty: 178, curve: 'M 804 184 Q 780 176 761 178', tip: 'Filter instantly by review status or remaining time window.' },
          { num: 4, title: 'Review Button', short: 'Read-only claim view', cardX: 804, cardY: 242, tx: 748, ty: 261, curve: 'M 804 264 Q 778 260 755 261', tip: 'Opens the claim in read-only oversight mode — Admin cannot approve, query, or escalate claims.' },
          { num: 5, title: 'Search Bar', short: 'Patient, policy or ref', cardX: 12, cardY: 158, tx: 278, ty: 178, curve: 'M 196 180 Q 238 168 271 176', tip: 'Quickly locate any claim by patient name, policy number, ROHINI hospital, or Claim Ref No.' },
          { num: 6, title: 'Signed Insurance Doc', short: 'Identity gate status', cardX: 12, cardY: 248, tx: 368, ty: 265, curve: 'M 196 270 Q 282 288 360 267', tip: 'Confirms the patient’s signed document is on file and matched before review.' },
        ],
      },
    ],
    decisions: [
      { tone: 'green', title: 'Healthy Operations', action: 'Export CSV', desc: 'Share clean hospital speed and savings numbers with leadership.' },
      { tone: 'amber', title: 'Staff Leaving or Reset', action: 'Reset / Suspend User', desc: 'Revoke inactive logins or reset passwords right inside Staff Accounts.' },
      { tone: 'red', title: 'Suspended Doctor Alert', action: 'Update Doctors List', desc: 'Mark cancelled doctor IDs so future claims auto-alert Officers.' },
    ],
    tasks: [
      { title: 'Review Claims & Savings Overview', route: '/analytics', desc: 'Check live savings, blocked fraud, and hospital performance.' },
      { title: 'Open Staff, Registries & Activity Log', route: '/admin', desc: 'Review staff logins, doctors list, hospitals, and CGHS rates.' },
      { title: 'Inspect Claims Queue (Read-Only)', route: '/queue', desc: 'Check active and flagged claims across all hospitals in read-only oversight mode.' },
    ],
  },
};

export function OnboardingPage() {
  const { roleId, activeRole, markOnboardingComplete } = useAuth();
  const navigate = useNavigate();

  const tour = PERSONA_TOURS[roleId] || PERSONA_TOURS.officer;
  const [sectionTab, setSectionTab] = useState('map');
  const [screenIdx, setScreenIdx] = useState(0);
  const [completedTasks, setCompletedTasks] = useState({});

  useEffect(() => {
    setScreenIdx(0);
    setCompletedTasks({});
    setSectionTab('map');
  }, [roleId]);

  const doneCount = Object.values(completedTasks).filter(Boolean).length;
  const totalTasks = tour.tasks.length;
  const currentScreen = tour.screens[screenIdx] || tour.screens[0];

  const toggleTask = (idx) => {
    setCompletedTasks((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  const handleFinishTour = () => {
    markOnboardingComplete();
    navigate(activeRole.defaultRoute);
  };

  return (
    <PortalShell>
      <div className="max-w-6xl mx-auto w-full px-5 md:px-10 py-7 space-y-6">
        {(roleId === 'siu' || roleId === 'admin') && (
          <div>
            <Link
              to={roleId === 'admin' ? '/analytics' : '/queue'}
              className="px-4 py-2 rounded-full bg-white hover:bg-[#EAE7DD] border border-[#EAE7DD] text-xs font-bold text-[#18181D] inline-flex items-center gap-1.5 shadow-sm whitespace-nowrap"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>{roleId === 'admin' ? 'Back to Overview' : 'Claims Queue'}</span>
            </Link>
          </div>
        )}
        <section
          className="rounded-[28px] p-7 sm:p-9 border flex flex-col lg:flex-row lg:items-center justify-between gap-6"
          style={{ backgroundColor: activeRole.theme.softCard, borderColor: activeRole.theme.border }}
        >
          <div className="space-y-2.5 max-w-2xl">
            <span
              className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider bg-white"
              style={{ color: activeRole.theme.accent }}
            >
              <Compass className="h-3.5 w-3.5" />
              <span>{tour.introBadge}</span>
            </span>
            <h1 className="font-serif text-3xl sm:text-4xl font-normal text-[#18181D] leading-tight">
              {tour.welcomeTitle}
            </h1>
            <p className="text-xs sm:text-sm text-[#3F3F46] leading-relaxed">
              {tour.welcomeDesc}
            </p>
          </div>

          <div className="flex flex-col sm:flex-row lg:flex-col gap-2.5 shrink-0">
            <button
              type="button"
              onClick={handleFinishTour}
              style={{ backgroundColor: activeRole.theme.promoSolid, color: activeRole.theme.promoText }}
              className="px-6 py-3 rounded-full text-xs font-bold shadow-sm hover:opacity-90 transition-opacity inline-flex items-center justify-center gap-2 cursor-pointer"
            >
              <span>Enter My Workspace</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
            <Link
              to="/manual"
              className="px-5 py-2.5 rounded-full bg-white text-[#18181D] border border-[#D4D0C5] text-xs font-bold text-center hover:bg-[#F7F5EB] transition-colors"
            >
              User Manual
            </Link>
          </div>
        </section>

        <div className="flex flex-wrap gap-2 bg-white p-2 rounded-2xl border border-[#EAE7DD] w-fit">
          {[
            { id: 'map', label: '1. Visual Screen Map', icon: Map },
            { id: 'decisions', label: '2. Quick Decision Actions', icon: Zap },
            { id: 'tasks', label: '3. Your First 3 Tasks', icon: CheckSquare },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = sectionTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setSectionTab(tab.id)}
                style={active ? { backgroundColor: activeRole.theme.accent, color: '#FFFFFF' } : {}}
                className={`px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-2 transition-all cursor-pointer ${
                  active ? 'shadow-sm' : 'text-[#52525B] hover:text-[#18181D] hover:bg-[#F7F5EB]'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {sectionTab === 'map' && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              {tour.screens.map((scr, idx) => {
                const isSel = idx === screenIdx;
                return (
                  <React.Fragment key={scr.id}>
                    <button
                      type="button"
                      onClick={() => setScreenIdx(idx)}
                      style={
                        isSel
                          ? { backgroundColor: activeRole.theme.accent, color: '#FFFFFF', borderColor: activeRole.theme.accent }
                          : {}
                      }
                      className={`px-4 py-2 rounded-full border text-xs font-bold transition-all cursor-pointer ${
                        isSel
                          ? 'shadow-sm'
                          : 'bg-white border-[#EAE7DD] text-[#52525B] hover:text-[#18181D] hover:border-[#D4D0C5]'
                      }`}
                    >
                      {idx + 1}. {scr.name}
                    </button>
                    {idx < tour.screens.length - 1 && (
                      <ArrowRight className="h-3.5 w-3.5 text-slate-400 shrink-0 hidden sm:block" />
                    )}
                  </React.Fragment>
                );
              })}
            </div>

            <VisualScreenMapCard
              screen={currentScreen}
              accent={activeRole.theme.accent}
              softBg={activeRole.theme.softCard}
            />
          </div>
        )}

        {sectionTab === 'decisions' && (
          <div className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {tour.decisions.map((d) => {
                const styles =
                  d.tone === 'green'
                    ? 'bg-[#F0FDF4] border-[#BDE8C6] text-[#00875A]'
                    : d.tone === 'amber'
                      ? 'bg-[#FFFDF5] border-[#F3D798] text-[#B45309]'
                      : 'bg-[#FFF5F4] border-[#FACAC4] text-[#D9383A]';
                const pill =
                  d.tone === 'green'
                    ? 'bg-[#00875A] text-white'
                    : d.tone === 'amber'
                      ? 'bg-[#D97706] text-white'
                      : 'bg-[#D9383A] text-white';

                return (
                  <div key={d.action} className={`rounded-3xl border p-6 space-y-4 ${styles}`}>
                    <div className="space-y-2">
                      <span className={`inline-block px-3.5 py-1 rounded-full text-xs font-bold ${pill}`}>
                        {d.action}
                      </span>
                      <h2 className="font-serif text-xl text-[#18181D]">{d.title}</h2>
                    </div>
                    <p className="text-xs sm:text-sm text-[#3F3F46] leading-relaxed">{d.desc}</p>
                  </div>
                );
              })}
            </div>

            <div className="bg-white border border-[#EAE7DD] rounded-2xl p-5 flex items-start gap-3 text-xs text-[#3F3F46]">
              <ShieldAlert className="h-5 w-5 text-[#4F50FF] shrink-0 mt-0.5" />
              <div>
                <strong className="text-[#18181D]">One important safety rule: </strong>
                Keyboard shortcuts stay turned off on purpose so no stray key press can approve or reject money by accident.
              </div>
            </div>
          </div>
        )}

        {sectionTab === 'tasks' && (
          <div className="space-y-4">
            <div className="bg-white rounded-2xl border border-[#EAE7DD] p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                  2-Minute Progress
                </div>
                <div className="font-serif text-xl text-[#18181D]">
                  {doneCount === totalTasks
                    ? 'All done — you are ready to start!'
                    : `${doneCount} of ${totalTasks} tasks checked`}
                </div>
              </div>
              <div className="w-full sm:w-56 h-2.5 rounded-full bg-[#F7F5EB] overflow-hidden border border-[#EAE7DD]">
                <div
                  className="h-full rounded-full transition-all"
                  style={{
                    width: `${(doneCount / totalTasks) * 100}%`,
                    backgroundColor: doneCount === totalTasks ? '#00875A' : activeRole.theme.accent,
                  }}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {tour.tasks.map((task, idx) => {
                const done = Boolean(completedTasks[idx]);
                return (
                  <div
                    key={task.title}
                    className={`rounded-2xl border p-6 flex flex-col justify-between gap-4 transition-all ${
                      done ? 'bg-[#F0FDF4] border-[#BDE8C6]' : 'bg-white border-[#EAE7DD]'
                    }`}
                  >
                    <div className="space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                          Task {idx + 1}
                        </span>
                        <button
                          type="button"
                          onClick={() => toggleTask(idx)}
                          className={`px-2.5 py-1 rounded-full text-[11px] font-bold inline-flex items-center gap-1 cursor-pointer transition-colors ${
                            done ? 'bg-[#00875A] text-white' : 'bg-[#F7F5EB] text-[#52525B] hover:bg-[#EAE7DD]'
                          }`}
                        >
                          <CheckCircle2 className="h-3 w-3" />
                          <span>{done ? 'Done' : 'Mark Done'}</span>
                        </button>
                      </div>
                      <h3 className="font-serif text-lg text-[#18181D]">{task.title}</h3>
                      <p className="text-xs text-[#52525B] leading-relaxed">{task.desc}</p>
                    </div>

                    <Link
                      to={task.route}
                      className="w-full py-2.5 rounded-xl border border-[#D4D0C5] bg-white hover:bg-[#F7F5EB] text-xs font-bold text-[#18181D] flex items-center justify-center gap-1.5"
                    >
                      <span>Try This Screen</span>
                      <ArrowRight className="h-3.5 w-3.5" style={{ color: activeRole.theme.accent }} />
                    </Link>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </PortalShell>
  );
}
