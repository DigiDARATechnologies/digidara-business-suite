import { Link, Navigate, Route, Routes } from "react-router-dom";
import { Component, Suspense, lazy } from "react";
import Shell from "./components/Layout/Shell.jsx";
import { useAuth } from "./context/AuthContext.jsx";
import { can } from "./permissions.js";
import { clearSession } from "./api/client.js";
import { pageRequiresPlan, planAllowsPage } from "./planAccess.js";

const AIChat = lazy(() => import("./pages/AIChat.jsx"));
const AIFollowups = lazy(() => import("./pages/AIFollowups.jsx"));
const Campaigns = lazy(() => import("./pages/Campaigns.jsx"));
const Communication = lazy(() => import("./pages/Communication.jsx"));
const ConnectedProducts = lazy(() => import("./pages/ConnectedProducts.jsx"));
const ContactSupport = lazy(() => import("./pages/ContactSupport.jsx"));
const HelpCenter = lazy(() => import("./pages/HelpCenter.jsx"));
const ReleaseNotes = lazy(() => import("./pages/ReleaseNotes.jsx"));
const Customers = lazy(() => import("./pages/Customers.jsx"));
const Dashboard = lazy(() => import("./pages/Dashboard.jsx"));
const Employees = lazy(() => import("./pages/Employees.jsx"));
const Leads = lazy(() => import("./pages/Leads.jsx"));
const Landing = lazy(() => import("./pages/Landing.jsx"));
const Pricing = lazy(() => import("./pages/Pricing.jsx"));
const Login = lazy(() => import("./pages/LoginRedesign.jsx"));
const Reports = lazy(() => import("./pages/Reports.jsx"));
const Settings = lazy(() => import("./pages/Settings.jsx"));
const AccountPage = lazy(() => import('./pages/AccountPage.jsx'));
const PublicInfo = lazy(() => import('./pages/PublicInfo.jsx'));
const Signup = lazy(() => import("./pages/Signup.jsx"));
const Tasks = lazy(() => import("./pages/Tasks.jsx"));
const Workflows = lazy(() => import("./pages/Workflows.jsx"));
const WhatsAppMessages = lazy(() => import("./pages/WhatsAppMessages.jsx"));
const SuperAdmin = lazy(() => import("./pages/SuperAdmin.jsx"));

function PrivateRoute({ children, page, superAdmin = false }) {
  const { user, loading, subscription, planLoading } = useAuth();
  if (loading) return <div className="boot">Loading DigiDARA AI Powered CRM...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (user.email_verification_required && !user.email_verified_at) return <Navigate to="/account/verify" replace />;
  if (superAdmin && !user.is_super_admin) return <Navigate to="/dashboard" replace />;
  if (page && !can(user, page)) return <Shell><div className="access-denied"><strong>Access denied</strong><span>You do not have permission to open this page.</span><Link to="/dashboard">Back to dashboard</Link></div></Shell>;
  if (!superAdmin && planLoading) return <div className="boot">Checking your CRM plan...</div>;
  if (!superAdmin && !user.is_super_admin && subscription?.locked) {
    // Locked workspace: Admins can only reach billing; Employees see a notice.
    if (user.role !== "admin") return <SubscriptionInactive />;
    if (page !== "settings") return <Navigate to="/settings?tab=billing&locked=1" replace />;
  }
  // Read-only workspaces can still view data; the server rejects changes and
  // the shell shows the billing banner.
  if (pageRequiresPlan(page) && !planAllowsPage(subscription, page)) {
    return <Navigate to={`/settings?tab=billing&upgrade=${encodeURIComponent(page)}`} replace />;
  }
  return <Shell>{children}</Shell>;
}

function SubscriptionInactive() {
  const { logout } = useAuth();
  return <div className="subscription-inactive" role="alert">
    <div>
      <h1>Subscription inactive</h1>
      <p>Your workspace subscription is inactive. Please contact your admin.</p>
      <button className="btn secondary" type="button" onClick={() => logout()}>Sign out</button>
    </div>
  </div>;
}

// 10 Oct 2026: /login in a new or duplicated tab showed the form although the
// session (validated by AuthContext against the server) was still active.
function GuestRoute({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="boot">Loading DigiDARA AI Powered CRM...</div>;
  return user ? <Navigate to="/dashboard" replace /> : children;
}

function HomeRoute() {
  const { user, loading } = useAuth();
  if (loading) return <div className="boot">Loading DigiDARA AI Powered CRM...</div>;
  return user ? <Navigate to="/dashboard" replace /> : <Landing />;
}

class AppErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    console.error("DigiDARA AI Powered CRM screen error", error, info);
  }

  render() {
    if (this.state.error) {
      return (
        <div className="app-error">
          <div>
            <strong>DigiDARA AI Powered CRM could not load this screen.</strong>
            <span>Your work and login are safe. Reload this screen to try again.</span>
            <button onClick={() => location.reload()}>Reload screen</button>
            <button className="secondary" onClick={() => {
              clearSession();
              location.href = "/login";
            }}>Sign in again</button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function App() {
  return (
    <AppErrorBoundary>
      <Suspense fallback={<div className="boot">Loading DigiDARA AI Powered CRM...</div>}>
        <Routes>
          <Route path="/login" element={<GuestRoute><Login /></GuestRoute>} />
          <Route path="/t/:tenantSlug/login" element={<GuestRoute><Login /></GuestRoute>} />
          <Route path="/forgot-password" element={<AccountPage kind="forgot" />} />
          <Route path="/account/:mode" element={<AccountPage />} />
          <Route path="/terms" element={<PublicInfo kind="terms" />} />
          <Route path="/privacy" element={<PublicInfo kind="privacy" />} />
          <Route path="/support" element={<PublicInfo kind="support" />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/pricing" element={<Pricing />} />
          <Route path="/" element={<HomeRoute />} />
          <Route path="/dashboard" element={<PrivateRoute page="dashboard"><Dashboard /></PrivateRoute>} />
          <Route path="/leads" element={<PrivateRoute page="leads"><Leads /></PrivateRoute>} />
          <Route path="/customers" element={<PrivateRoute page="customers"><Customers /></PrivateRoute>} />
          <Route path="/tasks" element={<PrivateRoute page="tasks"><Tasks /></PrivateRoute>} />
          <Route path="/calendar" element={<PrivateRoute page="calendar"><Navigate to="/tasks?display=calendar" replace /></PrivateRoute>} />
          <Route path="/ai-chat" element={<PrivateRoute page="ai_chat"><AIChat /></PrivateRoute>} />
          <Route path="/ai-copilot" element={<Navigate to="/ai-chat" replace />} />
          <Route path="/ai-followups" element={<PrivateRoute page="ai_followups"><AIFollowups /></PrivateRoute>} />
          <Route path="/workflows" element={<PrivateRoute page="workflows"><Workflows /></PrivateRoute>} />
          <Route path="/notifications" element={<Navigate to="/dashboard" replace />} />
          <Route path="/campaigns" element={<PrivateRoute page="campaigns"><Campaigns /></PrivateRoute>} />
          <Route path="/communication" element={<PrivateRoute page="communication"><Communication /></PrivateRoute>} />
          <Route path="/connected-products" element={<PrivateRoute page="settings"><ConnectedProducts /></PrivateRoute>} />
          <Route path="/contact-support" element={<PrivateRoute><ContactSupport /></PrivateRoute>} />
          <Route path="/help-center" element={<PrivateRoute><HelpCenter /></PrivateRoute>} />
          <Route path="/release-notes" element={<PrivateRoute><ReleaseNotes /></PrivateRoute>} />
          <Route path="/communication/whatsapp" element={<PrivateRoute page="whatsapp_messages"><WhatsAppMessages /></PrivateRoute>} />
          <Route path="/reports" element={<PrivateRoute page="reports"><Reports /></PrivateRoute>} />
          <Route path="/employees" element={<PrivateRoute page="employees"><Employees /></PrivateRoute>} />
          <Route path="/settings" element={<PrivateRoute page="settings"><Settings /></PrivateRoute>} />
          <Route path="/super-admin" element={<PrivateRoute superAdmin><SuperAdmin /></PrivateRoute>} />
        </Routes>
      </Suspense>
    </AppErrorBoundary>
  );
}
