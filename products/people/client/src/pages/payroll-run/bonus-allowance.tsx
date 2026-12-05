import { useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter } from "@/components/ui/dialog";
import { Plus, Search, Check, X, Edit, Trash2, Filter, Wallet } from "lucide-react";

const mockBonuses = [
    { id: "EMP-001", name: "John Doe", type: "Performance Bonus", amount: 1500, month: "Feb 2026", addedBy: "Admin", status: "Approved" },
    { id: "EMP-003", name: "Michael Brown", type: "Travel Allowance", amount: 300, month: "Feb 2026", addedBy: "Manager", status: "Pending" },
    { id: "EMP-004", name: "Emily Davis", type: "Festival Bonus", amount: 500, month: "Jan 2026", addedBy: "Admin", status: "Rejected" },
];

export default function BonusAllowance() {
    const [searchTerm, setSearchTerm] = useState("");

    return (
        <Layout>
            <div className="space-y-6 pb-10 animate-in fade-in duration-500">
                {/* Header Section */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-6 rounded-2xl border border-[#E5E7EB] shadow-sm relative overflow-hidden gap-4">
                    <div className="absolute top-0 right-0 w-[200px] h-[200px] bg-[#2456E5]/5 rounded-full blur-[60px] pointer-events-none" />
                    <div className="flex items-center gap-3">
                        <div className="p-2.5 bg-[#2456E5]/10 rounded-xl border border-[#2456E5]/10">
                            <Wallet className="h-6 w-6 text-[#2456E5]" />
                        </div>
                        <div>
                            <h1 className="text-2xl font-black text-[#1F2937] tracking-tight uppercase">Bonus & Allowances</h1>
                            <p className="text-[#6B7280] mt-0.5 text-sm font-medium">Manage supplemental earnings and specialized pay components</p>
                        </div>
                    </div>
                    <Dialog>
                        <DialogTrigger asChild>
                            <Button className="bg-[#2456E5] hover:bg-[#1C44C2] text-[#1F2937] rounded-xl h-11 px-6 font-black text-xs uppercase tracking-widest shadow-lg shadow-[#2456E5]/20 transition-all">
                                <Plus className="mr-2 h-4 w-4" /> Add New Component
                            </Button>
                        </DialogTrigger>
                        <DialogContent className="sm:max-w-[425px] bg-white rounded-3xl border-[#E5E7EB] shadow-sm">
                            <DialogHeader>
                                <DialogTitle className="text-xl font-black text-[#1F2937] tracking-tight uppercase">Record Supplemental Pay</DialogTitle>
                            </DialogHeader>
                            <div className="grid gap-5 py-4">
                                <div className="space-y-2">
                                    <label className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest px-1">Select Personnel</label>
                                    <Select>
                                        <SelectTrigger className="h-12 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-[#1F2937]">
                                            <SelectValue placeholder="Choose Employee..." />
                                        </SelectTrigger>
                                        <SelectContent className="bg-white border-[#E5E7EB] rounded-xl shadow-xl">
                                            <SelectItem value="emp1">John Doe (EMP-001)</SelectItem>
                                            <SelectItem value="emp2">Jane Smith (EMP-002)</SelectItem>
                                        </SelectContent>
                                    </Select>
                                </div>
                                <div className="space-y-2">
                                    <label className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest px-1">Component Type</label>
                                    <Select>
                                        <SelectTrigger className="h-12 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-[#1F2937]">
                                            <SelectValue placeholder="Pay Category..." />
                                        </SelectTrigger>
                                        <SelectContent className="bg-white border-[#E5E7EB] rounded-xl shadow-xl">
                                            <SelectItem value="perf">Performance Bonus</SelectItem>
                                            <SelectItem value="fest">Festival Bonus</SelectItem>
                                            <SelectItem value="trav">Travel Allowance</SelectItem>
                                        </SelectContent>
                                    </Select>
                                </div>
                                <div className="grid grid-cols-2 gap-4">
                                    <div className="space-y-2">
                                        <label className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest px-1">Amount (₹)</label>
                                        <Input type="number" placeholder="0.00" className="h-12 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-[#1F2937]" />
                                    </div>
                                    <div className="space-y-2">
                                        <label className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest px-1">Effective Month</label>
                                        <Input type="month" className="h-12 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-[#1F2937]" />
                                    </div>
                                </div>
                                <div className="space-y-2">
                                    <label className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest px-1">Professional Remarks</label>
                                    <Input placeholder="Justify the allocation..." className="h-12 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-[#1F2937]" />
                                </div>
                            </div>
                            <DialogFooter className="pt-2">
                                <Button type="submit" className="w-full bg-[#2456E5] text-white hover:bg-[#1C44C2] font-black text-xs uppercase tracking-widest h-12 rounded-xl shadow-lg transition-all">Submit for Approval</Button>
                            </DialogFooter>
                        </DialogContent>
                    </Dialog>
                </div>

                {/* Filters and Actions Bar */}
                <div className="flex flex-col md:flex-row gap-3 items-center justify-between bg-white/50 p-2 rounded-2xl border border-[#E5E7EB] shadow-sm">
                    <div className="flex flex-wrap items-center gap-2 w-full md:w-auto p-1">
                        <div className="relative w-full md:w-72 group">
                            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-[#6B7280] group-focus-within:text-[#2456E5] transition-colors" />
                            <Input placeholder="Filter personnel..." className="pl-10 rounded-xl h-11 bg-white border-[#E5E7EB] focus:ring-[#2456E5]/20 focus:border-[#2456E5] transition-all font-medium text-sm" value={searchTerm} onChange={(e) => setSearchTerm(e.target.value)} />
                        </div>
                        <Button variant="outline" className="rounded-xl h-11 border-[#E5E7EB] bg-white text-[#1F2937] font-bold text-xs uppercase tracking-widest px-5 hover:bg-white transition-all">
                            <Filter className="mr-2 h-4 w-4 text-[#2456E5]" /> Refine View
                        </Button>
                    </div>
                    <Button variant="outline" className="rounded-xl h-11 text-[#2456E5] border-[#2456E5]/20 bg-[#2456E5]/5 hover:bg-[#2456E5]/10 font-black text-xs uppercase tracking-widest px-6 w-full md:w-auto transition-all">
                        Departmental Bulk Process
                    </Button>
                </div>

                {/* Table Data */}
                <Card className="bg-white border-[#E5E7EB] shadow-sm overflow-hidden rounded-2xl">
                    <div className="overflow-x-auto">
                        <Table>
                            <TableHeader className="bg-white/30">
                                <TableRow className="border-b border-[#E5E7EB] hover:bg-transparent">
                                    <TableHead className="pl-6 h-12 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Member ID</TableHead>
                                    <TableHead className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Professional Name</TableHead>
                                    <TableHead className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Payment Category</TableHead>
                                    <TableHead className="text-right text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Amount (Gross)</TableHead>
                                    <TableHead className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Approval Window</TableHead>
                                    <TableHead className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Admin Log</TableHead>
                                    <TableHead className="text-center text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Status</TableHead>
                                    <TableHead className="text-center pr-6 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Audit Actions</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {mockBonuses.map((c, i) => (
                                    <TableRow key={i} className="border-b border-[#FFFFFF] hover:bg-[#F8F6F1] transition-colors">
                                        <TableCell className="pl-6 py-5 text-xs font-black text-[#6B7280] font-mono tracking-tighter uppercase">{c.id}</TableCell>
                                        <TableCell>
                                            <div className="flex items-center gap-3">
                                                <Avatar className="h-9 w-9 border-2 border-[#E5E7EB] shadow-sm">
                                                    <AvatarFallback className="bg-[#2456E5]/10 text-[#2456E5] text-[10px] font-black uppercase">{c.name.split(' ').map(n => n[0]).join('')}</AvatarFallback>
                                                </Avatar>
                                                <div className="font-black text-sm text-[#1F2937] tracking-tight uppercase">{c.name}</div>
                                            </div>
                                        </TableCell>
                                        <TableCell className="text-xs text-[#1F2937] font-bold uppercase tracking-tight">{c.type}</TableCell>
                                        <TableCell className="text-sm font-black text-[#1F2937] text-right">₹{c.amount.toLocaleString()}</TableCell>
                                        <TableCell className="text-[11px] text-[#6B7280] font-black uppercase tracking-widest">{c.month}</TableCell>
                                        <TableCell className="text-[10px] text-[#6B7280] font-black uppercase tracking-widest">{c.addedBy}</TableCell>
                                        <TableCell className="text-center">
                                            <Badge variant="outline" className={`rounded-xl px-2.5 py-0.5 font-black text-[9px] uppercase tracking-widest border transition-colors ${
                                                c.status === 'Approved' ? 'bg-[#16A34A]/10 text-[#16A34A] border-[#16A34A]/20' :
                                                c.status === 'Rejected' ? 'bg-[#DC2626]/10 text-[#DC2626] border-[#DC2626]/20' : 
                                                'bg-[#F59E0B]/10 text-[#F59E0B] border-[#F59E0B]/20'
                                            }`}>
                                                {c.status}
                                            </Badge>
                                        </TableCell>
                                        <TableCell className="text-center pr-6">
                                            <div className="flex justify-center gap-1.5">
                                                <Button variant="ghost" size="icon" className="h-8 w-8 text-[#16A34A] hover:bg-[#16A34A]/10 rounded-lg transition-colors"><Check className="h-4 w-4" /></Button>
                                                <Button variant="ghost" size="icon" className="h-8 w-8 text-[#DC2626] hover:bg-[#DC2626]/10 rounded-lg transition-colors"><X className="h-4 w-4" /></Button>
                                                <Button variant="ghost" size="icon" className="h-8 w-8 text-[#6B7280] hover:text-[#2456E5] hover:bg-[#2456E5]/5 rounded-lg transition-colors"><Edit className="h-3.5 w-3.5" /></Button>
                                                <Button variant="ghost" size="icon" className="h-8 w-8 text-[#6B7280] hover:text-[#DC2626] hover:bg-[#DC2626]/5 rounded-lg transition-colors"><Trash2 className="h-3.5 w-3.5" /></Button>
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
