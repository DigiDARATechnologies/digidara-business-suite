import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Check, X, FileText, Filter, CheckCircle2, CircleDashed, Users, HandCoins, Building2, UserCircle, XCircle, ShieldCheck } from "lucide-react";

const mockApprovals = [
    { id: 1, period: "Feb 2026", employees: 42, amount: 213100, submitter: "John HR", stage: "Pending Review", status: "In Progress" },
    { id: 2, period: "Jan 2026", employees: 42, amount: 213100, submitter: "John HR", stage: "Finalized", status: "Approved" },
    { id: 3, period: "Dec 2025", employees: 40, amount: 240000, submitter: "Sarah", stage: "Discrepancy Noted", status: "Rejected" },
];

export default function PayrollApprovalWorkflow() {
    return (
        <Layout>
            <div className="space-y-8 pb-10 animate-in fade-in duration-500">
                {/* Header Section */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-6 rounded-2xl border border-[#E5E7EB] shadow-sm relative overflow-hidden gap-4">
                    <div className="absolute top-0 right-0 w-[200px] h-[200px] bg-[#2563EB]/5 rounded-full blur-[60px] pointer-events-none" />
                    <div className="flex items-center gap-3">
                        <div className="p-2.5 bg-[#2563EB]/10 rounded-xl border border-[#2563EB]/10">
                            <ShieldCheck className="h-6 w-6 text-[#2563EB]" />
                        </div>
                        <div>
                            <h1 className="text-2xl font-black text-[#1F2937] tracking-tight uppercase">Payroll Validation</h1>
                            <p className="text-[#6B7280] mt-0.5 text-sm font-medium">Multi-stage audit and approval workflow for salary disbursement</p>
                        </div>
                    </div>
                </div>

                {/* Stepper Logic */}
                <Card className="bg-white border-[#E5E7EB] shadow-sm rounded-2xl overflow-hidden">
                    <CardHeader className="bg-[#F8F6F1]/50 border-b border-[#E5E7EB] py-4 px-6 text-center">
                        <CardTitle className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest">Active Audit Cycle: February 2026</CardTitle>
                    </CardHeader>
                    <CardContent className="pt-10 pb-12 px-6 md:px-20">
                        <div className="relative flex flex-col md:flex-row justify-between gap-8 md:gap-0">
                            {/* Connection Lines (Desktop) */}
                            <div className="hidden md:block absolute left-0 top-6 w-full h-[3px] bg-white z-0" />
                            <div className="hidden md:block absolute left-0 top-6 w-[66%] h-[3px] bg-[#2563EB] z-0 transition-all duration-700" />

                            {[
                                { step: "1", title: "HR Compilation", sub: "Data Entry & Calculation", icon: Users, status: "complete" },
                                { step: "2", title: "Managerial Audit", sub: "Standard Verification", icon: CheckCircle2, status: "complete" },
                                { step: "3", title: "Executive Sign-off", sub: "Awaiting Finance Release", icon: Building2, status: "active" },
                                { step: "4", title: "Disbursement", sub: "Treasury Fund Transfer", icon: HandCoins, status: "pending" },
                            ].map((s, i) => (
                                <div key={i} className="relative z-10 flex flex-col items-center gap-4 bg-white md:px-4">
                                    <div className={`w-14 h-14 rounded-2xl border-2 flex items-center justify-center transition-all shadow-md ${
                                        s.status === 'complete' ? 'bg-[#2563EB] border-[#2563EB] text-[#1F2937]' :
                                        s.status === 'active' ? 'bg-white border-[#2563EB] text-[#2563EB] animate-pulse scale-105' :
                                        'bg-[#F8F6F1] border-[#E5E7EB] text-[#6B7280] opacity-70'
                                    }`}>
                                        {s.status === 'complete' ? <Check className="h-6 w-6 stroke-[3px]" /> : <s.icon className="h-6 w-6" />}
                                    </div>
                                    <div className="text-center w-40">
                                        <p className={`font-black text-[10px] uppercase tracking-tighter mb-1 ${s.status === 'active' ? 'text-[#2563EB]' : 'text-[#6B7280]'}`}>Stage {s.step}</p>
                                        <p className={`font-black text-sm uppercase tracking-tight mb-0.5 ${s.status === 'pending' ? 'text-[#6B7280] opacity-50' : 'text-[#1F2937]'}`}>{s.title}</p>
                                        <p className="text-[10px] font-bold text-[#6B7280] opacity-70 leading-tight">{s.sub}</p>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </CardContent>
                </Card>

                {/* History/Queue Table */}
                <Card className="bg-white border-[#E5E7EB] shadow-sm overflow-hidden rounded-2xl">
                    <div className="p-5 border-b border-[#FFFFFF] flex items-center justify-between bg-white">
                        <h3 className="text-sm font-black text-[#1F2937] uppercase tracking-widest">Audit Registry & Status Queue</h3>
                        <Button variant="outline" className="rounded-xl h-10 border-[#E5E7EB] text-[#1F2937] font-bold text-xs uppercase tracking-widest px-5 hover:bg-white transition-all">
                            <Filter className="mr-2 h-4 w-4 text-[#2563EB]" /> Apply Filter
                        </Button>
                    </div>
                    <div className="overflow-x-auto">
                        <Table>
                            <TableHeader className="bg-white/30">
                                <TableRow className="border-b border-[#E5E7EB] hover:bg-transparent">
                                    <TableHead className="pl-6 h-12 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Payroll Period</TableHead>
                                    <TableHead className="text-center text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Talent Count</TableHead>
                                    <TableHead className="text-right text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Net Disbursement</TableHead>
                                    <TableHead className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Requester</TableHead>
                                    <TableHead className="text-center text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Operational Status</TableHead>
                                    <TableHead className="text-center pr-6 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Governance Actions</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {mockApprovals.map((c) => (
                                    <TableRow key={c.id} className="border-b border-[#FFFFFF] hover:bg-[#F8F6F1] transition-colors">
                                        <TableCell className="pl-6 py-5 font-black text-[#1F2937] text-sm uppercase tracking-tight">{c.period}</TableCell>
                                        <TableCell className="text-center text-[#6B7280] font-black text-sm">{c.employees}</TableCell>
                                        <TableCell className="text-right font-black text-[#1F2937] text-sm">₹{c.amount.toLocaleString()}</TableCell>
                                        <TableCell>
                                            <div className="flex items-center gap-2.5">
                                                <div className="w-7 h-7 rounded-lg bg-[#2563EB]/10 flex items-center justify-center">
                                                    <UserCircle className="h-4 w-4 text-[#2563EB]" />
                                                </div>
                                                <span className="text-xs font-bold text-[#6B7280] uppercase tracking-wide">{c.submitter}</span>
                                            </div>
                                        </TableCell>
                                        <TableCell className="text-center">
                                            <Badge variant="outline" className={`rounded-xl px-3 py-1 font-black text-[9px] uppercase tracking-widest border transition-all flex items-center gap-2 w-max mx-auto ${
                                                c.status === 'Approved' ? 'bg-[#16A34A]/10 text-[#16A34A] border-[#16A34A]/20' :
                                                c.status === 'Rejected' ? 'bg-[#DC2626]/10 text-[#DC2626] border-[#DC2626]/20' :
                                                'bg-[#2563EB]/10 text-[#2563EB] border-[#2563EB]/20'
                                            }`}>
                                                {c.status === 'Approved' ? <CheckCircle2 className="w-3 h-3" /> : null}
                                                {c.status === 'Rejected' ? <XCircle className="w-3 h-3" /> : null}
                                                {c.status !== 'Approved' && c.status !== 'Rejected' ? <CircleDashed className="w-3 h-3 animate-spin" /> : null}
                                                {c.stage}
                                            </Badge>
                                        </TableCell>
                                        <TableCell className="text-center pr-6">
                                            <div className="flex justify-center gap-2 items-center">
                                                <Button variant="ghost" size="icon" className="h-9 w-9 text-[#16A34A] hover:bg-[#16A34A]/10 border border-[#16A34A]/10 rounded-xl transition-all shadow-sm"><Check className="h-4 w-4 stroke-[3px]" /></Button>
                                                <Button variant="ghost" size="icon" className="h-9 w-9 text-[#DC2626] hover:bg-[#DC2626]/10 border border-[#DC2626]/10 rounded-xl transition-all shadow-sm"><X className="h-4 w-4 stroke-[3px]" /></Button>
                                                <div className="w-[1px] h-6 bg-[#E2E8F0] mx-1" />
                                                <Button variant="ghost" size="icon" className="h-9 w-9 text-[#6B7280] hover:text-[#2563EB] hover:bg-[#2563EB]/5 rounded-xl transition-all"><FileText className="h-4 w-4" /></Button>
                                            </div>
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
