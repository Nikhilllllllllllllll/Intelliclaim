import React from 'react';
import { AlertTriangle, CheckCircle, MessageSquareWarning } from 'lucide-react';
import { SkeletonCard } from './SkeletonCard';
import { JargonTooltip } from './common/JargonTooltip';

export function LineItemsPanel({ loading, lineItemsData, adjudicationData, claimData }) {
  if (loading || !lineItemsData) {
    return (
      <div className="space-y-3">
        <SkeletonCard lines={3} />
        <SkeletonCard lines={4} />
        <SkeletonCard lines={2} />
      </div>
    );
  }

  const { reconciliation_summary, line_items } = lineItemsData;
  const adjLines = adjudicationData?.line_by_line_analysis || [];
  const adjMap = Object.fromEntries(adjLines.map((a) => [a.s_no, a]));

  const claimStatus = String(claimData?.status || '').toUpperCase();
  const isRejectedClaim = claimStatus === 'REJECTED';
  const netAdmTotal = Number(
    adjudicationData?.financial_summary?.net_admissible_amount ??
      claimData?.net_admissible_amount ??
      reconciliation_summary?.stated_grand_total ??
      0
  );
  const billedTotal = Number(
    claimData?.claimed_amount ?? reconciliation_summary?.stated_grand_total ?? 0
  );
  const isHeldOrRejected =
    isRejectedClaim ||
    claimStatus === 'ESCALATED' ||
    (billedTotal > 0 && netAdmTotal <= 0);

  const isConsistent =
    reconciliation_summary?.is_arithmetically_consistent &&
    !line_items?.some((i) => i.is_flagged_modified);

  return (
    <div className="space-y-4 font-sans">
      
      {/* 1. Crisp White Arithmetic Reconciliation Card */}
      {reconciliation_summary && (
        <div
          className={`rounded-2xl p-4 border ${
            isConsistent
              ? 'bg-white border-[#BDE8C6]'
              : 'bg-[#FFFDF7] border-[#F3D798]'
          }`}
        >
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
              Total Sum Breakdown
            </span>
            <span className="font-mono text-xs font-bold flex items-center gap-1">
              {isConsistent ? (
                <span className="text-[#00875A] flex items-center gap-1">
                  <CheckCircle className="h-3.5 w-3.5" /> Matches Bill
                </span>
              ) : (
                <span className="text-[#B45309] flex items-center gap-1">
                  <AlertTriangle className="h-3.5 w-3.5" /> Difference Found
                </span>
              )}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs pt-1">
            <div className="bg-[#F7F5EB] rounded-xl p-2.5">
              <span className="text-[10px] text-slate-500 block">Printed Bill Total</span>
              <span className="font-mono font-bold text-sm text-[#18181D]">
                ₹{Number(reconciliation_summary.stated_grand_total || 0).toLocaleString('en-IN')}.00
              </span>
            </div>
            <div className="bg-[#F7F5EB] rounded-xl p-2.5">
              <span className="text-[10px] text-slate-500 block">Sum of Bill Rows</span>
              <span className="font-mono font-bold text-sm text-[#18181D]">
                ₹{Number(reconciliation_summary.computed_line_items_sum || 0).toLocaleString('en-IN')}.00
              </span>
            </div>
          </div>
        </div>
      )}

      {/* 2. Extracted Line Items with Proper Bullet Points & Custom Officer Notes */}
      <div className="space-y-3">
        <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider text-slate-500 px-1">
          <span>Line-by-Line Findings & Officer Notes</span>
          <span>Billed vs Admissible</span>
        </div>

        {line_items?.map((item) => {
          const adjInfo = adjMap[item.s_no];
          const bullets = adjInfo?.finding_bullets || item.finding_bullets || [];
          const officerNote = adjInfo?.officer_note || item.officer_note || '';
          const rawDed =
            adjInfo?.deduction_amount ??
            (Number(item.deduction_amount || 0) > 0
              ? Number(item.deduction_amount)
              : item.is_non_payable_consumable
                ? Number(item.amount || 0)
                : 0);
          const dedAmount = Number(rawDed || 0);
          const admAmount = isHeldOrRejected
            ? 0
            : Math.max(0, Number(adjInfo?.admissible_amount ?? (Number(item.amount || 0) - dedAmount)));
          const isAlert = isHeldOrRejected || item.is_flagged_modified || dedAmount > 0;

          return (
            <div
              key={item.s_no}
              className={`rounded-2xl p-4 border transition-all ${
                isHeldOrRejected || item.is_flagged_modified
                  ? 'bg-[#FFF5F4] border-[#FACAC4]'
                  : dedAmount > 0
                    ? 'bg-[#FFFDF5] border-[#F5DDA0]'
                    : 'bg-white border-[#EAE7DD]'
              }`}
            >
              {/* Row Top: Description & Monetary Totals */}
              <div className="flex items-start justify-between gap-3 mb-2.5">
                <div className="flex items-start gap-2.5">
                  <span className="h-6 w-6 rounded-full bg-[#F7F5EB] border border-[#EAE7DD] text-[#18181D] font-mono text-xs font-bold flex items-center justify-center shrink-0 mt-0.5">
                    {item.s_no}
                  </span>
                  <div>
                    <div className="font-serif font-bold text-sm text-[#18181D] leading-snug">
                      {item.description}
                    </div>
                    <div className="flex flex-wrap items-center gap-2 mt-1">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${item.category_badge.bg_color} ${item.category_badge.text_color} ${item.category_badge.border_color}`}
                      >
                        {item.category_badge.label}
                      </span>
                      <span className="font-mono text-[11px] text-slate-500">
                        Qty: {item.quantity} × ₹{Math.round(Number(item.unit_price || 0)).toLocaleString('en-IN')}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="text-right shrink-0">
                  <div className="font-mono font-bold text-sm text-[#18181D]">
                    ₹{Number(item.amount || 0).toLocaleString('en-IN')}.00
                  </div>
                  {isRejectedClaim ? (
                    <div className="text-[11px] font-mono font-bold text-[#991B1B]">
                      Rejected / ₹0
                    </div>
                  ) : isHeldOrRejected ? (
                    <div className="text-[11px] font-mono font-bold text-[#D9383A]">
                      Held / ₹0 Payable
                    </div>
                  ) : dedAmount > 0 ? (
                    <div className="space-y-0.5">
                      <div className="text-[10px] font-mono font-bold text-[#D9383A]">
                        -₹{dedAmount.toLocaleString('en-IN')} cut
                      </div>
                      <div className="text-[11px] font-mono font-bold text-[#00875A]">
                        ₹{admAmount.toLocaleString('en-IN')} Payable
                      </div>
                    </div>
                  ) : (
                    <div className="text-[10px] font-mono text-[#00875A]">100% Payable</div>
                  )}
                </div>
              </div>

              {/* Bullet Point Findings (Requirement #6) */}
              {bullets.length > 0 && (
                <ul
                  className={`list-disc pl-5 space-y-1 text-xs leading-relaxed mb-2.5 ${
                    item.is_flagged_modified
                      ? 'text-[#991B1B]'
                      : dedAmount > 0
                        ? 'text-[#92400E]'
                        : 'text-[#3F3F46]'
                  }`}
                >
                  {bullets.map((b, i) => (
                    <li key={i}>{b}</li>
                  ))}
                </ul>
              )}

              {/* Custom Officer Note Right on the Line Item */}
              {officerNote && (
                <div
                  className={`rounded-xl p-2.5 text-[11px] leading-snug flex items-start gap-2 border ${
                    item.is_flagged_modified
                      ? 'bg-white border-[#F5B7B1] text-[#7F1D1D]'
                      : isAlert
                        ? 'bg-white border-[#F3D798] text-[#78350F]'
                        : 'bg-[#F7F5EB] border-[#EAE7DD] text-[#52525B]'
                  }`}
                >
                  <MessageSquareWarning
                    className={`h-3.5 w-3.5 shrink-0 mt-0.5 ${
                      item.is_flagged_modified
                        ? 'text-[#D9383A]'
                        : isAlert
                          ? 'text-[#D97706]'
                          : 'text-[#4F50FF]'
                    }`}
                  />
                  <div>
                    <strong className="text-[#18181D]">Officer Note: </strong>
                    {officerNote}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* 3. Category Distribution Summary */}
      {reconciliation_summary?.category_breakdown && (
        <div className="bg-white rounded-2xl p-4 border border-[#EAE7DD]">
          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 block mb-2.5">
            Spend Breakdown by Category (<JargonTooltip term="CGHS" /> Mapped)
          </span>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 text-xs">
            {Object.entries(reconciliation_summary.category_breakdown).map(([cat, amt]) => (
              <div key={cat} className="bg-[#F7F5EB] p-2.5 rounded-xl flex flex-col">
                <span className="text-[10px] font-semibold text-slate-500 truncate">{cat.replace('_', ' ')}</span>
                <span className="font-mono font-bold text-xs text-[#18181D]">₹{Number(amt || 0).toLocaleString('en-IN')}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
