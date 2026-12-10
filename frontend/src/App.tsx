import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { AppShell } from "@/components/layout/AppShell";
import { LoadingSpinner } from "@/components/ui/Primitives";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { ActivityPage } from "@/pages/ActivityPage";
import { AlertsPage } from "@/pages/AlertsPage";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { AnalyzerPage } from "@/pages/AnalyzerPage";
import { LoginPage, RegisterPage } from "@/pages/AuthPages";
import { ComparePlansPage } from "@/pages/ComparePlansPage";
import { ConnectionsPage } from "@/pages/ConnectionsPage";
import { DashboardPage } from "@/pages/DashboardPage";
import { IndexesPage } from "@/pages/IndexesPage";
import { QueriesPage } from "@/pages/QueriesPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { SettingsPage } from "@/pages/SettingsPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 10_000,
    },
  },
});

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface-950">
        <LoadingSpinner label="Loading QueryLens session..." />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route
        element={
          <ProtectedRoute>
            <AppShell />
          </ProtectedRoute>
        }
      >
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/queries" element={<QueriesPage />} />
        <Route path="/activity" element={<ActivityPage />} />
        <Route path="/indexes" element={<IndexesPage />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route path="/analyzer" element={<AnalyzerPage />} />
        <Route path="/compare" element={<ComparePlansPage />} />
        <Route path="/connections" element={<ConnectionsPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}
