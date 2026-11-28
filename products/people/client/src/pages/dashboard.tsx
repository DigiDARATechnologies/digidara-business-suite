import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Users, UserX, UserCheck, RefreshCw, ArrowRight, Clock, Calendar, Home } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { useLocation } from "wouter";
import { getAttendanceSummary, getRecentCheckins, getWeeklyAttendance } from "@/services/api";
import { format } from "date-fns";
import { useAuth } from "@/hooks/use-auth-hook";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { PublishedAnnouncements } from "@/components/published-announcements";
import { ExecutiveBriefingCard } from "@/components/ExecutiveBriefingCard";
import { RetentionRiskCard } from "@/components/RetentionRiskCard";

const kpiGridVariants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.05 },
  },
};

const kpiCardVariants = {
  hidden: { opacity: 0, y: 12 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.3, ease: [0.16, 1, 0.3, 1] },
  },
};

export default function Dashboard() {
  const { user } = useAuth();
  const [, setLocation] = useLocation();
  const [recentActivity, setRecentActivity] = useState<any[]>([]);
  const [weeklyAttendance, setWeeklyAttendance] = useState<any[]>([]);
  const [stats, setStats] = useState({
    total: 0,
    present: 0,
    absent: 0,
    wfh: 0,
    onLeave: 0,
    pendingLeaves: 0
  });
  const [isLive, setIsLive] = useState(true);
  const [lastUpdated, setLastUpdated] = useState<Date>(new Date());
  const [isLoading, setIsLoading] = useState(false);
  const [currentTime, setCurrentTime] = useState(new Date());
  const [selectedDate, setSelectedDate] = useState(format(new Date(), "yyyy-MM-dd"));
  const [todayHoliday, setTodayHoliday] = useState<any | null>(null);

  const fetchDashboardData = async () => {
    try {
      setIsLoading(true);

      // Fetch stats independently so one failure doesn't break everything
      try {
        const attendanceSummary = await getAttendanceSummary();
        setTodayHoliday(attendanceSummary?.company_holiday || null);
        setStats(prev => ({
          ...prev,
          total: Number(attendanceSummary?.total_employees) || 0,
          present: Number(attendanceSummary?.present_today) || 0,
          absent: Number(attendanceSummary?.absent_today) || 0,
          wfh: Number(attendanceSummary?.wfh) || 0,
          onLeave: Number(attendanceSummary?.on_leave) || 0
        }));
      } catch (e) {
        console.error("Failed to load employee stats", e);
      }

      try {
        const checkinData = await getRecentCheckins();
        setRecentActivity(checkinData && checkinData.length > 0 ? checkinData : []);
      } catch (e) {
        console.error("Failed to load recent checkins", e);
      }

      try {
        const weeklyData = await getWeeklyAttendance(selectedDate);
        setWeeklyAttendance(weeklyData && weeklyData.length > 0 ? weeklyData : []);
      } catch (e) {
        console.error("Failed to load weekly attendance", e);
      }

      try {
        const leaveRes = await fetchWithAuth("/api/approvals/leave");
        if (leaveRes.ok) {
          const leaveJson = await leaveRes.json();
          const pendingCount = leaveJson.success ? leaveJson.data.filter((l: any) => l.status?.toLowerCase() === 'pending').length : 0;
          setStats(prev => ({ ...prev, pendingLeaves: pendingCount }));
        }
      } catch (e) {
        console.error("Failed to load leaves", e);
      }

      setLastUpdated(new Date());
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
    const interval = setInterval(() => {
      if (isLive) {
        fetchDashboardData();
      }
    }, 5000);
    return () => clearInterval(interval);
  }, [isLive, selectedDate]);

  useEffect(() => {
    const timer = setInterval(() => setCurrentTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const handleManualRefresh = () => {
    fetchDashboardData();
  };

  return (
    <Layout>
      <div className="min-w-0 space-y-6">
        <PublishedAnnouncements />

        {/* Modern Top Overview Header */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
          className="flex min-w-0 flex-col gap-4 md:flex-row md:justify-between md:items-center bg-surface-card p-5 sm:p-6 rounded-2xl border border-border shadow-sm relative overflow-hidden"
        >
          <div className="pointer-events-none absolute -right-16 -top-16 h-44 w-44 rounded-full bg-primary/10 blur-2xl" />
          <div className="min-w-0 relative z-10">
            <div className="flex items-center gap-2.5 mb-1">
              <h1 className="text-2xl sm:text-2xl font-display font-bold text-text-heading tracking-tight leading-tight">
                Admin Overview
              </h1>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-75" />
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
                </span>
                Live Sync
              </span>
            </div>
            <p className="text-text-secondary text-xs font-medium">
              Real-time workforce attendance & operational summary
            </p>
          </div>
          <div className="flex w-full min-w-0 flex-col items-stretch gap-2 md:w-auto md:items-end relative z-10">
            <div className="w-full bg-surface-secondary/80 px-4 py-2.5 rounded-xl border border-border md:w-auto flex items-center gap-6 shadow-2xs">
              <div className="flex items-center gap-2.5 border-r border-border pr-5">
                <div className="h-8 w-8 rounded-lg bg-primary-subtle text-primary flex items-center justify-center shrink-0">
                  <Calendar className="h-4 w-4" />
                </div>
                <div>
                  <p className="text-xs font-bold text-text-primary leading-tight">{format(currentTime, "EEEE, dd MMM")}</p>
                  <p className="text-[10px] text-text-muted font-medium">Calendar Date</p>
                </div>
              </div>
              <div className="flex items-center gap-2.5">
                <div className="h-8 w-8 rounded-lg bg-primary-subtle text-primary flex items-center justify-center shrink-0">
                  <Clock className="h-4 w-4" />
                </div>
                <div>
                  <p className="text-sm font-extrabold text-primary tabular-nums leading-tight">{format(currentTime, "hh:mm:ss a")}</p>
                  <p className="text-[10px] text-text-muted font-medium">IST Office Time</p>
                </div>
              </div>
            </div>
          </div>
        </motion.div>

        <ExecutiveBriefingCard />

        {todayHoliday && (
          <div className="flex flex-col gap-2 rounded-2xl border border-teal-200 bg-teal-50/70 px-4 py-3 text-teal-900 sm:flex-row sm:items-center sm:justify-between shadow-xs">
            <div className="flex items-center gap-2.5">
              <span className="p-1.5 rounded-lg bg-teal-100 text-teal-700 font-bold text-xs">🎉</span>
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-teal-600">Company Holiday Today</p>
                <p className="text-sm font-extrabold text-teal-950">{todayHoliday.name}</p>
              </div>
            </div>
            <p className="text-xs font-medium text-teal-700">
              Attendance is not required and today is excluded from working-day calculations.
            </p>
          </div>
        )}

        {/* Modern 5-Card Executive KPI Grid */}
        <motion.div
          variants={kpiGridVariants}
          initial="hidden"
          animate="visible"
          className="grid min-w-0 grid-cols-1 auto-rows-fr items-stretch gap-3.5 sm:grid-cols-2 lg:grid-cols-3 min-[1600px]:grid-cols-5"
        >
          <motion.div variants={kpiCardVariants} whileHover={{ y: -3 }}>
            <Card onClick={() => setLocation('/employees/profiles')} className="h-full min-h-[144px] bg-surface-card border-border cursor-pointer group hover:border-teal-400 hover:shadow-md transition-all duration-200 rounded-2xl overflow-hidden relative">
              <div className="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-teal-500 to-blue-500 opacity-0 group-hover:opacity-100 transition-opacity" />
              <CardContent className="h-full p-4 sm:p-5 relative z-10 flex min-w-0 flex-col justify-between">
                <div className="flex min-w-0 items-start justify-between gap-3 mb-3">
                  <div className="shrink-0 p-2.5 rounded-xl bg-teal-50 text-teal-600 border border-teal-100 group-hover:bg-teal-600 group-hover:text-white transition-all duration-200 shadow-2xs">
                    <Users className="w-5 h-5" />
                  </div>
                  <span className="text-[11px] font-semibold text-slate-400 flex items-center gap-1 group-hover:text-teal-600 transition-colors">
                    View <ArrowRight className="w-3 h-3 group-hover:translate-x-0.5 transition-transform" />
                  </span>
                </div>
                <div>
                  <p className="text-xs font-semibold text-text-secondary tracking-tight mb-1">Total Employees</p>
                  <h3 className="text-2xl sm:text-3xl font-extrabold text-text-heading font-display tracking-tight tabular-nums">{stats.total}</h3>
                </div>
              </CardContent>
            </Card>
          </motion.div>

          <motion.div variants={kpiCardVariants} whileHover={{ y: -3 }}>
            <Card onClick={() => setLocation('/approvals/monitor')} className="h-full min-h-[144px] bg-surface-card border-border cursor-pointer group hover:border-amber-400 hover:shadow-md transition-all duration-200 rounded-2xl overflow-hidden relative">
              <div className="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-amber-400 to-orange-500 opacity-0 group-hover:opacity-100 transition-opacity" />
              <CardContent className="h-full p-4 sm:p-5 relative z-10 flex min-w-0 flex-col justify-between">
                <div className="flex min-w-0 items-start justify-between gap-3 mb-3">
                  <div className="shrink-0 p-2.5 rounded-xl bg-amber-50 text-amber-600 border border-amber-100 group-hover:bg-amber-600 group-hover:text-white transition-all duration-200 shadow-2xs">
                    <Clock className="w-5 h-5" />
                  </div>
                  <Badge className="bg-amber-50 text-amber-700 border-amber-200 px-2 py-0.5 rounded-full text-[10px] font-bold">Awaiting</Badge>
                </div>
                <div>
                  <p className="text-xs font-semibold text-text-secondary tracking-tight mb-1">Pending Leaves</p>
                  <h3 className="text-2xl sm:text-3xl font-extrabold text-text-heading font-display tracking-tight tabular-nums">{stats.pendingLeaves}</h3>
                </div>
              </CardContent>
            </Card>
          </motion.div>

          <motion.div variants={kpiCardVariants} whileHover={{ y: -3 }}>
            <Card onClick={() => setLocation('/attendance/detailed?status=present&date=today')} className="h-full min-h-[144px] bg-surface-card border-border cursor-pointer group hover:border-emerald-400 hover:shadow-md transition-all duration-200 rounded-2xl overflow-hidden relative">
              <div className="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-emerald-400 to-teal-500 opacity-0 group-hover:opacity-100 transition-opacity" />
              <CardContent className="h-full p-4 sm:p-5 relative z-10 flex min-w-0 flex-col justify-between">
                <div className="flex min-w-0 items-start justify-between gap-3 mb-3">
                  <div className="shrink-0 p-2.5 rounded-xl bg-emerald-50 text-emerald-600 border border-emerald-100 group-hover:bg-emerald-600 group-hover:text-white transition-all duration-200 shadow-2xs">
                    <UserCheck className="w-5 h-5" />
                  </div>
                  <Badge className="bg-emerald-50 text-emerald-700 border-emerald-200 px-2 py-0.5 rounded-full text-[10px] font-bold">Present</Badge>
                </div>
                <div>
                  <p className="text-xs font-semibold text-text-secondary tracking-tight mb-1">Present Today</p>
                  <h3 className="text-2xl sm:text-3xl font-extrabold text-text-heading font-display tracking-tight tabular-nums">{stats.present}</h3>
                </div>
              </CardContent>
            </Card>
          </motion.div>

          <motion.div variants={kpiCardVariants} whileHover={{ y: -3 }}>
            <Card onClick={() => setLocation('/attendance/detailed?status=absent&date=today')} className="h-full min-h-[144px] bg-surface-card border-border cursor-pointer group hover:border-rose-400 hover:shadow-md transition-all duration-200 rounded-2xl overflow-hidden relative">
              <div className="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-rose-400 to-pink-500 opacity-0 group-hover:opacity-100 transition-opacity" />
              <CardContent className="h-full p-4 sm:p-5 relative z-10 flex min-w-0 flex-col justify-between">
                <div className="flex min-w-0 items-start justify-between gap-3 mb-3">
                  <div className="shrink-0 p-2.5 rounded-xl bg-rose-50 text-rose-600 border border-rose-100 group-hover:bg-rose-600 group-hover:text-white transition-all duration-200 shadow-2xs">
                    <UserX className="w-5 h-5" />
                  </div>
                  <Badge className="bg-rose-50 text-rose-700 border-rose-200 px-2 py-0.5 rounded-full text-[10px] font-bold">Absent</Badge>
                </div>
                <div>
                  <p className="text-xs font-semibold text-text-secondary tracking-tight mb-1">Absent Today</p>
                  <h3 className="text-2xl sm:text-3xl font-extrabold text-text-heading font-display tracking-tight tabular-nums">{stats.absent}</h3>
                </div>
              </CardContent>
            </Card>
          </motion.div>

          <motion.div variants={kpiCardVariants} whileHover={{ y: -3 }}>
            <Card
              onClick={() => setLocation('/attendance/detailed?status=wfh&date=today')}
              role="link"
              tabIndex={0}
              aria-label={`View ${stats.wfh} employees working from home today`}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault();
                  setLocation('/attendance/detailed?status=wfh&date=today');
                }
              }}
              className="h-full min-h-[144px] bg-surface-card border-border cursor-pointer group hover:border-purple-400 hover:shadow-md transition-all duration-200 rounded-2xl overflow-hidden relative focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-purple-300"
            >
              <div className="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-purple-500 to-indigo-500 opacity-0 group-hover:opacity-100 transition-opacity" />
              <CardContent className="h-full p-4 sm:p-5 relative z-10 flex min-w-0 flex-col justify-between">
                <div className="flex min-w-0 items-start justify-between gap-3 mb-3">
                  <div className="shrink-0 p-2.5 rounded-xl bg-purple-50 text-purple-600 border border-purple-100 group-hover:bg-purple-600 group-hover:text-white transition-all duration-200 shadow-2xs">
                    <Home className="w-5 h-5" />
                  </div>
                  <Badge className="bg-purple-50 text-purple-700 border-purple-200 px-2 py-0.5 rounded-full text-[10px] font-bold">Remote</Badge>
                </div>
                <div>
                  <p className="text-xs font-semibold text-text-secondary tracking-tight mb-1">Work From Home</p>
                  <h3 className="text-2xl sm:text-3xl font-extrabold text-text-heading font-display tracking-tight tabular-nums">{stats.wfh}</h3>
                </div>
              </CardContent>
            </Card>
          </motion.div>

          <motion.div variants={kpiCardVariants} whileHover={{ y: -3 }}>
            <Card onClick={() => setLocation('/approvals/monitor?view=on-leave-today')} className="h-full min-h-[144px] bg-surface-card border-border cursor-pointer group hover:border-sky-400 hover:shadow-md transition-all duration-200 rounded-2xl overflow-hidden relative">
              <div className="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-sky-400 to-blue-500 opacity-0 group-hover:opacity-100 transition-opacity" />
              <CardContent className="h-full p-4 sm:p-5 relative z-10 flex min-w-0 flex-col justify-between">
                <div className="flex min-w-0 items-start justify-between gap-3 mb-3">
                  <div className="shrink-0 p-2.5 rounded-xl bg-sky-50 text-sky-600 border border-sky-100 group-hover:bg-sky-600 group-hover:text-white transition-all duration-200 shadow-2xs">
                    <Calendar className="w-5 h-5" />
                  </div>
                  <Badge className="bg-sky-50 text-sky-700 border-sky-200 px-2 py-0.5 rounded-full text-[10px] font-bold">Approved</Badge>
                </div>
                <div>
                  <p className="text-xs font-semibold text-text-secondary tracking-tight mb-1">On Leave Today</p>
                  <h3 className="text-2xl sm:text-3xl font-extrabold text-text-heading font-display tracking-tight tabular-nums">{stats.onLeave}</h3>
                </div>
              </CardContent>
            </Card>
          </motion.div>
        </motion.div>

        {/* Predictive AI Retention & Flight Risk Insights */}
        <RetentionRiskCard className="mb-6" />

        {/* Modern Attendance Flow Chart Card */}
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, delay: 0.15, ease: [0.16, 1, 0.3, 1] }}
          className="pb-12"
        >
          <Card className="bg-surface-card border-border shadow-sm rounded-2xl overflow-hidden relative group w-full">
            <CardHeader className="p-5 sm:p-6 border-b border-border flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
              <div className="flex items-center gap-3.5">
                <div className="shrink-0 p-2.5 bg-primary-subtle text-primary rounded-xl border border-primary/20">
                  <Users className="w-5 h-5" />
                </div>
                <div>
                  <CardTitle className="text-lg font-bold text-text-heading font-display tracking-tight">Weekly Attendance Flow</CardTitle>
                  <p className="text-text-secondary text-xs font-medium mt-0.5">Workforce presence & absence trends across the current week</p>
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-3">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleManualRefresh}
                  className="rounded-xl border-border text-text-primary hover:bg-surface-secondary text-xs font-semibold h-8.5 px-3 flex items-center gap-1.5"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
                  Refresh
                </Button>
              </div>
            </CardHeader>
            <CardContent className="min-w-0 p-5 sm:p-6 lg:p-8">
              <div className="h-[280px] sm:h-[340px] min-w-0 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={weeklyAttendance} margin={{ top: 10, right: 10, left: -20, bottom: 20 }}>
                    <defs>
                      <linearGradient id="presentBarGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#0D9488" stopOpacity={1} />
                        <stop offset="100%" stopColor="#0F766E" stopOpacity={0.85} />
                      </linearGradient>
                      <linearGradient id="absentBarGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#F43F5E" stopOpacity={1} />
                        <stop offset="100%" stopColor="#E11D48" stopOpacity={0.85} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" strokeOpacity={0.6} />
                    <XAxis
                      dataKey="name"
                      axisLine={false}
                      tickLine={false}
                      tick={(props: any) => {
                        const { x, y, payload } = props;
                        const item = weeklyAttendance[payload.index];
                        return (
                          <g transform={`translate(${x},${y})`}>
                            <text x={0} y={0} dy={16} textAnchor="middle" fill="currentColor" className="text-[11.5px] font-semibold fill-slate-700 dark:fill-slate-200">{item?.date ? format(new Date(item.date), "dd MMM") : payload.value}</text>
                            <text
                              x={0}
                              y={0}
                              dy={30}
                              textAnchor="middle"
                              fill={item?.is_company_holiday ? "#0D9488" : "#94A3B8"}
                              className="text-[9.5px] font-medium"
                            >
                              {item?.is_company_holiday ? "Holiday" : payload.value}
                            </text>
                          </g>
                        );
                      }}
                    />
                    <YAxis axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: '#94A3B8', fontWeight: '500' }} />
                    <Tooltip
                      cursor={{ fill: 'rgba(13, 148, 136, 0.06)' }}
                      contentStyle={{ backgroundColor: '#0F172A', border: '1px solid rgba(255,255,255,0.1)', borderRadius: '12px', padding: '12px 16px', color: '#FFFFFF', boxShadow: '0 12px 28px -6px rgba(0,0,0,0.3)' }}
                      itemStyle={{ fontSize: '12px', fontWeight: '600' }}
                    />
                    <Legend iconType="circle" wrapperStyle={{ paddingTop: '20px', fontSize: '11px', fontWeight: '600' }} />
                    <Bar dataKey="present" fill="url(#presentBarGrad)" name="Employees Present" radius={[6, 6, 0, 0]} barSize={22} />
                    <Bar dataKey="absent" fill="url(#absentBarGrad)" name="Employees Absent" radius={[6, 6, 0, 0]} barSize={22} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>
        </motion.div>
      </div>
    </Layout>
  );
}
