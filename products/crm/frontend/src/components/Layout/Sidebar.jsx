import { IconBrandWhatsapp, IconBriefcase, IconBuildingCommunity, IconCalendar, IconChartBar, IconChecklist, IconGitBranch, IconLayoutDashboard, IconLogout, IconMessage, IconRobot, IconRocket, IconSettings, IconTargetArrow, IconUsers, IconX } from "@tabler/icons-react";
import { Link, NavLink } from "react-router-dom";
import { useAuth } from "../../context/AuthContext.jsx";
import { can, roleLabel } from "../../permissions.js";
import ProfileAvatar from "./ProfileAvatar.jsx";
import { nextPlanCode, planAllowsPage, planName } from "../../planAccess.js";

const items = [
  ["Main", "Dashboard", "/dashboard", IconLayoutDashboard, "dashboard"],
  ["Management", "Leads", "/leads", IconTargetArrow, "leads"],
  ["Management", "Customers", "/customers", IconBriefcase, "customers"],
  ["Management", "Tasks", "/tasks", IconChecklist, "tasks"],
  ["Management", "Calendar", "/calendar", IconCalendar, "calendar"],
  ["Management", "Communication", "/communication", IconMessage, "communication"],
  ["Management", "WhatsApp messages", "/communication/whatsapp", IconBrandWhatsapp, "whatsapp_messages"],
  ["Intelligence", "AI chat", "/ai-chat", IconRobot, "ai_chat"],
  ["Administration", "AI follow-ups", "/ai-followups", IconMessage, "ai_followups"],
  ["Administration", "Workflows", "/workflows", IconGitBranch, "workflows"],
  ["Administration", "Campaigns", "/campaigns", IconRocket, "campaigns"],
  ["Administration", "Reports", "/reports", IconChartBar, "reports"],
  ["Administration", "Employees", "/employees", IconUsers, "employees"],
  ["Administration", "Settings", "/settings", IconSettings, "settings"],
  ["DigiDARA", "Super Admin", "/super-admin", IconBuildingCommunity, "super_admin"],
];

export default function Sidebar({ open = false, onClose }) {
  const { user, subscription, planLoading, logout } = useAuth();
  const companyName = user.tenant?.name || "Digidara CRM";
  const companyLogo = user.tenant?.logo_url || `${import.meta.env.BASE_URL}assets/digidara-company-logo.png`;
  const upgradePlan = nextPlanCode(subscription);
  let section = "";
  return (
    <aside id="crm-navigation" className={`sidebar ${open ? "open" : ""}`} aria-label="CRM navigation">
      <div className="brand"><div className="logo company-logo"><img src={companyLogo} alt={`${companyName} logo`} /></div><div><strong>{companyName}</strong><span>CRM workspace</span></div><button className="icon-btn sidebar-close" type="button" onClick={onClose} aria-label="Close CRM navigation"><IconX size={19} /></button></div>
      <div className="sidebar-pulse"><strong>CRM command center</strong><span>Leads, customers, campaigns, tasks and client growth</span></div>
      <nav>{items.filter((x) => (x[4] === "super_admin" ? user.is_super_admin : can(user, x[4])) && (!planLoading && planAllowsPage(subscription, x[4]))).map(([group, label, href, Icon]) => {
        const head = group !== section; section = group;
        return <div key={href}>{head && <p className="nav-head">{group}</p>}<NavLink to={href}><Icon size={18} />{label}</NavLink></div>;
      })}</nav>
      {user.role === "admin" && !user.is_super_admin && subscription && <div className="sidebar-plan-link">
        <span>Current plan</span><strong>{planName(subscription.plan_code)}</strong>
        <Link to={`/settings?tab=billing${upgradePlan ? `&upgrade_plan=${upgradePlan}` : ""}`}>
          {upgradePlan ? `Upgrade to ${planName(upgradePlan)}` : "View plan"}
        </Link>
      </div>}
      <footer><ProfileAvatar user={user} className="sidebar-profile-avatar" /><div><strong>{user.name}</strong><span>{user.role_label || roleLabel(user.permission_role || user.role)} · {user.tenant?.name || "Workspace"}</span></div><button className="icon-btn" onClick={logout} title="Logout"><IconLogout size={18} /></button></footer>
    </aside>
  );
}
