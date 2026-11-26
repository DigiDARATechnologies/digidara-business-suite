import { HelpCenter } from "./pages/HelpCenter";
import { VoiceSupport, VoiceReleaseNotes } from "./pages/VoiceSupport";
import { VoiceLegal } from "./pages/VoiceLegal";
import { SettingsCenter } from "./pages/SettingsCenter";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { AdminRoute, ProtectedRoute, WorkspaceRoute } from "./components/layout/ProtectedRoute";
import { PlatformLayout } from "./components/layout/PlatformLayout";
import { PermissionRoute } from "./components/layout/PermissionRoute";
import { BulkCalling } from "./pages/BulkCalling";
import { PlatformDashboardPage, PlatformPayments, PlatformTenantDetailPage, PlatformTenants, PlatformUsage, PlatformUsers } from "./pages/PlatformAdmin";
import { Calls } from "./pages/Calls";
import { Campaigns } from "./pages/Campaigns";
import { Customers } from "./pages/Customers";
import { KnowledgeBase } from "./pages/KnowledgeBase";
import { LeadManagement } from "./pages/LeadManagement";
import { LeadScoring } from "./pages/LeadScoring";
import { Login } from "./pages/Login";
import { ForgotPassword, ResetPassword } from "./pages/PasswordReset";
import { LandingPage } from "./pages/LandingPage";
import { AdminOnboarding } from "./pages/AdminOnboarding";
import { Playground } from "./pages/Playground";
import { TenantKnowledgeBase } from "./pages/TenantKnowledgeBase";
import { Settings } from "./pages/Settings";
import { AdminPage, CallDetail, CampaignBuilder, Customer360, KnowledgeCollections, PlaygroundLab } from "./pages/ProductPages";
import { Analytics } from "./pages/Analytics";
import { LiveOperations } from "./pages/LiveCalls";
import { LeadsPipeline } from "./pages/Leads";
import { OverviewPage } from "./pages/Dashboard";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<Login />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/onboarding" element={<AdminOnboarding />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<PlatformLayout />}>
            <Route path="/platform" element={<PlatformDashboardPage />} />
            <Route path="/platform/workspaces" element={<PlatformTenants />} />
            <Route path="/platform/payments" element={<PlatformPayments />} />
            <Route path="/platform/users" element={<PlatformUsers />} />
            <Route path="/platform/usage" element={<PlatformUsage />} />
            <Route path="/platform/:id" element={<PlatformTenantDetailPage />} />
          </Route>
          <Route element={<WorkspaceRoute />}>
          <Route element={<AppLayout />}>
            <Route path="/help-center" element={<HelpCenter />} />
            <Route path="/support" element={<VoiceReleaseNotes />} />
            <Route path="/contact-support" element={<VoiceSupport key="support" />} />
            <Route path="/terms" element={<VoiceLegal policy="terms" />} />
            <Route path="/privacy" element={<VoiceLegal policy="privacy" />} />
            {/* Agents: each page follows Settings > Permissions (admins see everything). */}
            <Route element={<PermissionRoute page="customers" />}>
              <Route path="/customers" element={<Customers />} />
              <Route path="/customers/:id" element={<Customer360 />} />
            </Route>
            <Route element={<PermissionRoute page="campaigns" />}>
              <Route path="/campaigns" element={<Campaigns />} />
            </Route>
            <Route element={<PermissionRoute page="campaigns" action="create" />}>
              <Route path="/campaigns/new" element={<CampaignBuilder />} />
            </Route>
            <Route element={<PermissionRoute page="campaigns" action="update" />}>
              <Route path="/campaigns/:id/edit" element={<CampaignBuilder />} />
            </Route>
            <Route element={<PermissionRoute page="leads" />}>
              <Route path="/leads" element={<LeadsPipeline />} />
              <Route path="/lead-scoring" element={<LeadScoring />} />
            </Route>
            <Route element={<PermissionRoute page="calls" />}>
              <Route path="/live-calls" element={<LiveOperations />} />
              <Route path="/calls" element={<Calls />} />
              <Route path="/calls/:id" element={<CallDetail />} />
            </Route>
            <Route element={<PermissionRoute page="bulk_calling" />}>
              <Route path="/bulk-calling" element={<BulkCalling />} />
            </Route>
            <Route element={<PermissionRoute page="dashboard" />}>
              <Route path="/dashboard" element={<OverviewPage />} />
            </Route>
            <Route element={<PermissionRoute page="analytics" />}>
              <Route path="/analytics" element={<Analytics />} />
            </Route>
            <Route element={<PermissionRoute page="playground" action="use" />}>
              <Route path="/playground" element={<PlaygroundLab />} />
            </Route>
            <Route element={<PermissionRoute page="knowledge_base" />}>
              <Route path="/my-knowledge-base" element={<TenantKnowledgeBase />} />
            </Route>
            {/* Always admin-only: account-level settings and the shared DigiDARA KB. */}
            <Route element={<AdminRoute />}>
              <Route path="/knowledge-base" element={<KnowledgeBase />} />
              <Route path="/integrations/plivo-number" element={<Navigate to="/settings?section=calling-number" replace />} />
              <Route path="/team" element={<Navigate to="/settings?section=team" replace />} />
              <Route path="/billing" element={<AdminPage type="billing" />} />
              <Route path="/settings" element={<SettingsCenter />} />
            </Route>
          </Route>
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
