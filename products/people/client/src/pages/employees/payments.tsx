import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { FileDown, CheckCircle, RefreshCcw, Pencil, IndianRupee, Search, FileText, Wand2 } from "lucide-react";
import { PayslipEditorDialog } from "@/components/payslip-editor";
import { payslipFromRecord, type PayslipDownloadData } from "@/lib/payslip-download";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";

interface PayrollRecord {
    id: number;
    employee_id: number;
    first_name: string;
    last_name: string;
    department: string;
    month: string;
    basic_salary: number;
    allowances: number;
    allowance_type: string | null;
    allowance_reason: string | null;
    allowance_manually_updated: boolean;
    hra?: number;
    pf_deduction?: number;
    tds?: number;
    deductions: number;
    net_salary: number;
    status: string;
    payment_date: string | null;
    upi_id: string | null;
    register?: any;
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

    const [generationNotice, setGenerationNotice] = useState("");
    const [records, setRecords] = useState<PayrollRecord[]>([]);
    const [summary, setSummary] = useState<PayrollSummary>({
        total_payroll: 0,
        paid_count: 0,
        pending_count: 0,
        total_deductions: 0,
        net_payroll: 0,
    });

    const [loading, setLoading] = useState(true);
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
    const [editHra, setEditHra] = useState("");
    const [editPf, setEditPf] = useState("");
    const [editTds, setEditTds] = useState("");
    const [autoPf, setAutoPf] = useState(true);
    const [isSaving, setIsSaving] = useState(false);

    /* ─── Payslip editor ─── */
    const [slip, setSlip] = useState<PayslipDownloadData | null>(null);
    const [slipOpen, setSlipOpen] = useState(false);
    const [paidRecord, setPaidRecord] = useState<PayrollRecord | null>(null);

    /** Employee EPF: 12% of EPF wages (70% of basic + HRA), whole rupees - the same rule the backend uses. */
    const calcPf = (basic: number, hra: number) => Math.round((basic + hra) * 0.7 * 0.12);

    const needsPf = (r: PayrollRecord) =>
        r.status === "Pending" && !Number(r.pf_deduction || 0) && Number(r.basic_salary || 0) + Number(r.hra || 0) > 0;

    /** Fills the automatic PF on one pending salary (used from the Pay Now dialog). */
    const [applyingPf, setApplyingPf] = useState(false);
    const applyAutoPf = async (r: PayrollRecord) => {
        setApplyingPf(true);
        try {
            const res = await fetchWithAuth(`/api/admin/payroll/${r.id}/set-salary`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ auto_pf: true }),
            });
            const data = await res.json();
            if (data.success) {
                const pf = calcPf(Number(r.basic_salary || 0), Number(r.hra || 0));
                const updated = { ...r, pf_deduction: pf, deductions: pf + Number(r.tds || 0), net_salary: Number(data.data?.net_salary ?? r.net_salary) };
                setRecords((prev) => prev.map((x) => (x.id === r.id ? updated : x)));
                setPayRecord(updated);
                toast.success("Automatic PF applied.");
            } else {
                toast.error(data.message || "Could not apply the automatic PF.");
            }
        } catch {
            toast.error("Could not reach the server. Check your connection and try again.");
        } finally {
            setApplyingPf(false);
        }
    };

    const openPayslip = (r: PayrollRecord) => {
        setSlip(payslipFromRecord(r as any, `${r.first_name} ${r.last_name}`.trim(), r.department || "Staff"));
        setSlipOpen(true);
    };

    /* ─── Pay Confirm Modal ─── */
    const [payModalOpen, setPayModalOpen] = useState(false);
    const [payRecord, setPayRecord] = useState<PayrollRecord | null>(null);
    const [isPaying, setIsPaying] = useState(false);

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
                toast.error(data.message || "Could not generate the payroll records. Please try again.");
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
        setEditHra(String(record.hra ?? 0));
        setEditTds(String(record.tds ?? 0));
        const savedPf = Number(record.pf_deduction ?? 0);
        const expectedPf = calcPf(Number(record.basic_salary || 0), Number(record.hra || 0));
        setAutoPf(savedPf === 0 || savedPf === expectedPf);
        setEditPf(String(savedPf));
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
                hra: Number(editHra) || 0,
                pf_deduction: autoPf ? calcPf(basicSalary, Number(editHra) || 0) : Number(editPf) || 0,
                auto_pf: autoPf,
                tds: Number(editTds) || 0,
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
                toast.success("Salary saved. PF and net pay are updated.");
                setEditModalOpen(false);
                fetchData();
            } else {
                toast.error(data.message || "Could not save this salary. Please check the amounts and try again.");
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
        setPayModalOpen(true);
    };

    const handleConfirmPayment = async () => {
        if (!payRecord) return;
        setIsPaying(true);
        try {
            const res = await fetchWithAuth(`/api/admin/payroll/process/${payRecord.id}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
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
                toast.success(`Salary paid to ${payRecord.first_name} ${payRecord.last_name}`);
                setPaidRecord({ ...payRecord, status: "Paid", payment_date: data.payment_date });
            } else {
                toast.error(data.message || "Payment could not be completed. Please try again.");
            }
        } catch {
            toast.error("Could not reach the server. Check your connection and try again.");
        } finally {
            setIsPaying(false);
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
                toast.success(`${data.count} payment${data.count === 1 ? "" : "s"} processed. Open Payslip on any row to view or edit it.`);
                fetchData();
            } else {
                toast.error(data.message || "Could not process the payments.");
            }
        } catch {
            toast.error("Error processing payments");
        }
    };

    /* ── Download CSV ── */
    const handleDownloadReport = () => {
        if (filteredRecords.length === 0) { toast.info("No records to download"); return; }
        const headers = ["Employee ID", "Name", "Department", "Basic", "Allowances", "PF", "Deductions", "Net Salary", "Status", "Payment Date"];
        const rows = filteredRecords.map((r) => [
            r.employee_id,
            `"${r.first_name} ${r.last_name}"`,
            `"${r.department || ""}"`,
            r.basic_salary,
            r.allowances,
            r.pf_deduction ?? 0,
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
    const previewPf = autoPf ? calcPf(Number(editBasic) || 0, Number(editHra) || 0) : Number(editPf) || 0;
    const previewNet = (Number(editBasic) || 0) + (Number(editAllowances) || 0) + (Number(editHra) || 0) - previewPf - (Number(editTds) || 0);

    return (
        <Layout>
            <div className="employee-payments-page min-w-0">
            <div className="mb-6">
                <h1 className="text-3xl font-display font-bold text-[#1F2937]">Payroll Management</h1>
                <p className="text-[#6B7280] mt-1 text-sm tracking-wide">Manually set salaries and confirm payments for each employee.</p>
            </div>

            {/* KPI CARDS */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
                <Card onClick={() => setStatusFilter("All")} className="border border-[#06B6D4]/30 bg-white cursor-pointer hover:shadow-md transition-all rounded-2xl">
                    <CardContent className="p-5">
                        <p className="text-xs font-semibold text-[#6B7280] uppercase tracking-wider mb-2 flex items-center gap-2">
                            <IndianRupee className="w-4 h-4 text-[#06B6D4]" /> Total Payroll
                        </p>
                        <h3 className="text-3xl font-bold text-[#1F2937]">{fmt(summary.total_payroll)}</h3>
                    </CardContent>
                </Card>
                <Card onClick={() => setStatusFilter("Paid")} className="border border-green-400/30 bg-white cursor-pointer hover:shadow-md transition-all rounded-2xl">
                    <CardContent className="p-5">
                        <p className="text-xs font-semibold text-[#6B7280] uppercase tracking-wider mb-2 flex items-center gap-2">
                            <CheckCircle className="w-4 h-4 text-green-500" /> Paid
                        </p>
                        <h3 className="text-3xl font-bold text-[#1F2937]">{summary.paid_count}</h3>
                    </CardContent>
                </Card>
                <Card onClick={() => setStatusFilter("Pending")} className="border border-orange-400/30 bg-white cursor-pointer hover:shadow-md transition-all rounded-2xl">
                    <CardContent className="p-5">
                        <p className="text-xs font-semibold text-[#6B7280] uppercase tracking-wider mb-2 flex items-center gap-2">
                            <RefreshCcw className="w-4 h-4 text-orange-500" /> Pending
                        </p>
                        <h3 className="text-3xl font-bold text-[#1F2937]">{summary.pending_count}</h3>
                    </CardContent>
                </Card>
            </div>

            {/* CONTROL BAR */}
            <Card className="bg-white border-[#E5E7EB] shadow-sm mb-6 rounded-2xl">
                <CardContent className="p-5">
                    <div className="flex flex-col md:flex-row justify-between items-center gap-4">
                        <div className="flex items-center gap-3">
                            <Input type="month" value={month} onChange={(e) => setMonth(e.target.value)} className="bg-white border-[#E5E7EB] w-44" />
                            <Button onClick={handleGenerate} className="bg-[#2456E5] text-white hover:bg-[#1C44C2] font-bold">
                                <RefreshCcw className="w-4 h-4 mr-2" /> Generate Records
                            </Button>
                        </div>
                        <div className="flex items-center gap-3">
                            <Button onClick={handleProcessAll} className="bg-[#2456E5] text-white hover:bg-[#1C44C2] font-bold">
                                <CheckCircle className="w-4 h-4 mr-2" /> Pay All Pending
                            </Button>
                            <Button onClick={handleDownloadReport} variant="ghost" className="text-[#6B7280] hover:bg-[#F8F6F1]">
                                <FileDown className="w-4 h-4 mr-2" /> Download CSV
                            </Button>
                        </div>
                    </div>
                </CardContent>
            </Card>

            {records.some(needsPf) && (
                <div role="status" className="keep-tone mb-6 flex flex-col gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 sm:flex-row sm:items-center sm:justify-between">
                    <div>
                        <p className="text-sm font-bold text-amber-900">
                            {records.filter(needsPf).length} pending salar{records.filter(needsPf).length === 1 ? "y has" : "ies have"} no PF deduction yet
                        </p>
                        <p className="text-sm text-amber-800">Apply the automatic PF before paying, because a paid salary is locked and its payslip cannot gain PF afterwards.</p>
                    </div>
                    <Button onClick={handleGenerate} className="bg-amber-600 text-white hover:bg-amber-700 font-bold">
                        <Wand2 className="w-4 h-4 mr-2" /> Apply automatic PF to all
                    </Button>
                </div>
            )}

            {/* SALARY TABLE */}
            <Card className="salary-records-card bg-white border-[#E5E7EB] shadow-sm rounded-2xl mb-28 overflow-hidden">
                <CardHeader className="pb-4 border-b border-[#E5E7EB]">
                    <div className="flex justify-between items-center flex-wrap gap-3">
                        <CardTitle className="text-lg font-bold text-[#1F2937]">Salary Records</CardTitle>
                        <div className="flex w-full flex-wrap gap-3 sm:w-auto">
                            <div className="salary-records-search-field relative w-full sm:w-56">
                                <Search
                                    className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6B7280]"
                                    aria-hidden="true"
                                />
                                <Input
                                    type="search"
                                    aria-label="Search salary records by employee"
                                    placeholder="Search employee..."
                                    value={searchTerm}
                                    onChange={(e) => setSearchTerm(e.target.value)}
                                    className="w-full bg-white border-[#E5E7EB] pl-10"
                                />
                            </div>
                            <Select value={statusFilter} onValueChange={setStatusFilter}>
                                <SelectTrigger className="bg-white border-[#E5E7EB] w-36">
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
                                    <TableHead className="min-w-[220px] whitespace-nowrap pl-6 text-[#6B7280] font-bold">Employee</TableHead>
                                    <TableHead className="min-w-[120px] whitespace-nowrap text-right text-[#6B7280] font-bold">Basic</TableHead>
                                    <TableHead className="min-w-[125px] whitespace-nowrap text-right text-[#6B7280] font-bold">Allowances</TableHead>
                                    <TableHead className="min-w-[110px] whitespace-nowrap text-right text-[#6B7280] font-bold">PF</TableHead>
                                    <TableHead className="min-w-[130px] whitespace-nowrap text-right text-[#6B7280] font-bold">Net Salary</TableHead>
                                    <TableHead className="min-w-[105px] whitespace-nowrap text-center text-[#6B7280] font-bold">Status</TableHead>
                                    <TableHead className="min-w-[145px] whitespace-nowrap text-center text-[#6B7280] font-bold">Payment Date</TableHead>
                                    <TableHead className="min-w-[300px] whitespace-nowrap text-[#6B7280] font-bold text-right pr-6">Actions</TableHead>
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
                                                <p className="text-xs opacity-50">{generationNotice || <>Click <strong>Generate Records</strong> above to create them.</>}</p>
                                            </div>
                                        </TableCell>
                                    </TableRow>
                                ) : (
                                    filteredRecords.map((r) => (
                                        <TableRow key={r.id} className="salary-records-row border-[#E5E7EB] hover:bg-[#F8F6F1] transition-colors">
                                            <TableCell data-label="Employee" className="pl-6 text-[#1F2937] font-bold">
                                                {r.first_name} {r.last_name}
                                            </TableCell>
                                            <TableCell data-label="Basic Salary" className="text-right tabular-nums whitespace-nowrap text-[#6B7280]">{fmt(r.basic_salary)}</TableCell>
                                            <TableCell data-label="Allowances" className="text-right tabular-nums whitespace-nowrap text-[#6B7280]">{fmt(r.allowances)}</TableCell>
                                            <TableCell data-label="PF" className="text-right tabular-nums whitespace-nowrap text-[#6B7280]">{fmt(r.pf_deduction || 0)}</TableCell>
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
                                                <div className="ml-auto flex flex-wrap items-center justify-end gap-2">
                                                    {r.status === "Pending" && (
                                                        <Button
                                                            onClick={() => openEditModal(r)}
                                                            size="sm"
                                                            variant="outline"
                                                            className="salary-row-btn h-9 rounded-lg border-[#CBD5E1] bg-white px-2.5 text-xs font-semibold text-[#475569] hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700"
                                                            title="Edit salary details"
                                                        >
                                                            <Pencil className="w-3.5 h-3.5 mr-1.5" /> Edit
                                                        </Button>
                                                    )}
                                                    <Button
                                                        onClick={() => openPayslip(r)}
                                                        size="sm"
                                                        variant="outline"
                                                        className="salary-row-btn h-9 rounded-lg border-blue-200 bg-blue-50 px-2.5 text-xs font-semibold text-blue-700 hover:bg-blue-100"
                                                        title="View, edit and print the payslip"
                                                    >
                                                        <FileText className="w-3.5 h-3.5 mr-1.5" /> Payslip
                                                    </Button>
                                                    {r.status === "Pending" ? (
                                                        <Button
                                                            onClick={() => openPayModal(r)}
                                                            size="sm"
                                                            className="salary-row-btn h-9 rounded-lg bg-emerald-600 px-3 text-xs font-bold text-white shadow-sm hover:bg-emerald-700"
                                                        >
                                                            Pay Now
                                                        </Button>
                                                    ) : (
                                                        <span className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 text-sm font-bold text-emerald-700">
                                                            <CheckCircle className="w-3.5 h-3.5" /> Paid
                                                        </span>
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
                <DialogContent className="bg-white rounded-2xl sm:max-w-[460px] max-h-[92vh] overflow-y-auto">
                    <DialogHeader className="border-b border-[#E5E7EB] pb-4">
                        <DialogTitle className="text-xl font-bold text-[#1F2937]">
                            Edit Salary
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
                            <div className="grid grid-cols-2 gap-3">
                                <div>
                                    <label className="text-xs font-bold text-[#6B7280] mb-1.5 block uppercase tracking-wide">Basic Salary (₹)</label>
                                    <Input type="number" min={0} value={editBasic} onChange={(e) => setEditBasic(e.target.value)} className="bg-white border-[#E5E7EB] text-[#1F2937] h-11 font-bold" />
                                </div>
                                <div>
                                    <label className="text-xs font-bold text-[#6B7280] mb-1.5 block uppercase tracking-wide">HRA (₹)</label>
                                    <Input type="number" min={0} value={editHra} onChange={(e) => setEditHra(e.target.value)} className="bg-white border-[#E5E7EB] text-[#1F2937] h-11 font-bold" />
                                </div>
                            </div>
                            <div className="rounded-xl border border-[#E5E7EB] bg-[#F8FAFF] p-3 space-y-2">
                                <div className="flex items-center justify-between">
                                    <label className="text-xs font-bold text-[#6B7280] uppercase tracking-wide">PF deduction (₹)</label>
                                    <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold text-blue-700">
                                        <input type="checkbox" checked={autoPf} onChange={(e) => setAutoPf(e.target.checked)} className="h-4 w-4 accent-blue-600" />
                                        <Wand2 className="h-3.5 w-3.5" /> Calculate automatically (12%)
                                    </label>
                                </div>
                                <Input
                                    type="number" min={0}
                                    value={autoPf ? previewPf : editPf}
                                    disabled={autoPf}
                                    onChange={(e) => setEditPf(e.target.value)}
                                    className="bg-white border-[#E5E7EB] text-[#1F2937] h-11 font-bold disabled:opacity-100 disabled:bg-[#EEF3FB]"
                                />
                                <p className="text-xs text-[#6B7280]">
                                    {autoPf ? "PF is filled in automatically. Untick the box only if this employee needs a different amount." : "Manual amount. Tick the box to go back to the automatic PF."}
                                </p>
                            </div>
                            <div>
                                <label className="text-xs font-bold text-[#6B7280] mb-1.5 block uppercase tracking-wide">TDS (₹)</label>
                                <Input type="number" min={0} value={editTds} onChange={(e) => setEditTds(e.target.value)} className="bg-white border-[#E5E7EB] text-[#1F2937] h-11 font-bold" />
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
                                <div className="flex justify-between text-xs text-[#6B7280] mb-2">
                                    <span>Earnings {fmt((Number(editBasic) || 0) + (Number(editHra) || 0) + (Number(editAllowances) || 0))}</span>
                                    <span>PF {fmt(previewPf)} · TDS {fmt(Number(editTds) || 0)}</span>
                                </div>
                                <div className="flex justify-between">
                                    <span className="font-bold text-[#1F2937]">Net Salary</span>
                                    <span className="font-black text-emerald-600 text-base">{fmt(previewNet)}</span>
                                </div>
                            </div>
                            <Button
                                onClick={handleSaveSalary}
                                disabled={isSaving}
                                className="w-full bg-[#2456E5] text-white hover:bg-[#1C44C2] font-bold h-12 rounded-xl"
                            >
                                {isSaving ? "Saving..." : "Save Salary"}
                            </Button>
                        </div>
                    )}
                </DialogContent>
            </Dialog>

            {/* ── PAY CONFIRMATION MODAL ── */}
            <Dialog open={payModalOpen} onOpenChange={(o) => { if (!isPaying) { setPayModalOpen(o); if (!o) setPaidRecord(null); } }}>
                <DialogContent className="bg-white rounded-2xl sm:max-w-[420px]">
                    <DialogHeader className="border-b border-[#E5E7EB] pb-4">
                        <DialogTitle className="text-xl font-bold text-[#1F2937]">{paidRecord ? "Payment recorded" : "Confirm Payment"}</DialogTitle>
                    </DialogHeader>
                    {payRecord && !paidRecord && (
                        <div className="pt-4 space-y-4">
                            <div className="text-center">
                                <h3 className="text-xl font-black text-[#1F2937]">{payRecord.first_name} {payRecord.last_name}</h3>
                                <p className="text-[#6B7280] text-xs mt-1">{payRecord.department} · {month}</p>
                            </div>
                            <div className="rounded-xl border border-[#E5E7EB] divide-y divide-[#EEF1F6] text-sm">
                                <div className="flex justify-between px-4 py-2.5"><span className="text-[#6B7280]">Earnings</span><b>{fmt(Number(payRecord.basic_salary || 0) + Number(payRecord.hra || 0) + Number(payRecord.allowances || 0))}</b></div>
                                <div className="flex justify-between px-4 py-2.5"><span className="text-[#6B7280]">PF deduction</span><b className="text-red-600">− {fmt(payRecord.pf_deduction || 0)}</b></div>
                                {needsPf(payRecord) && (
                                    <div className="keep-tone flex flex-col gap-2 bg-amber-50 px-4 py-3 text-amber-900">
                                        <p className="text-xs font-semibold">PF is ₹0 for this salary. Apply the automatic PF first, or the payslip will show no PF.</p>
                                        <Button size="sm" onClick={() => applyAutoPf(payRecord)} disabled={applyingPf} className="w-fit bg-amber-600 text-white hover:bg-amber-700">
                                            <Wand2 className="w-3.5 h-3.5 mr-1.5" /> {applyingPf ? "Applying..." : `Apply automatic PF (${fmt(calcPf(Number(payRecord.basic_salary || 0), Number(payRecord.hra || 0)))})`}
                                        </Button>
                                    </div>
                                )}
                                {Number(payRecord.tds || 0) > 0 && <div className="flex justify-between px-4 py-2.5"><span className="text-[#6B7280]">TDS</span><b className="text-red-600">− {fmt(payRecord.tds || 0)}</b></div>}
                            </div>
                            <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 text-center">
                                <p className="text-3xl font-black text-emerald-700">{fmt(payRecord.net_salary)}</p>
                                <p className="text-xs text-emerald-600 font-bold mt-1 uppercase tracking-widest">Net amount to pay</p>
                            </div>
                            <p className="text-xs text-[#6B7280] text-center">Confirming marks this salary as <strong>Paid</strong> with today's date. You can then open the payslip.</p>
                            <div className="flex gap-3">
                                <Button variant="outline" onClick={() => setPayModalOpen(false)} disabled={isPaying} className="flex-1 h-11 rounded-xl font-bold border-[#E5E7EB]">Cancel</Button>
                                <Button onClick={handleConfirmPayment} disabled={isPaying} className="flex-1 h-11 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold">
                                    {isPaying ? "Processing..." : "Confirm Payment"}
                                </Button>
                            </div>
                        </div>
                    )}
                    {paidRecord && (
                        <div className="pt-4 space-y-5 text-center">
                            <div className="w-16 h-16 bg-emerald-100 rounded-full flex items-center justify-center mx-auto">
                                <CheckCircle className="w-8 h-8 text-emerald-600" />
                            </div>
                            <div>
                                <p className="text-lg font-bold text-[#1F2937]">{fmt(paidRecord.net_salary)} paid to {paidRecord.first_name} {paidRecord.last_name}</p>
                                <p className="text-sm text-[#6B7280] mt-1">The payslip is ready. You can check it, change any line, and print or save it as PDF.</p>
                            </div>
                            <div className="flex gap-3">
                                <Button variant="outline" onClick={() => { setPayModalOpen(false); setPaidRecord(null); }} className="flex-1 h-11 rounded-xl font-bold border-[#E5E7EB]">Done</Button>
                                <Button onClick={() => { const r = paidRecord; setPayModalOpen(false); setPaidRecord(null); if (r) openPayslip(r); }} className="flex-1 h-11 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-bold">
                                    <FileText className="w-4 h-4 mr-2" /> View Payslip
                                </Button>
                            </div>
                        </div>
                    )}
                </DialogContent>
            </Dialog>

            <PayslipEditorDialog open={slipOpen} onClose={() => setSlipOpen(false)} initial={slip} />
            </div>
        </Layout>
    );
}
