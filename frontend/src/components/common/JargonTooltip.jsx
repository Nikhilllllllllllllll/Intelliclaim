import React, { useState, useRef, useEffect, useCallback } from 'react';
import { createPortal } from 'react-dom';
import { Info } from 'lucide-react';
import { GLOSSARY_TERMS } from '../../data/glossary';

/**
 * Smart Hover Glossary Tooltip:
 * - Renders via React Portal into document.body so parent cards with overflow-hidden NEVER clip it.
 * - Zero click needed (opens cleanly on mouse hover).
 * - Shows: What it is, how it applies in this context, and why it matters.
 */
export function JargonTooltip({ term, children, showIcon = false, customDefinition, context, darkBg = false }) {
  const [visible, setVisible] = useState(false);
  const [pos, setPos] = useState({ top: 0, left: 0, placement: 'bottom' });
  const triggerRef = useRef(null);

  const entry = customDefinition || GLOSSARY_TERMS[term] || {
    title: term,
    meaning: 'Domain-specific health insurance or verification term.',
    why: 'Check the User Manual for examples.'
  };

  const calculatePosition = useCallback(() => {
    if (!triggerRef.current) return;
    const rect = triggerRef.current.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const tooltipWidth = Math.min(320, vw - 24);

    // Horizontal center over trigger, clamped safely inside viewport
    let left = rect.left + rect.width / 2 - tooltipWidth / 2;
    left = Math.max(12, Math.min(left, vw - tooltipWidth - 12));

    // Place below trigger unless too close to bottom edge
    const openAbove = vh - rect.bottom < 220 && rect.top > 220;
    const top = openAbove ? rect.top - 10 : rect.bottom + 10;

    setPos({
      top,
      left,
      width: tooltipWidth,
      placement: openAbove ? 'top' : 'bottom',
    });
  }, []);

  const handleMouseEnter = () => {
    calculatePosition();
    setVisible(true);
  };

  useEffect(() => {
    if (!visible) return;
    const update = () => calculatePosition();
    const onKey = (e) => {
      if (e.key === 'Escape') setVisible(false);
    };
    const onDocDown = (e) => {
      if (triggerRef.current && !triggerRef.current.contains(e.target)) {
        setVisible(false);
      }
    };
    window.addEventListener('scroll', update, true);
    window.addEventListener('resize', update);
    window.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onDocDown);
    return () => {
      window.removeEventListener('scroll', update, true);
      window.removeEventListener('resize', update);
      window.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onDocDown);
    };
  }, [visible, calculatePosition]);

  const tooltipNode =
    visible && typeof document !== 'undefined'
      ? createPortal(
          <div
            role="tooltip"
            style={{
              position: 'fixed',
              top: `${pos.top}px`,
              left: `${pos.left}px`,
              width: `${pos.width || 320}px`,
              transform: pos.placement === 'top' ? 'translateY(-100%)' : 'translateY(0)',
            }}
            className="z-[9999] pointer-events-none"
          >
            <div className="bg-white border border-[#E2DFD7] rounded-2xl p-4 shadow-[0_18px_48px_rgba(24,24,29,0.18)] text-left icl-tooltip-enter">
              <div className="flex items-center gap-1.5 mb-1">
                <span className="h-2 w-2 rounded-full bg-[#4F50FF] shrink-0" />
                <span className="font-serif font-bold text-sm text-[#18181D] leading-snug">
                  {entry.title}
                </span>
              </div>
              <p className="text-xs text-[#3F3F46] leading-relaxed font-sans mb-2">
                {entry.meaning}
              </p>
              {context && (
                <div className="bg-[#EEF0FF] rounded-xl px-2.5 py-2 border border-[#D4D7FF] text-[11px] text-[#282B7A] leading-snug font-sans mb-2">
                  <strong className="text-[#1E22AA]">How it relates here: </strong>
                  {context}
                </div>
              )}
              {entry.why && (
                <div className="bg-[#F7F5EB] rounded-xl px-2.5 py-2 border border-[#EAE7DD] text-[11px] text-[#52525B] leading-snug font-sans">
                  <strong className="text-[#18181D]">Why it matters: </strong>
                  {entry.why}
                </div>
              )}
            </div>
          </div>,
          document.body
        )
      : null;

  return (
    <span
      ref={triggerRef}
      tabIndex={0}
      onMouseEnter={handleMouseEnter}
      onMouseLeave={() => setVisible(false)}
      onFocus={handleMouseEnter}
      onBlur={() => setVisible(false)}
      onClick={() => {
        calculatePosition();
        setVisible((v) => !v);
      }}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          calculatePosition();
          setVisible((v) => !v);
        }
      }}
      aria-expanded={visible}
      className={`relative inline-flex items-center gap-1 group cursor-help border-b border-dotted transition-colors whitespace-nowrap focus:outline-none focus-visible:ring-2 focus-visible:ring-[#4F50FF]/50 rounded-sm ${
        darkBg
          ? 'border-white/55 hover:border-white text-white/90 hover:text-white'
          : 'border-slate-400 hover:border-[#4F50FF]'
      }`}
    >
      <span>{children || term}</span>
      {showIcon && (
        <Info
          className={`h-3 w-3 shrink-0 inline ${
            darkBg ? 'text-white/75 group-hover:text-white' : 'text-slate-400 group-hover:text-[#4F50FF]'
          }`}
        />
      )}
      {tooltipNode}
    </span>
  );
}
