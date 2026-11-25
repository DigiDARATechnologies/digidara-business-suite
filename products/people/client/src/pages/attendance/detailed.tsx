import { useCallback, useEffect, useMemo, useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Building2, ChevronLeft, ChevronRight, Download, Filter, Loader2, RefreshCw, Search, X } from "lucide-react";
import {
    BoardRow, CalendarDay, categoryStyle, exportRowsCsv, fetchBoard, fetchCalendar, formatDay, formatHours,
    formatTime, fullName, localDateValue, matchesCommon,
} from "@/lib/attendance-board";

type StatusKey = "all" | "present" | "late" | "absent" | "permission" | "wfh" | "leave" | "out_of_office" | "holiday";

const STATUS_OPTIONS: { value: StatusKey; label: string; test: (r: BoardRow) => boolean }[] = [
    { value: "all", label: "All Status", test: () => true },
    { value: "present", label: "Present", test: (r) => r.category === "present" || r.category === "late" },
    { value: "late", label: "Late", test: (r) => r.category === "late" },
    { value: "absent", label: "Absent", test: (r) => r.category === "absent" },
    { value: "permission", label: "Permission", test: (r) => r.has_permission },
    { value: "wfh", label: "Work From Home", test: (r) => r.category === "wfh" },
    { value: "leave", label: "On Leave", test: (r) => r.category === "leave" },
    { value: "out_of_office", label: "Out of Office", test: (r) => r.category === "out_of_office" },
    { value: "holiday", label: "Company Holiday / Weekly Off", test: (r) => r.category === "holiday" || r.category === "weekly_off" },
];

const CHIPS: { key: Exclude<StatusKey, "all" | "holiday">; short: string; label: string; cls: string }[] = [
    { key: "present", short: "P", label: "Present", cls: "bg-emerald-100 text-emerald-700" },
    { key: "absent", short: "A", label: "Absent", cls: "bg-red-100 text-red-700" },
    { key: "permission", short: "Pm", label: "Permission", cls: "bg-fuchsia-100 text-fuchsia-700" },
    { key: "wfh", short: "W", label: "WFH", cls: "bg-sky-100 text-sky-700" },
    { key: "leave", short: "L", label: "Leave", cls: "bg-violet-100 text-violet-700" },
    { key: "out_of_office", short: "O", label: "Out of Office", cls: "bg-orange-100 text-orange-700" },
    { key: "late", short: "Lt", label: "Late", cls: "bg-amber-100 text-amber-700" },
];

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const monthOf = (date: string) => date.slice(0, 7);
const shiftMonth = (month: string, delta: number) => {
    const [y, m] = month.split("-").map(Number);
    const d = new Date(y, m - 1 + delta, 1);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
};
const monthTitle = (month: string) =>
    new Date(`${month}-01T00:00:00`).toLocaleDateString("en-GB", { month: "long", year: "numeric" });

export default function AttendanceDetailed() {
    const params = new URLSearchParams(window.location.search);
    const requestedStatus = (params.get("status") || "all").toLowerCase();
    const requestedDate = params.get("date");
    const today = localDateValue();
    const initialDate = requestedDate?.toLowerCase() === "today"
        ? today
        : requestedDate?.match(/^\d{4}-\d{2}-\d{2}$/)?.[0] || today;

    const [selectedDate, setSelectedDate] = useState(initialDate);
    const [month, setMonth] = useState(monthOf(initialDate));
    const [status, setStatus] = useState<StatusKey>(
        STATUS_OPTIONS.some((o) => o.value === requestedStatus) ? (requestedStatus as StatusKey) : "all",
    );
    const [department, setDepartment] = useState("all");
    const [search, setSearch] = useState("");
    const [rows, setRows] = useState<BoardRow[]>([]);
    const [calendar, setCalendar] = useState<CalendarDay[]>([]);
    const [loadingDay, setLoadingDay] = useState(true);
    const [loadingCal, setLoadingCal] = useState(true);

    const loadDay = useCallback(async () => {
        setLoadingDay(true);
        try { setRows(await fetchBoard(selectedDate)); }
        catch (error) { console.error("Failed to load day attendance", error); setRows([]); }
        finally { setLoadingDay(false); }
    }, [selectedDate]);

    const loadCalendar = useCallback(async () => {
        setLoadingCal(true);
        try { setCalendar((await fetchCalendar(month, department === "all" ? "" : department)).days); }
        catch (error) { console.error("Failed to load attendance calendar", error); setCalendar([]); }
        finally { setLoadingCal(false); }
    }, [month, department]);

    useEffect(() => { loadDay(); }, [loadDay]);
    useEffect(() => { loadCalendar(); }, [loadCalendar]);

    const selectDate = (value: string) => {
        if (!value) return;
        setSelectedDate(value);
        setMonth(monthOf(value));
    };

    const departments = useMemo(
        () => Array.from(new Set(rows.map((r) => r.department).filter(Boolean) as string[])).sort(),
        [rows],
    );

    const dayRows = useMemo(() => rows.filter((r) => matchesCommon(r, "", department)), [rows, department]);
    const counts = useMemo(() => {
        const c: Record<string, number> = {};
        for (const o of STATUS_OPTIONS) c[o.value] = dayRows.filter(o.test).length;
        return c;
    }, [dayRows]);

    const filtered = useMemo(() => {
        const test = STATUS_OPTIONS.find((o) => o.value === status)?.test ?? (() => true);
        return dayRows.filter((r) => matchesCommon(r, search, "all") && test(r));
    }, [dayRows, status, search]);

    // Calendar grid (Monday-first) with leading blanks.
    const cells = useMemo(() => {
        const first = new Date(`${month}-01T00:00:00`);
        const lead = (first.getDay() + 6) % 7;
        const byDate = new Map(calendar.map((d) => [d.date, d]));
        const out: (CalendarDay | { date: string; blank: true } | null)[] = Array(lead).fill(null);
        const last = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
        for (let n = 1; n <= last; n++) {
            const date = `${month}-${String(n).padStart(2, "0")}`;
            out.push(byDate.get(date) ?? { date, blank: true });
        }
        return out;
    }, [calendar, month]);

    const cellValue = (day: CalendarDay, key: StatusKey) => key === "holiday" ? (day.is_holiday || day.is_weekly_off ? 1 : 0) : (day as any)[key] as number;

    const reset = () => {
        setSearch(""); setStatus("all"); setDepartment("all"); selectDate(localDateValue());
    };
    const refresh = () => { loadDay(); loadCalendar(); };

    return (
        <Layout>
            <div className="attendance-detailed-page min-w-0 space-y-6 pb-12">
                <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
                    <div>
                        <h1 className="text-3xl font-black text-[#1F2937]">Detailed Attendance</h1>
                        <p className="mt-1 text-sm font-medium text-[#6B7280]">Present, absent, permission, WFH and leave — pick any date on the calendar for its full detail.</p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                        <Button variant="outline" onClick={refresh} className="h-10 rounded-xl bg-white">
                            <RefreshCw className={`mr-2 h-4 w-4 ${loadingDay || loadingCal ? "animate-spin" : ""}`} /> Refresh
                        </Button>
                        <Button onClick={() => exportRowsCsv(filtered, `attendance_${selectedDate}.csv`)} disabled={!filtered.length}
                            className="h-10 rounded-xl bg-emerald-600 text-white hover:bg-emerald-700">
                            <Download className="mr-2 h-4 w-4" /> Export
                        </Button>
                    </div>
                </div>

                <Card className="border-[#E5E7EB] bg-white shadow-sm">
                    <CardContent className="grid grid-cols-1 gap-3 p-4 md:grid-cols-2 xl:grid-cols-5">
                        <div className="relative">
                            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6B7280]" />
                            <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search name, ID or role" className="h-11 pl-10" />
                        </div>
                        <Input type="date" value={selectedDate} onChange={(e) => selectDate(e.target.value)} className="h-11" aria-label="Date" />
                        <Select value={department} onValueChange={setDepartment}>
                            <SelectTrigger className="h-11 bg-white"><Building2 className="mr-2 h-4 w-4 text-[#6B7280]" /><SelectValue placeholder="All Departments" /></SelectTrigger>
                            <SelectContent className="bg-white">
                                <SelectItem value="all">All Departments</SelectItem>
                                {departments.map((d) => <SelectItem key={d} value={d}>{d}</SelectItem>)}
                            </SelectContent>
                        </Select>
                        <Select value={status} onValueChange={(v) => setStatus(v as StatusKey)}>
                            <SelectTrigger className="h-11 bg-white"><Filter className="mr-2 h-4 w-4 text-[#6B7280]" /><SelectValue /></SelectTrigger>
                            <SelectContent className="bg-white">
                                {STATUS_OPTIONS.map((o) => <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>)}
                            </SelectContent>
                        </Select>
                        <Button variant="outline" onClick={reset} className="h-11"><X className="mr-2 h-4 w-4" /> Reset</Button>
                    </CardContent>
                </Card>

                <div className="grid min-w-0 gap-6 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
                    <Card className="min-w-0 border-[#E5E7EB] bg-white shadow-sm">
                        <CardHeader className="flex flex-row items-center justify-between border-b border-[#E5E7EB] px-4 py-4">
                            <CardTitle className="text-lg font-black text-[#1F2937]">{monthTitle(month)}</CardTitle>
                            <div className="flex items-center gap-1">
                                <Button variant="outline" size="icon" className="h-9 w-9" onClick={() => setMonth(shiftMonth(month, -1))} aria-label="Previous month"><ChevronLeft className="h-4 w-4" /></Button>
                                <Button variant="outline" className="h-9" onClick={() => selectDate(localDateValue())}>Today</Button>
                                <Button variant="outline" size="icon" className="h-9 w-9" onClick={() => setMonth(shiftMonth(month, 1))} aria-label="Next month"><ChevronRight className="h-4 w-4" /></Button>
                            </div>
                        </CardHeader>
                        <CardContent className="p-3 sm:p-4">
                            <div className="mb-3 flex flex-wrap gap-2">
                                {CHIPS.map((c) => (
                                    <span key={c.key} className={`rounded-full px-2 py-0.5 text-[10px] font-black ${c.cls}`}>{c.short} {c.label}</span>
                                ))}
                            </div>
                            <div className={`grid grid-cols-7 gap-1.5 ${loadingCal ? "opacity-60" : ""}`}>
                                {WEEKDAYS.map((w) => <p key={w} className="py-1 text-center text-[10px] font-black uppercase tracking-wider text-[#6B7280]">{w}</p>)}
                                {cells.map((cell, i) => {
                                    if (!cell) return <div key={`b${i}`} />;
                                    const date = cell.date;
                                    const dayNum = Number(date.slice(8));
                                    const full = "present" in cell ? cell : null;
                                    const isSelected = date === selectedDate;
                                    const dim = status !== "all" && full && cellValue(full, status) === 0;
                                    const chips = full
                                        ? (status === "all" ? CHIPS : CHIPS.filter((c) => c.key === status)).filter((c) => cellValue(full, c.key) > 0)
                                        : [];
                                    const nonWorking = full && (full.is_holiday || full.is_weekly_off);
                                    return (
                                        <button
                                            type="button"
                                            key={date}
                                            onClick={() => selectDate(date)}
                                            title={full ? `${formatDay(date)}${full.is_holiday ? " · Company holiday" : full.is_weekly_off ? " · Weekly off" : ""}` : formatDay(date)}
                                            className={`flex min-h-[78px] flex-col items-stretch rounded-lg border p-1.5 text-left transition ${
                                                isSelected ? "border-blue-600 ring-2 ring-blue-200 bg-blue-50"
                                                    : nonWorking ? "border-blue-100 bg-blue-50/50" : "border-[#E5E7EB] bg-white hover:border-blue-300"
                                            } ${dim ? "opacity-40" : ""}`}
                                        >
                                            <span className={`text-xs font-black ${date === today ? "text-blue-700" : "text-[#1F2937]"}`}>
                                                {dayNum}{date === today && <span className="ml-1 text-[9px] font-bold uppercase text-blue-600">today</span>}
                                            </span>
                                            {nonWorking && <span className="mt-0.5 text-[9px] font-bold uppercase text-blue-600">{full!.is_holiday ? "Holiday" : "Off"}</span>}
                                            <span className="mt-1 flex flex-wrap gap-0.5">
                                                {chips.map((c) => (
                                                    <span key={c.key} className={`rounded px-1 text-[9px] font-black leading-4 ${c.cls}`}>{c.short}{cellValue(full!, c.key)}</span>
                                                ))}
                                            </span>
                                        </button>
                                    );
                                })}
                            </div>
                        </CardContent>
                    </Card>

                    <Card className="min-w-0 overflow-hidden border-[#E5E7EB] bg-white shadow-sm">
                        <CardHeader className="border-b border-[#E5E7EB] px-4 py-4 sm:px-6">
                            <div className="flex items-center justify-between gap-2">
                                <CardTitle className="text-lg font-black text-[#1F2937]">{formatDay(selectedDate)}</CardTitle>
                                <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-bold text-blue-700">{filtered.length} records</span>
                            </div>
                            <div className="mt-3 flex flex-wrap gap-2">
                                {STATUS_OPTIONS.filter((o) => o.value !== "all").map((o) => (
                                    <button key={o.value} type="button" onClick={() => setStatus(status === o.value ? "all" : o.value)}
                                        className={`rounded-full border px-2.5 py-1 text-[11px] font-black transition ${status === o.value ? "border-blue-600 bg-blue-600 text-white" : "border-[#E5E7EB] bg-white text-[#374151] hover:border-blue-300"}`}>
                                        {o.label.replace(" / Weekly Off", "")} · {counts[o.value] ?? 0}
                                    </button>
                                ))}
                            </div>
                        </CardHeader>
                        <CardContent className="max-h-[640px] space-y-2 overflow-y-auto p-3 sm:p-4">
                            {loadingDay ? (
                                <div className="py-16 text-center"><Loader2 className="mx-auto h-7 w-7 animate-spin text-blue-600" /></div>
                            ) : filtered.length === 0 ? (
                                <div className="rounded-xl border border-dashed border-[#E5E7EB] py-16 text-center text-sm font-medium text-[#6B7280]">
                                    {dayRows.length === 0 ? "No attendance data for this date." : "No employees match the selected filters."}
                                </div>
                            ) : filtered.map((r) => (
                                <div key={`${r.employee_id}-${r.date}`} className="rounded-xl border border-[#E5E7EB] p-3">
                                    <div className="flex items-start justify-between gap-2">
                                        <div className="min-w-0">
                                            <p className="truncate text-sm font-black text-[#1F2937]">{fullName(r)} <span className="text-xs font-bold text-blue-700">#{r.employee_id}</span></p>
                                            <p className="text-[11px] text-[#6B7280]">{[r.designation, r.department].filter(Boolean).join(" · ")}</p>
                                        </div>
                                        <div className="flex shrink-0 flex-wrap justify-end gap-1">
                                            <span className={`rounded-full border px-2 py-0.5 text-[10px] font-black uppercase tracking-wider ${categoryStyle(r.category)}`}>{r.status}</span>
                                            {r.has_permission && <span className="rounded-full border border-fuchsia-200 bg-fuchsia-50 px-2 py-0.5 text-[10px] font-black uppercase text-fuchsia-700">Permission</span>}
                                        </div>
                                    </div>
                                    <div className="mt-2 grid grid-cols-3 gap-2 text-xs">
                                        <p><span className="block text-[9px] font-black uppercase text-[#6B7280]">Check-In</span><span className="font-bold text-emerald-700">{formatTime(r.check_in_time)}</span></p>
                                        <p><span className="block text-[9px] font-black uppercase text-[#6B7280]">Check-Out</span><span className="font-bold text-blue-700">{r.check_out_time ? formatTime(r.check_out_time) : r.currently_present ? "Still working" : "—"}</span></p>
                                        <p><span className="block text-[9px] font-black uppercase text-[#6B7280]">Hours</span><span className="font-bold">{formatHours(r.total_hours)}</span></p>
                                    </div>
                                    {(r.remarks || r.has_permission) && (
                                        <p className="mt-2 text-[11px] text-[#6B7280]">
                                            {r.has_permission && <span className="font-bold text-fuchsia-700">Permission {r.permission_time || (r.permission_hours ? `${r.permission_hours}h` : "")}{r.remarks ? " · " : ""}</span>}
                                            {r.remarks}
                                        </p>
                                    )}
                                </div>
                            ))}
                        </CardContent>
                    </Card>
                </div>
            </div>
        </Layout>
    );
}
