import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";

import PrivateRoute from "./PrivateRoute";
import StudentModuleRoute from "./StudentModuleRoute";
import MainLayout from "../components/layout/MainLayout";
import Login from "../features/auth/pages/Login";
import Register from "../features/auth/pages/Register";
import AcceptInvitation from "../features/auth/pages/AcceptInvitation";
import NotFound from "../features/errors/pages/NotFound";

import Dashboard        from "../features/dashboard/pages/Dashboard";
import StudentFinance   from "../features/students/pages/StudentFinance";
import ClientFinance    from "../features/clients/pages/ClientFinance";
import ProjectList      from "../features/projects/pages/ProjectList";
import ProjectDetail    from "../features/projects/pages/ProjectDetail";
import ContractList     from "../features/contracts/pages/ContractList";
import ContractDetail   from "../features/contracts/pages/ContractDetail";
import InvoiceList      from "../features/invoices/pages/InvoiceList";
import CreateInvoice    from "../features/invoices/pages/CreateInvoice";
import InvoicePreview   from "../features/invoices/pages/InvoicePreview";
import Reports          from "../features/reports/pages/Reports";
import ExpenseManagement from "../features/expenses/pages/ExpenseManagement";
import PaymentReminders  from "../features/payments/pages/PaymentReminders";
import SubscriptionList from "../features/subscriptions/pages/SubscriptionList";
import SubscriptionDetail from "../features/subscriptions/pages/SubscriptionDetail";

import Settings             from "../features/settings/pages/Settings";
import CompanyProfile       from "../features/settings/pages/CompanyProfile";
import UserProfile          from "../features/settings/pages/UserProfile";
import InvoiceSettings      from "../features/settings/pages/InvoiceSettings";
import ThemeSettings        from "../features/settings/pages/ThemeSettings";
import NotificationSettings from "../features/settings/pages/NotificationSettings";
import SecuritySettings     from "../features/settings/pages/SecuritySettings";
import AuditActivity        from "../features/settings/pages/AuditActivity";
import TeamManagement       from "../features/settings/pages/TeamManagement";
import PlanAndUsage         from "../features/settings/pages/PlanAndUsage";
import ModuleSettings       from "../features/settings/pages/ModuleSettings";

const Home = lazy(() => import("../features/home/pages/Home"));

function AppRoutes() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Suspense fallback={<div className="min-h-screen bg-[#F8F7FC]" />}><Home /></Suspense>} />
        {/* Public Auth Routes — accessible without a token */}
        <Route path="/login"    element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/signup" element={<Register />} />
        <Route path="/accept-invitation" element={<AcceptInvitation />} />

        {/* Protected Routes — redirect to /login if no token in localStorage */}
        <Route element={<PrivateRoute />}>
          <Route element={<MainLayout />}>

            <Route path="/dashboard"      element={<Dashboard />} />
            <Route path="/student-finance" element={<StudentModuleRoute><StudentFinance /></StudentModuleRoute>} />
            <Route path="/client-finance"  element={<ClientFinance />} />
            <Route path="/projects"        element={<ProjectList />} />
            <Route path="/projects/:id"    element={<ProjectDetail />} />
            <Route path="/contracts"       element={<ContractList />} />
            <Route path="/contracts/:id"   element={<ContractDetail />} />
            <Route path="/invoice"         element={<InvoiceList />} />
            <Route path="/invoice/create"  element={<CreateInvoice />} />
            <Route path="/invoice/:id"      element={<InvoicePreview />} />
            <Route path="/expenses"        element={<ExpenseManagement />} />
            <Route path="/reports"         element={<Reports />} />
            <Route path="/payment-reminders" element={<PaymentReminders />} />
            <Route path="/subscriptions" element={<SubscriptionList />} />
            <Route path="/subscriptions/:id" element={<SubscriptionDetail />} />

            {/* Settings Routes */}
            <Route path="/settings"                   element={<Settings />} />
            <Route path="/settings/company"           element={<CompanyProfile />} />
            <Route path="/settings/user"              element={<UserProfile />} />
            <Route path="/settings/invoice"           element={<InvoiceSettings />} />
            <Route path="/settings/theme"             element={<ThemeSettings />} />
            <Route path="/settings/notifications"     element={<NotificationSettings />} />
            <Route path="/settings/security"          element={<SecuritySettings />} />
            <Route path="/settings/plan"              element={<PlanAndUsage />} />
            <Route path="/settings/modules"           element={<ModuleSettings />} />
            <Route path="/settings/audit"             element={<AuditActivity />} />
            <Route path="/settings/team"              element={<TeamManagement />} />

          </Route>
        </Route>

        {/* Catch-All Route for 404 */}
        <Route path="*" element={<NotFound />} />
      </Routes>
    </BrowserRouter>
  );
}

export default AppRoutes;
