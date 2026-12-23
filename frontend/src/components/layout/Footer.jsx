import React from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { JargonTooltip } from '../common/JargonTooltip';
import { useAuth } from '../../context/AuthContext';

export function Footer() {
  const { openLoginModal } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const handleOpenLogin = () => {
    openLoginModal();
    if (location.pathname !== '/') {
      navigate('/');
    }
  };

  return (
    <footer className="bg-gradient-to-br from-[#4F50FF] via-[#4647F4] to-[#3435CC] text-white font-sans pt-12 pb-9 px-6 md:px-14 border-t border-white/15">
      <div className="max-w-7xl mx-auto">
        {/* Brand + Structured 3-Column Links */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 pb-10">
          <div className="lg:col-span-5 flex flex-col justify-start">
            <div className="space-y-3">
              <div className="text-4xl md:text-5xl font-extrabold tracking-tight lowercase select-none">
                intelliclaim
              </div>
              <p className="text-xs text-white/75 max-w-xs leading-relaxed">
                Cashless health claim adjudication & document tamper detection running cleanly inside private servers.
              </p>
            </div>
          </div>

          <div className="lg:col-span-7 grid grid-cols-2 sm:grid-cols-3 gap-y-8 gap-x-8 text-[13px]">
            <div>
              <h4 className="font-bold text-white mb-4 text-[11px] uppercase tracking-widest opacity-80">
                Platform
              </h4>
              <ul className="space-y-2.5 text-white/85">
                <li>
                  <Link to="/" className="inline-block transition-all duration-200 hover:text-white hover:translate-x-0.5 hover:underline">
                    Home
                  </Link>
                </li>
                <li>
                  <Link to="/about" className="inline-block transition-all duration-200 hover:text-white hover:translate-x-0.5 hover:underline">
                    About Us
                  </Link>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={handleOpenLogin}
                    className="inline-block text-left transition-all duration-200 hover:text-white hover:translate-x-0.5 hover:underline cursor-pointer"
                  >
                    Authorized Login
                  </button>
                </li>
              </ul>
            </div>

            <div>
              <h4 className="font-bold text-white mb-4 text-[11px] uppercase tracking-widest opacity-80">
                Documentation
              </h4>
              <ul className="space-y-2.5 text-white/85">
                <li>
                  <Link to="/manual" className="inline-block transition-all duration-200 hover:text-white hover:translate-x-0.5 hover:underline">
                    User Manual
                  </Link>
                </li>
                <li>
                  <Link to="/compliance#privacy" className="inline-block transition-all duration-200 hover:text-white hover:translate-x-0.5 hover:underline">
                    Privacy
                  </Link>
                </li>
                <li>
                  <Link to="/compliance#regulatory" className="inline-block transition-all duration-200 hover:text-white hover:translate-x-0.5 hover:underline">
                    Regulatory Architecture
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <h4 className="font-bold text-white mb-4 text-[11px] uppercase tracking-widest opacity-80">
                Standards
              </h4>
              <ul className="space-y-2.5 text-white/85">
                <li>
                  <JargonTooltip term="SLA" darkBg>IRDAI 1-Hour SLA</JargonTooltip>
                </li>
                <li>
                  <JargonTooltip term="Section 45" darkBg>Section 45 Incontestability</JargonTooltip>
                </li>
                <li>
                  <JargonTooltip term="DPDP" darkBg>DPDP Act 2023</JargonTooltip>
                </li>
                <li>
                  <JargonTooltip term="ABDM HCX" darkBg>ABDM HCX v1.2</JargonTooltip>
                </li>
              </ul>
            </div>
          </div>
        </div>

        {/* Bottom Copyright Strip */}
        <div className="pt-6 border-t border-white/15 flex items-center justify-end text-[11px] text-white/80">
          <div>© {new Date().getFullYear()} IntelliClaim</div>
        </div>
      </div>
    </footer>
  );
}
