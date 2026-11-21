import { useMemo, useState } from "react";
import toast from "react-hot-toast";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";
import { getErrorMessage } from "../api/client";
import { Download } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import {
  PaymentType,
  PlatformCallTokens,
  useBulkDeleteWorkspaces,
  PlatformDayUsage,
  PlatformMinuteBalance,
  PlatformMonth,
  PlatformPayment,
  PlatformRecurring,
  PlatformTenant,
  PlatformUser,
  usePlatformAccess,
  usePlatformAction,
  usePlatformDashboard,
  usePlatformPayments,
  usePlatformTenant,
  usePlatformTenants,
  usePlatformUsage,
  usePlatformUsers
} from "../api/platform";
import { Button } from "../components/ui/Button";

const fmtDate = (v: unknown) => (v ? new Date(String(v) + (String(v).endsWith("Z") ? "" : "Z")).toLocaleDateString() : "—");
const fmtDateTime = (v: unknown) => (v ? new Date(String(v) + (String(v).endsWith("Z") ? "" : "Z")).toLocaleString() : "—");
const inr = (n: number) => `₹${Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
const rupees = (paise: number) => inr(Math.round(Number(paise || 0) / 100));

/** Download rows as a CSV file (opens in Excel). */
function exportCsv(filename: string, headers: string[], rows: (string | number | boolean | null | undefined)[][]) {
  const cell = (v: string | number | boolean | null | undefined) => {
    const text = v === null || v === undefined ? "" : String(v);
    // Quote everything; neutralise spreadsheet formulas in user-entered text.
    const safe = /^[=+\-@]/.test(text) ? `'${text}` : text;
    return `"${safe.replace(/"/g, '""')}"`;
  };
  const csv = [headers, ...rows].map((r) => r.map(cell).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `${filename}-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function ExportButton({ onClick, disabled }: { onClick: () => void; disabled?: boolean }) {
  return (
    <Button type="button" variant="secondary" onClick={onClick} disabled={disabled}>
      <Download size={14} /> Export to Excel
    </Button>
  );
}

function statusLabel(t: PlatformTenant): { text: string; tone: string } {
  if (t.status === "deleted") return { text: "Deleted", tone: "bad" };
  if (t.effective_limits === "unlimited") return { text: "Unlimited (ours)", tone: "ok" };
  if (t.subscription_status === "active") return { text: `Paid · ${t.plan_code}`, tone: "ok" };
  if (t.subscription_status === "pending_approval") return { text: "Pending approval", tone: "warn" };
  if (t.subscription_status === "trialing") return t.period_over ? { text: "Trial ended", tone: "bad" } : { text: "Trial", tone: "info" };
  return { text: t.subscription_status || "—", tone: "bad" };
}

function Gate({ children }: { children: JSX.Element }) {
  const access = usePlatformAccess();
  if (access.isLoading) return <div className="panel empty-state">Loading…</div>;
  if (!access.data?.allowed) return <Navigate to="/dashboard" replace />;
  return children;
}

export function PlatformTenants() {
  const q = usePlatformTenants();
  const action = usePlatformAction();
  const approve = async (tenantId: number) => {
    try {
      toast.success((await action.mutateAsync({ kind: "approve", tenantId })).message);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const bulkDelete = useBulkDeleteWorkspaces();
  const toggle = (tenantId: number) => setSelected((cur) => {
    const next = new Set(cur);
    if (next.has(tenantId)) next.delete(tenantId); else next.add(tenantId);
    return next;
  });
  async function deleteSelected() {
    const ids = Array.from(selected);
    const typed = window.prompt(
      `Delete ${ids.length} workspace(s)? Their users are signed out and they can no longer place calls. History is kept.\n\nType DELETE to confirm.`
    );
    if (typed === null) return;
    try {
      const r = await bulkDelete.mutateAsync({ tenantIds: ids, confirm: typed.trim() });
      if (r.deleted) toast.success(`${r.deleted} workspace(s) deleted.`);
      r.results.filter((x) => !x.deleted).forEach((x) => toast.error(`${x.name || "#" + x.id}: ${x.reason}`, { duration: 8000 }));
      setSelected(new Set());
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  }
  const rows = useMemo(() => {
    const list = q.data?.tenants ?? [];
    const term = search.trim().toLowerCase();
    return list.filter((t) => {
      const label = statusLabel(t).text.toLowerCase();
      if (filter === "deleted") return label === "deleted";
      if (label === "deleted" && filter === "all") return false;
      if (filter === "trial" && label !== "trial") return false;
      if (filter === "ended" && label !== "trial ended") return false;
      if (filter === "pending" && label !== "pending approval") return false;
      if (filter === "paid" && !label.startsWith("paid")) return false;
      if (!term) return true;
      return [t.name, t.slug, t.owner_emails, String(t.id)].some((v) => (v || "").toLowerCase().includes(term));
    });
  }, [q.data, search, filter]);

  return (
    <Gate>
      <div className="platform-page">
        <header className="platform-head">
          <div>
            <h1>Platform admin</h1>
            <p>Every Voice AI workspace. DigiDARA team only.</p>
          </div>
        </header>
        {q.isLoading && <div className="panel empty-state">Loading workspaces…</div>}
        {q.isError && <div className="panel empty-state">Could not load workspaces.</div>}
        {q.data && (
          <>
            <section className="platform-stats">
              {[
                ["Workspaces", q.data.summary.tenants],
                ["Paid", q.data.summary.active_paid],
                ["Trials running", q.data.summary.trials_running],
                ["Pending approval", q.data.summary.pending_approval],
                ["Calls this month", q.data.summary.calls_this_month],
                ["Minutes this month", q.data.summary.minutes_this_month],
                ["Our AI cost this month", inr(q.data.summary.est_cost_inr_this_month)],
              ].map(([label, value]) => (
                <div className="platform-stat" key={String(label)}>
                  <span>{label}</span>
                  <b>{typeof value === "number" ? value.toLocaleString("en-IN") : value}</b>
                </div>
              ))}
            </section>
            <section className="panel">
              <div className="platform-toolbar">
                <input className="field" placeholder="Search name, slug, email or ID…" value={search} onChange={(e) => setSearch(e.target.value)} />
                <select className="field" value={filter} onChange={(e) => setFilter(e.target.value)}>
                  <option value="all">All workspaces</option>
                  <option value="paid">Paid</option>
                  <option value="trial">Trial running</option>
                  <option value="ended">Trial ended</option>
                  <option value="pending">Pending approval</option>
                  <option value="deleted">Deleted</option>
                </select>
                <ExportButton
                  disabled={!rows.length}
                  onClick={() => exportCsv(
                    "workspaces",
                    ["ID", "Workspace", "Slug", "Status", "Plan", "Trial / period ends", "Minutes (month)", "Minute limit", "Calls (month)", "Our cost (INR)", "Users", "Campaigns", "Customers", "Numbers held", "Number slots", "Owner emails", "Last call", "Last login", "Created"],
                    rows.map((t) => [t.id, t.name, t.slug, statusLabel(t).text, t.plan_code, t.trial_or_period_end, t.minutes_this_month, t.minute_limit, t.calls_this_month, t.est_cost_inr_this_month, t.users, t.campaigns, t.customers, t.numbers_held, t.number_slots, t.owner_emails, t.last_call_at, t.last_login_at, t.created_at])
                  )}
                />
                {selected.size > 0 && (
                  <Button className="platform-danger-btn" disabled={bulkDelete.isPending} onClick={() => void deleteSelected()}>
                    Delete selected ({selected.size})
                  </Button>
                )}
                {selected.size > 0 && (
                  <Button variant="ghost" onClick={() => setSelected(new Set())}>Clear selection</Button>
                )}
              </div>
              <div className="table-scroll">
                <table className="table platform-table">
                  <thead>
                    <tr>
                      <th>
                        <input
                          type="checkbox"
                          aria-label="Select all shown workspaces"
                          checked={rows.some((t) => t.status !== "deleted") && rows.filter((t) => t.status !== "deleted").every((t) => selected.has(t.id))}
                          onChange={(e) => setSelected(e.target.checked ? new Set(rows.filter((t) => t.status !== "deleted").map((t) => t.id)) : new Set())}
                        />
                      </th>
                      <th>ID</th><th>Workspace</th><th>Status</th><th>Trial / period ends</th><th>Minutes (month)</th>
                      <th>Calls (month)</th><th>Our cost</th><th>Users</th><th>Campaigns</th><th>Numbers</th><th>Last call</th><th>Owner</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((t) => {
                      const st = statusLabel(t);
                      const allowance = t.minute_limit ? t.minute_limit + t.topup_minutes : null;
                      return (
                        <tr key={t.id}>
                          <td>
                            <input type="checkbox" aria-label={`Select ${t.name}`} disabled={t.status === "deleted"}
                              checked={selected.has(t.id)} onChange={() => toggle(t.id)} />
                          </td>
                          <td>{t.id}</td>
                          <td><Link to={`/platform/${t.id}`} className="platform-link">{t.name}</Link><small>{t.slug}</small></td>
                          <td>
                            <span className={`platform-pill platform-pill-${st.tone}`}>{st.text}</span>
                            {t.subscription_status === "pending_approval" && (
                              <Button variant="secondary" className="platform-mini" disabled={action.isPending} onClick={() => approve(t.id)}>Approve</Button>
                            )}
                          </td>
                          <td>{fmtDate(t.trial_or_period_end)}</td>
                          <td>
                            {t.minutes_this_month}{allowance ? ` / ${allowance}` : " / ∞"}
                            {allowance !== null && <small>{Math.max(0, allowance - t.minutes_this_month)} left</small>}
                          </td>
                          <td>{t.calls_this_month}</td>
                          <td>{inr(t.est_cost_inr_this_month)}</td>
                          <td>{t.users}</td>
                          <td>{t.campaigns}</td>
                          <td>{t.numbers_held} / {t.number_slots}</td>
                          <td>{fmtDate(t.last_call_at)}</td>
                          <td className="platform-owner">{t.owner_emails || "—"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <p className="text-xs text-slate-500">Our cost = OpenAI + ElevenLabs estimates this month at ₹85/USD (provider invoices are authoritative). Numbers = held / paid slots.</p>
            </section>
          </>
        )}
      </div>
    </Gate>
  );
}

const PAYMENT_TYPES: Record<PaymentType, string> = {
  plan_subscription: "Plan",
  number_slot: "Number slot",
  minute_topup: "Minute top-up",
  payment_page: "Payment page",
  manual_credit: "Admin credit",
};

function paymentTone(status: string | null): string {
  const s = (status || "").toLowerCase();
  if (["captured", "applied", "paid", "active"].includes(s)) return "ok";
  if (["refunded", "created", "authenticated", "pending", "authorized"].includes(s)) return "warn";
  if (["failed", "cancelled", "canceled", "halted", "expired", "ended"].includes(s)) return "bad";
  return "info";
}

function StatTiles({ items }: { items: [string, string, string?][] }) {
  return (
    <section className="platform-stats">
      {items.map(([label, value, hint]) => (
        <div className="platform-stat" key={label} title={hint}>
          <span>{label}</span>
          <b>{value}</b>
          {hint && <small>{hint}</small>}
        </div>
      ))}
    </section>
  );
}

export function PlatformPayments() {
  const q = usePlatformPayments();
  const [search, setSearch] = useState("");
  const [type, setType] = useState<"all" | PaymentType>("all");
  const [status, setStatus] = useState("all");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const statuses = useMemo(
    () => Array.from(new Set((q.data?.payments ?? []).map((p) => p.status || ""))).filter(Boolean).sort(),
    [q.data]
  );
  const rows = useMemo(() => {
    const term = search.trim().toLowerCase();
    return (q.data?.payments ?? []).filter((p) => {
      if (type !== "all" && p.type !== type) return false;
      if (status !== "all" && p.status !== status) return false;
      const day = String(p.date || "").slice(0, 10);
      if (from && day < from) return false;
      if (to && day > to) return false;
      if (!term) return true;
      return [p.tenant_name, p.reference, p.subscription_id, p.email, p.phone, p.detail, String(p.tenant_id ?? "")]
        .some((v) => (v || "").toLowerCase().includes(term));
    });
  }, [q.data, search, type, status, from, to]);
  const shownNet = rows.filter((p) => p.counts_as_received).reduce((sum, p) => sum + p.amount_paise - p.refunded_paise, 0);

  return (
    <Gate>
      <div className="platform-page">
        <header className="platform-head">
          <div>
            <h1>Payments</h1>
            <p>Money actually charged through Razorpay, across every workspace.</p>
          </div>
        </header>
        {q.isLoading && <div className="panel empty-state">Loading payments…</div>}
        {q.isError && <div className="panel empty-state">Could not load payments.</div>}
        {q.data && (
          <>
            <StatTiles items={[
              ["Received this month", rupees(q.data.summary.received_this_month_paise), "Captured Razorpay payments this month, minus refunds"],
              ["Received all time", rupees(q.data.summary.received_all_time_paise), "All captured Razorpay payments, minus refunds"],
              ["Monthly recurring", rupees(q.data.summary.monthly_recurring_paise), "List price of active plans + number slots"],
              ["Payments received", q.data.summary.payments_received.toLocaleString("en-IN")],
              ["Active plans / numbers", `${q.data.summary.active_subscriptions} / ${q.data.summary.active_number_slots}`],
              ["Refunded", rupees(q.data.summary.refunded_paise)],
              ["Failed payments", q.data.summary.failed_payments.toLocaleString("en-IN")],
              ["Unmatched", q.data.summary.unmatched_payments.toLocaleString("en-IN"), "Captured, but no workspace could be identified"],
            ]} />
            <section className="panel">
              <h2>Payments</h2>
              <div className="platform-toolbar">
                <input className="field" placeholder="Search workspace, payment ID, email, phone…" value={search} onChange={(e) => setSearch(e.target.value)} />
                <select className="field" value={type} onChange={(e) => setType(e.target.value as "all" | PaymentType)}>
                  <option value="all">All types</option>
                  {Object.entries(PAYMENT_TYPES).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
                </select>
                <select className="field" value={status} onChange={(e) => setStatus(e.target.value)}>
                  <option value="all">All statuses</option>
                  {statuses.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
                <label className="platform-date">From <input className="field" type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></label>
                <label className="platform-date">To <input className="field" type="date" value={to} onChange={(e) => setTo(e.target.value)} /></label>
                <ExportButton
                  disabled={!rows.length}
                  onClick={() => exportCsv(
                    "payments",
                    ["Date", "Workspace", "Workspace ID", "Type", "Detail", "Amount (INR)", "Refunded (INR)", "Status", "Method", "Razorpay payment ID", "Subscription ID", "Email", "Phone"],
                    rows.map((p) => [p.date, p.tenant_name || "Unmatched", p.tenant_id, PAYMENT_TYPES[p.type], p.detail, (p.amount_paise / 100).toFixed(2), (p.refunded_paise / 100).toFixed(2), p.status, p.method, p.reference, p.subscription_id, p.email, p.phone])
                  )}
                />
              </div>
              <p className="text-xs text-slate-500 mb-2">Showing {rows.length} of {q.data.payments.length} · received in this view {rupees(shownNet)}</p>
              {rows.length === 0 ? (
                <p className="text-sm text-slate-500">
                  {q.data.payments.length ? "No payments match these filters." : "No Razorpay payments have been recorded yet."}
                </p>
              ) : (
                <div className="table-scroll">
                  <table className="table platform-table">
                    <thead>
                      <tr><th>Date</th><th>Workspace</th><th>Type</th><th>Amount</th><th>Status</th><th>Payment ID</th><th>Payer</th></tr>
                    </thead>
                    <tbody>
                      {rows.map((p: PlatformPayment) => (
                        <tr key={p.key}>
                          <td>{fmtDateTime(p.date)}</td>
                          <td>
                            {p.tenant_id ? <Link to={`/platform/${p.tenant_id}`} className="platform-link">{p.tenant_name || `#${p.tenant_id}`}</Link> : <span className="platform-pill platform-pill-warn">Unmatched</span>}
                          </td>
                          <td>{PAYMENT_TYPES[p.type]}<small>{[p.detail, p.method].filter(Boolean).join(" · ")}</small></td>
                          <td>
                            {rupees(p.amount_paise)}
                            {p.refunded_paise > 0 && <small>{rupees(p.refunded_paise)} refunded</small>}
                          </td>
                          <td><span className={`platform-pill platform-pill-${paymentTone(p.status)}`}>{p.status || "—"}</span></td>
                          <td className="platform-owner">{p.reference || "—"}{p.subscription_id && <small>{p.subscription_id}</small>}</td>
                          <td className="platform-owner">{[p.email, p.phone].filter(Boolean).join(" · ") || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <p className="text-xs text-slate-500">
                Amounts come from Razorpay's signed payment webhooks; Razorpay's dashboard remains the authoritative record.
                Admin credits are minutes added by hand and are not counted as money received.
              </p>
            </section>
            <section className="panel">
              <h2>Plans &amp; number slots</h2>
              {q.data.recurring.length === 0 ? (
                <p className="text-sm text-slate-500">None yet.</p>
              ) : (
                <div className="table-scroll">
                  <table className="table platform-table">
                    <thead>
                      <tr><th>Started</th><th>Workspace</th><th>Item</th><th>List price / month</th><th>Status</th><th>Subscription ID</th><th>Paid until</th></tr>
                    </thead>
                    <tbody>
                      {q.data.recurring.map((r: PlatformRecurring) => (
                        <tr key={r.key}>
                          <td>{fmtDate(r.date)}</td>
                          <td>{r.tenant_id ? <Link to={`/platform/${r.tenant_id}`} className="platform-link">{r.tenant_name || `#${r.tenant_id}`}</Link> : "—"}</td>
                          <td>{PAYMENT_TYPES[r.type]}<small>{r.detail || ""}</small></td>
                          <td>{rupees(r.list_price_paise)}</td>
                          <td><span className={`platform-pill platform-pill-${paymentTone(r.status)}`}>{r.status || "—"}</span></td>
                          <td className="platform-owner">{r.reference || "—"}</td>
                          <td>{fmtDate(r.valid_until)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </Gate>
  );
}

const shortMonth = (key: string) => {
  const [y, m] = key.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, 1)).toLocaleDateString("en-IN", { month: "short", year: "2-digit", timeZone: "UTC" });
};

/** One measure per chart: single-series bars, recessive grid, hover tooltip. */
function MonthlyBars({ title, data, field, format }: {
  title: string; data: PlatformMonth[]; field: keyof PlatformMonth; format: (n: number) => string;
}) {
  const total = data.reduce((sum, d) => sum + Number(d[field] || 0), 0);
  return (
    <section className="panel platform-chart">
      <div className="platform-chart-head">
        <h2>{title}</h2>
        <span>{format(total)} in 12 months</span>
      </div>
      <div className="platform-chart-body">
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barCategoryGap="28%">
            <CartesianGrid vertical={false} stroke="var(--line)" />
            <XAxis dataKey="month" tickFormatter={shortMonth} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "var(--muted)" }} interval="preserveStartEnd" />
            <YAxis tickFormatter={(v: number) => format(v)} tickLine={false} axisLine={false} width={64} tick={{ fontSize: 11, fill: "var(--muted)" }} allowDecimals={false} />
            <Tooltip
              cursor={{ fill: "var(--accent-soft)" }}
              formatter={(value: number) => [format(Number(value)), title]}
              labelFormatter={(label: string) => shortMonth(label)}
            />
            <Bar dataKey={field as string} fill="var(--accent)" radius={[4, 4, 0, 0]} maxBarSize={28} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}

export function PlatformDashboardPage() {
  const q = usePlatformDashboard();
  const action = usePlatformAction();
  const approve = async (tenantId: number) => {
    try {
      toast.success((await action.mutateAsync({ kind: "approve", tenantId })).message);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };
  const d = q.data;
  const count = (n: number) => Number(n || 0).toLocaleString("en-IN");
  return (
    <Gate>
      <div className="platform-page">
        <header className="platform-head">
          <div>
            <h1>Dashboard</h1>
            <p>The whole BizDARA Voice AI platform at a glance.</p>
          </div>
        </header>
        {q.isLoading && <div className="panel empty-state">Loading dashboard…</div>}
        {q.isError && <div className="panel empty-state">Could not load the dashboard.</div>}
        {d && (
          <>
            <StatTiles items={[
              ["Received this month", rupees(d.payments.received_this_month_paise), "Captured Razorpay payments, minus refunds"],
              ["Monthly recurring", rupees(d.payments.monthly_recurring_paise), "List price of active plans + number slots"],
              ["Received all time", rupees(d.payments.received_all_time_paise)],
              ["Our AI cost this month", inr(d.this_month.ai_cost_inr), "OpenAI + voice estimates at ₹85/USD"],
              ["Workspaces", count(d.workspaces.total), `${d.workspaces.new_this_month} new this month`],
              ["Paid workspaces", count(d.workspaces.paid)],
              ["Trials running / ended", `${count(d.workspaces.trials_running)} / ${count(d.workspaces.trials_ended)}`],
              ["Pending approval", count(d.workspaces.pending_approval)],
              ["Users", count(d.users.total), `${d.users.signed_in_30_days} signed in within 30 days`],
              ["Calls this month", count(d.this_month.calls)],
              ["Minutes this month", count(d.this_month.minutes)],
              ["Unmatched payments", count(d.payments.unmatched_payments), "Captured, but no workspace could be identified"],
            ]} />
            <div className="platform-chart-grid">
              <MonthlyBars title="Revenue" data={d.monthly} field="revenue_inr" format={inr} />
              <MonthlyBars title="New workspaces" data={d.monthly} field="new_workspaces" format={count} />
              <MonthlyBars title="Call minutes" data={d.monthly} field="minutes" format={count} />
              <MonthlyBars title="Our AI cost" data={d.monthly} field="ai_cost_inr" format={inr} />
            </div>
            <div className="platform-chart-grid">
              <section className="panel">
                <div className="platform-chart-head"><h2>Waiting for approval</h2><Link to="/platform/workspaces" className="platform-link">All workspaces →</Link></div>
                {d.pending_workspaces.length === 0 ? (
                  <p className="text-sm text-slate-500">No sign-ups are waiting.</p>
                ) : (
                  <table className="table platform-table platform-list-table">
                    <tbody>
                      {d.pending_workspaces.map((w) => (
                        <tr key={w.id}>
                          <td><Link to={`/platform/${w.id}`} className="platform-link">{w.name}</Link><small>{w.slug} · signed up {fmtDate(w.created_at)}</small></td>
                          <td className="text-right">
                            <Button variant="secondary" className="platform-mini" disabled={action.isPending} onClick={() => approve(w.id)}>Approve</Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>
              <section className="panel">
                <div className="platform-chart-head"><h2>Latest payments</h2><Link to="/platform/payments" className="platform-link">All payments →</Link></div>
                {d.recent_payments.length === 0 ? (
                  <p className="text-sm text-slate-500">No Razorpay payments recorded yet.</p>
                ) : (
                  <table className="table platform-table platform-list-table">
                    <tbody>
                      {d.recent_payments.map((p) => (
                        <tr key={p.key}>
                          <td>{p.tenant_id ? <Link to={`/platform/${p.tenant_id}`} className="platform-link">{p.tenant_name}</Link> : "Unmatched"}<small>{PAYMENT_TYPES[p.type]} · {fmtDate(p.date)}</small></td>
                          <td className="text-right"><b>{rupees(p.amount_paise - p.refunded_paise)}</b></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>
            </div>
            <section className="panel">
              <h2>Monthly figures</h2>
              <div className="table-scroll">
                <table className="table platform-table">
                  <thead><tr><th>Month</th><th>Revenue</th><th>New workspaces</th><th>Calls</th><th>Minutes</th><th>Our AI cost</th></tr></thead>
                  <tbody>
                    {[...d.monthly].reverse().map((m) => (
                      <tr key={m.month}>
                        <td>{shortMonth(m.month)}</td><td>{inr(m.revenue_inr)}</td><td>{m.new_workspaces}</td>
                        <td>{count(m.calls)}</td><td>{count(m.minutes)}</td><td>{inr(m.ai_cost_inr)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )}
      </div>
    </Gate>
  );
}

const num = (n: number) => Number(n || 0).toLocaleString("en-IN");
const inr2 = (n: number) => `₹${Number(n || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const today = () => new Date().toISOString().slice(0, 10);
const monthStart = () => `${today().slice(0, 8)}01`;

/** Tokens and estimated provider cost for every workspace, ours included. */
export function PlatformUsage() {
  const [from, setFrom] = useState(monthStart());
  const [to, setTo] = useState(today());
  const [search, setSearch] = useState("");
  const [hideIdle, setHideIdle] = useState(true);
  const q = usePlatformUsage(from, to);
  const rate = q.data?.usd_to_inr ?? 85;
  const rows = useMemo(() => {
    const term = search.trim().toLowerCase();
    return (q.data?.tenants ?? []).filter((t) => {
      if (hideIdle && !t.total_tokens && !t.total_usd && !t.calls) return false;
      return !term || `${t.name} ${t.slug} ${t.id}`.toLowerCase().includes(term);
    });
  }, [q.data, search, hideIdle]);
  const toInr = (usd: number) => inr2(usd * rate);
  const t = q.data?.totals;

  return (
    <Gate>
      <div className="platform-page">
        <header className="platform-head">
          <div>
            <h1>AI usage</h1>
            <p>Tokens used and estimated provider cost for every workspace, including ours. Costs are estimates from recorded usage (US$ × {rate}).</p>
          </div>
        </header>
        <div className="platform-toolbar">
          <label className="platform-date">From <input className="field" type="date" value={from} max={to} onChange={(e) => setFrom(e.target.value)} /></label>
          <label className="platform-date">To <input className="field" type="date" value={to} min={from} onChange={(e) => setTo(e.target.value)} /></label>
          <input className="field" placeholder="Search workspace…" value={search} onChange={(e) => setSearch(e.target.value)} />
          <label className="platform-date"><input type="checkbox" checked={hideIdle} onChange={(e) => setHideIdle(e.target.checked)} /> Hide workspaces with no usage</label>
          <ExportButton
            disabled={!rows.length}
            onClick={() => exportCsv(
              `ai-usage-${from}-to-${to}`,
              ["Workspace", "Workspace ID", "Our workspace", "Calls", "Minutes", "Total tokens", "Audio in tokens", "Audio out tokens", "Text in tokens", "Text out tokens", "Speech-to-text tokens", "Cached tokens", "OpenAI (INR)", "Voice (INR)", "Voice characters", "Phone (INR)", "Other AI (INR)", "Other AI requests", "Total (INR)", "Total (USD)", "INR per minute"],
              rows.map((r) => [r.name, r.id, r.is_own ? "yes" : "no", r.calls, r.minutes, r.total_tokens, r.input_audio_tokens, r.output_audio_tokens, r.input_text_tokens, r.output_text_tokens, r.transcription_tokens, r.cached_tokens, (r.openai_usd * rate).toFixed(2), (r.voice_usd * rate).toFixed(2), r.voice_characters, (r.telephony_usd * rate).toFixed(2), (r.other_ai_usd * rate).toFixed(2), r.other_ai_requests, r.total_inr.toFixed(2), r.total_usd.toFixed(4), r.inr_per_minute ?? ""])
            )}
          />
        </div>
        {q.isLoading && <div className="panel empty-state">Loading usage…</div>}
        {q.isError && <div className="panel empty-state">Could not load usage: {getErrorMessage(q.error)}</div>}
        {q.data && t && (
          <>
            <StatTiles items={[
              ["Total cost", inr2(t.total_inr), `US$${t.total_usd.toFixed(2)} across all workspaces`],
              ["Our workspace", inr2(t.own_total_inr), "Cost of DigiDARA's own workspace(s)"],
              ["Total tokens", num(t.total_tokens), "OpenAI audio + text + speech-to-text tokens"],
              ["OpenAI", toInr(t.openai_usd), "Live call conversation (Realtime model)"],
              ["Voice", toInr(t.voice_usd), `${num(t.voice_characters)} characters spoken`],
              ["Phone", toInr(t.telephony_usd), "Plivo call charges"],
              ["Other AI", toInr(t.other_ai_usd), `${num(t.other_ai_requests)} requests (playground, call analysis, Q&A bank)`],
              ["Calls / minutes", `${num(t.calls)} / ${num(t.minutes)}`],
            ]} />
            <section className="panel">
              <h2>By workspace</h2>
              <p className="text-xs text-slate-500 mb-2">{q.data.from} to {q.data.to} · showing {rows.length} of {q.data.tenants.length} workspaces · highest cost first</p>
              {rows.length === 0 ? (
                <p className="text-sm text-slate-500">No usage in this period.</p>
              ) : (
                <div className="table-scroll">
                  <table className="table platform-table">
                    <thead>
                      <tr>
                        <th>Workspace</th><th>Calls</th><th>Minutes</th>
                        <th title="All OpenAI tokens">Tokens</th>
                        <th>Audio in</th><th>Audio out</th><th>Text in</th><th>Text out</th>
                        <th title="Speech-to-text (transcription)">Speech-to-text</th>
                        <th>OpenAI</th><th>Voice</th><th>Phone</th><th>Other AI</th>
                        <th>Total</th><th title="Total cost ÷ call minutes">₹ / min</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((r) => (
                        <tr key={r.id}>
                          <td>
                            <Link to={`/platform/${r.id}`} className="platform-link">{r.name}</Link>
                            {r.is_own && <span className="platform-pill platform-pill-info" style={{ marginLeft: 6 }}>Our workspace</span>}
                            <small>{r.slug}</small>
                          </td>
                          <td>{num(r.calls)}</td>
                          <td>{num(r.minutes)}</td>
                          <td title={`Cached (cheaper) input tokens: ${num(r.cached_tokens)}`}><b>{num(r.total_tokens)}</b></td>
                          <td>{num(r.input_audio_tokens)}</td>
                          <td>{num(r.output_audio_tokens)}</td>
                          <td>{num(r.input_text_tokens)}</td>
                          <td>{num(r.output_text_tokens)}</td>
                          <td>{num(r.transcription_tokens)}</td>
                          <td>{toInr(r.openai_usd)}</td>
                          <td title={`${num(r.voice_characters)} characters`}>{toInr(r.voice_usd)}</td>
                          <td>{toInr(r.telephony_usd)}</td>
                          <td title={`${num(r.other_ai_requests)} requests`}>{toInr(r.other_ai_usd)}</td>
                          <td><b>{inr2(r.total_inr)}</b></td>
                          <td>{r.inr_per_minute === null ? "—" : inr2(r.inr_per_minute)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </Gate>
  );
}

export function PlatformUsers() {
  const q = usePlatformUsers();
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("all");
  const [state, setState] = useState("all");
  const [workspace, setWorkspace] = useState("all");
  const workspaces = useMemo(() => {
    const seen = new Map<number, string>();
    (q.data?.users ?? []).forEach((u) => { if (u.tenant_id !== null) seen.set(u.tenant_id, u.tenant_name || `#${u.tenant_id}`); });
    return Array.from(seen.entries()).sort((a, b) => a[1].localeCompare(b[1]));
  }, [q.data]);
  const rows = useMemo(() => {
    const term = search.trim().toLowerCase();
    return (q.data?.users ?? []).filter((u) => {
      if (role !== "all" && u.role_code !== role) return false;
      if (state === "active" && !u.is_active) return false;
      if (state === "disabled" && u.is_active) return false;
      if (state === "locked" && !u.is_locked) return false;
      if (workspace !== "all" && String(u.tenant_id) !== workspace) return false;
      if (!term) return true;
      return [u.full_name, u.email, u.tenant_name, u.tenant_slug, String(u.id)].some((v) => (v || "").toLowerCase().includes(term));
    });
  }, [q.data, search, role, state, workspace]);

  return (
    <Gate>
      <div className="platform-page">
        <header className="platform-head">
          <div>
            <h1>Users</h1>
            <p>Every user in every workspace. Passwords are never shown.</p>
          </div>
        </header>
        {q.isLoading && <div className="panel empty-state">Loading users…</div>}
        {q.isError && <div className="panel empty-state">Could not load users.</div>}
        {q.data && (
          <>
            <section className="platform-stats">
              {[
                ["Users", q.data.summary.users],
                ["Active", q.data.summary.active],
                ["Admins", q.data.summary.admins],
                ["Agents", q.data.summary.agents],
                ["Signed in (30 days)", q.data.summary.logged_in_30_days],
                ["Locked", q.data.summary.locked],
              ].map(([label, value]) => (
                <div className="platform-stat" key={String(label)}><span>{label}</span><b>{Number(value).toLocaleString("en-IN")}</b></div>
              ))}
            </section>
            <section className="panel">
              <div className="platform-toolbar">
                <input className="field" placeholder="Search name, email, workspace or ID…" value={search} onChange={(e) => setSearch(e.target.value)} />
                <select className="field" value={workspace} onChange={(e) => setWorkspace(e.target.value)}>
                  <option value="all">All workspaces</option>
                  {workspaces.map(([id, name]) => <option key={id} value={String(id)}>{name}</option>)}
                </select>
                <select className="field" value={role} onChange={(e) => setRole(e.target.value)}>
                  <option value="all">All roles</option>
                  <option value="admin">Admin</option>
                  <option value="agent">Agent</option>
                  <option value="platform_admin">Platform admin</option>
                </select>
                <select className="field" value={state} onChange={(e) => setState(e.target.value)}>
                  <option value="all">Any status</option>
                  <option value="active">Active</option>
                  <option value="disabled">Disabled</option>
                  <option value="locked">Locked</option>
                </select>
                <ExportButton
                  disabled={!rows.length}
                  onClick={() => exportCsv(
                    "users",
                    ["User ID", "Name", "Email", "Role", "Active", "Locked", "Failed sign-ins", "MFA", "Workspace", "Workspace ID", "Workspace slug", "Workspace subscription", "Last login", "Added"],
                    rows.map((u) => [u.id, u.full_name, u.email, u.role_code, u.is_active ? "yes" : "no", u.is_locked ? "yes" : "no", u.failed_login_attempts, u.mfa_enabled ? "yes" : "no", u.tenant_name, u.tenant_id, u.tenant_slug, u.subscription_status, u.last_login_at, u.created_at])
                  )}
                />
              </div>
              <p className="text-xs text-slate-500 mb-2">Showing {rows.length} of {q.data.users.length}</p>
              {rows.length === 0 ? (
                <p className="text-sm text-slate-500">No users match these filters.</p>
              ) : (
                <div className="table-scroll">
                  <table className="table platform-table">
                    <thead>
                      <tr><th>Name</th><th>Workspace</th><th>Role</th><th>Status</th><th>Last login</th><th>Added</th></tr>
                    </thead>
                    <tbody>
                      {rows.map((u: PlatformUser) => (
                        <tr key={u.id}>
                          <td>{u.full_name || "—"}<small>{u.email}</small></td>
                          <td>
                            {u.tenant_id ? <Link to={`/platform/${u.tenant_id}`} className="platform-link">{u.tenant_name || `#${u.tenant_id}`}</Link> : "—"}
                            <small>{u.tenant_slug || ""}{u.subscription_status ? ` · ${u.subscription_status}` : ""}</small>
                          </td>
                          <td>{u.role_code === "platform_admin" ? "Platform admin" : u.role_code}</td>
                          <td>
                            <span className={`platform-pill platform-pill-${!u.is_active ? "bad" : u.is_locked ? "warn" : "ok"}`}>
                              {!u.is_active ? "Disabled" : u.is_locked ? "Locked" : "Active"}
                            </span>
                            {u.failed_login_attempts > 0 && <small>{u.failed_login_attempts} failed sign-in(s)</small>}
                          </td>
                          <td>{fmtDateTime(u.last_login_at)}</td>
                          <td>{fmtDate(u.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </Gate>
  );
}

function Section({ title, headers, rows }: { title: string; headers: [string, string][]; rows: Record<string, unknown>[] }) {
  return (
    <section className="panel">
      <h2>{title}</h2>
      {rows.length === 0 ? (
        <p className="text-sm text-slate-500">None.</p>
      ) : (
        <div className="table-scroll">
          <table className="table">
            <thead><tr>{headers.map(([, label]) => <th key={label}>{label}</th>)}</tr></thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  {headers.map(([key]) => {
                    const v = r[key];
                    const text = /(_at|_end|_until|month)$/.test(key) && v && key !== "month" ? fmtDateTime(v) : v === null || v === undefined ? "—" : String(v);
                    return <td key={key}>{text}</td>;
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function Actions({ tenantId, pending, slots }: { tenantId: number; pending: boolean; slots: Record<string, unknown>[] }) {
  const action = usePlatformAction();
  const [minutes, setMinutes] = useState(100);
  const [note, setNote] = useState("");
  const [months, setMonths] = useState(1);
  const run = async (args: Parameters<typeof action.mutateAsync>[0], confirmText?: string) => {
    if (confirmText && !window.confirm(confirmText)) return;
    try {
      toast.success((await action.mutateAsync(args)).message);
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  };
  const active = slots.filter((s) => s.status === "active");
  return (
    <section className="panel platform-actions">
      <h2>Actions</h2>
      <div className="platform-action-row">
        <div>
          <b>Signup</b>
          <p>{pending ? "Waiting for approval — calls are blocked until approved." : "Not waiting for approval."}</p>
        </div>
        <Button disabled={!pending || action.isPending} onClick={() => run({ kind: "approve", tenantId })}>Approve &amp; start trial</Button>
      </div>
      <div className="platform-action-row">
        <div>
          <b>Add minutes</b>
          <p>Paid to DigiDARA directly. Added to this month only.</p>
        </div>
        <div className="platform-inline">
          <input className="field" type="number" min={1} max={100000} value={minutes} onChange={(e) => setMinutes(Number(e.target.value))} />
          <input className="field" placeholder="Note (optional, e.g. UPI ref)" maxLength={120} value={note} onChange={(e) => setNote(e.target.value)} />
          <Button disabled={action.isPending || !(minutes > 0)} onClick={() => run({ kind: "minutes", tenantId, minutes, note }, `Add ${minutes} minutes to this workspace for this month?`)}>Add minutes</Button>
        </div>
      </div>
      <div className="platform-action-row">
        <div>
          <b>Dedicated number slot</b>
          <p>₹299/month each, paid to DigiDARA. The owner is reminded 3 days before it lapses; then the number is released.</p>
        </div>
        <div className="platform-inline">
          <select className="field" value={months} onChange={(e) => setMonths(Number(e.target.value))}>
            {[1, 2, 3, 6, 12].map((m) => <option key={m} value={m}>{m} month{m > 1 ? "s" : ""}</option>)}
          </select>
          <Button disabled={action.isPending} onClick={() => run({ kind: "grantSlot", tenantId, months }, `Grant a new number slot for ${months} month(s)?`)}>Grant new slot</Button>
        </div>
      </div>
      {active.length > 0 && (
        <div className="platform-slot-list">
          {active.map((s) => (
            <div className="platform-slot" key={String(s.id)}>
              <span>Slot #{String(s.id)} · {String(s.source)} · {s.paid_until ? `paid until ${fmtDate(s.paid_until)}` : "never expires"}</span>
              {s.source === "manual" && (
                <span className="platform-inline">
                  <Button variant="secondary" disabled={action.isPending} onClick={() => run({ kind: "renewSlot", tenantId, slotId: Number(s.id), months }, `Renew slot #${s.id} by ${months} month(s)?`)}>Renew {months} mo</Button>
                  <Button variant="ghost" disabled={action.isPending} onClick={() => run({ kind: "endSlot", tenantId, slotId: Number(s.id) }, `End slot #${s.id} now? If the workspace has more numbers than slots, its newest number is released in Plivo.`)}>End now</Button>
                </span>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

/** Test switch: this workspace's calls use Gemini Live speech-to-speech while a key is saved. */
function GeminiLiveSwitch({ tenantId, g }: { tenantId: number; g: { enabled: boolean; shared: boolean; last_four: string | null } }) {
  const action = usePlatformAction();
  const [key, setKey] = useState("");
  async function run(args: Parameters<typeof action.mutateAsync>[0]) {
    try {
      toast.success((await action.mutateAsync(args)).message);
      setKey("");
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  }
  return (
    <section className="panel">
      <h2>Gemini {g.enabled
        ? <span className="platform-pill platform-pill-ok">Own key{g.last_four ? ` · …${g.last_four}` : ""}</span>
        : g.shared
          ? <span className="platform-pill platform-pill-ok">Shared key</span>
          : <span className="platform-pill platform-pill-info">No key</span>}</h2>
      <div className="platform-action-row">
        <div>
          <b>{g.enabled || g.shared ? "Calls and AI features in this workspace run on Gemini" : "No Gemini key yet: calls fall back to the old OpenAI voice"}</b>
          <p>Every workspace runs on Gemini (Tamil and English). A key saved here is used only by this workspace; a key saved on DigiDARA's own workspace is the shared key for every workspace without its own.</p>
        </div>
        {/* 21 Nov 2026: changing a key used to mean "Remove" first, and a key
            removed but never re-saved silently sent every call back to OpenAI.
            Saving a new key now simply replaces the old one. */}
        <div className="platform-inline">
          <input className="field" type="password" autoComplete="off" placeholder={g.enabled ? "New Gemini API key (AIza…)" : "Gemini API key (AIza…)"} value={key} onChange={(e) => setKey(e.target.value)} />
          <Button disabled={action.isPending || key.trim().length < 20} onClick={() => void run({ kind: "geminiOn", tenantId, apiKey: key.trim() })}>{g.enabled ? "Replace key" : "Save key"}</Button>
          {g.enabled && (
            <Button
              variant="secondary"
              disabled={action.isPending}
              onClick={() => {
                if (window.confirm("Remove this Gemini key? Calls using it go back to the old OpenAI voice until a new key is saved.")) {
                  void run({ kind: "geminiOff", tenantId });
                }
              }}
            >
              Remove key
            </Button>
          )}
        </div>
      </div>
    </section>
  );
}

/** This period's minute allowance, counted the same way the call quota check counts it. */
function MinuteBalance({ m }: { m: PlatformMinuteBalance }) {
  const pct = m.allowance ? Math.min(100, Math.round((m.used * 100) / m.allowance)) : 0;
  return (
    <section className="panel">
      <h2>Minutes this period</h2>
      {m.unlimited ? (
        <p className="text-sm text-slate-500">Unlimited plan · {num(m.used)} minutes used since {fmtDate(m.period_start)}.</p>
      ) : (
        <>
          <p className="text-sm">
            <b>{num(m.remaining ?? 0)} minutes left</b> of {num(m.allowance ?? 0)}
            {" "}({num(m.plan_limit ?? 0)} plan{m.topup ? ` + ${num(m.topup)} top-up` : ""}) · {num(m.used)} used since {fmtDate(m.period_start)}
          </p>
          <div style={{ height: 8, borderRadius: 4, background: "rgba(127,127,127,.2)", marginTop: 8, overflow: "hidden" }}>
            <div style={{ width: `${pct}%`, height: "100%", background: pct >= 90 ? "#dc2626" : pct >= 70 ? "#d97706" : "#16a34a" }} />
          </div>
          {m.remaining === 0 && <p className="text-sm" style={{ color: "#dc2626", marginTop: 6 }}>No minutes left: new calls from this workspace are blocked until minutes are added.</p>}
        </>
      )}
    </section>
  );
}

/** Why each recent call used the tokens it did. */
function CallTokens({ calls }: { calls: PlatformCallTokens[] }) {
  const avgInstr = calls.length ? Math.round(calls.reduce((s, c) => s + c.instruction_tokens, 0) / calls.length) : 0;
  return (
    <section className="panel">
      <h2>Why tokens are used <small className="text-xs text-slate-500">last {calls.length} calls</small></h2>
      <p className="text-sm text-slate-500 mb-2">
        OpenAI bills the whole instructions (policy + campaign + knowledge base) and the conversation so far
        <b> again for every reply</b>. So text-in tokens are roughly replies x (instructions + conversation).
        {avgInstr > 0 && <> This workspace's instructions are about <b>{num(avgInstr)}</b> tokens per reply before any conversation.</>}
        {" "}Cached tokens cost about 10x less.
      </p>
      {calls.length === 0 ? (
        <p className="text-sm text-slate-500">No calls with usage recorded yet.</p>
      ) : (
        <div className="table-scroll">
          <table className="table platform-table">
            <thead>
              <tr><th>Call</th><th>When</th><th>Lang</th><th>Minutes</th><th>Caller turns</th><th>Instructions size</th><th>Text-in tokens</th><th>Per turn</th><th>Cached</th><th>All tokens</th><th>OpenAI cost</th></tr>
            </thead>
            <tbody>
              {calls.map((c) => (
                <tr key={c.id}>
                  <td>#{c.id}</td>
                  <td>{fmtDateTime(c.created_at)}</td>
                  <td>{c.language || "—"}</td>
                  <td>{c.minutes}</td>
                  <td>{num(c.caller_turns)}</td>
                  <td>{c.instruction_tokens ? num(c.instruction_tokens) : "—"}</td>
                  <td>{num(c.text_in_tokens)}</td>
                  <td>{c.tokens_per_turn === null ? "—" : num(c.tokens_per_turn)}</td>
                  <td>{c.cached_pct}%</td>
                  <td><b>{num(c.total_tokens)}</b></td>
                  <td>{inr2(c.openai_inr)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

/** Calls, minutes, tokens and cost per day (India time), last 31 days. */
function DailyUsage({ name, days }: { name: string; days: PlatformDayUsage[] }) {
  return (
    <section className="panel">
      <div className="platform-toolbar">
        <h2 style={{ marginRight: "auto" }}>Usage by day <small className="text-xs text-slate-500">last 31 days · India time</small></h2>
        <ExportButton
          disabled={!days.length}
          onClick={() => exportCsv(
            `usage-by-day-${name}`,
            ["Day", "Calls", "Minutes", "English", "Tamil", "Tokens", "OpenAI (INR)", "Voice (INR)", "Phone (INR)", "Other AI (INR)", "Total (INR)"],
            days.map((d) => [d.day, d.calls, d.minutes, d.english_calls, d.tamil_calls, d.tokens, d.openai_inr, d.voice_inr, d.telephony_inr, d.other_ai_inr, d.total_inr])
          )}
        />
      </div>
      {days.length === 0 ? (
        <p className="text-sm text-slate-500">No usage in the last 31 days.</p>
      ) : (
        <div className="table-scroll">
          <table className="table platform-table">
            <thead>
              <tr><th>Day</th><th>Calls</th><th>Minutes</th><th>English</th><th>Tamil</th><th>Tokens</th><th>OpenAI</th><th>Voice</th><th>Phone</th><th>Other AI</th><th>Total</th></tr>
            </thead>
            <tbody>
              {days.map((d) => (
                <tr key={d.day}>
                  <td>{new Date(`${d.day}T00:00:00`).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })}</td>
                  <td>{num(d.calls)}</td><td>{num(d.minutes)}</td><td>{num(d.english_calls)}</td><td>{num(d.tamil_calls)}</td>
                  <td>{num(d.tokens)}</td>
                  <td>{inr2(d.openai_inr)}</td><td>{inr2(d.voice_inr)}</td><td>{inr2(d.telephony_inr)}</td><td>{inr2(d.other_ai_inr)}</td>
                  <td><b>{inr2(d.total_inr)}</b></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

/** Close a workspace. The slug must be typed to confirm; the server refuses
 *  our own workspace, paid plans, and workspaces still holding numbers. */
function DeleteWorkspace({ tenantId, slug, name }: { tenantId: number; slug: string; name: string }) {
  const action = usePlatformAction();
  const navigate = useNavigate();
  const [typed, setTyped] = useState("");
  async function remove() {
    if (!window.confirm(`Delete "${name}"? Its users are signed out and it can no longer place calls.`)) return;
    try {
      toast.success((await action.mutateAsync({ kind: "delete", tenantId, confirmSlug: typed.trim() })).message);
      navigate("/platform/workspaces");
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  }
  return (
    <section className="panel platform-danger-zone">
      <h2>Delete workspace</h2>
      <div className="platform-action-row">
        <div>
          <b>Delete this workspace</b>
          <p>Users are signed out and blocked, and no calls can be placed. Calls, payments and usage are kept for records. Not possible for our own workspace, a paid plan, or while it holds phone numbers.</p>
        </div>
        <div className="platform-inline">
          <input className="field" placeholder={`Type ${slug} to confirm`} value={typed} onChange={(e) => setTyped(e.target.value)} />
          <Button className="platform-danger-btn" disabled={action.isPending || typed.trim() !== slug} onClick={() => void remove()}>Delete workspace</Button>
        </div>
      </div>
    </section>
  );
}

export function PlatformTenantDetailPage() {
  const id = Number(useParams().id);
  const q = usePlatformTenant(id);
  const t = q.data?.tenant;
  return (
    <Gate>
      <div className="platform-page">
        <p><Link to="/platform/workspaces" className="platform-link">← All workspaces</Link></p>
        {q.isLoading && <div className="panel empty-state">Loading…</div>}
        {q.isError && <div className="panel empty-state">Workspace not found.</div>}
        {q.data && t && (
          <>
            <header className="platform-head">
              <div>
                <h1>{String(t.name)} <small>#{String(t.id)} · {String(t.slug)}</small></h1>
                <p>Created {fmtDate(t.created_at)} · account {String(t.status)}</p>
              </div>
            </header>
            <section className="platform-stats">
              {[
                ["Subscription", String(t.subscription_status)],
                ["Plan code", String(t.plan_code)],
                ["Minute limit", t.monthly_minute_limit == null ? "none" : String(t.monthly_minute_limit)],
                ["Minutes left", q.data.minutes.unlimited ? "unlimited" : String(q.data.minutes.remaining)],
                ["Minutes used", q.data.minutes.unlimited ? String(q.data.minutes.used) : `${q.data.minutes.used} / ${q.data.minutes.allowance}`],
                ["Trial / period ends", fmtDate(t.current_period_end)],
                ["Users", String(q.data.users.length)],
                ["Campaigns", String(q.data.campaigns.length)],
                ["Customers", String(q.data.customers)],
                ["Numbers held", q.data.numbers.length ? q.data.numbers.join(", ") : "none"],
              ].map(([label, value]) => (
                <div className="platform-stat" key={label}><span>{label}</span><b>{value}</b></div>
              ))}
            </section>
            {t.status === "deleted" ? (
              <div className="platform-deleted-banner">This workspace is deleted: nobody can sign in to it and it cannot place calls. Its history is kept below.</div>
            ) : (
              <Actions tenantId={id} pending={t.subscription_status === "pending_approval"} slots={q.data.number_slots} />
            )}
            {q.data.gemini_live.available && t.status !== "deleted" && <GeminiLiveSwitch tenantId={id} g={q.data.gemini_live} />}
            <MinuteBalance m={q.data.minutes} />
            <DailyUsage name={String(t.slug)} days={q.data.usage_by_day} />
            <CallTokens calls={q.data.call_tokens} />
            <Section title="Usage by month" headers={[["month", "Month"], ["calls", "Calls"], ["minutes", "Minutes"], ["english_calls", "English"], ["tamil_calls", "Tamil"], ["openai_usd", "OpenAI (USD)"]]} rows={q.data.usage_by_month} />
            <Section title="Team" headers={[["full_name", "Name"], ["email", "Email"], ["role_code", "Role"], ["is_active", "Active"], ["last_login_at", "Last login"], ["created_at", "Added"]]} rows={q.data.users} />
            <Section title="Campaigns" headers={[["campaign_name", "Name"], ["status", "Status"], ["call_direction", "Direction"], ["created_at", "Created"]]} rows={q.data.campaigns} />
            <Section title="Recent calls" headers={[["id", "ID"], ["created_at", "When"], ["status", "Status"], ["call_direction", "Direction"], ["language", "Language"], ["duration", "Seconds"], ["qualification", "Lead"]]} rows={q.data.recent_calls} />
            <Section title="Number slots" headers={[["id", "Slot"], ["source", "Source"], ["status", "Status"], ["paid_until", "Paid until"], ["ended_at", "Ended"], ["created_at", "Created"]]} rows={q.data.number_slots} />
            <Section title="Minute top-ups" headers={[["minutes", "Minutes"], ["amount_paise", "Amount (paise)"], ["status", "Status"], ["source", "Source"], ["paid_at", "Paid"]]} rows={q.data.minute_topups} />
            <Section title="Subscriptions" headers={[["plan_code", "Plan"], ["status", "Status"], ["current_period_end", "Period end"], ["created_at", "Created"]]} rows={q.data.subscriptions} />
            {t.status !== "deleted" && <DeleteWorkspace tenantId={id} slug={String(t.slug)} name={String(t.name)} />}
          </>
        )}
      </div>
    </Gate>
  );
}
