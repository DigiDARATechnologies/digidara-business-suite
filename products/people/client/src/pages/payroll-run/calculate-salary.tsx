import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Checkbox } from "@/components/ui/checkbox";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import {
    Users, DollarSign, Search, RefreshCw, CheckCircle2,
    FileText, TrendingUp, AlertCircle, Clock, Calendar,
    RefreshCcw, X, CheckCircle, Shield, Loader2, ArrowRight
} from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

// ─── UPI Helpers ────────────────────────────────────────────────────────────

/**
 * Convert mobile number or UPI ID to a valid UPI VPA.
 * Mobile numbers (10 digits) → {number}@upi (universal handle).
 * UPI IDs with @ → returned as-is.
 */
const resolveUpiId = (input: string): string => {
    const trimmed = input.trim();
    if (/^\d{10}$/.test(trimmed)) return `${trimmed}@upi`;
    return trimmed;
};

/**
 * Validate the user's raw input.
 * Returns an error string, or "" when valid.
 */
const validateUpiInput = (input: string): string => {
    const trimmed = input.trim();
    if (!trimmed) return "Please enter a UPI ID or mobile number.";
    if (/^\d+$/.test(trimmed) && trimmed.length !== 10)
        return "Mobile number must be exactly 10 digits.";
    if (!/^\d{10}$/.test(trimmed) && !trimmed.includes('@'))
        return 'Enter a valid UPI ID (contains "@") or a 10-digit mobile number.';
    return "";
};

/**
 * Build the universal UPI deep-link.
 * upi://pay lets the OS choose the installed UPI app.
 * App-specific schemes are also supported for direct launch.
 */
const buildUpiLink = (app: string, resolvedUpiId: string, name: string, amount: number): string => {
    const pa = encodeURIComponent(resolvedUpiId);
    const pn = encodeURIComponent(name);
    const tn = encodeURIComponent(`Salary for ${name}`);
    const base = `pa=${pa}&pn=${pn}&am=${amount}&cu=INR&tn=${tn}`;
    switch (app) {
        case 'PhonePe': return `phonepe://pay?${base}`;
        case 'Paytm': return `paytmmp://pay?${base}`;
        default: return `upi://pay?${base}`; // GPay, BHIM, any UPI app
    }
};

// Enhanced employee data with attendance and detailed salary components
interface EmployeeSalaryData {
    id: string;
    employee_id: number;
    first_name: string;
    last_name: string;
    name?: string; // computed for UI
    department: string;
    month: string;
    basic_salary: number;
    hra: number;
    allowances: number;
    pf_deduction: number;
    tds: number;
    deductions: number;
    net_salary: number;
    status: string;
    payment_date?: string;
    upi_id?: string;
    transaction_status?: string;
    // Attendance inputs
    total_working_days?: number;
    present_days?: number;
    absent_days?: number;
    late_entries?: number;
    overtime_hours?: number;
    phone_number?: string;
    // Calculated salary components
    daily_salary?: number;
    attendance_salary?: number;
    leave_deduction?: number;
    overtime_pay?: number;
    house_rent_allowance?: number;
    transport_allowance?: number;
    food_allowance?: number;
    internet_allowance?: number;
    allowance_total?: number;
    tax?: number;
    pf?: number;
    insurance?: number;
    late_penalty?: number;
    total_deductions?: number;
    gross_salary?: number;
}

const calculateEmployeeSalary = (
    basic: number,
    workingDays: number,
    presentDays: number,
    absentDays: number,
    lateEntries: number,
    overtimeHours: number
): Pick<EmployeeSalaryData, 'daily_salary' | 'attendance_salary' | 'leave_deduction' | 'overtime_pay' | 'house_rent_allowance' | 'transport_allowance' | 'food_allowance' | 'internet_allowance' | 'allowance_total' | 'tax' | 'pf' | 'insurance' | 'late_penalty' | 'total_deductions' | 'gross_salary' | 'net_salary'> => {
    const safeWorkingDays = Math.max(1, workingDays);
    // Daily Salary
    const daily_salary = basic / safeWorkingDays;

    // Attendance Salary
    const attendance_salary = daily_salary * presentDays;
    const leave_deduction = absentDays * daily_salary;

    // Overtime Pay (1.5x hourly rate)
    const hourly_rate = basic / (safeWorkingDays * 8);
    const overtime_pay = overtimeHours * hourly_rate * 1.5;

    // Allowances
    const house_rent_allowance = basic * 0.40; // 40% of basic
    const transport_allowance = basic * 0.10; // 10% of basic
    const food_allowance = basic * 0.05; // 5% of basic
    const internet_allowance = basic * 0.03; // 3% of basic
    const allowance_total = house_rent_allowance + transport_allowance + food_allowance + internet_allowance;

    // Deductions
    const tax = attendance_salary * 0.10; // 10% of attendance salary
    const pf = basic * 0.05; // 5% of basic
    const insurance = 100; // Fixed
    const late_penalty = (lateEntries / 3) * (daily_salary / 2); // Every 3 lates = half day deduction
    const total_deductions = tax + pf + insurance + leave_deduction + late_penalty;

    // Final Net Salary
    const gross_salary = attendance_salary + allowance_total + overtime_pay;
    const net_salary = gross_salary - total_deductions;

    return {
        daily_salary,
        attendance_salary,
        leave_deduction,
        overtime_pay,
        house_rent_allowance,
        transport_allowance,
        food_allowance,
        internet_allowance,
        allowance_total,
        tax,
        pf,
        insurance,
        late_penalty,
        total_deductions,
        gross_salary,
        net_salary
    };
};

export default function CalculateSalary() {
    const { toast } = useToast();
    const [data, setData] = useState<EmployeeSalaryData[]>([]);
    const [searchTerm, setSearchTerm] = useState("");
    const [selectedEmployees, setSelectedEmployees] = useState<string[]>([]);
    const [selectedMonth, setSelectedMonth] = useState(() => new Date().toISOString().slice(0, 7));
    const [monthHolidays, setMonthHolidays] = useState<any[]>([]);
    const [breakdownModalOpen, setBreakdownModalOpen] = useState(false);
    const [selectedEmployee, setSelectedEmployee] = useState<EmployeeSalaryData | null>(null);
    const [isLoadingEmployees, setIsLoadingEmployees] = useState(false);

    // Payment Gateway State
    const [paymentModalOpen, setPaymentModalOpen] = useState(false);
    const [paymentRecord, setPaymentRecord] = useState<EmployeeSalaryData | null>(null);
    const [upiApp, setUpiApp] = useState("Google Pay");
    const [upiInput, setUpiInput] = useState(""); // raw input from admin
    const [upiError, setUpiError] = useState("");  // live validation message
    const [editableAmount, setEditableAmount] = useState<number>(0);
    const [paymentStage, setPaymentStage] = useState<'details' | 'redirecting' | 'processing' | 'success'>('details');

    useEffect(() => {
        fetchEmployees();
    }, [selectedMonth]);

    const fetchEmployees = async () => {
        setIsLoadingEmployees(true);
        try {
            const [res, attendanceRes] = await Promise.all([
                fetchWithAuth("/api/employees"),
                fetchWithAuth(`/api/attendance/monthly-summary?month=${encodeURIComponent(selectedMonth)}`),
            ]);
            const [result, attendanceResult] = await Promise.all([
                res.json(),
                attendanceRes.json(),
            ]);
            if (result.success) {
                const attendanceRows = attendanceResult?.data?.employees || [];
                const attendanceByEmployee = new Map(
                    attendanceRows.map((row: any) => [Number(row.employee_id), row])
                );
                setMonthHolidays(attendanceResult?.data?.holidays || []);
                const mapped = result.data.map((emp: any) => {
                    // The directory API returns the employee's configured
                    // salary.  Never substitute a made-up salary when it is
                    // missing or zero.
                    const basic = Number(emp.basic_salary ?? emp.basicSalary ?? 0);
                    const attendance = attendanceByEmployee.get(Number(emp.id)) as any;
                    const workingDays = Number(attendance?.working_days ?? 22);
                    const presentDays = Number(attendance?.worked_days ?? workingDays);
                    const absentDays = Number(attendance?.absent_days ?? 0);
                    const lateEntries = Number(attendance?.late_days ?? 0);

                    const calculated = calculateEmployeeSalary(
                        basic,
                        workingDays,
                        presentDays,
                        absentDays,
                        lateEntries,
                        0  // OT
                    );

                    return {
                        id: `EMP-${emp.id}`,
                        employee_id: emp.id,
                        name: emp.name,
                        department: emp.department,
                        basic_salary: basic,
                        total_working_days: workingDays,
                        present_days: presentDays,
                        absent_days: absentDays,
                        late_entries: lateEntries,
                        overtime_hours: 0,
                        month: selectedMonth,
                        status: "Pending",
                        phone_number: emp.phone || "",
                        upi_id: emp.upi_id || "",
                        ...calculated
                    } as EmployeeSalaryData;
                });
                setData(mapped);
            }
        } catch (err) {
            console.error("Error fetching employees:", err);
            toast({ title: "Loading Error", description: "Failed to load employees from the server.", variant: "destructive" });
        } finally {
            setIsLoadingEmployees(false);
        }
    };

    const handleCalculateAll = () => {
        setData(data.map(emp => {
            const calculated = calculateEmployeeSalary(
                emp.basic_salary,
                emp.total_working_days ?? 22,
                emp.present_days ?? 0,
                emp.absent_days ?? 0,
                emp.late_entries ?? 0,
                emp.overtime_hours ?? 0
            );
            return { ...emp, ...calculated } as EmployeeSalaryData;
        }));
        toast({ title: "Calculated", description: "Salary calculations updated for all employees." });
    };

    const filteredData = data.filter(e =>
        (e.name || "").toLowerCase().includes(searchTerm.toLowerCase()) ||
        String(e.id).toLowerCase().includes(searchTerm.toLowerCase()) ||
        (e.department || "").toLowerCase().includes(searchTerm.toLowerCase())
    );

    // Payroll Summary Calculations
    const totalEmployees = data.length;
    // Use the same calculated fields displayed in each table row so all
    // summary cards remain reconcilable with the payroll detail.
    const totalGrossSalary = data.reduce((sum, e) => sum + (e.gross_salary || 0), 0);
    const totalDeductions = data.reduce((sum, e) => sum + (e.total_deductions || 0), 0);
    const totalNetPayroll = data.reduce((sum, e) => sum + (e.net_salary || 0), 0);
    const payPeriodLabel = new Date(`${selectedMonth}-01T00:00:00`).toLocaleDateString("en-IN", {
        month: "short",
        year: "numeric",
    });

    const handleSelectAll = (checked: boolean) => {
        if (checked) setSelectedEmployees(filteredData.map(e => e.id));
        else setSelectedEmployees([]);
    };

    const handleSelectOne = (checked: boolean, id: string) => {
        if (checked) setSelectedEmployees([...selectedEmployees, id]);
        else setSelectedEmployees(selectedEmployees.filter(eId => eId !== id));
    };

    const handleRunPayroll = () => {
        setData(data.map(e => e.status === "Pending" || e.status === "Calculated" ? { ...e, status: "Approved" } : e));
        toast({ title: "Success", description: `Payroll approved for ${filteredData.length} employees.` });
    };

    const handleRecalculateSelected = () => {
        setData(data.map(emp => {
            if (selectedEmployees.includes(emp.id)) {
                const calculated = calculateEmployeeSalary(
                    emp.basic_salary,
                    emp.total_working_days ?? 22,
                    emp.present_days ?? 0,
                    emp.absent_days ?? 0,
                    emp.late_entries ?? 0,
                    emp.overtime_hours ?? 0
                );
                return { ...emp, ...calculated, status: "Calculated" } as EmployeeSalaryData;
            }
            return emp;
        }));
        toast({ title: "Recalculated", description: `${selectedEmployees.length} employees recalculated.` });
        setSelectedEmployees([]);
    };

    const handleApproveSelected = () => {
        setData(data.map(e => selectedEmployees.includes(e.id) ? { ...e, status: "Approved" } : e));
        toast({ title: "Approved", description: `${selectedEmployees.length} employees approved.` });
        setSelectedEmployees([]);
    };

    const handleViewBreakdown = (employee: EmployeeSalaryData) => {
        setSelectedEmployee(employee);
        setBreakdownModalOpen(true);
    };

    const openPaymentModal = (record: EmployeeSalaryData) => {
        setPaymentRecord(record);
        setUpiApp("Google Pay");
        setUpiInput(record.phone_number || record.upi_id || "");
        setUpiError("");
        setEditableAmount(record.net_salary || 0);
        setPaymentStage('details');
        setPaymentModalOpen(true);
    };

    const handleProceedToPay = () => {
        if (!paymentRecord) return;
        const err = validateUpiInput(upiInput);
        if (err) { setUpiError(err); return; }
        setUpiError("");

        setPaymentStage('redirecting');

        const resolvedId = resolveUpiId(upiInput);
        const upiUrl = buildUpiLink(upiApp, resolvedId, paymentRecord.name || "", editableAmount || paymentRecord.net_salary || 0);

        setTimeout(() => {
            window.location.href = upiUrl;
            setTimeout(() => {
                setPaymentStage('processing');
            }, 2000);
        }, 1500);
    };

    const handleMarkAsPaid = () => {
        if (!paymentRecord) return;
        setPaymentStage('success');
    };

    const handleRetry = () => {
        setUpiError("");
        setPaymentStage('details');
    };

    const handlePaymentConfirmed = () => {
        if (!paymentRecord) return;
        const now = new Date().toISOString();
        setData(prev =>
            prev.map(r =>
                r.id === paymentRecord.id
                    ? {
                        ...r,
                        status: "Paid" as const,
                        payment_date: now,
                        payment_method: `UPI - ${upiApp}`,
                        transaction_status: 'success'
                    }
                    : r
            )
        );
        setPaymentModalOpen(false);
        toast({
            title: "✅ Payment Recorded",
            description: `${formatCurrency(editableAmount || paymentRecord.net_salary || 0)} marked as Paid for ${paymentRecord.name} via ${upiApp}.`
        });
    };

    const formatCurrency = (amount: number) => {
        return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(amount || 0);
    };

    const statusBadge = (status: string) => {
        if (status === 'Approved') return 'bg-[#16A34A]/10 text-[#16A34A] border-[#16A34A]/20';
        if (status === 'Calculated') return 'bg-[#2563EB]/10 text-[#2563EB] border-[#2563EB]/20';
        if (status === 'Paid') return 'bg-[#16A34A]/20 text-[#16A34A] border-[#16A34A]/30';
        return 'bg-[#F59E0B]/10 text-[#F59E0B] border-[#F59E0B]/20';
    };

    return (
        <Layout>
            <div className="space-y-6 pb-10">
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                    <div>
                        <h1 className="text-3xl font-display font-bold text-[#1F2937] tracking-tight">Payroll Processing</h1>
                        <p className="text-[#6B7280] mt-1 text-sm">Calculate and process employee salaries for the current pay period.</p>
                    </div>
                    <Button onClick={handleRunPayroll} className="bg-[#2563EB] hover:bg-[#1D4ED8] text-white rounded-xl shadow-sm font-bold text-xs uppercase tracking-widest h-11 px-6 transition-all">
                        <RefreshCw className="mr-2 h-4 w-4" /> Finalize Payroll
                    </Button>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
                    <Card className="bg-white border-[#E5E7EB] rounded-xl shadow-sm">
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-bold text-[#6B7280] uppercase tracking-widest mb-1">Total Employees</p>
                                <p className="text-2xl font-black text-[#1F2937]">{totalEmployees}</p>
                            </div>
                            <div className="bg-[#2563EB]/10 p-3 rounded-xl border border-[#2563EB]/20">
                                <Users className="text-[#2563EB] h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>
                    <Card className="bg-white border-[#E5E7EB] rounded-xl shadow-sm">
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-bold text-[#6B7280] uppercase tracking-widest mb-1">Total Gross</p>
                                <p className="text-2xl font-black text-[#1F2937]">{formatCurrency(totalGrossSalary)}</p>
                            </div>
                            <div className="bg-[#2563EB]/10 p-3 rounded-xl border border-[#2563EB]/20">
                                <TrendingUp className="text-[#2563EB] h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>
                    <Card className="bg-white border-[#E5E7EB] rounded-xl shadow-sm">
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-bold text-[#6B7280] uppercase tracking-widest mb-1">Total Deductions</p>
                                <p className="text-2xl font-black text-[#DC2626]">{formatCurrency(totalDeductions)}</p>
                            </div>
                            <div className="bg-[#DC2626]/10 p-3 rounded-xl border border-[#DC2626]/20">
                                <AlertCircle className="text-[#DC2626] h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>
                    <Card className="bg-white border-[#E5E7EB] rounded-xl shadow-sm">
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-bold text-[#6B7280] uppercase tracking-widest mb-1">Total Net</p>
                                <p className="text-2xl font-black text-[#16A34A]">{formatCurrency(totalNetPayroll)}</p>
                            </div>
                            <div className="bg-[#16A34A]/10 p-3 rounded-xl border border-[#16A34A]/20">
                                <DollarSign className="text-[#16A34A] h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>
                    <Card className="bg-white border-[#E5E7EB] rounded-xl shadow-sm">
                        <CardContent className="p-5 flex items-center justify-between">
                            <div>
                                <p className="text-xs font-bold text-[#6B7280] uppercase tracking-widest mb-1">Pay Period</p>
                                <p className="text-lg font-black text-[#1F2937]">{payPeriodLabel}</p>
                            </div>
                            <div className="bg-[#F59E0B]/10 p-3 rounded-xl border border-[#F59E0B]/20">
                                <Calendar className="text-[#F59E0B] h-6 w-6" />
                            </div>
                        </CardContent>
                    </Card>
                </div>

                <div className="flex flex-col md:flex-row gap-3 items-center justify-between bg-white p-3 rounded-xl border border-[#E5E7EB] shadow-sm">
                    <div className="flex flex-wrap items-center gap-2 w-full md:w-auto">
                        <Input
                            type="month"
                            value={selectedMonth}
                            onChange={(event) => setSelectedMonth(event.target.value)}
                            className="w-[160px] rounded-lg bg-white border-[#E5E7EB] text-[#1F2937]"
                            aria-label="Payroll month"
                        />
                        <div className="relative w-full md:w-64">
                            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-[#6B7280]" />
                            <Input placeholder="Search Employee..." className="pl-9 rounded-lg bg-white border-[#E5E7EB] text-[#1F2937] placeholder:text-[#6B7280] focus:border-[#2563EB]" value={searchTerm} onChange={(e) => setSearchTerm(e.target.value)} />
                        </div>
                        <Button onClick={handleCalculateAll} className="rounded-lg bg-[#2563EB] text-white hover:bg-[#1D4ED8] font-bold text-xs uppercase tracking-widest h-10 transition-all">
                            <RefreshCw className="mr-2 h-4 w-4" /> Refresh Calculations
                        </Button>
                    </div>
                </div>

                {monthHolidays.length > 0 && (
                    <div className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-3">
                        <p className="text-xs font-black uppercase tracking-widest text-blue-800">
                            Company Holidays · {payPeriodLabel}
                        </p>
                        <div className="mt-2 flex flex-wrap gap-2">
                            {monthHolidays.map((holiday: any) => (
                                <span key={holiday.date} className="rounded-lg border border-blue-200 bg-white px-3 py-1.5 text-xs font-bold text-blue-800">
                                    {holiday.name} · {new Date(`${holiday.date}T00:00:00`).toLocaleDateString("en-IN", { day: "2-digit", month: "short" })}
                                </span>
                            ))}
                        </div>
                        <p className="mt-2 text-xs font-medium text-blue-700">
                            These dates are excluded from each employee's total working days and payroll attendance calculation.
                        </p>
                    </div>
                )}

                {selectedMonth === new Date().toISOString().slice(0, 7) && (
                    <p className="text-xs font-medium text-[#6B7280]">
                        Attendance figures are provisional through today; absence deductions use completed working days only.
                    </p>
                )}

                <Card className="bg-white border-[#E5E7EB] shadow-sm overflow-hidden rounded-xl">
                    <div className="p-3 border-b border-[#E5E7EB] bg-transparent flex items-center gap-2">
                        <Button onClick={handleRecalculateSelected} variant="outline" size="sm" disabled={selectedEmployees.length === 0}
                            className="rounded-lg border-[#E5E7EB] text-[#6B7280] hover:bg-white disabled:opacity-50 font-bold text-xs uppercase tracking-widest transition-all">
                            <RefreshCw className="mr-1.5 h-3.5 w-3.5" /> Re-calculate
                        </Button>
                        <Button onClick={handleApproveSelected} variant="outline" size="sm" disabled={selectedEmployees.length === 0}
                            className="rounded-lg text-[#16A34A] border-[#16A34A]/50 hover:bg-[#16A34A]/10 disabled:opacity-50 font-bold text-xs uppercase tracking-widest transition-all">
                            <CheckCircle2 className="mr-1.5 h-3.5 w-3.5" /> Approve Selected
                        </Button>
                        <span className="text-xs font-bold text-[#6B7280] uppercase tracking-widest ml-auto mr-2">{selectedEmployees.length} selected</span>
                    </div>
                    <div className="overflow-x-auto pb-2">
                        <Table className="min-w-[1120px]">
                            <TableHeader className="bg-white/80 border-b border-[#E5E7EB]">
                                <TableRow className="border-none hover:bg-transparent">
                                    <TableHead className="w-[40px] px-2">
                                        <Checkbox checked={selectedEmployees.length === filteredData.length && filteredData.length > 0} onCheckedChange={handleSelectAll}
                                            className="border-[#E5E7EB]" />
                                    </TableHead>
                                    <TableHead className="text-[#6B7280] font-bold text-[10px] uppercase tracking-wider px-2">Employee Name</TableHead>
                                    <TableHead className="text-right text-[#6B7280] font-bold text-[10px] uppercase tracking-wider px-2">Basic Pay</TableHead>
                                    <TableHead className="text-right text-[#6B7280] font-bold text-[10px] uppercase tracking-wider px-2">Attendance</TableHead>
                                    <TableHead className="text-right text-[#6B7280] font-bold text-[10px] uppercase tracking-wider px-2">Overtime</TableHead>
                                    <TableHead className="text-right text-[#2563EB] font-bold text-[10px] uppercase tracking-wider px-2">Allowances</TableHead>
                                    <TableHead className="text-right text-[#DC2626] font-bold text-[10px] uppercase tracking-wider px-2">Deductions</TableHead>
                                    <TableHead className="text-right text-[#16A34A] font-bold text-[10px] uppercase tracking-wider px-2">Net Pay</TableHead>
                                    <TableHead className="text-center text-[#6B7280] font-bold text-[10px] uppercase tracking-wider px-2">Status</TableHead>
                                    <TableHead className="text-center text-[#6B7280] font-bold text-[10px] uppercase tracking-wider px-2">Actions</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                {isLoadingEmployees ? (
                                    <TableRow>
                                        <TableCell colSpan={10} className="h-32 text-center">
                                            <div className="flex flex-col items-center gap-2">
                                                <Loader2 className="h-8 w-8 animate-spin text-[#2563EB] opacity-50" />
                                                <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest">Loading payroll data...</p>
                                            </div>
                                        </TableCell>
                                    </TableRow>
                                ) : filteredData.length === 0 ? (
                                    <TableRow>
                                        <TableCell colSpan={10} className="h-32 text-center">
                                            <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest opacity-50">No employees found</p>
                                        </TableCell>
                                    </TableRow>
                                ) : filteredData.map((c) => (
                                    <TableRow key={c.id} className="border-b border-[#E5E7EB]/50 hover:bg-white/40 transition-colors">
                                        <TableCell className="px-2">
                                            <Checkbox checked={selectedEmployees.includes(c.id)} onCheckedChange={(ch) => handleSelectOne(ch as boolean, c.id)}
                                                className="border-[#E5E7EB]" />
                                        </TableCell>
                                        <TableCell className="px-2">
                                            <div className="flex items-center gap-2">
                                                <Avatar className="h-8 w-8 border border-[#E5E7EB]">
                                                    <AvatarFallback className="bg-[#2563EB]/10 text-[#2563EB] text-[10px] font-black">{(c.name || "").split(' ').map(n => n[0]).join('')}</AvatarFallback>
                                                </Avatar>
                                                <div>
                                                    <div className="font-bold text-xs text-[#1F2937] whitespace-nowrap">{c.name}</div>
                                                    <div className="text-[10px] text-[#6B7280] font-medium">{c.id}</div>
                                                </div>
                                            </div>
                                        </TableCell>
                                        <TableCell className="text-xs text-right text-[#6B7280] font-medium px-2 whitespace-nowrap">{formatCurrency(c.basic_salary)}</TableCell>
                                        <TableCell className="text-xs text-right text-[#6B7280] font-bold px-2 whitespace-nowrap">{formatCurrency(c.attendance_salary || 0)}</TableCell>
                                        <TableCell className="text-xs text-right text-[#2563EB] font-bold px-2 whitespace-nowrap">+{formatCurrency(c.overtime_pay || 0)}</TableCell>
                                        <TableCell className="text-xs text-right text-[#2563EB] font-bold px-2 whitespace-nowrap">+{formatCurrency(c.allowance_total || 0)}</TableCell>
                                        <TableCell className="text-xs text-right text-[#DC2626] font-bold px-2 whitespace-nowrap">-{formatCurrency(c.total_deductions || 0)}</TableCell>
                                        <TableCell className="text-sm font-black text-[#16A34A] text-right px-2 whitespace-nowrap">{formatCurrency(c.net_salary || 0)}</TableCell>
                                        <TableCell className="text-center px-2">
                                            <Badge variant="outline" className={`rounded-full px-3 font-bold text-[10px] uppercase tracking-widest border ${statusBadge(c.status)}`}>
                                                {c.status}
                                            </Badge>
                                        </TableCell>
                                        <TableCell className="text-center px-2">
                                            <div className="flex gap-1 justify-center">
                                                <Button onClick={() => handleViewBreakdown(c)} variant="outline" size="icon" className="h-8 w-8 font-medium">
                                                    <FileText className="w-4 h-4" />
                                                </Button>
                                                {c.status === "Approved" || c.status === "Pending" ? (
                                                    <Button onClick={() => openPaymentModal(c)} size="icon" className="h-8 w-8 bg-[#2563EB] hover:bg-[#1D4ED8] text-white">
                                                        <DollarSign className="w-4 h-4" />
                                                    </Button>
                                                ) : null}
                                            </div>
                                        </TableCell>
                                    </TableRow>
                                ))}
                            </TableBody>
                        </Table>
                    </div>
                </Card>

                {/* Breakdown Modal */}
                <Dialog open={breakdownModalOpen} onOpenChange={setBreakdownModalOpen}>
                    <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto bg-white">
                        <DialogHeader>
                            <DialogTitle className="text-2xl font-black text-[#1F2937]">Salary Breakdown - {selectedEmployee?.name}</DialogTitle>
                        </DialogHeader>
                        {selectedEmployee && (
                            <div className="space-y-6 mt-4">
                                <div className="p-5 bg-emerald-50 rounded-xl border border-emerald-200">
                                    <h3 className="text-lg font-bold text-emerald-900 mb-4 flex items-center gap-2">Earnings & Allowances</h3>
                                    <div className="space-y-3">
                                        <div className="flex justify-between"><span>Basic Salary</span><span className="font-bold">{formatCurrency(selectedEmployee.basic_salary)}</span></div>
                                        <div className="flex justify-between"><span>Attendance Salary</span><span className="font-bold">{formatCurrency(selectedEmployee.attendance_salary || 0)}</span></div>
                                        <div className="flex justify-between"><span>Allowances</span><span className="font-bold text-blue-600">+{formatCurrency(selectedEmployee.allowance_total || 0)}</span></div>
                                        <div className="flex justify-between font-bold pt-3 border-t"><span>Gross Salary</span><span>{formatCurrency(selectedEmployee.gross_salary || 0)}</span></div>
                                    </div>
                                </div>
                                <div className="p-5 bg-rose-50 rounded-xl border border-rose-200">
                                    <h3 className="text-lg font-bold text-rose-900 mb-4 flex items-center gap-2">Deductions</h3>
                                    <div className="space-y-3">
                                        <div className="flex justify-between"><span>PF & Taxes</span><span className="font-bold text-rose-600">-{formatCurrency((selectedEmployee.pf || 0) + (selectedEmployee.tax || 0))}</span></div>
                                        <div className="flex justify-between"><span>Other Deductions</span><span className="font-bold text-rose-600">-{formatCurrency((selectedEmployee.insurance || 0) + (selectedEmployee.late_penalty || 0) + (selectedEmployee.leave_deduction || 0))}</span></div>
                                        <div className="flex justify-between font-bold pt-3 border-t"><span>Total Deductions</span><span>{formatCurrency(selectedEmployee.total_deductions || 0)}</span></div>
                                    </div>
                                </div>
                                <div className="p-6 bg-[#16A34A] rounded-xl text-white">
                                    <div className="flex justify-between items-center">
                                        <div><p className="text-sm opacity-80 uppercase tracking-widest mb-1">Net Pay</p><p className="text-4xl font-black">{formatCurrency(selectedEmployee.net_salary || 0)}</p></div>
                                        <DollarSign className="w-12 h-12 opacity-30" />
                                    </div>
                                </div>
                                <div className="flex gap-3 pt-4 border-t">
                                    <Button onClick={() => setBreakdownModalOpen(false)} variant="outline" className="flex-1">Close</Button>
                                    <Button onClick={() => {
                                        setData(data.map(e => e.id === selectedEmployee.id ? { ...e, status: "Approved" } : e));
                                        setBreakdownModalOpen(false);
                                        toast({ title: "Approved" });
                                    }} className="flex-1 bg-[#16A34A] hover:bg-[#15803D] text-white">Approve Salary</Button>
                                </div>
                            </div>
                        )}
                    </DialogContent>
                </Dialog>

                {/* Payment Modal */}
                <Dialog open={paymentModalOpen} onOpenChange={setPaymentModalOpen}>
                    <DialogContent className="bg-white max-w-md">
                        <DialogHeader><DialogTitle>Disburse Salary</DialogTitle></DialogHeader>
                        {paymentRecord && (
                            <div className="space-y-4 pt-4">
                                <div className="flex justify-between"><span>Employee</span><span className="font-bold">{paymentRecord.name}</span></div>
                                <div className="flex justify-between"><span>Amount</span><span className="font-bold text-[#16A34A]">{formatCurrency(paymentRecord.net_salary || 0)}</span></div>
                                <div className="space-y-2">
                                    <label className="text-sm font-medium">UPI ID / Mobile</label>
                                    <Input value={upiInput} onChange={e => setUpiInput(e.target.value)} placeholder="employee@upi" />
                                </div>
                                <Button onClick={handleProceedToPay} className="w-full bg-[#2563EB] text-white">Proceed to Payment</Button>
                            </div>
                        )}
                    </DialogContent>
                </Dialog>

            </div>
        </Layout>
    );
}
