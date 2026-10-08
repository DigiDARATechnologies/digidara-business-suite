"use client";

import Link from "next/link";
import { useState } from "react";
import AdminShell from "../../../components/admin/AdminShell";
import { Pill } from "../../../components/admin/bits";
import { AreaChart, Delta, HBars, ICONS, Panel, RangeSelect, StatCard, Tabs } from "../../../components/dashboard/charts";
import { formatCompact } from "../../../lib/billing";
import { CHANNEL_LABEL, fetchAdminUsage, useAdminData } from "../../../lib/admin";

type Metric = "tokens" | "calls";

export default function AdminUsagePage() {
  const [days, setDays] = useState(30);
  const [metric, setMetric] = useState<Metric>("tokens");
  const { data: u, loading, error } = useAdminData((t) => fetchAdminUsage(t, days), [days]);

  return (
    <AdminShell title="AI usage" subtitle="Token consumption across every customer" loading={loading && !u} error={error} actions={<RangeSelect value={days} onChange={setDays} />}>
      {u && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label={`Tokens (${u.days}d)`} icon={ICONS.bolt} value={formatCompact(u.tokens)} hint={<Delta current={u.tokens} previous={u.tokens_prev} />} spark={u.series.map((p) => Number(p.tokens))} />
            <StatCard label="AI calls" icon={ICONS.chat} value={u.ai_calls.toLocaleString()} hint={<span className="text-[11px] text-fg-3">{u.avg_tokens_per_call.toLocaleString()} tokens / call</span>} spark={u.series.map((p) => Number(p.calls))} />
            <StatCard label="Input vs output" icon={ICONS.bolt} value={formatCompact(u.input_tokens)} hint={<span className="text-[11px] text-fg-3">{formatCompact(u.output_tokens)} output tokens</span>} />
            <StatCard label="Credit in circulation" icon={ICONS.users} value={formatCompact(u.tokens_in_circulation)} hint={<span className="text-[11px] text-fg-3">unspent customer tokens</span>} />
          </div>

          <div className="grid gap-5 xl:grid-cols-3">
            <Panel
              className="xl:col-span-2"
              title="Usage over time"
              subtitle={`Daily, last ${u.days} days`}
              action={<Tabs value={metric} onChange={setMetric} items={[{ id: "tokens", label: "Tokens" }, { id: "calls", label: "AI calls" }]} />}
            >
              <AreaChart points={u.series.map((p) => ({ date: String(p.date), value: Number(p[metric]) }))} unit={metric === "tokens" ? "tokens" : "calls"} format={metric === "tokens" ? formatCompact : undefined} />
            </Panel>
            <Panel title="Model & channels" subtitle="Where the tokens go">
              <p className="mb-4 flex items-center gap-2 text-xs text-fg-3">Active model <Pill tone="indigo">{u.model}</Pill></p>
              <HBars items={u.by_channel.map((p) => ({ key: p.key, label: CHANNEL_LABEL[p.key] ?? p.key, value: p.count }))} empty="No usage yet" />
            </Panel>
          </div>

          <Panel title="Heaviest customers" subtitle={`Top ${u.top_customers.length} by tokens, last ${u.days} days`}>
            <HBars
              items={u.top_customers.map((c) => ({
                key: c.id,
                label: <Link href={`/admin/customers/${c.id}`} className="font-semibold text-fg hover:text-indigo-500">{c.name} <span className="font-normal text-fg-3">· {c.calls} calls</span></Link>,
                value: c.tokens,
              }))}
              empty="No usage in this period"
            />
          </Panel>
        </>
      )}
    </AdminShell>
  );
}
