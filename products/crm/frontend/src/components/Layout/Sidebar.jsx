import { useState } from "react";
import { IconBrandWhatsapp, IconBriefcase, IconCalendar, IconChartBar, IconCheck, IconChecklist, IconCopy, IconGitBranch, IconLayoutDashboard, IconLogout, IconMessage, IconRobot, IconRocket, IconSettings, IconTargetArrow, IconUsers, IconX } from "@tabler/icons-react";
import { NavLink } from "react-router-dom";
import { useAuth } from "../../context/AuthContext.jsx";
import { can, roleLabel } from "../../permissions.js";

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
];

export default function Sidebar({ open = false, onClose }) {
  const { user, logout } = useAuth();
  const [copied, setCopied] = useState("");
  const workspaceCode = user.tenant?.slug || "";

  async function copyWorkspace(value, type) {
    if (!value) return;
    await navigator.clipboard.writeText(value);
    setCopied(type);
    window.setTimeout(() => setCopied(""), 1800);
  }
  let section = "";
  return (
    <aside id="crm-navigation" className={`sidebar ${open ? "open" : ""}`} aria-label="CRM navigation">
      <div className="brand"><div className="logo company-logo"><img src={`${import.meta.env.BASE_URL}assets/digidara-company-logo.png`} alt="" /></div><div><strong>Digidara CRM</strong><span>{user.tenant?.name || "Secure workspace"}</span></div><button className="icon-btn sidebar-close" type="button" onClick={onClose} aria-label="Close CRM navigation"><IconX size={19} /></button></div>
      <div className="sidebar-pulse workspace-code"><strong>Workspace code</strong><span>{workspaceCode || "Unavailable"}</span>{workspaceCode && <><button type="button" onClick={() => copyWorkspace(workspaceCode, "code")}>{copied === "code" ? <IconCheck size={15} /> : <IconCopy size={15} />}{copied === "code" ? "Copied" : "Copy code"}</button><button type="button" onClick={() => copyWorkspace(`${location.origin}/t/${workspaceCode}/login`, "link")}>{copied === "link" ? <IconCheck size={15} /> : <IconCopy size={15} />}{copied === "link" ? "Link copied" : "Copy sign-in link"}</button></>}</div>
      <nav>{items.filter((x) => can(user, x[4])).map(([group, label, href, Icon]) => {
        const head = group !== section; section = group;
        return <div key={href}>{head && <p className="nav-head">{group}</p>}<NavLink to={href}><Icon size={18} />{label}</NavLink></div>;
      })}</nav>
      <footer><div className="avatar" style={{ background: user.avatar_color }}>{user.avatar_initials}</div><div><strong>{user.name}</strong><span>{user.role_label || roleLabel(user.permission_role || user.role)} · {user.tenant?.name || "Workspace"}</span></div><button className="icon-btn" onClick={logout} title="Logout"><IconLogout size={18} /></button></footer>
    </aside>
  );
}
