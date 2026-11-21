import { useEffect, useState } from "react";
import { IconArrowDown, IconArrowUp, IconChevronLeft, IconChevronRight, IconSearch } from "@tabler/icons-react";
import Card from "../UI/Card.jsx";
import Badge from "../UI/Badge.jsx";
import Drawer from "../UI/Drawer.jsx";
import { adminApi } from "../../utils/superAdminSession.js";
import { CATEGORY_LABELS, CATEGORY_TONES, formatDate, formatDateTime, money, planName } from "./superAdminFormat.js";

const COLUMNS = [
  ["name", "Workspace"], [null, "Owner"], [null, "Plan"], [null, "Payment"], ["paid_at", "Paid on"],
  ["period_end", "Expires"], ["users", "Users"], ["created_at", "Created"], ["last_active", "Last active"], [null, "Status"],
];
const EMPTY_FILTERS = { search: "", status: "", plan: "", from: "", to: "" };

export default function TenantDetailsTab({ onLocked, openTenantId, onOpened }) {
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const [search, setSearch] = useState("");
  const [sort, setSort] = useState({ key: "created_at", order: "desc" });
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [detailId, setDetailId] = useState(null);

  useEffect(() => {
    const timer = setTimeout(() => { setFilters((current) => ({ ...current, search })); setPage(1); }, 300);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    if (openTenantId) { setDetailId(openTenantId); onOpened(); }
  }, [openTenantId, onOpened]);

  useEffect(() => {
    let active = true;
    const params = { page, per_page: 20, sort: sort.key, order: sort.order };
    Object.entries(filters).forEach(([key, value]) => { if (value) params[key] = value; });
    adminApi.get("/super-admin/tenant-list", { params })
      .then(({ data: body }) => { if (active) { setData(body); setError(""); } })
      .catch((err) => { if (active && !onLocked(err)) setError(err.response?.data?.message || "Could not load tenants."); });
    return () => { active = false; };
  }, [filters, sort, page, onLocked]);

  const setFilter = (key, value) => { setFilters((current) => ({ ...current, [key]: value })); setPage(1); };
  const toggleSort = (key) => {
    setSort((current) => ({ key, order: current.key === key && current.order === "desc" ? "asc" : "desc" }));
    setPage(1);
  };
  const reset = () => { setSearch(""); setFilters(EMPTY_FILTERS); setPage(1); };

  return <Card className="tenant-details-card">
    <div className="tenant-details-filters">
      <label className="tenant-details-search"><IconSearch size={17} /><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search workspace, owner or any user email" aria-label="Search tenants" /></label>
      <select value={filters.status} onChange={(e) => setFilter("status", e.target.value)} aria-label="Payment status">
        <option value="">All payment statuses</option>
        <option value="paid">Paid only</option><option value="trial">Trial</option><option value="expired">Expired</option>
        <option value="exempt">Internal (exempt)</option><option value="suspended">Suspended</option>
      </select>
      <select value={filters.plan} onChange={(e) => setFilter("plan", e.target.value)} aria-label="Plan">
        <option value="">All plans</option>
        {(data?.plans || []).map((plan) => <option key={plan.code} value={plan.code}>{plan.name}</option>)}
        <option value="premium">Legacy Premium</option>
      </select>
      <label className="tenant-details-date"><span>Created from</span><input type="date" value={filters.from} onChange={(e) => setFilter("from", e.target.value)} /></label>
      <label className="tenant-details-date"><span>to</span><input type="date" value={filters.to} onChange={(e) => setFilter("to", e.target.value)} /></label>
      <button type="button" className="btn ghost" onClick={reset}>Clear</button>
    </div>
    {error && <p className="error-text" role="alert">{error}</p>}
    <div className="tenant-details-table-wrap">
      <table className="tenant-details-table">
        <thead><tr>{COLUMNS.map(([key, label]) => <th key={label} scope="col">
          {key ? <button type="button" onClick={() => toggleSort(key)} aria-label={`Sort by ${label}`}>{label}{sort.key === key && (sort.order === "desc" ? <IconArrowDown size={13} /> : <IconArrowUp size={13} />)}</button> : label}
        </th>)}</tr></thead>
        <tbody>
          {(data?.items || []).map((row) => <tr key={row.id} onClick={() => setDetailId(row.id)} tabIndex={0} onKeyDown={(e) => { if (e.key === "Enter") setDetailId(row.id); }}>
            <td><strong>{row.name}</strong><small>{row.slug}</small></td>
            <td>{row.owner ? <><span>{row.owner.name}</span><small>{row.owner.email}</small></> : "—"}</td>
            <td>{planName(row.plan_code)}</td>
            <td><Badge tone={CATEGORY_TONES[row.payment_category]}>{CATEGORY_LABELS[row.payment_category]}</Badge>{row.paid_total_paise > 0 && <small>{money(row.paid_total_paise)}</small>}</td>
            <td>{formatDate(row.paid_at)}</td>
            <td>{formatDate(row.period_end)}</td>
            <td>{row.users}</td>
            <td>{formatDate(row.created_at)}</td>
            <td>{formatDate(row.last_active)}</td>
            <td><Badge tone={row.tenant_status === "active" ? "teal" : "red"}>{row.tenant_status}</Badge></td>
          </tr>)}
          {data && !data.items.length && <tr><td colSpan={COLUMNS.length} className="empty">No tenant matches these filters.</td></tr>}
          {!data && !error && <tr><td colSpan={COLUMNS.length} className="empty">Loading tenants…</td></tr>}
        </tbody>
      </table>
    </div>
    {data && <div className="tenant-details-pager">
      <span>{data.total} tenant{data.total === 1 ? "" : "s"} · page {data.page} of {data.pages}</span>
      <button type="button" className="btn ghost" disabled={data.page <= 1} onClick={() => setPage((value) => value - 1)}><IconChevronLeft size={16} /> Previous</button>
      <button type="button" className="btn ghost" disabled={data.page >= data.pages} onClick={() => setPage((value) => value + 1)}>Next <IconChevronRight size={16} /></button>
    </div>}
    <TenantDrawer tenantId={detailId} onClose={() => setDetailId(null)} onLocked={onLocked} />
  </Card>;
}

function TenantDrawer({ tenantId, onClose, onLocked }) {
  const [tenant, setTenant] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!tenantId) return undefined;
    let active = true;
    setTenant(null); setError("");
    adminApi.get(`/super-admin/tenants/${tenantId}`)
      .then(({ data }) => { if (active) setTenant(data); })
      .catch((err) => { if (active && !onLocked(err)) setError(err.response?.data?.message || "Could not load this tenant."); });
    return () => { active = false; };
  }, [tenantId, onLocked]);

  const summary = tenant?.summary;
  return <Drawer open={Boolean(tenantId)} title={tenant ? tenant.name : "Tenant details"} onClose={onClose}>
    <div className="tenant-drawer">
      {error && <p className="error-text" role="alert">{error}</p>}
      {!tenant && !error && <p className="tenant-drawer-empty">Loading…</p>}
      {tenant && <>
        <section>
          <h3>Workspace</h3>
          <dl>
            <div><dt>Workspace ID</dt><dd>#{tenant.id}</dd></div>
            <div><dt>Slug</dt><dd>{tenant.slug}</dd></div>
            <div><dt>Status</dt><dd><Badge tone={tenant.tenant_status === "active" ? "teal" : "red"}>{tenant.tenant_status}</Badge></dd></div>
            <div><dt>Created</dt><dd>{formatDateTime(tenant.created_at)}</dd></div>
            <div><dt>Owner</dt><dd>{summary.owner ? `${summary.owner.name} · ${summary.owner.email}` : "—"}</dd></div>
            <div><dt>Last active</dt><dd>{formatDateTime(summary.last_active)}</dd></div>
          </dl>
        </section>
        <section>
          <h3>Plan & payment</h3>
          <dl>
            <div><dt>Payment status</dt><dd><Badge tone={CATEGORY_TONES[summary.payment_category]}>{CATEGORY_LABELS[summary.payment_category]}</Badge></dd></div>
            <div><dt>Plan</dt><dd>{planName(tenant.plan_code)}</dd></div>
            <div><dt>Subscription status</dt><dd>{tenant.subscription_status}</dd></div>
            <div><dt>Subscription started</dt><dd>{formatDate(summary.subscription_started_at)}</dd></div>
            <div><dt>Expires</dt><dd>{formatDateTime(tenant.current_period_end)}</dd></div>
            <div><dt>Paid on</dt><dd>{formatDateTime(summary.paid_at)}</dd></div>
            <div><dt>Recorded payments</dt><dd>{summary.payments ? `${money(summary.paid_total_paise)} (${summary.payments})` : "—"}</dd></div>
            <div><dt>Extra user licences</dt><dd>{tenant.extra_user_count}</dd></div>
            {tenant.billing_exempt && <div><dt>Exemption</dt><dd>{tenant.billing_exemption_reason || "Yes"}</dd></div>}
          </dl>
        </section>
        <section>
          <h3>Users ({tenant.emails.length})</h3>
          <div className="tenant-drawer-list">
            {tenant.emails.map((user) => <div key={user.id}>
              <div><strong>{user.name}</strong><small>{user.email}</small></div>
              <span>{user.role}</span>
              <Badge tone={user.is_active ? "teal" : "red"}>{user.is_active ? "Active" : "Inactive"}</Badge>
              <small>{user.email_verified ? "Verified" : "Unverified"} · last login {formatDate(user.last_login)}</small>
            </div>)}
            {!tenant.emails.length && <p className="tenant-drawer-empty">No users.</p>}
          </div>
        </section>
        <section>
          <h3>Payment-page purchases</h3>
          <div className="tenant-drawer-list">
            {tenant.payment_page_purchases.map((row) => <div key={row.id}>
              <div><strong>{money(row.amount_paise)} · {planName(row.plan_code)}</strong><small>{row.razorpay_payment_id || "No payment ID"} · {row.email}</small></div>
              <Badge tone={row.status === "paid" ? "teal" : "amber"}>{row.status}</Badge>
              <small>{row.paid_at ? `Paid ${formatDateTime(row.paid_at)}` : `Started ${formatDateTime(row.created_at)}`}</small>
            </div>)}
            {!tenant.payment_page_purchases.length && <p className="tenant-drawer-empty">No payment-page purchases.</p>}
          </div>
        </section>
        <section>
          <h3>Razorpay subscriptions</h3>
          <div className="tenant-drawer-list">
            {tenant.subscriptions.map((row) => <div key={row.id}>
              <div><strong>{planName(row.plan_code)}</strong><small>{row.razorpay_subscription_id || "Not linked"}</small></div>
              <Badge tone={["active", "authenticated"].includes(row.status) ? "teal" : "amber"}>{row.status}</Badge>
              <small>Created {formatDate(row.created_at)} · period end {formatDate(row.current_period_end)}</small>
            </div>)}
            {!tenant.subscriptions.length && <p className="tenant-drawer-empty">No Razorpay subscriptions.</p>}
          </div>
        </section>
        <section>
          <h3>Plan history</h3>
          <div className="tenant-drawer-list">
            {tenant.subscription_history.map((row) => <div key={row.id}>
              <div><strong>{planName(row.from_plan_code)} → {planName(row.to_plan_code)}</strong><small>{row.reason || "—"}</small></div>
              <span>{row.from_status || "—"} → {row.to_status}</span>
              <small>{formatDateTime(row.changed_at)}</small>
            </div>)}
            {!tenant.subscription_history.length && <p className="tenant-drawer-empty">No plan changes recorded.</p>}
          </div>
        </section>
        <section>
          <h3>This month&apos;s usage</h3>
          <dl>
            <div><dt>Users</dt><dd>{tenant.usage.users}{tenant.limits.users == null ? "" : ` / ${tenant.limits.users}`}</dd></div>
            <div><dt>Workflows</dt><dd>{tenant.usage.workflows}{tenant.limits.workflows == null ? "" : ` / ${tenant.limits.workflows}`}</dd></div>
            <div><dt>Lead sources</dt><dd>{tenant.usage.sources}</dd></div>
            <div><dt>Provider charges</dt><dd>{money(tenant.provider_usage.total_charge_paise)} ({tenant.provider_usage.period})</dd></div>
          </dl>
        </section>
      </>}
    </div>
  </Drawer>;
}
