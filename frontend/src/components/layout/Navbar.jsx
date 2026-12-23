import React, { useState, useEffect } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';

export function Navbar({ blendBottom = false, hideLogin = false }) {
  const [scrolled, setScrolled] = useState(false);
  const [scrollProgress, setScrollProgress] = useState(0);
  const { openLoginModal } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const handleOpenLogin = () => {
    openLoginModal();
    if (location.pathname !== '/') {
      navigate('/');
    }
  };

  useEffect(() => {
    const onScroll = () => {
      const y = window.scrollY || 0;
      setScrolled(y > 18);

      const docHeight = document.documentElement.scrollHeight - document.documentElement.clientHeight;
      if (docHeight > 0) {
        setScrollProgress(Math.min(100, Math.max(0, (y / docHeight) * 100)));
      } else {
        setScrollProgress(0);
      }
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
    };
  }, []);

  return (
    <div className="sticky top-0 z-40 w-full transition-all duration-500 ease-[cubic-bezier(0.22,1,0.36,1)]">
      {/* Dynamic Blue Scroll Progress Bar extending cleanly across screen scroll */}
      <div className="h-[3px] w-full bg-[#EAE7DD] overflow-hidden">
        <div
          className="h-full bg-[#4F50FF] transition-[width] duration-150 ease-out"
          style={{ width: `${scrollProgress}%` }}
        />
      </div>

      <header
        className={`px-5 sm:px-6 md:px-12 h-16 flex items-center justify-between transition-all duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] ${
          scrolled
            ? 'bg-white/35 backdrop-blur-2xl backdrop-saturate-150 border-b border-white/40 shadow-[0_8px_30px_rgba(24,24,29,0.08)]'
            : blendBottom
              ? 'bg-[#F7F5EB] border-b border-transparent'
              : 'bg-[#F7F5EB] border-b border-[#EAE7DD]/70'
        }`}
      >
        {/* Left: Clean Lowercase Brand Wordmark Only */}
        <Link
          to="/"
          className={`text-[#4F50FF] font-sans font-extrabold text-xl sm:text-2xl tracking-tight lowercase transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] hover:scale-[1.03] hover:opacity-90 ${
            scrolled ? 'drop-shadow-[0_1px_2px_rgba(255,255,255,0.85)]' : ''
          }`}
        >
          intelliclaim
        </Link>

        {/* Right: Consistent Login CTA Only (hidden on pages like User Manual) */}
        {!hideLogin && (
          <div className="flex items-center">
            <button
              type="button"
              onClick={handleOpenLogin}
              className="px-5 py-2.5 rounded-full bg-[#4F50FF] hover:bg-[#3C3DE6] text-white text-[13px] font-bold shadow-sm transition-all duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] hover:-translate-y-0.5 hover:shadow-[0_10px_24px_rgba(79,80,255,0.28)] active:translate-y-0 active:scale-[0.98] cursor-pointer"
            >
              Login
            </button>
          </div>
        )}
      </header>

      {blendBottom && (
        <div
          aria-hidden="true"
          className={`pointer-events-none absolute left-0 right-0 top-full h-5 bg-gradient-to-b from-[#F7F5EB]/85 to-transparent transition-opacity duration-500 ease-out ${
            scrolled ? 'opacity-0' : 'opacity-100'
          }`}
        />
      )}
    </div>
  );
}
