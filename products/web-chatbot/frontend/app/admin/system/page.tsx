"use client";

import AdminShell from "../../../components/admin/AdminShell";
import { Pill } from "../../../components/admin/bits";
import { EmptyNote, Glass, ICONS, Panel, StatCard } from "../../../components/dashboard/charts";
import { fetchAdminSystem, timeAgo, useAdminData } from "../../../lib/admin";

function uptime(seconds: number): string {
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m}m`;
}

export default function AdminSystemPage() {
  const { data: s, loading, error, reload } = useAdminData(fetchAdminSystem);
  const down = s?.services.filter((x) => !x.ok).length ?? 0;

  return (
    <AdminShell
      title="System health"
      subtitle="Integrations, queues and alerts"
      loading={loading && !s}
      error={error}
      actions={<button type="button" onClick={reload} className="rounded-xl border border-line bg-surface px-3.5 py-2 text-xs font-semibold text-fg transition hover:bg-hover">Refresh</button>}
    >
      {s && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Services" icon={ICONS.bolt} value={`${s.services.length - down}/${s.services.length}`} hint={<span className={`text-[11px] font-semibold ${down ? "text-amber-500" : "text-emerald-500"}`}>{down ? `${down} not configured / down` : "All healthy"}</span>} />
            <StatCard label="Backend uptime" icon={ICONS.chat} value={uptime(s.uptime_seconds)} hint={<span className="text-[11px] text-fg-3">since last restart</span>} />
            <StatCard label="Out of credit" icon={ICONS.flame} value={s.out_of_credit_customers.toLocaleString()} hint={<span className="text-[11px] text-fg-3">{s.low_credit_customers} more running low</span>} />
            <StatCard label="Webhook events (24h)" icon={ICONS.users} value={s.webhooks_24h === null ? "—" : s.webhooks_24h.toLocaleString()} hint={<span className="text-[11px] text-fg-3">model: {s.model}</span>} />
          </div>

          <Panel title="Services & integrations" subtitle="Checks that the required keys are configured and the database answers">
            <ul className="grid gap-3 sm:grid-cols-2">
              {s.services.map((x) => (
                <li key={x.name} className="flex items-center justify-between gap-3 rounded-xl border border-line px-4 py-3">
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-semibold text-fg">{x.name}</span>
                    <span className="block truncate font-mono text-[11px] text-fg-3">{x.detail}</span>
                  </span>
                  <Pill tone={x.ok ? "emerald" : "amber"}>{x.ok ? "OK" : "Not configured"}</Pill>
                </li>
              ))}
            </ul>
          </Panel>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel title="CRM sync queue" subtitle="Captured leads waiting to be pushed to the CRM">
              {Object.keys(s.crm_outbox).length === 0 ? <EmptyNote>Nothing queued</EmptyNote> : (
                <ul className="flex flex-wrap gap-3">
                  {Object.entries(s.crm_outbox).map(([k, n]) => (
                    <li key={k} className="min-w-[110px] flex-1 rounded-xl border border-line px-4 py-3 text-center">
                      <p className="text-2xl font-black tabular-nums text-fg">{n}</p>
                      <p className="text-[11px] uppercase tracking-wider text-fg-3">{k}</p>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
            <Panel title="Failing CRM deliveries" subtitle="Most recent errors">
              {s.crm_failing.length === 0 ? <EmptyNote>No delivery errors 🎉</EmptyNote> : (
                <ul className="divide-y divide-line">
                  {s.crm_failing.map((e) => (
                    <li key={e.id} className="py-3 text-xs">
                      <p className="flex justify-between font-semibold text-fg"><span>{e.event_type}</span><span className="font-normal text-fg-3">{e.attempts} attempts · {timeAgo(e.created_at)}</span></p>
                      <p className="mt-1 truncate text-rose-500">{e.error}</p>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
          <Glass className="p-4 text-xs text-fg-3">This page only reports whether each integration is configured, never the secrets themselves.</Glass>
        </>
      )}
    </AdminShell>
  );
}
