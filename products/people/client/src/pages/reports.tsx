import { useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import {
    Users, UserCheck, UserMinus, Clock, UserPlus, FileText,
    Download, Calendar, BarChart3, PieChart as PieChartIcon,
    TrendingUp, FileSpreadsheet, Star, ShieldCheck, IndianRupee,
    AlertTriangle, Laptop, BookOpen, Activity, ArrowUpRight
} from "lucide-react";
import {
    ResponsiveContainer, LineChart, Line, BarChart, Bar,
    XAxis, YAxis, CartesianGrid, Tooltip, PieChart, Pie, Cell
} from "recharts";
import { useToast } from "@/hooks/use-toast";

// Data
const weeklyAttendance = [
    { day: "Mon", percent: 95 }, { day: "Tue", percent: 92 },
    { day: "Wed", percent: 98 }, { day: "Thu", percent: 94 },
    { day: "Fri", percent: 89 }, { day: "Sat", percent: 45 }, { day: "Sun", percent: 0 },
];
const departmentSalary = [
    { dept: "Development", salary: 420000 }, { dept: "Design", salary: 110000 },
    { dept: "Marketing", salary: 140000 }, { dept: "HR", salary: 80000 },
];
const leaveData = [
    { name: "Casual Leave", value: 40 }, { name: "Sick Leave", value: 30 },
    { name: "Earned Leave", value: 20 }, { name: "Emergency Leave", value: 10 },
];
const leaveColors = ["#2456E5", "#10B981", "#F59E0B", "#EF4444"];
const topEmployees = [
    { name: "Rahul", department: "Development", attendance: "98%", tasks: 32, rating: 5 },
    { name: "Priya", department: "Design", attendance: "96%", tasks: 29, rating: 4 },
    { name: "Arun", department: "Marketing", attendance: "95%", tasks: 27, rating: 4 },
];
const smartAlerts = [
    { message: "3 employees frequently late this month", type: "warning", color: "text-amber-500" },
    { message: "Attendance dropped by 5% compared to last week", type: "danger", color: "text-red-500" },
    { message: "Payroll expenses increased by ₹45,000 this month", type: "warning", color: "text-amber-500" },
    { message: "2 employees nearing leave limit", type: "info", color: "text-blue-500" }
];
const monthlySummary = [
    { text: "Employee strength increased by 3", icon: Users, color: "text-[#2456E5] bg-[#2456E5]/10" },
    { text: "Attendance improved by 4%", icon: TrendingUp, color: "text-[#22C55E] bg-[#22C55E]/10" },
    { text: "Payroll expenses increased by ₹20,000", icon: IndianRupee, color: "text-[#F59E0B] bg-[#F59E0B]/10" },
    { text: "Leave requests decreased by 2", icon: Calendar, color: "text-[#A855F7] bg-[#A855F7]/10" },
];

export default function Reports() {
    const { toast } = useToast();
    const [month, setMonth] = useState("March 2026");
    const [department, setDepartment] = useState("all");

    const handleDownload = (reportName: string, format: string) => {
        toast({ title: "Downloading Report", description: `Exporting ${reportName} in ${format} format.` });
    };

    const tooltipStyle = {
        borderRadius: '12px',
        border: '1px solid #E2E8F0',
        background: '#FFFFFF',
        color: '#FFFFFF',
        boxShadow: '0 10px 15px -3px rgba(0, 0, 0, 0.05)',
    };

    return (
        <Layout>
            <div className="max-w-[1400px] mx-auto space-y-8 pb-16 animate-in fade-in duration-500">

                {/* Header */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-end gap-6 border-b border-[var(--bg-main)]/5 pb-6">
                    <div>
                        <h1 className="text-4xl font-black font-display text-[#1F2937] tracking-tight uppercase">HR Reports</h1>
                        <p className="text-[#6B7280] mt-2 text-xs font-bold uppercase tracking-[0.2em] max-w-2xl opacity-70">
                            Monitor workforce health, payroll trends, and workforce anomalies
                        </p>
                    </div>
                    <div className="flex gap-3">
                        <Button variant="outline" className="border-[#E5E7EB] text-[#1F2937] hover:bg-white rounded-xl font-black text-xs uppercase tracking-widest px-6 h-12">
                            <Download className="w-4 h-4 mr-2" /> Export
                        </Button>
                        <Button className="bg-[#2456E5] text-white hover:bg-[#2456E5] rounded-xl font-black text-xs uppercase tracking-widest px-8 h-12 shadow-lg shadow-[#4A7BF0]/20">
                            <FileText className="w-4 h-4 mr-2" /> Generate Report
                        </Button>
                    </div>
                </div>

                {/* Filter Bar */}
                <div className="flex flex-wrap items-center gap-3 bg-white p-4 rounded-2xl border border-[#E5E7EB] shadow-xl">
                    <Select value={month} onValueChange={setMonth}>
                        <SelectTrigger className="w-[180px] bg-white border-[#E5E7EB] text-[#1F2937] rounded-xl h-12">
                            <Calendar className="w-4 h-4 mr-2 text-[#2456E5]" />
                            <SelectValue placeholder="Select Month" />
                        </SelectTrigger>
                        <SelectContent className="bg-white border-[#E5E7EB] text-[#1F2937]">
                            <SelectItem value="March 2026">March 2026</SelectItem>
                            <SelectItem value="February 2026">February 2026</SelectItem>
                            <SelectItem value="January 2026">January 2026</SelectItem>
                        </SelectContent>
                    </Select>
                    <Select value={department} onValueChange={setDepartment}>
                        <SelectTrigger className="w-[200px] bg-white border-[#E5E7EB] text-[#1F2937] rounded-xl h-12">
                            <Users className="w-4 h-4 mr-2 text-[#2456E5]" />
                            <SelectValue placeholder="Department" />
                        </SelectTrigger>
                        <SelectContent className="bg-white border-[#E5E7EB] text-[#1F2937]">
                            <SelectItem value="all">All Departments</SelectItem>
                            <SelectItem value="dev">Development</SelectItem>
                            <SelectItem value="hr">HR</SelectItem>
                            <SelectItem value="design">Design</SelectItem>
                            <SelectItem value="marketing">Marketing</SelectItem>
                        </SelectContent>
                    </Select>
                    <div className="flex items-center gap-3 bg-white px-5 py-2.5 rounded-xl border border-[#E5E7EB] ml-auto">
                        <Clock className="w-4 h-4 text-[#2456E5]" />
                        <span className="text-xs font-black uppercase tracking-widest text-[#6B7280]">Date Range: <span className="text-[#1F2937]">01 - 31 MAR</span></span>
                    </div>
                </div>

                {/* KPI Cards */}
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-6 gap-4">
                    {[
                        { label: "Strength", value: "28", icon: Users, color: "text-[#2456E5]", bg: "bg-[#2456E5]/10", border: "border-[#2456E5]/20" },
                        { label: "Present", value: "24", icon: UserCheck, color: "text-[#22C55E]", bg: "bg-[#22C55E]/10", border: "border-[#22C55E]/20" },
                        { label: "On Leave", value: "3", icon: UserMinus, color: "text-[#EF4444]", bg: "bg-[#EF4444]/10", border: "border-[#EF4444]/20" },
                        { label: "Approvals", value: "2", icon: ShieldCheck, color: "text-[#F59E0B]", bg: "bg-[#F59E0B]/10", border: "border-[#F59E0B]/20" },
                        { label: "Payroll", value: "₹8.7L", icon: IndianRupee, color: "text-[#FCD34D]", bg: "bg-[#FCD34D]/10", border: "border-[#FCD34D]/20" },
                        { label: "New Hires", value: "4", icon: UserPlus, color: "text-[#A855F7]", bg: "bg-[#A855F7]/10", border: "border-[#A855F7]/20" },
                    ].map((kpi: any, idx) => (
                        <Card key={idx} className="bg-white border-[#E5E7EB] rounded-2xl shadow-xl hover:border-[#2456E5]/50 transition-all duration-300 overflow-hidden group">
                            <CardContent className="p-6 flex flex-col justify-center h-full relative">
                                <div className="absolute top-0 right-0 w-16 h-16 bg-[var(--bg-main)]/5 rounded-bl-full pointer-events-none group-hover:bg-[var(--bg-main)]/10 transition-colors" />
                                <div className="flex items-center gap-3 mb-3">
                                    <div className={`p-2 rounded-xl border ${kpi.bg} ${kpi.border} ${kpi.color}`}><kpi.icon className="h-4 w-4" /></div>
                                    <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.2em]">{kpi.label}</p>
                                </div>
                                <p className="text-3xl font-black text-[#1F2937] tracking-tight">{kpi.value}</p>
                            </CardContent>
                        </Card>
                    ))}
                </div>

                <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
                    {/* Workforce Activity */}
                    <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm flex flex-col overflow-hidden">
                        <CardHeader className="border-b border-[#E5E7EB] pb-6 p-8 bg-transparent">
                            <CardTitle className="text-xl font-black text-[#1F2937] flex items-center gap-3 uppercase tracking-wider font-display">
                                <Activity className="h-6 w-6 text-[#2456E5]" /> Activity Insights
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-8 flex-1 flex flex-col">
                            <div className="h-[250px] w-full mb-8">
                                <ResponsiveContainer width="100%" height="100%">
                                    <LineChart data={weeklyAttendance} margin={{ top: 5, right: 20, bottom: 5, left: -20 }}>
                                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" opacity={0.3} />
                                        <XAxis dataKey="day" axisLine={false} tickLine={false} tick={{ fill: '#6B7280', fontSize: 11, fontWeight: 700 }} dy={10} />
                                        <YAxis axisLine={false} tickLine={false} tick={{ fill: '#6B7280', fontSize: 11, fontWeight: 700 }} tickFormatter={(val) => `${val}%`} />
                                        <Tooltip contentStyle={tooltipStyle} formatter={(value: any) => [`${value}%`, "Attendance"]} />
                                        <Line type="monotone" dataKey="percent" stroke="#4A7BF0" strokeWidth={4} dot={{ r: 6, strokeWidth: 3, fill: '#FFFFFF', stroke: '#4A7BF0' }} activeDot={{ r: 8, strokeWidth: 0, fill: '#4A7BF0' }} />
                                    </LineChart>
                                </ResponsiveContainer>
                            </div>
                            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                                {[
                                    { label: "Avg Hours", value: "8.2h", color: "text-[#1F2937]" },
                                    { label: "Late Logins", value: "3", color: "text-[#F59E0B]" },
                                    { label: "Early Out", value: "1", color: "text-[#EF4444]" },
                                    { label: "Remote", value: "2", color: "text-[#22C55E]" },
                                ].map((stat, i) => (
                                    <div key={i} className="bg-white p-4 rounded-2xl border border-[#E5E7EB] text-center shadow-inner">
                                        <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest mb-1.5">{stat.label}</p>
                                        <p className={`text-xl font-black ${stat.color}`}>{stat.value}</p>
                                    </div>
                                ))}
                            </div>
                        </CardContent>
                    </Card>

                    {/* Payroll Insights */}
                    <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm flex flex-col overflow-hidden">
                        <CardHeader className="border-b border-[#E5E7EB] pb-6 p-8 bg-transparent">
                            <CardTitle className="text-xl font-black text-[#1F2937] flex items-center gap-3 uppercase tracking-wider font-display">
                                <BarChart3 className="h-6 w-6 text-[#F59E0B]" /> Payroll Insights
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-8 flex-1 flex flex-col">
                            <div className="h-[250px] w-full mb-8">
                                <ResponsiveContainer width="100%" height="100%">
                                    <BarChart data={departmentSalary} margin={{ top: 5, right: 20, bottom: 5, left: 10 }}>
                                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" opacity={0.3} />
                                        <XAxis dataKey="dept" axisLine={false} tickLine={false} tick={{ fill: '#6B7280', fontSize: 11, fontWeight: 700 }} dy={10} />
                                        <YAxis axisLine={false} tickLine={false} tick={{ fill: '#6B7280', fontSize: 11, fontWeight: 700 }} tickFormatter={(val) => `₹${val / 1000}k`} />
                                        <Tooltip cursor={{ fill: '#F8F6F1', opacity: 0.5 }} contentStyle={tooltipStyle} formatter={(value: any) => [`₹ ${value.toLocaleString()}`, "Cost"]} />
                                        <Bar dataKey="salary" fill="#F59E0B" radius={[8, 8, 0, 0]} maxBarSize={40} />
                                    </BarChart>
                                </ResponsiveContainer>
                            </div>
                            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                                {[
                                    { label: "High Salary", value: "₹65k", color: "text-[#1F2937]" },
                                    { label: "Average", value: "₹31k", color: "text-[#6B7280]" },
                                    { label: "Deductions", value: "₹1.1L", color: "#EF4444" },
                                    { label: "Net Cost", value: "₹7.6L", color: "#22C55E" },
                                ].map((stat, i) => (
                                    <div key={i} className="bg-white p-4 rounded-2xl border border-[#E5E7EB] shadow-inner">
                                        <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest mb-1.5">{stat.label}</p>
                                        <p className="text-sm font-black text-[#1F2937]">{stat.value}</p>
                                    </div>
                                ))}
                            </div>
                        </CardContent>
                    </Card>
                </div>

                <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
                    {/* Leave Analysis */}
                    <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm flex flex-col overflow-hidden">
                        <CardHeader className="border-b border-[#E5E7EB] pb-6 p-8 bg-transparent">
                            <CardTitle className="text-xl font-black text-[#1F2937] flex items-center gap-3 uppercase tracking-wider font-display">
                                <PieChartIcon className="h-6 w-6 text-[#A855F7]" /> Leave Analysis
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-8 flex-1 flex flex-col">
                            <div className="flex flex-col sm:flex-row items-center gap-12 h-[250px] mb-8 justify-center">
                                <div className="h-[220px] w-[220px]">
                                    <ResponsiveContainer width="100%" height="100%">
                                        <PieChart>
                                            <Pie data={leaveData} cx="50%" cy="50%" innerRadius={60} outerRadius={90} paddingAngle={8} dataKey="value" stroke="none">
                                                {leaveColors.map((color, index) => <Cell key={`cell-${index}`} fill={color} />)}
                                            </Pie>
                                            <Tooltip contentStyle={tooltipStyle} formatter={(value: any) => [`${value}%`, undefined]} />
                                        </PieChart>
                                    </ResponsiveContainer>
                                </div>
                                <div className="space-y-4">
                                    {leaveData.map((leave, i) => (
                                        <div key={i} className="flex items-center gap-4">
                                            <div className="w-4 h-4 rounded-lg shadow-lg shadow-[var(--bg-main)]/5" style={{ backgroundColor: leaveColors[i] }}></div>
                                            <span className="text-xs font-black uppercase tracking-widest text-[#6B7280]">{leave.name}</span>
                                            <span className="text-sm font-black text-[#1F2937] ml-auto">{leave.value}%</span>
                                        </div>
                                    ))}
                                </div>
                            </div>
                            <div className="grid grid-cols-5 gap-3 mt-auto">
                                {[
                                    { label: "Total", value: "14", color: "text-[#1F2937]" },
                                    { label: "OK", value: "10", color: "text-[#22C55E]" },
                                    { label: "Wait", value: "3", color: "text-[#F59E0B]" },
                                    { label: "No", value: "1", color: "text-[#EF4444]" },
                                    { label: "Avg", value: "1.5", color: "text-[#2456E5]" },
                                ].map((s, i) => (
                                    <div key={i} className="bg-white p-3 rounded-2xl border border-[#E5E7EB] text-center shadow-inner">
                                        <p className="text-[10px] uppercase tracking-widest font-black text-[#6B7280] mb-1.5 opacity-70">{s.label}</p>
                                        <p className={`text-sm font-black ${s.color}`}>{s.value}</p>
                                    </div>
                                ))}
                            </div>
                        </CardContent>
                    </Card>

                    {/* Top Employee Performance */}
                    <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm overflow-hidden">
                        <CardHeader className="border-b border-[#E5E7EB] p-8 bg-transparent">
                            <CardTitle className="text-xl font-black text-[#1F2937] flex items-center gap-3 uppercase tracking-wider font-display">
                                <Star className="h-6 w-6 text-[#22C55E]" /> Performance
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-0">
                            <Table>
                                <TableHeader className="bg-white/50">
                                    <TableRow className="border-b border-[#E5E7EB]">
                                        <TableHead className="text-[#6B7280] font-black py-4 px-8 text-[10px] uppercase tracking-widest">Employee</TableHead>
                                        <TableHead className="text-[#6B7280] font-black py-4 text-center text-[10px] uppercase tracking-widest">Attendance</TableHead>
                                        <TableHead className="text-[#6B7280] font-black py-4 text-xs uppercase tracking-widest">Rating</TableHead>
                                    </TableRow>
                                </TableHeader>
                                <TableBody>
                                    {topEmployees.map((emp, idx) => (
                                        <TableRow key={idx} className="border-b border-[#E5E7EB] hover:bg-white/30 transition-colors">
                                            <TableCell className="font-bold text-[#1F2937] py-6 px-8">
                                                <div className="flex items-center gap-3">
                                                    <div className="w-10 h-10 rounded-xl bg-white border border-[#E5E7EB] flex items-center justify-center text-xs font-black text-[#2456E5]">{emp.name.charAt(0)}</div>
                                                    <div>
                                                        <p className="text-sm">{emp.name}</p>
                                                        <p className="text-[10px] text-[#6B7280] uppercase tracking-widest font-bold opacity-70">{emp.department}</p>
                                                    </div>
                                                </div>
                                            </TableCell>
                                            <TableCell className="text-center text-[#22C55E] font-black text-sm">{emp.attendance}</TableCell>
                                            <TableCell>
                                                <div className="flex gap-1">
                                                    {[...Array(5)].map((_, i) => (
                                                        <Star key={i} className={`h-3 w-3 ${i < emp.rating ? "text-[#FCD34D] fill-[#FCD34D]" : "text-[#334155]"}`} />
                                                    ))}
                                                </div>
                                            </TableCell>
                                        </TableRow>
                                    ))}
                                </TableBody>
                            </Table>
                        </CardContent>
                    </Card>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* Smart HR Alerts */}
                    <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm overflow-hidden">
                        <CardHeader className="border-b border-[#E5E7EB] p-8 bg-transparent">
                            <CardTitle className="text-xl font-black text-[#1F2937] flex items-center gap-3 uppercase tracking-wider font-display">
                                <AlertTriangle className="h-6 w-6 text-[#F59E0B]" /> Smart Alerts
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-8 space-y-4">
                            {smartAlerts.map((alert, idx) => (
                                <div key={idx} className="flex items-start gap-4 p-5 rounded-2xl bg-white border border-[#E5E7EB] hover:border-[#F59E0B]/30 transition-all group">
                                    <div className={`p-2.5 rounded-xl border ${alert.color.includes('amber') ? 'bg-[#F59E0B]/10 border-[#F59E0B]/20' : 'bg-[#EF4444]/10 border-[#EF4444]/20'} shrink-0`}>
                                        <AlertTriangle className={`h-5 w-5 ${alert.color}`} />
                                    </div>
                                    <div>
                                        <p className="text-sm font-bold text-[#1F2937]">{alert.message}</p>
                                        <p className="text-[10px] text-[#6B7280] mt-2 flex items-center gap-1 cursor-pointer hover:text-[#2456E5] transition-colors font-black uppercase tracking-widest">
                                            Investigate <ArrowUpRight className="h-3 w-3" />
                                        </p>
                                    </div>
                                </div>
                            ))}
                        </CardContent>
                    </Card>

                    {/* Monthly Summary */}
                    <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm overflow-hidden">
                        <CardHeader className="border-b border-[#E5E7EB] p-8 bg-transparent">
                            <CardTitle className="text-xl font-black text-[#1F2937] flex items-center gap-3 uppercase tracking-wider font-display">
                                <BookOpen className="h-6 w-6 text-[#2456E5]" /> March Overview
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-8 space-y-4">
                            {monthlySummary.map((item, idx) => (
                                <div key={idx} className="flex items-center gap-4 p-5 rounded-2xl bg-white border border-[#E5E7EB]">
                                    <div className={`p-3 rounded-xl ${item.color.split(' ').filter(c => c.includes('text') || c.includes('bg')).join(' ')} border border-[var(--bg-main)]/5`}>
                                        <item.icon className="h-5 w-5" />
                                    </div>
                                    <p className="text-sm font-bold text-[#1F2937]">{item.text}</p>
                                </div>
                            ))}
                            <div className="pt-4">
                                <Button variant="outline" className="w-full border-[#E5E7EB] text-[#2456E5] hover:bg-[#2456E5]/5 rounded-2xl font-black text-xs uppercase tracking-widest h-14">
                                    View Full Summary
                                </Button>
                            </div>
                        </CardContent>
                    </Card>
                </div>

                {/* Report Download Center */}
                <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm overflow-hidden">
                    <CardHeader className="border-b border-[#E5E7EB] p-8 bg-transparent">
                        <CardTitle className="text-xl font-black text-[#1F2937] flex items-center gap-3 uppercase tracking-wider font-display">
                            <Download className="h-6 w-6 text-[#2456E5]" /> Download Reports
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="p-8">
                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
                            {[
                                { title: "Attendance", icon: Clock, color: "text-[#2456E5]", bg: "bg-[#2456E5]/10", border: "border-[#2456E5]/20" },
                                { title: "Payroll", icon: FileText, color: "text-[#22C55E]", bg: "bg-[#22C55E]/10", border: "border-[#22C55E]/20" },
                                { title: "Leave", icon: Calendar, color: "text-[#F59E0B]", bg: "bg-[#F59E0B]/10", border: "border-[#F59E0B]/20" },
                                { title: "Performance", icon: Star, color: "text-[#A855F7]", bg: "bg-[#A855F7]/10", border: "border-[#A855F7]/20" },
                            ].map((report, idx) => (
                                <div key={idx} className="bg-white p-8 rounded-3xl border border-[#E5E7EB] hover:border-[#2456E5]/20 hover:shadow-sm transition-all flex flex-col items-center text-center group">
                                    <div className={`p-5 rounded-2xl ${report.bg} ${report.border} border mb-6 group-hover:scale-110 transition-transform`}>
                                        <report.icon className={`h-8 w-8 ${report.color}`} />
                                    </div>
                                    <h3 className="text-xs font-black uppercase tracking-widest text-[#1F2937] mb-8">{report.title} Report</h3>
                                    <div className="flex gap-2 w-full mt-auto">
                                        <Button onClick={() => handleDownload(report.title, 'Excel')} variant="outline" size="sm"
                                            className="w-full border-[#E5E7EB] text-[#6B7280] hover:bg-white text-[10px] uppercase tracking-widest font-black rounded-xl h-10 shadow-sm">
                                            EXCEL
                                        </Button>
                                        <Button onClick={() => handleDownload(report.title, 'PDF')} variant="outline" size="sm"
                                            className="w-full border-[#E5E7EB] text-[#6B7280] hover:bg-white text-[10px] uppercase tracking-widest font-black rounded-xl h-10 shadow-sm">
                                            PDF
                                        </Button>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </CardContent>
                </Card>

            </div>
        </Layout>
    );
}
