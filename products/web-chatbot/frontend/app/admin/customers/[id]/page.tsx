"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import AdminShell from "../../../../components/admin/AdminShell";
import { Pill, StatusBadge, Table, TxBadge, td } from "../../../../components/admin/bits";
import { AreaChart, EmptyNote, Glass, HBars, ICONS, Panel, StatCard, Tabs } from "../../../../components/dashboard/charts";
import { ChannelIcon } from "../../../../components/ui";
import { formatCompact } from "../../../../lib/billing";
import { CHANNEL_LABEL, fetchAdminCustomer, fmtDate, inr, timeAgo, useAdminData } from "../../../../lib/admin";

type Metric = "conversations" | "leads" | "tokens";

const ICON_RUPEE = (
  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
    <path strokeLinecap="round" strokeLinejoin="round" d="M6 5h12M6 9h12M9 5c4 0 6 2 6 4s-2 4-6 4H6l8 6" />
  </svg>
);

export default function AdminCustomerPage() {
  const { id } = useParams<{ id: string }>();
  const { data: c, loading, error } = useAdminData((t) => fetchAdminCustomer(t, id), [id]);
  const [metric, setMetric] = useState<Metric>("conversations");

  return (
    <AdminShell
      title={c?.name ?? "Customer"}
      subtitle={c ? `Customer since ${fmtDate(c.created_at)} · last active ${timeAgo(c.last_active)}` : undefined}
      loading={loading}
      error={error}
      actions={<Link href="/admin/customers" className="rounded-xl border border-line bg-surface px-3.5 py-2 text-xs font-semibold text-fg transition hover:bg-hover">← All customers</Link>}
    >
      {c && (
        <>
          <Glass className="flex flex-wrap items-center gap-4 p-5">
            <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-2xl font-black text-white">
              {c.name.charAt(0).toUpperCase()}
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-xl font-bold text-fg">{c.name}</h2>
                <StatusBadge status={c.status} />
                <Pill tone="slate">{c.plan} plan</Pill>
              </div>
              <p className="mt-1 text-sm text-fg-3">{c.users.map((u) => `${u.email} (${u.role})`).join(" · ") || "No users"}</p>
            </div>
            <div className="text-right">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-fg-3">Token balance</p>
              <p className={`text-2xl font-black tabular-nums ${c.token_balance <= 0 ? "text-rose-500" : "text-fg"}`}>{formatCompact(c.token_balance)}</p>
            </div>
          </Glass>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <StatCard label="Conversations" icon={ICONS.chat} value={c.totals.conversations.toLocaleString()} hint={<span className="text-[11px] text-fg-3">{c.totals.handoffs} human handoff{c.totals.handoffs === 1 ? "" : "s"}</span>} />
            <StatCard label="Messages" icon={ICONS.chat} value={c.totals.messages.toLocaleString()} />
            <StatCard label="Leads" icon={ICONS.users} value={c.totals.leads.toLocaleString()} />
            <StatCard label="Tokens used" icon={ICONS.bolt} value={formatCompact(c.totals.tokens_used)} />
            <StatCard label="Revenue" icon={ICON_RUPEE} value={inr(c.totals.revenue_paise)} hint={<span className="text-[11px] text-fg-3">lifetime paid</span>} />
          </div>

          <div className="grid gap-5 xl:grid-cols-3">
            <Panel
              className="xl:col-span-2"
              title="Last 30 days"
              action={
                <Tabs
                  value={metric}
                  onChange={setMetric}
                  items={[{ id: "conversations", label: "Conversations" }, { id: "leads", label: "Leads" }, { id: "tokens", label: "Tokens" }]}
                />
              }
            >
              <AreaChart
                points={c.series.map((p) => ({ date: String(p.date), value: Number(p[metric]) }))}
                unit={metric}
                format={metric === "tokens" ? formatCompact : undefined}
              />
            </Panel>
            <Panel title="Leads" subtitle="Quality and pipeline">
              <HBars items={c.leads_by_score.map((p) => ({ key: p.key, label: p.key, value: p.count }))} empty="No leads yet" />
              <div className="mt-6 border-t border-line pt-5">
                <HBars items={c.leads_by_stage.map((p) => ({ key: p.key, label: p.key, value: p.count }))} empty="No pipeline yet" />
              </div>
            </Panel>
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <Panel title="Agents" subtitle={`${c.agents.length} configured`}>
              {c.agents.length === 0 ? <EmptyNote>No agents created yet</EmptyNote> : (
                <ul className="divide-y divide-line">
                  {c.agents.map((a) => (
                    <li key={a.id} className="flex items-center gap-3 py-3">
                      <ChannelIcon channel={a.channel} className="h-8 w-8" />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-semibold text-fg">{a.name.trim()}</span>
                        <span className="block text-xs text-fg-3">{CHANNEL_LABEL[a.channel] ?? a.channel} · {a.tone} · {a.knowledge_sources} knowledge source{a.knowledge_sources === 1 ? "" : "s"}</span>
                      </span>
                      <span className="text-right text-xs">
                        <span className="block font-semibold tabular-nums text-fg">{a.conversations} chats</span>
                        <Pill tone={a.setup_completed ? "emerald" : "amber"}>{a.setup_completed ? "Set up" : "Setup pending"}</Pill>
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>

            <Panel title="Connected accounts" subtitle="WhatsApp, Messenger and Instagram links">
              {c.connections.length === 0 ? <EmptyNote>No external channels connected</EmptyNote> : (
                <ul className="divide-y divide-line">
                  {c.connections.map((k) => (
                    <li key={k.channel + k.label} className="flex items-center gap-3 py-3">
                      <ChannelIcon channel={k.channel} className="h-8 w-8" />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-semibold text-fg">{k.label}</span>
                        <span className="block text-xs text-fg-3">{CHANNEL_LABEL[k.channel]} · connected {fmtDate(k.connected_at)}</span>
                      </span>
                      <Pill tone="emerald">Live</Pill>
                    </li>
                  ))}
                </ul>
              )}
              <p className="mt-4 border-t border-line pt-3 text-[11px] text-fg-3">Widget key: <code className="font-mono">{c.widget_key}</code></p>
            </Panel>
          </div>

          <Glass>
            <div className="border-b border-line px-5 py-4"><h3 className="text-sm font-semibold text-fg">Recent leads</h3></div>
            <Table head={["Name", "Contact", "Channel", "Score", "Stage", "Captured"]} empty={c.recent_leads.length === 0 ? "No leads captured yet." : undefined}>
              {c.recent_leads.map((l) => (
                <tr key={l.id}>
                  <td className={`${td} font-semibold text-fg`}>{l.name || "Unknown"}</td>
                  <td className={td}>{[l.email, l.phone].filter(Boolean).join(" · ") || "—"}</td>
                  <td className={td}>{CHANNEL_LABEL[l.channel] ?? l.channel}</td>
                  <td className={td}>{l.lead_score ? <Pill tone={l.lead_score === "Hot" ? "rose" : l.lead_score === "Warm" ? "amber" : "slate"}>{l.lead_score}</Pill> : "—"}</td>
                  <td className={td}>{l.stage}</td>
                  <td className={`${td} text-fg-3`}>{timeAgo(l.created_at)}</td>
                </tr>
              ))}
            </Table>
          </Glass>

          <Glass>
            <div className="border-b border-line px-5 py-4"><h3 className="text-sm font-semibold text-fg">Billing history</h3></div>
            <Table head={["Date", "Pack", "Tokens", "Amount", "Status"]} empty={c.transactions.length === 0 ? "No purchases yet — running on the free trial." : undefined}>
              {c.transactions.map((t) => (
                <tr key={t.id}>
                  <td className={td}>{fmtDate(t.paid_at ?? t.created_at)}</td>
                  <td className={`${td} capitalize`}>{t.pack_id}</td>
                  <td className={`${td} tabular-nums`}>{formatCompact(t.tokens)}</td>
                  <td className={`${td} font-semibold tabular-nums text-fg`}>{inr(t.amount_paise)}</td>
                  <td className={td}><TxBadge status={t.status} /></td>
                </tr>
              ))}
            </Table>
          </Glass>
        </>
      )}
    </AdminShell>
  );
}
