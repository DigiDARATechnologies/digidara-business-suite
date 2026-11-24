import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext.jsx";
import Sidebar from "./Sidebar.jsx";
import Topbar from "./Topbar.jsx";
import OnboardingGuide from "../onboarding/OnboardingGuide.jsx";

// Payment failed / read-only / locked reach everyone; trial and expiry
// reminders only reach admins, who are the ones who can act on them.
const EVERYONE_BANNERS = new Set(["payment_failed", "read_only", "locked"]);

function AppBillingBanner() {
  const { user, subscription } = useAuth();
  const banner = subscription?.banner;
  if (!user || user.is_super_admin || !banner) return null;
  const isAdmin = user.role === "admin";
  if (!isAdmin && !EVERYONE_BANNERS.has(banner.kind)) return null;
  return <div className={`billing-banner app-billing-banner ${banner.tone || "info"}`} role={banner.tone === "red" ? "alert" : "status"}>
    <span>{banner.message}{!isAdmin ? " Please contact your admin." : ""}</span>
    {isAdmin && <Link to="/settings?tab=billing">Open Plan &amp; Billing</Link>}
  </div>;
}

export default function Shell({ children }) {
  const [navigationOpen, setNavigationOpen] = useState(false);
  const location = useLocation();

  useEffect(() => { setNavigationOpen(false); }, [location.pathname]);
  useEffect(() => {
    if (!navigationOpen) return undefined;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const close = (event) => { if (event.key === "Escape") setNavigationOpen(false); };
    document.addEventListener("keydown", close);
    return () => {
      document.body.style.overflow = previous;
      document.removeEventListener("keydown", close);
    };
  }, [navigationOpen]);

  return <div className={`shell ${navigationOpen ? "navigation-open" : ""}`}>
    <Sidebar open={navigationOpen} onClose={() => setNavigationOpen(false)} />
    <button className="sidebar-backdrop" type="button" aria-label="Close navigation" onClick={() => setNavigationOpen(false)} />
    <main><Topbar navigationOpen={navigationOpen} onMenuClick={() => setNavigationOpen(true)} /><div className="content lead-font-scale"><AppBillingBanner />{children}</div></main>
    <OnboardingGuide />
  </div>;
}
