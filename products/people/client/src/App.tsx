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
import ApprovalsMonitor from "./pages/approvals/monitor";
import ApprovalsWorkflow from "./pages/approvals/workflow";
import TotalEmployees12 from "./pages/employees/total-12";
import CalculateSalary from "./pages/payroll-run/calculate-salary";
import FinalSalary from "./pages/payroll-run/final-salary";
import PayrollComparison from "./pages/payroll-run/comparison";
import SalaryHistory from "./pages/payroll-run/history";
import SalaryRegister from "./pages/payroll-run/salary-register";
import BonusAllowance from "./pages/payroll-run/bonus-allowance";
import PayrollDashboard from "./pages/payroll-run/dashboard";
import SalaryStructure from "./pages/payroll-run/structure";
import PayrollApproval from "./pages/payroll-run/approval";
import CompanyProfile from "./pages/company-profile";
import Payroll from "./pages/payroll";
import Leave from "./pages/leave";
import AttendanceDetailed from "./pages/attendance/detailed";
import AttendanceSummary from "./pages/attendance/summary";
import { CurrentlyPresentPage, OutOfOfficePage, WorkFromHomePage } from "./pages/attendance/category";
import AttendanceEmployee from "./pages/attendance/employee";
import Benefits from "./pages/benefits";
import Settings from "./pages/settings";
import Login, { AdminLogin, EmployeeLogin } from "./pages/login";
import Signup from "./pages/signup";
import ForgotPassword from "./pages/forgot-password";
import ActivateAccount from "./pages/activate-account";
import EmployeeDashboard from "./pages/employee/dashboard";
import EmployeeProfile from "./pages/employee/profile";
import EmployeeAttendance from "./pages/employee/attendance";
import EmployeeActivity from "./pages/employee/activity";
import EmployeeLeave from "./pages/employee/leave";
import EmployeeApplyLeave from "./pages/employee/apply-leave";
import WorkRequestsApproval from "./pages/approvals/work-requests";
import EmployeeReports from "./pages/employee/reports";
import EmployeeResignation from "./pages/employee/resignation";
import AdminResignationManagement from "./pages/admin/resignation-management";
import HelpSupport from "./pages/help-support";
import PrivacyPolicy from "./pages/privacy";
import TermsOfService from "./pages/terms";
import Announcements from "./pages/announcements";
import Policies from "./pages/policies";
import Departments from "./pages/departments";
import RazorpayTest from "./pages/razorpay-test";
import { ProtectedRoute } from "./components/protected-route";
import { Toaster } from "./components/ui/toaster";
import { Toaster as SonnerToaster } from "sonner";
import { useAuth } from "./hooks/use-auth-hook";



function App() {
  useEffect(() => {
    const theme = localStorage.getItem('theme') || 'light';
    document.documentElement.classList.remove('light-aura', 'midnight');
    if (theme !== 'system') {
      document.documentElement.classList.add(theme === 'light' ? 'light-aura' : 'midnight');
    }
  }, []);

  return (
    <div className="min-h-screen bg-[var(--bg-main)]/5">
      <Router>
        {/* Public Routes */}
        <Route path="/login" component={Login} />
        <Route path="/admin/login" component={AdminLogin} />
        <Route path="/employee/login" component={EmployeeLogin} />
        <Route path="/signup" component={Signup} />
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
        <ProtectedRoute path="/approvals/monitor" component={ApprovalsMonitor} adminOnly={true} />
        <ProtectedRoute path="/approvals/work-requests" component={WorkRequestsApproval} adminOnly={true} />
        <ProtectedRoute path="/approvals/workflow" component={ApprovalsWorkflow} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/calculate-salary" component={CalculateSalary} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/final-salary" component={FinalSalary} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/comparison" component={PayrollComparison} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/history" component={SalaryHistory} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/salary-register" component={SalaryRegister} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/bonus-allowance" component={BonusAllowance} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/dashboard" component={PayrollDashboard} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/structure" component={SalaryStructure} adminOnly={true} />
        <ProtectedRoute path="/payroll-run/approval" component={PayrollApproval} adminOnly={true} />
        <ProtectedRoute path="/payroll" component={Payroll} />
        <ProtectedRoute path="/leave" component={Leave} />
        <ProtectedRoute path="/company-profile" component={CompanyProfile} />
        <ProtectedRoute path="/attendance/summary" component={AttendanceSummary} adminOnly={true} />
        <ProtectedRoute path="/attendance/detailed" component={AttendanceDetailed} />
        <ProtectedRoute path="/attendance/present" component={CurrentlyPresentPage} adminOnly={true} />
        <ProtectedRoute path="/attendance/out-of-office" component={OutOfOfficePage} adminOnly={true} />
        <ProtectedRoute path="/attendance/wfh" component={WorkFromHomePage} adminOnly={true} />
        <ProtectedRoute path="/attendance/employee" component={AttendanceEmployee} />
        <ProtectedRoute path="/benefits" component={Benefits} />
        <ProtectedRoute path="/settings" component={Settings} />
        <ProtectedRoute path="/help-support" component={HelpSupport} />
        <ProtectedRoute path="/announcements" component={Announcements} />
        <ProtectedRoute path="/policies" component={Policies} />
        <ProtectedRoute path="/departments" component={Departments} adminOnly={true} />
        <ProtectedRoute path="/razorpay-test" component={RazorpayTest} adminOnly={true} />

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
