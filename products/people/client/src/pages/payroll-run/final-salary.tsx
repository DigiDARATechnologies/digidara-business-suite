import { useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Download, Mail, FileSpreadsheet, Send, FileText, CheckCircle, ShieldCheck, Landmark } from "lucide-react";

const mockFinalData = [
    { id: "EMP-001", name: "John Doe", department: "Engineering", gross: 6500, deductions: 500, net: 6000, status: "Verified" },
    { id: "EMP-002", name: "Jane Smith", department: "People & Culture", gross: 5500, deductions: 400, net: 5100, status: "Verified" },
    { id: "EMP-003", name: "Michael Brown", department: "Commercial", gross: 8000, deductions: 800, net: 7200, status: "Awaiting Audit" },
    { id: "EMP-004", name: "Emily Davis", department: "Marketing", gross: 4800, deductions: 300, net: 4500, status: "Verified" },
];

export default function FinalSalary() {
    const [data] = useState(mockFinalData);

    return (
        <Layout>
            <div className="space-y-6 pb-10 animate-in fade-in duration-500">
                {/* Header Section */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-6 rounded-2xl border border-[#E5E7EB] shadow-sm relative overflow-hidden gap-6">
                    <div className="absolute top-0 right-0 w-[200px] h-[200px] bg-[#2456E5]/5 rounded-full blur-[60px] pointer-events-none" />
                    <div className="flex items-center gap-4">
                        <div className="p-3 bg-[#2456E5]/10 rounded-2xl border border-[#2456E5]/10">
                            <ShieldCheck className="h-6 w-6 text-[#2456E5]" />
                        </div>
                        <div>
                            <h1 className="text-2xl font-black text-[#1F2937] tracking-tight uppercase">Compensation Settlement</h1>
                            <p className="text-[#6B7280] mt-0.5 text-sm font-medium">Final review and authorization of salary disbursements</p>
                        </div>
                    </div>
                    <div className="flex items-center gap-3 flex-wrap">
                        <Button variant="outline" className="rounded-xl border-[#E5E7EB] text-[#1F2937] font-black text-xs uppercase tracking-widest h-11 px-6 hover:bg-[#F8F6F1] transition-all">
                            <Download className="mr-2 h-4 w-4 text-[#2456E5]" /> Download PDF
                        </Button>
                        <Button variant="outline" className="rounded-xl border-[#16A34A]/20 text-[#16A34A] bg-[#16A34A]/5 font-black text-xs uppercase tracking-widest h-11 px-6 hover:bg-[#16A34A]/10 transition-all">
                            <FileSpreadsheet className="mr-2 h-4 w-4" /> Export Excel
                        </Button>
                        <Button className="bg-[#2456E5] hover:bg-[#1C44C2] text-[#1F2937] rounded-xl font-black text-xs uppercase tracking-widest h-11 px-8 shadow-lg shadow-[#2456E5]/20 transition-all">
                            <Send className="mr-2 h-4 w-4" /> Release Payslips
                        </Button>
                    </div>
                </div>

                {/* Filter Section */}
                <div className="flex flex-col md:flex-row gap-4 items-center justify-between bg-white p-4 rounded-2xl border border-[#E5E7EB] shadow-sm">
                    <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
                        <Select>
                            <SelectTrigger className="w-[180px] rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-xs text-[#1F2937] h-11">
                                <SelectValue placeholder="Payroll Cycle" />
                            </SelectTrigger>
                            <SelectContent className="bg-white border-[#E5E7EB] rounded-xl shadow-xl">
                                <SelectItem value="feb2026">February 2026</SelectItem>
                                <SelectItem value="jan2026">January 2026</SelectItem>
                            </SelectContent>
                        </Select>
                        <Select>
                            <SelectTrigger className="w-[160px] rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-xs text-[#1F2937] h-11">
                                <SelectValue placeholder="Department" />
                            </SelectTrigger>
                            <SelectContent className="bg-white border-[#E5E7EB] rounded-xl shadow-xl">
                                <SelectItem value="eng">Engineering</SelectItem>
                                <SelectItem value="hr">People & Culture</SelectItem>
                                <SelectItem value="sales">Commercial</SelectItem>
                            </SelectContent>
                        </Select>
                        <Select>
                            <SelectTrigger className="w-[140px] rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-xs text-[#1F2937] h-11">
                                <SelectValue placeholder="Audit Status" />
                            </SelectTrigger>
                            <SelectContent className="bg-white border-[#E5E7EB] rounded-xl shadow-xl">
                                <SelectItem value="final">Verified</SelectItem>
                                <SelectItem value="pend">Pending Audit</SelectItem>
                            </SelectContent>
                        </Select>
                    </div>
                </div>

                {/* Disbursement Registry Table */}
                <Card className="bg-white border-[#E5E7EB] shadow-sm overflow-hidden rounded-2xl">
                    <div className="overflow-x-auto">
                        <Table>
                            <TableHeader className="bg-white/30">
                                <TableRow className="border-b border-[#E5E7EB] hover:bg-transparent">
                                    <TableHead className="pl-6 h-12 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Member ID</TableHead>
                                    <TableHead className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Personnel Name</TableHead>
                                    <TableHead className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Department</TableHead>
                                    <TableHead className="text-right text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Gross Compensation</TableHead>
                                    <TableHead className="text-right text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Total Deductions</TableHead>
                                    <TableHead className="text-right text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Net Settlement</TableHead>
                                    <TableHead className="text-center text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Audit Status</TableHead>
                                    <TableHead className="text-center pr-6 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Governance</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {data.map((c) => (
                                    <TableRow key={c.id} className="border-b border-[#FFFFFF] hover:bg-[#F8F6F1] transition-colors">
                                        <TableCell className="pl-6 py-5 text-[10px] font-black font-mono text-[#6B7280] tracking-widest uppercase">{c.id}</TableCell>
                                        <TableCell>
                                            <div className="flex items-center gap-3">
                                                <Avatar className="h-10 w-10 border-2 border-[#E5E7EB] shadow-sm">
                                                    <AvatarFallback className="bg-[#2456E5]/10 text-[#2456E5] text-[10px] font-black uppercase">
                                                        {c.name.split(' ').map(n => n[0]).join('')}
                                                    </AvatarFallback>
                                                </Avatar>
                                                <div className="font-black text-sm text-[#1F2937] tracking-tight uppercase">{c.name}</div>
                                            </div>
                                        </TableCell>
                                        <TableCell className="text-xs font-bold text-[#6B7280] uppercase tracking-wide">{c.department}</TableCell>
                                        <TableCell className="text-right text-xs font-bold text-[#1F2937]">₹{c.gross.toLocaleString()}</TableCell>
                                        <TableCell className="text-right text-xs font-bold text-[#DC2626]">
                                            <span className="opacity-50 mr-1">-</span>₹{c.deductions.toLocaleString()}
                                        </TableCell>
                                        <TableCell className="text-right text-sm font-black text-[#1F2937] tracking-tight">₹{c.net.toLocaleString()}</TableCell>
                                        <TableCell className="text-center">
                                            <Badge variant="outline" className={`rounded-xl px-3 py-1 font-black text-[9px] uppercase tracking-widest border transition-all flex items-center gap-1.5 w-max mx-auto ${
                                                c.status === 'Verified' ? 'bg-[#16A34A]/10 text-[#16A34A] border-[#16A34A]/20' : 'bg-[#F59E0B]/10 text-[#F59E0B] border-[#F59E0B]/20'
                                            }`}>
                                                {c.status === 'Verified' && <CheckCircle className="w-3 h-3" />} {c.status}
                                            </Badge>
                                        </TableCell>
                                        <TableCell className="text-center pr-6">
                                            <div className="flex justify-center gap-2">
                                                <Button variant="ghost" size="icon" className="h-9 w-9 text-[#6B7280] hover:text-[#2456E5] hover:bg-[#2456E5]/5 rounded-xl transition-all shadow-sm"><Download className="h-4 w-4" /></Button>
                                                <Button variant="ghost" size="icon" className="h-9 w-9 text-[#6B7280] hover:text-[#2456E5] hover:bg-[#2456E5]/5 rounded-xl transition-all shadow-sm"><Mail className="h-4 w-4" /></Button>
                                            </div>
                                        </TableCell>
                                    </TableRow>
                                ))}
                            </TableBody>
                        </Table>
                    </div>

                    {/* Summary Footer */}
                    <div className="p-6 border-t border-[#E5E7EB] bg-[#F8F6F1]/50 flex flex-wrap justify-between items-center gap-8">
                        <div className="flex flex-wrap items-center gap-10">
                            <div className="flex flex-col">
                                <span className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest mb-1">Total Workforce</span>
                                <span className="text-2xl font-black text-[#1F2937] tracking-tight">42</span>
                            </div>
                            <div className="flex flex-col">
                                <span className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest mb-1">Aggregate Gross</span>
                                <span className="text-2xl font-black text-[#1F2937] tracking-tight">₹2,45,500</span>
                            </div>
                            <div className="flex flex-col">
                                <span className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest mb-1">Total Statutory Deductions</span>
                                <span className="text-2xl font-black text-[#DC2626] tracking-tight">₹32,400</span>
                            </div>
                        </div>
                        <div className="bg-white p-5 rounded-2xl border border-[#E5E7EB] shadow-sm flex flex-col items-end min-w-[250px]">
                            <span className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest mb-1 flex items-center gap-2">
                                <Landmark className="h-3 w-3 text-[#2456E5]" /> Total Compensation Liability
                            </span>
                            <span className="text-4xl font-black text-[#2456E5] tracking-tighter">₹2,13,100</span>
                        </div>
                    </div>
                </Card>
            </div>
        </Layout>
    );
}
