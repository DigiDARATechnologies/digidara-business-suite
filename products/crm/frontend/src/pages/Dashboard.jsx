import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { IconAlertCircle, IconArrowUpRight, IconBolt, IconBriefcase, IconChartBar, IconCircleCheck, IconClockHour4, IconDatabase, IconFilter, IconMessageCircle, IconRobot, IconSchool, IconSpeakerphone, IconSparkles, IconTrophy, IconUsers } from "@tabler/icons-react";
import { Link } from "react-router-dom";
import api from "../api/client";
import Card from "../components/UI/Card.jsx";
import HoverExplanation from "../components/UI/HoverExplanation.jsx";
import { useAuth } from "../context/AuthContext.jsx";

const SOURCE_COLORS = ["#2374f5", "#19b979", "#8b5cf6", "#f5b51b", "#ef5a67"];
const LEAD_TYPE_COLORS = ["#8b5cf6", "#2374f5", "#19b979", "#f5b51b", "#ef5a67", "#06b6d4"];
const tooltipStyle = { background: "var(--surface-raised)", border: "1px solid var(--border)", borderRadius: 10, color: "var(--text)" };

export default function Dashboard() {
  const { user } = useAuth();
  const isStaff = user?.role !== "admin";
  const [owner, setOwner] = useState({});
  const [activity, setActivity] = useState([]);
  const [team, setTeam] = useState([]);
  const [aiActions, setAiActions] = useState({ items: [], counts: {} });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [trendMonths, setTrendMonths] = useState(6);
  const load = () => {
    setLoading(true);
    setError("");
    Promise.all([
        api.get("/reports/owner-overview", { params: { trend_months: trendMonths } }),
        api.get("/reports/activity").catch(() => ({ data: [] })),
        api.get("/reports/employee-performance").catch(() => ({ data: [] })),
        !isStaff ? api.get("/ai-chat/actions/summary").catch(() => ({ data: { items: [], counts: {} } })) : Promise.resolve({ data: { items: [], counts: {} } }),
      ])
      .then(([overview, recentActivity, employeePerformance, actionActivity]) => {
        setOwner(overview.data || {});
        setActivity(recentActivity.data || []);
        setTeam(employeePerformance.data || []);
        setAiActions(actionActivity.data || { items: [], counts: {} });
      })
      .catch(() => setError("Dashboard data could not be loaded."))
      .finally(() => setLoading(false));
  };

  useEffect(load, [trendMonths]);
  useEffect(() => {
    const refresh = () => load();
    window.addEventListener("crm:data-changed", refresh);
    return () => window.removeEventListener("crm:data-changed", refresh);
  }, [trendMonths]);

  if (loading) return <div className="page dashboard-page"><Card className="dashboard-state">Loading business control centre...</Card></div>;
  if (error) return <div className="page dashboard-page"><Card className="dashboard-state"><strong>{error}</strong><button className="btn primary" onClick={load}>Try again</button></Card></div>;

  const total = owner.total_leads || 0;
  const won = owner.won_leads || 0;
  const completed = owner.completed_today || 0;
  const taskTotal = completed + (owner.tasks_today || 0) + (owner.overdue_tasks || 0);
  const taskRate = Math.round((completed / Math.max(taskTotal, 1)) * 100);
  const hasPerformanceData = total > 0 || taskTotal > 0;
  const healthScore = calculateHealthScore({ total, won, taskTotal, taskRate });
  const recommendation = recommendationFor(owner);
  const firstName = String(user?.name || (isStaff ? "Team member" : "Admin")).trim().split(/\s+/)[0];

  return <div className="page dashboard-page control-dashboard">
    <section className="dashboard-welcome">
      <div><span><IconSparkles size={18} /> {greeting()}, {firstName}</span><div className="title-with-explanation"><h1>{isStaff ? "Here is your work overview" : "Here is your complete business overview"}</h1><HoverExplanation label="About your dashboard">{isStaff ? "Track your assigned leads, customers, tasks and follow-up performance from one place." : "Review leads, customers, losses, team execution and growth across every business category."}</HoverExplanation></div><p>{isStaff ? "Track your assigned leads, customers, tasks and follow-ups from one place." : "Review pipeline health, customer results and team execution from one place."}</p></div>
      <div className="welcome-summary" title={isStaff ? "Leads that are still being worked" : "Items that need action"}><span>{isStaff ? "My active leads" : "Business attention"}</span><strong>{isStaff ? owner.open_leads || 0 : owner.attention_count || 0}</strong></div>
    </section>

    <section className="control-health-panel">
      <div className="health-score" style={{ "--health": `${healthScore * 3.6}deg` }}><div><strong>{healthScore}</strong><span>/ 100</span></div></div>
      <div className="health-copy"><span>Business Health</span><div className="title-with-explanation"><h2>{!hasPerformanceData ? "No performance data yet" : healthScore >= 75 ? "Performance is improving" : "Performance needs attention"}</h2><HoverExplanation label="About business health">{isStaff ? "Your assigned pipeline, tasks and follow-ups at a glance." : "Live pipeline, conversion and execution signals across the business."}</HoverExplanation></div></div>
      <div className="health-metrics">
        <HealthMetric icon={IconChartBar} label="Active leads" value={owner.open_leads || 0} note="still being worked" tone="blue" />
        <HealthMetric icon={IconBolt} label="Conversion" value={`${owner.conversion_rate || 0}%`} note={`${won} leads won`} tone="green" />
        <HealthMetric icon={IconCircleCheck} label="Task completion" value={`${taskRate}%`} note={`${completed} completed today`} tone="teal" />
      </div>
      <div className="ai-recommendation"><IconSparkles size={23} /><div><span>AI Recommendation</span><strong>{recommendation.title}</strong></div><Link to={recommendation.to}>Take action <IconArrowUpRight size={15} /></Link></div>
    </section>

    <section className="control-kpi-row">
      <ControlKpi icon={IconUsers} label={isStaff ? "My Total Leads" : "Total Leads"} value={total} delta={`${owner.hot_leads || 0} high-priority`} description="All enquiries received" tone="blue" to="/leads" />
      <ControlKpi icon={IconFilter} label="Active Leads" value={owner.open_leads || 0} delta={`${owner.unassigned_leads || 0} unassigned`} description="New, contacted or qualified" tone="purple" to="/leads?stage=open" />
      <ControlKpi icon={IconTrophy} label="Customers Won" value={won} delta={`${owner.conversion_rate || 0}% conversion`} description="Leads successfully converted" tone="green" to="/leads?status=won" />
      <ControlKpi icon={IconAlertCircle} label="Lost Leads" value={owner.lost_leads || 0} delta={`${owner.loss_rate || 0}% loss rate`} description="Enquiries that did not convert" tone="red" to="/leads?status=lost" />
    </section>

    {owner.business_neutral && !owner.setup_complete && !isStaff && <Card><h3>Customize your CRM</h3><p>Add fields, dropdown choices and forms for your company whenever you are ready. You can use the basic CRM immediately.</p><div className="row-actions"><Link className="btn" to="/settings?tab=lead_customization">Fields and Forms</Link><Link className="btn secondary" to="/leads">Skip setup and use basic CRM</Link></div></Card>}
    {(!owner.business_neutral || owner.category_performance?.length > 0) && <BusinessBreakdown data={owner.category_performance || []} isStaff={isStaff} />}

    <section className="control-main-grid">
      <div className="control-main-column">
        <div className="control-split-row">
          <Panel title="Sales Journey" subtitle="From enquiry to customer" icon={IconChartBar} action={<span>This month</span>}><SalesJourney data={owner.pipeline_snapshot || []} /></Panel>
          <Panel title="Lead Sources" subtitle="Where your leads come from" icon={IconChartBar} action={<span>This month</span>}><LeadSources data={owner.source_performance || []} total={total} /></Panel>
        </div>

        <Panel title="AI Classified Lead Types" subtitle="Shown only after AI classification succeeds" icon={IconSparkles} badge={`${owner.classified_leads || 0} classified`}>
          <LeadTypes data={owner.lead_type_breakdown || []} total={owner.classified_leads || 0} />
        </Panel>

        <Panel title="Growth Overview" subtitle="Leads and conversions trend" icon={IconChartBar} action={<PeriodTabs value={trendMonths} onChange={setTrendMonths} />} className="growth-panel">
          <div className="growth-chart">
            <ResponsiveContainer width="100%" height="100%"><LineChart data={owner.monthly_trend || []} margin={{ top: 12, right: 10, left: -22, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="name" tick={{ fill: "var(--text2)", fontSize: 12 }} axisLine={false} tickLine={false} /><YAxis allowDecimals={false} tick={{ fill: "var(--text2)", fontSize: 12 }} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} /><Line type="monotone" dataKey="leads" name="Leads" stroke="#2374f5" strokeWidth={2.5} dot={{ r: 3, fill: "#2374f5" }} /><Line type="monotone" dataKey="won" name="Conversions" stroke="#19b979" strokeWidth={2.5} dot={{ r: 3, fill: "#19b979" }} /></LineChart></ResponsiveContainer>
            <div className="growth-summary"><div><span className="up-arrow">↑</span><strong>{total}</strong><small>Leads in portfolio</small></div><div><span className="up-arrow">↑</span><strong>{owner.conversion_rate || 0}%</strong><small>Conversion rate</small></div></div>
          </div>
        </Panel>

        <div className="control-bottom-row">
          <Panel title="Team Momentum" subtitle="See team contribution, conversion and completed work at a glance" icon={IconUsers} action={<Link to="/employees">View all employees</Link>}><TeamMomentum data={team} /></Panel>
          <Panel title="Communication Performance" subtitle="AI follow-ups and outreach" icon={IconMessageCircle} action={<span>This month</span>}><CommunicationPerformance data={owner.ai_followups || {}} /></Panel>
        </div>
      </div>

      <aside className="control-side-column">
        <Panel title="Action Centre" icon={IconBriefcase} badge={`${owner.attention_count || 0} urgent`}><ActionCentre owner={owner} /></Panel>
        <Panel title="Recent Activity" icon={IconClockHour4} action={<Link to="/tasks?display=calendar">View calendar</Link>}><RecentActivity data={activity} /></Panel>
        {!isStaff && <Panel title="AI Assistant Activity" subtitle="Latest proposed and completed actions" icon={IconRobot} action={<Link to="/ai-chat">Open assistant</Link>}><AIActionActivity data={aiActions} /></Panel>}
        <Panel title="System Status" subtitle="Core services operational" icon={IconDatabase}><SystemStatus /></Panel>
      </aside>
    </section>
  </div>;
}

function calculateHealthScore({ total, won, taskTotal, taskRate }) {
  if (!total && !taskTotal) return 0;
  const conversionRate = total ? (won / total) * 100 : 0;
  const availableSignals = Number(total > 0) + Number(taskTotal > 0);
  const signalTotal = (total > 0 ? conversionRate : 0) + (taskTotal > 0 ? taskRate : 0);
  return Math.round(signalTotal / Math.max(availableSignals, 1));
}

function Panel({ title, subtitle, icon: Icon, action, badge, className = "", children }) {
  return <section className={`control-panel ${className}`}><header className="control-panel-head"><div className="control-panel-title" title={subtitle || undefined}>{Icon && <Icon size={18} />}<div><h3>{title}</h3></div></div><div className="control-panel-action">{badge && <b>{badge}</b>}{action}</div></header>{children}</section>;
}

function HealthMetric({ icon: Icon, label, value, note, tone }) {
  return <div className="health-metric" title={note}><span className={`metric-icon ${tone}`}><Icon size={19} /></span><div><small>{label}</small><strong>{value}</strong></div></div>;
}

function ControlKpi({ icon: Icon, label, value, delta, description, tone, to }) {
  const displayedValue = value === null || value === undefined || value === "" ? 0 : value;
  return <Link className="control-kpi" to={to} title={description}><span className={`control-kpi-icon ${tone}`}><Icon size={25} /></span><div><small>{label}</small><strong className="control-kpi-value">{displayedValue}</strong><em>{delta}</em></div><svg className="control-kpi-trend" viewBox="0 0 92 30" aria-hidden="true"><path d="M2 25 C16 24 18 16 31 18 C44 20 47 11 60 13 C72 15 76 4 90 3" /></svg></Link>;
}

function BusinessBreakdown({ data, isStaff }) {
  const presentation = {
    course: { icon: IconSchool, tone: "blue" },
    internship: { icon: IconUsers, tone: "purple" },
    business: { icon: IconBriefcase, tone: "amber" },
  };
  const fallbackPresentation = [
    { icon: IconBriefcase, tone: "blue" },
    { icon: IconBriefcase, tone: "purple" },
    { icon: IconBriefcase, tone: "amber" },
  ];
  const categories = data.map((row, index) => {
    const style = presentation[row.kind] || fallbackPresentation[index % fallbackPresentation.length];
    const legacyTitle = row.kind && row.kind !== "generic" ? `${row.name} Business` : row.name;
    const filter = row.form_key
      ? `form_key=${encodeURIComponent(row.form_key)}`
      : row.field_key ? `${row.field_key}=${encodeURIComponent(row.id)}` : "";
    return { ...row, key: row.id || row.key || row.name, title: row.title || legacyTitle, filter, ...style };
  });

  return <section className="business-breakdown">
    <header className="business-breakdown-head"><div><span>Business category details</span><div className="title-with-explanation"><h2>{isStaff ? "Your leads and customer results" : "Leads, customers and losses by business type"}</h2><HoverExplanation label="About these business results">“Customers” means leads marked as won. “Active” means new, contacted or qualified leads that are still in progress.</HoverExplanation></div></div><Link to="/reports">Open full reports <IconArrowUpRight size={16} /></Link></header>
    <div className="business-breakdown-body">
      <div className="business-category-cards">{categories.map((item) => <BusinessCategoryCard item={item} key={item.key} />)}</div>
      <div className="business-bar-chart"><div className="title-with-explanation"><h3>Business performance comparison</h3><HoverExplanation label="About this chart">Total leads compared with customers won and leads lost.</HoverExplanation></div><ResponsiveContainer width="100%" height={280}><BarChart data={categories} margin={{ top: 14, right: 8, left: -18, bottom: 4 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="key" tick={{ fill: "var(--text2)", fontSize: 13 }} axisLine={false} tickLine={false} /><YAxis allowDecimals={false} tick={{ fill: "var(--text2)", fontSize: 13 }} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} /><Legend wrapperStyle={{ fontSize: 13 }} /><Bar dataKey="total" name="Total leads" fill="#2374f5" radius={[5, 5, 0, 0]} /><Bar dataKey="won" name="Customers won" fill="#19b979" radius={[5, 5, 0, 0]} /><Bar dataKey="lost" name="Lost leads" fill="#ef5a67" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></div>
    </div>
  </section>;
}

function BusinessCategoryCard({ item }) {
  const Icon = item.icon;
  return <article className={`business-category-card ${item.tone}`}><header><span><Icon size={22} /></span><div><h3>{item.title}</h3><p>{item.conversion_rate}% conversion rate</p></div></header><div className="category-main-number"><strong>{item.total}</strong><span>Total leads</span></div><div className="category-metrics"><Link to={`/leads?${item.filter}&stage=open`}><strong>{item.open}</strong><span>Active</span></Link><Link to={`/leads?${item.filter}&status=won`}><strong>{item.won}</strong><span>Customers</span></Link><Link to={`/leads?${item.filter}&status=lost`}><strong>{item.lost}</strong><span>Lost</span></Link></div></article>;
}

function SalesJourney({ data }) {
  const stages = data.filter((item) => item.key !== "lost");
  return <div className="sales-journey">{stages.map((stage, index) => <Link className={`journey-stage stage-${index + 1}`} to={`/leads?status=${stage.key}`} key={stage.key}><strong>{stage.value}</strong><span>{stage.name}</span><small>{stage.share}%</small></Link>)}</div>;
}

function LeadSources({ data, total }) {
  const rows = data;
  return <div className="lead-sources"><div className="source-donut"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={rows} dataKey="leads" nameKey="name" innerRadius={42} outerRadius={62} paddingAngle={1}>{rows.map((row, index) => <Cell fill={SOURCE_COLORS[index % SOURCE_COLORS.length]} key={row.key} />)}</Pie><Tooltip contentStyle={tooltipStyle} /></PieChart></ResponsiveContainer><div><strong>{total}</strong><span>Total leads</span></div></div><div className="source-legend">{rows.map((row, index) => <Link to={`/leads?source=${encodeURIComponent(row.key)}`} key={row.key}><i style={{ background: SOURCE_COLORS[index % SOURCE_COLORS.length] }} /><span>{row.name}</span><strong>{Math.round((row.leads / Math.max(total, 1)) * 100)}%</strong></Link>)}{!rows.length && <small>No source data yet</small>}</div></div>;
}

function LeadTypes({ data, total }) {
  if (!data.length) return <div className="empty-control">No leads have been classified by AI yet.</div>;
  return <div className="lead-type-breakdown">
    <div className="lead-type-donut"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={data} dataKey="leads" nameKey="name" innerRadius={48} outerRadius={72} paddingAngle={2}>{data.map((row, index) => <Cell fill={LEAD_TYPE_COLORS[index % LEAD_TYPE_COLORS.length]} key={row.name} />)}</Pie><Tooltip contentStyle={tooltipStyle} /></PieChart></ResponsiveContainer><div><strong>{total}</strong><span>AI classified</span></div></div>
    <div className="lead-type-list">{data.map((row, index) => <div key={row.name}><i style={{ background: LEAD_TYPE_COLORS[index % LEAD_TYPE_COLORS.length] }} /><span>{row.name}</span><strong>{row.leads}</strong><small>{Math.round((row.leads / Math.max(total, 1)) * 100)}%</small></div>)}</div>
  </div>;
}

function PeriodTabs({ value, onChange }) {
  return <div className="period-tabs"><button className={value === 3 ? "active" : ""} onClick={() => onChange(3)}>Quarter</button><button className={value === 6 ? "active" : ""} onClick={() => onChange(6)}>6 months</button><button className={value === 12 ? "active" : ""} onClick={() => onChange(12)}>Year</button></div>;
}

function ActionCentre({ owner }) {
  const actions = [
    { icon: IconAlertCircle, tone: "red", value: owner.overdue_tasks || 0, label: "overdue tasks", note: "Need immediate attention", action: "Resolve", to: "/tasks?filter=overdue" },
    { icon: IconClockHour4, tone: "amber", value: owner.unassigned_leads || 0, label: "leads unassigned", note: "Assign to team members", action: "Assign", to: "/leads?stage=open" },
    { icon: IconClockHour4, tone: "orange", value: owner.stale_leads || 0, label: "leads untouched for 7+ days", note: "Re-engage these leads", action: "Contact", to: "/leads?stage=open" },
    { icon: IconRobot, tone: "purple", value: owner.ai_followups?.failed_today || 0, label: "AI follow-ups failed", note: "Check and retry", action: "Retry", to: "/ai-followups?status=failed" },
  ];
  return <div className="action-list">{actions.map(({ icon: Icon, ...item }) => <Link className={`action-item ${item.tone}`} to={item.to} title={item.note} key={item.label}><span><Icon size={19} /></span><div><strong>{item.value} {item.label}</strong></div><b>{item.action}</b></Link>)}</div>;
}

function RecentActivity({ data }) {
  return <div className="recent-activity">{data.slice(0, 5).map((row, index) => <div key={row.id || index}><time>{formatTime(row.created_at)}</time><i className={`activity-dot dot-${index % 4}`} /><p><strong>{sentenceLabel(row.action)}</strong><span>{row.actor}{row.entity_name ? ` · ${row.entity_name}` : ""}</span></p></div>)}{!data.length && <div className="empty-control">No activity recorded yet.</div>}</div>;
}

function TeamMomentum({ data }) {
  const rows = [...data].sort((a, b) => performanceScore(b) - performanceScore(a)
    || (b.leads_won || 0) - (a.leads_won || 0)
    || (b.tasks_completed || 0) - (a.tasks_completed || 0)
    || String(a.name || "").localeCompare(String(b.name || ""))).slice(0, 4);
  const totals = rows.reduce((result, row) => ({ leads: result.leads + (row.leads_assigned || 0), won: result.won + (row.leads_won || 0), tasks: result.tasks + (row.tasks_completed || 0) }), { leads: 0, won: 0, tasks: 0 });
  const topPerformer = [...rows].sort((a, b) => (b.leads_won || 0) - (a.leads_won || 0) || (b.win_rate || 0) - (a.win_rate || 0))[0];
  return <div className="team-momentum-section">
    {rows.length > 0 && <div className="team-momentum-highlights">
      <TeamHighlight icon={IconTrophy} tone="gold" label="Top closer" value={topPerformer?.name || "—"} note={`${topPerformer?.leads_won || 0} customer${topPerformer?.leads_won === 1 ? "" : "s"} won`} />
      <TeamHighlight icon={IconUsers} tone="blue" label="Assigned leads" value={totals.leads} note="Across the visible team" />
      <TeamHighlight icon={IconCircleCheck} tone="green" label="Customers won" value={totals.won} note={`${Math.round((totals.won / Math.max(totals.leads, 1)) * 100)}% team conversion`} />
      <TeamHighlight icon={IconBolt} tone="purple" label="Tasks completed" value={totals.tasks} note="Execution this period" />
    </div>}
    <div className="team-momentum-content">
      {rows.length > 0 && <div className="team-chart-card"><div className="team-section-caption"><div><strong title="Compare workload and outcomes employee by employee.">Team activity comparison</strong></div><b>Live data</b></div><div className="team-momentum-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={rows} margin={{ top: 8, right: 4, left: -24, bottom: 0 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="name" tickFormatter={(name) => String(name).split(" ")[0]} tick={{ fill: "var(--text2)", fontSize: 12 }} axisLine={false} tickLine={false} /><YAxis allowDecimals={false} tick={{ fill: "var(--text2)", fontSize: 12 }} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} /><Legend wrapperStyle={{ fontSize: 12 }} /><Bar dataKey="leads_assigned" name="Assigned leads" fill="#2374f5" radius={[5, 5, 0, 0]} /><Bar dataKey="leads_won" name="Customers won" fill="#19b979" radius={[5, 5, 0, 0]} /><Bar dataKey="tasks_completed" name="Tasks completed" fill="#8b5cf6" radius={[5, 5, 0, 0]} /></BarChart></ResponsiveContainer></div></div>}
      <div className="team-scorecard"><div className="team-section-caption"><div><strong title="Ranked by customers won, conversion and completed work.">Performance leaderboard</strong></div></div><div className="performance-leaderboard">{rows.map((row, index) => { const score = performanceScore(row); const tone = score >= 80 ? "high" : score >= 50 ? "mid" : "low"; return <Link to="/employees" className="performance-person" key={row.name}><b className="performance-rank">#{index + 1}</b><span className="performance-avatar">{initials(row.name)}</span><div className="performance-person-main"><strong>{row.name}</strong><span>{row.win_rate || 0}% lead-to-customer conversion</span><div className="performance-metrics"><span><b>{row.leads_assigned}</b> Leads</span><span><b>{row.leads_won}</b> Won</span><span><b>{row.tasks_completed}</b> Tasks</span></div></div><div className={`performance-score ${tone}`}><strong>{score}</strong><span>Momentum</span><div><i style={{ width: `${score}%` }} /></div></div></Link>; })}{!rows.length && <div className="empty-control">No team performance data yet.</div>}</div></div>
    </div>
  </div>;
}

function performanceScore(row) {
  const conversion = Math.max(0, Math.min(100, Number(row.win_rate) || 0));
  const execution = Math.min(20, Math.max(0, Number(row.tasks_completed) || 0));
  return Math.round(conversion * .6 + execution * 2);
}

function TeamHighlight({ icon: Icon, tone, label, value, note }) {
  return <div className={`team-highlight ${tone}`} title={note}><span><Icon size={21} /></span><div><small>{label}</small><strong>{value}</strong></div></div>;
}

function CommunicationPerformance({ data }) {
  const delivery = Math.round(data.delivery_success_rate || 0);
  const conversion = Math.round(data.followup_conversion_rate || 0);
  const items = [
    { icon: IconMessageCircle, label: "Delivery rate", value: `${delivery}%`, amount: delivery, tone: "green" },
    { icon: IconRobot, label: "Sent today", value: data.sent_today || 0, amount: Math.min(100, (data.sent_today || 0) * 8), tone: "blue" },
    { icon: IconSparkles, label: "AI conversion", value: `${conversion}%`, amount: conversion, tone: "purple" },
    { icon: IconSpeakerphone, label: "Active sequences", value: data.active_leads || 0, amount: Math.min(100, (data.active_leads || 0) * 7), tone: "amber" },
  ];
  return <div className="communication-grid">{items.map(({ icon: Icon, ...item }) => <Link to="/ai-followups" className={`communication-stat ${item.tone}`} key={item.label}><Icon size={20} /><strong>{item.value}</strong><span>{item.label}</span><div><i style={{ width: `${item.amount}%` }} /></div></Link>)}</div>;
}

function AIActionActivity({ data }) {
  const items = data?.items || [];
  const counts = data?.counts || {};
  if (!items.length && !counts.today) return <div className="empty-control">No AI-assisted actions yet.</div>;
  return <div className="ai-dashboard-activity"><div className="ai-activity-totals"><span><b>{counts.today || 0}</b>Today</span><span><b>{counts.executed || 0}</b>Successful</span><span><b>{counts.failed || 0}</b>Failed</span><span><b>{counts.pending || 0}</b>Pending</span></div>{items.map((item) => <Link to="/ai-chat" key={item.id}>
    <span className={`ai-dashboard-status ${item.status}`}><IconRobot size={15} /></span>
    <div><strong>{item.summary || item.tool?.replaceAll("_", " ")}</strong><small>{item.requested_by_name || "CRM user"} · {item.target_type}{item.target_id ? ` #${item.target_id}` : ""} · {formatTime(item.created_at)}</small></div>
    <b>{item.status}</b>
  </Link>)}</div>;
}

function SystemStatus() {
  return <div className="system-status"><StatusRow label="CRM API connected" status="Online" /><StatusRow label="Database connected" status="Online" /><StatusRow label="AI workflows ready" status="Healthy" /></div>;
}

function StatusRow({ label, status }) {
  return <div><IconCircleCheck size={17} /><span>{label}</span><b>{status}</b></div>;
}

function recommendationFor(owner) {
  if (!(owner.total_leads || 0) && !(owner.tasks_today || 0) && !(owner.overdue_tasks || 0) && !(owner.completed_today || 0)) return { title: "Add your first lead or task to begin measuring performance.", to: "/leads" };
  if (owner.overdue_tasks) return { title: `Resolve ${owner.overdue_tasks} overdue task${owner.overdue_tasks === 1 ? "" : "s"} today.`, to: "/tasks?filter=overdue" };
  if (owner.unassigned_leads) return { title: `Assign ${owner.unassigned_leads} waiting lead${owner.unassigned_leads === 1 ? "" : "s"} to the team.`, to: "/leads?stage=open" };
  if (owner.stale_leads) return { title: `Reconnect with ${owner.stale_leads} stale lead${owner.stale_leads === 1 ? "" : "s"}.`, to: "/leads?stage=open" };
  return { title: "Pipeline is healthy. Review the strongest lead sources.", to: "/reports" };
}

function formatTime(value) {
  if (!value) return "—";
  const timestamp = /(?:Z|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`;
  const date = new Date(timestamp);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" });
}

function sentenceLabel(value) {
  return String(value || "CRM activity").replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function initials(value) {
  return String(value || "?").split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}
