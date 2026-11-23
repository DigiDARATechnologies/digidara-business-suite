import { Redirect, Router, Route } from "wouter";
import { useEffect } from "react";
import Home from "./pages/home";
import Dashboard from "./pages/dashboard";
import AdminProfile from "./pages/admin/profile";
import AdminActivityManagement from "./pages/admin/activities";
import EmployeeProfiles from "./pages/employees/profiles";
import EmployeePayments from "./pages/employees/payments";
import EmployeeAnalytics from "./pages/employees/analytics";
import EmployeeCredentials from "./pages/employees/credentials";
import RecruitmentMatch from "./pages/employees/recruitment";
import ApprovalsMonitor from "./pages/approvals/monitor";
import ApprovalsWorkflow from "./pages/approvals/workflow";
import TotalEmployees12 from "./pages/employees/total-12";
import SalaryHistory from "./pages/payroll-run/history";
import CompanyProfile from "./pages/company-profile";
import Payroll from "./pages/payroll";
import Leave from "./pages/leave";
import AttendanceDetailed from "./pages/attendance/detailed";
import AttendanceSummary from "./pages/attendance/summary";
import AttendanceEmployee from "./pages/attendance/employee";
import Benefits from "./pages/benefits";
import Settings from "./pages/settings";
import PlanBilling from "./pages/plan-billing";
import Login, { AdminLogin, EmployeeLogin } from "./pages/login";
import Signup from "./pages/signup";
import GoogleComplete from "./pages/google-complete";
import ForgotPassword from "./pages/forgot-password";
import ActivateAccount from "./pages/activate-account";
import EmployeeDashboard from "./pages/employee/dashboard";
import EmployeeProfile from "./pages/employee/profile";
import EmployeeAttendance from "./pages/employee/attendance";
import EmployeeActivity from "./pages/employee/activity";
import EmployeeLeave from "./pages/employee/leave";
import EmployeeApplyLeave from "./pages/employee/apply-leave";
import EmployeeReports from "./pages/employee/reports";
import EmployeeResignation from "./pages/employee/resignation";
import AdminResignationManagement from "./pages/admin/resignation-management";
import HelpSupport from "./pages/help-support";
import PrivacyPolicy from "./pages/privacy";
import TermsOfService from "./pages/terms";
import Announcements from "./pages/announcements";
import Policies from "./pages/policies";
import Departments from "./pages/departments";
import PlatformOrganizations from "./pages/platform/organizations";
import PlatformOrganizationDetails from "./pages/platform/organization-details";
import { ProtectedRoute } from "./components/protected-route";
import { Toaster } from "./components/ui/toaster";
import { Toaster as SonnerToaster } from "sonner";
import { useAuth } from "./hooks/use-auth-hook";

const PayrollRunFallback = () => <Redirect to="/employees/payments" />;



function App() {
  useEffect(() => {
    const theme = localStorage.getItem('theme') || 'light';
    document.documentElement.classList.remove('light-aura', 'midnight');
    if (theme !== 'system') {
      document.documentElement.classList.add(theme === 'light' ? 'light-aura' : 'midnight');
    }
  }, []);

  return (
    <div className="min-h-screen bg-[var(--bg-main)] text-[var(--text-primary)]">
      <Router>
        {/* Public Routes */}
        <Route path="/login" component={Login} />
        <Route path="/admin/login" component={AdminLogin} />
        <Route path="/employee/login" component={EmployeeLogin} />
        <Route path="/signup" component={Signup} />
        <Route path="/auth/google/complete" component={GoogleComplete} />
        <Route path="/forgot-password" component={ForgotPassword} />
        <Route path="/activate-account" component={ActivateAccount} />
        <Route path="/privacy" component={PrivacyPolicy} />
        <Route path="/terms" component={TermsOfService} />

        {/* Protected routes - redirect to /login if not authenticated */}
        <ProtectedRoute path="/dashboard" component={Dashboard} />
        <ProtectedRoute path="/admin/profile" component={AdminProfile} adminOnly={true} />
        <ProtectedRoute path="/admin/activities" component={AdminActivityManagement} adminOnly={true} />
        <ProtectedRoute path="/employees/profiles" component={EmployeeProfiles} adminOnly={true} />
        <ProtectedRoute path="/employees/total-12" component={TotalEmployees12} />
        <ProtectedRoute path="/employees/payments" component={EmployeePayments} adminOnly={true} />
        <ProtectedRoute path="/employees/analytics" component={EmployeeAnalytics} adminOnly={true} />
        <ProtectedRoute path="/employees/credentials" component={EmployeeCredentials} adminOnly={true} />
        <ProtectedRoute path="/employees/recruitment" component={RecruitmentMatch} adminOnly={true} />
        <ProtectedRoute path="/approvals/monitor" component={ApprovalsMonitor} adminOnly={true} />
        <ProtectedRoute path="/approvals/workflow" component={ApprovalsWorkflow} adminOnly={true} />
        {/* Payroll is managed from the tenant-backed Employee Payments workflow. */}
        <ProtectedRoute path="/payroll-run/calculate-salary" component={PayrollRunFallback} adminOnly={true} />
        {/* Retired mock-up routes redirect to the tenant-backed payroll workflow. */}
        <ProtectedRoute path="/payroll-run/final-salary" component={PayrollRunFallback} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/comparison" component={PayrollRunFallback} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/history" component={SalaryHistory} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/bonus-allowance" component={PayrollRunFallback} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/dashboard" component={PayrollRunFallback} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/structure" component={PayrollRunFallback} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/approval" component={PayrollRunFallback} adminOnly={true} />
        <ProtectedRoute path="/payroll" component={Payroll} />
        <ProtectedRoute path="/leave" component={Leave} />
        <ProtectedRoute path="/company-profile" component={CompanyProfile} />
        <ProtectedRoute path="/attendance/summary" component={AttendanceSummary} adminOnly={true} />
        <ProtectedRoute path="/attendance/detailed" component={AttendanceDetailed} />
        <ProtectedRoute path="/attendance/employee" component={AttendanceEmployee} />
        <ProtectedRoute path="/benefits" component={Benefits} />
        <ProtectedRoute path="/settings" component={Settings} />
        <ProtectedRoute path="/plan-billing" component={PlanBilling} adminOnly={true} />
        <ProtectedRoute path="/help-support" component={HelpSupport} />
        <ProtectedRoute path="/announcements" component={Announcements} />
        <ProtectedRoute path="/policies" component={Policies} />
        <ProtectedRoute path="/departments" component={Departments} adminOnly={true} />
        <ProtectedRoute path="/platform/organizations" component={PlatformOrganizations} platformOnly={true} />
        <ProtectedRoute path="/platform/organizations/:id" component={PlatformOrganizationDetails} platformOnly={true} />

        {/* Employee Portal Routes */}
        <ProtectedRoute path="/employee/dashboard" component={EmployeeDashboard} />
        <ProtectedRoute path="/employee/profile" component={EmployeeProfile} />
        <ProtectedRoute path="/employees/profile/:id" component={EmployeeProfile} />
        <ProtectedRoute path="/employee/attendance" component={EmployeeAttendance} />
        <ProtectedRoute path="/employee/activity" component={EmployeeActivity} />
        <ProtectedRoute path="/employee/leave" component={EmployeeLeave} />
        <ProtectedRoute path="/employee/apply-leave" component={EmployeeApplyLeave} />
        <ProtectedRoute path="/employee/reports" component={EmployeeReports} />
        <ProtectedRoute path="/employee/resignation" component={EmployeeResignation} />
        <ProtectedRoute path="/admin/resignation-management" component={AdminResignationManagement} adminOnly={true} />

        {/* Root route */}
        <Route path="/" component={Home} />
      </Router>
      <Toaster />
      <SonnerToaster theme="light" richColors position="top-right" />
    </div>
  );
}

export default App;
