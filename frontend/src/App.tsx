import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, ProtectedRoute, RoleGuard, getHomeRouteForRole, useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { ToastProvider } from "./components/Toast";
import { AuditLogsPage } from "./pages/admin/AuditLogsPage";
import { FirmAdminDashboard } from "./pages/admin/FirmAdminDashboard";
import { FirmSettingsPage } from "./pages/admin/FirmSettingsPage";
import { PlatformAdminDashboard } from "./pages/admin/PlatformAdminDashboard";
import { ClientPortal } from "./pages/client/ClientPortal";
import { LawyerWorkbench } from "./pages/lawyer/LawyerWorkbench";
import { MatterDetailPage } from "./pages/lawyer/MatterDetailPage";
import { NotaryWorkbench } from "./pages/notary/NotaryWorkbench";
import { LoginPage } from "./pages/public/LoginPage";
import { PublicServiceDirectory } from "./pages/public/PublicServiceDirectory";
import { CalendarPage } from "./pages/shared/CalendarPage";
import { ClientsPage } from "./pages/shared/ClientsPage";
import { ReportsPage } from "./pages/shared/ReportsPage";
import { TemplateEditorPage } from "./pages/shared/TemplateEditorPage";

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={getHomeRouteForRole(user.role)} replace />;
}

export function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            {/* Public Routes */}
            <Route path="/login" element={<LoginPage />} />
            <Route path="/public/:tenantSlug" element={<PublicServiceDirectory />} />
            <Route path="/" element={<HomeRedirect />} />

            {/* Authenticated Role-Adaptive Routes */}
            <Route
              path="/platform-admin"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["PLATFORM_ADMIN"]}>
                    <Layout><PlatformAdminDashboard /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/firm-admin"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["FIRM_ADMIN"]}>
                    <Layout><FirmAdminDashboard /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/audit-logs"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["PLATFORM_ADMIN", "FIRM_ADMIN"]}>
                    <Layout><AuditLogsPage /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/settings"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["FIRM_ADMIN"]}>
                    <Layout><FirmSettingsPage /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/notary"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["FIRM_ADMIN", "NOTARY", "RECEPTIONIST"]}>
                    <Layout><NotaryWorkbench /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/lawyer"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["FIRM_ADMIN", "LAWYER"]}>
                    <Layout><LawyerWorkbench /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/lawyer/matters/:id"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["FIRM_ADMIN", "LAWYER"]}>
                    <Layout><MatterDetailPage /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/client"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["CLIENT"]}>
                    <Layout><ClientPortal /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/clients"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["FIRM_ADMIN", "NOTARY", "LAWYER", "RECEPTIONIST"]}>
                    <Layout><ClientsPage /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/calendar"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["FIRM_ADMIN", "NOTARY", "LAWYER", "RECEPTIONIST", "CLIENT"]}>
                    <Layout><CalendarPage /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/templates"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["FIRM_ADMIN", "NOTARY", "LAWYER"]}>
                    <Layout><TemplateEditorPage /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />
            <Route
              path="/reports"
              element={
                <ProtectedRoute>
                  <RoleGuard allowed={["FIRM_ADMIN"]}>
                    <Layout><ReportsPage /></Layout>
                  </RoleGuard>
                </ProtectedRoute>
              }
            />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}

export default App;
