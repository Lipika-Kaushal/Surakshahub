import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router";
import { AuthProvider } from "./shared/auth/AuthContext";
import { RequireRole } from "./shared/auth/RequireRole";
import { Layout } from "./shared/components/Layout";

// CLIENT module
const HomePage = lazy(() => import("./client/pages/HomePage"));
const LoginPage = lazy(() => import("./client/pages/LoginPage"));
const RegisterPage = lazy(() => import("./client/pages/RegisterPage"));
const QuotePage = lazy(() => import("./client/pages/QuotePage"));
const ApplicationPage = lazy(() => import("./client/pages/ApplicationPage"));
const CheckoutPage = lazy(() => import("./client/pages/CheckoutPage"));
const MyPoliciesPage = lazy(() => import("./client/pages/MyPoliciesPage"));
const PolicyDocumentPage = lazy(() => import("./client/pages/PolicyDocumentPage"));
const NotificationsPage = lazy(() => import("./client/pages/NotificationsPage"));
const ProfilePage = lazy(() => import("./client/pages/ProfilePage"));
const AssistantPage = lazy(() => import("./client/pages/AssistantPage"));
// ADMIN module
const AdminDashboardPage = lazy(() => import("./admin/pages/AdminDashboardPage"));
const AdminProductsPage = lazy(() => import("./admin/pages/AdminProductsPage"));
const AdminPoliciesPage = lazy(() => import("./admin/pages/AdminPoliciesPage"));
const AdminCustomersPage = lazy(() => import("./admin/pages/AdminCustomersPage"));
const AdminAuditPage = lazy(() => import("./admin/pages/AdminAuditPage"));
const AdminAssistantPage = lazy(() => import("./admin/pages/AdminAssistantPage"));

const client = (el: React.ReactNode) => <RequireRole roles={["CLIENT"]}>{el}</RequireRole>;
const admin = (el: React.ReactNode) => <RequireRole roles={["ADMIN"]}>{el}</RequireRole>;

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Suspense fallback={<p aria-busy="true">Loading…</p>}>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={<HomePage />} />
              <Route path="login" element={<LoginPage />} />
              <Route path="register" element={<RegisterPage />} />
              <Route path="plans/:productId" element={<QuotePage />} />
              <Route path="apply/:quoteId" element={client(<ApplicationPage />)} />
              <Route path="checkout/:policyId" element={client(<CheckoutPage />)} />
              <Route path="policies" element={client(<MyPoliciesPage />)} />
              <Route path="policies/:policyId/document" element={client(<PolicyDocumentPage />)} />
              <Route path="notifications" element={client(<NotificationsPage />)} />
              <Route path="profile" element={client(<ProfilePage />)} />
              <Route path="assistant" element={client(<AssistantPage />)} />
              <Route path="admin" element={admin(<AdminDashboardPage />)} />
              <Route path="admin/products" element={admin(<AdminProductsPage />)} />
              <Route path="admin/policies" element={admin(<AdminPoliciesPage />)} />
              <Route path="admin/customers" element={admin(<AdminCustomersPage />)} />
              <Route path="admin/audit" element={admin(<AdminAuditPage />)} />
              <Route path="admin/assistant" element={admin(<AdminAssistantPage />)} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
  );
}
