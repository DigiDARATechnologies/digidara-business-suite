"use client";

import { useEffect, useState } from "react";
import { ChannelIcon, Spinner } from "../../components/ui";
import { AreaChart, Delta, EmptyNote, Glass, HBars, ICONS, Panel, RangeSelect, Ring, StatCard, Tabs } from "../../components/dashboard/charts";
import { formatCompact } from "../../lib/billing";
import { fetchOverview, Overview } from "../../lib/overview";

const CHANNEL_LABEL: Record<string, string> = {
  website: "Website",
  whatsapp: "WhatsApp",
  messenger: "Messenger",
  instagram: "Instagram",
  test: "Dashboard test",
};

type Metric = "conversations" | "leads" | "tokens";
const METRICS: { id: Metric; label: string; unit: string }[] = [
  { id: "conversations", label: "Conversations", unit: "conversations" },
  { id: "leads", label: "Leads", unit: "leads" },
  { id: "tokens", label: "Tokens", unit: "tokens" },
];

function timeAgo(iso: string): string {
  const mins = Math.max(0, Math.round((Date.now() - new Date(iso + "Z").getTime()) / 60000));
  if (mins < 60) return `${mins}m ago`;
  if (mins < 1440) return `${Math.round(mins / 60)}h ago`;
  return `${Math.round(mins / 1440)}d ago`;
}

function greeting(): string {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}

const SCORE_STYLE: Record<string, string> = {
  Hot: "bg-rose-500/15 text-rose-700 ring-rose-500/30 dark:text-rose-300 dark:ring-rose-400/30",
  Warm: "bg-amber-500/15 text-amber-800 ring-amber-500/30 dark:text-amber-300 dark:ring-amber-400/30",
  Cold: "bg-sky-500/15 text-sky-800 ring-sky-500/30 dark:text-sky-300 dark:ring-sky-400/30",
};

export default function OverviewView({
  token,
  email,
  refreshKey,
  onOpenBilling,
}: {
  token: string | null;
  email: string | undefined;
  refreshKey: number;
  onOpenBilling: () => void;
}) {
  const [days, setDays] = useState(30);
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [metric, setMetric] = useState<Metric>("conversations");

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    setError(null);
    fetchOverview(token, days)
      .then((d) => !cancelled && setData(d))
      .catch((e) => !cancelled && setError(e instanceof Error ? e.message : "Failed to load"));
    return () => {
      cancelled = true;
    };
  }, [token, days, refreshKey]);

  if (error) return <p className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-700 dark:text-rose-300">{error}</p>;
  if (!data) {
    return (
      <div className="flex flex-1 items-center justify-center py-24 text-indigo-500 dark:text-indigo-300">
        <Spinner className="h-6 w-6" />
      </div>
    );
  }

  const unlimited = Boolean(data.unlimited);
  const out = !unlimited && data.balance_tokens <= 0;
  const low = !out && data.days_of_credit_left !== null && data.days_of_credit_left <= 7;
  // balance_tokens = AI replies left this month (plan + packs)
  const remainingPct = unlimited ? 100 : data.balance_tokens + data.ai_replies > 0 ? (Math.max(0, data.balance_tokens) / (Math.max(0, data.balance_tokens) + data.ai_replies)) * 100 : 100;
  const meta = METRICS.find((m) => m.id === metric)!;
  const points = data.series.map((p) => ({ date: p.date, value: p[metric] }));
  const hasData = data.conversations + data.leads + data.tokens_used > 0;
  const name = (email ?? "").split("@")[0];

  return (
    <div className="flex flex-col gap-5">
      {/* ── Hero ── */}
      <Glass className="hero-surface p-6 sm:p-8">
        <div aria-hidden className="pointer-events-none absolute -right-20 -top-24 h-72 w-72 rounded-full bg-fuchsia-500/20 blur-[90px] dark:bg-fuchsia-500/25" />
        <div aria-hidden className="pointer-events-none absolute -bottom-28 left-1/3 h-64 w-64 rounded-full bg-indigo-500/15 blur-[90px] dark:bg-indigo-500/25" />
        <div className="relative flex flex-col items-start gap-6 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-6">
            <Ring percent={remainingPct}>
              <span className="text-[10px] font-semibold uppercase tracking-wider text-fg-3">AI replies</span>
              <span className={`text-2xl font-black tabular-nums ${out ? "text-rose-600 dark:text-rose-300" : "text-fg"}`}>
                {unlimited ? "∞" : out ? "0" : formatCompact(data.balance_tokens)}
              </span>
              <span className="text-[10px] text-fg-3">{unlimited ? "unlimited" : "left this month"}</span>
            </Ring>
            <div>
              <p className="text-xs font-medium text-indigo-700 dark:text-indigo-200">{greeting()}{name ? `, ${name}` : ""} 👋</p>
              <h2 className="mt-1 text-2xl font-black tracking-tight text-fg sm:text-3xl">
                {out
                  ? "Your agents are paused"
                  : hasData
                    ? `${data.conversations.toLocaleString()} conversations, ${data.leads.toLocaleString()} new leads`
                    : "Your workspace is ready"}
              </h2>
              <p className="mt-1.5 max-w-md text-sm text-fg-2">
                {out
                  ? "You've used all your AI replies. Leads are still captured, but no AI replies go out until you buy a reply pack or upgrade."
                  : low
                    ? `AI replies are running low — about ${data.days_of_credit_left} day${data.days_of_credit_left === 1 ? "" : "s"} left at your current pace.`
                    : hasData
                      ? `In the last ${data.days} days. ${data.days_of_credit_left !== null ? `Credits should last ~${data.days_of_credit_left} more days.` : ""}`
                      : "Create an agent, connect a channel and send a test message — live numbers will appear here."}
              </p>
            </div>
          </div>
          <button
            onClick={onOpenBilling}
            className="shrink-0 rounded-xl bg-gradient-to-r from-indigo-500 to-fuchsia-600 px-5 py-2.5 text-sm font-bold text-white shadow-lg shadow-indigo-500/30 transition hover:-translate-y-px hover:shadow-indigo-500/50"
          >
            {out || low ? "Add credits" : "Manage billing"}
          </button>
        </div>
      </Glass>

      <div className="flex items-center justify-between">
        <p className="text-xs text-fg-3">Showing the last {data.days} days · compared with the {data.days} days before</p>
        <RangeSelect value={days} onChange={setDays} />
      </div>

      {/* ── KPIs ── */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Conversations"
          icon={ICONS.chat}
          value={data.conversations.toLocaleString()}
          hint={<Delta current={data.conversations} previous={data.conversations_prev} />}
          spark={data.series.map((p) => p.conversations)}
        />
        <StatCard
          label="Leads captured"
          icon={ICONS.users}
          value={data.leads.toLocaleString()}
          hint={<Delta current={data.leads} previous={data.leads_prev} />}
          spark={data.series.map((p) => p.leads)}
        />
        <StatCard
          label="Hot leads"
          icon={ICONS.flame}
          value={data.hot_leads.toLocaleString()}
          hint={<span className="text-[11px] text-fg-3">{data.conversion_rate}% of all leads won</span>}
        />
        <StatCard
          label="Tokens used"
          icon={ICONS.bolt}
          value={formatCompact(data.tokens_used)}
          hint={<Delta current={data.tokens_used} previous={data.tokens_used_prev} />}
          spark={data.series.map((p) => p.tokens)}
        />
      </div>

      {/* ── Activity + pipeline ── */}
      <div className="grid gap-5 xl:grid-cols-3">
        <Panel
          className="xl:col-span-2"
          title="Activity over time"
          subtitle="One point per day (UTC)"
          action={<Tabs value={metric} onChange={setMetric} items={METRICS.map((m) => ({ id: m.id, label: m.label }))} />}
        >
          <AreaChart points={points} unit={meta.unit} format={metric === "tokens" ? formatCompact : undefined} />
        </Panel>
        <Panel title="Lead pipeline" subtitle="All leads by stage">
          <HBars items={data.leads_by_stage.map((s) => ({ key: s.key, label: s.key, value: s.count }))} empty="No leads yet" />
        </Panel>
      </div>

      {/* ── Quality, channels, latest ── */}
      <div className="grid gap-5 lg:grid-cols-3">
        <Panel title="Lead quality" subtitle="AI-scored purchase intent">
          <HBars
            items={data.leads_by_score.map((s) => ({ key: s.key, label: s.key, value: s.count }))}
            empty="Scores appear once visitors chat"
          />
        </Panel>
        <Panel title="Channels" subtitle={`Conversations, last ${data.days} days`}>
          <HBars
            items={data.conversations_by_channel.map((c) => ({
              key: c.key,
              label: (
                <>
                  <ChannelIcon channel={c.key} className="h-4 w-4 shrink-0" />
                  {CHANNEL_LABEL[c.key] ?? c.key}
                </>
              ),
              value: c.count,
            }))}
            empty="No conversations yet"
          />
        </Panel>
        <Panel title="Latest leads">
          {data.recent_leads.length === 0 ? (
            <EmptyNote>No leads yet</EmptyNote>
          ) : (
            <ul className="flex flex-col gap-1">
              {data.recent_leads.map((l) => (
                <li key={l.id} className="flex items-center gap-3 rounded-xl px-2 py-2 transition hover:bg-hover">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-hover ring-1 ring-line">
                    <ChannelIcon channel={l.channel} className="h-5 w-5" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-semibold text-fg">{l.name || "Unnamed visitor"}</span>
                    <span className="block text-[11px] text-fg-3">
                      {l.stage} · {timeAgo(l.created_at)}
                    </span>
                  </span>
                  {l.lead_score && (
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ring-1 ring-inset ${SCORE_STYLE[l.lead_score] ?? ""}`}>
                      {l.lead_score}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>

      {/* ── Agents ── */}
      <Panel title="Agent performance" subtitle={`Last ${data.days} days`}>
        {data.agents.length === 0 ? (
          <EmptyNote>No agents yet — create one from a channel in the sidebar.</EmptyNote>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-left text-sm">
              <thead className="text-[10px] uppercase tracking-wider text-fg-3">
                <tr>
                  <th className="pb-3 font-semibold">Agent</th>
                  <th className="pb-3 text-right font-semibold">Conversations</th>
                  <th className="pb-3 text-right font-semibold">Leads</th>
                  <th className="pb-3 text-right font-semibold">AI replies</th>
                  <th className="pb-3 text-right font-semibold">Tokens</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.agents.map((a) => (
                  <tr key={a.agent_id} className="transition hover:bg-hover">
                    <td className="py-3">
                      <span className="flex items-center gap-3 font-semibold text-fg">
                        <ChannelIcon channel={a.channel} className="h-5 w-5 shrink-0" />
                        <span>
                          {a.agent_name}
                          <span className="block text-[11px] font-normal capitalize text-fg-3">{a.channel}</span>
                        </span>
                      </span>
                    </td>
                    <td className="py-3 text-right tabular-nums text-fg-2">{a.conversations.toLocaleString()}</td>
                    <td className="py-3 text-right tabular-nums text-fg-2">{a.leads.toLocaleString()}</td>
                    <td className="py-3 text-right tabular-nums text-fg-2">{a.ai_replies.toLocaleString()}</td>
                    <td className="py-3 text-right font-bold tabular-nums text-fg">{formatCompact(a.total_tokens)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
