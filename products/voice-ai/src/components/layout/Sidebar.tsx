import { ProfileMenu } from "./ProfileMenu";
import { Activity, BarChart3, Bot, BookOpen, Building2, CreditCard, Flame, LayoutDashboard, Megaphone, PhoneCall, Settings, Sheet, Users } from "lucide-react";
import { NavLink } from "react-router-dom";
import { isKnowledgeBaseOwner } from "../../utils/workspace";
import { isAgent } from "../../utils/role";
import { allows, useMyPermissions } from "../../api/permissions";
import { usePlatformAccess } from "../../api/platform";
import { VoiceBrand } from "../VoiceBrand";

const groups = [
  // perm: the Settings > Permissions page an agent needs ("view", or "use" for Playground).
  ["OVERVIEW", [{perm:"dashboard",to:"/dashboard",label:"Overview",icon:LayoutDashboard}]],
  ["ENGAGEMENT", [{perm:"customers",to:"/customers",label:"Customers",icon:Users},{perm:"campaigns",to:"/campaigns",label:"Campaigns",icon:Megaphone},{perm:"calls",to:"/live-calls",label:"Live Calls",icon:Activity},{perm:"calls",to:"/calls",label:"Call History",icon:PhoneCall},{perm:"bulk_calling",to:"/bulk-calling",label:"Bulk Calling",icon:Sheet}]],
  ["INTELLIGENCE", [{perm:"leads",to:"/leads",label:"Leads",icon:Flame},{perm:"analytics",to:"/analytics",label:"Analytics",icon:BarChart3},{adminOnly:true,to:"/knowledge-base",label:"Knowledge Base",icon:BookOpen,digidaraOnly:true},{perm:"knowledge_base",to:"/my-knowledge-base",label:"My Knowledge Base",icon:Building2},{perm:"playground",action:"use",to:"/playground",label:"Playground",icon:Bot}]],
];
// Below the divider, as in the product design: account-level pages.
const accountLinks = [
  {adminOnly:true,to:"/billing",label:"Billing & Usage",icon:CreditCard},
  {adminOnly:true,to:"/settings",label:"Settings",icon:Settings},
  {adminOnly:true,platformOnly:true,to:"/platform",label:"Platform admin",icon:Building2},
];

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const showDigidaraOnlyLinks = isKnowledgeBaseOwner();
  const platformAccess = usePlatformAccess();
  const agent = isAgent();
  const permissions = useMyPermissions().data?.permissions;
  const agentMay = (link: any) => (link.perm ? allows(permissions, link.perm, link.action || "view") : !link.adminOnly);
  const visible = (link: any) => (!link.digidaraOnly || showDigidaraOnlyLinks) && (!link.platformOnly || platformAccess.data?.allowed === true) && (!agent || agentMay(link));
  const renderLink = (link: any) => (
    <NavLink
      key={link.to}
      to={link.to}
      data-voice-tour={`nav-${link.to.slice(1)}`}
      onClick={onNavigate}
      className={({ isActive }) => `sidebar-link ${isActive ? "sidebar-link-active" : ""}`}
    >
      <link.icon size={18} />
      {link.label}
    </NavLink>
  );
  const bottom = accountLinks.filter(visible);
  return (
    <nav className="sidebar-navigation flex h-full flex-col">
      <div className="mb-8 px-2">
        <VoiceBrand onDark />
      </div>
      <div className="nav-groups">
        {groups.map(([name,links]:any) => [name, links.filter(visible)] as [string, any[]]).filter(([, shown]) => shown.length > 0).map(([name,links]) => <section key={name}><small>{name}</small>{links.map(renderLink)}</section>)}
        {bottom.length > 0 && <><div className="nav-divider" role="separator" /><section>{bottom.map(renderLink)}</section></>}
      </div>
      <div className="sidebar-account"><ProfileMenu /></div>
    </nav>
  );
}
