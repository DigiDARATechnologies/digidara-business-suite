import { useEffect, useMemo, useState } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart,
  Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import {
  IconAlertTriangle, IconChartBar, IconDownload, IconRefresh, IconTargetArrow,
  IconTrendingUp, IconTrophy, IconUsers,
} from "@tabler/icons-react";
import { Link } from "react-router-dom";
import api from "../api/client";
import Card from "../components/UI/Card.jsx";
import KpiCard from "../components/UI/KpiCard.jsx";
import HoverExplanation from "../components/UI/HoverExplanation.jsx";
import DataTable from "../components/shared/DataTable.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { can } from "../permissions.js";

const periods = [{ key: "30", label: "30 days" }, { key: "90", label: "90 days" }, { key: "180", label: "6 months" }, { key: "365", label: "12 months" }, { key: "all", label: "All time" }];
const tabs = [["overview", "Overview"], ["leads", "Leads"], ["customers", "Customers"], ["team", "Team"], ["services", "Services"], ["conversion", "Conversion"]];
const emptyReport = {
  period: {}, summary: {}, categories: [], sources: [], loss_reasons: [], trend: [], aging: [],
  employees: [], actions: [], pipeline: [], conversion_insights: {}, customer_statuses: [], services: [],
};
const tooltipStyle = { background: "var(--surface-raised)", border: "1px solid var(--border)", borderRadius: 12, color: "var(--text)", boxShadow: "var(--shadow-soft)" };
const chartColors = ["#356ae6", "#16a085", "#f4a340", "#8157d9", "#e25563", "#34a7a1", "#64748b"];
const axisTick = { fill: "var(--text2)", fontSize: 11 };

export default function Reports() {
  const { user } = useAuth();
  const [period, setPeriod] = useState("90");
  const [tab, setTab] = useState("overview");
  const [data, setData] = useState(emptyReport);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState(false);

  const load = () => {
    setLoading(true);
    setError("");
    api.get("/reports/owner-report", { params: { period } }).then(({ data: report }) => setData({ ...emptyReport, ...report }))
      .catch(() => setError("The business report could not be loaded."))
      .finally(() => setLoading(false));
  };
  useEffect(load, [period]);

  const download = () => {
    setExporting(true);
    api.get("/reports/export", { params: { period }, responseType: "blob" }).then(({ data: blob }) => {
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `digidara-business-report-${period}.csv`;
      anchor.click();
      URL.revokeObjectURL(url);
    }).catch((error) => setError(error.response?.data?.message || "The operational report could not be exported."))
      .finally(() => setExporting(false));
  };

  if (loading && !data.generated_at) return <div className="page reports-page"><Card className="report-state">Preparing your tenant report...</Card></div>;
  if (error && !data.generated_at) return <div className="page reports-page"><Card className="report-state"><strong>{error}</strong><button className="btn primary" onClick={load}><IconRefresh size={17} /> Try again</button></Card></div>;

  return <div className="page reports-page report-command-center">
    <section className="report-owner-intro report-hero">
      <div><span>LIVE TENANT ANALYTICS</span><div className="title-with-explanation"><h2>Understand the business at a glance</h2><HoverExplanation label="About tenant reports">Clear visual reports for leads, customers, services, conversion and team performance. Every number is calculated from this workspace only.</HoverExplanation></div></div>
      <div className="report-hero-actions">
        <button className="btn ghost" disabled={loading} onClick={load}><IconRefresh className={loading ? "spinning" : ""} size={17} /> Refresh</button>
        {can(user, "reports", "export") && <button className="btn primary report-export" disabled={exporting} onClick={download}><IconDownload size={18} /> {exporting ? "Preparing..." : "Export report"}</button>}
      </div>
    </section>

    <section className="report-toolbar" aria-label="Report period">
      <div><strong>Reporting period</strong><span>Charts update together. Current customer and attention totals remain live.</span></div>
      <div className="report-periods">{periods.map((item) => <button type="button" className={period === item.key ? "active" : ""} onClick={() => setPeriod(item.key)} key={item.key}>{item.label}</button>)}</div>
    </section>

    <nav className="report-tabs" aria-label="Report sections">{tabs.map(([key, label]) => <button type="button" role="tab" aria-selected={tab === key} className={tab === key ? "active" : ""} onClick={() => setTab(key)} key={key}>{label}</button>)}</nav>
    {error && <div className="report-inline-error">{error} <button onClick={load}>Retry</button></div>}

    {tab === "overview" && <OverviewReport data={data} />}
    {tab === "leads" && <LeadReport data={data} />}
    {tab === "customers" && <CustomerReport data={data} />}
    {tab === "team" && <TeamReport data={data} />}
    {tab === "services" && <ServiceReport data={data} />}
    {tab === "conversion" && <ConversionReport data={data} />}

    <footer className="report-generated">Live tenant data {formatGenerated(data.generated_at)} · {data.period.label}</footer>
  </div>;
}

function OverviewReport({ data }) {
  return <div className="report-tab-panel">
    <div className="report-kpi-grid report-kpi-grid-overview">
      <KpiCard label="Leads Added" value={data.summary.leads || 0} sub={data.period.label || "Selected period"} to="/leads" />
      <KpiCard label="New Customers" value={data.summary.new_customers || 0} sub={`${data.summary.customers_total || 0} total customers`} color="teal" to="/customers" />
      <KpiCard label="Conversion Rate" value={`${data.summary.conversion_rate || 0}%`} sub={`${data.summary.won || 0} leads won`} color="teal" to="/leads?status=won" />
      <KpiCard label="Team Members" value={data.employees.length} sub="Active report users" to="/employees" />
      <KpiCard label="Services" value={data.services.length} sub="Present in tenant records" color="amber" />
      <KpiCard label="Overdue Tasks" value={data.summary.overdue_tasks || 0} sub={`${data.summary.tasks_due_today || 0} due today`} color="red" to="/tasks?filter=overdue" />
    </div>
    <BestPerformer insights={data.conversion_insights} />
    <div className="report-chart-grid report-overview-grid">
      <ChartCard title="Business growth" subtitle="New leads and customers created during each month.">
        <ResponsiveContainer width="100%" height={310}><AreaChart data={data.trend} margin={{ top: 12, right: 12, left: -18, bottom: 2 }}><defs><linearGradient id="leadArea" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor="#356ae6" stopOpacity={0.28} /><stop offset="95%" stopColor="#356ae6" stopOpacity={0} /></linearGradient><linearGradient id="customerArea" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor="#16a085" stopOpacity={0.24} /><stop offset="95%" stopColor="#16a085" stopOpacity={0} /></linearGradient></defs><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="name" tick={axisTick} tickLine={false} axisLine={false} /><YAxis allowDecimals={false} tick={axisTick} tickLine={false} axisLine={false} /><Tooltip contentStyle={tooltipStyle} /><Legend /><Area type="monotone" dataKey="leads" name="New leads" stroke="#356ae6" strokeWidth={3} fill="url(#leadArea)" /><Area type="monotone" dataKey="customers" name="New customers" stroke="#16a085" strokeWidth={3} fill="url(#customerArea)" /></AreaChart></ResponsiveContainer>
      </ChartCard>
      <ConversionDonut summary={data.summary} />
    </div>
    <OwnerActions actions={data.actions} />
  </div>;
}

function LeadReport({ data }) {
  return <div className="report-tab-panel">
    <SectionTitle eyebrow="Lead performance" title="Lead volume, progress and quality" text="See where enquiries come from, how they move and where attention is required." />
    <div className="report-kpi-grid report-kpi-grid-five">
      <KpiCard label="Total Leads" value={data.summary.leads || 0} sub={data.period.label} to="/leads" />
      <KpiCard label="Open" value={data.summary.open || 0} sub="Still in progress" color="amber" to="/leads?stage=open" />
      <KpiCard label="Won" value={data.summary.won || 0} sub={`${data.summary.conversion_rate || 0}% converted`} color="teal" to="/leads?status=won" />
      <KpiCard label="Lost" value={data.summary.lost || 0} sub={`${data.summary.loss_rate || 0}% loss rate`} color="red" to="/leads?status=lost" />
      <KpiCard label="Need Attention" value={data.summary.stale || 0} sub={`${data.summary.unassigned || 0} unassigned`} color="red" to="/leads?stage=open" />
    </div>
    <div className="report-chart-grid">
      <ChartCard title="Lead movement" subtitle="Leads added and outcomes recorded by month.">
        <ResponsiveContainer width="100%" height={310}><LineChart data={data.trend} margin={{ top: 12, right: 12, left: -18, bottom: 2 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="name" tick={axisTick} tickLine={false} axisLine={false} /><YAxis allowDecimals={false} tick={axisTick} tickLine={false} axisLine={false} /><Tooltip contentStyle={tooltipStyle} /><Legend /><Line type="monotone" dataKey="leads" name="Leads added" stroke="#356ae6" strokeWidth={3} dot={false} /><Line type="monotone" dataKey="won" name="Won" stroke="#16a085" strokeWidth={3} dot={false} /><Line type="monotone" dataKey="lost" name="Lost" stroke="#e25563" strokeWidth={3} dot={false} /></LineChart></ResponsiveContainer>
      </ChartCard>
      <PipelineChart rows={data.pipeline} />
      <SourceConversionChart rows={data.sources} />
      <AgingChart rows={data.aging} />
    </div>
    <div className="report-insight-grid"><SourceQuality rows={data.sources} /><LossReasons rows={data.loss_reasons} /></div>
  </div>;
}

function CustomerReport({ data }) {
  return <div className="report-tab-panel">
    <SectionTitle eyebrow="Customer health" title="Customer growth and relationship status" text="Monitor newly converted customers and identify relationships that require contact." />
    <div className="report-kpi-grid report-kpi-grid-five">
      <KpiCard label="Total Customers" value={data.summary.customers_total || 0} sub="Current tenant total" to="/customers" />
      <KpiCard label="New Customers" value={data.summary.new_customers || 0} sub={data.period.label} color="teal" to="/customers" />
      <KpiCard label="Active" value={data.summary.active_customers || 0} sub="Currently being served" color="teal" to="/customers?status=active" />
      <KpiCard label="Follow-up" value={data.summary.followup_customers || 0} sub="Follow-up required" color="amber" to="/customers?status=followup" />
      <KpiCard label="Contact Overdue" value={data.summary.customer_contact_overdue || 0} sub="No contact for 7+ days" color="red" to="/customers?attention=contact_overdue" />
    </div>
    <div className="report-chart-grid">
      <ChartCard title="Customer growth" subtitle="Customers added during each month.">
        <ResponsiveContainer width="100%" height={310}><AreaChart data={data.trend} margin={{ top: 12, right: 12, left: -18, bottom: 2 }}><defs><linearGradient id="customerGrowth" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor="#16a085" stopOpacity={0.34} /><stop offset="95%" stopColor="#16a085" stopOpacity={0} /></linearGradient></defs><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="name" tick={axisTick} tickLine={false} axisLine={false} /><YAxis allowDecimals={false} tick={axisTick} tickLine={false} axisLine={false} /><Tooltip contentStyle={tooltipStyle} /><Area type="monotone" dataKey="customers" name="New customers" stroke="#16a085" strokeWidth={3} fill="url(#customerGrowth)" /></AreaChart></ResponsiveContainer>
      </ChartCard>
      <DonutCard title="Customer status" subtitle="Live status across all customers." rows={data.customer_statuses} dataKey="value" />
      <CustomerServiceChart rows={data.services} />
      <Card className="customer-health-card report-risk-card"><div><span>RELATIONSHIP ATTENTION</span><strong>{data.summary.customer_contact_overdue || 0}</strong><p>Active customers and customers requiring follow-up who have not been contacted for at least seven days.</p></div><Link className="btn primary" to="/customers?attention=contact_overdue">Review customers</Link></Card>
    </div>
  </div>;
}

function TeamReport({ data }) {
  return <div className="report-tab-panel">
    <SectionTitle eyebrow="Team performance" title="Fair, outcome-based team comparison" text="Compare assigned workload, conversion, completed work and overdue follow-ups without an artificial score." />
    <BestPerformer insights={data.conversion_insights} />
    <div className="report-chart-grid"><TeamConversionChart rows={data.employees} /><TeamExecutionChart rows={data.employees} /></div>
    <TeamAccountability rows={data.employees} />
  </div>;
}

function ServiceReport({ data }) {
  return <div className="report-tab-panel">
    <SectionTitle eyebrow="Service performance" title="Demand and conversion by service" text="Services are read directly from this tenant's live records, so the report adjusts automatically as services and records change." />
    <div className="report-kpi-grid report-kpi-grid-four">
      <KpiCard label="Services Tracked" value={data.services.length} sub="With lead or customer records" />
      <KpiCard label="Lead Demand" value={data.services.reduce((sum, row) => sum + row.leads, 0)} sub={data.period.label} />
      <KpiCard label="Service Wins" value={data.services.reduce((sum, row) => sum + row.won, 0)} sub="Won leads" color="teal" />
      <KpiCard label="Customer Records" value={data.services.reduce((sum, row) => sum + row.customers, 0)} sub="Across tracked services" color="amber" />
    </div>
    <div className="report-chart-grid"><ServiceVolumeChart rows={data.services} /><ServiceConversionChart rows={data.services} /></div>
    <ServiceTable rows={data.services} />
  </div>;
}

function ConversionReport({ data }) {
  return <div className="report-tab-panel">
    <SectionTitle eyebrow="Conversion intelligence" title="What converts, who converts and where leads stop" text="Compare the selected lead cohort by pipeline stage, business line, source, service and team outcome." />
    <div className="report-kpi-grid report-kpi-grid-four">
      <KpiCard label="Conversion Rate" value={`${data.summary.conversion_rate || 0}%`} sub={`${data.summary.won || 0} of ${data.summary.leads || 0} leads`} color="teal" />
      <KpiCard label="Average Time to Win" value={data.summary.average_days_to_win == null ? "—" : `${data.summary.average_days_to_win}d`} sub="Creation to won update" />
      <KpiCard label="Loss Rate" value={`${data.summary.loss_rate || 0}%`} sub={`${data.summary.lost || 0} leads lost`} color="red" />
      <KpiCard label="Best Source" value={data.best_source?.name || "—"} sub={data.best_source ? `${data.best_source.conversion_rate}% conversion` : "No source data"} color="amber" />
    </div>
    <ConversionIntelligence insights={data.conversion_insights} />
    <div className="report-chart-grid"><PipelineChart rows={data.pipeline} /><CategoryConversionChart rows={data.categories} /><SourceConversionChart rows={data.sources} /><ServiceConversionChart rows={data.services} /></div>
    <LossReasons rows={data.loss_reasons} />
  </div>;
}

function ChartCard({ title, subtitle, children, className = "" }) {
  return <Card className={`report-chart-card graph-card ${className}`}><div className="graph-card-heading"><div className="title-with-explanation"><h3>{title}</h3><HoverExplanation label={`About ${title}`}>{subtitle}</HoverExplanation></div><IconChartBar size={20} /></div>{children}</Card>;
}

function SectionTitle({ eyebrow, title, text }) {
  return <div className="report-section-heading report-tab-heading"><div><span>{eyebrow}</span><div className="title-with-explanation"><h2>{title}</h2><HoverExplanation label={`About ${title}`}>{text}</HoverExplanation></div></div></div>;
}

function NoChartData({ label = "No data is available for this period." }) {
  return <div className="report-chart-empty"><IconChartBar size={28} /><span>{label}</span></div>;
}

function DonutCard({ title, subtitle, rows = [], dataKey }) {
  const total = rows.reduce((sum, row) => sum + Number(row[dataKey] || 0), 0);
  return <ChartCard title={title} subtitle={subtitle}>{total ? <div className="donut-layout"><ResponsiveContainer width="58%" height={260}><PieChart><Pie data={rows} dataKey={dataKey} nameKey="name" innerRadius={66} outerRadius={96} paddingAngle={2}>{rows.map((row, index) => <Cell key={row.id || row.name} fill={chartColors[index % chartColors.length]} />)}</Pie><Tooltip contentStyle={tooltipStyle} /></PieChart></ResponsiveContainer><div className="donut-legend">{rows.map((row, index) => <div key={row.id || row.name}><i style={{ background: chartColors[index % chartColors.length] }} /><span>{row.name}</span><strong>{row[dataKey]}</strong></div>)}</div></div> : <NoChartData />}</ChartCard>;
}

function ConversionDonut({ summary }) {
  const rows = [{ id: "won", name: "Won", value: summary.won || 0 }, { id: "open", name: "Open", value: summary.open || 0 }, { id: "lost", name: "Lost", value: summary.lost || 0 }];
  return <DonutCard title="Lead outcomes" subtitle="Current result of leads created in the selected period." rows={rows} dataKey="value" />;
}

function PipelineChart({ rows = [] }) {
  const total = rows.reduce((sum, row) => sum + Number(row.value || 0), 0);
  return <ChartCard title="Pipeline stages" subtitle="Current stage of selected-period leads.">{total ? <ResponsiveContainer width="100%" height={310}><BarChart data={rows} layout="vertical" margin={{ top: 8, right: 20, left: 12, bottom: 2 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} /><XAxis type="number" allowDecimals={false} tick={axisTick} axisLine={false} tickLine={false} /><YAxis type="category" dataKey="name" width={86} tick={axisTick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} /><Bar dataKey="value" name="Leads" fill="#356ae6" radius={[0, 8, 8, 0]} /></BarChart></ResponsiveContainer> : <NoChartData />}</ChartCard>;
}

function SourceConversionChart({ rows = [] }) {
  const visible = rows.filter((row) => row.leads).slice(0, 8);
  return <ChartCard title="Source conversion" subtitle="Conversion rate by acquisition source.">{visible.length ? <ResponsiveContainer width="100%" height={310}><BarChart data={visible} margin={{ top: 8, right: 12, left: -10, bottom: 35 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="name" angle={-22} textAnchor="end" interval={0} tick={axisTick} axisLine={false} tickLine={false} /><YAxis unit="%" domain={[0, 100]} tick={axisTick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} formatter={(value) => `${value}%`} /><Bar dataKey="conversion_rate" name="Conversion" fill="#8157d9" radius={[8, 8, 0, 0]} /></BarChart></ResponsiveContainer> : <NoChartData />}</ChartCard>;
}

function AgingChart({ rows = [] }) {
  const total = rows.reduce((sum, row) => sum + Number(row.value || 0), 0);
  return <ChartCard title="Open lead aging" subtitle="How long current open leads have been waiting.">{total ? <ResponsiveContainer width="100%" height={310}><BarChart data={rows} margin={{ top: 8, right: 12, left: -18, bottom: 2 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="name" tick={axisTick} axisLine={false} tickLine={false} /><YAxis allowDecimals={false} tick={axisTick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} /><Bar dataKey="value" name="Open leads" fill="#f4a340" radius={[8, 8, 0, 0]} /></BarChart></ResponsiveContainer> : <NoChartData label="There are no open leads to age." />}</ChartCard>;
}

function CustomerServiceChart({ rows = [] }) {
  const visible = rows.filter((row) => row.customers).slice(0, 8);
  return <ChartCard title="Customers by service" subtitle="Current customer distribution across services.">{visible.length ? <ResponsiveContainer width="100%" height={310}><BarChart data={visible} layout="vertical" margin={{ top: 8, right: 16, left: 30, bottom: 2 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} /><XAxis type="number" allowDecimals={false} tick={axisTick} axisLine={false} tickLine={false} /><YAxis type="category" dataKey="name" width={120} tick={axisTick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} /><Bar dataKey="customers" name="Customers" fill="#16a085" radius={[0, 8, 8, 0]} /></BarChart></ResponsiveContainer> : <NoChartData label="No customer service data yet." />}</ChartCard>;
}

function TeamConversionChart({ rows = [] }) {
  const visible = rows.filter((row) => row.leads_assigned).slice(0, 12);
  return <ChartCard title="Team conversion" subtitle="Assigned leads and wins by team member.">{visible.length ? <ResponsiveContainer width="100%" height={330}><BarChart data={visible} margin={{ top: 8, right: 10, left: -18, bottom: 32 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="name" angle={-20} textAnchor="end" interval={0} tick={axisTick} axisLine={false} tickLine={false} /><YAxis allowDecimals={false} tick={axisTick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} /><Legend /><Bar dataKey="leads_assigned" name="Assigned" fill="#356ae6" radius={[6, 6, 0, 0]} /><Bar dataKey="leads_won" name="Won" fill="#16a085" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer> : <NoChartData label="No assigned lead data yet." />}</ChartCard>;
}

function TeamExecutionChart({ rows = [] }) {
  const visible = rows.slice(0, 12);
  return <ChartCard title="Team execution" subtitle="Completed, open and overdue tasks by team member.">{visible.length ? <ResponsiveContainer width="100%" height={330}><BarChart data={visible} margin={{ top: 8, right: 10, left: -18, bottom: 32 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="name" angle={-20} textAnchor="end" interval={0} tick={axisTick} axisLine={false} tickLine={false} /><YAxis allowDecimals={false} tick={axisTick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} /><Legend /><Bar dataKey="tasks_completed" name="Completed" stackId="tasks" fill="#16a085" /><Bar dataKey="open_tasks" name="Open" stackId="tasks" fill="#f4a340" /><Bar dataKey="overdue_tasks" name="Overdue" stackId="tasks" fill="#e25563" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer> : <NoChartData label="No team task data yet." />}</ChartCard>;
}

function ServiceVolumeChart({ rows = [] }) {
  const visible = rows.filter((row) => row.leads || row.customers).slice(0, 10);
  const height = Math.max(330, visible.length * 46);
  return <ChartCard title="Service demand" subtitle="Lead volume, wins and current customers by service.">{visible.length ? <ResponsiveContainer width="100%" height={height}><BarChart data={visible} layout="vertical" margin={{ top: 8, right: 18, left: 42, bottom: 2 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} /><XAxis type="number" allowDecimals={false} tick={axisTick} axisLine={false} tickLine={false} /><YAxis type="category" dataKey="name" width={128} tickFormatter={shortChartLabel} interval={0} tick={axisTick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} /><Legend /><Bar dataKey="leads" name="Leads" fill="#356ae6" radius={[0, 6, 6, 0]} /><Bar dataKey="won" name="Won" fill="#16a085" radius={[0, 6, 6, 0]} /><Bar dataKey="customers" name="Customers" fill="#8157d9" radius={[0, 6, 6, 0]} /></BarChart></ResponsiveContainer> : <NoChartData label="No service records yet." />}</ChartCard>;
}

function ServiceConversionChart({ rows = [] }) {
  const visible = [...rows].filter((row) => row.leads).sort((a, b) => b.conversion_rate - a.conversion_rate).slice(0, 10);
  return <ChartCard title="Service conversion" subtitle="Won leads as a percentage of lead demand.">{visible.length ? <ResponsiveContainer width="100%" height={330}><BarChart data={visible} layout="vertical" margin={{ top: 8, right: 22, left: 35, bottom: 2 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" horizontal={false} /><XAxis type="number" unit="%" domain={[0, 100]} tick={axisTick} axisLine={false} tickLine={false} /><YAxis type="category" dataKey="name" width={120} tick={axisTick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} formatter={(value) => `${value}%`} /><Bar dataKey="conversion_rate" name="Conversion" fill="#16a085" radius={[0, 8, 8, 0]} /></BarChart></ResponsiveContainer> : <NoChartData label="No service conversion data yet." />}</ChartCard>;
}

function CategoryConversionChart({ rows = [] }) {
  const visible = rows.filter((row) => row.leads);
  return <ChartCard title="Business-line conversion" subtitle="Conversion rate across configured business categories.">{visible.length ? <ResponsiveContainer width="100%" height={310}><BarChart data={visible} margin={{ top: 8, right: 12, left: -10, bottom: 15 }}><CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} /><XAxis dataKey="name" tick={axisTick} axisLine={false} tickLine={false} /><YAxis unit="%" domain={[0, 100]} tick={axisTick} axisLine={false} tickLine={false} /><Tooltip contentStyle={tooltipStyle} formatter={(value) => `${value}%`} /><Bar dataKey="conversion_rate" name="Conversion" fill="#f4a340" radius={[8, 8, 0, 0]} /></BarChart></ResponsiveContainer> : <NoChartData />}</ChartCard>;
}

function BestPerformer({ insights = {} }) {
  const top = insights.top_converter;
  return <Card className="best-performer-card"><div className="best-performer-icon"><IconTrophy size={30} /></div><div className="best-performer-main"><span>BEST PERFORMER</span><h3>{top?.name || "Not enough data yet"}</h3><p>{top ? `${top.leads_won} won from ${top.leads_assigned} assigned leads during this period.` : "Assign leads and record outcomes to identify the strongest performer."}</p></div><div className="best-performer-metrics"><div><strong>{top ? `${top.win_rate}%` : "—"}</strong><span>Conversion</span></div><div><strong>{top?.tasks_completed ?? "—"}</strong><span>Tasks completed</span></div><div><strong>{top?.average_days_to_win == null ? "—" : `${top.average_days_to_win}d`}</strong><span>Average win time</span></div></div></Card>;
}

function OwnerActions({ actions = [] }) {
  return <Card className="owner-action-report"><div className="report-card-head"><div><span>PRIORITY ATTENTION</span><h2>Decisions that need action now</h2></div><IconAlertTriangle size={24} /></div><div className="owner-action-list">{actions.map((action) => <Link className={`owner-action-item ${action.priority}`} to={action.to} key={action.id}><i /><div><strong>{action.title}</strong><span>{action.detail}</span></div><b>Review</b></Link>)}</div></Card>;
}

function ConversionIntelligence({ insights = {} }) {
  const top = insights.top_converter;
  const fastest = insights.fastest_converter;
  const line = insights.best_business_line;
  const cards = [
    { icon: IconTrophy, label: "Top converter", value: top?.name || "No wins yet", detail: top ? `${top.leads_won} won · ${top.win_rate}% conversion` : "No assigned lead has converted" },
    { icon: IconTrendingUp, label: "Fastest conversion", value: fastest?.name || "Not available", detail: fastest ? `${fastest.average_days_to_win} average days to win` : "A won lead is required" },
    { icon: IconTargetArrow, label: "Strongest business line", value: line?.name || "Not available", detail: line ? `${line.conversion_rate}% conversion from ${line.leads} leads` : "No lead cohort in this period" },
    { icon: IconUsers, label: "Average time to win", value: insights.average_days_to_win == null ? "Not available" : `${insights.average_days_to_win} days`, detail: "Creation to final won update" },
  ];
  return <div className="conversion-intelligence-grid">{cards.map(({ icon: Icon, ...card }) => <Card key={card.label}><Icon size={21} /><span>{card.label}</span><strong>{card.value}</strong><small>{card.detail}</small></Card>)}</div>;
}

function SourceQuality({ rows = [] }) {
  const columns = useMemo(() => [{ label: "Source", key: "name" }, { label: "Leads", key: "leads" }, { label: "Won", key: "won" }, { label: "Lost", key: "lost" }, { label: "Conversion", key: "conversion_rate", render: row => `${row.conversion_rate}%` }], []);
  return <Card className="report-table-card"><div className="report-card-head"><div className="title-with-explanation"><h3>Source quality</h3><HoverExplanation label="About source quality">Ranked by conversion rate, then lead volume.</HoverExplanation></div><IconTargetArrow size={23} /></div><div className="report-desktop-table"><DataTable columns={columns} data={rows} empty="No source data in this period." /></div><div className="report-mobile-list">{rows.map((row) => <article key={row.id}><header><strong>{row.name}</strong><b>{row.conversion_rate}%</b></header><span>{row.leads} leads · {row.won} won · {row.lost} lost</span></article>)}</div></Card>;
}

function LossReasons({ rows = [] }) {
  return <Card><div className="report-card-head"><div className="title-with-explanation"><h3>Why leads were lost</h3><HoverExplanation label="About lost lead reasons">Focus on the objections and gaps with the highest share.</HoverExplanation></div><IconChartBar size={23} /></div><div className="report-loss-list">{rows.map((row) => <Link to={`/leads?status=lost&lost_reason=${encodeURIComponent(row.key || row.name)}`} key={row.id}><div><strong>{row.name}</strong><span>{row.count} lost lead{row.count === 1 ? "" : "s"}</span></div><b>{row.share}%</b><div><i style={{ width: `${Math.min(row.share, 100)}%` }} /></div></Link>)}{!rows.length && <div className="empty compact-empty">No leads were lost in this period.</div>}</div></Card>;
}

function TeamAccountability({ rows = [] }) {
  const columns = useMemo(() => [{ label: "Employee", key: "name", render: row => <div className="report-person"><strong>{row.name}</strong><span>{row.department}</span></div> }, { label: "Assigned", key: "leads_assigned" }, { label: "Won", key: "leads_won" }, { label: "Conversion", key: "win_rate", render: row => `${row.win_rate}%` }, { label: "Completed Tasks", key: "tasks_completed" }, { label: "Open Tasks", key: "open_tasks" }, { label: "Stale Leads", key: "stale_leads" }, { label: "Overdue", key: "overdue_tasks" }], []);
  return <Card className="report-table-card team-report-table"><div className="report-card-head"><div className="title-with-explanation"><h3>Team details</h3><HoverExplanation label="About team details">Full workload, conversion and follow-up accountability.</HoverExplanation></div><IconUsers size={23} /></div><div className="report-desktop-table"><DataTable columns={columns} data={rows} empty="No active team performance data is available." /></div><div className="report-mobile-list team">{rows.map((row) => <article key={row.id}><header><div><strong>{row.name}</strong><span>{row.department}</span></div><b>{row.win_rate}% converted</b></header><dl><div><dt>Assigned</dt><dd>{row.leads_assigned}</dd></div><div><dt>Won</dt><dd>{row.leads_won}</dd></div><div><dt>Completed</dt><dd>{row.tasks_completed}</dd></div><div><dt>Open tasks</dt><dd>{row.open_tasks}</dd></div><div><dt>Stale</dt><dd>{row.stale_leads}</dd></div><div><dt>Overdue</dt><dd>{row.overdue_tasks}</dd></div></dl></article>)}</div></Card>;
}

function ServiceTable({ rows = [] }) {
  const columns = useMemo(() => [{ label: "Service", key: "name" }, { label: "Leads", key: "leads" }, { label: "Open", key: "open" }, { label: "Won", key: "won" }, { label: "Lost", key: "lost" }, { label: "Customers", key: "customers" }, { label: "Conversion", key: "conversion_rate", render: row => `${row.conversion_rate}%` }], []);
  return <Card className="report-table-card"><div className="report-card-head"><div className="title-with-explanation"><h3>Service details</h3><HoverExplanation label="About service details">Every service currently present in this tenant's lead or customer records.</HoverExplanation></div><IconChartBar size={23} /></div><div className="report-desktop-table"><DataTable columns={columns} data={rows} empty="No service data is available." /></div><div className="report-mobile-list">{rows.map((row) => <article key={row.id}><header><strong>{row.name}</strong><b>{row.conversion_rate}%</b></header><span>{row.leads} leads · {row.won} won · {row.customers} customers</span></article>)}</div></Card>;
}

function formatGenerated(value) {
  if (!value) return "";
  return `updated ${new Date(value).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}`;
}

function shortChartLabel(value) {
  const label = String(value || "");
  return label.length > 16 ? `${label.slice(0, 14)}…` : label;
}
