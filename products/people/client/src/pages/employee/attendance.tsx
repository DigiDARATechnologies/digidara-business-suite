import { useState, useEffect, useMemo } from "react";
import { Layout } from "@/components/layout";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
    Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
    addDays, differenceInCalendarDays, endOfMonth, format, startOfMonth, startOfWeek, subDays, subMonths,
} from "date-fns";
import {
    Building2, CalendarDays, CheckCircle2, Clock, Download, FileClock, Home, Loader2, LogIn, LogOut, TimerReset, TrendingUp, UserX, Plane,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { toast } from "sonner";
import { useAuth } from "@/hooks/use-auth-hook";
import { useCheckInReliable } from "@/hooks/use-checkin-reliable";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { PermissionRequestCard } from "@/components/attendance/PermissionRequestCard";

type Period = "week" | "month" | "last_month" | "30d" | "custom";

const PERIODS: { id: Period; label: string }[] = [
    { id: "week", label: "This week" },
    { id: "month", label: "This month" },
    { id: "last_month", label: "Last month" },
    { id: "30d", label: "Last 30 days" },
    { id: "custom", label: "Custom" },
];

const STATUS_FILTERS = ["All", "Present", "WFH", "Late", "Absent", "Leave"] as const;

const WORKED_STATUSES = new Set(["present", "late", "wfh", "active", "checked in", "checked out"]);

const keyOf = (value: any) => {
    try { return format(new Date(value), "yyyy-MM-dd"); } catch { return ""; }
};

const toHours = (value: any) => {
    const n = parseFloat(String(value ?? 0));
    return isNaN(n) ? 0 : n;
};

const fmtHours = (h: number) => {
    if (!h || h <= 0) return "0h 0m";
    let hh = Math.floor(h);
    let mm = Math.round((h - hh) * 60);
    if (mm === 60) { hh += 1; mm = 0; }
    return `${hh}h ${mm}m`;
};

const fmtTime = (timeStr: string | null) => {
    if (!timeStr) return "–";
    const m = String(timeStr).match(/(\d{1,2}):(\d{2})/);
    if (!m) return "–";
    const h = parseInt(m[1]);
    return `${h % 12 || 12}:${m[2]} ${h >= 12 ? "pm" : "am"}`;
};

const liveHours = (checkIn: string | null) => {
    const m = checkIn ? String(checkIn).match(/(\d{1,2}):(\d{2})/) : null;
    if (!m) return 0;
    const start = new Date();
    start.setHours(parseInt(m[1]), parseInt(m[2]), 0, 0);
    return Math.max(0, (Date.now() - start.getTime()) / 3600000);
};

const STATUS_STYLE: Record<string, string> = {
    present: "bg-emerald-50 text-emerald-700 border-emerald-200",
    wfh: "bg-blue-50 text-blue-700 border-blue-200",
    late: "bg-amber-50 text-amber-700 border-amber-200",
    absent: "bg-rose-50 text-rose-700 border-rose-200",
    leave: "bg-violet-50 text-violet-700 border-violet-200",
};

function rangeFor(period: Period, from: string, to: string): { start: Date; end: Date } {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    switch (period) {
        case "week": return { start: startOfWeek(today, { weekStartsOn: 1 }), end: today };
        case "month": return { start: startOfMonth(today), end: today };
        case "last_month": { const lm = subMonths(today, 1); return { start: startOfMonth(lm), end: endOfMonth(lm) }; }
        case "30d": return { start: subDays(today, 29), end: today };
        default: {
            const s = from ? new Date(`${from}T00:00:00`) : startOfMonth(today);
            const e = to ? new Date(`${to}T00:00:00`) : today;
            return { start: s, end: e < s ? s : e };
        }
    }
}

export default function EmployeeAttendance() {
    const { user } = useAuth();
    const {
        handleCheckIn, handleWorkFromHomeCheckIn, handleCheckOut, checkTodayStatus,
        todayStatus, isCheckingIn, isCheckingOut, isLoadingStatus,
    } = useCheckInReliable();

    const [records, setRecords] = useState<any[]>([]);
    const [holidays, setHolidays] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [showPermission, setShowPermission] = useState(false);

    const [period, setPeriod] = useState<Period>("month");
    const [from, setFrom] = useState("");
    const [to, setTo] = useState("");
    const [statusFilter, setStatusFilter] = useState<(typeof STATUS_FILTERS)[number]>("All");
    const [visibleRows, setVisibleRows] = useState(12);
    const [recFrom, setRecFrom] = useState("");
    const [recTo, setRecTo] = useState("");

    const employeeId = user?.employee_id || user?.id;
    const busy = isCheckingIn || isCheckingOut || isLoadingStatus;

    const fetchAttendance = async () => {
        if (!employeeId) return;
        try {
            const res = await fetchWithAuth(`/api/attendance/employee/${employeeId}`);
            const json = await res.json();
            if (json.success && json.data) {
                setRecords(json.data.records || []);
                setHolidays(json.data.holidays || []);
            }
        } catch {
            toast.error("Could not load attendance");
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (employeeId) {
            checkTodayStatus(Number(employeeId));
            fetchAttendance();
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [employeeId]);

    const todayKey = format(new Date(), "yyyy-MM-dd");
    const todayHoliday = holidays.find((h: any) => h.date === todayKey);
    const upcomingHolidays = holidays.filter((h: any) => h.date >= todayKey).slice(0, 3);

    const sessions = todayStatus?.sessions || [];
    const activeSession = sessions.find((s) => !s.checkout_time);
    const checkedIn = !!todayStatus?.checkedIn && !!activeSession;
    const activeMode = activeSession?.work_mode === "WFH" ? "WFH" : "Office";
    const sessionsRemaining = todayStatus?.sessionsRemaining ?? 3;
    const blocked = !!todayHoliday || (!checkedIn && sessionsRemaining <= 0);

    const act = async (fn: () => Promise<boolean>) => {
        await fn();
        await fetchAttendance();
    };

    // ── Filtered analytics ───────────────────────────────────────────────────
    const { start, end } = useMemo(() => rangeFor(period, from, to), [period, from, to]);

    const analytics = useMemo(() => {
        const startKey = format(start, "yyyy-MM-dd");
        const endKey = format(end, "yyyy-MM-dd");
        const holidayKeys = new Set(holidays.map((h: any) => h.date));

        const allRows = records
            .map((r) => {
                const k = keyOf(r.date);
                const isToday = k === todayKey;
                const active = isToday && r.check_in_time && !r.check_out_time;
                const hours = active ? liveHours(r.check_in_time) : toHours(r.total_hours);
                const status = String(r.status || "Present").toLowerCase();
                return { ...r, _key: k, _hours: hours, _active: !!active, _status: status, _mode: status === "wfh" ? "WFH" : "Office" };
            })
            .filter((r) => r._key && !r._status.includes("holiday"));
        const rows = allRows.filter((r) => r._key >= startKey && r._key <= endKey);

        // Expected working days: Mon–Sat in range, up to today, excluding company holidays.
        const last = end > new Date() ? new Date() : end;
        let expected = 0;
        for (let i = 0; i <= differenceInCalendarDays(last, start); i++) {
            const d = addDays(start, i);
            if (d.getDay() !== 0 && !holidayKeys.has(format(d, "yyyy-MM-dd"))) expected++;
        }

        const worked = rows.filter((r) => WORKED_STATUSES.has(r._status) || r._hours > 0);
        const totalHours = worked.reduce((s, r) => s + r._hours, 0);
        const count = (s: string) => rows.filter((r) => r._status === s).length;

        return {
            allRows,
            rows,
            expected,
            daysWorked: worked.length,
            totalHours,
            avgHours: worked.length ? totalHours / worked.length : 0,
            wfhDays: count("wfh"),
            late: count("late"),
            absent: count("absent"),
            leave: count("leave"),
            attendancePct: expected > 0 ? Math.min(100, Math.round((worked.length / expected) * 100)) : 0,
        };
    }, [records, holidays, start, end, todayKey]);

    // Records can be narrowed to any custom dates; when set they override the period above.
    const customActive = !!(recFrom || recTo);
    const tableRows = useMemo(() => {
        const base = customActive
            ? analytics.allRows.filter((r) => (!recFrom || r._key >= recFrom) && (!recTo || r._key <= recTo))
            : analytics.rows;
        return base.filter((r) => statusFilter === "All" || r._status === statusFilter.toLowerCase());
    }, [analytics.allRows, analytics.rows, customActive, recFrom, recTo, statusFilter]);

    const tableSummary = useMemo(() => {
        const worked = tableRows.filter((r) => WORKED_STATUSES.has(r._status) || r._hours > 0);
        const total = worked.reduce((s, r) => s + r._hours, 0);
        return { days: worked.length, total, avg: worked.length ? total / worked.length : 0 };
    }, [tableRows]);

    const setQuick = (days: number) => {
        const t = new Date();
        setRecTo(format(t, "yyyy-MM-dd"));
        setRecFrom(format(subDays(t, days - 1), "yyyy-MM-dd"));
        setVisibleRows(12);
    };
    const clearCustom = () => { setRecFrom(""); setRecTo(""); setVisibleRows(12); };

    const chartRows = useMemo(() => [...analytics.rows].reverse().slice(-31), [analytics.rows]);
    const maxHours = Math.max(8, ...chartRows.map((r) => r._hours));

    const exportCsv = () => {
        if (!tableRows.length) return toast.error("No records to export");
        const lines = ["Date,Mode,In,Out,Hours,Status", ...tableRows.map((r) =>
            `${format(new Date(r.date), "dd MMM yyyy")},${r._mode},${fmtTime(r.check_in_time)},${fmtTime(r.check_out_time)},${fmtHours(r._hours)},${r.status || "Present"}`)];
        const url = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" }));
        const a = document.createElement("a");
        a.href = url;
        a.download = customActive ? `Attendance_${recFrom || "start"}_${recTo || "today"}.csv` : `Attendance_${format(start, "yyyyMMdd")}_${format(end, "yyyyMMdd")}.csv`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
        toast.success("Attendance exported");
    };

    // ── Action tiles ─────────────────────────────────────────────────────────
    const tileBase = "group relative text-left rounded-3xl border p-5 sm:p-6 transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2";

    const statusTile = (
        <button
            type="button"
            disabled={busy || (blocked && !checkedIn) || (checkedIn && activeMode === "WFH")}
            onClick={() => act(() => (checkedIn ? handleCheckOut(Number(employeeId)) : handleCheckIn(Number(employeeId))))}
            className={cn(tileBase, "focus-visible:ring-emerald-500",
                checkedIn && activeMode === "Office" ? "bg-emerald-600 border-emerald-600 text-white shadow-lg shadow-emerald-200" : "bg-white border-[#E5E7EB] hover:border-emerald-300 hover:shadow-md")}
        >
            <div className="flex items-center justify-between">
                <div className={cn("h-11 w-11 rounded-2xl flex items-center justify-center", checkedIn && activeMode === "Office" ? "bg-white/20" : "bg-emerald-50 text-emerald-600")}>
                    {busy ? <Loader2 className="h-5 w-5 animate-spin" /> : checkedIn && activeMode === "Office" ? <LogOut className="h-5 w-5" /> : <LogIn className="h-5 w-5" />}
                </div>
                <span className={cn("flex items-center gap-1.5 text-[11px] font-semibold", checkedIn && activeMode === "Office" ? "text-white/90" : "text-[#6B7280]")}>
                    <span className={cn("h-2 w-2 rounded-full", checkedIn ? "bg-emerald-300 animate-pulse" : "bg-gray-300")} />
                    {checkedIn ? `${activeMode === "WFH" ? "WFH" : "Office"} live` : "Not checked in"}
                </span>
            </div>
            <p className="mt-4 text-lg font-bold">Today's Status</p>
            <p className={cn("text-sm mt-0.5", checkedIn && activeMode === "Office" ? "text-white/85" : "text-[#6B7280]")}>
                {checkedIn && activeMode === "Office"
                    ? `In since ${fmtTime(activeSession!.checkin_time)} · tap to end`
                    : checkedIn ? "Working from home right now"
                    : todayHoliday ? `${todayHoliday.name} · holiday`
                    : sessionsRemaining <= 0 ? "All sessions used today" : "Tap to check in at office"}
            </p>
        </button>
    );

    const wfhActive = checkedIn && activeMode === "WFH";
    const wfhTile = (
        <button
            type="button"
            disabled={busy || (blocked && !wfhActive) || (checkedIn && activeMode === "Office")}
            onClick={() => act(() => (wfhActive ? handleCheckOut(Number(employeeId)) : handleWorkFromHomeCheckIn(Number(employeeId))))}
            className={cn(tileBase, "focus-visible:ring-blue-500",
                wfhActive ? "bg-blue-600 border-blue-600 text-white shadow-lg shadow-blue-200" : "bg-white border-[#E5E7EB] hover:border-blue-300 hover:shadow-md")}
        >
            <div className="flex items-center justify-between">
                <div className={cn("h-11 w-11 rounded-2xl flex items-center justify-center", wfhActive ? "bg-white/20" : "bg-blue-50 text-blue-600")}>
                    <Home className="h-5 w-5" />
                </div>
                <span className={cn("text-[11px] font-semibold", wfhActive ? "text-white/90" : "text-[#6B7280]")}>No approval needed</span>
            </div>
            <p className="mt-4 text-lg font-bold">Work From Home</p>
            <p className={cn("text-sm mt-0.5", wfhActive ? "text-white/85" : "text-[#6B7280]")}>
                {wfhActive ? `Since ${fmtTime(activeSession!.checkin_time)} · tap to end`
                    : checkedIn ? "End your office session first" : "Start a remote work session"}
            </p>
        </button>
    );

    const permissionTile = (
        <button
            type="button"
            aria-expanded={showPermission}
            onClick={() => setShowPermission((v) => !v)}
            className={cn(tileBase, "focus-visible:ring-amber-500",
                showPermission ? "bg-amber-500 border-amber-500 text-white shadow-lg shadow-amber-200" : "bg-white border-[#E5E7EB] hover:border-amber-300 hover:shadow-md")}
        >
            <div className="flex items-center justify-between">
                <div className={cn("h-11 w-11 rounded-2xl flex items-center justify-center", showPermission ? "bg-white/20" : "bg-amber-50 text-amber-600")}>
                    <FileClock className="h-5 w-5" />
                </div>
                <span className={cn("text-[11px] font-semibold", showPermission ? "text-white/90" : "text-[#6B7280]")}>Admin approves</span>
            </div>
            <p className="mt-4 text-lg font-bold">Need Permission?</p>
            <p className={cn("text-sm mt-0.5", showPermission ? "text-white/85" : "text-[#6B7280]")}>
                {showPermission ? "Form open below · tap to close" : "1, 2 or 3 hours, or out of office"}
            </p>
        </button>
    );

    const kpis = [
        { label: "Working days", value: `${analytics.daysWorked} / ${analytics.expected}`, hint: `${analytics.attendancePct}% attendance`, icon: CalendarDays, tone: "bg-blue-50 text-blue-600" },
        { label: "Total hours", value: fmtHours(analytics.totalHours), hint: `${analytics.wfhDays} WFH day${analytics.wfhDays === 1 ? "" : "s"}`, icon: Clock, tone: "bg-emerald-50 text-emerald-600" },
        { label: "Avg hours / day", value: fmtHours(analytics.avgHours), hint: "On days worked", icon: TrendingUp, tone: "bg-indigo-50 text-indigo-600" },
        { label: "Late", value: String(analytics.late), hint: "Late arrivals", icon: TimerReset, tone: "bg-amber-50 text-amber-600" },
        { label: "Leave", value: String(analytics.leave), hint: "Approved leave days", icon: Plane, tone: "bg-violet-50 text-violet-600" },
        { label: "Absent", value: String(analytics.absent), hint: "Unmarked days", icon: UserX, tone: "bg-rose-50 text-rose-600" },
    ];

    return (
        <Layout>
            <div className="max-w-7xl mx-auto space-y-6 pb-16 animate-in fade-in duration-500">
                {/* Header */}
                <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
                    <div>
                        <h1 className="text-2xl sm:text-3xl font-bold text-[#1F2937] tracking-tight">My Attendance</h1>
                        <p className="text-sm text-[#6B7280] mt-1">Manage today's work and review your working days and hours.</p>
                    </div>
                    <p className="text-sm font-medium text-[#2456E5]">{format(new Date(), "EEEE, dd MMMM yyyy")}</p>
                </div>

                {todayHoliday && (
                    <div className="rounded-2xl border border-blue-200 bg-blue-50 px-5 py-4 flex items-center gap-3">
                        <CalendarDays className="h-5 w-5 text-blue-600 shrink-0" />
                        <p className="text-sm text-blue-900"><strong>{todayHoliday.name}</strong> is a company holiday. Check-in isn't required and today isn't counted as a working day.</p>
                    </div>
                )}

                {/* Three action buttons */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    {statusTile}
                    {wfhTile}
                    {permissionTile}
                </div>

                {/* Permission application opens only on demand */}
                {showPermission && (
                    <div className="animate-in slide-in-from-top-2 fade-in duration-300">
                        <PermissionRequestCard onClose={() => setShowPermission(false)} />
                    </div>
                )}

                {/* Filter bar */}
                <Card className="rounded-3xl border-[#E5E7EB] bg-white p-5 sm:p-6 space-y-4">
                    <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                        <div>
                            <h2 className="text-lg font-bold text-[#1F2937]">Working days &amp; hours</h2>
                            <p className="text-xs text-[#6B7280] mt-0.5">
                                {format(start, "dd MMM yyyy")} – {format(end, "dd MMM yyyy")}
                            </p>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                            {PERIODS.map((p) => (
                                <button
                                    key={p.id}
                                    type="button"
                                    onClick={() => { setPeriod(p.id); setVisibleRows(12); }}
                                    className={cn("rounded-full px-4 py-1.5 text-sm font-medium border transition-all",
                                        period === p.id ? "bg-[#2456E5] text-white border-[#2456E5] shadow-sm" : "bg-white text-[#6B7280] border-[#E5E7EB] hover:text-[#1F2937] hover:border-[#2456E5]/40")}
                                >
                                    {p.label}
                                </button>
                            ))}
                        </div>
                    </div>

                    {period === "custom" && (
                        <div className="flex flex-wrap items-end gap-3 animate-in fade-in duration-200">
                            <div className="space-y-1">
                                <label className="text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">From</label>
                                <Input type="date" value={from} max={to || todayKey} onChange={(e) => setFrom(e.target.value)} className="h-10 w-44 bg-white" />
                            </div>
                            <div className="space-y-1">
                                <label className="text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">To</label>
                                <Input type="date" value={to} min={from} max={todayKey} onChange={(e) => setTo(e.target.value)} className="h-10 w-44 bg-white" />
                            </div>
                        </div>
                    )}

                    {/* KPIs follow the selected period */}
                    <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
                        {kpis.map((k) => (
                            <div key={k.label} className="rounded-2xl border border-[#E5E7EB] bg-[#FAFAFB] p-4">
                                <div className="flex items-center justify-between">
                                    <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">{k.label}</p>
                                    <div className={cn("h-7 w-7 rounded-lg flex items-center justify-center", k.tone)}><k.icon className="h-3.5 w-3.5" /></div>
                                </div>
                                <p className="mt-2 text-xl font-bold text-[#1F2937] leading-tight">{k.value}</p>
                                <p className="text-[11px] text-[#6B7280] mt-0.5">{k.hint}</p>
                            </div>
                        ))}
                    </div>

                    {/* Attendance rate + daily hours */}
                    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                        <div className="rounded-2xl border border-[#E5E7EB] p-4">
                            <div className="flex items-center justify-between text-sm">
                                <span className="font-semibold text-[#1F2937]">Attendance rate</span>
                                <span className="font-bold text-[#2456E5]">{analytics.attendancePct}%</span>
                            </div>
                            <div className="mt-3 h-2.5 rounded-full bg-[#F3F4F6] overflow-hidden" role="progressbar" aria-valuenow={analytics.attendancePct} aria-valuemin={0} aria-valuemax={100}>
                                <div
                                    className={cn("h-full rounded-full transition-all duration-500", analytics.attendancePct >= 90 ? "bg-emerald-500" : analytics.attendancePct >= 75 ? "bg-amber-500" : "bg-rose-500")}
                                    style={{ width: `${analytics.attendancePct}%` }}
                                />
                            </div>
                            <p className="text-xs text-[#6B7280] mt-3">{analytics.daysWorked} of {analytics.expected} expected working days (Mon–Sat, holidays excluded).</p>
                            {upcomingHolidays.length > 0 && (
                                <p className="text-xs text-[#6B7280] mt-2">Next holiday: <strong className="text-[#1F2937]">{upcomingHolidays[0].name}</strong> · {format(new Date(`${upcomingHolidays[0].date}T00:00:00`), "dd MMM")}</p>
                            )}
                        </div>

                        <div className="lg:col-span-2 rounded-2xl border border-[#E5E7EB] p-4">
                            <div className="flex items-center justify-between text-sm mb-3">
                                <span className="font-semibold text-[#1F2937]">Daily hours</span>
                                <span className="text-xs text-[#6B7280]">Dashed line = 8h</span>
                            </div>
                            {chartRows.length === 0 ? (
                                <p className="h-28 flex items-center justify-center text-xs italic text-[#9CA3AF]">No records in this period.</p>
                            ) : (
                                <div className="relative h-28 flex items-end gap-1">
                                    <div className="absolute left-0 right-0 border-t border-dashed border-[#D1D5DB] pointer-events-none" style={{ bottom: `${(8 / maxHours) * 100}%` }} />
                                    {chartRows.map((r) => (
                                        <div key={r._key} className="flex-1 h-full flex items-end" title={`${format(new Date(r.date), "dd MMM")} · ${fmtHours(r._hours)} · ${r.status || "Present"}`}>
                                            <div
                                                className={cn("w-full rounded-t-md transition-all", r._mode === "WFH" ? "bg-blue-400" : r._hours >= 8 ? "bg-emerald-500" : r._hours > 0 ? "bg-amber-400" : "bg-gray-200")}
                                                style={{ height: `${Math.max(4, (r._hours / maxHours) * 100)}%` }}
                                            />
                                        </div>
                                    ))}
                                </div>
                            )}
                            <div className="flex flex-wrap gap-4 mt-3 text-[11px] text-[#6B7280]">
                                <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-sm bg-emerald-500" /> 8h+</span>
                                <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-sm bg-amber-400" /> Under 8h</span>
                                <span className="flex items-center gap-1.5"><i className="h-2 w-2 rounded-sm bg-blue-400" /> WFH</span>
                            </div>
                        </div>
                    </div>
                </Card>

                {/* Records */}
                <Card className="rounded-3xl border-[#E5E7EB] bg-white overflow-hidden">
                    <div className="p-5 sm:p-6 border-b border-[#E5E7EB] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                        <h3 className="text-lg font-bold text-[#1F2937]">
                            Daily records <span className="text-sm font-medium text-[#6B7280]">({tableRows.length})</span>
                        </h3>
                        <div className="flex items-center gap-2">
                            <Select value={statusFilter} onValueChange={(v) => { setStatusFilter(v as any); setVisibleRows(12); }}>
                                <SelectTrigger className="h-10 w-40 bg-white" aria-label="Filter by status"><SelectValue /></SelectTrigger>
                                <SelectContent className="bg-white">
                                    {STATUS_FILTERS.map((s) => <SelectItem key={s} value={s}>{s === "All" ? "All statuses" : s}</SelectItem>)}
                                </SelectContent>
                            </Select>
                            <Button variant="outline" onClick={exportCsv} className="h-10 rounded-xl"><Download className="h-4 w-4 mr-2" /> Export</Button>
                        </div>
                    </div>

                    {/* Custom date filter for daily records */}
                    <div className="px-5 sm:px-6 py-4 border-b border-[#E5E7EB] bg-[#FAFAFB] space-y-3">
                        <div className="flex flex-wrap items-end gap-3">
                            <div className="space-y-1">
                                <label htmlFor="rec-from" className="text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">From date</label>
                                <Input id="rec-from" type="date" value={recFrom} max={recTo || todayKey} onChange={(e) => { setRecFrom(e.target.value); setVisibleRows(12); }} className="h-10 w-44 bg-white" />
                            </div>
                            <div className="space-y-1">
                                <label htmlFor="rec-to" className="text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">To date</label>
                                <Input id="rec-to" type="date" value={recTo} min={recFrom} max={todayKey} onChange={(e) => { setRecTo(e.target.value); setVisibleRows(12); }} className="h-10 w-44 bg-white" />
                            </div>
                            <div className="flex flex-wrap gap-2 pb-0.5">
                                {[{ l: "Last 7 days", d: 7 }, { l: "Last 15 days", d: 15 }, { l: "Last 90 days", d: 90 }].map((q) => (
                                    <button key={q.d} type="button" onClick={() => setQuick(q.d)}
                                        className="rounded-full px-3 py-1.5 text-xs font-medium border border-[#E5E7EB] bg-white text-[#6B7280] hover:text-[#1F2937] hover:border-[#2456E5]/40 transition-all">
                                        {q.l}
                                    </button>
                                ))}
                                {customActive && (
                                    <button type="button" onClick={clearCustom} className="rounded-full px-3 py-1.5 text-xs font-medium border border-red-200 bg-red-50 text-red-600 hover:bg-red-100 transition-all">
                                        Clear dates
                                    </button>
                                )}
                            </div>
                        </div>
                        <p className="text-xs text-[#6B7280]">
                            {customActive
                                ? <>Showing <strong className="text-[#1F2937]">{recFrom ? format(new Date(`${recFrom}T00:00:00`), "dd MMM yyyy") : "the beginning"}</strong> to <strong className="text-[#1F2937]">{recTo ? format(new Date(`${recTo}T00:00:00`), "dd MMM yyyy") : "today"}</strong> · </>
                                : <>Showing the selected period above · </>}
                            <strong className="text-[#1F2937]">{tableSummary.days}</strong> day{tableSummary.days === 1 ? "" : "s"} worked · <strong className="text-[#1F2937]">{fmtHours(tableSummary.total)}</strong> total · <strong className="text-[#1F2937]">{fmtHours(tableSummary.avg)}</strong> avg/day
                        </p>
                    </div>

                    <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm">
                            <thead className="bg-[#FAFAFB]">
                                <tr className="border-b border-[#E5E7EB] text-[11px] uppercase tracking-wider text-[#6B7280]">
                                    {["Date", "Mode", "In", "Out", "Hours", "Status"].map((h) => <th key={h} className="py-3 px-5 sm:px-6 font-semibold">{h}</th>)}
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-[#F3F4F6]">
                                {loading ? (
                                    <tr><td colSpan={6} className="py-16 text-center"><Loader2 className="h-5 w-5 animate-spin text-[#2456E5] inline" /></td></tr>
                                ) : tableRows.length === 0 ? (
                                    <tr><td colSpan={6} className="py-16 text-center text-[#9CA3AF] text-sm">No records for this period and filter.</td></tr>
                                ) : tableRows.slice(0, visibleRows).map((r, i) => (
                                    <tr key={`${r._key}-${i}`} className="hover:bg-[#FAFAFB] transition-colors">
                                        <td className="py-3.5 px-5 sm:px-6">
                                            <p className="font-semibold text-[#1F2937]">{format(new Date(r.date), "dd MMM yyyy")}</p>
                                            <p className="text-xs text-[#6B7280]">{format(new Date(r.date), "EEEE")}</p>
                                        </td>
                                        <td className="py-3.5 px-5 sm:px-6">
                                            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-[#4B5563]">
                                                {r._mode === "WFH" ? <Home className="h-3.5 w-3.5 text-blue-500" /> : <Building2 className="h-3.5 w-3.5 text-emerald-600" />}
                                                {r._mode === "WFH" ? "Home" : "Office"}
                                            </span>
                                        </td>
                                        <td className="py-3.5 px-5 sm:px-6 text-[#4B5563]">{fmtTime(r.check_in_time)}</td>
                                        <td className="py-3.5 px-5 sm:px-6 text-[#4B5563]">{r._active ? <span className="text-emerald-600 font-medium">Working…</span> : fmtTime(r.check_out_time)}</td>
                                        <td className="py-3.5 px-5 sm:px-6">
                                            <span className={cn("text-xs font-semibold px-2.5 py-1 rounded-full border", r._active ? "bg-emerald-50 text-emerald-700 border-emerald-200 animate-pulse" : "bg-blue-50 text-blue-700 border-blue-100")}>
                                                {fmtHours(r._hours)}
                                            </span>
                                        </td>
                                        <td className="py-3.5 px-5 sm:px-6">
                                            <span className={cn("text-xs font-semibold px-2.5 py-1 rounded-full border capitalize", STATUS_STYLE[r._status] || "bg-gray-50 text-gray-700 border-gray-200")}>
                                                {r.status || "Present"}
                                            </span>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>

                    {tableRows.length > visibleRows && (
                        <div className="p-4 border-t border-[#F3F4F6] text-center">
                            <Button variant="ghost" onClick={() => setVisibleRows((n) => n + 15)} className="text-[#2456E5]">
                                Show more ({tableRows.length - visibleRows} remaining)
                            </Button>
                        </div>
                    )}
                </Card>
            </div>
        </Layout>
    );
}
