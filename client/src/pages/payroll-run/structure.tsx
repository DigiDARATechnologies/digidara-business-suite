import { useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger, DialogFooter } from "@/components/ui/dialog";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Plus, Edit, Copy, Trash2, Search, Filter, Settings2, ShieldCheck, Briefcase } from "lucide-react";

const mockStructures = [
    { id: 1, name: "Engineering Core", desig: "Software Engineer", basic: 6000, hra: 50, pf: 12, esi: 0, tax: "Legacy Regime", ctc: 80000 },
    { id: 2, name: "Leadership Tier", desig: "Senior Lead", basic: 8500, hra: 50, pf: 12, esi: 0, tax: "Modern Regime", ctc: 120000 },
    { id: 3, name: "Admin Standard", desig: "Executive", basic: 3500, hra: 40, pf: 12, esi: 0.75, tax: "Legacy Regime", ctc: 50000 },
    { id: 4, name: "Internship Grant", desig: "Trainee", basic: 1500, hra: 0, pf: 0, esi: 0, tax: "Exempt", ctc: 18000 },
];

export default function SalaryStructure() {
    const [searchTerm, setSearchTerm] = useState("");

    return (
        <Layout>
            <div className="space-y-6 pb-10 animate-in fade-in duration-500">
                {/* Header Section */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-6 rounded-2xl border border-[#E5E7EB] shadow-sm relative overflow-hidden gap-6">
                    <div className="absolute top-0 right-0 w-[200px] h-[200px] bg-[#2563EB]/5 rounded-full blur-[60px] pointer-events-none" />
                    <div className="flex items-center gap-4">
                        <div className="p-3 bg-[#2563EB]/10 rounded-2xl border border-[#2563EB]/10">
                            <Settings2 className="h-6 w-6 text-[#2563EB]" />
                        </div>
                        <div>
                            <h1 className="text-2xl font-black text-[#1F2937] tracking-tight uppercase">Compensation Architecture</h1>
                            <p className="text-[#6B7280] mt-0.5 text-sm font-medium">Define and govern global salary protocols and benefit tiers</p>
                        </div>
                    </div>

                    <Dialog>
                        <DialogTrigger asChild>
                            <Button className="bg-[#2563EB] hover:bg-[#1D4ED8] text-[#1F2937] rounded-xl shadow-lg shadow-[#2563EB]/20 font-black text-xs uppercase tracking-widest h-11 px-8 transition-all">
                                <Plus className="mr-2 h-4 w-4" /> Create Profile
                            </Button>
                        </DialogTrigger>
                        <DialogContent className="sm:max-w-[550px] bg-white border-[#E5E7EB] rounded-3xl p-0 overflow-hidden">
                            <div className="p-6 bg-[#F8F6F1] border-b border-[#E5E7EB]">
                                <DialogHeader>
                                    <DialogTitle className="text-xl font-black text-[#1F2937] uppercase tracking-tight">Profile Configuration</DialogTitle>
                                    <CardDescription className="text-[#6B7280] font-medium">Draft a new compensation blueprint for specific roles or tiers</CardDescription>
                                </DialogHeader>
                            </div>
                            <div className="p-8 space-y-6">
                                <div className="space-y-2">
                                    <Label className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Profile Designation</Label>
                                    <Input placeholder="e.g. Senior Engineering Tier" className="h-11 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-sm text-[#1F2937] focus:ring-2 focus:ring-[#2563EB]/20" />
                                </div>
                                <div className="grid grid-cols-2 gap-6">
                                    <div className="space-y-2">
                                        <Label className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Organizational Role</Label>
                                        <Select>
                                            <SelectTrigger className="h-11 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-xs text-[#1F2937]">
                                                <SelectValue placeholder="Assign Role" />
                                            </SelectTrigger>
                                            <SelectContent className="bg-white border-[#E5E7EB] rounded-xl shadow-xl">
                                                <SelectItem value="se">Engineering</SelectItem>
                                                <SelectItem value="hr">Commercial</SelectItem>
                                            </SelectContent>
                                        </Select>
                                    </div>
                                    <div className="space-y-2">
                                        <Label className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Fiscal Regime</Label>
                                        <Select>
                                            <SelectTrigger className="h-11 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-bold text-xs text-[#1F2937]">
                                                <SelectValue placeholder="Audit Protocol" />
                                            </SelectTrigger>
                                            <SelectContent className="bg-white border-[#E5E7EB] rounded-xl shadow-xl">
                                                <SelectItem value="new">Modern Regime</SelectItem>
                                                <SelectItem value="old">Legacy Regime</SelectItem>
                                            </SelectContent>
                                        </Select>
                                    </div>
                                </div>

                                <div className="space-y-2 pt-4 border-t border-[#FFFFFF]">
                                    <Label className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Base Emolument (Basic Pay)</Label>
                                    <div className="relative">
                                        <span className="absolute left-4 top-1/2 -translate-y-1/2 font-black text-[#6B7280]">₹</span>
                                        <Input type="number" placeholder="0.00" className="h-11 pl-8 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-black text-sm text-[#1F2937]" />
                                    </div>
                                </div>

                                <div className="space-y-4 bg-[#F8F6F1]/50 p-5 rounded-2xl border border-[#E5E7EB]">
                                    {[
                                        { label: "House Rent Allowance (HRA)", sub: "Percent of Base", def: 50 },
                                        { label: "Provident Fund (Retirement)", sub: "Statutory 12%", def: 12 },
                                        { label: "State Health Insurance", sub: "Standard 0.75%", def: 0.75 },
                                    ].map((item, idx) => (
                                        <div key={idx} className="flex items-center justify-between group">
                                            <div className="flex flex-col">
                                                <Label className="text-xs font-black text-[#1F2937] uppercase tracking-tight">{item.label}</Label>
                                                <span className="text-[9px] font-bold text-[#6B7280] uppercase tracking-widest">{item.sub}</span>
                                            </div>
                                            <div className="flex items-center gap-4">
                                                <Input className="w-20 h-9 rounded-lg bg-white border-[#E5E7EB] font-black text-xs text-center" type="number" defaultValue={item.def} />
                                                <Switch className="data-[state=checked]:bg-[#2563EB]" />
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            </div>
                            <div className="p-6 bg-[#F8F6F1] border-t border-[#E5E7EB]">
                                <DialogFooter>
                                    <Button className="w-full bg-[#2563EB] hover:bg-[#1D4ED8] text-[#1F2937] rounded-xl h-11 font-black text-xs uppercase tracking-widest shadow-lg shadow-[#2563EB]/20 transition-all">
                                        Authorize & Seal Profile
                                    </Button>
                                </DialogFooter>
                            </div>
                        </DialogContent>
                    </Dialog>
                </div>

                {/* Audit Controls */}
                <div className="flex flex-col md:flex-row gap-4 items-center bg-white p-4 rounded-2xl border border-[#E5E7EB] shadow-sm">
                    <div className="relative w-full md:w-96 group">
                        <Search className="absolute left-4 top-1/2 -translate-y-1/2 h-4 w-4 text-[#6B7280] group-focus-within:text-[#2563EB] transition-colors" />
                        <Input 
                            placeholder="Filter profiles..."
                            className="pl-11 h-11 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] font-medium text-sm focus:ring-2 focus:ring-[#2563EB]/10" 
                            value={searchTerm} 
                            onChange={(e) => setSearchTerm(e.target.value)} 
                        />
                    </div>
                    <Button variant="outline" className="rounded-xl border-[#E5E7EB] text-[#1F2937] font-black text-xs uppercase tracking-widest h-11 px-6 hover:bg-[#F8F6F1] ml-auto transition-all">
                        <Filter className="mr-2 h-4 w-4 text-[#2563EB]" /> Refine View
                    </Button>
                </div>

                {/* Profile Ledger */}
                <Card className="bg-white border-[#E5E7EB] shadow-sm overflow-hidden rounded-2xl">
                    <div className="overflow-x-auto">
                        <Table>
                            <TableHeader className="bg-white/30">
                                <TableRow className="border-b border-[#E5E7EB] hover:bg-transparent">
                                    <TableHead className="pl-6 h-12 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Profile Identity</TableHead>
                                    <TableHead className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Target Designation</TableHead>
                                    <TableHead className="text-right text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Base Emolument</TableHead>
                                    <TableHead className="text-center text-[10px] font-black uppercase tracking-widest text-[#6B7280]">HRA (Prop)</TableHead>
                                    <TableHead className="text-center text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Stat PF</TableHead>
                                    <TableHead className="text-center text-[10px] font-black uppercase tracking-widest text-[#6B7280]">ESI Protocol</TableHead>
                                    <TableHead className="text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Fiscal Regime</TableHead>
                                    <TableHead className="text-right text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Total Annual CTC</TableHead>
                                    <TableHead className="text-center pr-6 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Governance</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {mockStructures.map((c) => (
                                    <TableRow key={c.id} className="border-b border-[#FFFFFF] hover:bg-[#F8F6F1] transition-colors">
                                        <TableCell className="pl-6 py-5">
                                            <div className="flex items-center gap-3">
                                                <div className="h-2 w-2 rounded-full bg-[#2563EB]" />
                                                <div className="font-black text-sm text-[#1F2937] uppercase tracking-tight cursor-pointer hover:text-[#2563EB] transition-colors">{c.name}</div>
                                            </div>
                                        </TableCell>
                                        <TableCell className="text-xs font-bold text-[#6B7280] uppercase tracking-wide">{c.desig}</TableCell>
                                        <TableCell className="text-right text-sm font-black text-[#1F2937] tracking-tight">₹{c.basic.toLocaleString()}</TableCell>
                                        <TableCell className="text-center text-xs font-bold text-[#6B7280]">{c.hra > 0 ? `${c.hra}%` : "—"}</TableCell>
                                        <TableCell className="text-center text-xs font-bold text-[#6B7280]">{c.pf > 0 ? `${c.pf}%` : "—"}</TableCell>
                                        <TableCell className="text-center text-xs font-bold text-[#16A34A]">{c.esi > 0 ? `${c.esi}%` : "—"}</TableCell>
                                        <TableCell>
                                            <Badge variant="outline" className="rounded-xl border-[#E5E7EB] text-[#6B7280] font-black text-[9px] uppercase tracking-widest px-2.5 py-1 bg-[#F8F6F1]">{c.tax}</Badge>
                                        </TableCell>
                                        <TableCell className="text-right text-sm font-black text-[#2563EB] tracking-tight">₹{c.ctc.toLocaleString()}</TableCell>
                                        <TableCell className="text-center pr-6">
                                            <div className="flex justify-center gap-2">
                                                <Button variant="ghost" size="icon" className="h-9 w-9 text-[#6B7280] hover:text-[#2563EB] hover:bg-[#2563EB]/5 rounded-xl transition-all shadow-sm"><Edit className="h-4 w-4" /></Button>
                                                <Button variant="ghost" size="icon" className="h-9 w-9 text-[#6B7280] hover:text-[#16A34A] hover:bg-[#16A34A]/5 rounded-xl transition-all shadow-sm"><Copy className="h-4 w-4" /></Button>
                                                <Button variant="ghost" size="icon" className="h-9 w-9 text-[#6B7280] hover:text-[#DC2626] hover:bg-[#DC2626]/5 rounded-xl transition-all shadow-sm"><Trash2 className="h-4 w-4" /></Button>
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
