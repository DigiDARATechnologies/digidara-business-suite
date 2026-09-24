import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { AdminRoute, ProtectedRoute } from "./components/layout/ProtectedRoute";
import { BulkCalling } from "./pages/BulkCalling";
import { Calls } from "./pages/Calls";
import { Campaigns } from "./pages/Campaigns";
import { Customers } from "./pages/Customers";
import { Dashboard } from "./pages/Dashboard";
import { KnowledgeBase } from "./pages/KnowledgeBase";
import { LeadManagement } from "./pages/LeadManagement";
import { LeadScoring } from "./pages/LeadScoring";
import { Login } from "./pages/Login";
import { LandingPage } from "./pages/LandingPage";
import { AdminOnboarding } from "./pages/AdminOnboarding";
import { Playground } from "./pages/Playground";
import { PlivoProvisioning } from "./pages/PlivoProvisioning";
import { TenantKnowledgeBase } from "./pages/TenantKnowledgeBase";
import { Settings } from "./pages/Settings";
import RazorpayTest from "./pages/RazorpayTest";
import { AdminPage, Analytics, CallDetail, CampaignBuilder, Customer360, KnowledgeCollections, LeadsPipeline, LiveOperations, OverviewPage, PlaygroundLab, SettingsCenter } from "./pages/ProductPages";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<Login />} />
        <Route path="/onboarding" element={<AdminOnboarding />} />
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            {/* Agent-accessible: every endpoint behind these accepts the agent role. */}
            <Route path="/customers" element={<Customers />} />
            <Route path="/customers/:id" element={<Customer360 />} />
            <Route path="/campaigns" element={<Campaigns />} />
            <Route path="/campaigns/new" element={<CampaignBuilder />} />
            <Route path="/campaigns/:id/edit" element={<CampaignBuilder />} />
            <Route path="/leads" element={<LeadsPipeline />} />
            <Route path="/live-calls" element={<LiveOperations />} />
            <Route path="/calls" element={<Calls />} />
            <Route path="/calls/:id" element={<CallDetail />} />
            <Route path="/bulk-calling" element={<BulkCalling />} />
            <Route path="/lead-scoring" element={<LeadScoring />} />
            {/* Admin-only: their endpoints answer an agent with 403 (BUG-003). */}
            <Route element={<AdminRoute />}>
              <Route path="/dashboard" element={<OverviewPage />} />
              <Route path="/playground" element={<PlaygroundLab />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/knowledge-base" element={<KnowledgeBase />} />
              <Route path="/my-knowledge-base" element={<TenantKnowledgeBase />} />
              <Route path="/integrations" element={<Navigate to="/dashboard" replace />} />
              <Route path="/integrations/plivo-number" element={<PlivoProvisioning />} />
              <Route path="/team" element={<Navigate to="/dashboard" replace />} />
              <Route path="/billing" element={<AdminPage type="billing" />} />
              <Route path="/razorpay-test" element={<RazorpayTest />} />
              <Route path="/audit-logs" element={<Navigate to="/dashboard" replace />} />
              <Route path="/security" element={<Navigate to="/dashboard" replace />} />
              <Route path="/settings" element={<SettingsCenter />} />
            </Route>
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
