import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { format } from "date-fns";
import { MapPin, Clock, Fingerprint, Download, ChevronLeft, ChevronRight, CheckCircle2, AlertTriangle, FileText, LogOut, LogIn, CalendarDays } from "lucide-react";
import { cn } from "@/lib/utils";
import { toast } from "sonner";
import { useAuth } from "@/hooks/use-auth-hook";
import { useCheckInReliable } from "@/hooks/use-checkin-reliable";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { Loader2 } from "lucide-react";

export default function EmployeeAttendance() {
    const { user } = useAuth();
    const { 
        handleCheckIn, 
        handleCheckOut,
        checkTodayStatus, 
        todayStatus, 
        isCheckingIn, 
        isCheckingOut,
        isLoadingStatus,
        gpsError
    } = useCheckInReliable();

    const [isCheckedIn, setIsCheckedIn] = useState(false);
    const [checkInTime, setCheckInTime] = useState<Date | null>(null);
    const [elapsedTime, setElapsedTime] = useState("0h 0m");
    const [stats, setStats] = useState<any>({ present: 0, absent: 0, late: 0, avg: 0 });
    const [attendanceRecords, setAttendanceRecords] = useState<any[]>([]);
    const [holidays, setHolidays] = useState<any[]>([]);
    const [locationName, setLocationName] = useState("Locating...");

    const employeeId = user?.employee_id || user?.id;

    useEffect(() => {
        if (employeeId) {
            checkTodayStatus(employeeId);
            fetchAttendanceData();
        }
    }, [employeeId]);

    // Sync local state with hook state (Local HRMS check-in)
    useEffect(() => {
        if (todayStatus?.checkedIn && todayStatus.data) {
            setIsCheckedIn(true);
            setCheckInTime(new Date(todayStatus.data.checkin_time));
        } else if (todayStatus && !todayStatus.checkedIn) {
            setIsCheckedIn(false);
            setCheckInTime(null);
        }
    }, [todayStatus]);

    useEffect(() => {
        if (isCheckedIn && checkInTime) {
            const interval = setInterval(() => {
                const now = new Date();
                const diff = now.getTime() - checkInTime.getTime();
                const hours = Math.floor(diff / (1000 * 60 * 60));
                const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));
                setElapsedTime(`${hours}h ${minutes}m`);
            }, 60000);
            return () => clearInterval(interval);
        }
    }, [isCheckedIn, checkInTime]);

    const fetchAttendanceData = async () => {
        if (!employeeId) return;
        try {
            const res = await fetchWithAuth(`/api/attendance/employee/${employeeId}`);
            const json = await res.json();
            
            if (json.success && json.data) {
                const records = json.data.records || [];
                setAttendanceRecords(records);
                setHolidays(json.data.holidays || []);
                
                // --- KPI & LIVE STATUS DATA LINK ---
                const todayStr = format(new Date(), "yyyy-MM-dd");
                let totalWorkingHours = 0;
                let validDaysCount = 0;
                let foundTodayActive = false;
                let todayActiveCheckIn = null;

                records.forEach((r: any) => {
                    if (!r.date) return;
                    const rDate = format(new Date(r.date), "yyyy-MM-dd");
                    const isToday = rDate === todayStr;
                    const isActive = isToday && r.check_in_time && !r.check_out_time;
                    
                    let dayHours = parseFloat(r.total_hours || 0);
                    if (isActive) {
                        foundTodayActive = true;
                        todayActiveCheckIn = r.check_in_time;
                        const timeMatch = r.check_in_time.match(/(\d{1,2}):(\d{2})/);
                        if (timeMatch) {
                            const start = new Date();
                            start.setHours(parseInt(timeMatch[1]), parseInt(timeMatch[2]), 0);
                            dayHours = (new Date().getTime() - start.getTime()) / (1000 * 60 * 60);
                        }
                    }

                    if (dayHours > 0) {
                        totalWorkingHours += dayHours;
                        validDaysCount++;
                    }
                });

                setStats({
                    present: json.data.total_present || 0,
                    absent: json.data.total_absent || 0, 
                    late: records.filter((r: any) => r.status?.toLowerCase() === 'late').length,
                    leave: json.data.total_leave || 0,
                    avg: validDaysCount > 0 
                        ? formatDecimalToDuration(totalWorkingHours / validDaysCount)
                        : "0h 0m"
                });

                if (foundTodayActive && todayActiveCheckIn) {
                    setIsCheckedIn(true);
                    setCheckInTime(new Date(`${todayStr}T${todayActiveCheckIn}`));
                } else {
                    const latestRecord = records[0]; // If finished today, check_out_time exists
                    if (latestRecord && format(new Date(latestRecord.date), "yyyy-MM-dd") === todayStr && latestRecord.check_out_time) {
                        setIsCheckedIn(false);
                        setCheckInTime(null);
                    }
                }
            }
        } catch (e) {
            console.error("Failed to fetch attendance:", e);
        }
    };

    const formatDecimalToDuration = (decimalHours: string | number | null) => {
        const hoursNum = parseFloat(String(decimalHours || 0));
        if (isNaN(hoursNum) || hoursNum === 0) return "0h 0m";
        
        const h = Math.floor(hoursNum);
        const m = Math.round((hoursNum - h) * 60);
        return `${h}h ${m}m`;
    };

    const getLiveDuration = (checkInTimeStr: string | null) => {
        if (!checkInTimeStr) return "0h 0m";
        try {
            const timeMatch = checkInTimeStr.match(/(\d{1,2}):(\d{2})/);
            if (!timeMatch) return "0h 0m";
            
            const startHours = parseInt(timeMatch[1]);
            const startMins = parseInt(timeMatch[2]);
            
            const now = new Date();
            const start = new Date(now);
            start.setHours(startHours, startMins, 0);
            
            const diffMs = now.getTime() - start.getTime();
            if (diffMs < 0) return "0h 0m";
            
            const totalMinutes = Math.floor(diffMs / (1000 * 60));
            const h = Math.floor(totalMinutes / 60);
            const m = totalMinutes % 60;
            return `${h}h ${m}m`;
        } catch (e) {
            return "0h 0m";
        }
    };

    const formatTime = (timeStr: string | null) => {
        if (!timeStr) return "-";
        const timeMatch = timeStr.match(/(\d{1,2}):(\d{2})/);
        if (timeMatch) {
            let h = parseInt(timeMatch[1]);
            const m = timeMatch[2];
            const ampm = h >= 12 ? 'pm' : 'am';
            return `${h % 12 || 12}:${m} ${ampm}`;
        }
        return "-";
    };

    const handleExportCSV = () => {
        if (!attendanceRecords.length) {
            toast.error("No records found to export");
            return;
        }

        const headers = ["Date,In,Out,Duration,Status"];
        const todayStr = format(new Date(), "yyyy-MM-dd");
        const rows = attendanceRecords.map(log => {
            const dateStr = format(new Date(log.date), "dd MMM yyyy");
            const inStr = formatTime(log.check_in_time);
            const outStr = formatTime(log.check_out_time);
            
            const isToday = format(new Date(log.date), "yyyy-MM-dd") === todayStr;
            const isActive = isToday && log.check_in_time && !log.check_out_time;
            const durationStr = isActive ? getLiveDuration(log.check_in_time) : formatDecimalToDuration(log.total_hours);
            
            const statusStr = log.status || "Present";
            return `${dateStr},${inStr},${outStr},${durationStr},${statusStr}`;
        });

        const csvContent = headers.concat(rows).join("\n");
        const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.setAttribute("href", url);
        link.setAttribute("download", `Attendance_Report_${user?.username || "Employee"}.csv`);
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        
        toast.success("Attendance report downloaded successfully");
    };

    const handleCheckInToggle = async () => {
        if (!employeeId) return;
        let succeeded = false;
        if (!isCheckedIn) {
            succeeded = await handleCheckIn(Number(employeeId));
        } else {
            succeeded = await handleCheckOut(Number(employeeId));
        }
        if (succeeded) {
            await checkTodayStatus(Number(employeeId));
            await fetchAttendanceData();
        }
    };

    const todayKey = format(new Date(), "yyyy-MM-dd");
    const todayHoliday = holidays.find((holiday: any) => holiday.date === todayKey);
    const upcomingHolidays = holidays
        .filter((holiday: any) => holiday.date >= todayKey)
        .slice(0, 4);
    const activeSession = todayStatus?.sessions?.find((session) => !session.checkout_time);
    const activeWorkMode = activeSession?.work_mode || todayStatus?.data?.work_mode;
    const isWfhSession = isCheckedIn && activeWorkMode === "WFH";

    return (
        <Layout>
            <div className="max-w-7xl mx-auto space-y-6 pb-16">
                {/* Header */}
                <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center bg-white p-5 sm:p-6 rounded-xl border border-slate-200/90 shadow-xs gap-4">
                    <div>
                        <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Attendance & Clock In</h1>
                        <p className="text-slate-500 mt-1 text-xs font-medium">Log your daily presence, track office geofence sessions, and review history.</p>
                    </div>
                </div>

                {todayHoliday && (
                    <Card className="rounded-xl border-blue-200 bg-blue-50/70 p-4 sm:p-5 shadow-xs">
                        <div className="flex items-start gap-3.5">
                            <div className="rounded-lg bg-blue-100 p-2 text-blue-700 shrink-0">
                                <CalendarDays className="h-5 w-5" />
                            </div>
                            <div>
                                <p className="text-xs font-bold uppercase tracking-wider text-blue-700">Company Holiday Today</p>
                                <h2 className="mt-0.5 text-lg font-bold text-blue-950">{todayHoliday.name}</h2>
                                <p className="mt-0.5 text-xs text-blue-700">
                                    Check-in is not required. Today is not counted as a working or absent day.
                                </p>
                            </div>
                        </div>
                    </Card>
                )}

                {/* KPI ROW */}
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
                    <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs p-4 sm:p-5">
                        <div className="flex justify-between items-start">
                            <div>
                                <p className="text-xs font-medium text-slate-500">Days Present</p>
                                <p className="text-2xl sm:text-3xl font-bold text-slate-900 font-display tabular-nums mt-1">{stats.present}</p>
                            </div>
                            <div className="h-9 w-9 rounded-lg bg-emerald-50 text-emerald-600 border border-emerald-100 flex items-center justify-center">
                                <CheckCircle2 className="h-4.5 w-4.5" />
                            </div>
                        </div>
                    </Card>
                    <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs p-4 sm:p-5">
                        <div className="flex justify-between items-start">
                            <div>
                                <p className="text-xs font-medium text-slate-500">Days Absent</p>
                                <p className="text-2xl sm:text-3xl font-bold text-slate-900 font-display tabular-nums mt-1">{stats.absent}</p>
                            </div>
                            <div className="h-9 w-9 rounded-lg bg-rose-50 text-rose-600 border border-rose-100 flex items-center justify-center">
                                <AlertTriangle className="h-4.5 w-4.5" />
                            </div>
                        </div>
                    </Card>
                    <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs p-4 sm:p-5">
                        <div className="flex justify-between items-start">
                            <div>
                                <p className="text-xs font-medium text-slate-500">Late Check-ins</p>
                                <p className="text-2xl sm:text-3xl font-bold text-amber-600 font-display tabular-nums mt-1">{stats.late}</p>
                            </div>
                            <div className="h-9 w-9 rounded-lg bg-amber-50 text-amber-600 border border-amber-100 flex items-center justify-center">
                                <Clock className="h-4.5 w-4.5" />
                            </div>
                        </div>
                    </Card>
                    <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs p-4 sm:p-5">
                        <div className="flex justify-between items-start">
                            <div>
                                <p className="text-xs font-medium text-slate-500">Average Hours</p>
                                <p className="text-2xl sm:text-3xl font-bold text-slate-900 font-display tabular-nums mt-1">{stats.avg}h</p>
                            </div>
                            <div className="h-9 w-9 rounded-lg bg-blue-50 text-blue-600 border border-blue-100 flex items-center justify-center">
                                <Clock className="h-4.5 w-4.5" />
                            </div>
                        </div>
                    </Card>
                </div>

                {/* Geofence Check-in Session Banner */}
                <Card className="overflow-hidden rounded-xl border border-blue-200 bg-blue-50/40 shadow-xs">
                    <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
                        <div className="flex min-w-0 items-start gap-3.5">
                            <span className="shrink-0 rounded-lg bg-blue-600 p-2.5 text-white shadow-2xs">
                                <MapPin className="h-5 w-5" />
                            </span>
                            <div className="min-w-0">
                                <div className="flex items-center gap-2">
                                    <p className="text-xs font-bold uppercase tracking-wider text-blue-700">Office Geofence</p>
                                    <span className={cn("inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold", isCheckedIn ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600")}>
                                        <span className={cn("w-1.5 h-1.5 rounded-full", isCheckedIn ? "bg-emerald-600 animate-pulse" : "bg-slate-400")} />
                                        {isCheckedIn ? "Active Session" : "Ready to Clock In"}
                                    </span>
                                </div>
                                <h2 className="mt-1 text-base font-bold text-slate-900">
                                    {isWfhSession ? "Remote WFH Session Active" : isCheckedIn ? "Office Attendance Active" : "Check in from authorized office location"}
                                </h2>
                                <p className="mt-0.5 text-xs text-slate-500">
                                    {isWfhSession
                                        ? `Working time: ${elapsedTime}. End your remote session when your workday finishes.`
                                        : isCheckedIn
                                        ? `Working time: ${elapsedTime}. Remember to check out while within office geofence.`
                                        : "Your GPS coordinates will be verified against your organization’s configured GPS geofence."}
                                </p>
                                {gpsError && <p className="mt-1.5 text-xs font-medium text-rose-600">{gpsError}</p>}
                            </div>
                        </div>
                        <Button
                            onClick={handleCheckInToggle}
                            disabled={isCheckingIn || isCheckingOut || isLoadingStatus || Boolean(todayHoliday && !isCheckedIn)}
                            className={cn(
                                "h-9 shrink-0 rounded-lg px-4 text-xs font-medium text-white shadow-xs",
                                isCheckedIn ? "bg-rose-600 hover:bg-rose-700" : "bg-blue-600 hover:bg-blue-700"
                            )}
                        >
                            {isCheckingIn || isCheckingOut || isLoadingStatus ? (
                                <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                            ) : isCheckedIn ? (
                                <LogOut className="mr-1.5 h-3.5 w-3.5" />
                            ) : (
                                <LogIn className="mr-1.5 h-3.5 w-3.5" />
                            )}
                            {todayHoliday && !isCheckedIn
                                ? "Company Holiday"
                                : isWfhSession
                                    ? "End WFH Session"
                                    : isCheckedIn
                                    ? "Office Check Out"
                                    : "Office Check In"}
                        </Button>
                    </CardContent>
                </Card>

                {upcomingHolidays.length > 0 && (
                    <Card className="rounded-xl border-slate-200/90 bg-white p-4 sm:p-5 shadow-xs">
                        <div className="mb-3 flex items-center gap-2">
                            <CalendarDays className="h-4 w-4 text-blue-600" />
                            <h3 className="text-sm font-bold text-slate-900">Upcoming Holidays</h3>
                        </div>
                        <div className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-4">
                            {upcomingHolidays.map((holiday: any) => (
                                <div key={holiday.date} className="rounded-lg border border-slate-200 bg-slate-50/60 p-3">
                                    <p className="text-xs font-semibold text-slate-900">{holiday.name}</p>
                                    <p className="mt-0.5 text-[11px] text-blue-600 font-medium">
                                        {format(new Date(`${holiday.date}T00:00:00`), "dd MMM yyyy")} · {holiday.day}
                                    </p>
                                </div>
                            ))}
                        </div>
                    </Card>
                )}

                {/* History Table */}
                <Card className="bg-white border-slate-200/90 rounded-xl overflow-hidden shadow-xs">
                    <div className="p-4 sm:p-5 border-b border-slate-200/80 flex justify-between items-center">
                        <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
                            <FileText className="h-4 w-4 text-blue-600" />
                            My Attendance History
                        </h3>
                        <Button 
                            variant="outline" 
                            size="sm"
                            className="h-8 rounded-lg text-xs font-medium border-slate-200 text-slate-700 hover:bg-slate-50"
                            onClick={handleExportCSV}
                        >
                            <Download className="h-3.5 w-3.5 mr-1.5" /> Export
                        </Button>
                    </div>
                    <div className="overflow-x-auto w-full">
                        <table className="w-full text-left text-sm">
                            <thead className="bg-slate-50/80 border-b border-slate-200">
                                <tr>
                                    <th className="py-2.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Date</th>
                                    <th className="py-2.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Check In</th>
                                    <th className="py-2.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Check Out</th>
                                    <th className="py-2.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Duration</th>
                                    <th className="py-2.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-slate-500">Status</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                                {attendanceRecords.length > 0 ? attendanceRecords.map((log, i) => {
                                    const isToday = format(new Date(log.date), 'yyyy-MM-dd') === format(new Date(), 'yyyy-MM-dd');
                                    const isActive = isToday && log.check_in_time && !log.check_out_time;
                                    const displayHours = isActive ? getLiveDuration(log.check_in_time) : formatDecimalToDuration(log.total_hours);

                                    return (
                                        <tr key={i} className="hover:bg-slate-50/60 transition-colors">
                                            <td className="py-3 px-4 font-medium text-slate-900 text-xs">{format(new Date(log.date), "dd MMM yyyy")}</td>
                                            <td className="py-3 px-4 text-xs">
                                                <div className="flex items-center gap-1.5">
                                                    <span className={cn("w-1.5 h-1.5 rounded-full", log.check_in_time ? "bg-emerald-500" : "bg-slate-300")}></span>
                                                    <span className="text-slate-600 font-medium">{formatTime(log.check_in_time)}</span>
                                                </div>
                                            </td>
                                            <td className="py-3 px-4 text-xs text-slate-600 font-medium">{formatTime(log.check_out_time)}</td>
                                            <td className="py-3 px-4 text-xs font-semibold text-slate-900">
                                                <span className={cn("px-2 py-0.5 rounded-md text-[11px]", isActive ? "text-emerald-700 bg-emerald-50" : "text-slate-700 bg-slate-100")}>
                                                    {displayHours}
                                                </span>
                                            </td>
                                            <td className="py-3 px-4">
                                                <span className="text-[11px] font-medium capitalize px-2 py-0.5 rounded-full border border-slate-200 bg-slate-50 text-slate-700">
                                                    {log.status || 'Present'}
                                                </span>
                                            </td>
                                        </tr>
                                    );
                                }) : (
                                    <tr><td colSpan={5} className="py-12 text-center text-slate-400 text-xs font-medium">No attendance records found</td></tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                </Card>
            </div>
        </Layout>
    );
}
