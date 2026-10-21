import { ProfileMenu } from "./ProfileMenu";
import { Activity, BarChart3, Bot, BookOpen, Building2, CreditCard, Flame, Megaphone, PhoneCall, Settings, Sheet, Users } from "lucide-react";
import { NavLink } from "react-router-dom";
import { isKnowledgeBaseOwner } from "../../utils/workspace";
import { isAgent } from "../../utils/role";
import { allows, useMyPermissions } from "../../api/permissions";
import { usePlatformAccess } from "../../api/platform";
import digidaraLogoIcon from "../../assets/digidara-logo-icon.png";

const groups = [
  // perm: the Settings > Permissions page an agent needs ("view", or "use" for Playground).
  ["OVERVIEW", [{perm:"dashboard",to:"/dashboard",label:"Overview",icon:BarChart3}]],
  ["ENGAGEMENT", [{perm:"customers",to:"/customers",label:"Customers",icon:Users},{perm:"campaigns",to:"/campaigns",label:"Campaigns",icon:Megaphone},{perm:"calls",to:"/live-calls",label:"Live Calls",icon:Activity},{perm:"calls",to:"/calls",label:"Call History",icon:PhoneCall},{perm:"bulk_calling",to:"/bulk-calling",label:"Bulk Calling",icon:Sheet}]],
  ["SALES & INTELLIGENCE", [{perm:"leads",to:"/leads",label:"Leads",icon:Flame},{perm:"analytics",to:"/analytics",label:"Analytics",icon:BarChart3},{adminOnly:true,to:"/knowledge-base",label:"Knowledge Base",icon:BookOpen,digidaraOnly:true},{perm:"knowledge_base",to:"/my-knowledge-base",label:"My Knowledge Base",icon:Building2},{perm:"playground",action:"use",to:"/playground",label:"Playground",icon:Bot}]],
  ["ADMINISTRATION", [{adminOnly:true,to:"/integrations/plivo-number",label:"Calling Number",icon:PhoneCall},{adminOnly:true,to:"/team",label:"Team & Roles",icon:Users},{adminOnly:true,to:"/billing",label:"Usage & Billing",icon:CreditCard},{adminOnly:true,to:"/settings",label:"Settings",icon:Settings},{adminOnly:true,platformOnly:true,to:"/platform",label:"Platform admin",icon:Building2}]],
];

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const showDigidaraOnlyLinks = isKnowledgeBaseOwner();
  const platformAccess = usePlatformAccess();
  const agent = isAgent();
  const permissions = useMyPermissions().data?.permissions;
  const agentMay = (link: any) => (link.perm ? allows(permissions, link.perm, link.action || "view") : !link.adminOnly);
  return (
    <nav className="sidebar-navigation flex h-full flex-col">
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
        {groups.map(([name,links]:any) => [name, links.filter((link:any) => (!link.digidaraOnly || showDigidaraOnlyLinks) && (!link.platformOnly || platformAccess.data?.allowed === true) && (!agent || agentMay(link)))] as [string, any[]]).filter(([, visible]) => visible.length > 0).map(([name,links]) => <section key={name}><small>{name}</small>{links.map((link:any) => (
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
      <div className="sidebar-account"><ProfileMenu /></div>
    </nav>
  );
}
