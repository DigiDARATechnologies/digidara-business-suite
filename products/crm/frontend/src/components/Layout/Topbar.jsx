import { IconBell, IconBug, IconCalendarStats, IconCamera, IconCheck, IconChecks, IconChevronRight, IconCreditCard, IconEye, IconEyeOff, IconFileDescription, IconHelpCircle, IconLifebuoy, IconLock, IconLogout, IconMail, IconMenu2, IconMoon, IconNotes, IconRefresh, IconSearch, IconSettings, IconShield, IconSun, IconUserCircle, IconX } from "@tabler/icons-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { PASSWORD_MIN_LENGTH, passwordPolicyError } from "../../utils/passwordPolicy.js";
import { Link, useLocation } from "react-router-dom";
import api from "../../api/client.js";
import { useAuth } from "../../context/AuthContext.jsx";
import { sentenceCase } from "../../utils/text.js";
import ProfileAvatar from "./ProfileAvatar.jsx";
import Toast from "../UI/Toast.jsx";
import Modal from "../UI/Modal.jsx";
import HoverExplanation from "../UI/HoverExplanation.jsx";
import { readProfileImage } from "../../utils/profileImage.js";
import { can } from "../../permissions.js";
import { nextPlanCode, planName } from "../../planAccess.js";
import { LegalPolicyModal } from "../legal/LegalPolicies.jsx";

const titles = {
  dashboard: ["Business Control Centre", "Admin workspace"],
  leads: ["Leads", "Capture, qualify and convert opportunities"],
  customers: ["Customers", "Manage active accounts and relationship value"],
  tasks: ["Tasks", "Track follow-ups, internal work and overdue actions"],
  calendar: ["Calendar", "Daily agenda, reminders and meeting schedule"],
  "ai-chat": ["AI chat", "Ask questions about your live CRM database"],
  campaigns: ["Lead Campaigns", "Run WhatsApp and email outreach for leads"],
  communication: ["Customer communication", "Send individual or bulk WhatsApp messages to customers"],
  "connected-products": ["Connected Products", "Connect Voice AI and Automation workspaces to your CRM"],
  "contact-support": ["Contact support", "Get help from the DigiDARA support team"],
  "help-center": ["Help center", "Guides for every CRM page and workflow"],
  "release-notes": ["Release notes", "The latest CRM improvements and fixes"],
  whatsapp: ["WhatsApp messages", "Read bot conversations and AI summaries by contact"],
  reports: ["Reports", "Conversion, demand, sources and team accountability"],
  employees: ["Employees", "Team access, departments and permissions"],
  settings: ["Settings", ""],
  "super-admin": ["DigiDARA Super Admin", "Tenants, subscriptions and platform access"],
};

export default function Topbar({ onMenuClick, navigationOpen = false }) {
  const { user, subscription, updateCurrentUser, logout } = useAuth();
  const maySearch = can(user, "dashboard", "view");
  const mayViewNotifications = can(user, "notifications", "view");
  const mayUpdateNotifications = can(user, "notifications", "update");
  const location = useLocation();
  const pathname = location.pathname;
  const key = pathname === "/communication/whatsapp" ? "whatsapp" : pathname.split("/")[1] || "dashboard";
  const [configuredTitle, configuredSubtitle] = titles[key] || titles.dashboard;
  const bugReportOpen = key === "contact-support" && new URLSearchParams(location.search).get("topic") === "bug";
  const title = bugReportOpen ? "Report a bug" : configuredTitle;
  const subtitle = bugReportOpen ? "Send a technical issue to DigiDARA support" : key === "dashboard"
    ? `${user.tenant?.name || "CRM"} · ${user.role_label || "Workspace"}`
    : configuredSubtitle;
  const [notifications, setNotifications] = useState([]);
  const [open, setOpen] = useState(false);
  const [notificationFilter, setNotificationFilter] = useState("all");
  const notifyRef = useRef(null);
  const accountRef = useRef(null);
  const profileInputRef = useRef(null);
  const [accountOpen, setAccountOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [legalPolicy, setLegalPolicy] = useState(null);
  const [profileOpen, setProfileOpen] = useState(false);
  const [profileUploading, setProfileUploading] = useState(false);
  const [profileToast, setProfileToast] = useState(null);
  const [passwordForm, setPasswordForm] = useState({ current_password: "", new_password: "", password_confirmation: "" });
  const [passwordSaving, setPasswordSaving] = useState(false);
  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showPasswordConfirmation, setShowPasswordConfirmation] = useState(false);
  const [search, setSearch] = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [theme, setTheme] = useState(() => {
    const saved = localStorage.getItem("crm_theme") || "light";
    document.documentElement.dataset.theme = saved;
    return saved;
  });
  const now = new Date();
  const today = now.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
  const todayDateTime = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  const unread = notifications.filter((item) => !item.is_read);
  const loadNotifications = useCallback(() => {
    if (!user || !mayViewNotifications) {
      setNotifications([]);
      return Promise.resolve();
    }
    return api.get("/notifications", { params: { limit: 30 } })
      .then(({ data }) => setNotifications(data))
      .catch(() => undefined);
  }, [user?.id, mayViewNotifications]);
  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("crm_theme", theme); }, [theme]);

  useEffect(() => {
    loadNotifications();
    const timer = setInterval(loadNotifications, 30000);
    window.addEventListener("crm:notifications-changed", loadNotifications);
    return () => {
      clearInterval(timer);
      window.removeEventListener("crm:notifications-changed", loadNotifications);
    };
  }, [key, loadNotifications]);

  useEffect(() => {
    if (!open) return;
    const closeOutside = (event) => { if (!notifyRef.current?.contains(event.target)) setOpen(false); };
    const closeEscape = (event) => { if (event.key === "Escape") setOpen(false); };
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("keydown", closeEscape);
    return () => { document.removeEventListener("pointerdown", closeOutside); document.removeEventListener("keydown", closeEscape); };
  }, [open]);

  useEffect(() => {
    if (!accountOpen) return undefined;
    const closeOutside = (event) => {
      if (!accountRef.current?.contains(event.target)) {
        setAccountOpen(false);
        setHelpOpen(false);
      }
    };
    const closeEscape = (event) => {
      if (event.key === "Escape") {
        setAccountOpen(false);
        setHelpOpen(false);
      }
    };
    document.addEventListener("pointerdown", closeOutside);
    document.addEventListener("keydown", closeEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOutside);
      document.removeEventListener("keydown", closeEscape);
    };
  }, [accountOpen]);

  useEffect(() => {
    setAccountOpen(false);
    setHelpOpen(false);
  }, [pathname, location.search]);

  useEffect(() => {
    const openProfile = () => setProfileOpen(true);
    window.addEventListener("crm:open-profile", openProfile);
    return () => window.removeEventListener("crm:open-profile", openProfile);
  }, []);

  useEffect(() => {
    const query = search.trim();
    if (!user || query.length < 2) {
      setSearchResults([]);
      setSearching(false);
      return;
    }
    setSearching(true);
    const timer = setTimeout(() => {
      api.get("/search", { params: { q: query } })
        .then(({ data }) => setSearchResults(data.items || []))
        .catch(() => setSearchResults([]))
        .finally(() => setSearching(false));
    }, 220);
    return () => clearTimeout(timer);
  }, [search, user]);

  const markAllRead = () => {
    if (!mayUpdateNotifications) return;
    api.post("/notifications/read-all")
      .then(() => setNotifications((items) => items.map((item) => ({ ...item, is_read: true }))))
      .catch(() => {});
  };

  const openNotification = (item) => {
    if (item.href) setOpen(false);
    if (!item.is_read && mayUpdateNotifications) {
      api.post(`/notifications/${item.id}/read`)
        .then(() => setNotifications((items) => items.map((row) => row.id === item.id ? { ...row, is_read: true } : row)))
        .catch(() => {});
    }
  };

  const markRead = (item) => {
    if (item.is_read || !mayUpdateNotifications) return;
    api.post(`/notifications/${item.id}/read`)
      .then(() => setNotifications((items) => items.map((row) => row.id === item.id ? { ...row, is_read: true } : row)))
      .catch(() => {});
  };

  const visibleNotifications = notificationFilter === "unread" ? unread : notifications;

  const uploadProfilePhoto = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setProfileUploading(true);
    try {
      const avatarUrl = await readProfileImage(file);
      const { data } = await api.put("/auth/profile-photo", { avatar_url: avatarUrl });
      updateCurrentUser(data);
      setProfileToast({ type: "success", message: "Profile photo updated." });
    } catch (error) {
      setProfileToast({ type: "error", message: error.response?.data?.message || error.message || "Profile photo could not be updated." });
    } finally {
      setProfileUploading(false);
    }
  };

  const removeProfilePhoto = async () => {
    setProfileUploading(true);
    try {
      const { data } = await api.put("/auth/profile-photo", { avatar_url: null });
      updateCurrentUser(data);
      setProfileToast({ type: "success", message: "Profile photo removed." });
    } catch (error) {
      setProfileToast({ type: "error", message: error.response?.data?.message || "Profile photo could not be removed." });
    } finally {
      setProfileUploading(false);
    }
  };

  const changePassword = async (event) => {
    event.preventDefault();
    const policyError = passwordPolicyError(passwordForm.new_password);
    if (policyError) {
      setProfileToast({ type: "error", message: policyError });
      return;
    }
    if (passwordForm.new_password !== passwordForm.password_confirmation) {
      setProfileToast({ type: "error", message: "New passwords do not match." });
      return;
    }
    setPasswordSaving(true);
    try {
      const { data } = await api.post("/auth/change-password", {
        current_password: passwordForm.current_password,
        new_password: passwordForm.new_password,
        new_password_confirmation: passwordForm.password_confirmation,
      });
      setPasswordForm({ current_password: "", new_password: "", password_confirmation: "" });
      setShowCurrentPassword(false);
      setShowNewPassword(false);
      setShowPasswordConfirmation(false);
      setProfileToast({ type: "success", message: data.message || "Password updated successfully." });
    } catch (error) {
      setProfileToast({ type: "error", message: error.response?.data?.message || "Password could not be updated." });
    } finally {
      setPasswordSaving(false);
    }
  };

  const closeProfile = () => {
    setProfileOpen(false);
    setPasswordForm({ current_password: "", new_password: "", password_confirmation: "" });
    setShowCurrentPassword(false);
    setShowNewPassword(false);
    setShowPasswordConfirmation(false);
  };

  return (
    <header className="topbar">
      <button className="icon-btn mobile-menu-button" type="button" onClick={onMenuClick} aria-label="Open CRM navigation" aria-expanded={navigationOpen} aria-controls="crm-navigation"><IconMenu2 size={20} /></button>
      <div className="page-title">
        <div className="title-with-explanation">
          <h1>{title}</h1>
          {subtitle && key !== "dashboard" && <HoverExplanation label={`About ${title}`}>{subtitle}</HoverExplanation>}
        </div>
        {subtitle && key === "dashboard" && <span>{subtitle}</span>}
      </div>
      <time className="topbar-date" dateTime={todayDateTime}><IconCalendarStats size={16} aria-hidden="true" />{today}</time>
      {maySearch && <div className="global-search">
        <div className="search">
          <IconSearch size={16} />
          <input
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setSearchOpen(true);
            }}
            onFocus={() => setSearchOpen(true)}
            onKeyDown={(event) => {
              if (event.key === "Escape") setSearchOpen(false);
            }}
            placeholder="Search CRM"
          />
        </div>
        {searchOpen && search.trim().length >= 2 && (
          <div className="search-results">
            <div className="search-results-head">
              <strong>Global search</strong>
              <span>{searching ? "Searching..." : `${searchResults.length} result${searchResults.length === 1 ? "" : "s"}`}</span>
            </div>
            {!searching && searchResults.map((item) => (
              <Link className="search-result" key={`${item.module}-${item.meta?.id}-${item.title}`} to={item.href} onClick={() => setSearchOpen(false)}>
                <span>{sentenceCase(item.module)}</span>
                <strong>{item.title}</strong>
                <small>{item.subtitle}</small>
              </Link>
            ))}
            {!searching && !searchResults.length && <div className="search-empty">No matching CRM records.</div>}
          </div>
        )}
      </div>}
      <button className="icon-btn theme-toggle" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} title={`Use ${theme === "dark" ? "light" : "dark"} theme`} aria-label="Toggle color theme">{theme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}</button>
      {mayViewNotifications && <div className="notify-wrap" ref={notifyRef}>
        <button className={`icon-btn notify ${unread.length ? "has-unread" : ""}`} onClick={() => { if (!open) loadNotifications(); setOpen((value) => !value); }} aria-label={`${unread.length} unread notifications`} aria-expanded={open} aria-haspopup="dialog">
          <IconBell size={18} />
          {unread.length > 0 && <span>{unread.length > 99 ? "99+" : unread.length}</span>}
        </button>
        {open && <div className="notify-menu" role="dialog" aria-label="Notifications">
          <div className="notify-menu-head">
            <div><strong>Notifications</strong><span>{unread.length} unread</span></div>
            <div>{mayUpdateNotifications && unread.length > 0 && <button onClick={markAllRead}><IconChecks size={15} />Mark all read</button>}<button className="notify-close" onClick={() => setOpen(false)} aria-label="Close notifications"><IconX size={16} /></button></div>
          </div>
          <div className="notify-filters"><button className={notificationFilter === "all" ? "active" : ""} onClick={() => setNotificationFilter("all")}>All <span>{notifications.length}</span></button><button className={notificationFilter === "unread" ? "active" : ""} onClick={() => setNotificationFilter("unread")}>Unread <span>{unread.length}</span></button></div>
          <div className="notify-list">
            {visibleNotifications.map((item) => <div className={`notify-item-row ${item.is_read ? "" : "unread"}`} key={item.id}>
              {item.href ? <Link className="notify-item" to={item.href} onClick={() => openNotification(item)}><NotificationContent item={item} /></Link> : <button className="notify-item" onClick={() => openNotification(item)}><NotificationContent item={item} /></button>}
              {mayUpdateNotifications && !item.is_read && <button className="notify-read" title="Mark as read" aria-label={`Mark ${item.title} as read`} onClick={() => markRead(item)}><IconCheck size={15} /></button>}
            </div>)}
            {!visibleNotifications.length && <div className="notify-empty"><IconBell size={22} /><strong>{notificationFilter === "unread" ? "You’re all caught up." : "No notifications yet."}</strong><span>{notificationFilter === "unread" ? "New task and workflow alerts will appear here." : "Alerts will appear here when CRM activity needs your attention."}</span></div>}
          </div>
        </div>}
      </div>}
      <div className="account-menu-wrap" ref={accountRef}>
        <button className="topbar-profile-photo" type="button" onClick={() => setAccountOpen((value) => !value)} title="Open account menu" aria-label="Open account menu" aria-expanded={accountOpen} aria-haspopup="menu"><ProfileAvatar user={user} /></button>
        {accountOpen && <div className="account-menu" role="menu" aria-label="Account menu">
          <div className="account-menu-user">
            <ProfileAvatar user={user} className="account-menu-avatar" />
            <div><strong>{user.name}</strong><span>{subscription ? `${planName(subscription.plan_code)} ${subscription.status === "trialing" ? "trial" : "plan"}` : user.role_label || "CRM user"}</span><small>{user.email || user.login_id}</small></div>
          </div>
          <div className="account-menu-section">
            {user.role === "admin" && !user.is_super_admin && can(user, "settings") && <Link to={`/settings?tab=billing${nextPlanCode(subscription) ? `&upgrade_plan=${nextPlanCode(subscription)}` : ""}`} role="menuitem"><IconCreditCard size={19} /><span>Manage Plan</span></Link>}
            <button type="button" role="menuitem" onClick={() => { setAccountOpen(false); setProfileOpen(true); }}><IconUserCircle size={19} /><span>Profile</span></button>
            {can(user, "settings") && <Link to="/settings" role="menuitem"><IconSettings size={19} /><span>Settings</span></Link>}
          </div>
          <div className="account-menu-section account-help-wrap">
            <button className={helpOpen ? "active" : ""} type="button" role="menuitem" onClick={() => setHelpOpen((value) => !value)} aria-expanded={helpOpen}><IconHelpCircle size={19} /><span>Help</span><IconChevronRight className="account-menu-chevron" size={17} /></button>
            {helpOpen && <div className="account-help-menu" role="menu" aria-label="Help menu">
              <Link to="/help-center" role="menuitem"><IconLifebuoy size={18} /><span>Help Center</span></Link>
              <button type="button" role="menuitem" onClick={() => { setAccountOpen(false); setHelpOpen(false); window.dispatchEvent(new CustomEvent("crm:restart-tour")); }}><IconRefresh size={18} /><span>Restart tour</span></button>
              <Link to="/release-notes" role="menuitem"><IconNotes size={18} /><span>Release Notes</span></Link>
              <div className="account-menu-divider" />
              <Link to="/contact-support" role="menuitem"><IconMail size={18} /><span>Contact Support</span></Link>
              <button type="button" role="menuitem" onClick={() => { setAccountOpen(false); setHelpOpen(false); setLegalPolicy("terms"); }}><IconFileDescription size={18} /><span>Terms of Service</span></button>
              <button type="button" role="menuitem" onClick={() => { setAccountOpen(false); setHelpOpen(false); setLegalPolicy("privacy"); }}><IconShield size={18} /><span>Privacy Policy</span></button>
              <div className="account-menu-divider" />
              <Link to="/contact-support?topic=bug" role="menuitem"><IconBug size={18} /><span>Report a Bug</span></Link>
            </div>}
          </div>
          <div className="account-menu-section">
            <button className="account-menu-logout" type="button" role="menuitem" onClick={logout}><IconLogout size={19} /><span>Log Out</span></button>
          </div>
        </div>}
      </div>
      <input ref={profileInputRef} className="visually-hidden" type="file" accept="image/png,image/jpeg,image/webp" onChange={uploadProfilePhoto} />
      <Modal open={profileOpen} title="My profile" onClose={closeProfile}>
        <div className="profile-dialog">
          <section className="profile-dialog-hero">
            <ProfileAvatar user={user} className="profile-dialog-avatar" />
            <div><h3>{user.name}</h3><p>{user.role_label || "CRM user"} · {user.tenant?.name || "CRM workspace"}</p><div className="profile-photo-actions"><button className="btn ghost" type="button" disabled={profileUploading} onClick={() => profileInputRef.current?.click()}><IconCamera size={16} />{profileUploading ? "Updating..." : "Change profile photo"}</button>{user.avatar_url && <button className="btn ghost profile-photo-remove" type="button" disabled={profileUploading} onClick={removeProfilePhoto}>Remove photo</button>}</div><small className="profile-photo-help">PNG, JPG or WebP. Large photos are resized automatically.</small></div>
          </section>
          <dl className="profile-detail-grid">
            <div><dt>Full name</dt><dd>{user.name || "—"}</dd></div>
            <div><dt>Login ID</dt><dd>{user.login_id || "—"}</dd></div>
            <div><dt>Email address</dt><dd>{user.email || "—"}</dd></div>
            <div><dt>Phone number</dt><dd>{user.phone || "—"}</dd></div>
            <div><dt>Role</dt><dd>{user.role_label || user.role || "—"}</dd></div>
            <div><dt>Department</dt><dd>{user.department || "—"}</dd></div>
            <div><dt>Branch</dt><dd>{user.branch || "—"}</dd></div>
            <div><dt>Last login</dt><dd>{user.last_login ? new Date(user.last_login).toLocaleString("en-IN") : "First session"}</dd></div>
          </dl>
          <form className="profile-password-form" onSubmit={changePassword}>
            <div className="profile-password-heading"><IconLock size={19} /><div><h3>Reset password</h3><p>Use your current password to securely create a new one.</p></div></div>
            <PasswordField label="Current password" value={passwordForm.current_password} visible={showCurrentPassword} onToggle={() => setShowCurrentPassword((value) => !value)} onChange={(value) => setPasswordForm((current) => ({ ...current, current_password: value }))} autoComplete="current-password" />
            <PasswordField label="New password" value={passwordForm.new_password} visible={showNewPassword} onToggle={() => setShowNewPassword((value) => !value)} onChange={(value) => setPasswordForm((current) => ({ ...current, new_password: value }))} autoComplete="new-password" />
            <PasswordField label="Confirm new password" value={passwordForm.password_confirmation} visible={showPasswordConfirmation} onToggle={() => setShowPasswordConfirmation((value) => !value)} onChange={(value) => setPasswordForm((current) => ({ ...current, password_confirmation: value }))} autoComplete="new-password" />
            <button className="btn primary profile-password-submit" disabled={passwordSaving || passwordForm.new_password.length < PASSWORD_MIN_LENGTH} type="submit">{passwordSaving ? "Updating password..." : "Update password"}</button>
          </form>
        </div>
      </Modal>
      <LegalPolicyModal open={Boolean(legalPolicy)} activePolicy={legalPolicy || "terms"} onPolicyChange={setLegalPolicy} onClose={() => setLegalPolicy(null)} />
      <Toast toast={profileToast} />
    </header>
  );
}

function PasswordField({ label, value, visible, onToggle, onChange, autoComplete }) {
  return <label className="profile-password-field"><span>{label}</span><div><input type={visible ? "text" : "password"} minLength={8} maxLength={128} autoComplete={autoComplete} value={value} onChange={(event) => onChange(event.target.value)} required /><button type="button" onClick={onToggle} aria-label={`${visible ? "Hide" : "Show"} ${label.toLowerCase()}`}>{visible ? <IconEyeOff size={18} /> : <IconEye size={18} />}</button></div></label>;
}

function NotificationContent({ item }) {
  return <><div className="notify-item-title"><span className="notify-dot" /><strong>{item.title}</strong><time>{relativeTime(item.created_at)}</time></div><span>{item.body || "CRM activity update"}</span></>;
}

function relativeTime(value) {
  if (!value) return "";
  const seconds = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 1000));
  if (seconds < 60) return "Now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h`;
  const days = Math.floor(hours / 24);
  return days < 7 ? `${days}d` : new Date(value).toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
}
