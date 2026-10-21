"use client";

import Link from "next/link";
import { useState } from "react";
import AdminShell from "../../components/admin/AdminShell";
import { Pill } from "../../components/admin/bits";
import { AreaChart, Delta, EmptyNote, HBars, ICONS, Panel, RangeSelect, StatCard, Tabs } from "../../components/dashboard/charts";
import { formatCompact } from "../../lib/billing";
import { CHANNEL_LABEL, fetchAdminOverview, fmtDate, inr, useAdminData } from "../../lib/admin";

type Metric = "signups" | "conversations" | "leads" | "tokens" | "revenue_paise";
const METRICS: { id: Metric; label: string; unit: string }[] = [
  { id: "signups", label: "Sign-ups", unit: "sign-ups" },
  { id: "conversations", label: "Conversations", unit: "conversations" },
  { id: "leads", label: "Leads", unit: "leads" },
  { id: "tokens", label: "Tokens", unit: "tokens" },
  { id: "revenue_paise", label: "Revenue", unit: "₹" },
];

const ICON_RUPEE = (
  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
    <path strokeLinecap="round" strokeLinejoin="round" d="M6 5h12M6 9h12M9 5c4 0 6 2 6 4s-2 4-6 4H6l8 6" />
  </svg>
);
const ICON_BUILDING = (
  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
    <path strokeLinecap="round" strokeLinejoin="round" d="M3 21h18M5 21V7l7-4 7 4v14M9 9h1m4 0h1M9 13h1m4 0h1M9 17h1m4 0h1" />
  </svg>
);
const ICON_PULSE = (
  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
    <path strokeLinecap="round" strokeLinejoin="round" d="M3 12h4l3-8 4 16 3-8h4" />
  </svg>
);
const ICON_BOT = (
  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
    <path strokeLinecap="round" strokeLinejoin="round" d="M12 3v3m-6 4h12a2 2 0 012 2v6a2 2 0 01-2 2H6a2 2 0 01-2-2v-6a2 2 0 012-2zm3 4h.01M15 14h.01" />
  </svg>
);

export default function AdminOverviewPage() {
  const [days, setDays] = useState(30);
  const [metric, setMetric] = useState<Metric>("conversations");
  const { data, loading, error } = useAdminData((t) => fetchAdminOverview(t, days), [days]);
  const meta = METRICS.find((m) => m.id === metric)!;

  return (
    <AdminShell
      title="Platform overview"
      subtitle="Everything happening across your SaaS"
      loading={loading && !data}
      error={error}
      actions={<RangeSelect value={days} onChange={setDays} />}
    >
      {data && (
        <>
          {(data.customers.out_of_credit > 0 || data.customers.low_credit > 0) && (
            <Link
              href="/admin/customers"
              className="flex items-center justify-between gap-3 rounded-2xl border border-amber-500/30 bg-amber-500/10 px-5 py-3 text-sm text-amber-700 transition hover:bg-amber-500/15 dark:text-amber-200"
            >
              <span>
                <strong>{data.customers.out_of_credit}</strong> customer{data.customers.out_of_credit === 1 ? "" : "s"} out of credit and{" "}
                <strong>{data.customers.low_credit}</strong> running low — good moment to reach out.
              </span>
              <span className="text-xs font-semibold">View customers →</span>
            </Link>
          )}

          {/* Money and customers first, then how the product is being used. */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label={`Revenue (${data.days}d)`}
              icon={ICON_RUPEE}
              value={inr(data.revenue_paise.period)}
              hint={<Delta current={data.revenue_paise.period} previous={data.revenue_paise.prev} />}
              spark={data.series.map((p) => Number(p.revenue_paise))}
            />
            <StatCard
              label="Total revenue"
              icon={ICON_RUPEE}
              value={inr(data.revenue_paise.total)}
              hint={<span className="text-[11px] text-fg-3">all time, after payment</span>}
            />
            <StatCard
              label="Customers"
              icon={ICON_BUILDING}
              value={data.customers.total.toLocaleString()}
              hint={<Delta current={data.customers.new} previous={data.customers.new_prev} />}
              spark={data.series.map((p) => Number(p.signups))}
            />
            <StatCard
              label="Paying customers"
              icon={ICON_PULSE}
              value={data.customers.paying.toLocaleString()}
              hint={<span className="text-[11px] text-fg-3">{data.customers.total ? Math.round((data.customers.paying / data.customers.total) * 100) : 0}% of customers have paid</span>}
            />
            <StatCard
              label="Active (last 7d)"
              icon={ICON_PULSE}
              value={data.customers.active_7d.toLocaleString()}
              hint={<span className="text-[11px] text-fg-3">{data.agents.set_up} of {data.agents.total} agents fully set up</span>}
            />
            <StatCard
              label="Conversations"
              icon={ICONS.chat}
              value={data.conversations.count.toLocaleString()}
              hint={<Delta current={data.conversations.count} previous={data.conversations.prev} />}
              spark={data.series.map((p) => Number(p.conversations))}
            />
            <StatCard
              label="Leads captured"
              icon={ICONS.users}
              value={data.leads.count.toLocaleString()}
              hint={<Delta current={data.leads.count} previous={data.leads.prev} />}
              spark={data.series.map((p) => Number(p.leads))}
            />
            <StatCard
              label="AI tokens used"
              icon={ICONS.bolt}
              value={formatCompact(data.tokens.used)}
              hint={<Delta current={data.tokens.used} previous={data.tokens.prev} />}
              spark={data.series.map((p) => Number(p.tokens))}
            />
          </div>

          <div className="grid gap-5 xl:grid-cols-3">
            <Panel
              className="xl:col-span-2"
              title="Growth & activity"
              subtitle={`Daily, last ${data.days} days`}
              action={<Tabs value={metric} onChange={setMetric} items={METRICS.map((m) => ({ id: m.id, label: m.label }))} />}
            >
              <AreaChart
                points={data.series.map((p) => ({ date: String(p.date), value: Number(p[metric]) }))}
                unit={meta.unit}
                format={metric === "tokens" ? formatCompact : metric === "revenue_paise" ? (n) => inr(n) : undefined}
              />
            </Panel>

            <Panel title="Customer journey" subtitle="How far sign-ups get, all time">
              <ul className="flex flex-col gap-4">
                {data.funnel.map((step, i) => {
                  const top = data.funnel[0]?.count || 0;
                  const pct = top ? Math.round((step.count / top) * 100) : 0;
                  const prev = i > 0 ? data.funnel[i - 1].count : 0;
                  const drop = i > 0 && prev > step.count ? prev - step.count : 0;
                  return (
                    <li key={step.key}>
                      <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
                        <span className="font-semibold text-fg">{step.label}</span>
                        <span className="tabular-nums text-fg-2"><strong className="text-fg">{step.count}</strong> · {pct}%</span>
                      </div>
                      <div className="h-2.5 overflow-hidden rounded-full bg-indigo-500/10">
                        <div className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-fuchsia-500 transition-all" style={{ width: `${pct}%` }} />
                      </div>
                      {drop > 0 && <p className="mt-1 text-[11px] text-amber-600 dark:text-amber-300">{drop} dropped off before this step</p>}
                    </li>
                  );
                })}
              </ul>
            </Panel>
          </div>

          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
            <Panel title="Customers by plan" subtitle="How the base is split">
              <HBars items={data.customers_by_plan.map((p) => ({ key: p.key, label: <span className="capitalize">{p.key}</span>, value: p.count }))} empty="No customers yet" />
              <div className="mt-6 border-t border-line pt-5">
                <p className="mb-3 text-xs font-semibold text-fg">Agents by channel</p>
                <HBars items={data.agents_by_channel.map((p) => ({ key: p.key, label: CHANNEL_LABEL[p.key] ?? p.key, value: p.count }))} empty="No agents yet" />
              </div>
            </Panel>
            <Panel title="Conversations by channel" subtitle={`Last ${data.days} days`}>
              <HBars items={data.conversations_by_channel.map((p) => ({ key: p.key, label: CHANNEL_LABEL[p.key] ?? p.key, value: p.count }))} empty="No conversations yet" />
            </Panel>
            <Panel title="Lead quality" subtitle={`${data.leads.hot} hot · ${data.leads.won} won`}>
              <HBars items={data.leads_by_score.map((p) => ({ key: p.key, label: p.key, value: p.count }))} empty="No leads yet" />
            </Panel>
            <Panel title="Lead pipeline" subtitle="By stage">
              <HBars items={data.leads_by_stage.map((p) => ({ key: p.key, label: p.key, value: p.count }))} empty="No leads yet" />
            </Panel>
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel title="Top customers by AI usage" subtitle={`Last ${data.days} days`}>
              {data.top_customers.length === 0 ? (
                <EmptyNote>No AI usage in this period</EmptyNote>
              ) : (
                <ul className="divide-y divide-line">
                  {data.top_customers.map((c, i) => (
                    <li key={c.id}>
                      <Link href={`/admin/customers/${c.id}`} className="flex items-center gap-3 py-3 transition hover:opacity-80">
                        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-500/10 text-xs font-bold text-indigo-600 dark:text-indigo-200">{i + 1}</span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-semibold text-fg">{c.name}</span>
                          <span className="block truncate text-xs text-fg-3">{c.owner_email ?? "—"}</span>
                        </span>
                        <span className="text-sm font-semibold tabular-nums text-fg">{formatCompact(c.tokens)}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>

            <Panel title="Newest customers" subtitle="Latest sign-ups" action={<Link href="/admin/customers" className="text-xs font-semibold text-indigo-500 hover:text-indigo-400">View all →</Link>}>
              {data.recent_signups.length === 0 ? (
                <EmptyNote>No customers yet</EmptyNote>
              ) : (
                <ul className="divide-y divide-line">
                  {data.recent_signups.map((c) => (
                    <li key={c.id}>
                      <Link href={`/admin/customers/${c.id}`} className="flex items-center gap-3 py-3 transition hover:opacity-80">
                        <span className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-sm font-bold text-white">
                          {c.name.charAt(0).toUpperCase()}
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-semibold text-fg">{c.name}</span>
                          <span className="block truncate text-xs text-fg-3">{c.owner_email ?? "—"}</span>
                        </span>
                        <span className="text-right">
                          <Pill tone="slate">{c.plan}</Pill>
                          <span className="block text-[11px] text-fg-3">{fmtDate(c.created_at)}</span>
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </>
      )}
    </AdminShell>
  );
}
