import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Download, CalendarDays, FileText, Plane, ArrowRight, IndianRupee, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";
import { downloadPayslip } from "@/lib/payslip-download";
import { useAuth } from "@/hooks/use-auth-hook";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";
import { format } from "date-fns";
import { useState, useEffect } from "react";

interface PayslipRecord {
    id: number;
    month: string;
    basic_salary: number;
    allowances: number;
    allowance_type?: string | null;
    allowance_reason?: string | null;
    allowance_manually_updated?: boolean;
    net_salary: number;
    status: string;
    payment_date: string | null;
}
export default function EmployeeReports() {
    const { user } = useAuth();
    const employeeId = user?.employee_id || user?.id;
    const [payslips, setPayslips] = useState<PayslipRecord[]>([]);
    const [loadingPayslips, setLoadingPayslips] = useState(true);
    const [downloadingPayslipId, setDownloadingPayslipId] = useState<number | null>(null);

    useEffect(() => {
        if (!employeeId) return;
        const searchMonth = new URLSearchParams(window.location.search).get('month');

        setLoadingPayslips(true);
        fetchWithAuth(`/api/admin/payroll/employee/${employeeId}`)
            .then(r => r.json())
            .then(d => {
                if (d.success) {
                    const data = d.data || [];
                    setPayslips(data);

                    // Auto-print if month specified
                    if (searchMonth) {
                        const target = data.find((p: PayslipRecord) => p.month === searchMonth);
                        if (target && target.status === 'Paid') {
                            setTimeout(() => handlePayslipDownload(target), 1000);
                        }
                    }
                }
            })
            .catch(() => setPayslips([]))
            .finally(() => setLoadingPayslips(false));
    }, [employeeId]);

    const reports = [
        {
            id: "attendance",
            title: "Attendance Report",
            icon: <CalendarDays className="h-6 w-6 text-indigo-600" />,
            color: "text-indigo-600",
            desc: "Detailed log of your daily check-ins, check-outs, and working hours.",
            bg: "bg-indigo-100 border-indigo-300",
            cardClass: "bg-indigo-50 border-indigo-200 hover:border-indigo-400 hover:shadow-lg",
            btnText: "Generate Now"
        },
        {
            id: "leave",
            title: "Leave Summary",
            icon: <Plane className="h-6 w-6 text-emerald-600" />,
            color: "text-emerald-600",
            desc: "History of applied leaves, approvals, and your current balance.",
            bg: "bg-emerald-100 border-emerald-300",
            cardClass: "bg-emerald-50 border-emerald-200 hover:border-emerald-400 hover:shadow-lg",
            btnText: "Download CSV"
        },
        {
            id: "tax",
            title: "Tax Computations",
            icon: <FileText className="h-6 w-6 text-amber-600" />,
            color: "text-amber-600",
            desc: "Detailed breakdown of your tax deductions, PF, and statutory compliance.",
            bg: "bg-amber-100 border-amber-300",
            cardClass: "bg-amber-50 border-amber-200 hover:border-amber-400 hover:shadow-lg",
            btnText: "Generate Now"
        }
    ];

    const formatTime = (timeStr: string | null) => {
        if (!timeStr) return "-";
        const m = timeStr.match(/(\d{1,2}):(\d{2})/);
        if (m) { let h = parseInt(m[1]); return `${h % 12 || 12}:${m[2]} ${h >= 12 ? 'pm' : 'am'}`; }
        return "-";
    };

    const formatDecimalToDuration = (v: string | number | null) => {
        const h = parseFloat(String(v || 0));
        if (isNaN(h) || h === 0) return "0h 0m";
        return `${Math.floor(h)}h ${Math.round((h - Math.floor(h)) * 60)}m`;
    };

    const getLiveDuration = (t: string | null) => {
        if (!t) return "0h 0m";
        try {
            const m = t.match(/(\d{1,2}):(\d{2})/);
            if (!m) return "0h 0m";
            const now = new Date(), start = new Date(now);
            start.setHours(parseInt(m[1]), parseInt(m[2]), 0);
            const diff = now.getTime() - start.getTime();
            if (diff < 0) return "0h 0m";
            const total = Math.floor(diff / 60000);
            return `${Math.floor(total / 60)}h ${total % 60}m`;
        } catch { return "0h 0m"; }
    };

    const downloadFile = (content: string, filename: string) => {
        const a = Object.assign(document.createElement("a"), {
            href: URL.createObjectURL(new Blob([content], { type: "text/csv;charset=utf-8;" })),
            download: filename
        });
        document.body.appendChild(a); a.click(); document.body.removeChild(a);
    };

    const generateAttendanceReport = async () => {
        if (!employeeId) return;
        toast.info("Generating attendance report...");
        try {
            const res = await fetchWithAuth(`/api/attendance/employee/${employeeId}`);
            const json = await res.json();
            if (json.success && json.data.records) {
                const todayStr = format(new Date(), "yyyy-MM-dd");
                const headers = ["Date,In,Out,Duration,Status"];
                const rows = json.data.records.map((r: any) => {
                    const isToday = format(new Date(r.date), "yyyy-MM-dd") === todayStr;
                    const isActive = isToday && r.check_in_time && !r.check_out_time;
                    return `${format(new Date(r.date), "dd MMM yyyy")},${formatTime(r.check_in_time)},${formatTime(r.check_out_time)},${isActive ? getLiveDuration(r.check_in_time) : formatDecimalToDuration(r.total_hours)},${r.status || "Present"}`;
                });
                downloadFile(headers.concat(rows).join("\n"), `Attendance_Report_${user?.username || "Employee"}.csv`);
                toast.success("Attendance report downloaded");
            }
        } catch { toast.error("Failed to generate report"); }
    };

    const generateLeaveReport = async () => {
        if (!employeeId) return;
        toast.info("Generating leave report...");
        try {
            const res = await fetchWithAuth(`/api/leave/history/${employeeId}`);
            const json = await res.json();
            if (json.success && json.data) {
                const headers = ["Leave Type,Start Date,End Date,Days,Status"];
                const rows = json.data.map((r: any) =>
                    `${r.leave_type},${format(new Date(r.start_date), "dd MMM yyyy")},${format(new Date(r.end_date), "dd MMM yyyy")},${r.total_days},${r.status}`
                );
                downloadFile(headers.concat(rows).join("\n"), `Leave_Summary_${user?.username}.csv`);
                toast.success("Leave summary downloaded");
            }
        } catch { toast.error("Failed to generate report"); }
    };

    const handleReportClick = (id: string) => {
        if (id === "attendance") generateAttendanceReport();
        else if (id === "leave") generateLeaveReport();
        else toast.info("Tax reports are not yet available for this financial year.");
    };

    const handlePayslipDownload = async (record: PayslipRecord) => {
        if (downloadingPayslipId !== null) return;

        setDownloadingPayslipId(record.id);
        try {
            await downloadPayslip({
                employeeName: user?.name || "",
                department: user?.department || "Staff",
                month: record.month,
                basicSalary: record.basic_salary,
                allowances: record.allowances,
                allowanceType: record.allowance_type,
                allowanceReason: record.allowance_reason,
                netSalary: record.net_salary,
                paymentDate: record.payment_date,
            });
            toast.success("Payslip prepared", {
                description: "Select Save as PDF in the print window to download your payslip.",
            });
        } catch (error) {
            toast.error("Unable to prepare payslip", {
                description: error instanceof Error ? error.message : "Please try again.",
            });
        } finally {
            setDownloadingPayslipId(null);
        }
    };

    const fmt = (n: number) =>
        new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(n || 0);

    return (
        <Layout>
            <div className="max-w-7xl mx-auto space-y-8 pb-16 animate-in fade-in duration-500">

                {/* Header */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-6 rounded-2xl border border-[#E5E7EB] shadow-sm relative overflow-hidden">
                    <div className="absolute top-0 right-0 w-[400px] h-[400px] bg-[#00BCD4]/10 rounded-full blur-[100px] -z-10 pointer-events-none" />
                    <div>
                        <h1 className="text-3xl font-display font-bold text-[#1F2937] tracking-tight">My Reports</h1>
                        <p className="text-[#6B7280] mt-1 text-sm leading-relaxed">Generate and download official reports and payslips for your personal records.</p>
                    </div>
                </div>

                {/* Reports Grid */}
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                    {reports.map((report) => (
                        <Card
                            key={report.id}
                            onClick={() => handleReportClick(report.id)}
                            className={cn("rounded-2xl hover:-translate-y-1 transition-all group overflow-hidden cursor-pointer", report.cardClass)}
                        >
                            <CardContent className="p-6 md:p-8 flex flex-col h-full bg-white/40 group-hover:bg-white/60 transition-colors duration-500">
                                <div className={`h-14 w-14 rounded-xl ${report.bg} flex items-center justify-center mb-6 group-hover:scale-110 transition-transform duration-300 shadow-inner border`}>
                                    {report.icon}
                                </div>
                                <h3 className="text-xl font-black text-gray-900 mb-2">{report.title}</h3>
                                <p className="text-gray-600 font-medium text-sm leading-relaxed mb-8 flex-1">{report.desc}</p>
                                <div className="mt-auto pt-4 border-t border-gray-200/50 flex items-center justify-between">
                                    <span className={cn("text-[11px] font-black uppercase tracking-widest", report.color)}>{report.btnText}</span>
                                    <Button variant="ghost" size="icon" className={cn("h-8 w-8 rounded-full bg-white opacity-0 group-hover:opacity-100 transition-all group-hover:translate-x-1 shadow-sm border border-gray-100", report.color)}>
                                        {report.btnText.includes('Download') ? <Download className="h-4 w-4" /> : <ArrowRight className="h-4 w-4" />}
                                    </Button>
                                </div>
                            </CardContent>
                        </Card>
                    ))}
                </div>

                {/* ── MY PAYSLIPS SECTION ── */}
                <div>
                    <div className="flex items-center gap-3 mb-4">
                        <div className="p-2 bg-blue-100 rounded-xl border border-blue-200">
                            <IndianRupee className="h-5 w-5 text-blue-600" />
                        </div>
                        <div>
                            <h2 className="text-xl font-black text-[#1F2937] tracking-tight">My Payslips</h2>
                            <p className="text-[#6B7280] text-xs font-medium mt-0.5">Download your official salary slip for each month</p>
                        </div>
                    </div>

                    {loadingPayslips ? (
                        <div className="flex items-center gap-3 py-10 text-[#6B7280] justify-center">
                            <RefreshCw className="w-4 h-4 animate-spin" />
                            <span className="text-sm font-bold">Loading payslips...</span>
                        </div>
                    ) : payslips.length === 0 ? (
                        <div className="bg-white border border-[#E5E7EB] rounded-2xl p-10 text-center">
                            <IndianRupee className="w-10 h-10 opacity-20 mx-auto mb-3 text-[#6B7280]" />
                            <p className="text-sm font-bold text-[#6B7280] uppercase tracking-widest opacity-60">No payslips available yet</p>
                            <p className="text-xs text-[#6B7280] opacity-40 mt-1">Your payslips will appear here once salary is processed by admin.</p>
                        </div>
                    ) : (
                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                            {payslips.map((p) => {
                                const monthLabel = (() => {
                                    try {
                                        const [y, m] = p.month.split("-");
                                        return new Date(Number(y), Number(m) - 1, 1).toLocaleString("en-IN", { month: "long", year: "numeric" });
                                    } catch { return p.month; }
                                })();
                                return (
                                    <div key={p.id} className="bg-white border border-[#E5E7EB] rounded-2xl p-5 hover:border-blue-300 hover:shadow-md transition-all group">
                                        <div className="flex justify-between items-start mb-4">
                                            <div>
                                                <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest mb-1">Pay Period</p>
                                                <p className="font-black text-[#1F2937] text-sm">{monthLabel}</p>
                                            </div>
                                            <span className={`px-2.5 py-1 rounded-full text-[10px] font-black uppercase tracking-wide ${p.status === "Paid" ? "bg-emerald-100 text-emerald-700" : "bg-amber-50 text-amber-600 border border-amber-200"}`}>
                                                {p.status}
                                            </span>
                                        </div>
                                        <div className="mb-4">
                                            <p className="text-[10px] text-[#6B7280] font-bold uppercase tracking-widest mb-1">Net Pay</p>
                                            <p className="text-2xl font-black text-emerald-700">{fmt(p.net_salary)}</p>
                                        </div>
                                        <div className="text-[11px] text-[#6B7280] font-medium mb-4">
                                            Basic: {fmt(p.basic_salary)}
                                            {p.allowances > 0 && ` · ${p.allowance_type || "Allowances"}: ${fmt(p.allowances)}`}
                                        </div>
                                        {p.allowances > 0 && p.allowance_reason && (
                                            <p className="mb-4 rounded-lg bg-blue-50 px-3 py-2 text-xs font-medium text-blue-700">
                                                Admin reason: {p.allowance_reason}
                                            </p>
                                        )}
                                        {p.status === "Paid" ? (
                                            <Button
                                                onClick={() => handlePayslipDownload(p)}
                                                disabled={downloadingPayslipId !== null}
                                                aria-label={`Download payslip for ${monthLabel}`}
                                                className="w-full h-10 rounded-xl bg-[#2563EB] hover:bg-[#1D4ED8] text-white font-bold text-xs gap-2 shadow-sm transition-all hover:shadow-md disabled:cursor-wait"
                                            >
                                                {downloadingPayslipId === p.id ? (
                                                    <><RefreshCw className="h-3.5 w-3.5 animate-spin" /> Preparing PDF...</>
                                                ) : (
                                                    <><Download className="h-3.5 w-3.5" /> Download Payslip</>
                                                )}
                                            </Button>
                                        ) : (
                                            <Button disabled variant="outline" className="w-full h-9 rounded-xl text-xs font-bold border-[#E5E7EB] text-[#6B7280]">
                                                Awaiting Payment
                                            </Button>
                                        )}
                                    </div>
                                );
                            })}
                        </div>
                    )}
                </div>

            </div>
        </Layout>
    );
}
