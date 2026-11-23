import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { FileDown, CheckCircle, RefreshCcw, Pencil, IndianRupee, Search, CalendarDays } from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";

/** Today as the date input expects it (local calendar day, never UTC-shifted). */
const todayValue = () => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

interface PayrollRecord {
    id: number;
    employee_id: number;
    employee_number?: number;
    first_name: string;
    last_name: string;
    department: string;
    month: string;
    basic_salary: number;
    allowances: number;
    allowance_type: string | null;
    allowance_reason: string | null;
    allowance_manually_updated: boolean;
    deductions: number;
    net_salary: number;
    status: string;
    payment_date: string | null;
    upi_id: string | null;
}

interface PayrollSummary {
    total_payroll: number;
    paid_count: number;
    pending_count: number;
    total_deductions: number;
    net_payroll: number;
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

export default function EmployeePayments() {
    const [month, setMonth] = useState(() => {
        const d = new Date();
        return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
    });

    const [records, setRecords] = useState<PayrollRecord[]>([]);
    const [summary, setSummary] = useState<PayrollSummary>({
        total_payroll: 0,
        paid_count: 0,
        pending_count: 0,
        total_deductions: 0,
        net_payroll: 0,
    });

    const [loading, setLoading] = useState(true);
    const [generationNotice, setGenerationNotice] = useState("");
    const [searchTerm, setSearchTerm] = useState("");
    const [statusFilter, setStatusFilter] = useState("All");

    /* ─── Edit Salary Modal ─── */
    const [editModalOpen, setEditModalOpen] = useState(false);
    const [editRecord, setEditRecord] = useState<PayrollRecord | null>(null);
    const [editBasic, setEditBasic] = useState("");
    const [editAllowances, setEditAllowances] = useState("");
    const [editAllowanceType, setEditAllowanceType] = useState("");
    const [editCustomAllowanceType, setEditCustomAllowanceType] = useState("");
    const [editAllowanceReason, setEditAllowanceReason] = useState("");
    const [isSaving, setIsSaving] = useState(false);

    /* ─── Pay Confirm Modal ─── */
    const [payModalOpen, setPayModalOpen] = useState(false);
    const [payRecord, setPayRecord] = useState<PayrollRecord | null>(null);
    const [payDate, setPayDate] = useState("");
    const [isPaying, setIsPaying] = useState(false);

    /* ─── Payment Date Modal ─── */
    const [dateModalOpen, setDateModalOpen] = useState(false);
    const [dateRecord, setDateRecord] = useState<PayrollRecord | null>(null);
    const [editDateValue, setEditDateValue] = useState("");
    const [isSavingDate, setIsSavingDate] = useState(false);

    const fetchData = async () => {
        setLoading(true);
        try {
            const [sumRes, recRes] = await Promise.all([
                fetchWithAuth(`/api/admin/payroll/summary?month=${month}`),
                fetchWithAuth(`/api/admin/payroll?month=${month}`),
            ]);
            const sumData = await sumRes.json();
            const recData = await recRes.json();

            if (sumData.success && sumData.data) setSummary(sumData.data);
            if (recData.success && recData.data) setRecords(recData.data);
            else setRecords([]);
        } catch (err) {
            console.error("Failed to load payroll data", err);
            setRecords([]);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        fetchData();
    }, [month]);

    /* ── Generate payroll records for the month ── */
    const handleGenerate = async () => {
        try {
            const res = await fetchWithAuth("/api/admin/payroll/generate", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ month }),
            });
            const data = await res.json();
            if (data.success) {
                if (Number(data.count || 0) > 0) {
                    setGenerationNotice("");
                    toast.success(data.message || "Payroll generated!");
                } else {
                    const message = data.message || "No new payroll records were generated.";
                    setGenerationNotice(message);
                    toast.warning(message);
                }
                fetchData();
            } else {
                toast.error(data.message || "Failed to generate payroll");
            }
        } catch (err) {
            toast.error("Error generating payroll");
        }
    };

    /* ── Edit Salary Modal handlers ── */
    const openEditModal = (record: PayrollRecord) => {
        setEditRecord(record);
        setEditBasic(String(record.basic_salary ?? 0));
        setEditAllowances(String(record.allowances ?? 0));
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
        setEditModalOpen(true);
    };

    const handleSaveSalary = async () => {
        if (!editRecord) return;
        const basicSalary = Number(editBasic);
        const allowances = Number(editAllowances);
        if (
            editBasic.trim() === "" ||
            editAllowances.trim() === "" ||
            !Number.isFinite(basicSalary) ||
            !Number.isFinite(allowances) ||
            basicSalary < 0 ||
            allowances < 0
        ) {
            toast.error("Enter valid non-negative amounts for basic salary and allowances");
            return;
        }
        const resolvedAllowanceType = editAllowanceType === "Other"
            ? editCustomAllowanceType.trim()
            : editAllowanceType.trim();
        if (allowances > 0 && (!resolvedAllowanceType || !editAllowanceReason.trim())) {
            toast.error("Select the allowance type and enter the admin reason");
            return;
        }
        setIsSaving(true);
        try {
            const payload = {
                basic_salary: basicSalary,
                allowances,
                hra: Number((editRecord as any).hra || 0),
                pf_deduction: Number((editRecord as any).pf_deduction || 0),
                tds: Number((editRecord as any).tds || 0),
                allowance_type: allowances > 0 ? resolvedAllowanceType : "",
                allowance_reason: allowances > 0 ? editAllowanceReason.trim() : ""
            };
            const res = await fetchWithAuth(`/api/admin/payroll/${editRecord.id}/set-salary`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await res.json();
            if (data.success) {
                toast.success(
                    editRecord.status === "Paid"
                        ? "Paid salary adjusted. The employee's salary page and payslip are updated."
                        : "Salary updated successfully!"
                );
                setEditModalOpen(false);
                fetchData();
            } else {
                toast.error(data.message || "Failed to update salary");
            }
        } catch {
            toast.error("Error saving salary");
        } finally {
            setIsSaving(false);
        }
    };

    /* ── Pay Now Modal handlers ── */
    const openPayModal = (record: PayrollRecord) => {
        setPayRecord(record);
        setPayDate(todayValue());
        setPayModalOpen(true);
    };

    const handleConfirmPayment = async () => {
        if (!payRecord) return;
        if (!payDate) {
            toast.error("Choose the payment date before confirming.");
            return;
        }
        if (payDate > todayValue()) {
            toast.error("The payment date cannot be in the future.");
            return;
        }
        setIsPaying(true);
        try {
            const res = await fetchWithAuth(`/api/admin/payroll/process/${payRecord.id}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ payment_date: payDate }),
            });
            const data = await res.json();
            if (data.success) {
                setRecords((prev) =>
                    prev.map((r) =>
                        r.id === payRecord.id
                            ? { ...r, status: "Paid", payment_date: data.payment_date }
                            : r
                    )
                );
                setSummary((prev) => ({
                    ...prev,
                    paid_count: prev.paid_count + 1,
                    pending_count: Math.max(0, prev.pending_count - 1),
                }));
                toast.success(`Payment marked for ${payRecord.first_name} ${payRecord.last_name}!`);
                setPayModalOpen(false);
            } else {
                toast.error(data.message || (data.code === "INVALID_PAYMENT_DATE" ? "Invalid payment date." : "Payment failed"));
            }
        } catch {
            toast.error("Error processing payment");
        } finally {
            setIsPaying(false);
        }
    };

    /* ── Correct the recorded payment date ── */
    const openDateModal = (record: PayrollRecord) => {
        setDateRecord(record);
        setEditDateValue(record.payment_date ? String(record.payment_date).slice(0, 10) : todayValue());
        setDateModalOpen(true);
    };

    const handleSavePaymentDate = async () => {
        if (!dateRecord) return;
        if (!editDateValue) {
            toast.error("Choose the payment date before saving.");
            return;
        }
        if (editDateValue > todayValue()) {
            toast.error("The payment date cannot be in the future.");
            return;
        }
        setIsSavingDate(true);
        try {
            const res = await fetchWithAuth(`/api/admin/payroll/${dateRecord.id}/payment-date`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ payment_date: editDateValue }),
            });
            const data = await res.json();
            if (data.success) {
                setRecords((prev) =>
                    prev.map((r) => (r.id === dateRecord.id ? { ...r, payment_date: data.payment_date } : r))
                );
                toast.success(`Payment date updated for ${dateRecord.first_name} ${dateRecord.last_name}.`);
                setDateModalOpen(false);
            } else {
                toast.error(data.message || (data.code === "INVALID_PAYMENT_DATE" ? "Invalid payment date." : "Failed to update payment date"));
            }
        } catch {
            toast.error("Error updating the payment date");
        } finally {
            setIsSavingDate(false);
        }
    };

    /* ── Process All ── */
    const handleProcessAll = async () => {
        if (!confirm("Mark ALL pending payments as Paid?")) return;
        try {
            const res = await fetchWithAuth("/api/admin/payroll/process-all", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ month }),
            });
            const data = await res.json();
            if (data.success) {
                toast.success(`${data.count} payments processed!`);
                fetchData();
            }
        } catch {
            toast.error("Error processing payments");
        }
    };

    /* ── Download CSV ── */
    const handleDownloadReport = () => {
        if (filteredRecords.length === 0) { toast.info("No records to download"); return; }
        const headers = ["Employee ID", "Name", "Department", "Basic", "Allowances", "Deductions", "Net Salary", "Status", "Payment Date"];
        const rows = filteredRecords.map((r) => [
            r.employee_number ?? r.employee_id,
            `"${r.first_name} ${r.last_name}"`,
            `"${r.department || ""}"`,
            r.basic_salary,
            r.allowances,
            r.deductions,
            r.net_salary,
            r.status,
            r.payment_date ? new Date(r.payment_date).toLocaleDateString("en-IN") : "N/A",
        ]);
        const csv = [headers, ...rows].map((r) => r.join(",")).join("\n");
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
        a.download = `Payroll_${month}.csv`;
        a.click();
    };

    /* ── Filtering ── */
    const filteredRecords = records.filter((r) => {
        const name = `${r.first_name} ${r.last_name}`.toLowerCase();
        const matchSearch = name.includes(searchTerm.toLowerCase());
        const matchStatus = statusFilter === "All" || r.status === statusFilter;
        return matchSearch && matchStatus;
    });

    const fmt = (n: number) =>
        new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(n || 0);

    /* ── Computed net for edit preview ── */
    const previewNet = (Number(editBasic) || 0) + (Number(editAllowances) || 0) + Number((editRecord as any)?.hra || 0) - Number(editRecord?.deductions || 0);

    return (
        <Layout>
            <div className="employee-payments-page min-w-0 space-y-5 pb-16">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                    <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Payroll Management</h1>
                    <p className="text-slate-500 mt-0.5 text-xs">Configure compensation structures, verify payouts, and manage monthly salary runs.</p>
                </div>
            </div>

            {/* KPI CARDS */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <Card onClick={() => setStatusFilter("All")} className="border border-slate-200/90 bg-white cursor-pointer hover:border-slate-300 hover:shadow-sm transition-all rounded-xl shadow-xs">
                    <CardContent className="p-5 flex items-center gap-4">
                        <div className="h-10 w-10 rounded-lg bg-blue-50 text-blue-600 border border-blue-100 flex items-center justify-center shrink-0">
                            <IndianRupee className="w-5 h-5" />
                        </div>
                        <div>
                            <p className="text-xs font-medium text-slate-500">Total Payroll</p>
                            <h3 className="text-2xl font-bold text-slate-900 tabular-nums mt-0.5">{fmt(summary.total_payroll)}</h3>
                        </div>
                    </CardContent>
                </Card>
                <Card onClick={() => setStatusFilter("Paid")} className="border border-slate-200/90 bg-white cursor-pointer hover:border-emerald-300 hover:shadow-sm transition-all rounded-xl shadow-xs">
                    <CardContent className="p-5 flex items-center gap-4">
                        <div className="h-10 w-10 rounded-lg bg-emerald-50 text-emerald-600 border border-emerald-100 flex items-center justify-center shrink-0">
                            <CheckCircle className="w-5 h-5" />
                        </div>
                        <div>
                            <p className="text-xs font-medium text-slate-500">Disbursed (Paid)</p>
                            <h3 className="text-2xl font-bold text-slate-900 tabular-nums mt-0.5">{summary.paid_count}</h3>
                        </div>
                    </CardContent>
                </Card>
                <Card onClick={() => setStatusFilter("Pending")} className="border border-slate-200/90 bg-white cursor-pointer hover:border-amber-300 hover:shadow-sm transition-all rounded-xl shadow-xs">
                    <CardContent className="p-5 flex items-center gap-4">
                        <div className="h-10 w-10 rounded-lg bg-amber-50 text-amber-600 border border-amber-100 flex items-center justify-center shrink-0">
                            <RefreshCcw className="w-5 h-5" />
                        </div>
                        <div>
                            <p className="text-xs font-medium text-slate-500">Pending Approval</p>
                            <h3 className="text-2xl font-bold text-slate-900 tabular-nums mt-0.5">{summary.pending_count}</h3>
                        </div>
                    </CardContent>
                </Card>
            </div>

            {/* CONTROL BAR */}
            <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl">
                <CardContent className="p-4 sm:p-5">
                    <div className="flex flex-col items-stretch gap-2.5 lg:flex-row lg:flex-nowrap lg:items-center">
                        <Input type="month" value={month} onChange={(e) => setMonth(e.target.value)} className="h-9 text-xs bg-white border-slate-200 rounded-lg w-full lg:w-44 lg:shrink-0" />
                        <Button onClick={handleGenerate} className="h-9 text-xs bg-blue-600 text-white hover:bg-blue-700 font-medium rounded-lg shadow-xs w-full whitespace-nowrap lg:w-auto">
                            <RefreshCcw className="w-3.5 h-3.5 mr-1.5" /> Generate Records
                        </Button>
                        <Button onClick={handleProcessAll} className="h-9 text-xs bg-emerald-600 text-white hover:bg-emerald-700 font-medium rounded-lg shadow-xs w-full whitespace-nowrap lg:w-auto">
                            <CheckCircle className="w-3.5 h-3.5 mr-1.5" /> Pay All Pending
                        </Button>
                        <Button onClick={handleDownloadReport} variant="outline" className="h-9 text-xs border-slate-200 text-slate-700 hover:bg-slate-50 rounded-lg w-full whitespace-nowrap lg:w-auto">
                            <FileDown className="w-3.5 h-3.5 mr-1.5" /> Export CSV
                        </Button>
                    </div>
                </CardContent>
            </Card>

            {/* SALARY TABLE */}
            <Card className="salary-records-card bg-white border-slate-200/90 shadow-xs rounded-xl mb-24 overflow-hidden">
                <CardHeader className="p-4 sm:p-5 border-b border-slate-200/80">
                    <div className="flex justify-between items-center flex-wrap gap-3">
                        <CardTitle className="text-base font-bold text-slate-900">Salary Records</CardTitle>
                        <div className="flex w-full flex-wrap gap-2.5 sm:w-auto">
                            <div className="salary-records-search-field relative w-full sm:w-56">
                                <Search
                                    className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400"
                                    aria-hidden="true"
                                />
                                <Input
                                    type="search"
                                    aria-label="Search salary records by employee"
                                    placeholder="Search employee..."
                                    value={searchTerm}
                                    onChange={(e) => setSearchTerm(e.target.value)}
                                    className="h-9 text-xs w-full bg-white border-slate-200 rounded-lg pl-9"
                                />
                            </div>
                            <Select value={statusFilter} onValueChange={setStatusFilter}>
                                <SelectTrigger className="h-9 text-xs bg-white border-slate-200 rounded-lg w-32">
                                    <SelectValue placeholder="All Status" />
                                </SelectTrigger>
                                <SelectContent className="bg-white text-[#1F2937] border-[#E5E7EB] shadow-lg opacity-100">
                                    <SelectItem value="All">All Status</SelectItem>
                                    <SelectItem value="Pending">Pending</SelectItem>
                                    <SelectItem value="Paid">Paid</SelectItem>
                                </SelectContent>
                            </Select>
                        </div>
                    </div>
                </CardHeader>
                <CardContent className="p-0">
                    <div className="salary-records-table-wrap">
                        <Table className="salary-records-table w-full">
                            <TableHeader className="salary-records-table-header">
                                <TableRow className="border-[#E5E7EB]">
                                    <TableHead className="w-[72px] pl-6 text-[#6B7280] font-bold">#</TableHead>
                                    <TableHead className="min-w-[220px] whitespace-nowrap text-[#6B7280] font-bold">Employee</TableHead>
                                    <TableHead className="min-w-[120px] whitespace-nowrap text-right text-[#6B7280] font-bold">Basic</TableHead>
                                    <TableHead className="min-w-[125px] whitespace-nowrap text-right text-[#6B7280] font-bold">Allowances</TableHead>
                                    <TableHead className="min-w-[130px] whitespace-nowrap text-right text-[#6B7280] font-bold">Net Salary</TableHead>
                                    <TableHead className="min-w-[105px] whitespace-nowrap text-center text-[#6B7280] font-bold">Status</TableHead>
                                    <TableHead className="min-w-[145px] whitespace-nowrap text-center text-[#6B7280] font-bold">Payment Date</TableHead>
                                    <TableHead className="min-w-[250px] whitespace-nowrap text-[#6B7280] font-bold text-right pr-6">Actions</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {loading ? (
                                    <TableRow className="salary-records-message-row">
                                        <TableCell colSpan={8} className="text-center py-10 text-[#6B7280]">Loading...</TableCell>
                                    </TableRow>
                                ) : filteredRecords.length === 0 ? (
                                    <TableRow className="salary-records-message-row">
                                        <TableCell colSpan={8} className="text-center py-16 text-[#6B7280]">
                                            <div className="flex flex-col items-center gap-3">
                                                <IndianRupee className="w-10 h-10 opacity-30" />
                                                <p className="font-bold uppercase tracking-widest text-sm opacity-60">No payroll records for this month</p>
                                                <p className="text-xs opacity-60">
                                                    {generationNotice || <>Set each employee's salary details, then click <strong>Generate Records</strong>.</>}
                                                </p>
                                            </div>
                                        </TableCell>
                                    </TableRow>
                                ) : (
                                    filteredRecords.map((r) => (
                                        <TableRow key={r.id} className="salary-records-row border-[#E5E7EB] hover:bg-[#F8F6F1] transition-colors">
                                            <TableCell data-label="Employee ID" className="pl-6 font-medium text-[#2563EB] whitespace-nowrap">#{r.employee_number ?? r.employee_id}</TableCell>
                                            <TableCell data-label="Employee" className="text-[#1F2937] font-bold">
                                                {r.first_name} {r.last_name}
                                            </TableCell>
                                            <TableCell data-label="Basic Salary" className="text-right tabular-nums whitespace-nowrap text-[#6B7280]">{fmt(r.basic_salary)}</TableCell>
                                            <TableCell data-label="Allowances" className="text-right tabular-nums whitespace-nowrap text-[#6B7280]">{fmt(r.allowances)}</TableCell>
                                            <TableCell data-label="Net Salary" className="text-right tabular-nums whitespace-nowrap text-emerald-600 font-bold">{fmt(r.net_salary)}</TableCell>
                                            <TableCell data-label="Status" className="text-center">
                                                <span className={`px-3 py-1 rounded-full text-xs font-bold ${r.status === "Paid"
                                                    ? "bg-emerald-100 text-emerald-800"
                                                    : "bg-amber-50 text-amber-600 border border-amber-200"}`}>
                                                    {r.status}
                                                </span>
                                            </TableCell>
                                            <TableCell data-label="Payment Date" className="overflow-hidden text-center text-[#6B7280] text-sm">
                                                <span className="block whitespace-nowrap tabular-nums">
                                                    {r.payment_date ? new Date(r.payment_date).toLocaleDateString("en-IN") : "-"}
                                                </span>
                                            </TableCell>
                                            <TableCell data-label="Actions" className="text-right pr-6">
                                                <div className="salary-record-actions ml-auto grid items-center gap-2 whitespace-nowrap">
                                                    <Button
                                                        onClick={() => openEditModal(r)}
                                                        size="sm"
                                                        variant="outline"
                                                        className="salary-record-edit-action h-9 w-full px-2.5 rounded-lg border-[#CBD5E1] bg-white text-[#475569] font-bold hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700"
                                                        title={r.status === "Paid" ? "Adjust paid salary or add an allowance" : "Edit salary"}
                                                    >
                                                        <Pencil className="w-3 h-3 mr-1" /> Edit
                                                    </Button>
                                                    {r.status === "Pending" ? (
                                                        <Button
                                                            onClick={() => openPayModal(r)}
                                                            size="sm"
                                                            className="salary-record-pay-action h-9 w-full rounded-lg bg-orange-500 px-3 font-bold text-white shadow-sm hover:bg-orange-600"
                                                        >
                                                            Pay Now
                                                        </Button>
                                                    ) : (
                                                        <div className="grid grid-cols-1 gap-2">
                                                            <Button
                                                                type="button"
                                                                size="sm"
                                                                variant="outline"
                                                                onClick={() => openDateModal(r)}
                                                                className="salary-record-date-action h-9 w-full rounded-lg border-[#CBD5E1] bg-white px-2.5 font-bold text-[#475569] hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700"
                                                                title="Change the recorded payment date"
                                                                aria-label={`Edit payment date for ${r.first_name} ${r.last_name}`}
                                                            >
                                                                <CalendarDays className="w-3 h-3 mr-1" /> Edit date
                                                            </Button>
                                                            <Button
                                                                type="button"
                                                                size="sm"
                                                                variant="outline"
                                                                disabled
                                                                className="salary-record-paid-action h-9 w-full rounded-lg border-emerald-300 bg-emerald-50 px-3 font-bold text-emerald-700 opacity-100 disabled:cursor-default disabled:opacity-100"
                                                                aria-label={`${r.first_name} ${r.last_name} payment completed`}
                                                            >
                                                                <CheckCircle className="w-3.5 h-3.5 mr-1.5" /> Paid
                                                            </Button>
                                                        </div>
                                                    )}
                                                </div>
                                            </TableCell>
                                        </TableRow>
                                    ))
                                )}
                            </TableBody>
                        </Table>
                    </div>
                </CardContent>
            </Card>

            {/* ── EDIT SALARY MODAL ── */}
            <Dialog open={editModalOpen} onOpenChange={setEditModalOpen}>
                <DialogContent className="bg-white rounded-2xl sm:max-w-[420px]">
                    <DialogHeader className="border-b border-[#E5E7EB] pb-4">
                        <DialogTitle className="text-xl font-bold text-[#1F2937]">
                            {editRecord?.status === "Paid" ? "Adjust Paid Salary" : "Edit Salary"}
                        </DialogTitle>
                        {editRecord && (
                            <p className="text-sm text-[#6B7280] mt-1">{editRecord.first_name} {editRecord.last_name} — {month}</p>
                        )}
                    </DialogHeader>
                    {editRecord && (
                        <div className="pt-4 space-y-5">
                            {editRecord.status === "Paid" && (
                                <div className="rounded-xl border border-blue-200 bg-blue-50 p-3 text-sm text-blue-800">
                                    This payment is already marked Paid. You can add to the allowance total or correct the salary;
                                    the revised allowance and net pay will also appear on the employee's salary page and payslip.
                                </div>
                            )}
                            <div>
                                <label className="text-sm font-bold text-[#6B7280] mb-2 block uppercase tracking-wide">Basic Salary (₹)</label>
                                <Input
                                    type="number"
                                    min={0}
                                    value={editBasic}
                                    onChange={(e) => setEditBasic(e.target.value)}
                                    className="bg-white border-[#E5E7EB] text-[#1F2937] h-12 text-lg font-bold"
                                />
                            </div>
                            <div>
                                <label className="text-sm font-bold text-[#6B7280] mb-2 block uppercase tracking-wide">Total Allowances (₹)</label>
                                <Input
                                    type="number"
                                    min={0}
                                    value={editAllowances}
                                    onChange={(e) => setEditAllowances(e.target.value)}
                                    className="bg-white border-[#E5E7EB] text-[#1F2937] h-12 text-lg font-bold"
                                />
                                <p className="mt-1.5 text-xs text-[#6B7280]">
                                    Enter the new total allowance, including any amount added after payment.
                                </p>
                            </div>
                            <div>
                                <label className="text-sm font-bold text-[#6B7280] mb-2 block uppercase tracking-wide">Allowance Type</label>
                                <Select value={editAllowanceType} onValueChange={setEditAllowanceType}>
                                    <SelectTrigger className="h-12 bg-white border-[#E5E7EB]">
                                        <SelectValue placeholder="Select allowance type" />
                                    </SelectTrigger>
                                    <SelectContent className="bg-white text-[#1F2937] border-[#E5E7EB]">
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
                                        className="mt-2 h-12 bg-white border-[#E5E7EB] text-[#1F2937]"
                                        autoFocus
                                    />
                                )}
                            </div>
                            <div>
                                <label className="text-sm font-bold text-[#6B7280] mb-2 block uppercase tracking-wide">Admin Reason</label>
                                <Input
                                    value={editAllowanceReason}
                                    onChange={(event) => setEditAllowanceReason(event.target.value)}
                                    maxLength={500}
                                    placeholder="Why was this allowance added or changed?"
                                    className="bg-white border-[#E5E7EB] text-[#1F2937] h-12"
                                />
                                <p className="mt-1.5 text-xs text-[#6B7280]">This explanation will appear in payroll history and the employee payslip.</p>
                            </div>
                            <div className="bg-[#F8F6F1] rounded-xl p-4 border border-[#E5E7EB] text-sm">
                                <div className="flex justify-between">
                                    <span className="font-bold text-[#1F2937]">Net Salary</span>
                                    <span className="font-black text-emerald-600 text-base">{fmt(previewNet)}</span>
                                </div>
                            </div>
                            <Button
                                onClick={handleSaveSalary}
                                disabled={isSaving}
                                className="w-full bg-[#2563EB] text-white hover:bg-[#1D4ED8] font-bold h-12 rounded-xl"
                            >
                                {isSaving ? "Saving..." : editRecord.status === "Paid" ? "Save Paid Salary Adjustment" : "Save Salary"}
                            </Button>
                        </div>
                    )}
                </DialogContent>
            </Dialog>

            {/* ── PAY CONFIRMATION MODAL ── */}
            <Dialog open={payModalOpen} onOpenChange={setPayModalOpen}>
                <DialogContent className="bg-white rounded-2xl sm:max-w-[380px]">
                    <DialogHeader className="border-b border-[#E5E7EB] pb-4">
                        <DialogTitle className="text-xl font-bold text-[#1F2937]">Confirm Payment</DialogTitle>
                    </DialogHeader>
                    {payRecord && (
                        <div className="pt-4 space-y-5 text-center">
                            <div className="w-16 h-16 bg-emerald-100 rounded-full flex items-center justify-center mx-auto">
                                <IndianRupee className="w-8 h-8 text-emerald-600" />
                            </div>
                            <div>
                                <p className="text-[#6B7280] text-sm font-bold uppercase tracking-widest mb-1">Paying</p>
                                <h3 className="text-2xl font-black text-[#1F2937]">{payRecord.first_name} {payRecord.last_name}</h3>
                                <p className="text-[#6B7280] text-xs mt-1">#{payRecord.employee_number ?? payRecord.employee_id} · {payRecord.department}</p>
                            </div>
                            <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4">
                                <p className="text-3xl font-black text-emerald-700">{fmt(payRecord.net_salary)}</p>
                                <p className="text-xs text-emerald-500 font-bold mt-1 uppercase tracking-widest">Net Salary · {month}</p>
                            </div>
                            <div className="space-y-2 text-left">
                                <label htmlFor="pay-payment-date" className="text-xs font-bold uppercase tracking-widest text-[#6B7280]">
                                    Payment date
                                </label>
                                <Input
                                    id="pay-payment-date"
                                    type="date"
                                    value={payDate}
                                    max={todayValue()}
                                    onChange={(e) => setPayDate(e.target.value)}
                                    className="h-12 rounded-xl border-[#E5E7EB] font-semibold"
                                />
                                <p className="text-xs text-[#6B7280]">
                                    Clicking <strong>Confirm</strong> will mark this payment as <strong>Paid</strong> and record it on the date above. Keep today's date to pay now, or pick the day the money actually left the account.
                                </p>
                            </div>
                            <div className="flex gap-3">
                                <Button variant="outline" onClick={() => setPayModalOpen(false)} className="flex-1 h-12 rounded-xl font-bold border-[#E5E7EB]">
                                    Cancel
                                </Button>
                                <Button
                                    onClick={handleConfirmPayment}
                                    disabled={isPaying}
                                    className="flex-1 h-12 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold"
                                >
                                    {isPaying ? "Processing..." : "✓ Confirm Payment"}
                                </Button>
                            </div>
                        </div>
                    )}
                </DialogContent>
            </Dialog>

            {/* ── PAYMENT DATE MODAL ── */}
            <Dialog open={dateModalOpen} onOpenChange={setDateModalOpen}>
                <DialogContent className="bg-white rounded-2xl sm:max-w-[380px]">
                    <DialogHeader className="border-b border-[#E5E7EB] pb-4">
                        <DialogTitle className="text-xl font-bold text-[#1F2937]">Payment Date</DialogTitle>
                    </DialogHeader>
                    {dateRecord && (
                        <div className="pt-4 space-y-5">
                            <div className="text-center">
                                <p className="text-[#6B7280] text-xs font-bold uppercase tracking-widest mb-1">Recorded payment for</p>
                                <h3 className="text-lg font-black text-[#1F2937]">{dateRecord.first_name} {dateRecord.last_name}</h3>
                                <p className="text-[#6B7280] text-xs mt-1">#{dateRecord.employee_number ?? dateRecord.employee_id} · {dateRecord.month} · {fmt(dateRecord.net_salary)}</p>
                            </div>
                            <div className="space-y-2">
                                <label htmlFor="edit-payment-date" className="text-xs font-bold uppercase tracking-widest text-[#6B7280]">
                                    Payment date
                                </label>
                                <Input
                                    id="edit-payment-date"
                                    type="date"
                                    value={editDateValue}
                                    max={todayValue()}
                                    onChange={(e) => setEditDateValue(e.target.value)}
                                    className="h-12 rounded-xl border-[#E5E7EB] font-semibold"
                                />
                                <p className="text-xs text-[#6B7280]">
                                    Correct the day this salary was actually paid. The employee's salary page and payslip follow this date.
                                </p>
                            </div>
                            <div className="flex gap-3">
                                <Button variant="outline" onClick={() => setDateModalOpen(false)} className="flex-1 h-12 rounded-xl font-bold border-[#E5E7EB]">
                                    Cancel
                                </Button>
                                <Button
                                    onClick={handleSavePaymentDate}
                                    disabled={isSavingDate}
                                    className="flex-1 h-12 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-bold"
                                >
                                    {isSavingDate ? "Saving..." : "Save date"}
                                </Button>
                            </div>
                        </div>
                    )}
                </DialogContent>
            </Dialog>
            </div>
        </Layout>
    );
}
