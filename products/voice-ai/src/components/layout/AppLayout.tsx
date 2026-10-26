import { TOUR_EVENT } from "../tour/tourState";
import { GuidedTour } from "../tour/GuidedTour";
import { ArrowLeft, ChevronRight, Home, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { AssistantChat } from "../AssistantChat";
import { MinutesExhaustedBanner } from "../MinutesExhaustedBanner";

export function AppLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  useEffect(()=>{const close=()=>setMobileOpen(false);window.addEventListener(TOUR_EVENT,close);return()=>window.removeEventListener(TOUR_EVENT,close);},[]);
  const location = useLocation();
  useEffect(()=>setMobileOpen(false),[location.pathname,location.search]);
  const navigate = useNavigate();
  const parts = location.pathname === "/dashboard"
    ? []
    : location.pathname.split("/").filter(Boolean);
  const labels: Record<string,string> = {customers:"Customers",campaigns:"Campaigns",new:"New Campaign",edit:"Edit Campaign","live-calls":"Live Calls",calls:"Call History","bulk-calling":"Bulk Calling",leads:"Leads",analytics:"Analytics","knowledge-base":"Knowledge Base","my-knowledge-base":"My Knowledge Base",playground:"Playground",integrations:"Integrations","plivo-number":"Calling Number",team:"Team & Roles",billing:"Usage & Billing",security:"Security","audit-logs":"Audit Logs",settings:"Settings","help-center":"Help Center",support:"Release Notes","contact-support":"Contact Support",terms:"Terms of Service",privacy:"Privacy Policy"};
  const breadcrumbLabels = parts.map(x=>labels[x] || (/^\d+$/.test(x)?"Details":x));
  const currentLabel = breadcrumbLabels[breadcrumbLabels.length - 1];
  function goBack() {
    if (location.pathname.startsWith("/customers/")) return navigate("/customers");
    if (location.pathname.startsWith("/campaigns/")) return navigate("/campaigns");
    if (location.pathname.startsWith("/calls/")) return navigate("/calls");
    if (location.pathname==="/playground" && location.search.includes("campaign=")) return navigate("/campaigns");
    navigate("/dashboard");
  }
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Sidebar />
      </aside>
      <Topbar onMenu={() => setMobileOpen(true)} />
      {mobileOpen && (
        <>
          <div className="drawer-backdrop" onClick={() => setMobileOpen(false)} />
          <aside className="mobile-drawer">
            <button className="mobile-drawer-close" onClick={() => setMobileOpen(false)} aria-label="Close navigation"><X size={18}/></button>
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </aside>
        </>
      )}
      <main className="page-wrap">
        {parts.length > 0 && (
          <nav className="page-navigation" aria-label="Page navigation">
            <button type="button" className="back-btn" onClick={goBack}>
              <ArrowLeft size={16}/> Back
            </button>
            <div className="breadcrumbs">
              <Link to="/dashboard" aria-label="Overview"><Home size={14}/></Link>
              <ChevronRight size={13}/>
              <span>{currentLabel}</span>
            </div>
          </nav>
        )}
        <MinutesExhaustedBanner />
        <Outlet />
      </main>
      <AssistantChat />
      <GuidedTour />
    </div>
  );
}
