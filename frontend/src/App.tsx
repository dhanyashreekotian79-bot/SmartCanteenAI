import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ToastProvider } from "@/components/ui/toast";
import { ProtectedRoute } from "@/components/shared/ProtectedRoute";
import { AuthProvider } from "@/context/AuthContext";
import { CartProvider } from "@/context/CartContext";
import { StudentLayout } from "@/layouts/StudentLayout";
import { AdminLayout } from "@/layouts/AdminLayout";
import { LandingPage } from "@/pages/LandingPage";
import { DesignSystemPage } from "@/pages/DesignSystemPage";
import { AdminLoginPage, ForgotPasswordPage, LoginPage, RegisterPage } from "@/pages/auth/AuthPages";
import { StudentDashboardPage } from "@/pages/student/StudentDashboardPage";
import { StudentMenuPage } from "@/pages/student/StudentMenuPage";
import { StudentOrdersPage } from "@/pages/student/StudentOrdersPage";
import { StudentNotificationsPage } from "@/pages/student/StudentNotificationsPage";
import { StudentAssistantPage } from "@/pages/student/StudentAssistantPage";
import { AdminDashboardPage } from "@/pages/admin/AdminDashboardPage";
import { AdminMenuPage } from "@/pages/admin/AdminMenuPage";
import { AdminOrdersPage } from "@/pages/admin/AdminOrdersPage";
import { AdminInventoryPage } from "@/pages/admin/AdminInventoryPage";
import { AdminPreparationPage } from "@/pages/admin/AdminPreparationPage";
import { AdminWastagePage } from "@/pages/admin/AdminWastagePage";
import { AdminReportsPage } from "@/pages/admin/AdminReportsPage";
import { AdminSettingsPage } from "@/pages/admin/AdminSettingsPage";
import { AIControlCenterPage } from "@/pages/admin/AIControlCenterPage";
import { AdminApprovalsPage } from "@/pages/admin/AdminApprovalsPage";
import { AdminNotificationsPage } from "@/pages/admin/AdminNotificationsPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      staleTime: 30_000,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <CartProvider>
            <BrowserRouter>
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/design-system" element={<DesignSystemPage />} />

                <Route path="/login" element={<LoginPage />} />
                <Route path="/admin/login" element={<AdminLoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
                <Route path="/forgot-password" element={<ForgotPasswordPage />} />

                <Route path="/student" element={<StudentLayout />}>
                  <Route
                    index
                    element={
                      <ProtectedRoute allowedRoles={["STUDENT", "ADMIN"]} loginPath="/login">
                        <StudentDashboardPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route path="menu" element={<StudentMenuPage />} />
                  <Route
                    path="orders"
                    element={
                      <ProtectedRoute allowedRoles={["STUDENT", "ADMIN"]} loginPath="/login">
                        <StudentOrdersPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="notifications"
                    element={
                      <ProtectedRoute allowedRoles={["STUDENT", "ADMIN"]} loginPath="/login">
                        <StudentNotificationsPage />
                      </ProtectedRoute>
                    }
                  />
                  <Route
                    path="assistant"
                    element={
                      <ProtectedRoute allowedRoles={["STUDENT", "ADMIN"]} loginPath="/login">
                        <StudentAssistantPage />
                      </ProtectedRoute>
                    }
                  />
                </Route>

                <Route
                  path="/admin"
                  element={
                    <ProtectedRoute allowedRoles={["ADMIN"]} loginPath="/admin/login">
                      <AdminLayout />
                    </ProtectedRoute>
                  }
                >
                  <Route index element={<AdminDashboardPage />} />
                  <Route path="ai-control" element={<AIControlCenterPage />} />
                  <Route path="menu" element={<AdminMenuPage />} />
                  <Route path="orders" element={<AdminOrdersPage />} />
                  <Route path="inventory" element={<AdminInventoryPage />} />
                  <Route path="preparation" element={<AdminPreparationPage />} />
                  <Route path="wastage" element={<AdminWastagePage />} />
                  <Route path="reports" element={<AdminReportsPage />} />
                  <Route path="recommendations" element={<AdminApprovalsPage />} />
                  <Route path="notifications" element={<AdminNotificationsPage />} />
                  <Route path="settings" element={<AdminSettingsPage />} />
                </Route>

                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </BrowserRouter>
          </CartProvider>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
