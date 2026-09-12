import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Users, UserX, UserCheck, DollarSign, CheckSquare, RefreshCw, ArrowRight, Clock, Calendar, MapPin, Home } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { useLocation } from "wouter";
import { getAttendanceSummary, getRecentCheckins, getWeeklyAttendance } from "@/services/api";
import { format } from "date-fns";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/hooks/use-auth-hook";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { PublishedAnnouncements } from "@/components/published-announcements";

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
    }, 5000); // Faster refresh for "lively" feel
    return () => clearInterval(interval);
  }, [isLive, selectedDate]);

  useEffect(() => {
    const timer = setInterval(() => setCurrentTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const getGreeting = () => {
    const h = currentTime.getHours();
    const name = user?.name || user?.username || "Admin";
    if (h >= 6 && h < 12) return `Good Morning, ${name}! ☀️`;
    if (h >= 12 && h < 17) return `Good Afternoon, ${name}! 🌤️`;
    if (h >= 17 && h < 21) return `Good Evening, ${name}! 🌙`;
    return `Good Night, ${name}! 🌙`;
  };

  const handleToggleLive = () => {
    setIsLive(!isLive);
    if (!isLive) fetchDashboardData();
  };

  const handleManualRefresh = () => {
    fetchDashboardData();
  };

  return (
    <Layout>
      <div className="min-w-0 space-y-6 sm:space-y-8 lg:space-y-10">
        <PublishedAnnouncements />
        <div className="flex min-w-0 flex-col gap-6 md:flex-row md:justify-between md:items-center bg-white p-4 sm:p-6 rounded-2xl border border-[#E5E7EB] shadow-sm relative overflow-hidden group">
          <div className="absolute top-0 right-0 w-[300px] h-[300px] bg-[#3B82F6]/5 rounded-full blur-[80px] pointer-events-none group-hover:bg-[#3B82F6]/10 transition-colors" />
          <div className="min-w-0">
            <h1 className="text-2xl sm:text-3xl font-display font-black text-[#1F2937] tracking-tight leading-tight break-words">Admin Overview</h1>
            <p className="text-[#6B7280] mt-2 text-sm font-black uppercase tracking-widest opacity-70">Manage your workforce</p>
          </div>
          <div className="flex w-full min-w-0 flex-col items-stretch gap-2 md:w-auto md:items-end relative z-10">
            <div className="w-full bg-white/80 backdrop-blur-md px-3 sm:px-6 py-4 rounded-2xl border border-[#E5E7EB] shadow-inner md:w-auto">
              <div className="grid min-w-0 grid-cols-2 items-center">
                <div className="min-w-0 text-right border-r border-[#E5E7EB] pr-3 sm:pr-4">
                  <div className="flex items-center justify-end gap-2 mb-1 opacity-70">
                    <Calendar className="h-3 w-3 shrink-0 text-[#2563EB]" />
                    <span className="text-[9px] sm:text-[10px] font-black text-[#6B7280] uppercase tracking-wider sm:tracking-[0.2em]">Calendar</span>
                  </div>
                  <p className="truncate text-base sm:text-lg font-black text-[#1F2937] leading-none">{format(currentTime, "EEEE")}</p>
                  <p className="text-[11px] font-bold text-[#6B7280] mt-1">{format(currentTime, "dd MMMM")}</p>
                </div>
                <div className="min-w-0 text-right pl-3 sm:pl-4">
                  <div className="flex items-center justify-end gap-2 mb-1 opacity-70">
                    <Clock className="h-3 w-3 shrink-0 text-[#2563EB]" />
                    <span className="text-[9px] sm:text-[10px] font-black text-[#6B7280] uppercase tracking-wider sm:tracking-[0.2em]">Current Time</span>
                  </div>
                  <p className="whitespace-nowrap text-xl sm:text-2xl font-black text-[#2563EB] tabular-nums leading-none drop-shadow-[0_0_10px_rgba(59,130,246,0.3)]">
                    {format(currentTime, "hh:mm:ss")}
                  </p>
                  <p className="text-[11px] font-black text-[#6B7280]/40 uppercase mt-1 tracking-widest">{format(currentTime, "a")}</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        {todayHoliday && (
          <div className="flex flex-col gap-2 rounded-2xl border border-blue-200 bg-blue-50 px-5 py-4 text-blue-900 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-xs font-black uppercase tracking-widest">Company Holiday</p>
              <p className="mt-1 text-lg font-black">{todayHoliday.name}</p>
            </div>
            <p className="text-sm font-bold text-blue-700">
              Attendance is not required and today is excluded from working-day calculations.
            </p>
          </div>
        )}

        <div className="grid min-w-0 grid-cols-1 auto-rows-fr items-stretch gap-4 sm:grid-cols-2 sm:gap-5 xl:grid-cols-3 xl:gap-6 min-[1800px]:grid-cols-6">
          <Card onClick={() => setLocation('/employees/profiles')} className="h-full min-h-[220px] sm:min-h-[236px] xl:min-h-[248px] bg-indigo-50 border-indigo-200 cursor-pointer group hover:shadow-sm transition-all duration-300 rounded-[24px] overflow-hidden relative">
            <div className="absolute top-0 right-0 w-32 h-32 bg-indigo-500/10 rounded-full blur-3xl -z-0 pointer-events-none group-hover:bg-indigo-500/20 transition-colors"></div>
            <CardContent className="h-full p-5 sm:p-6 relative z-10 flex min-w-0 flex-col">
              <div className="min-h-16 flex min-w-0 items-start justify-between gap-3 mb-6 sm:mb-8">
                <div className="shrink-0 p-4 rounded-2xl bg-white text-indigo-700 border border-indigo-200 group-hover:bg-indigo-600 group-hover:text-white transition-all duration-500 shadow-sm">
                  <Users className="w-7 h-7" />
                </div>
                <span className="invisible h-6 min-w-[76px]" aria-hidden="true" />
              </div>
              <div className="mt-auto">
                <p className="min-h-8 w-full min-w-0 flex items-end text-[11px] leading-4 font-black text-indigo-900/60 uppercase tracking-[0.2em] sm:tracking-[0.3em] mb-2 [overflow-wrap:anywhere]">Total Employees</p>
                <h3 className="max-w-full text-4xl sm:text-5xl leading-none font-black text-indigo-950 font-display tracking-tighter tabular-nums break-words">{stats.total}</h3>
              </div>
            </CardContent>
          </Card>

          <Card onClick={() => setLocation('/approvals/monitor')} className="h-full min-h-[220px] sm:min-h-[236px] xl:min-h-[248px] bg-amber-50 border-amber-200 cursor-pointer group hover:shadow-sm transition-all duration-300 rounded-[24px] overflow-hidden relative">
            <div className="absolute top-0 right-0 w-32 h-32 bg-amber-500/10 rounded-full blur-3xl -z-0 pointer-events-none group-hover:bg-amber-500/20 transition-colors"></div>
            <CardContent className="h-full p-5 sm:p-6 relative z-10 flex min-w-0 flex-col">
              <div className="min-h-16 flex min-w-0 items-start justify-between gap-3 mb-6 sm:mb-8">
                <div className="shrink-0 p-4 rounded-2xl bg-white text-amber-700 border border-amber-200 group-hover:bg-amber-600 group-hover:text-white transition-all duration-500 shadow-sm">
                  <Clock className="w-7 h-7" />
                </div>
                <Badge className="h-6 min-w-[76px] justify-center whitespace-nowrap bg-amber-600/10 text-amber-700 border-none px-3 py-1 rounded-lg text-[10px] font-black uppercase tracking-widest">Awaiting</Badge>
              </div>
              <div className="mt-auto">
                <p className="min-h-8 w-full min-w-0 flex items-end text-[11px] leading-4 font-black text-amber-900/60 uppercase tracking-[0.2em] sm:tracking-[0.3em] mb-2 [overflow-wrap:anywhere]">Pending Leaves</p>
                <h3 className="max-w-full text-4xl sm:text-5xl leading-none font-black text-amber-950 font-display tracking-tighter tabular-nums break-words">{stats.pendingLeaves}</h3>
              </div>
            </CardContent>
          </Card>

          <Card onClick={() => setLocation('/attendance/detailed?status=present&date=today')} className="h-full min-h-[220px] sm:min-h-[236px] xl:min-h-[248px] bg-emerald-50 border-emerald-200 cursor-pointer group hover:shadow-sm transition-all duration-300 rounded-[24px] overflow-hidden relative">
            <div className="absolute top-0 right-0 w-32 h-32 bg-emerald-500/10 rounded-full blur-3xl -z-0 pointer-events-none group-hover:bg-emerald-500/20 transition-colors"></div>
            <CardContent className="h-full p-5 sm:p-6 relative z-10 flex min-w-0 flex-col">
              <div className="min-h-16 flex min-w-0 items-start justify-between gap-3 mb-6 sm:mb-8">
                <div className="shrink-0 p-4 rounded-2xl bg-white text-emerald-700 border border-emerald-200 group-hover:bg-emerald-600 group-hover:text-white transition-all duration-500 shadow-sm">
                  <UserCheck className="w-7 h-7" />
                </div>
                <Badge className="h-6 min-w-[76px] justify-center whitespace-nowrap bg-emerald-600/10 text-emerald-700 border-none px-3 py-1 rounded-lg text-[10px] font-black uppercase tracking-widest">Present</Badge>
              </div>
              <div className="mt-auto">
                <p className="min-h-8 w-full min-w-0 flex items-end text-[11px] leading-4 font-black text-emerald-900/60 uppercase tracking-[0.2em] sm:tracking-[0.3em] mb-2 [overflow-wrap:anywhere]">Present Today</p>
                <h3 className="max-w-full text-4xl sm:text-5xl leading-none font-black text-emerald-950 font-display tracking-tighter tabular-nums break-words">{stats.present}</h3>
              </div>
            </CardContent>
          </Card>

          <Card onClick={() => setLocation('/attendance/detailed?status=absent&date=today')} className="h-full min-h-[220px] sm:min-h-[236px] xl:min-h-[248px] bg-rose-50 border-rose-200 cursor-pointer group hover:shadow-sm transition-all duration-300 rounded-[24px] overflow-hidden relative">
            <div className="absolute top-0 right-0 w-32 h-32 bg-rose-500/10 rounded-full blur-3xl -z-0 pointer-events-none group-hover:bg-rose-500/20 transition-colors"></div>
            <CardContent className="h-full p-5 sm:p-6 relative z-10 flex min-w-0 flex-col">
              <div className="min-h-16 flex min-w-0 items-start justify-between gap-3 mb-6 sm:mb-8">
                <div className="shrink-0 p-4 rounded-2xl bg-white text-rose-700 border border-rose-200 group-hover:bg-rose-600 group-hover:text-white transition-all duration-500 shadow-sm">
                  <UserX className="w-7 h-7" />
                </div>
                <Badge className="h-6 min-w-[76px] justify-center whitespace-nowrap bg-rose-600/10 text-rose-700 border-none px-3 py-1 rounded-lg text-[10px] font-black uppercase tracking-widest">Absent</Badge>
              </div>
              <div className="mt-auto">
                <p className="min-h-8 w-full min-w-0 flex items-end text-[11px] leading-4 font-black text-rose-900/60 uppercase tracking-[0.2em] sm:tracking-[0.3em] mb-2 [overflow-wrap:anywhere]">Absent Today</p>
                <h3 className="max-w-full text-4xl sm:text-5xl leading-none font-black text-rose-950 font-display tracking-tighter tabular-nums break-words">{stats.absent}</h3>
              </div>
            </CardContent>
          </Card>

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
            className="h-full min-h-[220px] sm:min-h-[236px] xl:min-h-[248px] bg-purple-50 border-purple-200 cursor-pointer group hover:shadow-sm transition-all duration-300 rounded-[24px] overflow-hidden relative focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-purple-300"
          >
            <div className="absolute top-0 right-0 w-32 h-32 bg-purple-500/10 rounded-full blur-3xl -z-0 pointer-events-none group-hover:bg-purple-500/20 transition-colors"></div>
            <CardContent className="h-full p-5 sm:p-6 relative z-10 flex min-w-0 flex-col">
              <div className="min-h-16 flex min-w-0 items-start justify-between gap-3 mb-6 sm:mb-8">
                <div className="shrink-0 p-4 rounded-2xl bg-white text-purple-700 border border-purple-200 group-hover:bg-purple-600 group-hover:text-white transition-all duration-500 shadow-sm">
                  <Home className="w-7 h-7" />
                </div>
                <span className="invisible h-6 min-w-[76px]" aria-hidden="true" />
              </div>
              <div className="mt-auto">
                <p className="min-h-8 w-full min-w-0 flex items-end text-[11px] leading-4 font-black text-purple-900/60 uppercase tracking-[0.2em] sm:tracking-[0.3em] mb-2 [overflow-wrap:anywhere]">Work From Home</p>
                <h3 className="max-w-full text-4xl sm:text-5xl leading-none font-black text-purple-950 font-display tracking-tighter tabular-nums break-words">{stats.wfh}</h3>
              </div>
            </CardContent>
          </Card>

          <Card onClick={() => setLocation('/approvals/monitor?view=on-leave-today')} className="h-full min-h-[220px] sm:min-h-[236px] xl:min-h-[248px] bg-sky-50 border-sky-200 cursor-pointer group hover:shadow-sm transition-all duration-300 rounded-[24px] overflow-hidden relative">
            <div className="absolute top-0 right-0 w-32 h-32 bg-sky-500/10 rounded-full blur-3xl -z-0 pointer-events-none group-hover:bg-sky-500/20 transition-colors"></div>
            <CardContent className="h-full p-5 sm:p-6 relative z-10 flex min-w-0 flex-col">
              <div className="min-h-16 flex min-w-0 items-start justify-between gap-3 mb-6 sm:mb-8">
                <div className="shrink-0 p-4 rounded-2xl bg-white text-sky-700 border border-sky-200 group-hover:bg-sky-600 group-hover:text-white transition-all duration-500 shadow-sm">
                  <Calendar className="w-7 h-7" />
                </div>
                <Badge className="h-6 min-w-[76px] justify-center whitespace-nowrap bg-sky-600/10 text-sky-700 border-none px-3 py-1 rounded-lg text-[10px] font-black uppercase tracking-widest">Approved</Badge>
              </div>
              <div className="mt-auto">
                <p className="min-h-8 w-full min-w-0 flex items-end text-[11px] leading-4 font-black text-sky-900/60 uppercase tracking-[0.2em] sm:tracking-[0.3em] mb-2 [overflow-wrap:anywhere]">On Leave Today</p>
                <h3 className="max-w-full text-4xl sm:text-5xl leading-none font-black text-sky-950 font-display tracking-tighter tabular-nums break-words">{stats.onLeave}</h3>
              </div>
            </CardContent>
          </Card>
        </div>

        <div className="pb-20">
          <Card className="bg-white border-[#E5E7EB] shadow-sm rounded-[32px] overflow-hidden relative group w-full">
            <CardHeader className="p-5 sm:p-8 lg:p-10 border-b border-[#E5E7EB] flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-6 backdrop-blur-xl relative z-10">
              <div className="flex min-w-0 flex-col sm:flex-row items-start sm:items-center gap-4 sm:gap-6">
                <div className="shrink-0 p-4 sm:p-5 bg-[#EDE7DC] rounded-3xl border border-[#E5E7EB] shadow-sm transform group-hover:rotate-6 transition-transform duration-500">
                  <Users className="w-8 h-8 text-[#2563EB]" strokeWidth={3} />
                </div>
                <div className="min-w-0">
                  <CardTitle className="text-2xl sm:text-3xl font-black text-[#1F2937] font-display uppercase tracking-wider [overflow-wrap:anywhere]">Attendance Flow</CardTitle>
                  <p className="max-w-full text-[#6B7280] text-[11px] font-bold mt-2 tracking-[0.2em] sm:tracking-[0.4em] uppercase opacity-70 [overflow-wrap:anywhere]">Weekly resource utilization</p>
                </div>
              </div>
              <div className="flex shrink-0 items-center self-end gap-4 sm:self-auto">
                <Button
                  variant="outline"
                  size="icon"
                  onClick={handleManualRefresh}
                  className="w-14 h-14 rounded-2xl bg-white border-[#E5E7EB] text-[#1F2937] hover:bg-white hover:border-[#2563EB] transition-all duration-300"
                >
                  <RefreshCw className={`w-6 h-6 ${isLoading ? 'animate-spin' : ''}`} />
                </Button>
              </div>
            </CardHeader>
            <CardContent className="min-w-0 p-4 sm:p-8 lg:p-12">
              <div className="h-[320px] sm:h-[400px] min-w-0 w-full mt-2 sm:mt-6">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={weeklyAttendance} margin={{ top: 0, right: 0, left: -20, bottom: 40 }}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(0,0,0,0.05)" />
                    <XAxis
                      dataKey="name"
                      axisLine={false}
                      tickLine={false}
                      height={70}
                      tick={(props: any) => {
                        const { x, y, payload } = props;
                        const item = weeklyAttendance[payload.index];
                        return (
                          <g transform={`translate(${x},${y})`}>
                            <text x={0} y={0} dy={24} textAnchor="middle" fill="#2563EB" className="text-[12px] font-black tracking-tight">{item?.date ? format(new Date(item.date), "dd MMM") : payload.value}</text>
                            <text
                              x={0}
                              y={0}
                              dy={42}
                              textAnchor="middle"
                              fill={item?.is_company_holiday ? "#2563EB" : "#6B7280"}
                              className="text-[9px] font-black uppercase tracking-[0.18em]"
                            >
                              {item?.is_company_holiday ? "Holiday" : payload.value}
                            </text>
                          </g>
                        );
                      }}
                    />
                    <YAxis axisLine={false} tickLine={false} tick={{ fontSize: 11, fill: '#6B7280', fontWeight: '900' }} />
                    <Tooltip
                      cursor={{ fill: 'rgba(255,255,255,0.02)' }}
                      contentStyle={{ backgroundColor: 'white', border: '1px solid #E2E8F0', borderRadius: '16px', padding: '20px', boxShadow: '0 10px 15px -3px rgba(0,0,0,0.1)' }}
                      itemStyle={{ textTransform: 'uppercase', fontSize: '10px', fontWeight: '900', letterSpacing: '1px' }}
                    />
                    <Legend iconType="circle" wrapperStyle={{ paddingTop: '50px', fontSize: '10px', textTransform: 'uppercase', fontWeight: '900', letterSpacing: '2px', opacity: 0.8 }} />
                    <Bar dataKey="present" fill="#2563EB" name="Employees Present" radius={[8, 8, 0, 0]} barSize={24} />
                    <Bar dataKey="absent" fill="#F43F5E" name="Employees Absent" radius={[8, 8, 0, 0]} barSize={24} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>

        </div>
      </div>
    </Layout>
  );
}
