import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Search, Download, FileText, CheckCircle2, Clock, History, RefreshCw, IndianRupee, Pencil } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { payslipFromRecord, type PayslipDownloadData } from "@/lib/payslip-download";
import { PayslipEditorDialog } from "@/components/payslip-editor";
import { toast } from "sonner";
import { computeRegister, type RegisterInput } from "@/lib/salary-register-calc";

interface HistoryRecord {
    id: number;
    employee_id: number;
    first_name: string;
    last_name: string;
    department: string;
    month: string;
    basic_salary: number;
    hra: number;
    allowances: number;
    allowance_type: string | null;
    allowance_reason: string | null;
    allowance_manually_updated: boolean;
    pf_deduction: number;
    tds: number;
    deductions: number;
    net_salary: number;
    status: string;
    payment_date: string | null;
    register?: (RegisterInput & { uan?: string; esi_no?: string }) | null;
}
const ALLOWANCE_TYPES = [
    "Performance Bonus",
    "Overtime",
    "Travel",
    "Meal",
    "Internet",
    "Medical",
    "Special Allowance",
];

const statusBadge = (s: string) =>
    s === "Paid"
        ? "bg-[#16A34A]/10 text-[#16A34A] border-[#16A34A]/20"
        : "bg-[#F59E0B]/10 text-[#F59E0B] border-[#F59E0B]/20";

const fmt = (n: number) =>
    new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(n || 0);

/** Salary-register breakdown for a record, or null when no register was saved for that month. */
const registerBreakdown = (r: HistoryRecord) => {
    if (!r.register) return null;
    const c = computeRegister(r.register);
    return { ...c, daysWorked: r.register.days_worked, daysInMonth: r.register.days_in_month };
};

const formatPayPeriod = (month: string) => {
    const match = /^(\d{4})-(\d{2})$/.exec(month || "");
    if (!match) return month || "-";

    const date = new Date(Number(match[1]), Number(match[2]) - 1, 1);
    return Number.isNaN(date.getTime())
        ? month
        : date.toLocaleDateString("en-IN", { month: "short", year: "numeric" });
};

const formatPaymentDate = (value: string | null) => {
    if (!value) return "Not paid";
    const dateOnly = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
    const date = dateOnly
        ? new Date(Number(dateOnly[1]), Number(dateOnly[2]) - 1, Number(dateOnly[3]))
        : new Date(value);
    return Number.isNaN(date.getTime())
        ? "Not paid"
        : date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
};

export default function SalaryHistory() {
    const searchParams = new URLSearchParams(window.location.search);
    const employeeIdFilter = searchParams.get("employeeId");
    const shouldOpenLatestPayslip = searchParams.get("openPayslip") === "latest";
    const [records, setRecords] = useState<HistoryRecord[]>([]);
    const [loading, setLoading] = useState(true);
    const [searchTerm, setSearchTerm] = useState("");
    const [statusFilter, setStatusFilter] = useState("All");
    const [monthFilter, setMonthFilter] = useState("All");
    const [receiptEmp, setReceiptEmp] = useState<HistoryRecord | null>(null);
    const [isReceiptOpen, setIsReceiptOpen] = useState(false);
    const [editEmp, setEditEmp] = useState<HistoryRecord | null>(null);
    const [isEditOpen, setIsEditOpen] = useState(false);
    const [isSavingEdit, setIsSavingEdit] = useState(false);
    const downloadingPayslipId: number | null = null;
    const [slip, setSlip] = useState<PayslipDownloadData | null>(null);
    const [slipOpen, setSlipOpen] = useState(false);
    const [editAllowanceType, setEditAllowanceType] = useState("");
    const [editCustomAllowanceType, setEditCustomAllowanceType] = useState("");
    const [editAllowanceReason, setEditAllowanceReason] = useState("");
    const [editAmounts, setEditAmounts] = useState({
        basic_salary: "",
        hra: "",
        allowances: "",
        pf_deduction: "",
        tds: "",
    });

    const handleReceiptOpenChange = (open: boolean) => {
        setIsReceiptOpen(open);
        if (!open && shouldOpenLatestPayslip) {
            const updatedUrl = new URL(window.location.href);
            updatedUrl.searchParams.delete("openPayslip");
            window.history.replaceState({}, "", `${updatedUrl.pathname}${updatedUrl.search}${updatedUrl.hash}`);
        }
    };

    const openPaidSalaryEdit = (record: HistoryRecord) => {
        setEditEmp(record);
        setEditAmounts({
            basic_salary: String(record.basic_salary ?? 0),
            hra: String(record.hra ?? 0),
            allowances: String(record.allowances ?? 0),
            pf_deduction: String(record.pf_deduction ?? 0),
            tds: String(record.tds ?? 0),
        });
        const savedAllowanceType = record.allowance_type || "";
        setEditAllowanceType(
            savedAllowanceType && !ALLOWANCE_TYPES.includes(savedAllowanceType)
                ? "Other"
                : savedAllowanceType
        );
        setEditCustomAllowanceType(
            savedAllowanceType && !ALLOWANCE_TYPES.includes(savedAllowanceType)
                ? savedAllowanceType
                : ""
        );
        setEditAllowanceReason(record.allowance_reason || "");
        setIsEditOpen(true);
    };

    const editNetSalary = (() => {
        const basic = Number(editAmounts.basic_salary) || 0;
        const hra = Number(editAmounts.hra) || 0;
        const allowances = Number(editAmounts.allowances) || 0;
        const pf = Number(editAmounts.pf_deduction) || 0;
        const tds = Number(editAmounts.tds) || 0;
        return basic + hra + allowances - pf - tds;
    })();

    const handleSavePaidSalary = async () => {
        if (!editEmp) return;
        const payload = Object.fromEntries(
            Object.entries(editAmounts).map(([key, value]) => [key, Number(value)])
        ) as Record<keyof typeof editAmounts, number>;
        const hasInvalidAmount = Object.values(editAmounts).some((value) => value.trim() === "") ||
            Object.values(payload).some((value) => !Number.isFinite(value) || value < 0);
        if (hasInvalidAmount) {
            toast.error("Enter valid non-negative salary amounts.");
            return;
        }
        const resolvedAllowanceType = editAllowanceType === "Other"
            ? editCustomAllowanceType.trim()
            : editAllowanceType.trim();
        if (payload.allowances > 0 && (!resolvedAllowanceType || !editAllowanceReason.trim())) {
            toast.error("Select the allowance type and enter the admin reason.");
            return;
        }

        setIsSavingEdit(true);
        try {
            const response = await fetchWithAuth(`/api/admin/payroll/${editEmp.id}/set-salary`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    ...payload,
                    allowance_type: payload.allowances > 0 ? resolvedAllowanceType : "",
                    allowance_reason: payload.allowances > 0 ? editAllowanceReason.trim() : "",
                }),
            });
            const result = await response.json();
            if (!response.ok || !result.success) {
                toast.error(result.message || "Failed to update paid salary.");
                return;
            }
            toast.success("Paid salary and payslip updated successfully.");
            setIsEditOpen(false);
            setEditEmp(null);
            await fetchHistory();
        } catch (error) {
            console.error("Failed to update paid salary", error);
            toast.error("Unable to update the paid salary.");
        } finally {
            setIsSavingEdit(false);
        }
    };

    const fetchHistory = async () => {
        setLoading(true);
        try {
            const res = await fetchWithAuth("/api/admin/payroll/history");
            const data = await res.json();
            if (data.success && data.data) {
                setRecords(data.data);
                if (employeeIdFilter && shouldOpenLatestPayslip) {
                    const latestPayslip = [...(data.data as HistoryRecord[])]
                        .filter((record) => String(record.employee_id) === employeeIdFilter)
                        .sort((a, b) => {
                            const monthOrder = String(b.month).localeCompare(String(a.month));
                            return monthOrder !== 0 ? monthOrder : b.id - a.id;
                        })[0];

                    if (latestPayslip) {
                        setReceiptEmp(latestPayslip);
                        setIsReceiptOpen(true);
                    } else {
                        toast.info("No payslip is available for this employee yet.");
                    }
                }
            } else {
                setRecords([]);
            }
        } catch (err) {
            console.error("Failed to load history", err);
            setRecords([]);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { fetchHistory(); }, []);

    // Unique months for filter
    const months = ["All", ...Array.from(new Set(records.map((r) => r.month))).sort().reverse()];

    const filtered = records.filter((r) => {
        const name = `${r.first_name} ${r.last_name}`.toLowerCase();
        const matchEmployee = !employeeIdFilter || String(r.employee_id) === employeeIdFilter;
        const matchSearch = name.includes(searchTerm.toLowerCase()) ||
            String(r.employee_id).includes(searchTerm);
        const matchStatus = statusFilter === "All" || r.status === statusFilter;
        const matchMonth = monthFilter === "All" || r.month === monthFilter;
        return matchEmployee && matchSearch && matchStatus && matchMonth;
    });

    /** Opens the editable payslip (review, change any line, then print or save as PDF). */
    const handleDownloadPayslip = async (record: HistoryRecord) => {
        setSlip(payslipFromRecord(record as any, `${record.first_name} ${record.last_name}`.trim(), record.department || "Staff"));
        setSlipOpen(true);
    };


    const handleExportCSV = () => {
        if (filtered.length === 0) { toast.info("No records to export"); return; }
        const headers = ["#", "Name", "Department", "Month", "Basic", "Allowances", "Allowance Type", "Allowance Reason", "Net Salary", "Status", "Payment Date"];
        const rows = filtered.map((r) => [
            r.employee_id,
            `"${r.first_name} ${r.last_name}"`,
            `"${r.department || ""}"`,
            r.month,
            r.basic_salary,
            r.allowances,
            `"${String(r.allowance_type || "").replace(/"/g, '""')}"`,
            `"${String(r.allowance_reason || "").replace(/"/g, '""')}"`,
            r.net_salary,
            r.status,
            r.payment_date ? new Date(r.payment_date).toLocaleDateString("en-IN") : "N/A",
        ]);
        const csv = [headers, ...rows].map((row) => row.join(",")).join("\n");
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
        a.download = `Payroll_History.csv`;
        a.click();
        toast.success("CSV exported!");
    };

    return (
        <Layout>
            <div className="salary-history-page space-y-6 pb-10">
                {/* Header */}
                <div className="salary-history-header flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-5 sm:p-6 rounded-2xl border border-[#E5E7EB] shadow-sm gap-4 relative overflow-hidden">
                    <div className="absolute top-0 right-0 w-[250px] h-[250px] bg-[#2456E5]/5 rounded-full blur-[60px] pointer-events-none" />
                    <div className="flex min-w-0 items-center gap-4">
                        <div className="p-3 bg-[#2456E5]/10 rounded-2xl border border-[#2456E5]/10">
                            <History className="h-6 w-6 text-[#2456E5]" />
                        </div>
                        <div className="min-w-0">
                            <h1 className="text-2xl font-black text-[#1F2937] tracking-tight uppercase">Salary Paid History</h1>
                            <p className="text-[#6B7280] mt-0.5 text-sm font-medium">Verified payroll disbursements and payment receipts</p>
                        </div>
                    </div>
                    <div className="salary-history-header-actions flex w-full flex-wrap gap-3 md:w-auto md:justify-end">
                        <Button onClick={fetchHistory} variant="outline" className="salary-history-header-action rounded-xl h-11 px-4 font-bold border-[#E5E7EB]">
                            <History className="h-4 w-4 mr-2" /> Refresh
                        </Button>
                        <Button onClick={handleExportCSV} className="salary-history-header-action bg-[#2456E5] hover:bg-[#1C44C2] text-white rounded-xl h-11 px-6 font-bold shadow-lg">
                            <Download className="mr-2 h-4 w-4" /> Export CSV
                        </Button>
                    </div>
                </div>

                {/* Filter Bar */}
                <div className="salary-history-filters flex flex-wrap gap-3 items-center bg-white p-5 rounded-2xl border border-[#E5E7EB] shadow-sm">
                    <div className="salary-history-search-field relative w-full sm:w-64">
                        <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-[#6B7280]" />
                        <Input
                            placeholder="Search name or ID"
                            className="pl-10 rounded-xl h-11 bg-white border-[#E5E7EB] font-medium text-sm"
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                        />
                    </div>
                    <Select value={monthFilter} onValueChange={setMonthFilter}>
                        <SelectTrigger className="salary-history-filter-select w-full sm:w-40 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] text-sm font-bold h-11">
                            <SelectValue placeholder="All Months" />
                        </SelectTrigger>
                        <SelectContent className="rounded-xl bg-white text-[#1F2937] border-[#E5E7EB] shadow-lg opacity-100">
                            {months.map((m) => (
                                <SelectItem key={m} value={m}>{m === "All" ? "All Months" : formatPayPeriod(m)}</SelectItem>
                            ))}
                        </SelectContent>
                    </Select>
                    <Select value={statusFilter} onValueChange={setStatusFilter}>
                        <SelectTrigger className="salary-history-filter-select w-full sm:w-36 rounded-xl bg-[#F8F6F1] border-[#E5E7EB] text-sm font-bold h-11">
                            <SelectValue placeholder="All Status" />
                        </SelectTrigger>
                        <SelectContent className="rounded-xl bg-white text-[#1F2937] border-[#E5E7EB] shadow-lg opacity-100">
                            <SelectItem value="All">All Status</SelectItem>
                            <SelectItem value="Paid">Paid</SelectItem>
                            <SelectItem value="Pending">Pending</SelectItem>
                        </SelectContent>
                    </Select>
                    {filtered.length > 0 && (
                        <span className="text-xs text-[#6B7280] font-bold ml-auto">{filtered.length} record{filtered.length !== 1 ? "s" : ""}</span>
                    )}
                </div>

                {/* Table */}
                <Card className="bg-white border-[#E5E7EB] shadow-sm overflow-hidden rounded-2xl">
                    <div className="overflow-x-auto">
                        <Table className="payroll-history-table">
                            <TableHeader>
                                <TableRow className="border-b border-[#E5E7EB] hover:bg-transparent">
                                    <TableHead className="py-4 px-5 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">Employee</TableHead>
                                    <TableHead className="py-4 px-4 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-center">Pay Period</TableHead>
                                    <TableHead className="py-4 px-4 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-right">Basic Salary</TableHead>
                                    <TableHead className="py-4 px-4 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-right">Net Payout</TableHead>
                                    <TableHead className="py-4 px-4 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-center">Paid On</TableHead>
                                    <TableHead className="py-4 px-4 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-center">Status</TableHead>
                                    <TableHead className="py-4 px-4 text-[10px] font-black uppercase tracking-widest text-[#6B7280] text-center">Actions</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {loading ? (
                                    <TableRow>
                                        <TableCell colSpan={7} className="text-center py-12 text-[#6B7280]">
                                            <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 opacity-40" />
                                            <p className="text-sm font-bold opacity-50">Loading records...</p>
                                        </TableCell>
                                    </TableRow>
                                ) : filtered.length === 0 ? (
                                    <TableRow>
                                        <TableCell colSpan={7} className="text-center py-16 text-[#6B7280]">
                                            <IndianRupee className="w-10 h-10 opacity-20 mx-auto mb-3" />
                                            <p className="font-bold uppercase tracking-widest text-sm opacity-50">No payroll history found</p>
                                            <p className="text-xs opacity-40 mt-1">Generate payroll records from the Payments page first.</p>
                                        </TableCell>
                                    </TableRow>
                                ) : (
                                    filtered.map((r) => (
                                        <TableRow key={r.id} className="border-b border-[#F8F6F1] hover:bg-[#F8F6F1] transition-colors">
                                            <TableCell className="py-4 px-5">
                                                <div className="salary-history-employee flex min-w-0 items-center gap-3">
                                                    <Avatar className="h-9 w-9 border border-[#E5E7EB]">
                                                        <AvatarFallback className="bg-[#2456E5]/10 text-[#2456E5] text-[10px] font-black uppercase">
                                                            {r.first_name?.[0]}{r.last_name?.[0]}
                                                        </AvatarFallback>
                                                    </Avatar>
                                                    <div className="min-w-0">
                                                        <div className="truncate font-black text-sm text-[#1F2937] uppercase tracking-tight">{r.first_name} {r.last_name}</div>
                                                        <div className="truncate text-[10px] text-[#6B7280] font-bold">#{r.employee_id} · {r.department || "Department not set"}</div>
                                                    </div>
                                                </div>
                                            </TableCell>
                                            <TableCell className="py-4 px-4 text-xs text-[#1F2937] font-bold text-center">{formatPayPeriod(r.month)}</TableCell>
                                            <TableCell className="py-4 px-4 text-sm text-[#6B7280] font-bold text-right">{fmt(r.basic_salary)}</TableCell>
                                            <TableCell className="py-4 px-4 text-sm font-black text-emerald-700 text-right">{fmt(r.net_salary)}</TableCell>
                                            <TableCell className="py-4 px-4 text-xs text-[#6B7280] font-bold text-center">
                                                {formatPaymentDate(r.payment_date)}
                                            </TableCell>
                                            <TableCell className="py-4 px-4 text-center">
                                                <Badge variant="outline" className={`salary-history-status rounded-xl px-2.5 py-0.5 font-black text-[9px] uppercase tracking-widest border inline-flex items-center gap-1 ${statusBadge(r.status)}`}>
                                                    {r.status === "Paid" ? <CheckCircle2 className="w-3 h-3" /> : <Clock className="w-3 h-3" />}
                                                    {r.status}
                                                </Badge>
                                            </TableCell>
                                            <TableCell className="py-4 px-4 text-center">
                                                <div className="flex justify-center gap-2">
                                                    {r.status === "Paid" && (
                                                        <Button
                                                            onClick={() => handleDownloadPayslip(r)}
                                                            variant="ghost"
                                                            size="icon"
                                                            className="salary-history-icon-action h-8 w-8 text-[#6B7280] hover:text-amber-700 hover:bg-amber-50 rounded-xl border border-transparent hover:border-amber-200"
                                                            title="Edit payslip"
                                                            aria-label={`Edit paid salary for ${r.first_name} ${r.last_name}`}
                                                        >
                                                            <Pencil className="h-3.5 w-3.5" />
                                                        </Button>
                                                    )}
                                                    <Button
                                                        onClick={() => handleDownloadPayslip(r)}
                                                        disabled={downloadingPayslipId !== null}
                                                        variant="ghost"
                                                        size="icon"
                                                        className="salary-history-icon-action h-8 w-8 text-[#6B7280] hover:text-[#2456E5] hover:bg-[#2456E5]/5 rounded-xl border border-transparent hover:border-[#2456E5]/20"
                                                        title="Download Payslip"
                                                        aria-label={`Download payslip for ${r.first_name} ${r.last_name}`}
                                                    >
                                                        {downloadingPayslipId === r.id
                                                            ? <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                                                            : <Download className="h-3.5 w-3.5" />}
                                                    </Button>
                                                    <Button
                                                        onClick={() => { setReceiptEmp(r); setIsReceiptOpen(true); }}
                                                        variant="ghost"
                                                        size="icon"
                                                        className="salary-history-icon-action h-8 w-8 text-[#6B7280] hover:text-[#1F2937] hover:bg-white rounded-xl border border-transparent hover:border-[#E5E7EB]"
                                                        title="View Receipt"
                                                    >
                                                        <FileText className="h-3.5 w-3.5" />
                                                    </Button>
                                                </div>
                                            </TableCell>
                                        </TableRow>
                                    ))
                                )}
                            </TableBody>
                        </Table>
                    </div>
                </Card>
            </div>

            <PayslipEditorDialog open={slipOpen} onClose={() => setSlipOpen(false)} initial={slip} />

            {/* Edit Paid Salary Dialog (kept for reference; paid payroll is locked) */}
            {editEmp && (
                <Dialog open={isEditOpen} onOpenChange={setIsEditOpen}>
                    <DialogContent className="bg-white text-[#1F2937] sm:max-w-lg rounded-3xl shadow-xl border-[#E5E7EB]">
                        <DialogHeader>
                            <DialogTitle className="flex items-center gap-2 text-xl font-black">
                                <Pencil className="h-5 w-5 text-amber-600" /> Edit Paid Salary
                            </DialogTitle>
                            <DialogDescription className="text-[#6B7280]">
                                {editEmp.first_name} {editEmp.last_name} · {formatPayPeriod(editEmp.month)}. Changes update the employee’s payslip.
                            </DialogDescription>
                        </DialogHeader>
                        <div className="grid grid-cols-1 gap-4 py-3 sm:grid-cols-2">
                            {[
                                { key: "basic_salary", label: "Basic Salary" },
                                { key: "hra", label: "HRA" },
                                { key: "allowances", label: "Allowances" },
                                { key: "pf_deduction", label: "PF Deduction" },
                                { key: "tds", label: "TDS" },
                            ].map(({ key, label }) => (
                                <label key={key} className="space-y-2">
                                    <span className="text-xs font-black uppercase tracking-wide text-[#6B7280]">{label}</span>
                                    <Input
                                        type="number"
                                        min="0"
                                        step="0.01"
                                        value={editAmounts[key as keyof typeof editAmounts]}
                                        onChange={(event) => setEditAmounts((current) => ({
                                            ...current,
                                            [key]: event.target.value,
                                        }))}
                                        className="h-11 bg-white"
                                    />
                                </label>
                            ))}
                            <div className="space-y-2">
                                <span className="text-xs font-black uppercase tracking-wide text-[#6B7280]">Allowance Type</span>
                                <Select value={editAllowanceType} onValueChange={setEditAllowanceType}>
                                    <SelectTrigger className="h-11 bg-white">
                                        <SelectValue placeholder="Select allowance type" />
                                    </SelectTrigger>
                                    <SelectContent className="bg-white">
                                        {[...ALLOWANCE_TYPES, "Other"].map((type) => (
                                            <SelectItem key={type} value={type}>{type}</SelectItem>
                                        ))}
                                    </SelectContent>
                                </Select>
                                {editAllowanceType === "Other" && (
                                    <Input
                                        value={editCustomAllowanceType}
                                        onChange={(event) => setEditCustomAllowanceType(event.target.value)}
                                        maxLength={100}
                                        placeholder="Enter custom allowance type"
                                        className="mt-2 h-11 bg-white"
                                        autoFocus
                                    />
                                )}
                            </div>
                            <label className="space-y-2">
                                <span className="text-xs font-black uppercase tracking-wide text-[#6B7280]">Admin Reason</span>
                                <Input
                                    value={editAllowanceReason}
                                    onChange={(event) => setEditAllowanceReason(event.target.value)}
                                    maxLength={500}
                                    placeholder="Why was this allowance added or changed?"
                                    className="h-11 bg-white"
                                />
                            </label>
                            <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 sm:col-span-2">
                                <p className="text-xs font-black uppercase tracking-widest text-emerald-700">Revised Net Salary</p>
                                <p className="mt-1 text-3xl font-black text-emerald-700">{fmt(editNetSalary)}</p>
                            </div>
                        </div>
                        <DialogFooter className="gap-2">
                            <Button variant="outline" onClick={() => setIsEditOpen(false)} disabled={isSavingEdit}>
                                Cancel
                            </Button>
                            <Button onClick={handleSavePaidSalary} disabled={isSavingEdit} className="bg-amber-600 text-white hover:bg-amber-700">
                                {isSavingEdit ? "Saving..." : "Save Paid Salary"}
                            </Button>
                        </DialogFooter>
                    </DialogContent>
                </Dialog>
            )}

            {/* Receipt Dialog */}
            {receiptEmp && (
                <Dialog open={isReceiptOpen} onOpenChange={handleReceiptOpenChange}>
                    <DialogContent className="bg-white text-[#1F2937] sm:max-w-md rounded-3xl shadow-xl overflow-hidden p-0 border-[#E5E7EB]">
                        <div className="bg-[#F8F6F1] p-6 border-b border-[#E5E7EB]">
                            <DialogHeader>
                                <DialogTitle className="text-xl font-black text-[#1F2937] tracking-tight uppercase flex items-center gap-2">
                                    <FileText className="h-5 w-5 text-[#2456E5]" /> Salary Voucher
                                </DialogTitle>
                                <DialogDescription className="text-[#6B7280] font-medium">
                                    {receiptEmp.first_name} {receiptEmp.last_name} — {formatPayPeriod(receiptEmp.month)}
                                </DialogDescription>
                            </DialogHeader>
                        </div>
                        {(() => {
                            const reg = registerBreakdown(receiptEmp);
                            const paid = receiptEmp.status === "Paid";
                            const net = reg ? reg.net : receiptEmp.net_salary;
                            const lines: { label: string; val: string; sign?: "+" | "-" }[] = reg ? [
                                { label: "Days worked", val: `${reg.daysWorked} of ${reg.daysInMonth}` },
                                { label: "Basic", val: fmt(reg.basic) },
                                { label: "DA", val: fmt(reg.da) },
                                { label: "HRA", val: fmt(reg.hra) },
                                { label: "Gross wages", val: fmt(reg.gross) },
                                { label: "EPF (employee)", val: fmt(reg.epf_ee), sign: "-" },
                                ...(reg.esi_ee > 0 ? [{ label: "ESI (employee)", val: fmt(reg.esi_ee), sign: "-" as const }] : []),
                                { label: "Total deductions", val: fmt(reg.total_ded) },
                            ] : [
                                { label: "Basic Salary", val: fmt(receiptEmp.basic_salary) },
                                { label: "Allowances", val: fmt(receiptEmp.allowances) },
                                ...(receiptEmp.allowances > 0 ? [
                                    { label: "Allowance Type", val: receiptEmp.allowance_type || "Not specified" },
                                ] : []),
                            ];
                            return (
                                <div className="p-6 space-y-2">
                                    <div className="flex items-center justify-between pb-2">
                                        <span className="text-xs font-bold text-[#6B7280]">#{receiptEmp.employee_id} · {receiptEmp.department || "-"}</span>
                                        <span className={`rounded-full border px-2.5 py-0.5 text-[10px] font-black uppercase tracking-widest ${statusBadge(receiptEmp.status)}`}>
                                            {paid ? `Paid ${formatPaymentDate(receiptEmp.payment_date)}` : "Not paid yet"}
                                        </span>
                                    </div>
                                    {lines.map((row) => (
                                        <div key={row.label} className="flex justify-between border-b border-[#F8F6F1] pb-2 last:border-0">
                                            <span className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest">{row.label}</span>
                                            <span className="text-sm font-bold text-[#1F2937]">{row.sign === "-" ? "− " : ""}{row.val}</span>
                                        </div>
                                    ))}
                                    {!reg && <p className="text-[11px] text-[#6B7280]">No salary register saved for this month — showing payroll amounts.</p>}
                                    <div className="mt-3 p-5 bg-emerald-50 rounded-2xl flex justify-between items-center border border-emerald-100">
                                        <span className="text-[10px] font-black text-emerald-700 uppercase tracking-widest">{paid ? "Net Paid" : "Net Payable"}</span>
                                        <span className="text-3xl font-black text-emerald-700">{fmt(net)}</span>
                                    </div>
                                </div>
                            );
                        })()}
                        <DialogFooter className="p-6 bg-[#F8F6F1]/50 border-t border-[#E5E7EB] gap-3">
                            <Button variant="ghost" onClick={() => setIsReceiptOpen(false)} className="rounded-xl font-black text-xs uppercase tracking-widest px-6 text-[#6B7280]">
                                Close
                            </Button>
                            <Button
                                onClick={() => handleDownloadPayslip(receiptEmp)}
                                disabled={downloadingPayslipId !== null}
                                className="bg-[#2456E5] text-white hover:bg-[#1C44C2] rounded-xl font-black text-xs uppercase tracking-widest px-6 shadow-sm disabled:cursor-wait"
                            >
                                {downloadingPayslipId === receiptEmp.id
                                    ? <><RefreshCw className="mr-2 h-4 w-4 animate-spin" /> Preparing PDF...</>
                                    : <><Download className="mr-2 h-4 w-4" /> Download Payslip</>}
                            </Button>
                        </DialogFooter>
                    </DialogContent>
                </Dialog>
            )}
        </Layout>
    );
}
