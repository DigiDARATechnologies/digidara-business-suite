import { useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { FileSpreadsheet, ArrowUpRight, ArrowDownRight, Eye, GitCompare, Landmark, TrendingUp } from "lucide-react";

const mockComparisons = [
    { id: "EMP-001", name: "John Doe", designation: "Software Engineer", monthA: 5800, monthB: 6000, diff: 200, pct: "+3.4%", reason: "Performance Bonus" },
    { id: "EMP-002", name: "Jane Smith", designation: "People Lead", monthA: 5100, monthB: 5100, diff: 0, pct: "0.0%", reason: "Standard Base" },
    { id: "EMP-003", name: "Michael Brown", designation: "Commercial Lead", monthA: 7500, monthB: 7200, diff: -300, pct: "-4.0%", reason: "Incentive Adjustment" },
    { id: "EMP-004", name: "Emily Davis", designation: "Marketing Specialist", monthA: 4200, monthB: 4500, diff: 300, pct: "+7.1%", reason: "Overtime Approved" },
];

export default function PayrollComparison() {
    const [data] = useState(mockComparisons);

    const handleExport = () => {
        const headers = ["Member ID,Personnel Name,Role,Prior Compensation,Target Compensation,Variance,Change (%),Audit Rationale"];
        const csvData = data.map(row => `"${row.id}","${row.name}","${row.designation}","${row.monthA}","${row.monthB}","${row.diff}","${row.pct}","${row.reason}"`);
        const blob = new Blob([[headers, ...csvData].join("\n")], { type: "text/csv;charset=utf-8;" });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.setAttribute("href", url);
        link.setAttribute("download", "payroll_audit_variance.csv");
        link.style.visibility = "hidden";
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    };

    const diffColor = (diff: number) =>
        diff > 0 ? "text-[#16A34A]" :
            diff < 0 ? "text-[#DC2626]" :
                "text-[#6B7280]";

    const reasonBadge = (diff: number) =>
        diff > 0 ? "bg-[#16A34A]/10 text-[#16A34A] border-[#16A34A]/20" :
            diff < 0 ? "bg-[#DC2626]/10 text-[#DC2626] border-[#DC2626]/20" :
                "bg-[#F8F6F1] text-[#6B7280] border-[#E5E7EB]";

    return (
        <Layout>
            <div className="space-y-6 pb-10 animate-in fade-in duration-500">
                {/* Header Section */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-6 rounded-2xl border border-[#E5E7EB] shadow-sm relative overflow-hidden gap-4">
                    <div className="absolute top-0 right-0 w-[200px] h-[200px] bg-[#2563EB]/5 rounded-full blur-[60px] pointer-events-none" />
                    <div className="flex items-center gap-4">
                        <div className="p-3 bg-[#2563EB]/10 rounded-2xl border border-[#2563EB]/10 group-hover:bg-[#2563EB]/20 transition-all">
                            <GitCompare className="h-6 w-6 text-[#2563EB]" />
                        </div>
                        <div>
                            <h1 className="text-2xl font-black text-[#1F2937] tracking-tight uppercase">Budget Variance Analysis</h1>
                            <p className="text-[#6B7280] mt-0.5 text-sm font-medium">Cross-period payroll audit and fiscal comparison logs</p>
                        </div>
                    </div>
                    <Button onClick={handleExport} className="bg-[#2563EB] hover:bg-[#1D4ED8] text-[#1F2937] rounded-xl h-11 px-6 font-black text-xs uppercase tracking-widest shadow-lg shadow-[#2563EB]/20 transition-all">
                        <FileSpreadsheet className="mr-2 h-4 w-4" /> Export Variance Log
                    </Button>
                </div>

                {/* Audit Controls */}
                <div className="flex flex-col md:flex-row gap-4 items-center bg-white p-5 rounded-2xl border border-[#E5E7EB] shadow-sm">
                    <div className="flex flex-wrap items-center gap-3 w-full">
                        <Select defaultValue="jan2026">
                            <SelectTrigger className="w-[180px] rounded-xl bg-[#F8F6F1] border-[#E5E7EB] text-xs font-bold text-[#1F2937] h-11">
                                <SelectValue placeholder="Base Period" />
                            </SelectTrigger>
                            <SelectContent className="bg-white border-[#E5E7EB] rounded-xl shadow-xl">
                                <SelectItem value="jan2026">January 2026</SelectItem>
                            </SelectContent>
                        </Select>
                        <div className="h-11 flex items-center px-4">
                            <TrendingUp className="h-5 w-5 text-[#2563EB] opacity-50" />
                        </div>
                        <Select defaultValue="feb2026">
                            <SelectTrigger className="w-[180px] rounded-xl bg-[#F8F6F1] border-[#E5E7EB] text-xs font-bold text-[#1F2937] h-11">
                                <SelectValue placeholder="Target Period" />
                            </SelectTrigger>
                            <SelectContent className="bg-white border-[#E5E7EB] rounded-xl shadow-xl">
                                <SelectItem value="feb2026">February 2026</SelectItem>
                            </SelectContent>
                        </Select>
                        <Select>
                            <SelectTrigger className="w-[200px] rounded-xl bg-[#F8F6F1] border-[#E5E7EB] text-xs font-bold text-[#1F2937] h-11 ml-auto">
                                <SelectValue placeholder="Department Select" />
                            </SelectTrigger>
                            <SelectContent className="bg-white border-[#E5E7EB] rounded-xl shadow-xl">
                                <SelectItem value="all">Entire Workforce</SelectItem> 
                                <SelectItem value="se">Engineering</SelectItem>
                            </SelectContent>
                        </Select>
                        <Button className="rounded-xl h-11 bg-white border border-[#2563EB] text-[#2563EB] hover:bg-[#2563EB]/5 font-black text-xs uppercase tracking-widest px-8 transition-all">
                            Refresh Audit
                        </Button>
                    </div>
                </div>

                {/* Variance Ledger Case */}
                <Card className="bg-white border-[#E5E7EB] shadow-sm overflow-hidden rounded-2xl">
                    <div className="overflow-x-auto">
                        <Table>
                            <TableHeader className="bg-white/30">
                                <TableRow className="border-b border-[#E5E7EB] hover:bg-transparent">
                                    <TableHead className="py-4 px-6 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Member ID</TableHead>
                                    <TableHead className="py-4 px-5 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Personnel</TableHead>
                                    <TableHead className="py-4 px-5 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Designation</TableHead>
                                    <TableHead className="py-4 px-5 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-right">Prior Settlement</TableHead>
                                    <TableHead className="py-4 px-5 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-right">Target Settlement</TableHead>
                                    <TableHead className="py-4 px-5 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-right">Net Variance</TableHead>
                                    <TableHead className="py-4 px-5 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-right">Percentage Δ</TableHead>
                                    <TableHead className="py-4 px-5 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-center">Audit Rationale</TableHead>
                                    <TableHead className="py-4 px-5 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-center">Lifecycle</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {data.map((c) => (
                                    <TableRow key={c.id} className="border-b border-[#FFFFFF] hover:bg-[#F8F6F1] transition-colors">
                                        <TableCell className="py-5 px-6 font-mono text-[10px] font-black text-[#6B7280] uppercase tracking-widest">{c.id}</TableCell>
                                        <TableCell className="py-5 px-5 font-black text-sm text-[#1F2937] uppercase tracking-tight">{c.name}</TableCell>
                                        <TableCell className="py-5 px-5 text-xs font-bold text-[#6B7280] uppercase tracking-wide">{c.designation}</TableCell>
                                        <TableCell className="py-5 px-5 text-xs font-bold text-[#6B7280] text-right uppercase">₹{c.monthA.toLocaleString()}</TableCell>
                                        <TableCell className="py-5 px-5 text-sm font-black text-[#1F2937] text-right tracking-tight">₹{c.monthB.toLocaleString()}</TableCell>
                                        <TableCell className={`py-5 px-5 text-sm font-black text-right tracking-tight ${diffColor(c.diff)}`}>
                                            {c.diff === 0 ? "—" : `${c.diff > 0 ? "+" : "-"}₹${Math.abs(c.diff).toLocaleString()}`}
                                        </TableCell>
                                        <TableCell className={`py-5 px-5 text-xs text-right font-black flex justify-end items-center gap-1.5 pt-6 ${diffColor(c.diff)}`}>
                                            {c.diff > 0 && <ArrowUpRight className="w-3.5 h-3.5 stroke-[3px]" />}
                                            {c.diff < 0 && <ArrowDownRight className="w-3.5 h-3.5 stroke-[3px]" />}
                                            {c.pct}
                                        </TableCell>
                                        <TableCell className="py-5 px-5 text-center">
                                            <Badge variant="outline" className={`text-[9px] font-black uppercase tracking-widest px-3 py-1 rounded-xl border transition-all ${reasonBadge(c.diff)}`}>
                                                {c.reason}
                                            </Badge>
                                        </TableCell>
                                        <TableCell className="py-5 px-5 text-center">
                                            <Button variant="ghost" size="sm"
                                                className="text-[#6B7280] hover:text-[#2563EB] hover:bg-[#2563EB]/5 rounded-xl font-black text-[10px] uppercase tracking-widest h-9 px-4 transition-all">
                                                <Eye className="w-3.5 h-3.5 mr-2" /> Audit
                                            </Button>
                                        </TableCell>
                                    </TableRow>
                                ))}
                            </TableBody>
                        </Table>
                    </div>
                </Card>
            </div>
        </Layout>
    );
}
