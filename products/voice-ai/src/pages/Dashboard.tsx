import {
  Activity, AlertTriangle, Building2, ChevronRight, Cloud, Cpu, Download, Filter, Headphones, Megaphone, Phone,
  PhoneMissed, Plus, Radio, Timer, TrendingUp, Users, type LucideIcon,
} from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Area, AreaChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useCallLogs } from "../api/calls";
import { getErrorMessage } from "../api/client";
import { useDashboardSummary } from "../api/insights";
import { Empty, Kpi, KpiRow, PageHeader, UxCard, downloadCsv, isAnswered, isQualified, languageLabel, parseDate, type Tone } from "../components/ux/Ux";
import "./Dashboard.css";

const RANGES = [7, 30, 90] as const;
/** Average AI reply time above this is flagged on the dashboard. */
const SLOW_LATENCY_MS = 2000;

const fmt = (n: number) => Number(n || 0).toLocaleString("en-IN");

export function OverviewPage() {
  const navigate = useNavigate();
  const summary = useDashboardSummary();
  const calls = useCallLogs(false);
  const [range, setRange] = useState<(typeof RANGES)[number]>(7);

  const logs = calls.data || [];

  // Calls and qualified leads per day for the chosen range (oldest → newest).
  const trend = useMemo(() => {
    const today = new Date();
    const days = Array.from({ length: range }, (_, i) => {
      const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - (range - 1 - i));
      return { key: d.toDateString(), label: d.toLocaleDateString("en-IN", { day: "numeric", month: "short" }), calls: 0, leads: 0 };
    });
    const index = new Map(days.map((d, i) => [d.key, i]));
    logs.forEach((log) => {
      const d = parseDate(log.created_at);
      const i = d ? index.get(d.toDateString()) : undefined;
      if (i === undefined) return;
      days[i].calls += 1;
      if (isQualified(log)) days[i].leads += 1;
    });
    return days;
  }, [logs, range]);

  // Answered calls and language per campaign, from the call logs.
  const byCampaign = useMemo(() => {
    const map = new Map<number, { answered: number; languages: Array<string | null | undefined> }>();
    logs.forEach((log) => {
      if (!log.campaign_id) return;
      const entry = map.get(log.campaign_id) || { answered: 0, languages: [] };
      if (isAnswered(log)) entry.answered += 1;
      entry.languages.push(log.language);
      map.set(log.campaign_id, entry);
    });
    return map;
  }, [logs]);

  if (summary.isLoading) return <div className="ux-card ux-empty">Loading your dashboard…</div>;
  if (summary.isError || !summary.data) {
    return <div className="ux-card ux-empty"><b>Unable to load the dashboard.</b><span>{getErrorMessage(summary.error)}</span></div>;
  }
  const d = summary.data;
  const unanswered = Math.max(0, d.total_calls - d.answered_calls);
  const answerPct = d.total_calls ? (d.answered_calls * 100) / d.total_calls : 0;
  const langTotal = d.english_calls + d.tamil_calls;
  const englishPct = langTotal ? Math.round((d.english_calls * 100) / langTotal) : 0;
  const slow = d.avg_response_latency_ms > SLOW_LATENCY_MS;

  const performance = d.campaign_performance.map((c) => ({
    ...c,
    answered: byCampaign.get(c.id)?.answered ?? 0,
    language: languageLabel(byCampaign.get(c.id)?.languages || []),
  }));
  const totals = performance.reduce((t, c) => ({ calls: t.calls + c.calls, answered: t.answered + c.answered, qualified: t.qualified + c.qualified }), { calls: 0, answered: 0, qualified: 0 });

  const actions: Array<{ icon: LucideIcon; tone: Tone; title: React.ReactNode; text: string; to: string }> = [];
  if (d.live_calls > 0) actions.push({ icon: Radio, tone: "rose", title: <>Listen to <em>{d.live_calls}</em> live {d.live_calls === 1 ? "call" : "calls"}</>, text: "Calls are in progress right now.", to: "/live-calls" });
  if (d.qualified_leads > 0) actions.push({ icon: Users, tone: "green", title: <>Follow up with <em className="t-green">{fmt(d.qualified_leads)}</em> qualified leads</>, text: "Reach out and move them closer to conversion.", to: "/leads" });
  if (unanswered > 0) actions.push({ icon: Phone, tone: "violet", title: <>Review <em className="t-violet">{fmt(unanswered)}</em> unanswered calls</>, text: "Check call reasons and consider a retry campaign.", to: "/calls" });
  if (slow) actions.push({ icon: Activity, tone: "amber", title: <>Investigate <em className="t-amber">{(d.avg_response_latency_ms / 1000).toFixed(1)} sec</em> response latency</>, text: "Higher than ideal. Review recent calls for slow replies.", to: "/calls" });
  if (!d.campaigns) actions.push({ icon: Megaphone, tone: "blue", title: <>Create your first campaign</>, text: "Write the prompt your AI agent will follow.", to: "/campaigns/new" });
  if (!d.customers) actions.push({ icon: Users, tone: "teal", title: <>Add your customers</>, text: "Import contacts so your agent has people to call.", to: "/customers" });

  function exportReport() {
    downloadCsv(
      "voice-ai-dashboard",
      ["Campaign", "Language", "Calls", "Answered", "Qualified leads", "Conversion %"],
      [
        ...performance.map((c) => [c.campaign_name, c.language || "", c.calls, c.answered, c.qualified, c.calls ? Math.round((c.qualified * 100) / c.calls) : 0]),
        ["Total", "", totals.calls, totals.answered, totals.qualified, totals.calls ? Math.round((totals.qualified * 100) / totals.calls) : 0],
      ],
    );
  }

  return (
    <div className="dash">
      <PageHeader
        title="Voice AI Dashboard"
        subtitle="Monitor conversations. Capture leads. Grow your business."
        actions={
          <>
            <button type="button" className="ux-btn" onClick={exportReport} disabled={!performance.length}><Download size={18} />Export</button>
            <button type="button" className="ux-btn ux-btn-primary" onClick={() => navigate("/campaigns/new")}><Plus size={18} />New campaign</button>
          </>
        }
      />

      <KpiRow cols={6}>
        <Kpi icon={Phone} tone="violet" label="Total calls" value={fmt(d.total_calls)} />
        <Kpi icon={Headphones} tone="green" label="Answered" value={fmt(d.answered_calls)} sub={<>Answer rate <b>{d.answer_rate}%</b></>} />
        <Kpi icon={Users} tone="violet" label="Qualified leads" value={fmt(d.qualified_leads)} sub={<>Lead rate <b>{d.conversion_rate}%</b></>} />
        <Kpi icon={PhoneMissed} tone="rose" label="Unanswered" value={fmt(unanswered)} />
        <Kpi icon={Timer} tone="blue" label="Avg. duration" value={`${Math.round(d.avg_duration_seconds)} sec`} />
        <Kpi
          icon={Activity}
          tone="amber"
          label="Response latency"
          value={d.avg_response_latency_ms ? `${fmt(Math.round(d.avg_response_latency_ms))} ms` : "—"}
          flag={slow ? <span className="ux-flag"><AlertTriangle size={13} />Needs attention</span> : undefined}
        />
      </KpiRow>

      <section className="dash-row dash-row-1">
        <UxCard
          title="Call activity"
          actions={
            <div className="dash-chart-tools">
              <span className="dash-legend"><i className="c-calls" />Calls</span>
              <span className="dash-legend"><i className="c-leads" />Leads</span>
              <select className="ux-select small" value={range} onChange={(e) => setRange(Number(e.target.value) as (typeof RANGES)[number])} aria-label="Date range">
                {RANGES.map((r) => <option key={r} value={r}>Last {r} days</option>)}
              </select>
            </div>
          }
        >
          {calls.isError ? (
            <Empty icon={TrendingUp} title="Call history isn't available for your role." />
          ) : (
            <div className="dash-chart">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trend} margin={{ top: 18, right: 12, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="gCalls" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#2f80ed" stopOpacity={0.22} /><stop offset="100%" stopColor="#2f80ed" stopOpacity={0.02} /></linearGradient>
                    <linearGradient id="gLeads" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#6d3ff0" stopOpacity={0.18} /><stop offset="100%" stopColor="#6d3ff0" stopOpacity={0.02} /></linearGradient>
                  </defs>
                  <CartesianGrid vertical={false} stroke="var(--line)" />
                  <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fill: "var(--muted)", fontSize: 12 }} interval="preserveStartEnd" minTickGap={14} />
                  <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: "var(--muted)", fontSize: 12 }} />
                  <Tooltip contentStyle={{ borderRadius: 12, border: "1px solid var(--line)", background: "var(--surface)", color: "var(--ink)" }} />
                  <Area type="monotone" dataKey="calls" name="Calls" stroke="#2f80ed" strokeWidth={2.5} fill="url(#gCalls)" dot={range <= 30 ? { r: 3.5, strokeWidth: 2, fill: "#fff" } : false} />
                  <Area type="monotone" dataKey="leads" name="Leads" stroke="#6d3ff0" strokeWidth={2.5} fill="url(#gLeads)" dot={range <= 30 ? { r: 3.5, strokeWidth: 2, fill: "#fff" } : false} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </UxCard>

        <UxCard title="Call outcomes">
          {d.total_calls ? (
            <div className="dash-donut-wrap">
              <div className="dash-donut">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={[{ name: "Answered", value: d.answered_calls }, { name: "Unanswered", value: unanswered }]} dataKey="value" innerRadius="64%" outerRadius="100%" startAngle={90} endAngle={-270} stroke="none">
                      <Cell fill="#16a5e6" />
                      <Cell fill="#6d3ff0" />
                    </Pie>
                  </PieChart>
                </ResponsiveContainer>
                <div className="dash-donut-center"><b>{fmt(d.total_calls)}</b><small>calls</small></div>
              </div>
              <ul className="dash-donut-legend">
                <li><i style={{ background: "#16a5e6" }} /><span>Answered<b>{fmt(d.answered_calls)} <small>({answerPct.toFixed(2)}%)</small></b></span></li>
                <li><i style={{ background: "#6d3ff0" }} /><span>Unanswered<b>{fmt(unanswered)} <small>({(100 - answerPct).toFixed(2)}%)</small></b></span></li>
              </ul>
            </div>
          ) : (
            <Empty icon={Phone} title="No calls yet" text="Outcomes appear after your first call." />
          )}
        </UxCard>

        <UxCard title="Suggested actions">
          {actions.length ? (
            <ul className="dash-actions">
              {actions.slice(0, 3).map((a, i) => (
                <li key={i}>
                  <button type="button" onClick={() => navigate(a.to)}>
                    <span className={`dash-action-icon tone-${a.tone}`}><a.icon size={20} /></span>
                    <span className="dash-action-text"><b>{a.title}</b><small>{a.text}</small></span>
                    <ChevronRight size={18} />
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <Empty icon={TrendingUp} title="You're all caught up" text="Nothing needs your attention right now." />
          )}
        </UxCard>
      </section>

      <section className="dash-row dash-row-2">
        <UxCard title="Campaign performance">
          {performance.length ? (
            <div className="ux-table-wrap">
              <table className="ux-table">
                <thead><tr><th>Campaign</th><th>Language</th><th className="num">Calls</th><th className="num">Answered</th><th className="num">Leads</th><th className="num">Conversion</th></tr></thead>
                <tbody>
                  {performance.map((c) => (
                    <tr key={c.id}>
                      <td><span className="dash-campaign"><Megaphone size={16} />{c.campaign_name}</span></td>
                      <td>{c.language ? <span className={`ux-pill ${c.language === "Tamil" ? "tone-violet" : c.language === "English" ? "tone-blue" : "tone-teal"}`}>{c.language}</span> : <span className="ux-muted">—</span>}</td>
                      <td className="num">{fmt(c.calls)}</td>
                      <td className="num">{fmt(c.answered)}</td>
                      <td className="num">{fmt(c.qualified)}</td>
                      <td className="num"><span className="ux-pill tone-green">{c.calls ? Math.round((c.qualified * 100) / c.calls) : 0}%</span></td>
                    </tr>
                  ))}
                </tbody>
                <tfoot><tr><td>Total</td><td>—</td><td className="num">{fmt(totals.calls)}</td><td className="num">{fmt(totals.answered)}</td><td className="num">{fmt(totals.qualified)}</td><td className="num">{totals.calls ? Math.round((totals.qualified * 100) / totals.calls) : 0}%</td></tr></tfoot>
              </table>
            </div>
          ) : (
            <Empty icon={Megaphone} title="No campaign calls yet" text="Create a campaign and make calls to see performance." />
          )}
        </UxCard>

        <UxCard title="Language & calls">
          {langTotal ? (
            <>
              <div className="dash-lang-legend"><span><i className="c-en" />English {englishPct}%</span><span><i className="c-ta" />Tamil {100 - englishPct}%</span></div>
              <div className="dash-lang-bar" role="img" aria-label={`English ${englishPct}%, Tamil ${100 - englishPct}%`}>
                {englishPct > 0 && <span className="en" style={{ width: `${englishPct}%` }}>{englishPct}%</span>}
                {englishPct < 100 && <span className="ta" style={{ width: `${100 - englishPct}%` }}>{100 - englishPct}%</span>}
              </div>
            </>
          ) : (
            <p className="ux-muted">No language data yet.</p>
          )}
          <ul className="dash-lang-rows">
            <li><Headphones size={18} /><span>English calls</span><b className="ux-pill tone-blue">{fmt(d.english_calls)}</b></li>
            <li><Headphones size={18} /><span>Tamil calls</span><b className="ux-pill tone-violet">{fmt(d.tamil_calls)}</b></li>
            <li><Activity size={18} /><span>Active calls</span><b className={`ux-pill ${d.live_calls ? "tone-green" : "plain"}`}>{d.live_calls}</b></li>
          </ul>
        </UxCard>
      </section>

      <section className="dash-row dash-row-3">
        <UxCard title="Workspace" icon={Building2}>
          <div className="dash-split">
            <button type="button" onClick={() => navigate("/customers")}><Users size={26} /><span><small>Customers</small><b>{fmt(d.customers)}</b></span></button>
            <button type="button" onClick={() => navigate("/campaigns")}><Megaphone size={26} /><span><small>Campaigns</small><b>{fmt(d.campaigns)}</b></span></button>
          </div>
        </UxCard>
        <UxCard title="Usage & costs" icon={Cpu}>
          <div className="dash-split">
            <div><Cpu size={26} /><span><small>OpenAI <em>(estimated)</em></small><b className="ux-pill tone-green big">${d.openai_estimated_usd.toFixed(4)}</b></span></div>
            <div><Cloud size={26} /><span><small>Plivo <em>(recorded)</em></small><b className="ux-pill tone-green big">₹{d.plivo_recorded_inr.toFixed(2)}</b></span></div>
          </div>
        </UxCard>
        <UxCard title="Lead funnel" icon={Filter}>
          <div className="dash-funnel">
            <div className="f1"><small>All calls</small><b>{fmt(d.total_calls)}</b></div>
            <div className="f2"><small>Answered</small><b>{fmt(d.answered_calls)}</b></div>
            <div className="f3"><small>Qualified</small><b>{fmt(d.qualified_leads)}</b></div>
          </div>
        </UxCard>
      </section>
    </div>
  );
}
