import { useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Building2, Coins, CreditCard, LayoutDashboard, LogOut, ShieldCheck, Users } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { isPlatformOnly } from "../../utils/role";

const TABS = [
  { to: "/platform", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/platform/workspaces", label: "Workspaces", icon: Building2, end: false },
  { to: "/platform/payments", label: "Payments", icon: CreditCard, end: false },
  { to: "/platform/usage", label: "AI usage", icon: Coins, end: false },
  { to: "/platform/users", label: "Users", icon: Users, end: false },
];

/** Shell for the Platform admin pages. The super-admin account sees only this;
 *  DigiDARA workspace admins also get a link back to their workspace. */
export function PlatformLayout() {
  const queryClient = useQueryClient();
  let email = "";
  try { email = String(JSON.parse(localStorage.getItem("digidara-user") || "{}").email || ""); } catch { /* label only */ }

  async function logout() {
    await queryClient.cancelQueries();
    queryClient.clear();
    localStorage.removeItem("digidara-token");
    localStorage.removeItem("digidara-user");
    window.location.replace("/login");
  }

  return (
    <div className="platform-shell">
      <aside className="platform-sidebar">
        <div className="platform-brand">
          <span className="platform-brand-icon" aria-hidden="true"><ShieldCheck size={20} /></span>
          <div>
            <b>BizDARA Voice AI</b>
            <span>Platform admin</span>
          </div>
        </div>
        <nav className="platform-tabs" aria-label="Platform admin sections">
          <small className="platform-nav-label">MANAGE</small>
          {TABS.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => (isActive ? "active" : "")}>
              <Icon size={18} /> {label}
            </NavLink>
          ))}
        </nav>
        <div className="platform-account">
          {!isPlatformOnly() && (
            <NavLink to="/dashboard" className="platform-back"><ArrowLeft size={16} /> My workspace</NavLink>
          )}
          <div className="platform-user" title={email}>
            <span aria-hidden="true">{(email[0] || "A").toUpperCase()}</span>
            <small>{email}</small>
          </div>
          <button type="button" onClick={() => void logout()}><LogOut size={16} /> Log out</button>
        </div>
      </aside>
      <main className="platform-main">
        <Outlet />
      </main>
    </div>
  );
}
