import React, { useState, useEffect } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { canRoleAccess } from './config/roles';
import { EntranceSplash } from './components/common/EntranceSplash';
import { LoginModal } from './components/common/LoginModal';

import { HomePage } from './pages/HomePage';
import { AboutUsPage } from './pages/AboutUsPage';
import { CompliancePage } from './pages/CompliancePage';
import { OnboardingPage } from './pages/OnboardingPage';
import { UserManualPage } from './pages/UserManualPage';
import { QueueCommandCenter } from './pages/QueueCommandCenter';
import { AdjudicationWorkspace } from './pages/AdjudicationWorkspace';
import { ForensicLabPage } from './pages/ForensicLabPage';
import { HospitalPortalPage } from './pages/HospitalPortalPage';
import { AnalyticsDashboardPage } from './pages/AnalyticsDashboardPage';
import { SIUIntelligencePage } from './pages/SIUIntelligencePage';
import { AdminConsolePage } from './pages/AdminConsolePage';
import { CompletedRecordsPage } from './pages/CompletedRecordsPage';

function ProtectedRoute({ path, children }) {
  const { roleId, activeRole, isAuthenticated, authLoading } = useAuth();
  if (authLoading) {
    return (
      <div className="min-h-screen bg-[#F7F5EB] flex items-center justify-center text-sm font-semibold text-[#52525B]">
        Verifying secure session...
      </div>
    );
  }
  if (!isAuthenticated) {
    return <Navigate to="/?login=1" replace />;
  }
  if (!canRoleAccess(roleId, path)) {
    return <Navigate to={activeRole.defaultRoute} replace />;
  }
  return children;
}

function AppRoutes() {
  return (
    <Routes>
      {/* Public Facing Website */}
      <Route path="/" element={<HomePage />} />
      <Route path="/about" element={<AboutUsPage />} />
      <Route path="/compliance" element={<CompliancePage />} />
      <Route path="/login" element={<Navigate to="/?login=1" replace />} />
      <Route path="/manual" element={<UserManualPage />} />

      {/* Behind-Login Role-Specific Tour & Portals */}
      <Route
        path="/onboarding"
        element={
          <ProtectedRoute path="/onboarding">
            <OnboardingPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/queue"
        element={
          <ProtectedRoute path="/queue">
            <QueueCommandCenter />
          </ProtectedRoute>
        }
      />
      <Route
        path="/archive"
        element={
          <ProtectedRoute path="/archive">
            <CompletedRecordsPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/workspace"
        element={
          <ProtectedRoute path="/workspace">
            <AdjudicationWorkspace />
          </ProtectedRoute>
        }
      />
      <Route
        path="/forensic-lab"
        element={
          <ProtectedRoute path="/forensic-lab">
            <ForensicLabPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/siu-intel"
        element={
          <ProtectedRoute path="/siu-intel">
            <SIUIntelligencePage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/hospital"
        element={
          <ProtectedRoute path="/hospital">
            <HospitalPortalPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/analytics"
        element={
          <ProtectedRoute path="/analytics">
            <AnalyticsDashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/admin"
        element={
          <ProtectedRoute path="/admin">
            <AdminConsolePage />
          </ProtectedRoute>
        }
      />

      {/* Fallback Redirect */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

const ROUTE_TITLES = {
  '/': 'IntelliClaim — Health Insurance Claims & Fraud Review',
  '/about': 'About Us — IntelliClaim',
  '/compliance': 'Privacy & Rules — IntelliClaim',
  '/manual': 'User Manual — IntelliClaim',
  '/onboarding': 'Role Tour — IntelliClaim',
  '/queue': 'Claims Queue — IntelliClaim',
  '/archive': 'Completed Records — IntelliClaim',
  '/workspace': 'Claim Review Screen — IntelliClaim',
  '/forensic-lab': 'Bill Forensic Check — IntelliClaim',
  '/siu-intel': 'Fraud Patterns — IntelliClaim',
  '/hospital': 'Hospital Cashless Desk — IntelliClaim',
  '/analytics': 'Claims & Savings Overview — IntelliClaim',
  '/admin': 'Users & Registries — IntelliClaim',
};

function shouldSkipSplashInitially() {
  if (typeof window === 'undefined') return true;
  const params = new URLSearchParams(window.location.search);
  if (params.get('login') === '1') return true;
  if (window.location.pathname !== '/' || Boolean(window.location.hash)) return true;
  if (localStorage.getItem('intelliclaim_auth') === 'true') return true;
  return false;
}

function AppShell() {
  const { isAuthenticated } = useAuth();
  const location = useLocation();
  const [splashComplete, setSplashComplete] = useState(shouldSkipSplashInitially);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    if (isAuthenticated || params.get('login') === '1' || location.pathname !== '/' || Boolean(location.hash)) {
      setSplashComplete(true);
    }
  }, [isAuthenticated, location.pathname, location.search, location.hash]);

  useEffect(() => {
    document.title = ROUTE_TITLES[location.pathname] || 'IntelliClaim — Health Insurance Claims & Fraud Review';
  }, [location.pathname]);

  return (
    <>
      {!splashComplete && <EntranceSplash onComplete={() => setSplashComplete(true)} />}
      <div
        className={`transition-opacity duration-500 ${
          splashComplete ? 'opacity-100' : 'opacity-0 pointer-events-none h-screen overflow-hidden'
        }`}
      >
        <AppRoutes />
      </div>
      {splashComplete && <LoginModal />}
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppShell />
      </AuthProvider>
    </BrowserRouter>
  );
}
