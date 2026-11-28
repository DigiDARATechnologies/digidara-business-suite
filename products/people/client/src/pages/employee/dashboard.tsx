import { useState, useEffect, useCallback } from "react";
import { motion } from "framer-motion";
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
import {
    CheckCircle,
    Clock,
    Calendar,
    Loader2,
    LogOut,
    Plane,
    House,
    XCircle,
    CalendarDays,
    FileText,
    BarChart3,
    ArrowRight,
    Sparkles,
    Building2,
    TrendingUp,
} from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { toast } from "sonner";
import { format } from "date-fns";
import { useLocation, Link } from "wouter";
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
    const [, setGpsLocation] = useState<{ lat: number; lng: number; city: string; accuracy?: number } | null>(null);
    const [leaveStats, setLeaveStats] = useState({ pending: 0 });
    const [leaveRequests, setLeaveRequests] = useState<any[]>([]);
    const [rejectedResignation, setRejectedResignation] = useState<any | null>(null);
    const [isLoadingData, setIsLoadingData] = useState(true);
    const [wfhConfirmationOpen, setWfhConfirmationOpen] = useState(false);
    const [todayHoliday, setTodayHoliday] = useState<any | null>(null);

    const [weeklyStats, setWeeklyStats] = useState<any[]>([]);
    const [attendanceSummary, setAttendanceSummary] = useState({
        present: 0,
        absent: 0,
        leave: 0,
        percentage: 100,
        totalRecords: 0
    });

    const {
        handleWorkFromHomeCheckIn,
        handleCheckOut,
        checkTodayStatus,
        isCheckingIn,
        isCheckingOut,
        todayStatus,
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
                if (data.success) setLeaveRequests(data.data.slice(0, 4));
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

                    setAttendanceSummary({
                        present: json.data.total_present || 0,
                        absent: json.data.total_absent || 0,
                        leave: json.data.total_leave || 0,
                        percentage: typeof json.data.percentage === 'number' ? json.data.percentage : 100,
                        totalRecords: records.length
                    });
                    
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
                        const recordForDay = records.find((r: any) => {
                            const d = new Date(r.date);
                            return format(d, "EEE") === dayName;
                        });

                        let hrs = recordForDay ? parseFloat(recordForDay.total_hours || 0) : 0;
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
        if (h >= 5 && h < 12) return `Good Morning, ${name} 👋`;
        if (h >= 12 && h < 17) return `Good Afternoon, ${name} 👋`;
        if (h >= 17 && h < 21) return `Good Evening, ${name} 👋`;
        return `Good Night, ${name} 👋`;
    };

    const totalWeeklyHours = weeklyStats.reduce((sum, item) => sum + (item.hours || 0), 0);

    return (
        <Layout>
            <div className="employee-dashboard-page w-full min-w-0 space-y-5 pb-20">
                {/* 1. Welcome Section & Date Presentation */}
                <motion.div
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
                    className="flex min-w-0 flex-col sm:flex-row justify-between items-stretch sm:items-center gap-3 bg-surface-card p-5 rounded-2xl border border-border shadow-sm relative overflow-hidden"
                >
                    <div className="pointer-events-none absolute -right-12 -top-12 h-36 w-36 rounded-full bg-primary/10 blur-2xl" />
                    <div className="min-w-0 relative z-10">
                        <h1 className="text-xl sm:text-2xl font-bold font-display text-text-heading tracking-tight leading-tight">
                            {getGreeting()}
                        </h1>
                        <p className="text-text-secondary mt-1 text-xs sm:text-sm">
                            Here's what's happening at DigiDARA today.
                        </p>
                    </div>
                    <div className="flex items-center gap-2 self-stretch sm:self-auto justify-end shrink-0 relative z-10">
                        <div className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-surface-secondary text-text-primary border border-border text-xs font-semibold shadow-2xs">
                            <Calendar className="h-4 w-4 text-primary shrink-0" />
                            <span>{format(currentTime, "EEEE, dd MMMM yyyy")}</span>
                        </div>
                    </div>
                </motion.div>

                {/* 2. Three-Card Announcement / Policy / Promotional Row */}
                <motion.div
                    initial={{ opacity: 0, y: 12 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.35, delay: 0.06, ease: [0.16, 1, 0.3, 1] }}
                    className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 items-stretch"
                >
                    <PublishedAnnouncements />
                    <PublishedPolicies />
                    {/* High-Contrast Enterprise Promotional Banner Card */}
                    <div className="dg-promotional-banner rounded-2xl p-4 sm:p-5 shadow-sm flex flex-col justify-between relative overflow-hidden h-[180px] text-white">
                        <div className="absolute right-2 -bottom-2 opacity-15 pointer-events-none">
                            <Sparkles className="w-24 h-24 text-white" />
                        </div>
                        <div>
                            <div className="flex items-center gap-2 mb-2.5">
                                <span className="h-6 w-6 rounded-lg bg-white/20 flex items-center justify-center text-white backdrop-blur-xs">
                                    <Building2 className="h-3.5 w-3.5" />
                                </span>
                                <span className="text-[10px] font-bold uppercase tracking-wider text-teal-100 bg-white/15 px-2.5 py-0.5 rounded-full border border-white/20">
                                    Enterprise
                                </span>
                            </div>
                            <h3 className="text-base font-bold text-white tracking-tight leading-snug">
                                Together for a Smarter Tomorrow
                            </h3>
                            <p className="text-xs text-teal-100 font-medium mt-1">
                                DigiDARA Technologies
                            </p>
                        </div>
                        <div className="pt-2.5 border-t border-white/15 flex items-center justify-between text-white">
                            <span className="text-xs text-teal-100 font-medium">Build a smarter workplace.</span>
                            <div className="h-6 w-6 rounded-full bg-white/15 flex items-center justify-center text-white">
                                <ArrowRight className="h-3.5 w-3.5" />
                            </div>
                        </div>
                    </div>
                </motion.div>

                {/* 3. Employee Overview & WFH Action Section */}
                <motion.div
                    initial={{ opacity: 0, y: 12 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.35, delay: 0.1, ease: [0.16, 1, 0.3, 1] }}
                >
                <Card className="bg-surface-card rounded-2xl border border-border shadow-sm overflow-hidden">
                    <CardContent className="p-0">
                        {/* Top Header of Overview */}
                        <div className="p-4 sm:p-5 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 border-b border-border/80">
                            <div className="flex items-center gap-3">
                                <div className="h-10 w-10 rounded-xl bg-primary-subtle text-primary border border-primary/20 flex items-center justify-center shrink-0 shadow-2xs">
                                    <Calendar className="h-5 w-5" />
                                </div>
                                <div>
                                    <div className="flex items-center gap-2 mb-0.5">
                                        <span className="text-[10px] font-bold uppercase tracking-wider text-primary bg-primary-subtle border border-primary/20 px-2 py-0.5 rounded-full">
                                            Employee Overview
                                        </span>
                                    </div>
                                    <h2 className="text-base sm:text-lg font-bold font-display text-text-heading tracking-tight leading-tight">
                                        {format(currentTime, "EEEE, dd MMMM yyyy")}
                                    </h2>
                                    <p className="text-text-secondary text-xs mt-0.5">
                                        Your personal attendance, work session, and leave requests.
                                    </p>
                                </div>
                            </div>
                            {/* Dynamic Live Current Time Box */}
                            <div className="bg-surface-secondary px-4 py-2 rounded-xl border border-border flex items-center gap-3 self-stretch sm:self-auto shadow-2xs">
                                <div className="relative">
                                    <Clock className="h-4 w-4 text-primary shrink-0" />
                                    <span className="absolute -top-0.5 -right-0.5 h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                                </div>
                                <div>
                                    <div className="text-[9px] uppercase tracking-wider text-text-muted font-bold leading-none">Current Time</div>
                                    <div className="text-base font-bold text-text-primary tabular-nums leading-tight mt-0.5">
                                        {format(currentTime, "hh:mm:ss a")}
                                    </div>
                                </div>
                            </div>
                        </div>

                        {/* Horizontal WFH Action Bar */}
                        <div className={cn(
                            "p-4 px-4 sm:px-5 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 transition-colors",
                            isCheckedIn ? "bg-emerald-50/40 dark:bg-emerald-950/20" : "bg-surface-card"
                        )}>
                            <div className="flex items-center gap-3 min-w-0">
                                <div className={cn(
                                    "h-9 w-9 rounded-xl flex items-center justify-center shrink-0 border shadow-2xs",
                                    isCheckedIn ? "bg-emerald-50 text-emerald-700 border-emerald-200" : "bg-primary-subtle text-primary border-primary/20"
                                )}>
                                    <House className="h-4 w-4" />
                                </div>
                                <div className="min-w-0">
                                    <div className="flex items-center gap-2">
                                        <h3 className="text-sm font-bold text-text-primary">Work From Home</h3>
                                        {isCheckedIn && (
                                            <span className="inline-flex items-center gap-1.5 text-[10px] font-semibold text-emerald-700 bg-emerald-100/80 border border-emerald-200 px-2 py-0.5 rounded-full">
                                                <span className="relative flex h-1.5 w-1.5">
                                                    <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-75" />
                                                    <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-emerald-600" />
                                                </span>
                                                Active Session
                                            </span>
                                        )}
                                    </div>
                                    <p className="text-xs text-text-secondary mt-0.5 truncate">
                                        {isCheckedIn
                                            ? `Timer running • Recorded today: ${elapsedTime}`
                                            : "Confirm your WFH session to mark attendance and track work hours."}
                                    </p>
                                </div>
                            </div>
                            <div className="self-stretch sm:self-auto shrink-0">
                                {isCheckedIn ? (
                                    <Button
                                        onClick={handleEndWorkSession}
                                        disabled={isCheckingOut || gpsLoading}
                                        variant="destructive"
                                        className="h-9 w-full sm:w-auto rounded-xl px-4 text-xs font-semibold shadow-sm transition-all"
                                    >
                                        {isCheckingOut || gpsLoading ? (
                                            <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                                        ) : (
                                            <LogOut className="mr-1.5 h-3.5 w-3.5" />
                                        )}
                                        End Work Session
                                    </Button>
                                ) : (
                                    <Button
                                        onClick={() => setWfhConfirmationOpen(true)}
                                        disabled={isCheckingIn || gpsLoading || Boolean(todayHoliday)}
                                        className="h-9 w-full sm:w-auto rounded-xl px-4 text-xs font-semibold shadow-sm flex items-center gap-1.5 transition-all"
                                    >
                                        {todayHoliday ? (
                                            "Company Holiday"
                                        ) : (
                                            <>
                                                Start Work From Home
                                                <ArrowRight className="h-3.5 w-3.5" />
                                            </>
                                        )}
                                    </Button>
                                )}
                            </div>
                        </div>
                    </CardContent>
                </Card>
                </motion.div>

                {/* Resignation Status Alert if any */}
                {rejectedResignation && (
                    <Card className="overflow-hidden rounded-2xl border-red-200 bg-red-50/70 shadow-2xs">
                        <CardContent className="flex min-w-0 flex-col gap-4 p-5 sm:flex-row sm:items-start sm:p-6">
                            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-red-100 text-red-700 border border-red-200">
                                <XCircle className="h-5 w-5" />
                            </div>
                            <div className="min-w-0 flex-1">
                                <div className="flex flex-wrap items-center gap-2">
                                    <h2 className="text-base font-bold text-red-900">Resignation Request Rejected</h2>
                                    <Badge className="border border-red-200 bg-red-100 text-[10px] font-bold uppercase tracking-wider text-red-700">
                                        Action completed
                                    </Badge>
                                </div>
                                <p className="mt-1.5 text-xs font-bold uppercase tracking-wide text-red-600">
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
                                className="shrink-0 border-red-200 bg-white font-bold text-red-700 hover:bg-red-100 rounded-xl"
                            >
                                View Details
                            </Button>
                        </CardContent>
                    </Card>
                )}

                {/* Company Holiday Alert */}
                {todayHoliday && (
                    <Card className="rounded-2xl border-blue-200 bg-blue-50/80 shadow-2xs">
                        <CardContent className="flex items-start gap-4 p-5 sm:p-6">
                            <span className="rounded-xl bg-white p-2.5 text-blue-600 border border-blue-200 shadow-2xs">
                                <CalendarDays className="h-5 w-5" />
                            </span>
                            <div>
                                <p className="text-xs font-bold uppercase tracking-wider text-blue-700">Company Holiday Today</p>
                                <h2 className="mt-1 text-xl font-bold text-blue-950 font-display">{todayHoliday.name}</h2>
                                <p className="mt-1 text-xs sm:text-sm font-medium text-blue-700">
                                    No office or WFH check-in is required. Today is excluded from working days.
                                </p>
                            </div>
                        </CardContent>
                    </Card>
                )}

                {/* 4. Four Refined KPI Cards (Consistent Heights, Clean Hierarchy) */}
                <div className="grid min-w-0 grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 auto-rows-fr items-stretch gap-4">
                    {/* KPI 1: Attendance Status */}
                    <Card 
                        onClick={() => setLocation("/employee/attendance")} 
                        className="h-full min-w-0 bg-white border border-slate-200/90 hover:border-emerald-300 hover:shadow-xs transition-all cursor-pointer group rounded-2xl shadow-2xs"
                    >
                        <CardContent className="h-full min-w-0 p-4 sm:p-5 flex flex-col justify-between">
                            <div className="flex justify-between items-start mb-3">
                                <div className="h-9 w-9 rounded-xl bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center justify-center shadow-2xs">
                                    <CheckCircle className="h-4 w-4 text-emerald-600" />
                                </div>
                                <Badge className={cn(
                                    "text-[10px] font-semibold px-2 py-0.5",
                                    isCheckedIn ? "bg-emerald-50 text-emerald-700 border-emerald-200" : "bg-slate-100 text-slate-600 border-slate-200"
                                )}>
                                    {isCheckedIn ? "Active" : "Inactive"}
                                </Badge>
                            </div>
                            <div>
                                <p className="text-slate-500 text-xs font-medium mb-0.5">Attendance Status</p>
                                <div className="text-xl font-bold text-slate-900 group-hover:text-emerald-600 transition-colors font-display">
                                    {isCheckedIn ? "Checked In" : "Not Checked In"}
                                </div>
                                <p className="text-[11px] text-slate-400 mt-1">
                                    {isCheckedIn ? "Session in progress" : "Ready to check in"}
                                </p>
                            </div>
                        </CardContent>
                    </Card>

                    {/* KPI 2: Leave Requests */}
                    <Card 
                        onClick={() => setLocation("/employee/leave")} 
                        className="h-full min-w-0 bg-white border border-slate-200/90 hover:border-amber-300 hover:shadow-xs transition-all cursor-pointer group rounded-2xl shadow-2xs"
                    >
                        <CardContent className="h-full min-w-0 p-4 sm:p-5 flex flex-col justify-between">
                            <div className="flex justify-between items-start mb-3">
                                <div className="h-9 w-9 rounded-xl bg-amber-50 text-amber-700 border border-amber-200 flex items-center justify-center shadow-2xs">
                                    <Calendar className="h-4 w-4 text-amber-600" />
                                </div>
                                <Badge className="bg-amber-50 text-amber-700 border-amber-200 text-[10px] font-semibold px-2 py-0.5">
                                    Requests
                                </Badge>
                            </div>
                            <div>
                                <p className="text-slate-500 text-xs font-medium mb-0.5">Leave Requests</p>
                                <div className="text-xl font-bold text-slate-900 group-hover:text-amber-600 transition-colors font-display">
                                    {isLoadingData ? <Loader2 className="h-4 w-4 animate-spin text-amber-600" /> : `${leaveStats.pending} Pending`}
                                </div>
                                <p className="text-[11px] text-slate-400 mt-1">Awaiting manager review</p>
                            </div>
                        </CardContent>
                    </Card>

                    {/* KPI 3: Logged Work Time */}
                    <Card 
                        onClick={() => setLocation("/employee/attendance")} 
                        className="h-full min-w-0 bg-white border border-slate-200/90 hover:border-blue-300 hover:shadow-xs transition-all cursor-pointer group rounded-2xl shadow-2xs"
                    >
                        <CardContent className="h-full min-w-0 p-4 sm:p-5 flex flex-col justify-between">
                            <div className="flex justify-between items-start mb-3">
                                <div className="h-9 w-9 rounded-xl bg-blue-50 text-blue-700 border border-blue-200 flex items-center justify-center shadow-2xs">
                                    <Clock className="h-4 w-4 text-blue-600" />
                                </div>
                                <Badge className="bg-blue-50 text-blue-700 border-blue-200 text-[10px] font-semibold px-2 py-0.5">
                                    Today
                                </Badge>
                            </div>
                            <div>
                                <p className="text-slate-500 text-xs font-medium mb-0.5">Logged Work Time</p>
                                <div className="text-xl font-bold text-slate-900 group-hover:text-blue-600 transition-colors tabular-nums font-display">
                                    {elapsedTime}
                                </div>
                                <p className="text-[11px] text-slate-400 mt-1">Total calculated hours</p>
                            </div>
                        </CardContent>
                    </Card>

                    {/* KPI 4: Request Time Off */}
                    <Card 
                        onClick={() => setLocation("/employee/apply-leave")} 
                        className="h-full min-w-0 bg-white border border-slate-200/90 hover:border-violet-300 hover:shadow-xs transition-all cursor-pointer group rounded-2xl shadow-2xs"
                    >
                        <CardContent className="h-full min-w-0 p-4 sm:p-5 flex flex-col justify-between">
                            <div className="flex justify-between items-start mb-3">
                                <div className="h-9 w-9 rounded-xl bg-violet-50 text-violet-700 border border-violet-200 flex items-center justify-center shadow-2xs">
                                    <Plane className="h-4 w-4 text-violet-600 -rotate-45" />
                                </div>
                                <Badge className="bg-violet-50 text-violet-700 border-violet-200 text-[10px] font-semibold px-2 py-0.5">
                                    Action
                                </Badge>
                            </div>
                            <div>
                                <p className="text-slate-500 text-xs font-medium mb-0.5">Request Time Off</p>
                                <div className="text-xl font-bold text-slate-900 group-hover:text-violet-600 transition-colors font-display">
                                    Apply Leave
                                </div>
                                <p className="text-[11px] text-slate-400 mt-1">Submit new leave request</p>
                            </div>
                        </CardContent>
                    </Card>
                </div>

                {/* 5. Analytics & History (Weekly Work Hours + Leave Applications) */}
                <div className="grid min-w-0 grid-cols-1 xl:grid-cols-2 auto-rows-fr items-stretch gap-4">
                    {/* Card A: My Leave Applications */}
                    <Card className="h-full min-w-0 bg-white border border-slate-200/90 rounded-2xl shadow-xs overflow-hidden flex flex-col">
                        <div className="min-w-0 p-4 sm:p-5 border-b border-slate-100 flex flex-wrap justify-between items-center gap-3">
                            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                                <FileText className="h-4 w-4 text-blue-600" />
                                My Leave Applications
                            </h2>
                            <div className="flex items-center gap-2">
                                <Link href="/employee/leave" className="text-xs font-semibold text-blue-600 hover:text-blue-700 hover:underline">
                                    View All
                                </Link>
                                <Badge className="bg-slate-100 text-slate-600 border border-slate-200 text-[10px] px-2 py-0.5 font-semibold">
                                    History
                                </Badge>
                            </div>
                        </div>
                        <CardContent className="min-w-0 p-0 flex-1">
                            <div className="divide-y divide-slate-100">
                                {isLoadingData ? (
                                    <div className="p-8 text-center"><Loader2 className="h-6 w-6 animate-spin mx-auto text-slate-400" /></div>
                                ) : (
                                    leaveRequests.length > 0 ? leaveRequests.map((req, i) => (
                                        <div key={i} className="min-w-0 p-4 hover:bg-slate-50/60 transition-colors">
                                            <div className="flex min-w-0 flex-col sm:flex-row justify-between items-start gap-2 mb-1.5">
                                                <div className="flex min-w-0 items-center gap-3">
                                                    <div className="h-8 w-8 shrink-0 bg-slate-50 rounded-lg flex items-center justify-center border border-slate-200/80 text-slate-600">
                                                        <Calendar className="h-4 w-4 text-slate-500" />
                                                    </div>
                                                    <div className="min-w-0">
                                                        <p className="text-xs font-bold text-slate-900">{req.leave_type}</p>
                                                        <p className="text-[11px] text-slate-500 mt-0.5">
                                                            {format(new Date(req.start_date), "MMM dd")} – {format(new Date(req.end_date), "MMM dd")} • {req.total_days} day(s)
                                                        </p>
                                                    </div>
                                                </div>
                                                <Badge className={cn(
                                                    "shrink-0 text-[10px] font-semibold px-2 py-0.5",
                                                    req.status === 'Approved' ? "bg-emerald-50 text-emerald-700 border-emerald-200" :
                                                    req.status === 'Rejected' ? "bg-rose-50 text-rose-700 border-rose-200" :
                                                    "bg-amber-50 text-amber-700 border-amber-200"
                                                )}>
                                                    {req.status === 'Pending' ? 'Awaiting Review' : req.status}
                                                </Badge>
                                            </div>
                                            {req.status === 'Pending' && (
                                                <div className="flex justify-end pt-1">
                                                    <Button 
                                                        onClick={() => handleCancelRequest(req.id)}
                                                        variant="ghost" 
                                                        size="sm"
                                                        className="h-7 text-xs text-rose-600 hover:text-rose-700 hover:bg-rose-50 px-2 rounded-lg"
                                                    >
                                                        Cancel Request
                                                    </Button>
                                                </div>
                                            )}
                                        </div>
                                    )) : (
                                        <div className="p-8 text-center text-slate-400">
                                            <Calendar className="h-6 w-6 mx-auto mb-1.5 text-slate-300" />
                                            <p className="text-xs font-medium">No recent leave requests</p>
                                        </div>
                                    )
                                )}
                            </div>
                        </CardContent>
                    </Card>

                    {/* Card B: Weekly Work Hours & Attendance Trend */}
                    <Card className="h-full min-w-0 bg-white border border-slate-200/90 rounded-2xl shadow-xs overflow-hidden flex flex-col">
                        <div className="min-w-0 p-4 sm:p-5 border-b border-slate-100 flex flex-wrap justify-between items-center gap-3">
                            <div className="flex items-center gap-2">
                                <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                                    <BarChart3 className="h-4 w-4 text-blue-600" />
                                    Weekly Work Hours
                                </h2>
                            </div>
                            <div className="flex items-center gap-2">
                                <Badge className="bg-blue-50 text-blue-700 border border-blue-200 text-[11px] px-2.5 py-0.5 font-bold">
                                    Total: {Math.floor(totalWeeklyHours)}h {Math.round((totalWeeklyHours % 1) * 60)}m
                                </Badge>
                                <Badge className="bg-slate-100 text-slate-600 border border-slate-200 text-[10px] px-2 py-0.5 font-semibold">
                                    Analytics
                                </Badge>
                            </div>
                        </div>

                        {/* Attendance Trend Strip (Real Backend Data) */}
                        <div className="px-4 sm:px-5 py-2.5 bg-slate-50/60 border-b border-slate-100 flex items-center justify-between gap-3 text-xs">
                            <div className="flex items-center gap-1.5 text-slate-600 font-medium">
                                <TrendingUp className="h-3.5 w-3.5 text-emerald-600" />
                                <span>Attendance Rate:</span>
                                <span className="font-bold text-slate-900">{attendanceSummary.percentage}%</span>
                            </div>
                            <div className="flex items-center gap-2 text-[11px]">
                                <span className="text-emerald-700 bg-emerald-50 border border-emerald-200 px-2 py-0.5 rounded-md font-semibold">
                                    {attendanceSummary.present} Present
                                </span>
                                {attendanceSummary.leave > 0 && (
                                    <span className="text-amber-700 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded-md font-semibold">
                                        {attendanceSummary.leave} Leave
                                    </span>
                                )}
                                {attendanceSummary.absent > 0 && (
                                    <span className="text-rose-700 bg-rose-50 border border-rose-200 px-2 py-0.5 rounded-md font-semibold">
                                        {attendanceSummary.absent} Absent
                                    </span>
                                )}
                            </div>
                        </div>

                        <CardContent className="min-w-0 p-4 sm:p-5 flex-1 min-h-[220px] w-full flex flex-col justify-center">
                            <ResponsiveContainer width="100%" height={190}>
                                <BarChart data={weeklyStats.length > 0 ? weeklyStats : [
                                    { name: 'Mon', hours: 0 },
                                    { name: 'Tue', hours: 0 },
                                    { name: 'Wed', hours: 0 },
                                    { name: 'Thu', hours: 0 },
                                    { name: 'Fri', hours: 0 },
                                    { name: 'Sat', hours: 0 }
                                ]}>
                                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#F1F5F9" />
                                    <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: '#64748B', fontWeight: 600 }} dy={8} />
                                    <YAxis axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: '#94A3B8' }} />
                                    <Tooltip 
                                        cursor={{ fill: 'rgba(13, 148, 136, 0.06)' }} 
                                        contentStyle={{ borderRadius: '12px', border: '1px solid rgba(255,255,255,0.1)', backgroundColor: '#0F172A', color: '#FFFFFF', padding: '8px 12px', fontSize: '12px', boxShadow: '0 10px 25px -5px rgba(0,0,0,0.3)' }}
                                        formatter={(value: unknown) => {
                                            const num = Number(value) || 0;
                                            const h = Math.floor(num);
                                            const m = Math.round((num - h) * 60);
                                            return [`${h}h ${m}m`, "Hours Logged"];
                                        }}
                                    />
                                    <Bar dataKey="hours" name="Hours Logged" fill="#0D9488" radius={[6, 6, 0, 0]} barSize={26} />
                                </BarChart>
                            </ResponsiveContainer>
                        </CardContent>
                    </Card>
                </div>

                {/* 6. Work From Home Confirmation Dialog */}
                <Dialog open={wfhConfirmationOpen} onOpenChange={setWfhConfirmationOpen}>
                    <DialogContent className="max-w-md overflow-hidden rounded-3xl border-teal-200 p-0 shadow-lg">
                        <div className="bg-gradient-to-br from-teal-600 via-teal-700 to-indigo-700 p-6 text-white">
                            <span className="mb-4 inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15 ring-1 ring-white/25">
                                <House className="h-6 w-6" />
                            </span>
                            <DialogHeader className="text-left">
                                <DialogTitle className="text-2xl font-bold font-display text-white">Confirm Work From Home</DialogTitle>
                                <DialogDescription className="leading-relaxed text-indigo-100 text-xs sm:text-sm mt-1">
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
                        <DialogFooter className="border-t border-slate-100 bg-slate-50 p-4 sm:p-5 flex justify-end gap-2">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => setWfhConfirmationOpen(false)}
                                disabled={isCheckingIn}
                                className="rounded-xl font-medium"
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                onClick={handleConfirmWorkFromHome}
                                disabled={isCheckingIn}
                                className="rounded-xl bg-blue-600 hover:bg-blue-700 font-semibold text-white shadow-xs"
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
