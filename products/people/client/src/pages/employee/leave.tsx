import { useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { Calendar as CalendarComponent } from "@/components/ui/calendar";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { format, differenceInDays } from "date-fns";
import { CalendarIcon, Clock, AlertCircle, CheckCircle2, XCircle, Loader2, FileText, Plane, Stethoscope, Banknote } from "lucide-react";
import { cn } from "@/lib/utils";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { useAuth } from "@/hooks/use-auth-hook";
import { useLeaveRequests, useCreateLeaveRequest } from "@/hooks/use-leave";

export default function EmployeeLeave() {
    const { user } = useAuth();
    const [fromDate, setFromDate] = useState<Date | undefined>(new Date());
    const [toDate, setToDate] = useState<Date | undefined>(new Date());
    const [leaveDuration, setLeaveDuration] = useState("full");
    const [halfSession, setHalfSession] = useState("first");
    const [leaveType, setLeaveType] = useState("Casual Leave");
    const [reason, setReason] = useState("");
    const [rangeHolidays, setRangeHolidays] = useState<any[]>([]);

    const { data: history, isLoading: loading, refetch } = useLeaveRequests({ poll: false });
    const createLeave = useCreateLeaveRequest();

    useEffect(() => {
        if (!fromDate || !toDate) {
            setRangeHolidays([]);
            return;
        }
        const start = format(fromDate, "yyyy-MM-dd");
        const end = format(leaveDuration === "half" ? fromDate : toDate, "yyyy-MM-dd");
        fetchWithAuth(`/api/attendance/holidays?start_date=${start}&end_date=${end}`)
            .then((response) => response.json())
            .then((result) => setRangeHolidays(result.success && Array.isArray(result.data) ? result.data : []))
            .catch(() => setRangeHolidays([]));
    }, [fromDate, toDate, leaveDuration]);

    const holidayDateKeys = new Set(rangeHolidays.map((holiday: any) => holiday.date));
    const calendarDays = fromDate && toDate && toDate >= fromDate
        ? differenceInDays(toDate, fromDate) + 1
        : 0;
    const totalDays = leaveDuration === "half"
        ? (fromDate && holidayDateKeys.has(format(fromDate, "yyyy-MM-dd")) ? 0 : 0.5)
        :
        (fromDate && toDate && toDate >= fromDate)
            ? Math.max(0, calendarDays - rangeHolidays.length)
            : 0;

    const handleApplyLeave = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!fromDate || !toDate) return toast.error("Please select start and end dates.");
        if (!reason.trim()) return toast.error("Please provide a reason for your leave.");
        if (toDate < fromDate) return toast.error("End date cannot be before the start date.");
        if (totalDays <= 0) return toast.error("The selected date is a company holiday, so leave is not required.");

        try {
            await createLeave.mutateAsync({
                leaveType,
                startDate: fromDate,
                endDate: leaveDuration === "half" ? fromDate : toDate,
                reason,
                total_days: totalDays
            });
            toast.success("Your leave request has been submitted and is awaiting approval.");
            setReason("");
            setFromDate(new Date());
            setToDate(new Date());
        } catch (e: any) {
            toast.error(e.message || "Failed to submit leave request. Please try again.");
        }
    };

    const handleCancelRequest = async (leaveId: number) => {
        if (!confirm("Are you sure you want to cancel this leave application?")) return;
        try {
            const res = await fetchWithAuth(`/api/leave/cancel/${leaveId}`, { method: "DELETE" });
            const result = await res.json();
            if (res.ok && result.success) {
                toast.success("Your leave application has been cancelled.");
                refetch();
            } else {
                toast.error(result.message || "Could not cancel the request.");
            }
        } catch {
            toast.error("Network error. Please check your connection.");
        }
    };

    const getStatusBadge = (status: string) => {
        const s = status?.toLowerCase();
        if (s === "approved") return (
            <Badge className="bg-emerald-100 text-emerald-700 border border-emerald-200 gap-1.5 font-semibold">
                <CheckCircle2 className="h-3 w-3" /> Approved
            </Badge>
        );
        if (s === "rejected") return (
            <Badge className="bg-red-100 text-red-700 border border-red-200 gap-1.5 font-semibold">
                <XCircle className="h-3 w-3" /> Rejected
            </Badge>
        );
        return (
            <Badge className="bg-amber-100 text-amber-700 border border-amber-200 gap-1.5 font-semibold">
                <Clock className="h-3 w-3" /> Pending
            </Badge>
        );
    };

    const leaveTypeIcon = (type: string) => {
        if (type?.toLowerCase().includes("sick")) return <Stethoscope className="h-4 w-4 text-blue-500" />;
        if (type?.toLowerCase().includes("loss") || type?.toLowerCase().includes("pay")) return <Banknote className="h-4 w-4 text-orange-500" />;
        return <Plane className="h-4 w-4 text-indigo-500" />;
    };

    return (
        <Layout>
            <div className="w-full min-w-0 space-y-6 pb-16">

                {/* Header */}
                <div className="bg-white p-7 rounded-2xl border border-gray-200 shadow-sm">
                    <h1 className="text-2xl font-bold text-gray-900">Leave & Approvals</h1>
                    <p className="text-gray-500 mt-1 text-sm">Apply for leave and track the status of your requests.</p>
                </div>

                {/* Leave Balance Summary */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    {[
                        { label: "Casual Leave", emoji: "🌴", color: "bg-indigo-50 border-indigo-200", text: "text-indigo-900", labelColor: "text-indigo-600/70" },
                        { label: "Sick Leave", emoji: "🤒", color: "bg-blue-50 border-blue-200", text: "text-blue-900", labelColor: "text-blue-600/70" },
                    ].map((card) => (
                        <Card key={card.label} className={cn("rounded-2xl border transition-all hover:-translate-y-1 hover:shadow-md", card.color)}>
                            <CardContent className="p-6 flex items-center gap-5">
                                <div className="text-4xl drop-shadow-sm bg-white p-3 rounded-xl border border-black/5">{card.emoji}</div>
                                <div>
                                    <p className={cn("text-[11px] font-black uppercase tracking-[0.2em] mb-1", card.labelColor)}>Leave Type</p>
                                    <p className={cn("font-black text-2xl tracking-tight font-display", card.text)}>{card.label}</p>
                                </div>
                            </CardContent>
                        </Card>
                    ))}
                </div>

                {/* Apply for Leave Form */}
                <Card className="bg-white border-gray-200 rounded-2xl shadow-sm">
                    <div className="p-6 border-b border-gray-100 flex items-center gap-3">
                        <div className="p-2 bg-indigo-50 rounded-lg border border-indigo-100">
                            <Clock className="h-5 w-5 text-indigo-600" />
                        </div>
                        <div>
                            <h2 className="text-base font-bold text-gray-900">Apply for Leave</h2>
                            <p className="text-xs text-gray-500 mt-0.5">Fill in the details below to submit your leave request.</p>
                        </div>
                    </div>
                    <CardContent className="p-6">
                        <form onSubmit={handleApplyLeave} className="space-y-6">

                            {/* Leave Type & Duration */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                <div className="space-y-2">
                                    <Label className="text-sm font-semibold text-gray-700">Leave Type <span className="text-red-500">*</span></Label>
                                    <Select value={leaveType} onValueChange={setLeaveType}>
                                        <SelectTrigger className="w-full h-11 bg-gray-50 text-gray-800 border-gray-200 rounded-lg focus:ring-indigo-500 focus:border-indigo-400">
                                            <SelectValue />
                                        </SelectTrigger>
                                        <SelectContent className="bg-white border-gray-200 text-gray-800">
                                            <SelectItem value="Casual Leave">🌴 Casual Leave</SelectItem>
                                            <SelectItem value="Sick Leave">🤒 Sick Leave</SelectItem>
                                        </SelectContent>
                                    </Select>
                                </div>

                                <div className="space-y-2">
                                    <Label className="text-sm font-semibold text-gray-700">Duration <span className="text-red-500">*</span></Label>
                                    <RadioGroup value={leaveDuration} onValueChange={setLeaveDuration} className="flex gap-3">
                                        {[{ value: "full", label: "Full Day" }, { value: "half", label: "Half Day" }].map((opt) => (
                                            <div
                                                key={opt.value}
                                                className={cn(
                                                    "flex items-center gap-2.5 px-4 py-3 rounded-lg border cursor-pointer flex-1 transition-all",
                                                    leaveDuration === opt.value
                                                        ? "bg-indigo-50 border-indigo-300 text-indigo-700"
                                                        : "bg-gray-50 border-gray-200 text-gray-600 hover:border-gray-300"
                                                )}
                                            >
                                                <RadioGroupItem value={opt.value} id={`dur-${opt.value}`} className="text-indigo-600" />
                                                <Label htmlFor={`dur-${opt.value}`} className="cursor-pointer font-semibold text-sm">{opt.label}</Label>
                                            </div>
                                        ))}
                                    </RadioGroup>
                                </div>
                            </div>

                            {/* Half Day Session Picker */}
                            {leaveDuration === "half" && (
                                <div className="space-y-2 animate-in fade-in slide-in-from-top-1 duration-300 p-4 bg-amber-50 border border-amber-200 rounded-xl">
                                    <Label className="text-sm font-semibold text-amber-900">Which half? <span className="text-red-500">*</span></Label>
                                    <RadioGroup value={halfSession} onValueChange={setHalfSession} className="flex gap-6">
                                        {[{ v: "first", label: "First Half (Morning)" }, { v: "second", label: "Second Half (Afternoon)" }].map((opt) => (
                                            <div
                                                key={opt.v}
                                                className={cn(
                                                    "flex items-center gap-2 rounded-lg border px-3 py-2 transition-all",
                                                    halfSession === opt.v
                                                        ? "border-amber-500 bg-amber-200 text-amber-950 ring-2 ring-amber-300"
                                                        : "border-amber-200 bg-amber-50 text-amber-800"
                                                )}
                                            >
                                                <RadioGroupItem value={opt.v} id={`half-${opt.v}`} className="text-amber-600" />
                                                <Label htmlFor={`half-${opt.v}`} className="cursor-pointer text-sm font-medium text-current">{opt.label}</Label>
                                            </div>
                                        ))}
                                    </RadioGroup>
                                </div>
                            )}

                            {/* Date Pickers */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                                <div className="space-y-2">
                                    <Label className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.2em] ml-2">Start Date <span className="text-red-500">*</span></Label>
                                    <div className="relative relative-date-wrapper">
                                        <input
                                            type="date"
                                            value={fromDate ? format(fromDate, 'yyyy-MM-dd') : ''}
                                            onChange={(e) => setFromDate(e.target.value ? new Date(e.target.value) : undefined)}
                                            className="w-full h-14 bg-white border border-[#E5E7EB] rounded-2xl font-bold shadow-sm px-4 focus:ring-2 focus:outline-none focus:ring-blue-500/20 text-[#1F2937]"
                                        />
                                    </div>
                                </div>
                                <div className="space-y-2">
                                    <Label className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.2em] ml-2">End Date <span className="text-red-500">*</span></Label>
                                    <div className="relative relative-date-wrapper">
                                        <input
                                            type="date"
                                            value={toDate ? format(toDate, 'yyyy-MM-dd') : ''}
                                            min={fromDate ? format(fromDate, 'yyyy-MM-dd') : undefined}
                                            onChange={(e) => setToDate(e.target.value ? new Date(e.target.value) : undefined)}
                                            disabled={leaveDuration === "half"}
                                            className={cn(
                                                "w-full h-14 bg-white border border-[#E5E7EB] rounded-2xl font-bold shadow-sm px-4 focus:ring-2 focus:outline-none focus:ring-blue-500/20 text-[#1F2937]",
                                                leaveDuration === "half" && "opacity-50 cursor-not-allowed bg-gray-50"
                                            )}
                                        />
                                    </div>
                                </div>
                            </div>

                            {/* Total Days Summary */}
                            <div className="bg-indigo-50 border border-indigo-100 rounded-lg px-5 py-3 flex items-center justify-between">
                                <span className="text-sm font-semibold text-indigo-700">Total Days Requested</span>
                                <span className="font-bold text-indigo-800 text-base">{totalDays} {totalDays === 1 ? "Day" : "Days"}</span>
                            </div>
                            {rangeHolidays.length > 0 && (
                                <div className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-800">
                                    <p className="font-bold">Company holiday excluded from leave:</p>
                                    <p className="mt-1">
                                        {rangeHolidays.map((holiday: any) => `${holiday.name} (${format(new Date(`${holiday.date}T00:00:00`), "dd MMM")})`).join(", ")}
                                    </p>
                                </div>
                            )}

                            {/* Reason */}
                            <div className="space-y-2">
                                <Label className="text-sm font-semibold text-gray-700">Reason for Leave <span className="text-red-500">*</span></Label>
                                <Textarea
                                    value={reason}
                                    onChange={(e) => setReason(e.target.value)}
                                    placeholder="Briefly describe the reason for your leave..."
                                    className="bg-gray-50 text-gray-800 border-gray-200 min-h-[110px] rounded-lg focus:ring-indigo-500 focus:border-indigo-400 placeholder:text-gray-400 text-sm"
                                />
                            </div>

                            {/* Info Notice */}
                            <div className="flex gap-3 p-4 bg-blue-50 border border-blue-100 rounded-xl">
                                <AlertCircle className="h-5 w-5 text-blue-500 shrink-0 mt-0.5" />
                                <p className="text-sm text-blue-700 font-medium leading-relaxed">
                                    Your leave request will be sent to your reporting manager for approval. You'll be notified once it is reviewed.
                                </p>
                            </div>

                            {/* Actions */}
                            <div className="flex justify-end gap-3 pt-2 border-t border-gray-100">
                                <Button
                                    type="button"
                                    variant="outline"
                                    className="border-gray-200 text-gray-600 hover:bg-gray-50 rounded-lg px-6 h-11"
                                    onClick={() => { setReason(""); setFromDate(new Date()); setToDate(new Date()); }}
                                >
                                    Clear
                                </Button>
                                <Button
                                    type="submit"
                                    disabled={createLeave.isPending}
                                    className="bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg px-8 h-11 font-semibold shadow-sm transition-all"
                                >
                                    {createLeave.isPending ? (
                                        <><Loader2 className="h-4 w-4 animate-spin mr-2" /> Submitting...</>
                                    ) : "Submit Request"}
                                </Button>
                            </div>
                        </form>
                    </CardContent>
                </Card>

                {/* Leave History */}
                <Card className="bg-white border-gray-200 rounded-2xl shadow-sm overflow-hidden">
                    <div className="p-6 border-b border-gray-100 flex items-center gap-3">
                        <div className="p-2 bg-emerald-50 rounded-lg border border-emerald-100">
                            <FileText className="h-5 w-5 text-emerald-600" />
                        </div>
                        <div>
                            <h2 className="text-base font-bold text-gray-900">My Leave History</h2>
                            <p className="text-xs text-gray-500 mt-0.5">All your past and current leave applications.</p>
                        </div>
                    </div>

                    <div className="w-full overflow-x-auto">
                        <table className="w-full min-w-[980px] table-fixed border-collapse text-left">
                            <colgroup>
                                <col className="w-[15%]" />
                                <col className="w-[16%]" />
                                <col className="w-[7%]" />
                                <col className="w-[22%]" />
                                <col className="w-[14%]" />
                                <col className="w-[14%]" />
                                <col className="w-[12%]" />
                            </colgroup>
                            <thead>
                                <tr className="border-b border-gray-100 bg-gray-50">
                                    {["Leave Type", "Date Range", "Days", "Reason", "Applied On", "Status", "Action"].map((h) => (
                                        <th key={h} className={cn("py-3.5 px-5 text-xs font-semibold uppercase tracking-wider text-gray-500", h === "Action" && "text-right")}>
                                            {h}
                                        </th>
                                    ))}
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-100">
                                {loading ? (
                                    <tr>
                                        <td colSpan={7} className="py-16 text-center">
                                            <Loader2 className="h-7 w-7 animate-spin mx-auto text-indigo-400 mb-3" />
                                            <p className="text-sm text-gray-500 font-medium">Loading your leave records...</p>
                                        </td>
                                    </tr>
                                ) : history.length === 0 ? (
                                    <tr>
                                        <td colSpan={7} className="py-16 text-center">
                                            <div className="flex flex-col items-center opacity-50">
                                                <Plane className="h-12 w-12 text-gray-300 mb-3" />
                                                <p className="text-sm font-semibold text-gray-500">No leave requests found.</p>
                                                <p className="text-xs text-gray-400 mt-1">Your leave applications will appear here once submitted.</p>
                                            </div>
                                        </td>
                                    </tr>
                                ) : (
                                    (history as any[]).map((log) => (
                                        <tr key={log.id} className="hover:bg-gray-50">
                                            <td className="py-4 px-5">
                                                <div className="flex items-center gap-2 font-semibold text-gray-800 text-sm">
                                                    {leaveTypeIcon(log.leaveType)}
                                                    {log.leaveType}
                                                </div>
                                            </td>
                                            <td className="py-4 px-5 text-sm text-gray-600 whitespace-nowrap">
                                                {format(new Date(log.startDate), "dd MMM")} – {format(new Date(log.endDate), "dd MMM yyyy")}
                                            </td>
                                            <td className="py-4 px-5 text-sm font-medium text-gray-700">
                                                {log.totalDays ?? differenceInDays(new Date(log.endDate), new Date(log.startDate)) + 1}d
                                            </td>
                                            <td className="truncate py-4 px-5 text-sm text-gray-500" title={log.reason || "No reason provided"}>
                                                {log.reason || "—"}
                                            </td>
                                            <td className="py-4 px-5 text-sm text-gray-500 whitespace-nowrap">
                                                {format(new Date(log.appliedDate), "dd MMM yyyy")}
                                            </td>
                                            <td className="py-4 px-5">
                                                {getStatusBadge(log.status)}
                                                {log.status === "rejected" && (log as any).admin_remark && (
                                                    <div className="mt-2 text-[10px] bg-red-50 text-red-600 p-2 rounded-lg border border-red-100 italic font-medium">
                                                        Reason: {(log as any).admin_remark}
                                                    </div>
                                                )}
                                            </td>
                                            <td className="py-4 px-5 text-right">
                                                {log.status === "pending" ? (
                                                    <Button
                                                        onClick={() => handleCancelRequest(log.id)}
                                                        variant="ghost"
                                                        className="h-8 px-3 text-xs font-semibold text-red-600 hover:bg-red-50 hover:text-red-700 rounded-lg border border-transparent hover:border-red-100"
                                                    >
                                                        Cancel
                                                    </Button>
                                                ) : (
                                                    <span className="text-gray-300 px-3">—</span>
                                                )}
                                            </td>
                                        </tr>
                                    ))
                                )}
                            </tbody>
                        </table>
                    </div>
                </Card>

            </div>
        </Layout>
    );
}
