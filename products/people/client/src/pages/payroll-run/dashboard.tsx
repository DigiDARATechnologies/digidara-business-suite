import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Users, CheckCircle, Clock, DollarSign, XCircle, FileText, ArrowRight, Play, LayoutDashboard } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, PieChart, Pie, Cell } from "recharts";

const barData = [
    { name: 'Sep', total: 180000 },
    { name: 'Oct', total: 185000 },
    { name: 'Nov', total: 190000 },
    { name: 'Dec', total: 240000 },
    { name: 'Jan', total: 200000 },
    { name: 'Feb', total: 213100 },
];

const pieData = [
    { name: 'Basic', value: 150000 },
    { name: 'Allowances', value: 40000 },
    { name: 'Deductions', value: 23100 },
];

const PIE_COLORS = ['#2563EB', '#8B5CF6', '#EF4444'];

const activityList = [
    { emp: "John Doe", action: "Salary Calculated", amount: 6000, date: "Today 10:30 AM", status: "Done" },
    { emp: "Emily Davis", action: "Bonus Added", amount: 500, date: "Yesterday 2:15 PM", status: "Approved" },
    { emp: "Michael Brown", action: "Final Settlement", amount: 15400, date: "Feb 23, 11:00 AM", status: "Paid" },
];

const kpis = [
    { label: "Total Workforce", value: "120", icon: Users },
    { label: "Payroll Processed", value: "105", icon: CheckCircle },
    { label: "Pending Approvals", value: "15", icon: Clock },
    { label: "Month Payout", value: "₹2.13L", icon: DollarSign },
    { label: "Failed Transfers", value: "2", icon: XCircle },
];

const statusBadge = (s: string) =>
    s === 'Paid' ? 'bg-[#16A34A]/10 text-[#16A34A] border-[#16A34A]/20' :
        s === 'Approved' ? 'bg-[#2563EB]/10 text-[#2563EB] border-[#2563EB]/20' :
            'bg-[#6B7280]/10 text-[#6B7280] border-[#E5E7EB]';

export default function PayrollDashboard() {
    return (
        <Layout>
            <div className="space-y-6 pb-10 animate-in fade-in duration-500">
                {/* Header */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-6 rounded-2xl border border-[#E5E7EB] shadow-sm relative overflow-hidden gap-4">
                    <div className="absolute top-0 right-0 w-[200px] h-[200px] bg-[#2563EB]/5 rounded-full blur-[60px] pointer-events-none" />
                    <div className="flex items-center gap-3">
                        <div className="p-2.5 bg-[#2563EB]/10 rounded-xl border border-[#2563EB]/10">
                            <LayoutDashboard className="h-6 w-6 text-[#2563EB]" />
                        </div>
                        <div>
                            <h1 className="text-2xl font-black text-[#1F2937] tracking-tight uppercase">Payroll Overview</h1>
                            <p className="text-[#6B7280] mt-0.5 text-sm font-medium">Real-time compensation analytics and processing status</p>
                        </div>
                    </div>
                    <div className="flex gap-2">
                        <Button variant="outline" className="rounded-xl h-11 border-[#E5E7EB] text-[#1F2937] hover:bg-white font-bold text-xs uppercase tracking-widest transition-all">
                            <FileText className="mr-2 h-4 w-4" /> View Payslips
                        </Button>
                        <Button className="bg-[#2563EB] hover:bg-[#1D4ED8] text-[#1F2937] rounded-xl h-11 px-5 font-black text-xs uppercase tracking-widest shadow-lg shadow-[#2563EB]/20 transition-all">
                            <Play className="mr-2 h-4 w-4" /> Initiate Payroll
                        </Button>
                    </div>
                </div>

                {/* KPI Cards */}
                <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                    {kpis.map((kpi) => (
                        <Card key={kpi.label} className="bg-white border border-[#E5E7EB] rounded-2xl shadow-sm hover:shadow-md transition-all hover:border-[#2563EB]/20">
                            <CardContent className="p-5 flex flex-col justify-center items-center text-center">
                                <div className={`${kpi.icon === Users ? 'bg-[#2563EB]/10' : kpi.icon === CheckCircle ? 'bg-[#16A34A]/10' : kpi.icon === Clock ? 'bg-[#F59E0B]/10' : kpi.icon === DollarSign ? 'bg-[#2563EB]/10' : 'bg-[#DC2626]/10'} p-3 rounded-2xl mb-3 transition-transform`}>
                                    <kpi.icon className={`${kpi.icon === Users ? 'text-[#2563EB]' : kpi.icon === CheckCircle ? 'text-[#16A34A]' : kpi.icon === Clock ? 'text-[#F59E0B]' : kpi.icon === DollarSign ? 'text-[#2563EB]' : 'text-[#DC2626]'} h-5 w-5`} />
                                </div>
                                <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest mb-1.5">{kpi.label}</p>
                                <p className={`text-2xl font-black tracking-tight ${kpi.icon === Users ? 'text-[#1F2937]' : kpi.icon === CheckCircle ? 'text-[#16A34A]' : kpi.icon === Clock ? 'text-[#F59E0B]' : kpi.icon === DollarSign ? 'text-[#1F2937]' : 'text-[#DC2626]'}`}>{kpi.value}</p>
                            </CardContent>
                        </Card>
                    ))}
                </div>

                {/* Charts */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                    <Card className="bg-white border border-[#E5E7EB] shadow-sm rounded-2xl col-span-2">
                        <CardHeader className="pb-2 border-b border-[#FFFFFF]">
                            <CardTitle className="text-sm font-black text-[#1F2937] uppercase tracking-widest">Payout Trends (Last 6 Months)</CardTitle>
                        </CardHeader>
                        <CardContent className="h-[280px] w-full pt-6 px-2">
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart data={barData}>
                                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#FFFFFF" />
                                    <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: '#6B7280', fontSize: 11, fontWeight: 'bold' }} />
                                    <YAxis axisLine={false} tickLine={false} tickFormatter={(val) => `₹${val / 1000}k`} tick={{ fill: '#6B7280', fontSize: 11, fontWeight: 'bold' }} />
                                    <Tooltip
                                        cursor={{ fill: '#FFFFFF' }}
                                        contentStyle={{ borderRadius: '16px', border: '1px solid #E2E8F0', background: '#FFFFFF', color: '#FFFFFF', boxShadow: '0 10px 40px rgba(0,0,0,0.1)' }}
                                        itemStyle={{ color: '#FFFFFF', fontWeight: 'bold' }}
                                        labelStyle={{ color: '#6B7280', fontWeight: 'bold', marginBottom: '4px', fontSize: '12px' }}
                                        formatter={(val) => [`₹${(Number(val) / 1000).toFixed(1)}k`, 'Disbursement']}
                                    />
                                    <Bar dataKey="total" fill="#2563EB" radius={[4, 4, 0, 0]} barSize={40} />
                                </BarChart>
                            </ResponsiveContainer>
                        </CardContent>
                    </Card>

                    <Card className="bg-white border border-[#E5E7EB] shadow-sm rounded-2xl col-span-1">
                        <CardHeader className="pb-2 border-b border-[#FFFFFF]">
                            <CardTitle className="text-sm font-black text-[#1F2937] uppercase tracking-widest text-center mt-1">Allocation Share</CardTitle>
                        </CardHeader>
                        <CardContent className="h-[280px] w-full flex flex-col items-center justify-center pt-2">
                            <ResponsiveContainer width="100%" height="80%">
                                <PieChart>
                                    <Pie data={pieData} cx="50%" cy="50%" innerRadius={60} outerRadius={85} paddingAngle={4} dataKey="value" stroke="none">
                                        {pieData.map((_, index) => <Cell key={`cell-${index}`} fill={PIE_COLORS[index % PIE_COLORS.length]} />)}
                                    </Pie>
                                    <Tooltip
                                        contentStyle={{ borderRadius: '16px', border: '1px solid #E2E8F0', background: '#FFFFFF', color: '#FFFFFF', boxShadow: '0 10px 40px rgba(0,0,0,0.1)' }}
                                        itemStyle={{ color: '#FFFFFF', fontWeight: 'bold' }}
                                        formatter={(val) => [`₹${val}`, 'Amount']}
                                    />
                                </PieChart>
                            </ResponsiveContainer>
                            <div className="flex flex-wrap justify-center gap-4 text-[10px] font-black text-[#6B7280] uppercase tracking-widest mt-1 pb-5 w-full px-4">
                                <div className="flex items-center gap-1.5"><div className="w-2.5 h-2.5 rounded-full bg-[#2563EB]" /> Basic</div>
                                <div className="flex items-center gap-1.5"><div className="w-2.5 h-2.5 rounded-full bg-[#8B5CF6]" /> Allowance</div>
                                <div className="flex items-center gap-1.5"><div className="w-2.5 h-2.5 rounded-full bg-[#EF4444]" /> Deduct</div>
                            </div>
                        </CardContent>
                    </Card>
                </div>

                {/* Recent Activity */}
                <Card className="bg-white border border-[#E5E7EB] shadow-sm overflow-hidden rounded-2xl">
                    <CardHeader className="bg-transparent border-b border-[#FFFFFF] py-5 px-6">
                        <CardTitle className="text-sm font-black text-[#1F2937] uppercase tracking-widest">Operational Audit Log</CardTitle>
                    </CardHeader>
                    <div className="overflow-x-auto">
                        <Table>
                            <TableHeader>
                                <TableRow className="border-b border-[#E5E7EB] hover:bg-transparent bg-white/30">
                                    {["Profile", "Action Taken", "Net Amount", "Timestamp", "Result"].map((h, i) => (
                                        <TableHead key={h} className={`py-4 px-6 text-[10px] font-black uppercase tracking-widest text-[#6B7280] ${i === 2 ? "text-right" : i === 4 ? "text-center" : ""}`}>{h}</TableHead>
                                    ))}
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {activityList.map((a, i) => (
                                    <TableRow key={i} className="border-b border-[#FFFFFF] hover:bg-[#F8F6F1] transition-colors">
                                        <TableCell className="py-5 px-6 font-black text-[#1F2937] text-sm uppercase tracking-tight">{a.emp}</TableCell>
                                        <TableCell className="py-5 px-6 text-xs text-[#6B7280] font-bold uppercase tracking-wide">{a.action}</TableCell>
                                        <TableCell className="py-5 px-6 text-sm font-black text-[#1F2937] text-right">₹{a.amount.toLocaleString()}</TableCell>
                                        <TableCell className="py-5 px-6 text-[11px] text-[#6B7280] font-bold uppercase">{a.date}</TableCell>
                                        <TableCell className="py-5 px-6 text-center">
                                            <Badge variant="outline" className={`rounded-xl px-2.5 py-0.5 font-black text-[9px] uppercase tracking-widest border ${statusBadge(a.status)}`}>
                                                {a.status}
                                            </Badge>
                                        </TableCell>
                                    </TableRow>
                                ))}
                            </TableBody>
                        </Table>
                    </div>
                    <div className="p-4 border-t border-[#FFFFFF] bg-[#F8F6F1]/50 text-center">
                        <Button variant="ghost" className="text-[#2563EB] hover:text-[#1D4ED8] hover:bg-[#2563EB]/5 text-xs font-black uppercase tracking-widest transition-all">
                            Check Full Audit History <ArrowRight className="ml-2 h-4 w-4" />
                        </Button>
                    </div>
                </Card>
            </div>
        </Layout>
    );
}
