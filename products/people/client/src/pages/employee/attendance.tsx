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
            <div className="max-w-7xl mx-auto space-y-6 pb-16 animate-in fade-in duration-500">
                
                {/* Header */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-8 rounded-[2rem] border border-[#E5E7EB] shadow-sm relative overflow-hidden">
                    <div className="absolute top-0 right-0 w-[400px] h-[400px] bg-[#2563EB]/5 rounded-full blur-[100px] -z-10 opacity-50"></div>
                    <div>
                        <h1 className="text-4xl font-black font-display text-[#1F2937] tracking-tight uppercase">Dashboard</h1>
                        <p className="text-[#6B7280] mt-2 text-sm font-bold uppercase tracking-[0.2em] opacity-80">Manage your daily presence and work hours.</p>
                    </div>
                </div>

                {todayHoliday && (
                    <Card className="rounded-[2rem] border-blue-200 bg-blue-50 p-6">
                        <div className="flex items-start gap-4">
                            <div className="rounded-2xl bg-white p-3 text-blue-600 shadow-sm">
                                <CalendarDays className="h-6 w-6" />
                            </div>
                            <div>
                                <p className="text-[10px] font-black uppercase tracking-widest text-blue-700">Company Holiday Today</p>
                                <h2 className="mt-1 text-2xl font-black text-blue-950">{todayHoliday.name}</h2>
                                <p className="mt-1 text-sm font-medium text-blue-700">
                                    Check-in is not required. Today is not counted as a working or absent day.
                                </p>
                            </div>
                        </div>
                    </Card>
                )}

                {/* KPI ROW */}
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                    <Card className="bg-emerald-50 border-emerald-200 rounded-3xl p-8">
                        <div className="flex justify-between items-start mb-4">
                            <div>
                                <p className="text-emerald-700/70 text-[10px] font-black uppercase tracking-widest mb-1">Present</p>
                                <p className="text-4xl font-black text-emerald-950 font-display">{stats.present}</p>
                            </div>
                            <CheckCircle2 className="h-6 w-6 text-emerald-600" />
                        </div>
                    </Card>
                    <Card className="bg-rose-50 border-rose-200 rounded-3xl p-8">
                        <div className="flex justify-between items-start mb-4">
                            <div>
                                <p className="text-rose-700/70 text-[10px] font-black uppercase tracking-widest mb-1">Absent</p>
                                <p className="text-4xl font-black text-rose-950 font-display">{stats.absent}</p>
                            </div>
                            <AlertTriangle className="h-6 w-6 text-rose-600" />
                        </div>
                    </Card>
                    <Card className="bg-amber-50 border-amber-200 rounded-3xl p-8">
                        <div className="flex justify-between items-start mb-4">
                            <div>
                                <p className="text-amber-700/70 text-[10px] font-black uppercase tracking-widest mb-1">Late</p>
                                <p className="text-4xl font-black text-amber-950 font-display">{stats.late}</p>
                            </div>
                            <Clock className="h-6 w-6 text-amber-600" />
                        </div>
                    </Card>
                    <Card className="bg-indigo-50 border-indigo-200 rounded-3xl p-8">
                        <div className="flex justify-between items-start mb-4">
                            <div>
                                <p className="text-indigo-700/70 text-[10px] font-black uppercase tracking-widest mb-1">Avg Hours</p>
                                <p className="text-4xl font-black text-indigo-950 font-display">{stats.avg}h</p>
                            </div>
                            <Clock className="h-6 w-6 text-indigo-600" />
                        </div>
                    </Card>
                </div>

                {/* Current attendance status */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <Card className="bg-white border-[#E5E7EB] rounded-[2rem] p-8">
                        <p className="text-[10px] font-black uppercase tracking-widest text-[#6B7280] mb-2">Today's Date</p>
                        <p className="text-3xl font-black text-[#1F2937] uppercase">{format(new Date(), "EEEE")}</p>
                        <p className="text-lg font-bold text-[#2563EB]">{format(new Date(), "dd MMMM yyyy")}</p>
                    </Card>
                    <Card className="bg-white border-[#E5E7EB] rounded-[2rem] p-8">
                        <p className="text-[10px] font-black uppercase tracking-widest text-[#6B7280] mb-2">System Status</p>
                        <div className="flex items-center gap-3">
                            <div className={cn("w-3 h-3 rounded-full animate-pulse", isCheckedIn ? "bg-emerald-500" : "bg-red-500")}></div>
                            <p className="text-xl font-black text-[#1F2937] uppercase">
                                {isCheckedIn ? "Checked In" : "No Active Session"}
                            </p>
                        </div>
                        <p className="text-[10px] text-[#6B7280] mt-2 font-medium italic">Office attendance uses your organization’s configured GPS geofence.</p>
                    </Card>
                </div>

                <Card className="overflow-hidden rounded-[2rem] border border-blue-200 bg-gradient-to-br from-blue-50 to-white shadow-sm">
                    <CardContent className="flex flex-col gap-5 p-6 sm:flex-row sm:items-center sm:justify-between sm:p-8">
                        <div className="flex min-w-0 items-start gap-4">
                            <span className="shrink-0 rounded-2xl bg-blue-600 p-3 text-white shadow-lg shadow-blue-200">
                                <MapPin className="h-6 w-6" />
                            </span>
                            <div className="min-w-0">
                                <p className="text-xs font-black uppercase tracking-[0.18em] text-blue-700">Office geofence</p>
                                <h2 className="mt-1 text-xl font-black text-[#1F2937]">
                                    {isWfhSession ? "Your WFH session is active" : isCheckedIn ? "Your office session is active" : "Check in from your office"}
                                </h2>
                                <p className="mt-1 text-sm font-medium text-[#6B7280]">
                                    {isWfhSession
                                        ? `Working time: ${elapsedTime}. You can end this remote session without office location validation.`
                                        : isCheckedIn
                                        ? `Working time: ${elapsedTime}. Check out while you are within the configured office radius.`
                                        : "Allow location access. Your position will be securely validated against this organization’s office."}
                                </p>
                                {gpsError && <p className="mt-2 text-sm font-bold text-rose-600">{gpsError}</p>}
                            </div>
                        </div>
                        <Button
                            onClick={handleCheckInToggle}
                            disabled={isCheckingIn || isCheckingOut || isLoadingStatus || Boolean(todayHoliday && !isCheckedIn)}
                            className={cn(
                                "min-h-12 shrink-0 rounded-xl px-6 font-black text-white",
                                isCheckedIn ? "bg-rose-600 hover:bg-rose-700" : "bg-blue-600 hover:bg-blue-700"
                            )}
                        >
                            {isCheckingIn || isCheckingOut || isLoadingStatus ? (
                                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                            ) : isCheckedIn ? (
                                <LogOut className="mr-2 h-4 w-4" />
                            ) : (
                                <LogIn className="mr-2 h-4 w-4" />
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
                    <Card className="rounded-[2rem] border-[#E5E7EB] bg-white p-6">
                        <div className="mb-4 flex items-center gap-3">
                            <CalendarDays className="h-5 w-5 text-[#2563EB]" />
                            <div>
                                <h3 className="font-black text-[#1F2937]">Upcoming Company Holidays</h3>
                                <p className="text-xs font-medium text-[#6B7280]">These dates are automatically excluded from working days.</p>
                            </div>
                        </div>
                        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                            {upcomingHolidays.map((holiday: any) => (
                                <div key={holiday.date} className="rounded-2xl border border-blue-100 bg-blue-50/60 p-4">
                                    <p className="font-black text-[#1F2937]">{holiday.name}</p>
                                    <p className="mt-1 text-xs font-bold text-[#2563EB]">
                                        {format(new Date(`${holiday.date}T00:00:00`), "dd MMM yyyy")} · {holiday.day}
                                    </p>
                                </div>
                            ))}
                        </div>
                    </Card>
                )}



                {/* History Table */}
                <Card className="bg-white border-[#E5E7EB] rounded-[2rem] overflow-hidden">
                    <div className="p-8 border-b border-[#E5E7EB] flex justify-between items-center">
                        <h3 className="font-black text-[#1F2937] text-xl uppercase tracking-wider flex items-center gap-3">
                            <FileText className="h-5 w-5 text-[#2563EB]" />
                            Your History
                        </h3>
                        <Button 
                            variant="outline" 
                            className="rounded-xl font-black text-[10px] tracking-widest uppercase bg-white"
                            onClick={handleExportCSV}
                        >
                            <Download className="h-4 w-4 mr-2" /> Export
                        </Button>
                    </div>
                    <div className="overflow-x-auto w-full">
                        <table className="w-full text-left">
                            <thead className="bg-gray-50/50">
                                <tr className="border-b border-[#E5E7EB]">
                                    <th className="py-5 px-10 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Date</th>
                                    <th className="py-5 px-10 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">In</th>
                                    <th className="py-5 px-10 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Out</th>
                                    <th className="py-5 px-10 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Hours</th>
                                    <th className="py-5 px-10 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Status</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-[#E5E7EB]">
                                {attendanceRecords.length > 0 ? attendanceRecords.map((log, i) => {
                                    const isToday = format(new Date(log.date), 'yyyy-MM-dd') === format(new Date(), 'yyyy-MM-dd');
                                    const isActive = isToday && log.check_in_time && !log.check_out_time;
                                    const displayHours = isActive ? getLiveDuration(log.check_in_time) : formatDecimalToDuration(log.total_hours);

                                    return (
                                        <tr key={i} className="hover:bg-gray-50/30 transition-colors">
                                            <td className="py-6 px-10 font-bold text-[#1F2937]">{format(new Date(log.date), "dd MMM yyyy")}</td>
                                            <td className="py-6 px-10">
                                                <div className="flex items-center gap-2">
                                                    <div className={cn("w-1.5 h-1.5 rounded-full", log.check_in_time ? "bg-emerald-500" : "bg-red-500")}></div>
                                                    <span className="font-bold text-[#6B7280]">{formatTime(log.check_in_time)}</span>
                                                </div>
                                            </td>
                                            <td className="py-6 px-10 font-bold text-[#6B7280]">{formatTime(log.check_out_time)}</td>
                                            <td className="py-6 px-10"><span className={cn("font-black px-3 py-1 rounded-full text-xs border", isActive ? "text-emerald-600 bg-emerald-50 border-emerald-100 animate-pulse" : "text-[#2563EB] bg-blue-50 border-blue-100")}>{displayHours}</span></td>
                                            <td className="py-6 px-10"><span className="text-[10px] font-black uppercase tracking-widest px-3 py-1.5 rounded-xl border border-[#E5E7EB] bg-gray-50">{log.status || 'Present'}</span></td>
                                        </tr>
                                    );
                                }) : (
                                    <tr><td colSpan={5} className="py-20 text-center text-[#6B7280] font-black uppercase tracking-[0.3em] opacity-40">No records found</td></tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                </Card>
            </div>
        </Layout>
    );
}
