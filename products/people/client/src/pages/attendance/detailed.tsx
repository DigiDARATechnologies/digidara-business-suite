import { useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Calendar, Download, Filter, Loader2, LogIn, LogOut, RefreshCw, Search, X } from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { isAttendanceStatusFilter, matchesAttendanceStatus } from "@/lib/attendance-status";

const getLocalDateValue = (date = new Date()) => {
    const timezoneOffset = date.getTimezoneOffset() * 60_000;
    return new Date(date.getTime() - timezoneOffset).toISOString().split("T")[0];
};

const getDateKey = (value: unknown) => {
    if (!value) return "";
    const text = String(value);
    const dateOnly = text.match(/^(\d{4}-\d{2}-\d{2})/);
    if (dateOnly) return dateOnly[1];

    const parsed = new Date(text);
    return Number.isNaN(parsed.getTime()) ? "" : getLocalDateValue(parsed);
};

const formatDate = (value: unknown) => {
    if (!value) return "Not recorded";
    const key = getDateKey(value);
    if (!key) return "Not recorded";
    const parsed = new Date(`${key}T00:00:00`);
    return parsed.toLocaleDateString("en-GB", {
        day: "2-digit",
        month: "short",
        year: "numeric"
    });
};

const formatTime = (value: unknown) => {
    if (!value) return "Not recorded";
    const text = String(value);
    const timeMatch = text.match(/(?:T|\s|^)(\d{1,2}):(\d{2})/);
    if (!timeMatch) return "Not recorded";

    const hours = Number(timeMatch[1]);
    const minutes = timeMatch[2];
    const suffix = hours >= 12 ? "PM" : "AM";
    return `${hours % 12 || 12}:${minutes} ${suffix}`;
};

const formatWorkingHours = (record: any, isActive: boolean) => {
    const status = String(record?.status || "").toLowerCase();
    if (status.includes("absent") || status.includes("leave") || status.includes("holiday")) return "Not applicable";

    if (isActive && record?.check_in_time) {
        const timeMatch = String(record.check_in_time).match(/(?:T|\s|^)(\d{1,2}):(\d{2})/);
        if (timeMatch) {
            const start = new Date();
            start.setHours(Number(timeMatch[1]), Number(timeMatch[2]), 0, 0);
            const totalMinutes = Math.max(0, Math.floor((Date.now() - start.getTime()) / 60_000));
            return `${Math.floor(totalMinutes / 60)}h ${totalMinutes % 60}m · Active`;
        }
    }

    const decimalHours = Number(record?.total_hours ?? record?.totalHours ?? 0);
    if (!Number.isFinite(decimalHours) || decimalHours <= 0) return "0h 0m";
    const hours = Math.floor(decimalHours);
    const minutes = Math.round((decimalHours - hours) * 60);
    return `${hours}h ${minutes}m`;
};

const getStatusClasses = (statusValue: unknown) => {
    const status = String(statusValue || "").toLowerCase();
    if (status.includes("holiday")) return "border-blue-200 bg-blue-50 text-blue-700";
    if (status.includes("present") || status.includes("active")) return "border-emerald-200 bg-emerald-50 text-emerald-700";
    if (status.includes("late")) return "border-amber-200 bg-amber-50 text-amber-700";
    if (status.includes("absent")) return "border-red-200 bg-red-50 text-red-700";
    if (status.includes("leave")) return "border-violet-200 bg-violet-50 text-violet-700";
    if (status.includes("wfh")) return "border-blue-200 bg-blue-50 text-blue-700";
    return "border-gray-200 bg-gray-100 text-gray-700";
};

const escapeCsv = (value: unknown) => `"${String(value ?? "").replace(/"/g, '""')}"`;

export default function AttendanceDetailed() {
    const initialParams = new URLSearchParams(window.location.search);
    const requestedStatus = initialParams.get("status")?.toLowerCase() || "all";
    const initialStatus = isAttendanceStatusFilter(requestedStatus) ? requestedStatus : "all";
    const requestedDate = initialParams.get("date");
    const initialDate = requestedDate?.toLowerCase() === "today"
        ? getLocalDateValue()
        : requestedDate?.match(/^\d{4}-\d{2}-\d{2}$/)?.[0] || "";

    const [records, setRecords] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [searchTerm, setSearchTerm] = useState("");
    const [statusFilter, setStatusFilter] = useState(initialStatus);
    const [startDate, setStartDate] = useState(initialDate);
    const [endDate, setEndDate] = useState(initialDate);
    const [holidays, setHolidays] = useState<any[]>([]);

    const fetchAttendance = async () => {
        setLoading(true);
        try {
            const params = new URLSearchParams();
            if (startDate && endDate && startDate === endDate) {
                params.set("date", startDate);
            } else {
                if (startDate) params.set("start_date", startDate);
                if (endDate) params.set("end_date", endDate);
            }

            const query = params.toString();
            const holidayParams = new URLSearchParams();
            if (startDate) holidayParams.set("start_date", startDate);
            if (endDate || startDate) holidayParams.set("end_date", endDate || startDate);
            const [response, holidayResponse] = await Promise.all([
                fetchWithAuth(`/api/attendance/${query ? `?${query}` : ""}`),
                fetchWithAuth(`/api/attendance/holidays?${holidayParams.toString()}`),
            ]);
            const [result, holidayResult] = await Promise.all([
                response.json(),
                holidayResponse.json(),
            ]);
            setRecords(response.ok && result.success && Array.isArray(result.data) ? result.data : []);
            setHolidays(
                holidayResponse.ok && holidayResult.success && Array.isArray(holidayResult.data)
                    ? holidayResult.data
                    : []
            );
        } catch (error) {
            console.error("Failed to load detailed attendance", error);
            setRecords([]);
            setHolidays([]);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchAttendance();
    }, [startDate, endDate]);

    const filteredRecords = records.filter((record) => {
        const employeeName = `${record?.first_name || ""} ${record?.last_name || ""}`.trim();
        const employeeId = String(record?.employee_number ?? record?.employeeNumber ?? record?.employee_id ?? record?.employeeId ?? "");
        const search = searchTerm.trim().toLowerCase();
        const matchesSearch = !search ||
            employeeName.toLowerCase().includes(search) ||
            employeeId.toLowerCase().includes(search);

        const matchesStatus = matchesAttendanceStatus(record?.status, statusFilter);

        return matchesSearch && matchesStatus;
    });

    const resetFilters = () => {
        setSearchTerm("");
        setStatusFilter("all");
        setStartDate("");
        setEndDate("");
    };

    const exportCsv = () => {
        if (!filteredRecords.length) return;
        const rows = filteredRecords.map((record) => {
            const name = `${record?.first_name || ""} ${record?.last_name || ""}`.trim() || "Unknown Employee";
            const isActive = getDateKey(record?.date) === getLocalDateValue() &&
                Boolean(record?.check_in_time) &&
                !record?.check_out_time;
            return [
                record?.employee_number ?? record?.employeeNumber ?? record?.employee_id ?? record?.employeeId ?? "",
                escapeCsv(name),
                escapeCsv(formatTime(record?.check_in_time)),
                escapeCsv(formatTime(record?.check_out_time)),
                escapeCsv(formatWorkingHours(record, isActive)),
                escapeCsv(record?.status || "Not set"),
                escapeCsv(record?.attendance_source || "MANUAL")
            ].join(",");
        });

        const csv = [
            "Employee ID,Employee Name,Check-In,Check-Out,Total Working Hours,Status,Source",
            ...rows
        ].join("\n");
        const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
        const link = document.createElement("a");
        link.href = url;
        link.download = `attendance_${getLocalDateValue()}.csv`;
        link.click();
        URL.revokeObjectURL(url);
    };

    return (
        <Layout>
            <div className="min-w-0 space-y-6 pb-12">
                <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
                    <div>
                        <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Detailed Attendance</h1>
                        <p className="mt-1 text-xs font-medium text-slate-500">Comprehensive workforce attendance log and check-in records.</p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                        <Button variant="outline" size="sm" onClick={fetchAttendance} className="h-8.5 rounded-lg border-slate-200 text-slate-700 hover:bg-slate-50 text-xs font-medium">
                            <RefreshCw className={`mr-1.5 h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
                            Refresh
                        </Button>
                        <Button size="sm" onClick={exportCsv} disabled={!filteredRecords.length} className="h-8.5 rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 text-xs font-medium shadow-xs">
                            <Download className="mr-1.5 h-3.5 w-3.5" />
                            Export CSV
                        </Button>
                    </div>
                </div>

                {holidays.length > 0 && (
                    <div className="rounded-xl border border-blue-200 bg-blue-50/70 px-4 py-3 text-blue-900">
                        <p className="text-xs font-bold uppercase tracking-wider text-blue-700">Company Holidays</p>
                        <div className="mt-2 flex flex-wrap gap-2">
                            {holidays.map((holiday: any) => (
                                <span key={holiday.date} className="rounded-lg border border-blue-200 bg-white px-2.5 py-1 text-xs font-semibold text-blue-950">
                                    {holiday.name} · {formatDate(holiday.date)}
                                </span>
                            ))}
                        </div>
                        <p className="mt-1.5 text-xs text-blue-700">These dates are excluded from attendance calculations.</p>
                    </div>
                )}

                <Card className="border-slate-200/90 bg-white shadow-xs rounded-xl">
                    <CardContent className="grid grid-cols-1 gap-2.5 p-3.5 sm:p-4 md:grid-cols-2 xl:grid-cols-5">
                        <div className="relative">
                            <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                            <Input
                                value={searchTerm}
                                onChange={(event) => setSearchTerm(event.target.value)}
                                placeholder="Search employee..."
                                className="h-9 pl-9 text-xs rounded-lg border-slate-200 focus:bg-white"
                            />
                        </div>
                        <div className="relative">
                            <Calendar className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                            <Input type="date" value={startDate} onChange={(event) => setStartDate(event.target.value)} className="h-9 pl-9 text-xs rounded-lg border-slate-200" aria-label="Start date" />
                        </div>
                        <div className="relative">
                            <Calendar className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                            <Input type="date" value={endDate} onChange={(event) => setEndDate(event.target.value)} className="h-9 pl-9 text-xs rounded-lg border-slate-200" aria-label="End date" />
                        </div>
                        <Select value={statusFilter} onValueChange={setStatusFilter}>
                            <SelectTrigger className="h-9 bg-white border-slate-200 text-xs rounded-lg">
                                <Filter className="mr-1.5 h-3.5 w-3.5 text-slate-400" />
                                <SelectValue placeholder="All Status" />
                            </SelectTrigger>
                            <SelectContent className="bg-white border-slate-200">
                                <SelectItem value="all" className="text-xs">All Status</SelectItem>
                                <SelectItem value="present" className="text-xs">Present</SelectItem>
                                <SelectItem value="late" className="text-xs">Late</SelectItem>
                                <SelectItem value="absent" className="text-xs">Absent</SelectItem>
                                <SelectItem value="leave" className="text-xs">Leave</SelectItem>
                                <SelectItem value="wfh" className="text-xs">Work From Home</SelectItem>
                                <SelectItem value="holiday" className="text-xs">Company Holiday</SelectItem>
                            </SelectContent>
                        </Select>
                        <Button variant="outline" size="sm" onClick={resetFilters} className="h-9 text-xs rounded-lg border-slate-200 text-slate-600 hover:bg-slate-50">
                            <X className="mr-1.5 h-3.5 w-3.5" />
                            Reset Filters
                        </Button>
                    </CardContent>
                </Card>

                <Card className="min-w-0 overflow-hidden border-slate-200/90 bg-white shadow-xs rounded-xl">
                    <CardHeader className="flex flex-row items-center justify-between border-b border-slate-200/80 px-4 py-3.5 sm:px-5">
                        <CardTitle className="text-sm font-bold text-slate-900">Attendance Log</CardTitle>
                        <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700">{filteredRecords.length} records</span>
                    </CardHeader>
                    <CardContent className="p-0">
                        <div className="overflow-x-auto">
                            <div className="hidden grid-cols-[.8fr_1.4fr_1fr_1fr_1fr_1fr_.7fr] gap-4 px-4 py-2.5 bg-slate-50/80 border-b border-slate-200 lg:grid">
                                {["Employee ID", "Employee Name", "Check-In", "Check-Out", "Working Hours", "Status", "Source"].map((heading) => (
                                    <p key={heading} className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{heading}</p>
                                ))}
                            </div>

                            <div className="divide-y divide-slate-100">
                                {loading ? (
                                    <div className="py-16 text-center">
                                        <Loader2 className="mx-auto h-6 w-6 animate-spin text-blue-600" />
                                        <p className="mt-2 text-xs font-medium text-slate-500">Loading attendance...</p>
                                    </div>
                                ) : filteredRecords.length === 0 ? (
                                    <div className="py-12 text-center text-xs font-medium text-slate-400">
                                        No attendance records found matching criteria.
                                    </div>
                                ) : filteredRecords.map((record) => {
                                    const employeeId = record?.employee_number ?? record?.employeeNumber ?? record?.employee_id ?? record?.employeeId ?? "—";
                                    const employeeName = `${record?.first_name || ""} ${record?.last_name || ""}`.trim() || record?.name || "Unknown Employee";
                                    const status = String(record?.status || "Not set");
                                    const isActive = getDateKey(record?.date) === getLocalDateValue() &&
                                        Boolean(record?.check_in_time) &&
                                        !record?.check_out_time;

                                    return (
                                        <div
                                            key={String(record?.id ?? `${employeeId}-${getDateKey(record?.date)}`)}
                                            className="grid min-w-0 grid-cols-2 gap-3 p-3.5 hover:bg-slate-50/60 transition-colors lg:grid-cols-[.8fr_1.4fr_1fr_1fr_1fr_1fr_.7fr] lg:items-center lg:px-4 lg:py-3"
                                        >
                                            <div className="min-w-0">
                                                <p className="mb-0.5 text-[10px] font-medium text-slate-400 lg:hidden">ID</p>
                                                <p className="text-xs font-semibold text-blue-600">#{employeeId}</p>
                                            </div>
                                            <div className="min-w-0">
                                                <p className="mb-0.5 text-[10px] font-medium text-slate-400 lg:hidden">Name</p>
                                                <p className="truncate text-xs font-semibold text-slate-900">{employeeName}</p>
                                                <p className="text-[11px] text-slate-400 mt-0.5">{formatDate(record?.date)}</p>
                                            </div>
                                            <div className="min-w-0">
                                                <p className="mb-0.5 text-[10px] font-medium text-slate-400 lg:hidden">Check-In</p>
                                                <p className="flex items-center gap-1 text-xs font-medium text-emerald-700">
                                                    <LogIn className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                                                    {formatTime(record?.check_in_time)}
                                                </p>
                                            </div>
                                            <div className="min-w-0">
                                                <p className="mb-0.5 text-[10px] font-medium text-slate-400 lg:hidden">Check-Out</p>
                                                <p className="flex items-center gap-1 text-xs font-medium text-slate-700">
                                                    <LogOut className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                                                    {record?.check_out_time ? formatTime(record.check_out_time) : isActive ? "Active" : "—"}
                                                </p>
                                            </div>
                                            <div className="min-w-0">
                                                <p className="mb-0.5 text-[10px] font-medium text-slate-400 lg:hidden">Hours</p>
                                                <p className={`text-xs font-medium ${isActive ? "text-emerald-700" : "text-slate-700"}`}>
                                                    {formatWorkingHours(record, isActive)}
                                                </p>
                                            </div>
                                            <div className="min-w-0">
                                                <p className="mb-0.5 text-[10px] font-medium text-slate-400 lg:hidden">Status</p>
                                                <span className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${getStatusClasses(status)}`}>
                                                    {status}
                                                </span>
                                            </div>
                                            <div className="min-w-0">
                                                <p className="mb-0.5 text-[10px] font-medium text-slate-400 lg:hidden">Source</p>
                                                <span className="inline-flex rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-medium text-slate-600">
                                                    {record?.attendance_source || "MANUAL"}
                                                </span>
                                            </div>
                                        </div>
                                    );
                                })}
                            </div>
                        </div>
                    </CardContent>
                </Card>
            </div>
        </Layout>
    );
}
