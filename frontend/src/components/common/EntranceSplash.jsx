import React, { useEffect, useState, useRef } from 'react';

const BRAND_LETTERS = 'IntelliClaim'.split('');
const SPARK_ANGLES = [0, 35, 72, 110, 148, 185, 222, 260, 295, 330];

export function EntranceSplash({ onComplete }) {
  const [exiting, setExiting] = useState(false);
  const onCompleteRef = useRef(onComplete);
  onCompleteRef.current = onComplete;

  useEffect(() => {
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const fadeStartMs = prefersReduced ? 280 : 1450;
    const finishMs = prefersReduced ? 550 : 1900;

    const tExit = setTimeout(() => setExiting(true), fadeStartMs);
    const tDone = setTimeout(() => {
      if (onCompleteRef.current) onCompleteRef.current();
    }, finishMs);

    return () => {
      clearTimeout(tExit);
      clearTimeout(tDone);
    };
  }, []);

  const handleSkip = () => {
    setExiting(true);
    setTimeout(() => {
      if (onComplete) onComplete();
    }, 200);
  };

  return (
    <div
      onClick={handleSkip}
      role="status"
      aria-label="Loading IntelliClaim"
      className={`fixed inset-0 z-[100] flex flex-col items-center justify-center bg-[#FDFCF5] select-none transition-all duration-400 ease-out cursor-pointer ${
        exiting ? 'opacity-0 scale-[1.04] pointer-events-none' : 'opacity-100 scale-100'
      }`}
    >
      {/* Expanding Burst Halo Ring */}
      <div
        aria-hidden="true"
        className="icl-burst-ring absolute w-72 h-72 sm:w-96 sm:h-96 rounded-full border-2 border-[#3B7BFF]/30 pointer-events-none"
        style={{
          background:
            'radial-gradient(circle, rgba(59,123,255,0.14) 0%, rgba(79,80,255,0.06) 45%, rgba(253,252,245,0) 72%)',
        }}
      />

      {/* Radial Canva-Style Burst Ticks */}
      <div aria-hidden="true" className="absolute inset-0 flex items-center justify-center pointer-events-none">
        {SPARK_ANGLES.map((angle) => (
          <span
            key={angle}
            style={{ '--spark-angle': `${angle}deg` }}
            className="icl-spark-tick absolute w-1 h-4 rounded-full bg-[#3B7BFF]/70 origin-center"
          />
        ))}
      </div>

      {/* Centered Editorial Serif Typewritten Burst Wordmark + Underline */}
      <div className="icl-container-burst relative flex flex-col items-center justify-center px-6">
        <div
          className="font-serif italic font-semibold text-6xl sm:text-7xl md:text-8xl leading-none tracking-tight text-[#256BFF] pb-1"
          style={{
            fontFamily: "'Newsreader', Georgia, serif",
            textShadow: '0 6px 24px rgba(37, 107, 255, 0.16)',
          }}
        >
          {BRAND_LETTERS.map((char, idx) => (
            <span
              key={idx}
              className="icl-glyph-burst"
              style={{ animationDelay: `${idx * 42}ms` }}
            >
              {char}
            </span>
          ))}
        </div>

        {/* Crisp Horizontal Brush Underline Stroke */}
        <svg
          viewBox="0 0 320 18"
          className="w-56 sm:w-72 md:w-80 h-4 mt-1 overflow-visible"
          fill="none"
          aria-hidden="true"
        >
          <path
            d="M 10 10 Q 160 4, 310 10"
            stroke="#256BFF"
            strokeWidth="3.5"
            strokeLinecap="round"
            className="icl-brush-underline"
          />
        </svg>
      </div>
    </div>
  );
}
