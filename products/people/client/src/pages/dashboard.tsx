import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useLocation } from "wouter";
import { format } from "date-fns";
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import {
  ArrowRight, CalendarCheck, CalendarDays, Cake, CheckSquare, Clock, Home, Percent, RefreshCw, UserCheck, UserX, Users, UserPlus,
} from "lucide-react";
import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PublishedAnnouncements } from "@/components/published-announcements";
import { ChartCard, EmptyState, StatCard, StatusBadge, TableSkeleton } from "@/components/common/kit";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { getAttendanceSummary, getEmployeesPage, getRecentCheckins, getWeeklyAttendance } from "@/services/api";

const PALETTE = ["#2456E5", "#4F46E5", "#0EA5C6", "#12A150", "#D97706", "#DC2626", "#64748B", "#8B5CF6"];

type Load<T> = { data: T; loading: boolean; error: string | null };
const start = <T,>(data: T): Load<T> => ({ data, loading: true, error: null });

const tooltipStyle = { borderRadius: 10, border: "1px solid #E2E8F0", boxShadow: "0 8px 24px rgba(15,23,42,0.12)", fontSize: 12 };

export default function Dashboard() {
  const [, navigate] = useLocation();
  const [date, setDate] = useState(format(new Date(), "yyyy-MM-dd"));
  const [live, setLive] = useState(true);
  const [updated, setUpdated] = useState<Date | null>(null);

  const [summary, setSummary] = useState<Load<any>>(start({}));
  const [employees, setEmployees] = useState<Load<any[]>>(start([]));
  const [inactiveCount, setInactiveCount] = useState(0);
  const [weekly, setWeekly] = useState<Load<any[]>>(start([]));
  const [leaves, setLeaves] = useState<Load<any[]>>(start([]));
  const [checkins, setCheckins] = useState<Load<any[]>>(start([]));
  const [events, setEvents] = useState<Load<any[]>>(start([]));

  const run = useCallback(async <T,>(fn: () => Promise<T>, set: (v: Load<T>) => void, fallback: T) => {
    try {
      set({ data: await fn(), loading: false, error: null });
    } catch (e: any) {
      set({ data: fallback, loading: false, error: e?.message || "Could not load this section." });
    }
  }, []);

  const loadAll = useCallback(() => {
    run(() => getAttendanceSummary(), setSummary, {});
    run(async () => {
      const first = await getEmployeesPage({ page: 1, page_size: 200 });
      let rows = [...(first.data || [])];
      const pages = Math.min(first.pagination?.total_pages || 1, 10);
      for (let p = 2; p <= pages; p++) rows = rows.concat((await getEmployeesPage({ page: p, page_size: 200 })).data || []);
      try { setInactiveCount((await getEmployeesPage({ status: "Inactive", page: 1, page_size: 1 })).pagination?.total || 0); } catch { /* optional */ }
      return rows as any[];
    }, setEmployees, []);
    run(async () => {
      const res = await fetchWithAuth("/api/approvals/leave");
      const json = await res.json();
      if (!res.ok || !json.success) throw new Error(json.message || json.error || "Could not load leave requests.");
      return json.data as any[];
    }, setLeaves, []);
    run(() => getRecentCheckins().then((r) => r || []), setCheckins, []);
    run(async () => {
      const res = await fetchWithAuth("/api/family/upcoming-events");
      const json = await res.json();
      if (!res.ok || !json.success) throw new Error(json.message || "Could not load upcoming events.");
      return (json.data || []) as any[];
    }, setEvents, []);
    setUpdated(new Date());
  }, [run]);

  const loadWeekly = useCallback(() => {
    setWeekly((w) => ({ ...w, loading: true }));
    run(() => getWeeklyAttendance(date).then((r) => r || []), setWeekly, []);
  }, [date, run]);

  useEffect(() => { loadAll(); }, [loadAll]);
  useEffect(() => { loadWeekly(); }, [loadWeekly]);
  useEffect(() => {
    if (!live) return;
    const t = setInterval(() => { loadAll(); loadWeekly(); }, 30000);
    return () => clearInterval(t);
  }, [live, loadAll, loadWeekly]);

  const s = summary.data || {};
  const total = Number(s.total_employees) || employees.data.length || 0;
  const present = Number(s.present_today) || 0;
  const absent = Number(s.absent_today) || 0;
  const wfh = Number(s.wfh) || 0;
  const onLeave = Number(s.on_leave) || 0;
  const pendingLeaves = leaves.data.filter((l) => String(l.status).toLowerCase() === "pending");
  const attendancePct = total > 0 ? Math.round((present / total) * 100) : 0;
  const holiday = s.company_holiday;

  /* Department distribution from real employee records */
  const departments = useMemo(() => {
    const map = new Map<string, number>();
    employees.data.forEach((e) => { const d = e.department || "General"; map.set(d, (map.get(d) || 0) + 1); });
    return [...map.entries()].map(([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value);
  }, [employees.data]);

  /* Last 6 months of leave requests by status (by start date) */
  const leaveMonths = useMemo(() => {
    const months: { key: string; label: string; Approved: number; Pending: number; Rejected: number }[] = [];
    const now = new Date();
    for (let i = 5; i >= 0; i--) {
      const d = new Date(now.getFullYear(), now.getMonth() - i, 1);
      months.push({ key: format(d, "yyyy-MM"), label: format(d, "MMM"), Approved: 0, Pending: 0, Rejected: 0 });
    }
    leaves.data.forEach((l) => {
      const key = String(l.start_date || "").slice(0, 7);
      const m = months.find((x) => x.key === key);
      const st = String(l.status || "").toLowerCase();
      if (!m) return;
      if (st === "approved") m.Approved++; else if (st === "rejected") m.Rejected++; else m.Pending++;
    });
    return months;
  }, [leaves.data]);

  const statusSplit = useMemo(() => [
    { name: "Active", value: employees.data.length, href: "/employees/profiles?status=Active" },
    { name: "Inactive", value: inactiveCount, href: "/employees/profiles?status=Inactive" },
  ].filter((x) => x.value > 0), [employees.data.length, inactiveCount]);

  const recentJoiners = useMemo(() =>
    [...employees.data].filter((e) => e.joiningDate).sort((a, b) => String(b.joiningDate).localeCompare(String(a.joiningDate))).slice(0, 5),
  [employees.data]);

  const fmtTime = (v: string) => { try { return format(new Date(v), "hh:mm a"); } catch { return "-"; } };
  const fmtDate = (v: string) => { try { return format(new Date(v), "dd MMM yyyy"); } catch { return v || "-"; } };

  const goDepartment = (name: string) => navigate(`/employees/profiles?department=${encodeURIComponent(name)}`);

  return (
    <Layout>
      <div className="min-w-0 space-y-6 pb-8">
        <PublishedAnnouncements />

        {/* Welcome banner */}
        <section className="relative overflow-hidden rounded-2xl bg-[#2456E5] p-6 text-white shadow-md sm:p-7">
          <div className="pointer-events-none absolute -right-10 -top-16 h-56 w-56 rounded-full bg-white/10" />
          <div className="pointer-events-none absolute -bottom-20 right-32 h-44 w-44 rounded-full bg-white/[0.07]" />
          <div className="relative flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
            <div className="max-w-xl">
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-blue-100">{format(new Date(), "EEEE, dd MMMM yyyy")}</p>
              <h2 className="mt-1 text-2xl font-bold tracking-tight">
                {summary.loading ? "Loading today's snapshot…" : `${present} of ${total} employees are present today`}
              </h2>
              <p className="mt-1 text-sm text-blue-100">
                {pendingLeaves.length > 0 ? `${pendingLeaves.length} leave request${pendingLeaves.length === 1 ? "" : "s"} waiting for your approval.` : "No approvals are waiting."}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link href="/approvals/monitor" className="rounded-lg bg-white px-4 py-2 text-sm font-semibold text-[#1C44C2] shadow-sm transition hover:bg-blue-50">Review approvals</Link>
              <Link href="/employees/profiles" className="rounded-lg border border-white/40 px-4 py-2 text-sm font-semibold text-white transition hover:bg-white/10">Manage employees</Link>
              <Link href="/payroll-run/salary-register" className="rounded-lg border border-white/40 px-4 py-2 text-sm font-semibold text-white transition hover:bg-white/10">Salary register</Link>
            </div>
          </div>
        </section>

        {/* Toolbar */}
        <div className="kit-card flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-[#0F172A]">Workforce overview</h1>
            <p className="text-sm text-[#64748B]">
              {updated ? `Updated ${format(updated, "hh:mm:ss a")}` : "Loading…"} · cards show today, the attendance chart follows the selected date
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="sr-only" htmlFor="dash-date">Date</label>
            <Input id="dash-date" type="date" value={date} max={format(new Date(), "yyyy-MM-dd")} onChange={(e) => e.target.value && setDate(e.target.value)} className="h-10 w-44 bg-white" />
            <Button variant={live ? "default" : "outline"} onClick={() => setLive((v) => !v)} className={`h-10 ${live ? "bg-[#2456E5] text-white hover:bg-[#1C44C2]" : ""}`} aria-pressed={live}>
              <span className={`mr-2 h-2 w-2 rounded-full ${live ? "bg-emerald-300" : "bg-slate-400"}`} /> {live ? "Live" : "Paused"}
            </Button>
            <Button variant="outline" onClick={() => { loadAll(); loadWeekly(); }} className="h-10" aria-label="Refresh dashboard">
              <RefreshCw className="mr-2 h-4 w-4" /> Refresh
            </Button>
          </div>
        </div>

        {holiday && (
          <div className="rounded-xl border border-[#B7C8F7] bg-[#EBF1FF] px-5 py-3 text-sm text-[#1C44C2]">
            <b>Company holiday: {holiday.name}.</b> Attendance is not required today.
          </div>
        )}

        {/* Statistic cards: each opens the matching filtered page */}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard label="Total employees" value={total} icon={<Users className="h-5 w-5" />} tone="blue" href="/employees/profiles" loading={summary.loading && employees.loading} hint={`${employees.data.length} active records`} />
          <StatCard label="Present today" value={present} icon={<UserCheck className="h-5 w-5" />} tone="green" href="/attendance/detailed?status=present&date=today" loading={summary.loading} />
          <StatCard label="Absent today" value={absent} icon={<UserX className="h-5 w-5" />} tone="red" href="/attendance/detailed?status=absent&date=today" loading={summary.loading} />
          <StatCard label="Pending leave requests" value={pendingLeaves.length} icon={<Clock className="h-5 w-5" />} tone="amber" href="/approvals/monitor" loading={leaves.loading} hint={leaves.error ? "Could not load" : "Awaiting approval"} />
          <StatCard label="On leave today" value={onLeave} icon={<CalendarDays className="h-5 w-5" />} tone="cyan" href="/approvals/monitor?view=on-leave-today" loading={summary.loading} />
          <StatCard label="Work from home" value={wfh} icon={<Home className="h-5 w-5" />} tone="indigo" href="/attendance/wfh" loading={summary.loading} />
          <StatCard label="Attendance rate" value={`${attendancePct}%`} icon={<Percent className="h-5 w-5" />} tone="blue" href="/attendance/summary" loading={summary.loading} hint={`${present} of ${total} present`} />
          <StatCard label="Pending approvals" value={pendingLeaves.length} icon={<CheckSquare className="h-5 w-5" />} tone="slate" href="/approvals/monitor" loading={leaves.loading} hint="Open approval queue" />
        </div>

        {/* Charts row 1 */}
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
          <ChartCard className="xl:col-span-2" title="Attendance trend" subtitle={`Week of ${fmtDate(weekly.data[0]?.date || date)}`}
            loading={weekly.loading} error={weekly.error} empty={!weekly.data.length}>
            <div className="h-[260px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={weekly.data} margin={{ top: 8, right: 8, left: -18, bottom: 0 }} barGap={4}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                  <XAxis dataKey="name" tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#64748B" }} />
                  <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#64748B" }} />
                  <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "#F1F5F9" }} />
                  <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="present" name="Present" fill="#2456E5" radius={[6, 6, 0, 0]} maxBarSize={28} />
                  <Bar dataKey="absent" name="Absent" fill="#F59E0B" radius={[6, 6, 0, 0]} maxBarSize={28} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          <ChartCard title="Employees by department" subtitle="Click a department to see its employees" loading={employees.loading} error={employees.error} empty={!departments.length}>
            <div className="h-[170px]">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={departments} dataKey="value" nameKey="name" innerRadius={48} outerRadius={78} paddingAngle={2} onClick={(d: any) => d?.name && goDepartment(d.name)} cursor="pointer">
                    {departments.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
                  </Pie>
                  <Tooltip contentStyle={tooltipStyle} formatter={(v: any, n: any) => [`${v} employee${v === 1 ? "" : "s"}`, n]} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <ul className="mt-2 max-h-28 space-y-1 overflow-y-auto pr-1">
              {departments.map((d, i) => (
                <li key={d.name}>
                  <button type="button" onClick={() => goDepartment(d.name)} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-[#EBF1FF]">
                    <span className="h-2.5 w-2.5 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} />
                    <span className="flex-1 truncate text-[#0F172A]">{d.name}</span>
                    <span className="tabular-nums font-semibold text-[#475569]">{d.value}</span>
                  </button>
                </li>
              ))}
            </ul>
          </ChartCard>
        </div>

        {/* Charts row 2 */}
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
          <ChartCard className="xl:col-span-2" title="Monthly leave statistics" subtitle="Leave requests by start month, last 6 months" loading={leaves.loading} error={leaves.error}
            empty={leaveMonths.every((m) => m.Approved + m.Pending + m.Rejected === 0)} emptyText="No leave requests in the last 6 months.">
            <div className="h-[240px]">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={leaveMonths} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                  <XAxis dataKey="label" tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#64748B" }} />
                  <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fontSize: 12, fill: "#64748B" }} />
                  <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "#F1F5F9" }} />
                  <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="Approved" stackId="l" fill="#12A150" maxBarSize={30} />
                  <Bar dataKey="Pending" stackId="l" fill="#D97706" maxBarSize={30} />
                  <Bar dataKey="Rejected" stackId="l" fill="#DC2626" radius={[6, 6, 0, 0]} maxBarSize={30} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>

          <ChartCard title="Employee status" subtitle="Click a slice to filter the directory" loading={employees.loading} error={employees.error} empty={!statusSplit.length}>
            <div className="h-[200px]">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={statusSplit} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={3} onClick={(d: any) => d?.href && navigate(d.href)} cursor="pointer">
                    {statusSplit.map((x, i) => <Cell key={x.name} fill={x.name === "Active" ? "#12A150" : PALETTE[(i + 4) % PALETTE.length]} />)}
                  </Pie>
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </ChartCard>
        </div>

        {/* Operational lists */}
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
          <ChartCard title="Pending approvals" subtitle="Leave requests waiting for a decision" loading={leaves.loading} error={leaves.error} empty={!pendingLeaves.length} emptyText="Nothing is waiting for approval."
            action={<Link href="/approvals/monitor" className="flex items-center gap-1 text-xs font-semibold text-[#2456E5] hover:underline">Open <ArrowRight className="h-3 w-3" /></Link>}>
            <ul className="divide-y divide-[#EEF2F7]">
              {pendingLeaves.slice(0, 5).map((l) => (
                <li key={l.id}>
                  <Link href="/approvals/monitor" className="flex items-center justify-between gap-3 py-2.5 hover:bg-[#F8FAFF]">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-[#0F172A]">{l.first_name} {l.last_name}</p>
                      <p className="truncate text-xs text-[#64748B]">{fmtDate(l.start_date)} – {fmtDate(l.end_date)}</p>
                    </div>
                    <StatusBadge status="Pending" />
                  </Link>
                </li>
              ))}
            </ul>
          </ChartCard>

          <ChartCard title="Recent activity" subtitle="Today's check-ins" loading={checkins.loading} error={checkins.error} empty={!checkins.data.length} emptyText="No check-ins yet today."
            action={<Link href="/admin/activities" className="flex items-center gap-1 text-xs font-semibold text-[#2456E5] hover:underline">All <ArrowRight className="h-3 w-3" /></Link>}>
            <ul className="divide-y divide-[#EEF2F7]">
              {checkins.data.slice(0, 6).map((c, i) => (
                <li key={i} className="flex items-center justify-between gap-3 py-2.5">
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-[#EBF1FF] text-[#2456E5]"><CalendarCheck className="h-4 w-4" /></span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-[#0F172A]">{c.employee_name}</p>
                      <p className="text-xs text-[#64748B]">In {fmtTime(c.checkin_time)}{c.checkout_time ? ` · Out ${fmtTime(c.checkout_time)}` : ""}</p>
                    </div>
                  </div>
                  {c.work_mode && <StatusBadge status={String(c.work_mode).toLowerCase() === "wfh" ? "WFH" : "Present"} />}
                </li>
              ))}
            </ul>
          </ChartCard>

          <ChartCard title="Upcoming events" subtitle="Birthdays and celebrations, next 30 days" loading={events.loading} error={events.error} empty={!events.data.length} emptyText="No birthdays or anniversaries in the next 30 days.">
            <ul className="divide-y divide-[#EEF2F7]">
              {events.data.slice(0, 6).map((ev) => (
                <li key={ev.id}>
                  <Link href={`/employees/profile/${ev.employee_id}`} className="flex items-center justify-between gap-3 py-2.5 hover:bg-[#F8FAFF]">
                    <div className="flex min-w-0 items-center gap-3">
                      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-[#EEEDFE] text-[#4F46E5]"><Cake className="h-4 w-4" /></span>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-[#0F172A]">{ev.member_name}</p>
                        <p className="truncate text-xs text-[#64748B]">{ev.event_type} · {ev.event_display_date}</p>
                      </div>
                    </div>
                    <span className="shrink-0 text-xs font-semibold text-[#2456E5]">{ev.days_until === 0 ? "Today" : ev.days_until === 1 ? "Tomorrow" : `In ${ev.days_until}d`}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </ChartCard>
        </div>

        {/* Recent joiners */}
        <section className="kit-card overflow-hidden">
          <header className="flex items-center justify-between px-5 pt-5">
            <div>
              <h3 className="text-[15px] font-semibold text-[#0F172A]">Recent employee joining details</h3>
              <p className="mt-0.5 text-xs text-[#64748B]">Latest five joiners</p>
            </div>
            <Link href="/employees/profiles?sort=joining-desc" className="flex items-center gap-1 text-xs font-semibold text-[#2456E5] hover:underline">View all <ArrowRight className="h-3 w-3" /></Link>
          </header>
          {employees.loading ? <TableSkeleton rows={4} cols={4} /> : recentJoiners.length === 0 ? (
            <EmptyState icon={<UserPlus className="h-6 w-6" />} title="No joining records" description="Employees you add will appear here." />
          ) : (
            <div className="overflow-x-auto">
              <table className="mt-3 w-full min-w-[560px] text-sm">
                <thead><tr><th className="px-5 py-3 text-left">Employee</th><th className="px-5 py-3 text-left">Department</th><th className="px-5 py-3 text-left">Designation</th><th className="px-5 py-3 text-left">Joined</th></tr></thead>
                <tbody>
                  {recentJoiners.map((e) => (
                    <tr key={e.id} className="cursor-pointer border-t border-[#EEF2F7]" onClick={() => navigate(`/employees/profile/${e.id}`)}>
                      <td className="px-5 py-3 font-semibold text-[#0F172A]">{e.name}</td>
                      <td className="px-5 py-3 text-[#475569]">{e.department}</td>
                      <td className="px-5 py-3 text-[#475569]">{e.role}</td>
                      <td className="px-5 py-3 tabular-nums text-[#475569]">{fmtDate(e.joiningDate)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </Layout>
  );
}
