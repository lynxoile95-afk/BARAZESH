import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ThemeLanguageProvider } from "./context/ThemeLanguageContext";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ArenaLayout } from "./components/layout/ArenaLayout";
import { AuthPage } from "./pages/AuthPage";
import { MyAccountPage } from "./pages/MyAccountPage";
import { CasesDashboardPage } from "./pages/CasesDashboardPage";
import { CaseWorkspacePage } from "./pages/CaseWorkspacePage";
import { ConsultationsPage } from "./pages/ConsultationsPage";
import { RulesAdminPage } from "./pages/RulesAdminPage";
import { SubscriptionsAdminPage } from "./pages/SubscriptionsAdminPage";

const ProtectedShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm font-semibold">
        در حال بارگذاری سامانه ZAGROUS...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <ArenaLayout>{children}</ArenaLayout>;
};

const AppRoutes: React.FC = () => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm font-semibold">
        در حال بارگذاری سامانه ZAGROUS...
      </div>
    );
  }

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/cases" replace /> : <AuthPage />} />
      <Route
        path="/account"
        element={
          <ProtectedShell>
            <MyAccountPage />
          </ProtectedShell>
        }
      />
      <Route
        path="/cases"
        element={
          <ProtectedShell>
            <CasesDashboardPage />
          </ProtectedShell>
        }
      />
      <Route
        path="/cases/:caseId"
        element={
          <ProtectedShell>
            <CaseWorkspacePage />
          </ProtectedShell>
        }
      />
      <Route
        path="/consultations"
        element={
          <ProtectedShell>
            <ConsultationsPage />
          </ProtectedShell>
        }
      />
      <Route
        path="/admin/rules"
        element={
          <ProtectedShell>
            <RulesAdminPage />
          </ProtectedShell>
        }
      />
      <Route
        path="/admin/subscriptions"
        element={
          <ProtectedShell>
            <SubscriptionsAdminPage />
          </ProtectedShell>
        }
      />
      <Route path="*" element={<Navigate to={user ? "/cases" : "/login"} replace />} />
    </Routes>
  );
};

export const App: React.FC = () => (
  <ThemeLanguageProvider>
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  </ThemeLanguageProvider>
);

export default App;
