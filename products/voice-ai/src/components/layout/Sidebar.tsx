import { Activity, BarChart3, Bot, BookOpen, Building2, CreditCard, Flame, Link2, Megaphone, PhoneCall, ScrollText, Settings, Sheet, ShieldCheck, Users } from "lucide-react";
import { NavLink } from "react-router-dom";
import { isDigidaraWorkspace } from "../../utils/workspace";
import digidaraLogoIcon from "../../assets/digidara-logo-icon.png";

const groups = [
  ["OVERVIEW", [{to:"/dashboard",label:"Overview",icon:BarChart3}]],
  ["ENGAGEMENT", [{to:"/customers",label:"Customers",icon:Users},{to:"/campaigns",label:"Campaigns",icon:Megaphone},{to:"/live-calls",label:"Live Calls",icon:Activity},{to:"/calls",label:"Call History",icon:PhoneCall},{to:"/bulk-calling",label:"Bulk Calling",icon:Sheet}]],
  ["SALES & INTELLIGENCE", [{to:"/leads",label:"Leads",icon:Flame},{to:"/analytics",label:"Analytics",icon:BarChart3},{to:"/knowledge-base",label:"Knowledge Base",icon:BookOpen,digidaraOnly:true},{to:"/my-knowledge-base",label:"My Knowledge Base",icon:Building2},{to:"/playground",label:"Playground",icon:Bot}]],
  ["ADMINISTRATION", [{to:"/integrations",label:"Integrations",icon:Link2},{to:"/integrations/plivo-number",label:"Calling Number",icon:PhoneCall},{to:"/team",label:"Team & Roles",icon:Users},{to:"/billing",label:"Usage & Billing",icon:CreditCard},{to:"/razorpay-test",label:"Razorpay Test",icon:CreditCard},{to:"/security",label:"Security",icon:ShieldCheck},{to:"/audit-logs",label:"Audit Logs",icon:ScrollText},{to:"/settings",label:"Settings",icon:Settings}]],
];

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const showDigidaraOnlyLinks = isDigidaraWorkspace();
  return (
    <nav className="flex h-full flex-col">
      <div className="mb-8 flex items-center gap-3 px-2">
        <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-white p-1.5 shadow-sm">
          <img src={digidaraLogoIcon} alt="DigiDARA Technologies" className="h-full w-full object-contain" />
        </div>
        <div>
          <p className="text-sm font-extrabold leading-tight text-slate-950">DigiDara AI</p>
          <p className="text-xs font-semibold text-slate-500">Voice Assistant</p>
        </div>
      </div>
      <div className="nav-groups">
        {groups.map(([name,links]:any) => <section key={name}><small>{name}</small>{links.filter((link:any) => !link.digidaraOnly || showDigidaraOnlyLinks).map((link:any) => (
          <NavLink
            key={link.to}
            to={link.to}
            onClick={onNavigate}
            className={({ isActive }) =>
              `sidebar-link ${isActive ? "sidebar-link-active" : ""}`
            }
          >
            <link.icon size={18} />
            {link.label}
          </NavLink>
        ))}</section>)}
      </div>
      <div className="connection-card"><i/>Realtime connected<small>English + Tamil ready</small></div>
    </nav>
  );
}
