import React, { useState, useEffect, useRef } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { LogOut, BookOpen, HelpCircle, User, Settings, X, ShieldCheck, Building2, Mail, Menu } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

const ROLE_NAV_LINKS = {
  officer: [
    { to: '/queue', label: 'Claims Queue' },
    { to: '/workspace', label: 'Claim Review Screen' },
  ],
  siu: [
    { to: '/queue', label: 'Flagged Claims Queue' },
    { to: '/forensic-lab', label: 'Bill Forensic Check' },
    { to: '/siu-intel', label: 'Fraud Patterns' },
  ],
  hospital: [
    { to: '/hospital', label: 'Facility Cashless Desk' },
  ],
  admin: [
    { to: '/analytics', label: 'Claims & Savings' },
    { to: '/admin', label: 'Users & Registries' },
    { to: '/queue', label: 'All Claims' },
  ],
};

const HIDE_TOP_NAV_ON = {
  officer: ['/queue', '/forensic-lab', '/onboarding', '/archive'],
  siu: ['/queue', '/forensic-lab', '/siu-intel', '/onboarding', '/archive'],
  hospital: ['/hospital'],
  admin: ['/analytics', '/admin', '/queue', '/onboarding', '/archive'],
};

export function PortalShell({ children, hideOfficerNav = false }) {
  const { activeRole, roleId, userProfile, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [menuOpen, setMenuOpen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [activeDialog, setActiveDialog] = useState(null); // null | 'profile' | 'settings'
  const menuRef = useRef(null);

  const showNavLinks =
    !hideOfficerNav && !(HIDE_TOP_NAV_ON[roleId] || []).includes(location.pathname);
  const navLinks = showNavLinks ? (ROLE_NAV_LINKS[roleId] || ROLE_NAV_LINKS.officer) : [];
  const displayName = userProfile?.persona_name || userProfile?.name || activeRole.personaName;
  const displayTitle = userProfile?.persona_title || userProfile?.title || activeRole.personaTitle;
  const displayEmail = userProfile?.email || userProfile?.sub || '—';
  const displayRohini = userProfile?.rohini_code;

  useEffect(() => {
    const onPointerDown = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setMenuOpen(false);
      }
    };
    const onKeyDown = (e) => {
      if (e.key === 'Escape') {
        setMenuOpen(false);
        setActiveDialog(null);
      }
    };
    document.addEventListener('mousedown', onPointerDown);
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      window.removeEventListener('keydown', onKeyDown);
    };
  }, []);

  useEffect(() => {
    if (!activeDialog) return undefined;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = prevOverflow;
    };
  }, [activeDialog]);

  return (
    <div className="min-h-screen bg-[#F7F5EB] text-[#18181D] font-sans flex flex-col">
      {/* Category Color Top Accent Bar (Distinct per Role!) */}
      <div
        className="h-[4px] w-full transition-colors duration-300"
        style={{ backgroundColor: activeRole.theme.accent }}
      />

      {/* Clean Portal Header Tailored strictly to Logged-In Role */}
      <header className="bg-white border-b border-[#EAE7DD] px-5 md:px-10 h-16 flex items-center justify-between shrink-0 sticky top-0 z-30">
        <div className="flex items-center gap-3 md:gap-6">
          <button
            type="button"
            onClick={() => setMobileNavOpen((prev) => !prev)}
            aria-label="Toggle navigation menu"
            aria-expanded={mobileNavOpen}
            className="md:hidden h-9 w-9 rounded-xl border border-[#EAE7DD] bg-[#F7F5EB] flex items-center justify-center text-[#18181D] cursor-pointer"
          >
            {mobileNavOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>

          <Link
            to="/"
            className="text-xl font-extrabold tracking-tight lowercase hover:opacity-80 transition-opacity"
            style={{ color: activeRole.theme.accent }}
          >
            intelliclaim
          </Link>

          <nav className="hidden md:flex items-center gap-1 ml-2">
            {navLinks.map((lnk) => {
              const isActive = location.pathname === lnk.to;
              return (
                <Link
                  key={lnk.to}
                  to={lnk.to}
                  style={
                    isActive
                      ? { backgroundColor: activeRole.theme.navPill, color: '#18181D' }
                      : {}
                  }
                  className={`px-3.5 py-2 rounded-xl text-xs font-semibold transition-all ${
                    isActive ? 'font-bold' : 'text-[#52525B] hover:text-[#18181D] hover:bg-[#F7F5EB]'
                  }`}
                >
                  {lnk.label}
                </Link>
              );
            })}
          </nav>
        </div>

        {/* Right: Role Tour, Manual & Clean Profile Menu */}
        <div className="flex items-center gap-3">
          <Link
            to="/onboarding"
            className="hidden sm:inline-flex items-center gap-1.5 text-xs font-semibold text-[#52525B] hover:text-[#18181D] px-3 py-1.5 rounded-full hover:bg-[#F7F5EB]"
          >
            <HelpCircle className="h-3.5 w-3.5" style={{ color: activeRole.theme.accent }} />
            <span>Role Tour</span>
          </Link>

          <Link
            to="/manual"
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-[#F7F5EB] hover:bg-[#EAE7DD] text-xs font-bold text-[#18181D] transition-colors"
          >
            <BookOpen className="h-3.5 w-3.5" style={{ color: activeRole.theme.accent }} />
            <span className="hidden sm:inline">Manual</span>
          </Link>

          <div ref={menuRef} className="relative">
            <button
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-haspopup="menu"
              aria-expanded={menuOpen}
              aria-label="Open account menu"
              className="h-9 w-9 rounded-full border border-[#DCD8CD] bg-[#F7F5EB] hover:bg-[#EAE7DD] flex items-center justify-center transition-colors cursor-pointer"
            >
              <User className="h-4 w-4" style={{ color: activeRole.theme.accent }} />
            </button>

            {menuOpen && (
              <div
                role="menu"
                aria-label="Profile options"
                className="absolute right-0 top-full mt-2 w-52 rounded-2xl bg-white border border-[#EAE7DD] shadow-[0_16px_40px_rgba(24,24,29,0.12)] py-1.5 z-50 text-xs"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    setActiveDialog('profile');
                  }}
                  className="w-full px-4 py-2.5 text-left font-semibold text-[#18181D] hover:bg-[#F7F5EB] flex items-center gap-2.5 cursor-pointer"
                >
                  <User className="h-3.5 w-3.5 text-[#52525B]" />
                  <span>Profile Details</span>
                </button>

                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    setActiveDialog('settings');
                  }}
                  className="w-full px-4 py-2.5 text-left font-semibold text-[#18181D] hover:bg-[#F7F5EB] flex items-center gap-2.5 cursor-pointer"
                >
                  <Settings className="h-3.5 w-3.5 text-[#52525B]" />
                  <span>Settings</span>
                </button>

                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenuOpen(false);
                    navigate('/manual');
                  }}
                  className="w-full px-4 py-2.5 text-left font-semibold text-[#18181D] hover:bg-[#F7F5EB] flex items-center gap-2.5 cursor-pointer"
                >
                  <HelpCircle className="h-3.5 w-3.5 text-[#52525B]" />
                  <span>Help</span>
                </button>

                <div className="my-1 border-t border-[#F0EDE5]" />

                <button
                  type="button"
                  role="menuitem"
                  onClick={async () => {
                    setMenuOpen(false);
                    await logout();
                    navigate('/');
                  }}
                  className="w-full px-4 py-2.5 text-left font-semibold text-[#D9383A] hover:bg-[#FFF2F1] flex items-center gap-2.5 cursor-pointer"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span>Logout</span>
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {mobileNavOpen && (
        <nav
          aria-label="Mobile navigation"
          className="md:hidden bg-white border-b border-[#EAE7DD] px-5 py-3 flex flex-col gap-1.5 shadow-sm z-20"
        >
          {navLinks.map((lnk) => {
            const isActive = location.pathname === lnk.to;
            return (
              <Link
                key={lnk.to}
                to={lnk.to}
                onClick={() => setMobileNavOpen(false)}
                style={isActive ? { backgroundColor: activeRole.theme.navPill, color: '#18181D' } : {}}
                className={`px-3.5 py-2.5 rounded-xl text-xs font-semibold ${
                  isActive ? 'font-bold' : 'text-[#52525B] hover:bg-[#F7F5EB]'
                }`}
              >
                {lnk.label}
              </Link>
            );
          })}
          <Link
            to="/onboarding"
            onClick={() => setMobileNavOpen(false)}
            className="px-3.5 py-2.5 rounded-xl text-xs font-semibold text-[#52525B] hover:bg-[#F7F5EB]"
          >
            Role Tour
          </Link>
        </nav>
      )}

      {activeDialog && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="icl-portal-dialog-title"
          onClick={() => setActiveDialog(null)}
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#18181D]/45 backdrop-blur-sm"
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-md rounded-3xl bg-white border border-[#EAE7DD] shadow-2xl p-6 sm:p-7 space-y-5"
          >
            <div className="flex items-center justify-between border-b border-[#F0EDE5] pb-3.5">
              <h2 id="icl-portal-dialog-title" className="font-serif text-xl font-bold text-[#18181D]">
                {activeDialog === 'profile' ? 'Profile Details' : 'Account Settings'}
              </h2>
              <button
                type="button"
                onClick={() => setActiveDialog(null)}
                aria-label="Close modal"
                className="h-8 w-8 rounded-full hover:bg-[#F7F5EB] flex items-center justify-center text-[#52525B] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {activeDialog === 'profile' ? (
              <div className="space-y-3 text-xs">
                <div className="rounded-2xl bg-[#F7F5EB] p-4 border border-[#EAE7DD]">
                  <div className="text-[11px] uppercase tracking-wider font-bold text-[#52525B]">Assigned User</div>
                  <div className="text-base font-bold text-[#18181D] mt-0.5">{displayName}</div>
                  <div className="text-[#52525B] mt-0.5">{displayTitle}</div>
                </div>
                <div className="grid grid-cols-1 gap-2.5">
                  <div className="flex items-center justify-between px-3.5 py-2.5 rounded-xl border border-[#EAE7DD]">
                    <span className="text-[#52525B] inline-flex items-center gap-1.5">
                      <Mail className="h-3.5 w-3.5" /> Work Email
                    </span>
                    <span className="font-mono font-semibold text-[#18181D]">{displayEmail}</span>
                  </div>
                  <div className="flex items-center justify-between px-3.5 py-2.5 rounded-xl border border-[#EAE7DD]">
                    <span className="text-[#52525B] inline-flex items-center gap-1.5">
                      <ShieldCheck className="h-3.5 w-3.5" /> Portal Role
                    </span>
                    <span className="font-bold" style={{ color: activeRole.theme.accent }}>
                      {activeRole.label}
                    </span>
                  </div>
                  {displayRohini && (
                    <div className="flex items-center justify-between px-3.5 py-2.5 rounded-xl border border-[#EAE7DD]">
                      <span className="text-[#52525B] inline-flex items-center gap-1.5">
                        <Building2 className="h-3.5 w-3.5" /> ROHINI ID
                      </span>
                      <span className="font-mono font-semibold text-[#18181D]">{displayRohini}</span>
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="space-y-3 text-xs text-[#52525B]">
                <div className="rounded-2xl bg-[#F7F5EB] p-4 border border-[#EAE7DD] space-y-1.5">
                  <div className="font-bold text-[#18181D]">Session & Security Controls</div>
                  <p className="leading-relaxed">
                    You are signed in using a role-scoped HttpOnly session cookie. Role access is enforced server-side.
                  </p>
                </div>
                <div className="rounded-2xl border border-[#EAE7DD] p-4 flex items-center justify-between">
                  <span>Need a password update?</span>
                  <span className="font-semibold text-[#18181D]">Contact Operations Admin</span>
                </div>
                {roleId === 'admin' && (
                  <button
                    type="button"
                    onClick={() => {
                      setActiveDialog(null);
                      navigate('/admin');
                    }}
                    className="w-full py-2.5 rounded-full bg-[#05404A] text-white font-bold cursor-pointer"
                  >
                    Open Users & Registries
                  </button>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      <main className="flex-1 flex flex-col">{children}</main>
    </div>
  );
}
