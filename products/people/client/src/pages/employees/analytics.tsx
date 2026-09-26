import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Users, TrendingUp, UserPlus, UserMinus } from "lucide-react";
import { useLocation } from "wouter";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import {
    LineChart,
    Line,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    ResponsiveContainer,
    Legend
} from 'recharts';

// Helper to generate dynamic growth trend
function generateGrowthTrend(employees: any[]) {
    const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    const currentYear = new Date().getFullYear();
    const data = months.map(m => ({ month: m, total: 0, hires: 0, exits: 0 }));
    
    employees.forEach(emp => {
        const jDate = new Date(emp.joiningDate || emp.joining_date);
        if (jDate.getFullYear() === currentYear) {
            data[jDate.getMonth()].hires++;
        }
    });

    let runningTotal = employees.length - employees.filter(e => {
        const d = new Date(e.joiningDate || e.joining_date);
        return d.getFullYear() === currentYear;
    }).length;

    data.forEach(d => {
        runningTotal += d.hires;
        d.total = runningTotal;
    });
    return data;
}

export default function EmployeeAnalytics() {
    const [employees, setEmployees] = useState<any[]>([]);
    const [attendance, setAttendance] = useState<any[]>([]);
    const [, setLocation] = useLocation();

    useEffect(() => {
        // Use fetchWithAuth for standardized API communication
        Promise.all([
            fetchWithAuth("/api/employees/").then(r => r.json()),
            fetchWithAuth("/api/attendance/").then(r => r.json())
        ]).then(([empData, attData]) => {
            setEmployees(empData.data || (Array.isArray(empData) ? empData : []));
            setAttendance(attData.data || (Array.isArray(attData) ? attData : []));
        }).catch(err => console.error("Failed to fetch analytics data", err));
    }, []);

    // 1. Workforce Summary Computations
    const totalEmployees = employees.length;
    const activeEmployees = employees.filter((e: any) => e.status && e.status.toLowerCase() === 'active').length;
    const inactiveEmployees = totalEmployees - activeEmployees;

    const currentMonth = new Date().getMonth();
    const currentYear = new Date().getFullYear();

    const newHires = employees.filter((e: any) => {
        const dateValue = e.joiningDate || e.joining_date;
        if (!dateValue) return false;
        const jDate = new Date(dateValue);
        return jDate.getMonth() === currentMonth && jDate.getFullYear() === currentYear;
    }).length;

    const exits = inactiveEmployees;
    const attritionRate = totalEmployees > 0 ? ((exits / totalEmployees) * 100).toFixed(1) : "0.0";

    const presentCount = attendance.filter((a: any) => a.status && a.status.toLowerCase() === 'present').length;
    const totalValidRecords = attendance.filter((a: any) => a.status && a.status.toLowerCase() !== 'weekend').length || 1;
    let avgAttendance = ((presentCount / totalValidRecords) * 100).toFixed(1);
    if (attendance.length === 0) avgAttendance = "0.0";

    const absenteeism = (100 - parseFloat(avgAttendance)).toFixed(1);

    // KPI Card navigation targets
    const kpiCards = [
        {
            label: "Total Employees",
            value: totalEmployees,
            color: "primary",
            glowClass: "bg-primary/5 group-hover:bg-primary/15",
            borderHover: "hover:border-primary/40",
            valueClass: "text-[var(--text-primary)]",
            icon: <Users className="w-6 h-6 text-primary" />,
            path: "/employees/profiles",
        },
        {
            label: "Active Employees",
            value: activeEmployees,
            color: "emerald",
            glowClass: "bg-emerald-500/5 group-hover:bg-emerald-500/15",
            borderHover: "hover:border-emerald-500/40",
            valueClass: "text-emerald-400",
            icon: <TrendingUp className="w-6 h-6 text-emerald-400" />,
            path: "/employees/profiles?status=Active",
        },
        {
            label: "New Hires (Month)",
            value: newHires,
            color: "cyan",
            glowClass: "bg-cyan-500/5 group-hover:bg-cyan-500/15",
            borderHover: "hover:border-cyan-500/40",
            valueClass: "text-cyan-400",
            icon: <UserPlus className="w-6 h-6 text-cyan-400" />,
            path: "/employees/profiles?filter=new_hires",
        },
        {
            label: "Exits (Month)",
            value: exits,
            color: "rose",
            glowClass: "bg-rose-500/5 group-hover:bg-rose-500/15",
            borderHover: "hover:border-rose-500/40",
            valueClass: "text-rose-400",
            icon: <UserMinus className="w-6 h-6 text-rose-400" />,
            path: "/employees/profiles?status=Inactive",
        },
    ];

    return (
        <Layout>
            <div className="mb-10">
                <h1 className="text-4xl font-black font-display text-[#1F2937] tracking-tight uppercase">HR Reporting Analytics</h1>
                <p className="text-[#6B7280] mt-2 text-sm font-bold tracking-[0.3em] uppercase opacity-70">Enterprise workforce insights and performance trends</p>
            </div>

            {/* 1. WORKFORCE SUMMARY (4 TOP KPI CARDS) — Clickable */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-6 mb-10">
                {kpiCards.map((card) => (
                    <Card
                        key={card.label}
                        onClick={() => setLocation(card.path)}
                        className={`bg-white cursor-pointer group border-[#E5E7EB] ${card.borderHover} transition-all duration-300 rounded-[2rem] overflow-hidden relative shadow-sm hover:shadow-lg hover:-translate-y-1 active:scale-[0.97]`}
                    >
                        <div className={`absolute top-0 right-0 w-32 h-32 ${card.glowClass} rounded-full blur-3xl -z-0 pointer-events-none transition-colors duration-300`} />
                        <CardContent className="p-8 text-center flex flex-col items-center justify-center h-full relative z-10 gap-3">
                            <div className="mb-1">{card.icon}</div>
                            <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.3em] opacity-70">{card.label}</p>
                            <h3 className={`text-4xl font-black font-display tracking-tighter ${card.valueClass}`}>
                                {card.value}
                            </h3>
                            <span className="text-[9px] font-bold text-[#6B7280]/40 uppercase tracking-widest mt-1 group-hover:text-[#1F2937] transition-colors">
                                Click to view →
                            </span>
                        </CardContent>
                    </Card>
                ))}
            </div>

            {/* 2. ATTENDANCE INSIGHTS + WORKFORCE ANALYTICS (Moved Up for better visibility) */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-10 mb-10">
                {/* Attendance Insights */}
                <Card className="bg-white border-[#E5E7EB] shadow-sm rounded-[2.5rem] overflow-hidden">
                    <CardHeader className="p-10 border-b border-[#E5E7EB] bg-[#F8F6F1]">
                        <CardTitle className="text-2xl font-black text-[#1F2937] font-display uppercase tracking-widest">Attendance Insights</CardTitle>
                    </CardHeader>
                    <CardContent className="p-10">
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
                            {/* Monthly Attendance */}
                            <div className="flex flex-col items-center justify-center p-6 bg-[#3B82F6]/10 rounded-3xl border border-[#3B82F6]/25 shadow-lg shadow-[#3B82F6]/5">
                                <p className="text-[10px] font-black text-[#3B82F6]/80 uppercase tracking-widest mb-3">Attendance</p>
                                <h3 className="text-3xl font-black text-[#3B82F6] font-display tracking-tighter mb-2">{avgAttendance}%</h3>
                                <p className="text-[9px] font-bold text-[#3B82F6]/60 uppercase tracking-wider">Target: 95%</p>
                                <div className="w-full mt-4 h-1.5 rounded-full bg-[var(--bg-main)]/10 overflow-hidden">
                                    <div
                                        className="h-full rounded-full bg-gradient-to-r from-[#3B82F6] to-[#2563EB] transition-all duration-700"
                                        style={{ width: `${Math.min(parseFloat(avgAttendance), 100)}%` }}
                                    />
                                </div>
                            </div>
                            {/* Absenteeism Rate */}
                            <div className="flex flex-col items-center justify-center p-6 bg-[#EF4444]/10 rounded-3xl border border-[#EF4444]/25 shadow-lg shadow-[#EF4444]/5">
                                <p className="text-[10px] font-black text-[#EF4444]/80 uppercase tracking-widest mb-3">Absenteeism</p>
                                <h3 className="text-3xl font-black text-[#EF4444] font-display tracking-tighter mb-2">{absenteeism}%</h3>
                                <p className="text-[9px] font-bold text-[#EF4444]/60 uppercase tracking-wider">Target: &lt; 5%</p>
                                <div className="w-full mt-4 h-1.5 rounded-full bg-[var(--bg-main)]/10 overflow-hidden">
                                    <div
                                        className="h-full rounded-full bg-gradient-to-r from-[#EF4444] to-[#B91C1C] transition-all duration-700"
                                        style={{ width: `${Math.min(parseFloat(absenteeism), 100)}%` }}
                                    />
                                </div>
                            </div>
                        </div>
                    </CardContent>
                </Card>

                {/* Workforce Analytics */}
                <Card className="bg-white border-[#E5E7EB] shadow-sm rounded-[2.5rem] overflow-hidden">
                    <CardHeader className="p-10 border-b border-[#E5E7EB] bg-[#F8F6F1]">
                        <CardTitle className="text-2xl font-black text-[#1F2937] font-display uppercase tracking-widest">Workforce Analytics</CardTitle>
                    </CardHeader>
                    <CardContent className="p-10">
                        <div className="space-y-6">
                            {/* Attrition Rate */}
                            <div className="p-6 bg-[#22C55E]/10 rounded-3xl border border-[#22C55E]/25 hover:border-[#22C55E]/40 transition-all duration-300">
                                <div className="flex justify-between items-center">
                                    <div>
                                        <p className="text-[10px] font-black text-[#22C55E]/80 uppercase tracking-[0.3em] mb-2">Attrition Rate</p>
                                        <h3 className="text-3xl font-black text-[#22C55E] font-display tracking-tighter">{attritionRate}%</h3>
                                    </div>
                                    <div className="p-4 bg-[#22C55E]/20 rounded-2xl">
                                        <svg className="w-8 h-8 text-[#22C55E]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
                                        </svg>
                                    </div>
                                </div>
                                <div className="mt-4 h-1.5 rounded-full bg-[#F8F6F1] overflow-hidden">
                                    <div
                                        className="h-full rounded-full bg-gradient-to-r from-[#22C55E] to-[#16A34A] transition-all duration-700"
                                        style={{ width: `${Math.min(parseFloat(attritionRate), 100)}%` }}
                                    />
                                </div>
                            </div>
                            {/* Current Strength */}
                            <div className="p-6 bg-[#3B82F6]/10 rounded-3xl border border-[#3B82F6]/25 hover:border-[#3B82F6]/40 transition-all duration-300">
                                <div className="flex justify-between items-center">
                                    <div>
                                        <p className="text-[10px] font-black text-[#3B82F6]/80 uppercase tracking-[0.3em] mb-2">Current Strength</p>
                                        <h3 className="text-3xl font-black text-[#3B82F6] font-display tracking-tighter">{activeEmployees}</h3>
                                    </div>
                                    <div className="p-4 bg-[#3B82F6]/20 rounded-2xl">
                                        <Users className="w-8 h-8 text-[#3B82F6]" />
                                    </div>
                                </div>
                                <div className="mt-4 h-1.5 rounded-full bg-[#F8F6F1] overflow-hidden">
                                    <div
                                        className="h-full rounded-full bg-gradient-to-r from-[#3B82F6] to-[#2563EB] transition-all duration-700"
                                        style={{ width: totalEmployees > 0 ? `${Math.round((activeEmployees / totalEmployees) * 100)}%` : '0%' }}
                                    />
                                </div>
                            </div>
                        </div>
                    </CardContent>
                </Card>
            </div>

            {/* 3. EMPLOYEE GROWTH REPORT (Moved down) */}
            <div className="mb-10">
                <Card className="bg-white border-[#E5E7EB] shadow-sm rounded-[2.5rem] overflow-hidden">
                    <CardHeader className="p-10 border-b border-[#E5E7EB] bg-[#F8F6F1]">
                        <CardTitle className="text-2xl font-black text-[#1F2937] font-display uppercase tracking-widest">Employee Growth Trend (Last 12 Months)</CardTitle>
                    </CardHeader>
                    <CardContent className="p-12">
                        <div className="h-[350px] w-full">
                            <ResponsiveContainer width="100%" height="100%">
                                <LineChart data={generateGrowthTrend(employees)} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(0,0,0,0.05)" />
                                    <XAxis dataKey="month" axisLine={false} tickLine={false} tick={{ fontSize: 12, fill: '#6B7280', fontWeight: '700' }} dy={10} />
                                    <YAxis axisLine={false} tickLine={false} tick={{ fontSize: 12, fill: '#6B7280', fontWeight: '700' }} />
                                    <Tooltip
                                        cursor={{ stroke: '#2563EB', strokeWidth: 1, strokeDasharray: '4 4' }}
                                        contentStyle={{ backgroundColor: 'white', border: '1px solid #E5E7EB', borderRadius: '16px', padding: '16px', boxShadow: '0 10px 30px rgba(0,0,0,0.05)' }}
                                        labelStyle={{ color: '#1F2937', fontWeight: '700', fontSize: '12px' }}
                                        itemStyle={{ fontSize: '12px', fontWeight: '700' }}
                                    />
                                    <Legend wrapperStyle={{ paddingTop: '20px', fontSize: '11px', fontWeight: '700', letterSpacing: '1px', color: '#6B7280' }} iconType="circle" />
                                    <Line type="monotone" dataKey="total" name="Workforce Strength" stroke="#3B82F6" strokeWidth={3} dot={{ r: 5, fill: '#3B82F6', strokeWidth: 0 }} activeDot={{ r: 7 }} />
                                    <Line type="monotone" dataKey="hires" name="Hiring Velocity" stroke="#22C55E" strokeWidth={2} dot={{ r: 4, fill: '#22C55E', strokeWidth: 0 }} />
                                    <Line type="monotone" dataKey="exits" name="Exit Velocity" stroke="#EF4444" strokeWidth={2} dot={{ r: 4, fill: '#EF4444', strokeWidth: 0 }} />
                                </LineChart>
                            </ResponsiveContainer>
                        </div>
                    </CardContent>
                </Card>
            </div>
        </Layout>
    );
}
