import React, { useState, useEffect, useRef } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowRight, Lock, Mail, X } from 'lucide-react';
import { ROLE_CONFIG } from '../../config/roles';
import { useAuth } from '../../context/AuthContext';

export function LoginModal() {
  const {
    loginModalOpen,
    loginPreferredRole,
    openLoginModal,
    closeLoginModal,
    loginWithCredentials,
  } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const location = useLocation();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [authError, setAuthError] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const emailInputRef = useRef(null);

  // Auto-open modal when redirected cleanly onto Home page via `/?login=1`
  useEffect(() => {
    if (location.pathname === '/' && searchParams.get('login') === '1') {
      const requestedRole = searchParams.get('role');
      openLoginModal(requestedRole || undefined);
      const nextParams = new URLSearchParams(searchParams);
      nextParams.delete('login');
      nextParams.delete('role');
      setSearchParams(nextParams, { replace: true });
    }
  }, [location.pathname, searchParams, setSearchParams, openLoginModal]);

  // Clear stale errors, focus email input, and manage Escape/body scroll lock
  useEffect(() => {
    if (!loginModalOpen) return undefined;
    setAuthError(null);
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const focusTimer = setTimeout(() => {
      emailInputRef.current?.focus();
    }, 40);

    const onKeyDown = (e) => {
      if (e.key === 'Escape' && !submitting) {
        closeLoginModal();
      }
    };
    window.addEventListener('keydown', onKeyDown);

    return () => {
      clearTimeout(focusTimer);
      window.removeEventListener('keydown', onKeyDown);
      document.body.style.overflow = prevOverflow;
    };
  }, [loginModalOpen, submitting, closeLoginModal]);

  if (!loginModalOpen) {
    return null;
  }

  const fallbackRole = ROLE_CONFIG[loginPreferredRole] || ROLE_CONFIG.officer;

  const handleClose = () => {
    if (submitting) return;
    setAuthError(null);
    closeLoginModal();
  };

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setAuthError(null);
    const res = await loginWithCredentials(email, password);
    setSubmitting(false);
    if (!res.ok) {
      setAuthError(res.error || 'Authentication failed');
      return;
    }
    const resolvedRole = ROLE_CONFIG[res.user?.role] || fallbackRole;
    setEmail('');
    setPassword('');
    closeLoginModal();
    navigate(resolvedRole.defaultRoute);
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="icl-login-heading"
      onClick={handleClose}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 bg-[#0B0E1D]/60 backdrop-blur-md"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="icl-modal-enter relative w-full max-w-[430px] max-h-[92dvh] overflow-y-auto rounded-[28px] bg-[#161A2C]/70 backdrop-blur-2xl backdrop-saturate-150 border border-white/25 shadow-[0_32px_72px_-16px_rgba(6,8,20,0.68),inset_0_1px_0_rgba(255,255,255,0.28)] p-8 sm:p-10 text-white font-sans"
      >
        <button
          type="button"
          onClick={handleClose}
          disabled={submitting}
          aria-label="Close login modal"
          className="absolute top-5 right-5 h-8 w-8 rounded-full bg-white/10 hover:bg-white/20 border border-white/15 text-white/75 hover:text-white flex items-center justify-center transition-colors duration-200 cursor-pointer disabled:opacity-50"
        >
          <X className="h-4 w-4" />
        </button>

        <h2
          id="icl-login-heading"
          className="font-serif text-3xl sm:text-[34px] font-normal text-white text-center tracking-tight mb-7"
        >
          Login
        </h2>

        <form onSubmit={handleLoginSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="icl-login-email"
              className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-white/80 mb-1.5"
            >
              Authorized Work Email
            </label>
            <div className="relative">
              <Mail className="h-4 w-4 text-white/60 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                ref={emailInputRef}
                id="icl-login-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="user@intelliclaim.in"
                autoComplete="username"
                className="icl-glass-input w-full pl-10 pr-4 py-2.5 rounded-xl bg-white/[0.12] border border-white/25 text-sm text-white placeholder:text-white/45 focus:bg-white/[0.18] focus:border-[#A5ACFF] focus:outline-none focus:ring-2 focus:ring-[#4F50FF]/45 transition-all duration-200"
                required
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="icl-login-password"
              className="block text-[11px] font-semibold uppercase tracking-[0.12em] text-white/80 mb-1.5"
            >
              Password
            </label>
            <div className="relative">
              <Lock className="h-4 w-4 text-white/60 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="icl-login-password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your authorized password"
                autoComplete="current-password"
                className="icl-glass-input w-full pl-10 pr-4 py-2.5 rounded-xl bg-white/[0.12] border border-white/25 text-sm text-white placeholder:text-white/45 focus:bg-white/[0.18] focus:border-[#A5ACFF] focus:outline-none focus:ring-2 focus:ring-[#4F50FF]/45 transition-all duration-200"
                required
              />
            </div>
          </div>

          {authError && (
            <div className="bg-[#EF4444]/20 border border-[#FCA5A5]/45 text-white text-xs font-medium rounded-xl px-3.5 py-2.5 backdrop-blur-md">
              {authError}
            </div>
          )}

          <div className="pt-2">
            <button
              type="submit"
              disabled={submitting}
              className="group icl-btn-gradient w-full py-3.5 rounded-full text-sm font-bold text-white shadow-lg shadow-[#10122A]/40 disabled:opacity-60 cursor-pointer flex items-center justify-center gap-2"
            >
              <span>{submitting ? 'Verifying Credentials...' : 'Sign In Securely'}</span>
              <ArrowRight className="h-4 w-4 transition-transform duration-300 group-hover:translate-x-1" />
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}