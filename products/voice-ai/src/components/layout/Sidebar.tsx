import { Activity, BarChart3, Bot, BookOpen, Building2, CreditCard, Flame, Link2, Megaphone, PhoneCall, ScrollText, Settings, Sheet, ShieldCheck, Users } from "lucide-react";
import { NavLink } from "react-router-dom";
import { isDigidaraWorkspace } from "../../utils/workspace";
import { isAgent } from "../../utils/role";
import digidaraLogoIcon from "../../assets/digidara-logo-icon.png";

const groups = [
  ["OVERVIEW", [{adminOnly:true,to:"/dashboard",label:"Overview",icon:BarChart3}]],
  ["ENGAGEMENT", [{to:"/customers",label:"Customers",icon:Users},{to:"/campaigns",label:"Campaigns",icon:Megaphone},{to:"/live-calls",label:"Live Calls",icon:Activity},{to:"/calls",label:"Call History",icon:PhoneCall},{to:"/bulk-calling",label:"Bulk Calling",icon:Sheet}]],
  ["SALES & INTELLIGENCE", [{to:"/leads",label:"Leads",icon:Flame},{adminOnly:true,to:"/analytics",label:"Analytics",icon:BarChart3},{adminOnly:true,to:"/knowledge-base",label:"Knowledge Base",icon:BookOpen,digidaraOnly:true},{adminOnly:true,to:"/my-knowledge-base",label:"My Knowledge Base",icon:Building2},{adminOnly:true,to:"/playground",label:"Playground",icon:Bot}]],
  ["ADMINISTRATION", [{adminOnly:true,to:"/integrations",label:"Integrations",icon:Link2},{adminOnly:true,to:"/integrations/plivo-number",label:"Calling Number",icon:PhoneCall},{adminOnly:true,to:"/team",label:"Team & Roles",icon:Users},{adminOnly:true,to:"/billing",label:"Usage & Billing",icon:CreditCard},{adminOnly:true,to:"/razorpay-test",label:"Razorpay Test",icon:CreditCard},{adminOnly:true,to:"/security",label:"Security",icon:ShieldCheck},{adminOnly:true,to:"/audit-logs",label:"Audit Logs",icon:ScrollText},{adminOnly:true,to:"/settings",label:"Settings",icon:Settings}]],
];

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const showDigidaraOnlyLinks = isDigidaraWorkspace();
  const agent = isAgent();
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
        {groups.map(([name,links]:any) => [name, links.filter((link:any) => (!link.digidaraOnly || showDigidaraOnlyLinks) && !(agent && link.adminOnly))] as [string, any[]]).filter(([, visible]) => visible.length > 0).map(([name,links]) => <section key={name}><small>{name}</small>{links.map((link:any) => (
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
