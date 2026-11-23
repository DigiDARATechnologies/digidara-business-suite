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
    AlertTriangle, Activity, ArrowUpRight
} from "lucide-react";
import {
    ResponsiveContainer, LineChart, Line, BarChart, Bar,
    XAxis, YAxis, CartesianGrid, Tooltip, PieChart, Pie, Cell
} from "recharts";
import { useToast } from "@/hooks/use-toast";

const weeklyAttendance = [
    { day: "Mon", percent: 95 }, { day: "Tue", percent: 92 },
    { day: "Wed", percent: 98 }, { day: "Thu", percent: 94 },
    { day: "Fri", percent: 89 }, { day: "Sat", percent: 45 }, { day: "Sun", percent: 0 },
];
const departmentSalary = [
    { dept: "Engineering", salary: 420000 }, { dept: "Design", salary: 110000 },
    { dept: "Marketing", salary: 140000 }, { dept: "Operations", salary: 80000 },
];
const leaveData = [
    { name: "Casual", value: 40 }, { name: "Sick", value: 30 },
    { name: "Earned", value: 20 }, { name: "Emergency", value: 10 },
];
const leaveColors = ["#2563EB", "#10B981", "#F59E0B", "#EF4444"];
const topEmployees = [
    { name: "Rahul Sharma", department: "Engineering", attendance: "98%", tasks: 32, rating: 5 },
    { name: "Priya Nair", department: "Design", attendance: "96%", tasks: 29, rating: 4 },
    { name: "Arun Verma", department: "Marketing", attendance: "95%", tasks: 27, rating: 4 },
];
const smartAlerts = [
    { message: "3 employees frequently late this month", type: "warning", color: "text-amber-600 bg-amber-50 border-amber-200" },
    { message: "Attendance dropped by 5% compared to last week", type: "danger", color: "text-rose-600 bg-rose-50 border-rose-200" },
    { message: "Payroll expenses increased by ₹45,000 this month", type: "warning", color: "text-amber-600 bg-amber-50 border-amber-200" },
    { message: "2 employees nearing leave limit", type: "info", color: "text-blue-600 bg-blue-50 border-blue-200" }
];
const monthlySummary = [
    { text: "Employee strength increased by 3", icon: Users, color: "text-blue-600 bg-blue-50 border-blue-100" },
    { text: "Attendance improved by 4%", icon: TrendingUp, color: "text-emerald-600 bg-emerald-50 border-emerald-100" },
    { text: "Payroll expenses increased by ₹20,000", icon: IndianRupee, color: "text-amber-600 bg-amber-50 border-amber-100" },
    { text: "Leave requests decreased by 2", icon: Calendar, color: "text-purple-600 bg-purple-50 border-purple-100" },
];

export default function Reports() {
    const { toast } = useToast();
    const [month, setMonth] = useState("March 2026");
    const [department, setDepartment] = useState("all");

    const handleDownload = (reportName: string, format: string) => {
        toast({ title: "Downloading Report", description: `Exporting ${reportName} in ${format} format.` });
    };

    const tooltipStyle = {
        borderRadius: '8px',
        border: '1px solid #E2E8F0',
        background: '#0F172A',
        color: '#FFFFFF',
        fontSize: '12px',
        padding: '8px 12px',
        boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)',
    };

    return (
        <Layout>
            <div className="space-y-6 pb-12">
                {/* Header */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div>
                        <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Analytics & Reports</h1>
                        <p className="text-slate-500 mt-1 text-xs font-medium">Workforce health, payroll distribution, and operational metrics</p>
                    </div>
                    <div className="flex items-center gap-2">
                        <Button variant="outline" size="sm" className="border-slate-200 text-slate-700 hover:bg-slate-50 text-xs font-medium h-9 rounded-lg">
                            <Download className="w-3.5 h-3.5 mr-1.5" /> Export All
                        </Button>
                        <Button size="sm" className="bg-blue-600 text-white hover:bg-blue-700 text-xs font-medium h-9 rounded-lg shadow-xs">
                            <FileText className="w-3.5 h-3.5 mr-1.5" /> Generate Report
                        </Button>
                    </div>
                </div>

                {/* Filter Bar */}
                <div className="flex flex-wrap items-center gap-3 bg-white p-3.5 rounded-xl border border-slate-200/90 shadow-xs">
                    <Select value={month} onValueChange={setMonth}>
                        <SelectTrigger className="w-[160px] bg-white border-slate-200 text-xs text-slate-900 rounded-lg h-9">
                            <Calendar className="w-3.5 h-3.5 mr-2 text-slate-400" />
                            <SelectValue placeholder="Select Month" />
                        </SelectTrigger>
                        <SelectContent className="bg-white border-slate-200 text-xs">
                            <SelectItem value="March 2026">March 2026</SelectItem>
                            <SelectItem value="February 2026">February 2026</SelectItem>
                            <SelectItem value="January 2026">January 2026</SelectItem>
                        </SelectContent>
                    </Select>
                    <Select value={department} onValueChange={setDepartment}>
                        <SelectTrigger className="w-[180px] bg-white border-slate-200 text-xs text-slate-900 rounded-lg h-9">
                            <Users className="w-3.5 h-3.5 mr-2 text-slate-400" />
                            <SelectValue placeholder="Department" />
                        </SelectTrigger>
                        <SelectContent className="bg-white border-slate-200 text-xs">
                            <SelectItem value="all">All Departments</SelectItem>
                            <SelectItem value="dev">Engineering</SelectItem>
                            <SelectItem value="hr">HR & Operations</SelectItem>
                            <SelectItem value="design">Design</SelectItem>
                            <SelectItem value="marketing">Marketing</SelectItem>
                        </SelectContent>
                    </Select>
                    <div className="flex items-center gap-2 bg-slate-50 px-3 py-1.5 rounded-lg border border-slate-200 sm:ml-auto">
                        <Clock className="w-3.5 h-3.5 text-slate-400" />
                        <span className="text-xs text-slate-600 font-medium">Reporting Range: <span className="font-semibold text-slate-900">01 - 31 Mar</span></span>
                    </div>
                </div>

                {/* KPI Cards */}
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3.5">
                    {[
                        { label: "Headcount", value: "28", icon: Users, color: "text-blue-600", bg: "bg-blue-50", border: "border-blue-100" },
                        { label: "Present Today", value: "24", icon: UserCheck, color: "text-emerald-600", bg: "bg-emerald-50", border: "border-emerald-100" },
                        { label: "On Leave", value: "3", icon: UserMinus, color: "text-rose-600", bg: "bg-rose-50", border: "border-rose-100" },
                        { label: "Pending Approvals", value: "2", icon: ShieldCheck, color: "text-amber-600", bg: "bg-amber-50", border: "border-amber-100" },
                        { label: "Total Payroll", value: "₹8.7L", icon: IndianRupee, color: "text-slate-800", bg: "bg-slate-100", border: "border-slate-200" },
                        { label: "New Hires", value: "4", icon: UserPlus, color: "text-purple-600", bg: "bg-purple-50", border: "border-purple-100" },
                    ].map((kpi, idx) => (
                        <Card key={idx} className="bg-white border-slate-200/90 rounded-xl shadow-xs">
                            <CardContent className="p-4 flex flex-col justify-between h-full">
                                <div className="flex items-center gap-2 mb-2">
                                    <div className={`p-1.5 rounded-lg border ${kpi.bg} ${kpi.border} ${kpi.color}`}>
                                        <kpi.icon className="h-3.5 w-3.5" />
                                    </div>
                                    <p className="text-xs font-medium text-slate-500 truncate">{kpi.label}</p>
                                </div>
                                <p className="text-2xl font-bold text-slate-900 font-display tabular-nums">{kpi.value}</p>
                            </CardContent>
                        </Card>
                    ))}
                </div>

                <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
                    {/* Workforce Activity */}
                    <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs overflow-hidden flex flex-col">
                        <CardHeader className="border-b border-slate-200/80 p-4 sm:p-5 flex flex-row items-center justify-between">
                            <CardTitle className="text-base font-bold text-slate-900 flex items-center gap-2">
                                <Activity className="h-4 w-4 text-blue-600" /> Weekly Attendance Trend
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-5 flex-1 flex flex-col">
                            <div className="h-[220px] w-full mb-4">
                                <ResponsiveContainer width="100%" height="100%">
                                    <LineChart data={weeklyAttendance} margin={{ top: 5, right: 10, bottom: 5, left: -25 }}>
                                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#F1F5F9" />
                                        <XAxis dataKey="day" axisLine={false} tickLine={false} tick={{ fill: '#94A3B8', fontSize: 11 }} />
                                        <YAxis axisLine={false} tickLine={false} tick={{ fill: '#94A3B8', fontSize: 11 }} tickFormatter={(val) => `${val}%`} />
                                        <Tooltip contentStyle={tooltipStyle} formatter={(value: any) => [`${value}%`, "Attendance"]} />
                                        <Line type="monotone" dataKey="percent" stroke="#2563EB" strokeWidth={2.5} dot={{ r: 4, strokeWidth: 2, fill: '#FFFFFF', stroke: '#2563EB' }} activeDot={{ r: 6 }} />
                                    </LineChart>
                                </ResponsiveContainer>
                            </div>
                            <div className="grid grid-cols-4 gap-2 pt-2 border-t border-slate-100">
                                {[
                                    { label: "Avg Hours", value: "8.2h" },
                                    { label: "Late Logins", value: "3" },
                                    { label: "Early Out", value: "1" },
                                    { label: "Remote", value: "2" },
                                ].map((stat, i) => (
                                    <div key={i} className="text-center p-2 rounded-lg bg-slate-50">
                                        <p className="text-[10px] text-slate-500 font-medium">{stat.label}</p>
                                        <p className="text-sm font-bold text-slate-900 mt-0.5">{stat.value}</p>
                                    </div>
                                ))}
                            </div>
                        </CardContent>
                    </Card>

                    {/* Payroll Insights */}
                    <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs overflow-hidden flex flex-col">
                        <CardHeader className="border-b border-slate-200/80 p-4 sm:p-5 flex flex-row items-center justify-between">
                            <CardTitle className="text-base font-bold text-slate-900 flex items-center gap-2">
                                <BarChart3 className="h-4 w-4 text-amber-500" /> Department Salary Breakdown
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-5 flex-1 flex flex-col">
                            <div className="h-[220px] w-full mb-4">
                                <ResponsiveContainer width="100%" height="100%">
                                    <BarChart data={departmentSalary} margin={{ top: 5, right: 10, bottom: 5, left: 0 }}>
                                        <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#F1F5F9" />
                                        <XAxis dataKey="dept" axisLine={false} tickLine={false} tick={{ fill: '#94A3B8', fontSize: 11 }} />
                                        <YAxis axisLine={false} tickLine={false} tick={{ fill: '#94A3B8', fontSize: 11 }} tickFormatter={(val) => `₹${val / 1000}k`} />
                                        <Tooltip cursor={{ fill: 'rgba(241, 245, 249, 0.6)' }} contentStyle={tooltipStyle} formatter={(value: any) => [`₹ ${value.toLocaleString()}`, "Cost"]} />
                                        <Bar dataKey="salary" fill="#3B82F6" radius={[4, 4, 0, 0]} maxBarSize={32} />
                                    </BarChart>
                                </ResponsiveContainer>
                            </div>
                            <div className="grid grid-cols-4 gap-2 pt-2 border-t border-slate-100">
                                {[
                                    { label: "Highest", value: "₹65k" },
                                    { label: "Average", value: "₹31k" },
                                    { label: "Deductions", value: "₹1.1L" },
                                    { label: "Net Cost", value: "₹7.6L" },
                                ].map((stat, i) => (
                                    <div key={i} className="text-center p-2 rounded-lg bg-slate-50">
                                        <p className="text-[10px] text-slate-500 font-medium">{stat.label}</p>
                                        <p className="text-sm font-bold text-slate-900 mt-0.5">{stat.value}</p>
                                    </div>
                                ))}
                            </div>
                        </CardContent>
                    </Card>
                </div>

                <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
                    {/* Leave Distribution */}
                    <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs overflow-hidden flex flex-col">
                        <CardHeader className="border-b border-slate-200/80 p-4 sm:p-5">
                            <CardTitle className="text-base font-bold text-slate-900 flex items-center gap-2">
                                <PieChartIcon className="h-4 w-4 text-purple-600" /> Leave Distribution
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-5 flex-1 flex flex-col">
                            <div className="flex flex-col sm:flex-row items-center gap-8 h-[200px] mb-4 justify-center">
                                <div className="h-[180px] w-[180px]">
                                    <ResponsiveContainer width="100%" height="100%">
                                        <PieChart>
                                            <Pie data={leaveData} cx="50%" cy="50%" innerRadius={50} outerRadius={75} paddingAngle={4} dataKey="value" stroke="none">
                                                {leaveColors.map((color, index) => <Cell key={`cell-${index}`} fill={color} />)}
                                            </Pie>
                                            <Tooltip contentStyle={tooltipStyle} formatter={(value: any) => [`${value}%`, undefined]} />
                                        </PieChart>
                                    </ResponsiveContainer>
                                </div>
                                <div className="space-y-2">
                                    {leaveData.map((leave, i) => (
                                        <div key={i} className="flex items-center gap-3 text-xs">
                                            <div className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: leaveColors[i] }}></div>
                                            <span className="text-slate-600">{leave.name} Leave</span>
                                            <span className="font-semibold text-slate-900 ml-auto">{leave.value}%</span>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        </CardContent>
                    </Card>

                    {/* Top Employee Performance */}
                    <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs overflow-hidden">
                        <CardHeader className="border-b border-slate-200/80 p-4 sm:p-5">
                            <CardTitle className="text-base font-bold text-slate-900 flex items-center gap-2">
                                <Star className="h-4 w-4 text-amber-500" /> Top Performer Overview
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-0">
                            <Table className="w-full text-left text-sm">
                                <TableHeader className="bg-slate-50/80 border-b border-slate-200">
                                    <TableRow className="border-0">
                                        <TableHead className="text-slate-500 font-semibold py-2.5 px-4 text-xs">Employee</TableHead>
                                        <TableHead className="text-slate-500 font-semibold py-2.5 text-center text-xs">Attendance</TableHead>
                                        <TableHead className="text-slate-500 font-semibold py-2.5 text-right px-4 text-xs">Rating</TableHead>
                                    </TableRow>
                                </TableHeader>
                                <TableBody className="divide-y divide-slate-100">
                                    {topEmployees.map((emp, idx) => (
                                        <TableRow key={idx} className="hover:bg-slate-50/60 transition-colors">
                                            <TableCell className="py-3 px-4">
                                                <div className="flex items-center gap-2.5">
                                                    <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-700 flex items-center justify-center text-xs font-bold border border-blue-100">{emp.name.charAt(0)}</div>
                                                    <div>
                                                        <p className="text-xs font-semibold text-slate-900">{emp.name}</p>
                                                        <p className="text-[11px] text-slate-400">{emp.department}</p>
                                                    </div>
                                                </div>
                                            </TableCell>
                                            <TableCell className="text-center text-emerald-600 font-semibold text-xs py-3">{emp.attendance}</TableCell>
                                            <TableCell className="text-right px-4 py-3">
                                                <div className="flex items-center justify-end gap-0.5">
                                                    {[...Array(5)].map((_, i) => (
                                                        <Star key={i} className={`h-3 w-3 ${i < emp.rating ? "text-amber-400 fill-amber-400" : "text-slate-200"}`} />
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
                    <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs overflow-hidden">
                        <CardHeader className="border-b border-slate-200/80 p-4 sm:p-5">
                            <CardTitle className="text-base font-bold text-slate-900 flex items-center gap-2">
                                <AlertTriangle className="h-4 w-4 text-amber-500" /> Operational Alerts
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-4 space-y-2.5">
                            {smartAlerts.map((alert, idx) => (
                                <div key={idx} className="flex items-center gap-3 p-3 rounded-lg bg-slate-50/80 border border-slate-200/80 hover:bg-slate-50 transition-colors">
                                    <div className={`p-1.5 rounded-md border shrink-0 ${alert.color}`}>
                                        <AlertTriangle className="h-3.5 w-3.5" />
                                    </div>
                                    <p className="text-xs font-medium text-slate-800">{alert.message}</p>
                                </div>
                            ))}
                        </CardContent>
                    </Card>

                    {/* Monthly Summary */}
                    <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs overflow-hidden">
                        <CardHeader className="border-b border-slate-200/80 p-4 sm:p-5">
                            <CardTitle className="text-base font-bold text-slate-900 flex items-center gap-2">
                                <TrendingUp className="h-4 w-4 text-blue-600" /> Month in Review
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-4 space-y-2.5">
                            {monthlySummary.map((item, idx) => (
                                <div key={idx} className="flex items-center gap-3 p-3 rounded-lg bg-slate-50/80 border border-slate-200/80">
                                    <div className={`p-1.5 rounded-md border ${item.color}`}>
                                        <item.icon className="h-3.5 w-3.5" />
                                    </div>
                                    <p className="text-xs font-medium text-slate-800">{item.text}</p>
                                </div>
                            ))}
                        </CardContent>
                    </Card>
                </div>

                {/* Report Download Center */}
                <Card className="bg-white border-slate-200/90 rounded-xl shadow-xs overflow-hidden">
                    <CardHeader className="border-b border-slate-200/80 p-4 sm:p-5">
                        <CardTitle className="text-base font-bold text-slate-900 flex items-center gap-2">
                            <Download className="h-4 w-4 text-blue-600" /> Download Reports
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="p-5">
                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                            {[
                                { title: "Attendance", icon: Clock, color: "text-blue-600", bg: "bg-blue-50" },
                                { title: "Payroll", icon: FileText, color: "text-emerald-600", bg: "bg-emerald-50" },
                                { title: "Leave Summary", icon: Calendar, color: "text-amber-600", bg: "bg-amber-50" },
                                { title: "Performance", icon: Star, color: "text-purple-600", bg: "bg-purple-50" },
                            ].map((report, idx) => (
                                <div key={idx} className="p-4 rounded-xl border border-slate-200/90 bg-white hover:border-slate-300 transition-colors flex flex-col items-center text-center">
                                    <div className={`p-3 rounded-lg ${report.bg} ${report.color} mb-3`}>
                                        <report.icon className="h-5 w-5" />
                                    </div>
                                    <h3 className="text-xs font-bold text-slate-900 mb-3">{report.title} Report</h3>
                                    <div className="flex gap-2 w-full mt-auto">
                                        <Button onClick={() => handleDownload(report.title, 'Excel')} variant="outline" size="sm"
                                            className="w-full border-slate-200 text-slate-700 hover:bg-slate-50 text-[11px] font-medium rounded-lg h-7.5">
                                            Excel
                                        </Button>
                                        <Button onClick={() => handleDownload(report.title, 'PDF')} variant="outline" size="sm"
                                            className="w-full border-slate-200 text-slate-700 hover:bg-slate-50 text-[11px] font-medium rounded-lg h-7.5">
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