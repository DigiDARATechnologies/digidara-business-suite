import { useCallback, useEffect, useMemo, useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Building2, Calendar, Download, Filter, Loader2, RefreshCw, Search, X } from "lucide-react";
import {
    BoardRow, categoryStyle, exportRowsCsv, fetchBoard, formatDay, formatHours, formatTime, fullName,
    localDateValue, matchesCommon,
} from "@/lib/attendance-board";

type Mode = "present" | "out" | "wfh";

const CONFIG: Record<Mode, {
    title: string; subtitle: string; empty: string; liveOnly: boolean; filename: string;
    base: (r: BoardRow) => boolean;
    options: { value: string; label: string; test: (r: BoardRow) => boolean }[];
}> = {
    present: {
        title: "Currently Present",
        subtitle: "Employees who are checked in at the office right now.",
        empty: "Nobody is currently checked in.",
        liveOnly: true,
        filename: "currently_present",
        base: (r) => r.category === "present" || r.category === "late",
        options: [
            { value: "now", label: "In office now", test: (r) => r.currently_present },
            { value: "left", label: "Checked out", test: (r) => !r.currently_present && !!r.check_out_time },
            { value: "ontime", label: "On time", test: (r) => r.category === "present" },
            { value: "late", label: "Late arrivals", test: (r) => r.category === "late" },
            { value: "permission", label: "On permission", test: (r) => r.has_permission },
        ],
    },
    out: {
        title: "Out of Office",
        subtitle: "Employees on leave, approved out-of-office, or on a permission.",
        empty: "Nobody is out of office for this date.",
        liveOnly: false,
        filename: "out_of_office",
        base: (r) => r.category === "leave" || r.category === "out_of_office" || r.has_permission,
        options: [
            { value: "leave", label: "On leave", test: (r) => r.category === "leave" },
            { value: "ooo", label: "Out of office", test: (r) => r.category === "out_of_office" },
            { value: "permission", label: "Permission", test: (r) => r.has_permission },
        ],
    },
    wfh: {
        title: "Work From Home",
        subtitle: "Employees working remotely.",
        empty: "Nobody is working from home for this date.",
        liveOnly: false,
        filename: "work_from_home",
        base: (r) => r.category === "wfh",
        options: [
            { value: "active", label: "Working now", test: (r) => r.currently_present },
            { value: "done", label: "Session completed", test: (r) => !!r.check_out_time },
        ],
    },
};

export default function AttendanceCategory({ mode }: { mode: Mode }) {
    const cfg = CONFIG[mode];
    const [date, setDate] = useState(localDateValue());
    const [rows, setRows] = useState<BoardRow[]>([]);
    const [loading, setLoading] = useState(true);
    const [search, setSearch] = useState("");
    const [department, setDepartment] = useState("all");
    const [option, setOption] = useState("all");

    const load = useCallback(async (silent = false) => {
        if (!silent) setLoading(true);
        try {
            setRows(await fetchBoard(cfg.liveOnly ? localDateValue() : date));
        } catch (error) {
            console.error("Failed to load attendance", error);
            setRows([]);
        } finally {
            setLoading(false);
        }
    }, [date, cfg.liveOnly]);

    useEffect(() => { load(); }, [load]);
    useEffect(() => {
        if (!cfg.liveOnly) return;
        const id = window.setInterval(() => load(true), 60_000);
        return () => window.clearInterval(id);
    }, [cfg.liveOnly, load]);
    useEffect(() => { setOption("all"); setSearch(""); setDepartment("all"); }, [mode]);

    const baseRows = useMemo(() => rows.filter(cfg.base), [rows, cfg]);
    const departments = useMemo(
        () => Array.from(new Set(rows.map((r) => r.department).filter(Boolean) as string[])).sort(),
        [rows],
    );
    const filtered = useMemo(() => {
        const opt = cfg.options.find((o) => o.value === option);
        return baseRows.filter((r) => matchesCommon(r, search, department) && (!opt || opt.test(r)));
    }, [baseRows, cfg, option, search, department]);

    const reset = () => { setSearch(""); setDepartment("all"); setOption("all"); setDate(localDateValue()); };
    const shownDate = cfg.liveOnly ? localDateValue() : date;

    return (
        <Layout>
            <div className="min-w-0 space-y-6 pb-12">
                <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
                    <div>
                        <h1 className="text-3xl font-black text-[#1F2937]">{cfg.title}</h1>
                        <p className="mt-1 text-sm font-medium text-[#6B7280]">{cfg.subtitle} · {formatDay(shownDate)}</p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                        <Button variant="outline" onClick={() => load()} className="h-10 rounded-xl bg-white">
                            <RefreshCw className={`mr-2 h-4 w-4 ${loading ? "animate-spin" : ""}`} /> Refresh
                        </Button>
                        <Button onClick={() => exportRowsCsv(filtered, `${cfg.filename}_${shownDate}.csv`)} disabled={!filtered.length}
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
                        {!cfg.liveOnly && (
                            <div className="relative">
                                <Calendar className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6B7280]" />
                                <Input type="date" value={date} onChange={(e) => e.target.value && setDate(e.target.value)} className="h-11 pl-10" aria-label="Date" />
                            </div>
                        )}
                        <Select value={department} onValueChange={setDepartment}>
                            <SelectTrigger className="h-11 bg-white"><Building2 className="mr-2 h-4 w-4 text-[#6B7280]" /><SelectValue placeholder="All Departments" /></SelectTrigger>
                            <SelectContent className="bg-white">
                                <SelectItem value="all">All Departments</SelectItem>
                                {departments.map((d) => <SelectItem key={d} value={d}>{d}</SelectItem>)}
                            </SelectContent>
                        </Select>
                        <Select value={option} onValueChange={setOption}>
                            <SelectTrigger className="h-11 bg-white"><Filter className="mr-2 h-4 w-4 text-[#6B7280]" /><SelectValue placeholder="All" /></SelectTrigger>
                            <SelectContent className="bg-white">
                                <SelectItem value="all">All</SelectItem>
                                {cfg.options.map((o) => <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>)}
                            </SelectContent>
                        </Select>
                        <Button variant="outline" onClick={reset} className="h-11"><X className="mr-2 h-4 w-4" /> Reset</Button>
                    </CardContent>
                </Card>

                <Card className="min-w-0 overflow-hidden border-[#E5E7EB] bg-white shadow-sm">
                    <CardHeader className="flex flex-row items-center justify-between border-b border-[#E5E7EB] px-4 py-4 sm:px-6">
                        <CardTitle className="text-lg font-black text-[#1F2937]">{cfg.title}</CardTitle>
                        <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-bold text-blue-700">
                            {filtered.length} of {baseRows.length}
                        </span>
                    </CardHeader>
                    <CardContent className="overflow-x-auto p-3 sm:p-4">
                        {loading ? (
                            <div className="py-16 text-center"><Loader2 className="mx-auto h-7 w-7 animate-spin text-blue-600" /></div>
                        ) : filtered.length === 0 ? (
                            <div className="rounded-xl border border-dashed border-[#E5E7EB] py-16 text-center text-sm font-medium text-[#6B7280]">
                                {baseRows.length === 0 ? cfg.empty : "No employees match the selected filters."}
                            </div>
                        ) : (
                            <table className="w-full min-w-[720px] text-left text-sm">
                                <thead>
                                    <tr className="text-[10px] font-black uppercase tracking-wider text-[#6B7280]">
                                        {["ID", "Employee", "Department", "Check-In", "Check-Out", "Hours", "Status", "Details"].map((h) => <th key={h} className="px-3 py-2">{h}</th>)}
                                    </tr>
                                </thead>
                                <tbody>
                                    {filtered.map((r) => (
                                        <tr key={`${r.employee_id}-${r.date}`} className="border-t border-[#E5E7EB]">
                                            <td className="px-3 py-3 font-black text-blue-700">#{r.employee_id}</td>
                                            <td className="px-3 py-3"><p className="font-black text-[#1F2937]">{fullName(r)}</p><p className="text-[11px] text-[#6B7280]">{r.designation || ""}</p></td>
                                            <td className="px-3 py-3 text-[#374151]">{r.department || "—"}</td>
                                            <td className="px-3 py-3 font-bold text-emerald-700">{formatTime(r.check_in_time)}</td>
                                            <td className="px-3 py-3 font-bold text-blue-700">{r.check_out_time ? formatTime(r.check_out_time) : r.currently_present ? "Still working" : "—"}</td>
                                            <td className="px-3 py-3 font-bold">{formatHours(r.total_hours)}</td>
                                            <td className="px-3 py-3">
                                                <span className={`inline-flex rounded-full border px-2.5 py-1 text-[10px] font-black uppercase tracking-wider ${categoryStyle(r.category)}`}>{r.status}</span>
                                            </td>
                                            <td className="px-3 py-3 text-xs text-[#6B7280]">
                                                {r.has_permission && <span className="mr-2 rounded-full border border-fuchsia-200 bg-fuchsia-50 px-2 py-0.5 font-bold text-fuchsia-700">Permission {r.permission_time || (r.permission_hours ? `${r.permission_hours}h` : "")}</span>}
                                                {r.remarks}
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        )}
                    </CardContent>
                </Card>
            </div>
        </Layout>
    );
}

export const CurrentlyPresentPage = () => <AttendanceCategory mode="present" />;
export const OutOfOfficePage = () => <AttendanceCategory mode="out" />;
export const WorkFromHomePage = () => <AttendanceCategory mode="wfh" />;
