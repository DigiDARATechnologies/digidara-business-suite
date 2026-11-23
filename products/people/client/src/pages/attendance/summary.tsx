import { useEffect, useMemo, useState } from "react";
import { Layout } from "@/components/layout";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { AlertTriangle, CalendarCheck, CalendarDays, Download, Loader2, RefreshCw, Sparkles } from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";
import { AttendanceAnomalyModal } from "@/components/AttendanceAnomalyModal";

interface EmployeeAttendanceSummary {
    employee_id: number;
    employee_number: number;
    employee_name: string;
    email: string;
    department: string;
    designation: string;
    weekly_off: string;
    working_days: number;
    worked_days: number;
    remaining_working_days: number;
    absent_days: number;
    approved_leave_days: number;
    pending_leave_days: number;
    rejected_leave_days: number;
    applied_leave_days: number;
    non_applied_leave_days: number;
}

interface CompanyHoliday {
    date: string;
    day: string;
    name: string;
    type: string;
}

const leaveStatus = (employee: EmployeeAttendanceSummary) => {
    if (employee.absent_days === 0) {
        return {
            label: "No Leave",
            className: "border-gray-200 bg-gray-50 text-gray-600",
        };
    }
    if (employee.applied_leave_days > 0 && employee.non_applied_leave_days > 0) {
        return {
            label: "Applied + Non-applied",
            className: "border-orange-200 bg-orange-50 text-orange-700",
        };
    }
    if (employee.non_applied_leave_days > 0) {
        return {
            label: "Non-applied Leave",
            className: "border-red-200 bg-red-50 text-red-700",
        };
    }
    return {
        label: "Applied Leave",
        className: "border-emerald-200 bg-emerald-50 text-emerald-700",
    };
};

export default function AttendanceSummary() {
    const [showAnomalies, setShowAnomalies] = useState(false);
    const [month, setMonth] = useState(() => {
        const now = new Date();
        return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
    });
    const [employees, setEmployees] = useState<EmployeeAttendanceSummary[]>([]);
    const [holidays, setHolidays] = useState<CompanyHoliday[]>([]);
    const [selectedEmployee, setSelectedEmployee] = useState("All");
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const fetchSummary = async () => {
        setLoading(true);
        setError("");
        try {
            const response = await fetchWithAuth(`/api/attendance/monthly-summary?month=${month}`);
            const data = await response.json();
            if (!response.ok || !data.success) {
                throw new Error(data.message || "Unable to load attendance summary.");
            }
            const rows = data.data?.employees || [];
            setEmployees(rows);
            setHolidays(data.data?.holidays || []);
            setSelectedEmployee((current) =>
                current === "All" || rows.some((employee: EmployeeAttendanceSummary) => String(employee.employee_id) === current)
                    ? current
                    : "All"
            );
        } catch (err: any) {
            console.error("Attendance summary error:", err);
            setEmployees([]);
            setHolidays([]);
            setError(err?.message || "Unable to load attendance summary.");
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchSummary();
    }, [month]);

    const filteredEmployees = useMemo(() => {
        if (selectedEmployee === "All") return employees;
        return employees.filter((employee) => String(employee.employee_id) === selectedEmployee);
    }, [employees, selectedEmployee]);

    const monthLabel = new Date(`${month}-01T00:00:00`).toLocaleDateString("en-IN", {
        month: "long",
        year: "numeric",
    });

    const exportCsv = () => {
        if (!filteredEmployees.length) {
            toast.error("There are no attendance rows to export.");
            return;
        }
        const escapeCsv = (value: string | number) => `"${String(value ?? "").replace(/"/g, '""')}"`;
        const headers = [
            "Employee Name",
            "Working Days",
            "Worked Days",
            "Remaining Days",
            "Leave Days",
            "Applied Leave Days",
            "Non-applied Leave Days",
        ];
        const rows = filteredEmployees.map((employee) => [
            employee.employee_name,
            employee.working_days,
            employee.worked_days,
            employee.remaining_working_days,
            employee.absent_days,
            employee.applied_leave_days,
            employee.non_applied_leave_days,
        ]);
        const csv = [headers, ...rows]
            .map((row) => row.map((value) => escapeCsv(value)).join(","))
            .join("\n");
        const link = document.createElement("a");
        link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
        link.download = `Attendance_Summary_${month}.csv`;
        link.click();
        URL.revokeObjectURL(link.href);
    };

    return (
        <Layout>
            <div className="w-full min-w-0 space-y-5 pb-16">
                <div className="rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs">
                    <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
                        <div className="flex min-w-0 items-center gap-3">
                            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-blue-600 border border-blue-100">
                                <CalendarCheck className="h-5 w-5" />
                            </span>
                            <div className="min-w-0">
                                <h1 className="text-2xl font-bold text-slate-900 tracking-tight font-display">Attendance Summary</h1>
                                <p className="mt-0.5 text-xs text-slate-500">
                                    Employee working days, attendance logs, and leave status for {monthLabel}.
                                </p>
                            </div>
                        </div>
                        <div className="flex w-full flex-wrap items-center gap-2.5 lg:w-auto">
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={() => setShowAnomalies(true)}
                                className="h-9 rounded-lg border-amber-200 text-amber-700 bg-amber-50/60 hover:bg-amber-100 text-xs font-medium flex items-center gap-1.5"
                            >
                                <Sparkles className="h-3.5 w-3.5 text-amber-600" />
                                AI Anomalies
                            </Button>
                            <Button variant="outline" size="sm" onClick={fetchSummary} disabled={loading} className="h-9 rounded-lg border-slate-200 text-xs font-medium text-slate-700">
                                <RefreshCw className={`mr-1.5 h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
                                Refresh
                            </Button>
                            <Button size="sm" onClick={exportCsv} className="h-9 rounded-lg bg-blue-600 text-white hover:bg-blue-700 text-xs font-medium shadow-xs">
                                <Download className="mr-1.5 h-3.5 w-3.5" />
                                Export CSV
                            </Button>
                        </div>
                    </div>
                </div>

                <AttendanceAnomalyModal
                    isOpen={showAnomalies}
                    onClose={() => setShowAnomalies(false)}
                />

                {error && (
                    <div role="alert" className="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 p-3.5 text-red-800 text-xs">
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                        <div>
                            <p className="font-semibold">Unable to load attendance summary</p>
                            <p className="mt-0.5">{error}</p>
                        </div>
                    </div>
                )}

                <Card className="overflow-hidden rounded-xl border border-slate-200/90 bg-white shadow-xs">
                    <div className="border-b border-slate-200/80 p-4 sm:p-5">
                        <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
                            <div>
                                <h2 className="text-base font-bold text-slate-900">{monthLabel} Overview</h2>
                                <p className="mt-0.5 text-xs text-slate-500">
                                    {filteredEmployees.length} employee{filteredEmployees.length === 1 ? "" : "s"} listed
                                </p>
                            </div>
                            <div className="grid w-full grid-cols-1 gap-2.5 sm:grid-cols-2 lg:w-auto">
                                <div className="space-y-1">
                                    <label htmlFor="attendance-month-filter" className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                                        Select Month
                                    </label>
                                    <Input
                                        id="attendance-month-filter"
                                        type="month"
                                        value={month}
                                        onChange={(event) => setMonth(event.target.value)}
                                        className="h-9 text-xs rounded-lg border-slate-200 bg-white sm:w-44"
                                    />
                                </div>
                                <div className="space-y-1">
                                    <label className="block text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                                        Select Employee
                                    </label>
                                    <Select value={selectedEmployee} onValueChange={setSelectedEmployee}>
                                        <SelectTrigger className="h-9 text-xs rounded-lg border-slate-200 bg-white sm:w-56">
                                            <SelectValue placeholder="Select employee" />
                                        </SelectTrigger>
                                        <SelectContent>
                                            <SelectItem value="All">All employees</SelectItem>
                                            {employees.map((employee) => (
                                                <SelectItem key={employee.employee_id} value={String(employee.employee_id)}>
                                                    #{employee.employee_number} · {employee.employee_name}
                                                </SelectItem>
                                            ))}
                                        </SelectContent>
                                    </Select>
                                </div>
                            </div>
                        </div>
                    </div>

                    <div className="border-b border-[#E5E7EB] bg-blue-50/60 px-5 py-4">
                        <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
                            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white text-[#2563EB] shadow-sm">
                                <CalendarDays className="h-4 w-4" />
                            </span>
                            <div className="min-w-0 flex-1">
                                <p className="text-xs font-black uppercase tracking-wide text-blue-900">
                                    Company Holidays · {monthLabel}
                                </p>
                                {holidays.length > 0 ? (
                                    <div className="mt-2 flex flex-wrap gap-2">
                                        {holidays.map((holiday) => (
                                            <div
                                                key={holiday.date}
                                                className="rounded-xl border border-blue-200 bg-white px-3 py-2 shadow-sm"
                                            >
                                                <p className="text-sm font-bold text-[#1F2937]">{holiday.name}</p>
                                                <p className="mt-0.5 text-xs text-[#2563EB]">
                                                    {new Date(`${holiday.date}T00:00:00`).toLocaleDateString("en-IN", {
                                                        day: "2-digit",
                                                        month: "short",
                                                        year: "numeric",
                                                    })}
                                                    {" · "}{holiday.day} · {holiday.type}
                                                </p>
                                            </div>
                                        ))}
                                    </div>
                                ) : (
                                    <p className="mt-1 text-sm text-blue-700">
                                        No company-declared holidays in this month.
                                    </p>
                                )}
                                <p className="mt-2 text-[11px] text-blue-700">
                                    These dates are excluded automatically from Working Days, Remaining Days, Leave Days, and non-applied leave.
                                </p>
                            </div>
                        </div>
                    </div>

                    <div className="overflow-x-auto">
                        <Table className="min-w-[1020px] table-auto">
                            <TableHeader>
                                <TableRow className="bg-[#F8FAFC]">
                                    <TableHead className="min-w-[260px] pl-6 font-bold">Employee Name</TableHead>
                                    <TableHead className="min-w-[145px] text-center font-bold">Working Days</TableHead>
                                    <TableHead className="min-w-[120px] text-center font-bold">Worked Days</TableHead>
                                    <TableHead className="min-w-[130px] text-center font-bold">Remaining Days</TableHead>
                                    <TableHead className="min-w-[110px] text-center font-bold">Leave Days</TableHead>
                                    <TableHead className="min-w-[250px] pr-6 font-bold">Applied / Non-applied Leave</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {loading ? (
                                    <TableRow>
                                        <TableCell colSpan={6} className="h-48 text-center">
                                            <Loader2 className="mx-auto mb-3 h-7 w-7 animate-spin text-[#2563EB]" />
                                            <p className="text-sm text-[#6B7280]">Loading attendance...</p>
                                        </TableCell>
                                    </TableRow>
                                ) : filteredEmployees.length === 0 ? (
                                    <TableRow>
                                        <TableCell colSpan={6} className="h-48 text-center text-[#6B7280]">
                                            No employee records found.
                                        </TableCell>
                                    </TableRow>
                                ) : (
                                    filteredEmployees.map((employee) => {
                                        const status = leaveStatus(employee);
                                        return (
                                            <TableRow key={employee.employee_id} className="hover:bg-[#F8FAFC]">
                                                <TableCell className="pl-6">
                                                    <div className="flex items-center gap-3">
                                                        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-blue-100 text-xs font-black text-blue-700">
                                                            {employee.employee_name.charAt(0) || "E"}
                                                        </span>
                                                        <div>
                                                            <p className="whitespace-nowrap font-bold text-[#1F2937]">
                                                                {employee.employee_name}
                                                            </p>
                                                            <p className="mt-0.5 whitespace-nowrap text-xs text-[#6B7280]">
                                                                #{employee.employee_number} · {employee.designation} · {employee.department}
                                                            </p>
                                                        </div>
                                                    </div>
                                                </TableCell>
                                                <TableCell className="text-center text-lg font-black tabular-nums text-[#1F2937]">
                                                    {employee.working_days}
                                                </TableCell>
                                                <TableCell className="text-center text-lg font-black tabular-nums text-emerald-700">
                                                    {employee.worked_days}
                                                </TableCell>
                                                <TableCell className="text-center text-lg font-black tabular-nums text-blue-700">
                                                    {employee.remaining_working_days}
                                                </TableCell>
                                                <TableCell className="text-center text-lg font-black tabular-nums text-amber-700">
                                                    {employee.absent_days}
                                                </TableCell>
                                                <TableCell className="pr-6">
                                                    <Badge variant="outline" className={`${status.className} whitespace-nowrap font-bold`}>
                                                        {status.label}
                                                    </Badge>
                                                    <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs font-semibold">
                                                        <span className="text-emerald-700">
                                                            Applied: {employee.applied_leave_days}
                                                        </span>
                                                        <span className={employee.non_applied_leave_days > 0 ? "text-red-700" : "text-gray-500"}>
                                                            Non-applied: {employee.non_applied_leave_days}
                                                        </span>
                                                    </div>
                                                    {employee.applied_leave_days > 0 && (
                                                        <p className="mt-1 text-[10px] text-[#6B7280]">
                                                            Approved {employee.approved_leave_days} · Pending {employee.pending_leave_days}
                                                            {employee.rejected_leave_days > 0 && ` · Rejected ${employee.rejected_leave_days}`}
                                                        </p>
                                                    )}
                                                </TableCell>
                                            </TableRow>
                                        );
                                    })
                                )}
                            </TableBody>
                        </Table>
                    </div>

                    <div className="border-t border-[#E5E7EB] bg-[#F8FAFC] px-5 py-4 text-xs text-[#6B7280]">
                        <strong>Leave Days</strong> are elapsed working days without attendance.
                        <strong className="ml-1">Applied</strong> means a leave request exists;
                        <strong className="ml-1">Non-applied</strong> means no leave request was submitted.
                    </div>
                </Card>
            </div>
        </Layout>
    );
}
