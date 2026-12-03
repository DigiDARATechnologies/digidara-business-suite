import { useCallback, useEffect, useMemo, useState } from "react";
import { IconBuilding, IconCalendarPlus, IconChartBar, IconLock, IconRecycle, IconRestore, IconSearch, IconSettings, IconShieldCheck, IconTable, IconTrash, IconUsers } from "@tabler/icons-react";
import SuperAdminLock from "../components/superAdmin/SuperAdminLock.jsx";
import SuperAdminDashboard from "../components/superAdmin/SuperAdminDashboard.jsx";
import TenantDetailsTab from "../components/superAdmin/TenantDetailsTab.jsx";
import { adminApi, clearUnlock, isLockedError, unlockExpiresAt } from "../utils/superAdminSession.js";
import Badge from "../components/UI/Badge.jsx";
import Button from "../components/UI/Button.jsx";
import Card from "../components/UI/Card.jsx";
import Toast from "../components/UI/Toast.jsx";
import HoverExplanation from "../components/UI/HoverExplanation.jsx";

const PLAN_NAMES = { starter: "Starter", growth: "Growth", pro: "Pro", business: "Business", premium: "Legacy Premium" };
const STATUS_TONES = { active: "teal", trialing: "amber", exempt: "teal", expired: "red", cancelled: "red", halted: "red", past_due: "amber" };

function localDateTime(value) {
  if (!value) return "";
  const date = new Date(`${value}${/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? "" : "Z"}`);
  if (Number.isNaN(date.getTime())) return "";
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 16);
}

function apiDateTime(value) {
  return value ? new Date(value).toISOString() : null;
}

function draftFor(tenant) {
  return {
    plan_code: ["starter", "growth", "pro", "business"].includes(tenant.plan_code) ? tenant.plan_code : "starter",
    subscription_status: tenant.billing_exempt ? "active" : (tenant.stored_subscription_status || "active"),
    current_period_end: localDateTime(tenant.current_period_end),
    billing_exempt: Boolean(tenant.billing_exempt),
    billing_exemption_reason: tenant.billing_exemption_reason || "Granted by DigiDARA Super Admin",
  };
}

const TABS = [
  ["dashboard", "Dashboard", IconChartBar],
  ["tenants", "Tenant Details", IconTable],
  ["manage", "Manage tenants", IconSettings],
];

export default function SuperAdmin() {
  const [session, setSession] = useState(null);
  const [notice, setNotice] = useState("");
  const [tab, setTab] = useState("dashboard");
  const [openTenantId, setOpenTenantId] = useState(null);
  const [expiresAt, setExpiresAt] = useState(unlockExpiresAt());
  const [now, setNow] = useState(Date.now());

  const checkSession = useCallback(async () => {
    try {
      const { data } = await adminApi.get("/super-admin/session");
      if (!data.unlocked) clearUnlock();
      setExpiresAt(data.unlocked ? unlockExpiresAt() : 0);
      setSession(data);
    } catch {
      setSession({ configured: false, unlocked: false, unlock_minutes: 30, error: true });
    }
  }, []);

  useEffect(() => { checkSession(); }, [checkSession]);

  const lockNow = useCallback((message = "") => {
    clearUnlock();
    setExpiresAt(0);
    setNotice(message);
    setSession((current) => (current ? { ...current, unlocked: false } : current));
  }, []);

  // True when the server says the console is locked (expired or revoked).
  const handleLocked = useCallback((error) => {
    if (!isLockedError(error)) return false;
    lockNow("Your Super Admin session ended. Log in again to continue.");
    return true;
  }, [lockNow]);

  useEffect(() => {
    if (!expiresAt) return undefined;
    setNow(Date.now());
    const timer = setInterval(() => {
      setNow(Date.now());
      if (Date.now() >= expiresAt) lockNow("Locked automatically after the time limit. Log in again to continue.");
    }, 1000);
    return () => clearInterval(timer);
  }, [expiresAt, lockNow]);

  const lockClicked = async () => {
    try { await adminApi.post("/super-admin/lock"); } catch { /* lock locally regardless */ }
    lockNow("Super Admin locked.");
  };

  const openTenant = useCallback((id) => { setOpenTenantId(id); setTab("tenants"); }, []);
  const clearOpenTenant = useCallback(() => setOpenTenantId(null), []);

  if (!session) return <div className="page super-admin-page"><div className="boot">Checking Super Admin access...</div></div>;
  if (session.error) return <div className="page super-admin-page"><div className="empty">Super Admin access could not be checked. Refresh the page.</div></div>;
  if (!session.unlocked) {
    return <div className="page super-admin-page">
      <SuperAdminLock configured={session.configured} minutes={session.unlock_minutes} notice={notice}
        onUnlocked={() => { setNotice(""); setNow(Date.now()); setExpiresAt(unlockExpiresAt()); setSession({ ...session, unlocked: true }); }} />
    </div>;
  }

  const remaining = Math.max(1, Math.min(session.unlock_minutes || 30, Math.ceil((expiresAt - now) / 60000)));
  return <div className="page super-admin-page">
    <section className="super-admin-hero">
      <div><span>DIGIDARA INTERNAL</span><div className="title-with-explanation"><h2>Super Admin</h2><HoverExplanation label="About Super Admin">Every workspace, owner, plan and payment. Visible only after the separate Super Admin login.</HoverExplanation></div></div>
      <div className="super-admin-hero-actions">
        <Badge tone="teal"><IconShieldCheck size={16} /> Unlocked: {remaining} min left</Badge>
        <button type="button" className="super-admin-lock-btn" onClick={lockClicked}><IconLock size={16} /> Lock</button>
      </div>
    </section>
    <div className="super-admin-tabs" role="tablist" aria-label="Super Admin sections">
      {TABS.map(([key, label, Icon]) => <button key={key} type="button" role="tab" aria-selected={tab === key} className={tab === key ? "active" : ""} onClick={() => setTab(key)}><Icon size={17} /> {label}</button>)}
    </div>
    {tab === "dashboard" && <SuperAdminDashboard onLocked={handleLocked} onOpenTenant={openTenant} />}
    {tab === "tenants" && <TenantDetailsTab onLocked={handleLocked} openTenantId={openTenantId} onOpened={clearOpenTenant} />}
    {tab === "manage" && <TenantManager onLocked={handleLocked} />}
  </div>;
}

/** The original tenant access console: plan, expiry, exemption, suspend, recycle, delete. */
function TenantManager({ onLocked }) {
  const [tenants, setTenants] = useState([]);
  const [deletedTenants, setDeletedTenants] = useState([]);
  const [plans, setPlans] = useState([]);
  const [view, setView] = useState("active");
  const [selectedId, setSelectedId] = useState(null);
  const [draft, setDraft] = useState(null);
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState("");
  const [toast, setToast] = useState(null);

  const load = async (mode = view, keepId = selectedId) => {
    try {
      const { data } = await adminApi.get("/super-admin/tenants");
      const activeRows = data.tenants || [];
      const deletedRows = data.deleted_tenants || [];
      setTenants(activeRows);
      setDeletedTenants(deletedRows);
      setPlans(data.plans || []);
      const rows = mode === "recycle" ? deletedRows : activeRows;
      const selected = rows.find((tenant) => tenant.id === keepId) || rows[0] || null;
      setSelectedId(selected?.id || null);
      setDraft(selected ? draftFor(selected) : null);
    } catch (error) {
      if (onLocked(error)) return;
      setToast({ type: "error", message: error.response?.data?.message || "Could not load tenants." });
    }
  };

  useEffect(() => { load("active", null); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const visibleTenants = view === "recycle" ? deletedTenants : tenants;
  const selected = visibleTenants.find((tenant) => tenant.id === selectedId) || null;
  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase();
    if (!needle) return visibleTenants;
    return visibleTenants.filter((tenant) => [tenant.name, tenant.slug, tenant.plan_code, tenant.subscription_status, ...tenant.emails.map((user) => user.email)]
      .some((value) => String(value || "").toLowerCase().includes(needle)));
  }, [search, visibleTenants]);

  const chooseTenant = (tenant) => {
    setSelectedId(tenant.id);
    setDraft(draftFor(tenant));
  };

  const changeView = (mode) => {
    setView(mode);
    setSearch("");
    const rows = mode === "recycle" ? deletedTenants : tenants;
    const first = rows[0] || null;
    setSelectedId(first?.id || null);
    setDraft(first ? draftFor(first) : null);
  };

  const update = async (payload, operation = "save") => {
    if (!selected) return;
    setBusy(operation);
    try {
      const { data } = await adminApi.patch(`/super-admin/tenants/${selected.id}`, payload);
      setTenants((rows) => rows.map((tenant) => tenant.id === data.tenant.id ? data.tenant : tenant));
      setDraft(draftFor(data.tenant));
      setToast({ type: "success", message: data.message });
    } catch (error) {
      if (onLocked(error)) return;
      setToast({ type: "error", message: error.response?.data?.message || "Tenant access could not be updated." });
    } finally {
      setBusy("");
    }
  };

  const save = (event) => {
    event.preventDefault();
    update({
      plan_code: draft.plan_code,
      subscription_status: draft.subscription_status,
      current_period_end: apiDateTime(draft.current_period_end),
      billing_exempt: draft.billing_exempt,
      billing_exemption_reason: draft.billing_exemption_reason,
    });
  };

  const extend = (days) => {
    const currentEnd = selected.current_period_end ? new Date(`${selected.current_period_end}Z`) : new Date();
    const start = currentEnd > new Date() ? currentEnd : new Date();
    start.setUTCDate(start.getUTCDate() + days);
    update({ subscription_status: "active", current_period_end: start.toISOString() }, `extend-${days}`);
  };

  const expire = () => update({ subscription_status: "expired", current_period_end: new Date().toISOString(), billing_exempt: false }, "expire");
  const toggleTenant = () => update({ tenant_status: selected.tenant_status === "active" ? "suspended" : "active" }, "tenant-status");

  const recycleTenant = async () => {
    if (!selected || !window.confirm(`Move ${selected.name} to the Recycle Bin? Every user in this workspace will immediately lose CRM access.`)) return;
    setBusy("recycle");
    try {
      const { data } = await adminApi.delete(`/super-admin/tenants/${selected.id}`);
      setToast({ type: "success", message: data.message });
      await load("active", null);
    } catch (error) {
      if (onLocked(error)) return;
      setToast({ type: "error", message: error.response?.data?.message || "Tenant could not be moved to the Recycle Bin." });
    } finally {
      setBusy("");
    }
  };

  const restoreTenant = async () => {
    if (!selected) return;
    setBusy("restore");
    try {
      const { data } = await adminApi.post(`/super-admin/tenants/${selected.id}/restore`);
      setToast({ type: "success", message: data.message });
      await load("recycle", null);
    } catch (error) {
      if (onLocked(error)) return;
      setToast({ type: "error", message: error.response?.data?.message || "Tenant could not be restored." });
    } finally {
      setBusy("");
    }
  };

  const permanentlyDeleteTenant = async () => {
    if (!selected) return;
    const confirmation = window.prompt(`This permanently deletes ${selected.name}, all users and all CRM data. This cannot be undone. Type ${selected.slug} to continue.`);
    if (confirmation === null) return;
    setBusy("permanent-delete");
    try {
      const { data } = await adminApi.delete(`/super-admin/tenants/${selected.id}/permanent`, { data: { confirm_slug: confirmation.trim() } });
      setToast({ type: "success", message: data.message });
      await load("recycle", null);
    } catch (error) {
      if (onLocked(error)) return;
      setToast({ type: "error", message: error.response?.data?.message || "Tenant could not be permanently deleted." });
    } finally {
      setBusy("");
    }
  };

  const totalEmails = [...tenants, ...deletedTenants].reduce((total, tenant) => total + tenant.emails.length, 0);
  const activeTenants = tenants.filter((tenant) => tenant.tenant_status === "active").length;
  const trials = tenants.filter((tenant) => tenant.subscription_status === "trialing").length;

  return <div className="super-admin-manage">
    <div className="super-admin-summary">
      <Card><IconBuilding /><span>Current tenants</span><strong>{tenants.length}</strong></Card>
      <Card><IconShieldCheck /><span>Active tenants</span><strong>{activeTenants}</strong></Card>
      <Card><IconCalendarPlus /><span>Trials</span><strong>{trials}</strong></Card>
      <Card><IconRecycle /><span>Recycle bin</span><strong>{deletedTenants.length}</strong></Card>
      <Card><IconUsers /><span>Registered emails</span><strong>{totalEmails}</strong></Card>
    </div>

    <div className="super-admin-layout">
      <Card className="tenant-directory">
        <div className="tenant-directory-head">
          <div><h2>{view === "recycle" ? "Recycle Bin" : "Tenants and emails"}</h2><span>{filtered.length} workspace{filtered.length === 1 ? "" : "s"}</span></div>
          <div className="tenant-directory-tabs">
            <button type="button" className={view === "active" ? "active" : ""} onClick={() => changeView("active")}><IconBuilding size={16} /> Tenants</button>
            <button type="button" className={view === "recycle" ? "active" : ""} onClick={() => changeView("recycle")}><IconRecycle size={16} /> Recycle Bin <span>{deletedTenants.length}</span></button>
          </div>
          <label><IconSearch size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search company or email" /></label>
        </div>
        <div className="tenant-list">
          {filtered.map((tenant) => <button type="button" className={tenant.id === selectedId ? "active" : ""} onClick={() => chooseTenant(tenant)} key={tenant.id}>
            <div><strong>{tenant.name}</strong><span>{tenant.slug}</span></div>
            <div className="tenant-list-meta"><Badge tone={tenant.tenant_status === "active" ? "teal" : "red"}>{tenant.tenant_status}</Badge><span>{PLAN_NAMES[tenant.plan_code] || tenant.plan_code}</span><span>{tenant.emails.length} email{tenant.emails.length === 1 ? "" : "s"}</span></div>
          </button>)}
          {!filtered.length && <div className="empty">{view === "recycle" ? "The Recycle Bin is empty." : "No tenant or email matches your search."}</div>}
        </div>
      </Card>

      {selected && view === "recycle" ? <div className="tenant-admin-detail">
        <Card className="tenant-recycle-detail">
          <div className="tenant-admin-title"><div><span>Deleted workspace #{selected.id}</span><h2>{selected.name}</h2><p>{selected.slug}</p></div><Badge tone="red">In Recycle Bin</Badge></div>
          <div className="tenant-delete-warning">
            <IconTrash size={24} />
            <div><strong>CRM access is blocked</strong><span>All tenant data is preserved until you restore the workspace or permanently delete it.</span><small>Moved here {selected.deleted_at ? new Date(`${selected.deleted_at}Z`).toLocaleString("en-IN") : "recently"}</small></div>
          </div>
          <div className="tenant-recycle-actions">
            <Button type="button" disabled={Boolean(busy)} onClick={restoreTenant}><IconRestore size={17} /> {busy === "restore" ? "Restoring..." : "Restore tenant"}</Button>
            <button type="button" className="danger-btn" disabled={Boolean(busy)} onClick={permanentlyDeleteTenant}><IconTrash size={17} /> {busy === "permanent-delete" ? "Deleting..." : "Delete permanently"}</button>
          </div>
        </Card>
        <Card>
          <div className="tenant-detail-section"><div><h2>Preserved accounts</h2><span>{selected.emails.length} account{selected.emails.length === 1 ? "" : "s"}</span></div></div>
          <div className="tenant-email-table">
            {selected.emails.map((account) => <div key={account.id}><div><strong>{account.name}</strong><span>{account.email}</span></div><span>{account.role}</span><Badge tone="red">Blocked</Badge><span>{account.email_verified ? "Verified" : "Unverified"}</span></div>)}
          </div>
        </Card>
      </div> : selected && draft && <div className="tenant-admin-detail">
        <Card>
          <div className="tenant-admin-title"><div><span>Workspace #{selected.id}</span><h2>{selected.name}</h2><p>{selected.slug}</p></div><div><Badge tone={selected.tenant_status === "active" ? "teal" : "red"}>{selected.tenant_status}</Badge><Badge tone={STATUS_TONES[selected.subscription_status] || "amber"}>{selected.subscription_status}</Badge></div></div>
          <form className="tenant-plan-form" onSubmit={save}>
            <label><span>CRM plan</span><select value={draft.plan_code} disabled={draft.billing_exempt} onChange={(event) => setDraft({ ...draft, plan_code: event.target.value })}>{plans.map((plan) => <option value={plan.code} key={plan.code}>{plan.name}</option>)}</select></label>
            <label><span>Access status</span><select value={draft.subscription_status} disabled={draft.billing_exempt} onChange={(event) => setDraft({ ...draft, subscription_status: event.target.value })}><option value="trialing">Trial</option><option value="active">Active</option><option value="past_due">Payment due</option><option value="expired">Expired</option><option value="cancelled">Cancelled</option><option value="halted">Payment failed</option><option value="suspended">Suspended</option></select></label>
            <label><span>Expiration</span><input type="datetime-local" value={draft.current_period_end} disabled={draft.billing_exempt} onChange={(event) => setDraft({ ...draft, current_period_end: event.target.value })} /></label>
            <label className="tenant-exemption"><input type="checkbox" checked={draft.billing_exempt} onChange={(event) => setDraft({ ...draft, billing_exempt: event.target.checked })} /><span><strong>Internal-company exemption</strong><small>Grants full Business access without expiration.</small></span></label>
            {draft.billing_exempt && <label className="wide"><span>Exemption reason</span><input value={draft.billing_exemption_reason} onChange={(event) => setDraft({ ...draft, billing_exemption_reason: event.target.value })} /></label>}
            <div className="tenant-plan-actions wide"><Button disabled={Boolean(busy)}>{busy === "save" ? "Saving..." : "Save plan & access"}</Button><Button type="button" variant="secondary" disabled={Boolean(busy) || selected.billing_exempt} onClick={() => extend(3)}>Extend 3 days</Button><Button type="button" variant="secondary" disabled={Boolean(busy) || selected.billing_exempt} onClick={() => extend(30)}>Extend 30 days</Button><button type="button" className="danger-btn" disabled={Boolean(busy) || selected.billing_exempt} onClick={expire}>Expire now</button></div>
          </form>
          <div className="tenant-suspension"><div><strong>Workspace login access</strong><span>Suspending immediately prevents every account in this tenant from signing in.</span></div><Button variant="secondary" type="button" disabled={Boolean(busy)} onClick={toggleTenant}>{selected.tenant_status === "active" ? "Suspend tenant" : "Reactivate tenant"}</Button></div>
          <div className="tenant-delete-zone"><div><strong>Move tenant to Recycle Bin</strong><span>CRM access will stop immediately. All data remains available for restoration until permanently deleted.</span></div><button type="button" className="danger-btn" disabled={Boolean(busy)} onClick={recycleTenant}><IconTrash size={17} /> {busy === "recycle" ? "Moving..." : "Delete tenant"}</button></div>
        </Card>

        <div className="tenant-admin-metrics">
          <Card><span>Users</span><strong>{selected.usage.users}{selected.limits.users == null ? "" : ` / ${selected.limits.users}`}</strong><small>1 Admin + 1 Employee</small></Card>
          <Card><span>Workflows</span><strong>{selected.usage.workflows}{selected.limits.workflows == null ? "" : ` / ${selected.limits.workflows}`}</strong></Card>
          <Card><span>Lead sources</span><strong>{selected.usage.sources}{selected.limits.sources == null ? "" : ` / ${selected.limits.sources}`}</strong></Card>
          <Card><span>Provider charges</span><strong>₹{((selected.provider_usage.total_charge_paise || 0) / 100).toLocaleString("en-IN")}</strong><small>{selected.provider_usage.period}</small></Card>
        </div>

        <Card>
          <div className="tenant-detail-section"><div><h2>Registered emails</h2><span>{selected.emails.length} account{selected.emails.length === 1 ? "" : "s"}</span></div></div>
          <div className="tenant-email-table">
            {selected.emails.map((account) => <div key={account.id}><div><strong>{account.name}</strong><span>{account.email}</span></div><span>{account.role}</span><Badge tone={account.is_active ? "teal" : "red"}>{account.is_active ? "Active" : "Inactive"}</Badge><span>{account.email_verified ? "Verified" : "Unverified"}</span></div>)}
            {!selected.emails.length && <div className="empty">No registered emails.</div>}
          </div>
        </Card>

        <div className="tenant-usage-grid">
          <Card><h3>Provider usage · {selected.provider_usage.period}</h3>{Object.entries(selected.provider_usage.services).map(([service, value]) => <div key={service}><span>{service.replaceAll("_", " ")}</span><strong>{value.units}</strong><small>₹{(value.charge_paise / 100).toLocaleString("en-IN")}</small></div>)}</Card>
          <Card><h3>Payment / subscription record</h3>{selected.payment_page_purchase ? <><div><span>Status</span><strong>{selected.payment_page_purchase.status}</strong></div><div><span>Plan</span><strong>{PLAN_NAMES[selected.payment_page_purchase.plan_code] || selected.payment_page_purchase.plan_code}</strong></div><div><span>Payment ID</span><strong>{selected.payment_page_purchase.razorpay_payment_id}</strong></div><div><span>Paid email</span><strong>{selected.payment_page_purchase.email}</strong></div><div><span>Amount</span><strong>₹{((selected.payment_page_purchase.amount_paise || 0) / 100).toLocaleString("en-IN")}</strong></div><div><span>Paid at</span><strong>{selected.payment_page_purchase.paid_at ? new Date(`${selected.payment_page_purchase.paid_at}Z`).toLocaleString("en-IN") : "Not recorded"}</strong></div></> : selected.payment ? <><div><span>Status</span><strong>{selected.payment.status}</strong></div><div><span>Plan</span><strong>{PLAN_NAMES[selected.payment.plan_code] || selected.payment.plan_code}</strong></div><div><span>Subscription ID</span><strong>{selected.payment.razorpay_subscription_id || "Not linked"}</strong></div><div><span>Customer ID</span><strong>{selected.payment.razorpay_customer_id || "Not linked"}</strong></div></> : <div className="empty">No payment record.</div>}</Card>
        </div>
      </div>}
    </div>
    <Toast toast={toast} />
  </div>;
}
