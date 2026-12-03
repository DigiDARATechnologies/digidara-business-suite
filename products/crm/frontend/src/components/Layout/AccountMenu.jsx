import {
  IconBug,
  IconChevronRight,
  IconCreditCard,
  IconFileDescription,
  IconHelpCircle,
  IconLifebuoy,
  IconLogout,
  IconMail,
  IconNotes,
  IconRefresh,
  IconSettings,
  IconShield,
  IconUserCircle,
} from "@tabler/icons-react";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext.jsx";
import { can, roleLabel } from "../../permissions.js";
import { nextPlanCode, planName } from "../../planAccess.js";
import { LegalPolicyModal } from "../legal/LegalPolicies.jsx";
import ProfileAvatar from "./ProfileAvatar.jsx";

export default function AccountMenu() {
  const { user, subscription, logout } = useAuth();
  const location = useLocation();
  const menuRef = useRef(null);
  const [open, setOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [legalPolicy, setLegalPolicy] = useState(null);
  const upgradePlan = nextPlanCode(subscription);

  useEffect(() => {
    if (!open) return undefined;
    const closeOutside = (event) => {
      if (!menuRef.current?.contains(event.target)) {
        setOpen(false);
        setHelpOpen(false);
      }
    };
    const closeEscape = (event) => {
      if (event.key === "Escape") {
        setOpen(false);
        setHelpOpen(false);
      }
    };
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("keydown", closeEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("keydown", closeEscape);
    };
  }, [open]);

  useEffect(() => {
    setOpen(false);
    setHelpOpen(false);
  }, [location.pathname, location.search]);

  const openProfile = () => {
    setOpen(false);
    window.dispatchEvent(new CustomEvent("crm:open-profile"));
  };

  const openLegalPolicy = (policy) => {
    setOpen(false);
    setHelpOpen(false);
    setLegalPolicy(policy);
  };

  return <><div className="sidebar-account-wrap" ref={menuRef}>
    {open && <div className="account-menu sidebar-account-menu" role="menu" aria-label="Account menu">
      <div className="account-menu-user">
        <ProfileAvatar user={user} className="account-menu-avatar" />
        <div><strong>{user.name}</strong><span>{subscription ? `${planName(subscription.plan_code)} ${subscription.status === "trialing" ? "trial" : "plan"}` : user.role_label || "CRM user"}</span><small>{user.email || user.login_id}</small></div>
      </div>
      <div className="account-menu-section">
        {user.role === "admin" && !user.is_super_admin && can(user, "settings") && <Link to={`/settings?tab=billing${upgradePlan ? `&upgrade_plan=${upgradePlan}` : ""}`} role="menuitem"><IconCreditCard size={19} /><span>Manage Plan</span></Link>}
        <button type="button" role="menuitem" onClick={openProfile}><IconUserCircle size={19} /><span>Profile</span></button>
        {can(user, "settings") && <Link to="/settings" role="menuitem"><IconSettings size={19} /><span>Settings</span></Link>}
      </div>
      <div className="account-menu-section account-help-wrap">
        <button className={helpOpen ? "active" : ""} type="button" role="menuitem" onClick={() => setHelpOpen((value) => !value)} aria-expanded={helpOpen}><IconHelpCircle size={19} /><span>Help</span><IconChevronRight className="account-menu-chevron" size={17} /></button>
        {helpOpen && <div className="account-help-menu" role="menu" aria-label="Help menu">
          <Link to="/help-center" role="menuitem"><IconLifebuoy size={18} /><span>Help Center</span></Link>
          <button type="button" role="menuitem" onClick={() => { setOpen(false); setHelpOpen(false); window.dispatchEvent(new CustomEvent("crm:restart-tour")); }}><IconRefresh size={18} /><span>Restart tour</span></button>
          <Link to="/release-notes" role="menuitem"><IconNotes size={18} /><span>Release Notes</span></Link>
          <div className="account-menu-divider" />
          <Link to="/contact-support" role="menuitem"><IconMail size={18} /><span>Contact Support</span></Link>
          <button type="button" role="menuitem" onClick={() => openLegalPolicy("terms")}><IconFileDescription size={18} /><span>Terms of Service</span></button>
          <button type="button" role="menuitem" onClick={() => openLegalPolicy("privacy")}><IconShield size={18} /><span>Privacy Policy</span></button>
          <div className="account-menu-divider" />
          <Link to="/contact-support?topic=bug" role="menuitem"><IconBug size={18} /><span>Report a Bug</span></Link>
        </div>}
      </div>
      <div className="account-menu-section">
        <button className="account-menu-logout" type="button" role="menuitem" onClick={logout}><IconLogout size={19} /><span>Log Out</span></button>
      </div>
    </div>}
    <button className="sidebar-account-trigger" type="button" onClick={() => setOpen((value) => !value)} aria-label="Open account menu" aria-expanded={open} aria-haspopup="menu">
      <ProfileAvatar user={user} className="sidebar-profile-avatar" />
      <span className="sidebar-account-copy"><strong>{user.name}</strong><small>{user.role_label || roleLabel(user.permission_role || user.role)} · {user.tenant?.name || "Workspace"}</small></span>
      <IconChevronRight className="sidebar-account-trigger-chevron" size={18} />
    </button>
  </div><LegalPolicyModal open={Boolean(legalPolicy)} activePolicy={legalPolicy || "terms"} onPolicyChange={setLegalPolicy} onClose={() => setLegalPolicy(null)} /></>;
}
