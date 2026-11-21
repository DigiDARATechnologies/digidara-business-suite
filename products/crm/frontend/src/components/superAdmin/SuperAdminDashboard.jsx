import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { IconAlertTriangle, IconBuilding, IconCalendarPlus, IconCash, IconCrown, IconUsers } from "@tabler/icons-react";
import Card from "../UI/Card.jsx";
import Badge from "../UI/Badge.jsx";
import { adminApi } from "../../utils/superAdminSession.js";
import { CATEGORY_LABELS, CATEGORY_TONES, formatDate, money, planName } from "./superAdminFormat.js";

const PLAN_COLORS = ["#356ae6", "#16a085", "#f4a340", "#8157d9", "#e25563", "#34a7a1", "#64748b"];
const tooltipStyle = { background: "var(--surface-raised)", border: "1px solid var(--border)", borderRadius: 12, color: "var(--text)" };
const axisTick = { fill: "var(--text2)", fontSize: 11 };

function monthLabel(value) {
  const [year, month] = value.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, 1)).toLocaleDateString("en-IN", { month: "short", year: "2-digit", timeZone: "UTC" });
}

function Kpi({ icon: Icon, label, value, sub, tone = "", title }) {
  return <Card className={`super-admin-kpi ${tone}`} title={title}>
    <div className="super-admin-kpi-icon" aria-hidden="true"><Icon size={20} /></div>
    <div><span>{label}</span><strong>{value}</strong>{sub && <small>{sub}</small>}</div>
  </Card>;
}

export default function SuperAdminDashboard({ onLocked, onOpenTenant }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    adminApi.get("/super-admin/overview")
      .then(({ data: body }) => { if (active) setData(body); })
      .catch((err) => { if (active && !onLocked(err)) setError(err.response?.data?.message || "Could not load the dashboard."); });
    return () => { active = false; };
  }, [onLocked]);

  if (error) return <Card className="empty">{error}</Card>;
  if (!data) return <Card className="empty">Loading dashboard…</Card>;
  const { totals, revenue } = data;
  const months = data.new_tenants_by_month.map((row) => ({ ...row, name: monthLabel(row.month) }));
  const plans = data.plan_distribution.map((row) => ({ ...row, name: planName(row.plan_code) }));

  return <div className="super-admin-dashboard">
    <div className="super-admin-kpis">
      <Kpi icon={IconBuilding} label="Total tenants" value={totals.tenants} />
      <Kpi icon={IconCrown} label="Paid tenants" value={totals.paid} tone="paid" />
      <Kpi icon={IconCalendarPlus} label="On free trial" value={totals.trial} />
      <Kpi icon={IconAlertTriangle} label="Expired" value={totals.expired} />
      <Kpi icon={IconUsers} label="Total users" value={totals.users} />
      <Kpi icon={IconCash} label="Recorded payments" value={money(revenue.recorded_paise)} sub={`${revenue.recorded_payments} payment-page purchase${revenue.recorded_payments === 1 ? "" : "s"}`} title={revenue.note} />
    </div>
    <p className="super-admin-note">{revenue.note} Internal (exempt): {totals.exempt} · Suspended: {totals.suspended} · Recycle bin: {totals.deleted}.</p>

    <div className="super-admin-charts">
      <Card className="super-admin-chart">
        <h3>New tenants per month</h3>
        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={months} margin={{ top: 10, right: 8, left: -22, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
            <XAxis dataKey="name" tick={axisTick} tickLine={false} axisLine={false} />
            <YAxis allowDecimals={false} tick={axisTick} tickLine={false} axisLine={false} />
            <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(83,74,183,.08)" }} />
            <Bar dataKey="count" name="New tenants" fill="#534ab7" radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </Card>
      <Card className="super-admin-chart">
        <h3>Tenants by plan</h3>
        {plans.length ? <ResponsiveContainer width="100%" height={260}>
          <PieChart>
            <Pie data={plans} dataKey="count" nameKey="name" innerRadius={58} outerRadius={92} paddingAngle={2} isAnimationActive={false}>
              {plans.map((row, index) => <Cell key={row.plan_code} fill={PLAN_COLORS[index % PLAN_COLORS.length]} />)}
            </Pie>
            <Tooltip contentStyle={tooltipStyle} />
          </PieChart>
        </ResponsiveContainer> : <div className="empty">No tenants yet.</div>}
        <ul className="super-admin-legend">{plans.map((row, index) => <li key={row.plan_code}><i style={{ background: PLAN_COLORS[index % PLAN_COLORS.length] }} />{row.name}<strong>{row.count}</strong></li>)}</ul>
      </Card>
    </div>

    <Card className="super-admin-recent">
      <div className="super-admin-recent-head"><h3>Recently paid</h3><span>Latest workspaces on a paid plan</span></div>
      {data.recently_paid.length ? <div className="super-admin-recent-list">
        {data.recently_paid.map((row) => <button type="button" key={row.id} onClick={() => onOpenTenant(row.id)}>
          <div><strong>{row.name}</strong><span>{row.owner?.email || "No admin user"}</span></div>
          <span>{planName(row.plan_code)}</span>
          <span>{row.paid_total_paise ? money(row.paid_total_paise) : "Subscription"}</span>
          <span>{formatDate(row.paid_at)}</span>
          <Badge tone={CATEGORY_TONES[row.payment_category]}>{CATEGORY_LABELS[row.payment_category]}</Badge>
        </button>)}
      </div> : <div className="empty">No paid workspaces yet.</div>}
    </Card>
  </div>;
}
