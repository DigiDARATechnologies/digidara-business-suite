import { useMemo, useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import { PlatformTenant, usePlatformAccess, usePlatformTenant, usePlatformTenants } from "../api/platform";

const fmtDate = (v: unknown) => (v ? new Date(String(v) + (String(v).endsWith("Z") ? "" : "Z")).toLocaleDateString() : "—");
const fmtDateTime = (v: unknown) => (v ? new Date(String(v) + (String(v).endsWith("Z") ? "" : "Z")).toLocaleString() : "—");
const inr = (n: number) => `₹${Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

function statusLabel(t: PlatformTenant): { text: string; tone: string } {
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
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("all");
  const rows = useMemo(() => {
    const list = q.data?.tenants ?? [];
    const term = search.trim().toLowerCase();
    return list.filter((t) => {
      const label = statusLabel(t).text.toLowerCase();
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
                </select>
              </div>
              <div className="table-scroll">
                <table className="table platform-table">
                  <thead>
                    <tr>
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
                          <td>{t.id}</td>
                          <td><Link to={`/platform/${t.id}`} className="platform-link">{t.name}</Link><small>{t.slug}</small></td>
                          <td><span className={`platform-pill platform-pill-${st.tone}`}>{st.text}</span></td>
                          <td>{fmtDate(t.trial_or_period_end)}</td>
                          <td>{t.minutes_this_month}{allowance ? ` / ${allowance}` : " / ∞"}</td>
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

export function PlatformTenantDetailPage() {
  const id = Number(useParams().id);
  const q = usePlatformTenant(id);
  const t = q.data?.tenant;
  return (
    <Gate>
      <div className="platform-page">
        <p><Link to="/platform" className="platform-link">← All workspaces</Link></p>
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
                ["Trial / period ends", fmtDate(t.current_period_end)],
                ["Users", String(q.data.users.length)],
                ["Campaigns", String(q.data.campaigns.length)],
                ["Customers", String(q.data.customers)],
                ["Numbers held", q.data.numbers.length ? q.data.numbers.join(", ") : "none"],
              ].map(([label, value]) => (
                <div className="platform-stat" key={label}><span>{label}</span><b>{value}</b></div>
              ))}
            </section>
            <Section title="Usage by month" headers={[["month", "Month"], ["calls", "Calls"], ["minutes", "Minutes"], ["english_calls", "English"], ["tamil_calls", "Tamil"], ["openai_usd", "OpenAI (USD)"]]} rows={q.data.usage_by_month} />
            <Section title="Team" headers={[["full_name", "Name"], ["email", "Email"], ["role_code", "Role"], ["is_active", "Active"], ["last_login_at", "Last login"], ["created_at", "Added"]]} rows={q.data.users} />
            <Section title="Campaigns" headers={[["campaign_name", "Name"], ["status", "Status"], ["call_direction", "Direction"], ["created_at", "Created"]]} rows={q.data.campaigns} />
            <Section title="Recent calls" headers={[["id", "ID"], ["created_at", "When"], ["status", "Status"], ["call_direction", "Direction"], ["language", "Language"], ["duration", "Seconds"], ["qualification", "Lead"]]} rows={q.data.recent_calls} />
            <Section title="Number slots" headers={[["id", "Slot"], ["source", "Source"], ["status", "Status"], ["paid_until", "Paid until"], ["ended_at", "Ended"], ["created_at", "Created"]]} rows={q.data.number_slots} />
            <Section title="Minute top-ups" headers={[["minutes", "Minutes"], ["amount_paise", "Amount (paise)"], ["status", "Status"], ["source", "Source"], ["paid_at", "Paid"]]} rows={q.data.minute_topups} />
            <Section title="Subscriptions" headers={[["plan_code", "Plan"], ["status", "Status"], ["current_period_end", "Period end"], ["created_at", "Created"]]} rows={q.data.subscriptions} />
          </>
        )}
      </div>
    </Gate>
  );
}
