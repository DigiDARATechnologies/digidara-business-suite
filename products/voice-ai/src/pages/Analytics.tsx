import {
  ArrowDownRight, ArrowUpRight, BarChart3, CalendarDays, ChevronRight, Clock3, Download, Filter, Headphones, IndianRupee,
  Lightbulb, Megaphone, Phone, Target, Users, X, type LucideIcon,
} from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { useCallLogs } from "../api/calls";
import { useCampaigns } from "../api/campaigns";
import { useCustomers } from "../api/customers";
import { Skeleton } from "../components/ui/Skeleton";
import { Empty, PageHeader, UxCard, downloadCsv, initials, isAnswered, isQualified, parseDate } from "../components/ux/Ux";
import type { CallLog } from "../types";
import { formatDuration } from "../utils/formatDuration";
import { normalizedStatus } from "../utils/statusBadge";
import "./Analytics.css";

/* ------------------------------------------------------------------ helpers */

type Range = "7" | "30" | "90" | "all" | "custom";
const DAY = 86_400_000;
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const C = { blue: "#2f80ed", violet: "#6d3ff0", green: "#13a06a", amber: "#d9930d", rose: "#e5485f", teal: "#0f9c8c", gray: "#a3a9b8" };
const TIERS: Array<{ key: string; label: string; color: string }> = [
  { key: "hot", label: "Hot", color: C.rose },
  { key: "warm", label: "Warm", color: C.amber },
  { key: "cold", label: "Cold", color: C.blue },
  { key: "unqualified", label: "Unqualified", color: C.gray },
];
const DURATION_BUCKETS: Array<{ label: string; min: number; max: number }> = [
  { label: "< 15s", min: 0, max: 15 },
  { label: "15–30s", min: 15, max: 30 },
  { label: "30–60s", min: 30, max: 60 },
  { label: "1–2 min", min: 60, max: 120 },
  { label: "2–5 min", min: 120, max: 300 },
  { label: "5 min +", min: 300, max: Infinity },
];

const fmt = (n: number) => Math.round(n).toLocaleString("en-IN");
const pct = (n: number, d: number) => (d ? (n * 100) / d : 0);
const rupees = (n: number) => `₹${n.toLocaleString("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: n < 100 ? 2 : 0 })}`;
const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
const weekdayIndex = (d: Date) => (d.getDay() + 6) % 7; // Monday = 0
const cost = (c: CallLog) => Number(c.estimated_total_inr || 0);
const engaged = (c: CallLog) => isAnswered(c) && Number(c.duration || 0) >= 30;
const langOf = (c: CallLog) => (c.language ? c.language.charAt(0).toUpperCase() + c.language.slice(1).toLowerCase() : "Unknown");

interface Metrics { calls: number; answered: number; qualified: number; answerRate: number; conversion: number; avgTalk: number; spend: number; costPerQualified: number }

function metricsOf(list: CallLog[]): Metrics {
  const answered = list.filter(isAnswered);
  const qualified = list.filter(isQualified).length;
  const spend = list.reduce((t, c) => t + cost(c), 0);
  return {
    calls: list.length,
    answered: answered.length,
    qualified,
    answerRate: pct(answered.length, list.length),
    conversion: pct(qualified, list.length),
    avgTalk: answered.length ? answered.reduce((t, c) => t + Number(c.duration || 0), 0) / answered.length : 0,
    spend,
    costPerQualified: qualified ? spend / qualified : 0,
  };
}

/** [start, end) of the selected window, or null for all time. */
function windowOf(range: Range, from: string, to: string): [Date, Date] | null {
  const tomorrow = new Date(startOfDay(new Date()).getTime() + DAY);
  if (range === "all") return null;
  if (range === "custom") {
    if (!from || !to) return null;
    return [new Date(`${from}T00:00:00`), new Date(new Date(`${to}T00:00:00`).getTime() + DAY)];
  }
  return [new Date(tomorrow.getTime() - Number(range) * DAY), tomorrow];
}

/* ------------------------------------------------------------------ small pieces */

function Delta({ now, before, invert = false, suffix = "%" }: { now: number; before: number | null; invert?: boolean; suffix?: string }) {
  if (before === null) return null;
  if (!before && !now) return <span className="an-delta flat">no change</span>;
  // Nothing to compare with: a percentage change would be meaningless.
  if (!before) return <span className="an-delta flat">No data last period</span>;
  const change = ((now - before) / before) * 100;
  const up = change >= 0;
  const good = invert ? !up : up;
  if (Math.abs(change) < 0.5) return <span className="an-delta flat">no change</span>;
  return (
    <span className={`an-delta ${good ? "good" : "bad"}`}>
      {up ? <ArrowUpRight size={13} /> : <ArrowDownRight size={13} />}
      {Math.abs(change).toFixed(change < 10 && change > -10 ? 1 : 0)}{suffix} vs previous
    </span>
  );
}

function Stat({ icon: Icon, tone, label, value, delta }: { icon: LucideIcon; tone: string; label: string; value: string; delta?: React.ReactNode }) {
  return (
    <article className="an-stat">
      <div className="an-stat-top"><span className={`an-stat-icon tone-${tone}`}><Icon size={17} /></span><small>{label}</small></div>
      <strong>{value}</strong>
      {delta}
    </article>
  );
}

const tooltipStyle = { borderRadius: 10, border: "1px solid var(--line)", background: "var(--surface)", color: "var(--ink)", fontSize: 13 };

/* ------------------------------------------------------------------ page */

interface Drill { title: string; subtitle: string; calls: CallLog[] }

export function Analytics() {
  const navigate = useNavigate();
  const logsQ = useCallLogs(false);
  const campaignsQ = useCampaigns();
  const customersQ = useCustomers();

  const [range, setRange] = useState<Range>("30");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [campaign, setCampaign] = useState("all");
  const [language, setLanguage] = useState("all");
  const [direction, setDirection] = useState("all");
  const [sort, setSort] = useState<{ key: string; dir: 1 | -1 }>({ key: "calls", dir: -1 });
  const [drill, setDrill] = useState<Drill | null>(null);

  const logs = logsQ.data || [];
  const campaignName = useMemo(() => new Map((campaignsQ.data || []).map((c) => [c.id, c.campaign_name])), [campaignsQ.data]);
  const customerName = useMemo(() => new Map((customersQ.data || []).map((c) => [c.id, c.name])), [customersQ.data]);
  const languages = useMemo(() => [...new Set(logs.map(langOf))].sort(), [logs]);

  const win = windowOf(range, from, to);
  const matchesFilters = (c: CallLog) =>
    (campaign === "all" || String(c.campaign_id) === campaign) &&
    (language === "all" || langOf(c) === language) &&
    (direction === "all" || (c.call_direction || "") === direction);

  const { current, previous } = useMemo(() => {
    const scoped = logs.filter(matchesFilters);
    if (!win) return { current: scoped, previous: null as CallLog[] | null };
    const [a, b] = win;
    const span = b.getTime() - a.getTime();
    const inside = (c: CallLog, s: number, e: number) => { const t = parseDate(c.created_at)?.getTime() ?? NaN; return t >= s && t < e; };
    return {
      current: scoped.filter((c) => inside(c, a.getTime(), b.getTime())),
      previous: scoped.filter((c) => inside(c, a.getTime() - span, a.getTime())),
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [logs, range, from, to, campaign, language, direction]);

  const m = metricsOf(current);
  const p = previous ? metricsOf(previous) : null;

  /* --------------------------- trend (day or week buckets) */
  const trend = useMemo(() => {
    const times = current.map((c) => parseDate(c.created_at)?.getTime()).filter((t): t is number => t !== undefined);
    const start = win ? win[0] : times.length ? startOfDay(new Date(Math.min(...times))) : startOfDay(new Date());
    const end = win ? win[1] : new Date(startOfDay(new Date()).getTime() + DAY);
    const days = Math.max(1, Math.round((end.getTime() - start.getTime()) / DAY));
    const weekly = days > 45;
    const step = weekly ? 7 * DAY : DAY;
    const first = weekly ? new Date(start.getTime() - weekdayIndex(start) * DAY) : start;
    const buckets: Array<{ label: string; start: number; end: number; answered: number; missed: number; qualified: number; calls: CallLog[] }> = [];
    for (let t = first.getTime(); t < end.getTime(); t += step) {
      const d = new Date(t);
      buckets.push({ label: (weekly ? "Wk " : "") + d.toLocaleDateString("en-IN", { day: "numeric", month: "short" }), start: t, end: t + step, answered: 0, missed: 0, qualified: 0, calls: [] });
    }
    current.forEach((c) => {
      const t = parseDate(c.created_at)?.getTime();
      if (t === undefined) return;
      const b = buckets.find((x) => t >= x.start && t < x.end);
      if (!b) return;
      b.calls.push(c);
      if (isAnswered(c)) b.answered += 1; else b.missed += 1;
      if (isQualified(c)) b.qualified += 1;
    });
    return { buckets, weekly };
  }, [current, range, from, to]); // eslint-disable-line react-hooks/exhaustive-deps

  /* --------------------------- funnel */
  const funnelSteps = [
    { label: "Calls placed", calls: current },
    { label: "Answered", calls: current.filter(isAnswered) },
    { label: "Engaged 30s+", calls: current.filter(engaged) },
    { label: "Qualified", calls: current.filter(isQualified) },
    { label: "Hot leads", calls: current.filter((c) => c.qualification === "hot") },
  ];

  /* --------------------------- lead mix */
  const rated = current.filter(isAnswered);
  const mix = TIERS.map((t) => ({ ...t, calls: rated.filter((c) => (t.key === "unqualified" ? !c.qualification || c.qualification === "unqualified" : c.qualification === t.key)) }))
    .map((t) => ({ ...t, value: t.calls.length }));

  /* --------------------------- heatmap (weekday x hour) */
  const heat = useMemo(() => {
    const cells = new Map<string, CallLog[]>();
    const hours = new Set<number>();
    current.forEach((c) => {
      const d = parseDate(c.created_at);
      if (!d) return;
      const k = `${weekdayIndex(d)}-${d.getHours()}`;
      hours.add(d.getHours());
      cells.set(k, [...(cells.get(k) || []), c]);
    });
    const lo = Math.min(9, ...hours), hi = Math.max(20, ...hours);
    const hourList = Array.from({ length: hi - lo + 1 }, (_, i) => lo + i);
    const maxCalls = Math.max(1, ...[...cells.values()].map((v) => v.length));
    return { cells, hourList, maxCalls };
  }, [current]);

  /* --------------------------- talk time distribution */
  const durations = DURATION_BUCKETS.map((b) => {
    const calls = rated.filter((c) => { const s = Number(c.duration || 0); return s >= b.min && s < b.max; });
    return { label: b.label, value: calls.length, calls };
  });

  /* --------------------------- language */
  const langPerf = languages.map((l) => {
    const list = current.filter((c) => langOf(c) === l);
    const mm = metricsOf(list);
    return { label: l, calls: list.length, "Answer rate": +mm.answerRate.toFixed(1), Conversion: +mm.conversion.toFixed(1), list };
  }).filter((x) => x.calls > 0);

  /* --------------------------- outcomes */
  const outcomeMap = new Map<string, CallLog[]>();
  current.forEach((c) => { const s = normalizedStatus(c.status, c.call_status) || "unknown"; outcomeMap.set(s, [...(outcomeMap.get(s) || []), c]); });
  const outcomes = [...outcomeMap.entries()].map(([label, calls]) => ({ label: label.replace(/[-_]/g, " "), value: calls.length, calls })).sort((a, b) => b.value - a.value).slice(0, 7);

  /* --------------------------- campaigns */
  const campaignRows = useMemo(() => {
    const map = new Map<number | null, CallLog[]>();
    current.forEach((c) => map.set(c.campaign_id ?? null, [...(map.get(c.campaign_id ?? null) || []), c]));
    return [...map.entries()].map(([id, list]) => {
      const mm = metricsOf(list);
      const spark = trend.buckets.map((b) => ({ v: list.filter((c) => { const t = parseDate(c.created_at)?.getTime() ?? -1; return t >= b.start && t < b.end; }).length }));
      return { id, name: id ? campaignName.get(id) || `Campaign #${id}` : "No campaign", list, spark, ...mm };
    });
  }, [current, trend, campaignName]);
  const sortedCampaigns = [...campaignRows].sort((a, b) => {
    const av = (a as Record<string, unknown>)[sort.key], bv = (b as Record<string, unknown>)[sort.key];
    return (typeof av === "string" ? String(av).localeCompare(String(bv)) : Number(av) - Number(bv)) * sort.dir;
  });

  /* --------------------------- insights */
  const insights: string[] = [];
  if (p && p.calls) {
    const ch = pct(m.calls - p.calls, p.calls);
    insights.push(`Call volume is ${ch >= 0 ? "up" : "down"} ${Math.abs(ch).toFixed(0)}% compared with the previous period (${fmt(p.calls)} → ${fmt(m.calls)}).`);
  }
  const bestCell = [...heat.cells.entries()].filter(([, v]) => v.length >= 3).map(([k, v]) => ({ k, rate: pct(v.filter(isAnswered).length, v.length), n: v.length })).sort((a, b) => b.rate - a.rate)[0];
  if (bestCell) {
    const [d, h] = bestCell.k.split("-").map(Number);
    insights.push(`Best time to call: ${WEEKDAYS[d]} around ${h % 12 || 12}${h < 12 ? " AM" : " PM"} — ${bestCell.rate.toFixed(0)}% of ${bestCell.n} calls were answered.`);
  }
  const topCampaign = campaignRows.filter((c) => c.calls >= 5 && c.id).sort((a, b) => b.conversion - a.conversion)[0];
  if (topCampaign) insights.push(`"${topCampaign.name}" converts best at ${topCampaign.conversion.toFixed(1)}% (${topCampaign.qualified} qualified from ${topCampaign.calls} calls).`);
  if (langPerf.length > 1) {
    const [a, b] = [...langPerf].sort((x, y) => y["Answer rate"] - x["Answer rate"]);
    if (a["Answer rate"] - b["Answer rate"] >= 5) insights.push(`${a.label} calls are answered more often (${a["Answer rate"]}%) than ${b.label} (${b["Answer rate"]}%).`);
  }
  const shortShare = pct(durations[0].value + durations[1].value, rated.length);
  if (rated.length >= 5 && shortShare >= 30) insights.push(`${shortShare.toFixed(0)}% of answered calls end within 30 seconds — review the opening of your prompts.`);

  const open = (title: string, subtitle: string, calls: CallLog[]) => calls.length && setDrill({ title, subtitle, calls });
  const periodLabel = range === "all" ? "All time" : range === "custom" ? (win ? `${from} → ${to}` : "Custom range") : `Last ${range} days`;

  function exportReport() {
    downloadCsv(
      "analytics-campaigns",
      ["Campaign", "Calls", "Answered", "Answer rate %", "Qualified", "Conversion %", "Avg talk (s)", "Spend (INR)", "Cost per qualified (INR)"],
      sortedCampaigns.map((c) => [c.name, c.calls, c.answered, c.answerRate.toFixed(1), c.qualified, c.conversion.toFixed(1), Math.round(c.avgTalk), c.spend.toFixed(2), c.costPerQualified.toFixed(2)]),
    );
  }

  const sortBy = (key: string) => setSort((s) => ({ key, dir: s.key === key ? (s.dir === 1 ? -1 : 1) : -1 }));
  const th = (key: string, label: string, num = true) => (
    <th className={`${num ? "num" : ""} an-sort ${sort.key === key ? "on" : ""}`} onClick={() => sortBy(key)} aria-sort={sort.key === key ? (sort.dir === 1 ? "ascending" : "descending") : "none"}>
      {label}{sort.key === key ? (sort.dir === 1 ? " ↑" : " ↓") : ""}
    </th>
  );

  if (logsQ.isLoading) return <Skeleton className="h-[70vh]" />;
  if (logsQ.isError) return <div className="ux-card"><Empty icon={BarChart3} title="Analytics isn't available" text="Call history couldn't be loaded for your account." /></div>;

  return (
    <div className="an-page">
      <PageHeader
        title="Analytics"
        subtitle="How your AI calling performs — volume, conversion, timing and cost. Click any chart to see the calls behind it."
        actions={<button type="button" className="ux-btn" onClick={exportReport} disabled={!campaignRows.length}><Download size={16} />Export</button>}
      />

      {/* filters */}
      <section className="ux-card an-filters">
        <div className="an-filter"><CalendarDays size={16} />
          <select className="ux-select" value={range} onChange={(e) => setRange(e.target.value as Range)} aria-label="Date range">
            <option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option>
            <option value="all">All time</option><option value="custom">Custom range</option>
          </select>
        </div>
        {range === "custom" && (
          <>
            <label className="calls-date"><span>From</span><input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} aria-label="From date" /></label>
            <label className="calls-date"><span>To</span><input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} aria-label="To date" /></label>
          </>
        )}
        <div className="an-filter"><Megaphone size={16} />
          <select className="ux-select" value={campaign} onChange={(e) => setCampaign(e.target.value)} aria-label="Campaign">
            <option value="all">All campaigns</option>
            {(campaignsQ.data || []).map((c) => <option key={c.id} value={c.id}>{c.campaign_name}</option>)}
          </select>
        </div>
        <div className="an-filter"><Filter size={16} />
          <select className="ux-select" value={language} onChange={(e) => setLanguage(e.target.value)} aria-label="Language">
            <option value="all">All languages</option>
            {languages.map((l) => <option key={l} value={l}>{l}</option>)}
          </select>
          <select className="ux-select" value={direction} onChange={(e) => setDirection(e.target.value)} aria-label="Direction">
            <option value="all">All directions</option><option value="outbound">Outbound</option><option value="inbound">Inbound</option>
          </select>
        </div>
        <span className="an-period">{periodLabel}{p ? " · compared with the previous period" : ""}</span>
      </section>

      {!current.length ? (
        <section className="ux-card"><Empty icon={BarChart3} title="No calls in this period" text="Choose a wider date range or clear the filters." /></section>
      ) : (
        <>
          {/* KPI strip */}
          <section className="an-stats">
            <Stat icon={Phone} tone="violet" label="Calls" value={fmt(m.calls)} delta={<Delta now={m.calls} before={p?.calls ?? null} />} />
            <Stat icon={Headphones} tone="green" label="Answer rate" value={`${m.answerRate.toFixed(1)}%`} delta={<Delta now={m.answerRate} before={p ? p.answerRate : null} />} />
            <Stat icon={Users} tone="violet" label="Qualified leads" value={fmt(m.qualified)} delta={<Delta now={m.qualified} before={p?.qualified ?? null} />} />
            <Stat icon={Target} tone="teal" label="Conversion" value={`${m.conversion.toFixed(1)}%`} delta={<Delta now={m.conversion} before={p ? p.conversion : null} />} />
            <Stat icon={Clock3} tone="blue" label="Avg. talk time" value={formatDuration(Math.round(m.avgTalk))} delta={<Delta now={m.avgTalk} before={p ? p.avgTalk : null} />} />
            <Stat icon={IndianRupee} tone="amber" label="Est. spend" value={rupees(m.spend)} delta={<Delta now={m.spend} before={p ? p.spend : null} invert />} />
            <Stat icon={IndianRupee} tone="rose" label="Cost / qualified" value={m.qualified ? rupees(m.costPerQualified) : "—"} delta={m.qualified ? <Delta now={m.costPerQualified} before={p && p.qualified ? p.costPerQualified : null} invert /> : undefined} />
          </section>

          {insights.length > 0 && (
            <section className="ux-card an-insights">
              <span className="an-insights-icon"><Lightbulb size={18} /></span>
              <div>
                <b>Key insights</b>
                <ul>{insights.slice(0, 4).map((t) => <li key={t}>{t}</li>)}</ul>
              </div>
            </section>
          )}

          {/* trend + funnel */}
          <section className="an-row an-row-a">
            <UxCard title="Call volume" actions={<span className="an-hint">{trend.weekly ? "Per week" : "Per day"} · click a bar to drill down</span>}>
              <div className="an-chart tall">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={trend.buckets} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}
                    onClick={(e: any) => { const b = e?.activePayload?.[0]?.payload; if (b) open(`${trend.weekly ? "Week of " : ""}${b.label}`, "Calls in this period", b.calls); }}>
                    <CartesianGrid vertical={false} stroke="var(--line)" />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fill: "var(--muted)", fontSize: 12 }} minTickGap={12} />
                    <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: "var(--muted)", fontSize: 12 }} />
                    <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(109,63,240,.06)" }} />
                    <Legend iconType="circle" wrapperStyle={{ fontSize: 13 }} />
                    <Bar dataKey="answered" name="Answered" stackId="a" fill={C.blue} radius={[0, 0, 0, 0]} style={{ cursor: "pointer" }} />
                    <Bar dataKey="missed" name="Not answered" stackId="a" fill="#c9d7f5" radius={[4, 4, 0, 0]} style={{ cursor: "pointer" }} />
                    <Line type="monotone" dataKey="qualified" name="Qualified" stroke={C.violet} strokeWidth={2.5} dot={{ r: 3 }} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </UxCard>

            <UxCard title="Conversion funnel" actions={<span className="an-hint">Click a step</span>}>
              <div className="an-funnel">
                {funnelSteps.map((s, i) => {
                  const w = pct(s.calls.length, funnelSteps[0].calls.length);
                  const prevStep = i ? funnelSteps[i - 1].calls.length : 0;
                  return (
                    <button key={s.label} type="button" className="an-funnel-step" onClick={() => open(s.label, `${periodLabel} · funnel step`, s.calls)}>
                      <span className="an-funnel-head"><b>{s.label}</b><span>{fmt(s.calls.length)}{i > 0 && <em>{pct(s.calls.length, prevStep).toFixed(0)}% of previous</em>}</span></span>
                      <i><em style={{ width: `${Math.max(w, 1.5)}%`, opacity: 1 - i * 0.13 }} /></i>
                    </button>
                  );
                })}
              </div>
            </UxCard>
          </section>

          {/* heatmap + lead mix */}
          <section className="an-row an-row-b">
            <UxCard title="Best time to call" actions={<span className="an-hint">Answer rate by weekday and hour · darker = more answered</span>}>
              <div className="an-heat-wrap">
                <table className="an-heat">
                  <thead><tr><th />{heat.hourList.map((h) => <th key={h}>{h % 12 || 12}{h < 12 ? "a" : "p"}</th>)}</tr></thead>
                  <tbody>
                    {WEEKDAYS.map((d, di) => (
                      <tr key={d}>
                        <th>{d}</th>
                        {heat.hourList.map((h) => {
                          const list = heat.cells.get(`${di}-${h}`) || [];
                          const rate = pct(list.filter(isAnswered).length, list.length);
                          const alpha = list.length ? 0.12 + (rate / 100) * 0.88 : 0;
                          return (
                            <td key={h}>
                              <button
                                type="button"
                                disabled={!list.length}
                                style={{ background: list.length ? `rgba(109, 63, 240, ${alpha})` : undefined, color: rate > 55 ? "#fff" : undefined }}
                                title={list.length ? `${d} ${h}:00 — ${list.length} calls, ${rate.toFixed(0)}% answered` : `${d} ${h}:00 — no calls`}
                                onClick={() => open(`${d}, ${h % 12 || 12}${h < 12 ? " AM" : " PM"}`, `${rate.toFixed(0)}% answered`, list)}
                              >
                                {list.length || ""}
                              </button>
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </UxCard>

            <UxCard title="Lead quality" actions={<span className="an-hint">Answered calls</span>}>
              {rated.length ? (
                <div className="an-mix">
                  <div className="an-chart donut">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie data={mix} dataKey="value" nameKey="label" innerRadius="62%" outerRadius="100%" stroke="none" style={{ cursor: "pointer" }}
                          onClick={(d: any) => open(`${d.label} leads`, "Answered calls rated by the AI", d.calls)}>
                          {mix.map((t) => <Cell key={t.key} fill={t.color} />)}
                        </Pie>
                        <Tooltip contentStyle={tooltipStyle} />
                      </PieChart>
                    </ResponsiveContainer>
                    <div className="an-donut-center"><b>{fmt(rated.length)}</b><small>answered</small></div>
                  </div>
                  <ul className="an-legend">
                    {mix.map((t) => (
                      <li key={t.key}><button type="button" onClick={() => open(`${t.label} leads`, "Answered calls rated by the AI", t.calls)}>
                        <i style={{ background: t.color }} /><span>{t.label}</span><b>{fmt(t.value)}</b><em>{pct(t.value, rated.length).toFixed(0)}%</em>
                      </button></li>
                    ))}
                  </ul>
                </div>
              ) : <Empty icon={Users} title="No answered calls yet" />}
            </UxCard>
          </section>

          {/* durations + language + outcomes */}
          <section className="an-row an-row-c">
            <UxCard title="Talk time" actions={<span className="an-hint">Answered calls</span>}>
              <div className="an-chart">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={durations} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke="var(--line)" />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fill: "var(--muted)", fontSize: 11 }} interval={0} />
                    <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: "var(--muted)", fontSize: 12 }} />
                    <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(109,63,240,.06)" }} />
                    <Bar dataKey="value" name="Calls" fill={C.teal} radius={[5, 5, 0, 0]} style={{ cursor: "pointer" }} onClick={(d: any) => open(`Talk time ${d.label}`, "Answered calls", d.calls)} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </UxCard>

            <UxCard title="Language performance">
              <div className="an-chart">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={langPerf} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke="var(--line)" />
                    <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fill: "var(--muted)", fontSize: 12 }} />
                    <YAxis unit="%" tickLine={false} axisLine={false} tick={{ fill: "var(--muted)", fontSize: 12 }} />
                    <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(109,63,240,.06)" }} formatter={(v: any) => `${v}%`} />
                    <Legend iconType="circle" wrapperStyle={{ fontSize: 13 }} />
                    <Bar dataKey="Answer rate" fill={C.blue} radius={[5, 5, 0, 0]} style={{ cursor: "pointer" }} onClick={(d: any) => open(`${d.label} calls`, `${d.calls} calls`, d.list)} />
                    <Bar dataKey="Conversion" fill={C.violet} radius={[5, 5, 0, 0]} style={{ cursor: "pointer" }} onClick={(d: any) => open(`${d.label} calls`, `${d.calls} calls`, d.list)} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </UxCard>

            <UxCard title="Call outcomes">
              <ul className="an-bars">
                {outcomes.map((o) => (
                  <li key={o.label}>
                    <button type="button" onClick={() => open(`Outcome: ${o.label}`, `${periodLabel}`, o.calls)}>
                      <span><b className="cap">{o.label}</b><em>{fmt(o.value)} · {pct(o.value, m.calls).toFixed(0)}%</em></span>
                      <i><em style={{ width: `${pct(o.value, outcomes[0].value)}%`, background: /complet/.test(o.label) ? C.green : /fail|busy/.test(o.label) ? C.rose : C.amber }} /></i>
                    </button>
                  </li>
                ))}
              </ul>
            </UxCard>
          </section>

          {/* campaigns */}
          <UxCard title="Campaign performance" actions={<span className="an-hint">Click a column to sort · click a row to drill down</span>}>
            <div className="ux-table-wrap">
              <table className="ux-table an-table">
                <thead>
                  <tr>
                    {th("name", "Campaign", false)}
                    <th>Trend</th>
                    {th("calls", "Calls")}
                    {th("answerRate", "Answer rate")}
                    {th("qualified", "Qualified")}
                    {th("conversion", "Conversion")}
                    {th("avgTalk", "Avg. talk")}
                    {th("spend", "Est. spend")}
                    {th("costPerQualified", "Cost / qualified")}
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {sortedCampaigns.map((c) => (
                    <tr key={String(c.id)} onClick={() => open(c.name, `${periodLabel} · campaign`, c.list)}>
                      <td><span className="an-campaign"><Megaphone size={15} />{c.name}</span></td>
                      <td className="an-spark">
                        <ResponsiveContainer width="100%" height={30}>
                          <LineChart data={c.spark}><Line type="monotone" dataKey="v" stroke={C.violet} strokeWidth={1.8} dot={false} isAnimationActive={false} /></LineChart>
                        </ResponsiveContainer>
                      </td>
                      <td className="num">{fmt(c.calls)}</td>
                      <td className="num"><span className="an-rate"><i><em style={{ width: `${c.answerRate}%` }} /></i>{c.answerRate.toFixed(0)}%</span></td>
                      <td className="num">{fmt(c.qualified)}</td>
                      <td className="num"><span className={`ux-pill ${c.conversion >= 20 ? "tone-green" : c.conversion >= 10 ? "tone-amber" : "plain"}`}>{c.conversion.toFixed(1)}%</span></td>
                      <td className="num">{formatDuration(Math.round(c.avgTalk))}</td>
                      <td className="num">{rupees(c.spend)}</td>
                      <td className="num">{c.qualified ? rupees(c.costPerQualified) : "—"}</td>
                      <td className="num"><ChevronRight size={16} className="ux-muted" /></td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr>
                    <td>Total</td><td />
                    <td className="num">{fmt(m.calls)}</td><td className="num">{m.answerRate.toFixed(0)}%</td>
                    <td className="num">{fmt(m.qualified)}</td><td className="num">{m.conversion.toFixed(1)}%</td>
                    <td className="num">{formatDuration(Math.round(m.avgTalk))}</td><td className="num">{rupees(m.spend)}</td>
                    <td className="num">{m.qualified ? rupees(m.costPerQualified) : "—"}</td><td />
                  </tr>
                </tfoot>
              </table>
            </div>
            <p className="ux-card-note">Spend is the platform's estimate per call (AI + telephony). Provider invoices remain authoritative.</p>
          </UxCard>
        </>
      )}

      {drill && <DrillDown drill={drill} onClose={() => setDrill(null)} customerName={customerName} campaignName={campaignName} onOpenCall={(id) => navigate(`/calls/${id}`)} />}
    </div>
  );
}

/* ------------------------------------------------------------------ drill-down panel */

function DrillDown({ drill, onClose, customerName, campaignName, onOpenCall }: {
  drill: Drill; onClose: () => void; customerName: Map<number, string>; campaignName: Map<number, string>; onOpenCall: (id: number) => void;
}) {
  const mm = metricsOf(drill.calls);
  const [limit, setLimit] = useState(50);
  const rows = [...drill.calls].sort((a, b) => (parseDate(b.created_at)?.getTime() || 0) - (parseDate(a.created_at)?.getTime() || 0));
  const name = (c: CallLog) => (c.customer_id ? customerName.get(c.customer_id) || `Customer #${c.customer_id}` : `Call #${c.id}`);
  return (
    <>
      <div className="drawer-backdrop" onClick={onClose} />
      <aside className="an-drawer" role="dialog" aria-modal="true" aria-label={drill.title}>
        <header>
          <div><small>Drill-down</small><h2>{drill.title}</h2><p>{drill.subtitle}</p></div>
          <button type="button" className="ux-icon-btn" onClick={onClose} aria-label="Close"><X size={18} /></button>
        </header>
        <div className="an-drawer-stats">
          <div><small>Calls</small><b>{fmt(mm.calls)}</b></div>
          <div><small>Answered</small><b>{mm.answerRate.toFixed(0)}%</b></div>
          <div><small>Qualified</small><b>{fmt(mm.qualified)}</b></div>
          <div><small>Spend</small><b>{rupees(mm.spend)}</b></div>
        </div>
        <div className="an-drawer-actions">
          <button type="button" className="ux-btn small" onClick={() => downloadCsv("analytics-drilldown", ["Date", "Customer", "Campaign", "Status", "Lead", "Score", "Duration (s)", "Spend (INR)"],
            rows.map((c) => [c.created_at || "", name(c), c.campaign_id ? campaignName.get(c.campaign_id) || "" : "", normalizedStatus(c.status, c.call_status), c.qualification || "", c.lead_score ?? "", c.duration ?? "", cost(c).toFixed(2)]))}>
            <Download size={15} />Export these calls
          </button>
        </div>
        <ul className="an-drawer-list">
          {rows.slice(0, limit).map((c) => (
            <li key={c.id}>
              <button type="button" onClick={() => onOpenCall(c.id)}>
                <span className="ux-avatar">{initials(name(c))}</span>
                <span className="an-drawer-main">
                  <b>{name(c)}</b>
                  <small>{parseDate(c.created_at)?.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) || "—"} · {c.campaign_id ? campaignName.get(c.campaign_id) || "Campaign" : "No campaign"}</small>
                </span>
                <span className="an-drawer-meta">
                  <span className={`ux-pill dot cap ${isAnswered(c) ? "tone-green" : "tone-rose"}`}>{normalizedStatus(c.status, c.call_status)}</span>
                  <small>{formatDuration(c.duration)}{c.qualification && c.qualification !== "unqualified" ? ` · ${c.qualification}` : ""}</small>
                </span>
                <ChevronRight size={16} className="ux-muted" />
              </button>
            </li>
          ))}
        </ul>
        {rows.length > limit && <button type="button" className="ux-btn an-more" onClick={() => setLimit((l) => l + 50)}>Show more ({rows.length - limit} left)</button>}
      </aside>
    </>
  );
}
