import { useState, useEffect, useCallback } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
    Dialog,
    DialogContent,
    DialogDescription,
    DialogFooter,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import { MapPin, CheckCircle, Clock, Calendar, Download, AlertCircle, Loader2, LogOut, LogIn, Plane, House, XCircle, CalendarDays } from "lucide-react";
import { BarChart, Bar, XAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { toast } from "sonner";
import { format } from "date-fns";
import { useLocation } from "wouter";
import { useAuth } from "@/hooks/use-auth-hook";
import { useCheckInReliable, CheckInSession } from "@/hooks/use-checkin-reliable";
import { cn } from "@/lib/utils";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { PublishedAnnouncements } from "@/components/published-announcements";
import { PublishedPolicies } from "@/components/published-policies";

export default function EmployeeDashboard() {
    const { user } = useAuth();
    const isAdmin = user?.role === 'Administrator' || user?.role === 'Admin';
    const [, setLocation] = useLocation();
    
    // --- State ---
    const [currentTime, setCurrentTime] = useState(new Date());
    const [isCheckedIn, setIsCheckedIn] = useState(false);
    const [checkInTime, setCheckInTime] = useState<Date | null>(null);
    const [elapsedTime, setElapsedTime] = useState("0h 0m");
    const [gpsLoading, setGpsLoading] = useState(false);
    const [gpsLocation, setGpsLocation] = useState<{ lat: number; lng: number; city: string; accuracy?: number } | null>(null);
    const [leaveStats, setLeaveStats] = useState({ pending: 0 });
    const [leaveRequests, setLeaveRequests] = useState<any[]>([]);
    const [rejectedResignation, setRejectedResignation] = useState<any | null>(null);
    const [isLoadingData, setIsLoadingData] = useState(true);
    const [wfhConfirmationOpen, setWfhConfirmationOpen] = useState(false);
    const [todayHoliday, setTodayHoliday] = useState<any | null>(null);

    const {
        handleWorkFromHomeCheckIn,
        handleCheckOut,
        checkTodayStatus,
        isCheckingIn,
        isCheckingOut,
        todayStatus,
        gpsError,
    } = useCheckInReliable();
    
    const employeeId = user?.employee_id || user?.id;

    // --- Time Calculation ---
    const calculateTotalTime = useCallback(() => {
        if (!todayStatus?.sessions || todayStatus.sessions.length === 0) return "0h 0m";

        let totalMs = 0;
        const now = new Date().getTime();

        todayStatus.sessions.forEach((session: CheckInSession) => {
            const start = new Date(session.checkin_time).getTime();
            if (session.checkout_time) {
                const end = new Date(session.checkout_time).getTime();
                totalMs += (end - start);
            } else {
                totalMs += (now - start);
            }
        });

        const hours = Math.floor(totalMs / 3600000);
        const minutes = Math.floor((totalMs % 3600000) / 60000);
        return `${hours}h ${minutes}m`;
    }, [todayStatus]);

    // Update the live counter constantly while checked in
    useEffect(() => {
        const update = () => {
            setElapsedTime(calculateTotalTime());
        };

        update(); // Immediate
        const intervalMs = todayStatus?.checkedIn ? 1000 : 30000;
        const timer = setInterval(update, intervalMs);
        return () => clearInterval(timer);
    }, [calculateTotalTime, todayStatus?.checkedIn]);

    // --- Data Fetching ---
    useEffect(() => {
        if (employeeId) {
            checkTodayStatus(employeeId);
            fetchDashboardData();

            const poll = setInterval(() => {
                checkTodayStatus(employeeId);
                fetchDashboardData();
            }, 30000);
            return () => clearInterval(poll);
        }
    }, [employeeId, checkTodayStatus]);

    const [weeklyStats, setWeeklyStats] = useState<any[]>([]);
    const [attendanceStats, setAttendanceStats] = useState({ present: 0, totalHours: 0 });

    const formatDecimalToDuration = (decimalHours: string | number | null) => {
        const hoursNum = parseFloat(String(decimalHours || 0));
        const h = Math.floor(hoursNum);
        const m = Math.round((hoursNum - h) * 60);
        return `${h}h ${m}m`;
    };

    const fetchDashboardData = async () => {
        if (!employeeId) return;
        try {
            const [statsRes, historyRes, attendanceRes, resignationRes] = await Promise.all([
                fetchWithAuth(`/api/leave/stats/${employeeId}`),
                fetchWithAuth(`/api/leave/history/${employeeId}`),
                fetchWithAuth(`/api/attendance/employee/${employeeId}`),
                fetchWithAuth("/api/resignation/status")
            ]);

            if (statsRes.ok) {
                const data = await statsRes.json();
                if (data.success) setLeaveStats(data.data);
            }
            if (historyRes.ok) {
                const data = await historyRes.json();
                if (data.success) setLeaveRequests(data.data.slice(0, 3));
            }
            if (resignationRes.ok) {
                const data = await resignationRes.json();
                if (data.success && Array.isArray(data.data)) {
                    const rejected = data.data.find(
                        (request: any) =>
                            request.status === "Rejected" &&
                            typeof request.rejection_reason === "string" &&
                            request.rejection_reason.trim()
                    );
                    setRejectedResignation(rejected || null);
                }
            }

                if (attendanceRes.ok) {
                    const json = await attendanceRes.json();
                    if (json.success && json.data) {
                        const records = json.data.records || [];
                        const todayStr = format(new Date(), "yyyy-MM-dd");
                        setTodayHoliday(
                            (json.data.holidays || []).find((holiday: any) => holiday.date === todayStr) || null
                        );
                        
                        // 1. Live Status & Today's Hours
                        const todayRecord = records.find((r: any) => format(new Date(r.date), "yyyy-MM-dd") === todayStr);
                        let todayLiveDecimal = 0;

                        if (todayRecord && todayRecord.check_in_time && !todayRecord.check_out_time) {
                            setIsCheckedIn(true);
                            setCheckInTime(new Date(`${todayStr}T${todayRecord.check_in_time}`));
                            
                            const timeMatch = todayRecord.check_in_time.match(/(\d{1,2}):(\d{2})/);
                            if (timeMatch) {
                                const start = new Date();
                                start.setHours(parseInt(timeMatch[1]), parseInt(timeMatch[2]), 0);
                                todayLiveDecimal = (new Date().getTime() - start.getTime()) / (1000 * 60 * 60);
                                setElapsedTime(formatDecimalToDuration(todayLiveDecimal));
                            }
                        } else if (todayRecord) {
                             setElapsedTime(formatDecimalToDuration(todayRecord.total_hours));
                             todayLiveDecimal = parseFloat(todayRecord.total_hours || 0);
                        }

                        // 2. Build 6-day Weekly Chart (Mon-Sat)
                        const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
                        const currentWeekData = days.map(dayName => {
                            // Find a record from this week that matches the day name
                            const recordForDay = records.find((r: any) => {
                                const d = new Date(r.date);
                                // Check if the date is within the current week (simple EEE check)
                                return format(d, "EEE") === dayName;
                            });

                            let hrs = recordForDay ? parseFloat(recordForDay.total_hours || 0) : 0;
                            // If it's today's bar, use the live calculation
                            if (dayName === format(new Date(), "EEE")) {
                                hrs = todayLiveDecimal;
                            }
                            
                            return { name: dayName, hours: parseFloat(hrs.toFixed(2)) };
                        });

                        setWeeklyStats(currentWeekData);
                    }
                }
            } catch (error) {
            console.error("Dashboard error:", error);
        } finally {
            setIsLoadingData(false);
        }
    };

    // --- Actions ---
    const handleEndWorkSession = async () => {
        if (!employeeId) {
            toast.error("Session expired. Please relogin.");
            return;
        }
        setGpsLoading(true);
        try {
            await handleCheckOut(employeeId);
        } finally {
            setGpsLoading(false);
        }
    };

    const handleConfirmWorkFromHome = async () => {
        if (!employeeId) return;
        const started = await handleWorkFromHomeCheckIn(Number(employeeId));
        if (started) {
            setWfhConfirmationOpen(false);
            await fetchDashboardData();
        }
    };

    const handleCancelRequest = async (id: number) => {
        if (!confirm("Cancel leave request?")) return;
        try {
            const res = await fetchWithAuth(`/api/leave/cancel/${id}`, { method: 'DELETE' });
            if (res.ok) {
                toast.success("Cancelled");
                fetchDashboardData();
            }
        } catch (error) {
            toast.error("Failed to cancel");
        }
    };

    // --- Effects for Sync ---
    useEffect(() => {
        const t = setInterval(() => setCurrentTime(new Date()), 1000);
        return () => clearInterval(t);
    }, []);

    useEffect(() => {
        if (todayStatus?.checkedIn && todayStatus.sessions?.length > 0) {
            const activeSession = todayStatus.sessions.find(s => !s.checkout_time) || todayStatus.sessions[todayStatus.sessions.length - 1];
            setIsCheckedIn(true);
            setCheckInTime(new Date(activeSession.checkin_time));
            setGpsLocation({
                lat: activeSession.latitude ?? 0,
                lng: activeSession.longitude ?? 0,
                city: activeSession.work_mode === 'WFH' ? "Work From Home" : "Verified Office Location"
            });
        } else {
            setIsCheckedIn(false);
            setCheckInTime(null);
        }
    }, [todayStatus]);

    const getGreeting = () => {
        const h = currentTime.getHours();
        const name = user?.name || user?.username || "Employee";
        if (h >= 6 && h < 12) return `Good Morning, ${name}! ☀️`;
        if (h >= 12 && h < 17) return `Good Afternoon, ${name}! 🌤️`;
        if (h >= 17 && h < 21) return `Good Evening, ${name}! 🌙`;
        return `Good Night, ${name}! 🌙`;
    };

    const activeSession = todayStatus?.sessions?.find(session => !session.checkout_time);
    return (
        <Layout>
            <div className="mb-6 grid grid-cols-1 gap-6 xl:grid-cols-2">
                <PublishedAnnouncements />
                <PublishedPolicies />
            </div>
            <div className="employee-dashboard-page w-full min-w-0 space-y-6 pb-16 animate-in fade-in duration-500">
                {/* Header - greeting is shown in the top nav title bar */}
                <div className="flex min-w-0 flex-col sm:flex-row justify-between items-stretch sm:items-center gap-5 bg-white p-5 sm:p-6 rounded-2xl border border-[#E5E7EB] shadow-sm relative overflow-hidden">
                    <div className="absolute top-0 right-0 w-[300px] h-[300px] bg-[#3B82F6]/5 rounded-full blur-[80px] pointer-events-none" />
                    <div className="relative min-w-0">
                        <h1 className="text-2xl sm:text-3xl font-display font-black text-[#1F2937] tracking-tight leading-tight [overflow-wrap:anywhere]">
                            {format(currentTime, "EEEE, dd MMMM yyyy")}
                        </h1>
                        <p className="text-[#6B7280] mt-2 text-xs sm:text-sm font-black uppercase tracking-widest opacity-70 [overflow-wrap:anywhere]">Employee Overview</p>
                    </div>
                    <div className="relative flex min-w-0 flex-col items-stretch sm:items-end gap-2">
                        <div className="min-w-0 bg-white/80 backdrop-blur-md px-5 sm:px-6 py-4 rounded-2xl border border-[#E5E7EB] shadow-inner">
                            <div className="flex items-center gap-4">
                                <div className="min-w-0 text-left sm:text-right">
                                    <div className="flex items-center justify-end gap-2 mb-1 opacity-70">
                                        <Clock className="h-3 w-3 text-[#2563EB]" />
                                        <span className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.2em]">Current Time</span>
                                    </div>
                                    <p className="text-2xl font-black text-[#2563EB] tabular-nums leading-none drop-shadow-[0_0_10px_rgba(59,130,246,0.3)]">
                                        {format(currentTime, "hh:mm:ss")}
                                    </p>
                                    <p className="text-[11px] font-black text-[#6B7280]/40 uppercase mt-1 tracking-widest">{format(currentTime, "a")}</p>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>

                {rejectedResignation && (
                    <Card className="overflow-hidden rounded-2xl border-red-200 bg-red-50 shadow-sm">
                        <CardContent className="flex min-w-0 flex-col gap-4 p-5 sm:flex-row sm:items-start sm:p-6">
                            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-red-100 text-red-700">
                                <XCircle className="h-6 w-6" />
                            </div>
                            <div className="min-w-0 flex-1">
                                <div className="flex flex-wrap items-center gap-2">
                                    <h2 className="text-base font-black text-red-900">Resignation Request Rejected</h2>
                                    <Badge className="border border-red-200 bg-red-100 text-[10px] font-black uppercase tracking-wider text-red-700">
                                        Action completed
                                    </Badge>
                                </div>
                                <p className="mt-2 text-xs font-bold uppercase tracking-wide text-red-600">
                                    Reason provided by admin
                                </p>
                                <p className="mt-1 text-sm font-medium leading-relaxed text-red-800 [overflow-wrap:anywhere]">
                                    {rejectedResignation.rejection_reason}
                                </p>
                                {rejectedResignation.rejected_date && (
                                    <p className="mt-2 text-xs text-red-600">
                                        Rejected on {new Date(rejectedResignation.rejected_date).toLocaleDateString("en-IN", {
                                            day: "2-digit",
                                            month: "short",
                                            year: "numeric",
                                        })}
                                    </p>
                                )}
                            </div>
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => setLocation("/employee/resignation")}
                                className="shrink-0 border-red-200 bg-white font-bold text-red-700 hover:bg-red-100"
                            >
                                View Details
                            </Button>
                        </CardContent>
                    </Card>
                )}

                {todayHoliday && (
                    <Card className="rounded-2xl border-blue-200 bg-blue-50">
                        <CardContent className="flex items-start gap-4 p-5 sm:p-6">
                            <span className="rounded-xl bg-white p-3 text-blue-600 shadow-sm">
                                <CalendarDays className="h-5 w-5" />
                            </span>
                            <div>
                                <p className="text-xs font-black uppercase tracking-widest text-blue-700">Company Holiday Today</p>
                                <h2 className="mt-1 text-xl font-black text-blue-950">{todayHoliday.name}</h2>
                                <p className="mt-1 text-sm font-medium text-blue-700">
                                    No office or WFH check-in is required. Today is excluded from working days.
                                </p>
                            </div>
                        </CardContent>
                    </Card>
                )}

                {/* Work session controls */}
                <Card className={cn(
                    "overflow-hidden rounded-2xl border bg-white shadow-sm transition-all duration-500",
                    isCheckedIn ? "border-emerald-200 shadow-emerald-100/60" : "border-indigo-200 hover:-translate-y-0.5 hover:shadow-lg hover:shadow-indigo-100/70"
                )}>
                    <CardContent className="p-0">
                        <div className="grid min-w-0 grid-cols-1 lg:grid-cols-[1fr_auto]">
                            <div key={isCheckedIn ? "wfh-active-copy" : "wfh-ready-copy"} className="min-w-0 p-5 sm:p-6 animate-in fade-in slide-in-from-left-2 duration-500">
                                <div className="mb-3 flex flex-wrap items-center gap-2">
                                    <span className={cn(
                                        "inline-flex h-10 w-10 items-center justify-center rounded-xl transition-all duration-500",
                                        isCheckedIn ? "bg-emerald-100 text-emerald-700 ring-4 ring-emerald-50" : "bg-indigo-100 text-indigo-700"
                                    )}>
                                        <House className={cn("h-5 w-5 transition-transform duration-500", isCheckedIn && "scale-110")} />
                                    </span>
                                    <div className="min-w-0">
                                        <p className={cn("text-xs font-black uppercase tracking-[0.16em]", isCheckedIn ? "text-emerald-600" : "text-indigo-600")}>Work From Home</p>
                                        <h2 className="text-xl font-black text-slate-900">
                                            {isCheckedIn ? 'Your WFH session is active' : 'Ready to work from home?'}
                                        </h2>
                                    </div>
                                </div>
                                <p className="max-w-2xl text-sm font-medium leading-relaxed text-slate-600">
                                    {isCheckedIn
                                        ? `Your work timer is running. Current recorded time: ${elapsedTime}.`
                                        : 'Confirm your WFH session to mark attendance and start calculating your work time.'}
                                </p>
                            </div>

                            <div className={cn(
                                "flex min-w-0 flex-col justify-center border-t p-5 transition-colors duration-500 sm:flex-row lg:min-w-[22rem] lg:border-l lg:border-t-0 lg:flex-col",
                                isCheckedIn ? "border-emerald-100 bg-emerald-50/70" : "border-indigo-100 bg-indigo-50/70"
                            )}>
                                {isCheckedIn ? (
                                    <Button
                                        key="end-wfh-session"
                                        onClick={handleEndWorkSession}
                                        disabled={isCheckingOut || gpsLoading}
                                        className="min-h-12 rounded-xl bg-rose-600 px-6 font-black text-white animate-in fade-in zoom-in-95 duration-500 hover:bg-rose-700"
                                    >
                                        {isCheckingOut || gpsLoading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <LogOut className="mr-2 h-4 w-4" />}
                                        End Work Session
                                    </Button>
                                ) : (
                                    <Button
                                        key="start-wfh-session"
                                        onClick={() => setWfhConfirmationOpen(true)}
                                        disabled={isCheckingIn || gpsLoading || Boolean(todayHoliday)}
                                        className="min-h-12 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-6 font-black text-white shadow-lg shadow-indigo-200 animate-in fade-in zoom-in-95 duration-500 transition-all hover:-translate-y-0.5 hover:from-indigo-700 hover:to-violet-700 hover:shadow-xl"
                                    >
                                        <House className="mr-2 h-4 w-4" />
                                        {todayHoliday ? "Company Holiday" : "Start Work From Home"}
                                    </Button>
                                )}
                            </div>
                        </div>
                    </CardContent>
                </Card>

                {/* KPI Cards */}
                <div className="grid min-w-0 grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 auto-rows-fr items-stretch gap-4">
                    <Card onClick={() => setLocation("/employee/attendance")} className="employee-kpi-card h-full min-w-0 bg-emerald-50 border-emerald-200 hover:-translate-y-1 hover:shadow-xl hover:border-emerald-400 transition-all cursor-pointer group rounded-2xl">
                        <CardContent className="employee-kpi-content h-full min-w-0 p-5 sm:p-6 flex flex-col">
                            <div className="flex justify-between items-start mb-4">
                                <span className={`p-2 rounded-xl border ${isCheckedIn ? 'bg-emerald-600/10 border-emerald-600/20' : 'bg-emerald-100 border-emerald-300'}`}>
                                    <div className={`h-4 w-4 rounded-full ${isCheckedIn ? 'bg-emerald-600' : 'bg-emerald-300'} animate-pulse`} />
                                </span>
                            </div>
                            <p className="text-emerald-800 text-xs font-semibold mb-1 [overflow-wrap:anywhere]">Attendance Status</p>
                            <div className="min-w-0 text-2xl font-bold text-emerald-950 group-hover:text-emerald-700 transition-colors [overflow-wrap:anywhere]">{isCheckedIn ? "Checked In" : "Not Checked In"}</div>
                            <p className="text-xs font-medium text-emerald-700 mt-auto pt-2 opacity-80 [overflow-wrap:anywhere]">{isCheckedIn ? `Session Active` : "Ready to Start"}</p>
                        </CardContent>
                    </Card>

                    <Card onClick={() => setLocation("/employee/leave")} className="employee-kpi-card h-full min-w-0 bg-amber-50 border-amber-200 hover:-translate-y-1 hover:shadow-xl hover:border-amber-400 transition-all cursor-pointer group rounded-2xl">
                        <CardContent className="employee-kpi-content h-full min-w-0 p-5 sm:p-6 flex flex-col">
                            <div className="flex justify-between items-start mb-4"><span className="text-2xl opacity-80">⏳</span></div>
                            <p className="text-amber-800 text-xs font-semibold mb-1 [overflow-wrap:anywhere]">Leave Requests</p>
                            <div className="min-w-0 text-2xl font-black text-amber-950 group-hover:text-amber-700 transition-colors [overflow-wrap:anywhere]">
                                {isLoadingData ? <Loader2 className="h-5 w-5 animate-spin text-amber-700" /> : `${leaveStats.pending} Pending`}
                            </div>
                            <p className="text-xs font-medium text-amber-700 mt-auto pt-2 opacity-80 [overflow-wrap:anywhere]">Awaiting Approval</p>
                        </CardContent>
                    </Card>

                    <Card onClick={() => setLocation("/employee/attendance")} className="employee-kpi-card h-full min-w-0 bg-indigo-50 border-indigo-200 hover:-translate-y-1 hover:shadow-xl hover:border-indigo-400 transition-all cursor-pointer group rounded-2xl">
                        <CardContent className="employee-kpi-content h-full min-w-0 p-5 sm:p-6 flex flex-col">
                            <div className="flex justify-between items-start mb-4"><span className="text-2xl opacity-80">🕐</span></div>
                            <p className="text-indigo-800 text-xs font-semibold mb-1 [overflow-wrap:anywhere]">Today's Work Time</p>
                            <div className="min-w-0 text-2xl font-bold text-indigo-950 group-hover:text-indigo-700 transition-colors tracking-tight [overflow-wrap:anywhere]">{elapsedTime}</div>
                            <p className="text-xs text-indigo-700 mt-auto pt-2 font-medium opacity-80 [overflow-wrap:anywhere]">Total Calculated Hours</p>
                        </CardContent>
                    </Card>

                    <Card onClick={() => setLocation("/employee/apply-leave")} className="employee-kpi-card h-full min-w-0 bg-sky-50 border-sky-200 hover:-translate-y-1 hover:shadow-xl hover:border-sky-400 transition-all cursor-pointer group rounded-2xl">
                        <CardContent className="employee-kpi-content h-full min-w-0 p-5 sm:p-6 flex flex-col">
                            <div className="flex justify-between items-start mb-4">
                                <span className="p-2 rounded-xl bg-sky-100 border border-sky-200 group-hover:scale-110 transition-transform">
                                    <Plane className="h-4 w-4 text-sky-600 -rotate-45" />
                                </span>
                            </div>
                            <p className="text-sky-800 text-xs font-semibold mb-1 [overflow-wrap:anywhere]">Request Time Off</p>
                            <div className="min-w-0 text-2xl font-bold text-sky-950 group-hover:text-sky-700 transition-colors [overflow-wrap:anywhere]">Apply Leave</div>
                            <p className="text-xs text-sky-700 mt-auto pt-2 font-medium opacity-80 [overflow-wrap:anywhere]">Submit Application</p>
                        </CardContent>
                    </Card>
                </div>



                {/* Secondary Data Sections */}
                <div className="grid min-w-0 grid-cols-1 xl:grid-cols-2 auto-rows-fr items-stretch gap-6">
                    <Card className="h-full min-w-0 bg-emerald-50/50 border-emerald-100 rounded-2xl shadow-xl overflow-hidden flex flex-col group hover:border-emerald-200 transition-colors">
                        <div className="min-w-0 p-5 sm:p-6 border-b border-emerald-100 flex flex-wrap justify-between items-center gap-3 bg-emerald-50/80">
                            <h2 className="min-w-0 text-sm font-bold text-[#1F2937] flex items-center gap-2 [overflow-wrap:anywhere]">
                                📜 My Leave Applications
                            </h2>
                            <Badge className="shrink-0 bg-amber-100 text-amber-700 border border-amber-200 font-semibold text-xs px-3">Live</Badge>
                        </div>
                        <CardContent className="min-w-0 p-0 flex-1">
                            <div className="divide-y border-t border-[#E5E7EB]">
                                {isLoadingData ? (
                                    <div className="p-10 text-center"><Loader2 className="h-8 w-8 animate-spin mx-auto opacity-20" /></div>
                                ) : (
                                    leaveRequests.length > 0 ? leaveRequests.map((req, i) => (
                                        <div key={i} className="min-w-0 p-5 sm:p-6 hover:bg-white/40 transition-colors group">
                                            <div className="flex min-w-0 flex-col sm:flex-row justify-between items-start gap-3 mb-4">
                                                <div className="flex min-w-0 items-center gap-4">
                                                    <div className="h-10 w-10 shrink-0 bg-white rounded-xl flex items-center justify-center border border-[#E5E7EB]">
                                                        {req.leave_type?.toLowerCase().includes('sick') ? '🤒' : '🏖️'}
                                                    </div>
                                                    <div className="min-w-0">
                                                        <p className="text-sm font-black text-[#1F2937] tracking-wide uppercase [overflow-wrap:anywhere]">{req.leave_type}</p>
                                                        <p className="text-[10px] text-[#6B7280] font-bold uppercase tracking-widest mt-1 [overflow-wrap:anywhere]">
                                                            {format(new Date(req.start_date), "MMM dd")} – {format(new Date(req.end_date), "MMM dd")} • {req.total_days} Active Days
                                                        </p>
                                                    </div>
                                                </div>
                                                <Badge className={cn(
                                                    "shrink-0 max-w-full whitespace-normal text-center text-[9px] font-black uppercase tracking-widest",
                                                    req.status === 'Approved' ? "bg-[#16A34A]/10 text-[#16A34A] border-[#16A34A]/20" :
                                                    req.status === 'Rejected' ? "bg-[#DC2626]/10 text-[#DC2626] border-[#DC2626]/20" :
                                                    "bg-white text-[#6B7280] border-[#E5E7EB]"
                                                )}>
                                                    {req.status === 'Pending' ? 'Awaiting Approval' : req.status}
                                                </Badge>
                                            </div>
                                            {req.status === 'Pending' && (
                                                <div className="flex justify-end gap-3">
                                                    <Button 
                                                        onClick={() => handleCancelRequest(req.id)}
                                                        variant="ghost" 
                                                        className="employee-dashboard-action min-h-8 max-w-full whitespace-normal text-[10px] font-black uppercase text-[#EF4444] hover:bg-[#EF4444]/15 rounded-lg border border-transparent hover:border-[#EF4444]/20"
                                                    >
                                                        Cancel Request
                                                    </Button>
                                                </div>
                                            )}
                                        </div>
                                    )) : (
                                        <div className="p-10 text-center opacity-50">
                                            <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.4em]">No leave requests found</p>
                                        </div>
                                    )
                                )}
                                <div className="p-8 text-center opacity-40 border-t border-[#E5E7EB]">
                                    <p className="text-xs text-[#6B7280] font-medium">End of leave history</p>
                                </div>
                            </div>
                        </CardContent>
                    </Card>

                    <Card className="h-full min-w-0 bg-slate-50 border-slate-200 rounded-2xl shadow-xl overflow-hidden flex flex-col group hover:border-slate-300 transition-colors">
                        <div className="min-w-0 p-5 sm:p-6 border-b border-slate-200 flex flex-wrap justify-between items-center gap-3 bg-white">
                            <h2 className="min-w-0 text-sm font-bold text-[#1F2937] flex items-center gap-2 [overflow-wrap:anywhere]">
                                📊 Weekly Work Hours
                            </h2>
                            <Badge className="shrink-0 bg-blue-100 text-blue-700 border border-blue-200 font-semibold text-xs px-3">Analytics</Badge>
                        </div>
                        <CardContent className="min-w-0 p-4 sm:p-6 flex-1 min-h-[300px] w-full mt-4">
                            <ResponsiveContainer width="100%" height={260}>
                                <BarChart data={weeklyStats.length > 0 ? weeklyStats : [
                                    { name: 'Mon', hours: 0 },
                                    { name: 'Tue', hours: 0 },
                                    { name: 'Wed', hours: 0 },
                                    { name: 'Thu', hours: 0 },
                                    { name: 'Fri', hours: 0 },
                                    { name: 'Sat', hours: 0 }
                                ]}>
                                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E5E7EB" />
                                    <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: '#6B7280', fontWeight: 800 }} dy={10} />
                                    <Tooltip 
                                        cursor={{ fill: '#F3F4F6' }} 
                                        contentStyle={{ borderRadius: '16px', border: 'none', padding: '12px', boxShadow: '0 10px 15px -3px rgb(0 0 0 / 0.1)' }}
                                        formatter={(value: unknown) => {
                                            const num = Number(value) || 0;
                                            const h = Math.floor(num);
                                            const m = Math.round((num - h) * 60);
                                            return [`${h}h ${m}m`, "Hours Logged"];
                                        }}
                                        labelStyle={{ fontWeight: '800', color: '#1F2937', marginBottom: '4px' }}
                                    />
                                    <Bar dataKey="hours" name="Hours Logged" fill="#6366f1" radius={[8, 8, 8, 8]} barSize={32} />
                                </BarChart>
                            </ResponsiveContainer>
                        </CardContent>
                    </Card>
                </div>

                <Dialog open={wfhConfirmationOpen} onOpenChange={setWfhConfirmationOpen}>
                    <DialogContent className="max-w-md overflow-hidden rounded-3xl border-indigo-200 p-0">
                        <div className="bg-gradient-to-br from-indigo-600 to-violet-700 p-6 text-white">
                            <span className="mb-4 inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15 ring-1 ring-white/25">
                                <House className="h-6 w-6" />
                            </span>
                            <DialogHeader className="text-left">
                                <DialogTitle className="text-2xl font-black text-white">Confirm Work From Home</DialogTitle>
                                <DialogDescription className="leading-relaxed text-indigo-100">
                                    Your attendance and work timer will start immediately after confirmation.
                                </DialogDescription>
                            </DialogHeader>
                        </div>
                        <div className="space-y-3 p-6 text-sm text-slate-600">
                            <p className="font-semibold text-slate-800">Please confirm that you are beginning your workday from home.</p>
                            <ul className="space-y-2">
                                <li className="flex gap-2"><CheckCircle className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" /> Attendance will be marked as WFH.</li>
                                <li className="flex gap-2"><Clock className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" /> Work time starts from the confirmation time.</li>
                                <li className="flex gap-2"><LogOut className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" /> End the session when you finish working.</li>
                            </ul>
                        </div>
                        <DialogFooter className="border-t border-slate-100 bg-slate-50 p-5">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => setWfhConfirmationOpen(false)}
                                disabled={isCheckingIn}
                                className="rounded-xl"
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                onClick={handleConfirmWorkFromHome}
                                disabled={isCheckingIn}
                                className="rounded-xl bg-indigo-600 font-black hover:bg-indigo-700"
                            >
                                {isCheckingIn ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <House className="mr-2 h-4 w-4" />}
                                {isCheckingIn ? "Starting WFH..." : "Start WFH Session"}
                            </Button>
                        </DialogFooter>
                    </DialogContent>
                </Dialog>
            </div>
        </Layout>
    );
}
