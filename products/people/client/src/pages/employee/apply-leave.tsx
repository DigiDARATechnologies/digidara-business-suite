import { useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Calendar as CalendarComponent } from "@/components/ui/calendar";
import { format, differenceInDays } from "date-fns";
import { CalendarIcon, Upload, ArrowLeft, Send, Loader2, ShieldCheck, CheckCircle2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { toast } from "sonner";
import { useLocation } from "wouter";
import { useAuth } from "@/hooks/use-auth-hook";
import { useCreateLeaveRequest } from "@/hooks/use-leave";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export default function EmployeeApplyLeave() {
    const [, setLocation] = useLocation();
    const { user } = useAuth();
    const createLeave = useCreateLeaveRequest();

    // Form state
    const [leaveType, setLeaveType] = useState<string>("");
    const [startDate, setStartDate] = useState<Date | undefined>();
    const [endDate, setEndDate] = useState<Date | undefined>();
    const [reason, setReason] = useState("");
    const [contact, setContact] = useState("");
    const [rangeHolidays, setRangeHolidays] = useState<any[]>([]);

    // Auto calculated total days
    useEffect(() => {
        if (!startDate || !endDate || endDate < startDate) {
            setRangeHolidays([]);
            return;
        }
        const start = format(startDate, "yyyy-MM-dd");
        const end = format(endDate, "yyyy-MM-dd");
        fetchWithAuth(`/api/attendance/holidays?start_date=${start}&end_date=${end}`)
            .then((response) => response.json())
            .then((result) => setRangeHolidays(result.success && Array.isArray(result.data) ? result.data : []))
            .catch(() => setRangeHolidays([]));
    }, [startDate, endDate]);

    const totalDays = (startDate && endDate && endDate >= startDate)
        ? Math.max(0, differenceInDays(endDate, startDate) + 1 - rangeHolidays.length)
        : 0;

    const [isSubmitted, setIsSubmitted] = useState(false);
    const [statusText, setStatusText] = useState<string>("");

    const handleSubmit = async (e: React.FormEvent) => {
        if (e) {
            e.preventDefault();
            e.stopPropagation();
        }
        
        window.alert("🚀 SUBMIT INITIATED: Starting Leave Application Process!");
        setStatusText("Validating form...");

        try {
            // 1. Session Check
            if (!user?.employee_id && !user?.id) {
                setStatusText("Session Error: Please re-login.");
                return toast.error("User session mismatch. Please sign out and sign in again.");
            }

            // 2. Form Validations
            if (!leaveType) { setStatusText("Error: Choose Leave Type"); return toast.error("Please select a leave type"); }
            if (!startDate) { setStatusText("Error: Choose Start Date"); return toast.error("Please select a start date"); }
            if (!endDate) { setStatusText("Error: Choose End Date"); return toast.error("Please select an end date"); }
            if (endDate < startDate) { setStatusText("Error: Invalid Date Range"); return toast.error("End date cannot be before start date"); }
            if (totalDays <= 0) { setStatusText("Company Holiday"); return toast.error("The selected dates are company holidays, so leave is not required."); }

            const today = new Date();
            today.setHours(0, 0, 0, 0);
            if (startDate < today && leaveType !== "Emergency Leave" && leaveType !== "Sick Leave") {
                setStatusText("Error: Past Date");
                return toast.error("Start date cannot be in the past for this leave type");
            }

            if (!reason.trim()) { setStatusText("Error: Missing Reason"); return toast.error("Please provide a reason for the leave"); }
            if (!contact.trim() || contact.length < 5) { setStatusText("Error: Invalid Contact"); return toast.error("Please provide a valid contact number"); }

            const values = {
                employeeId: user?.employee_id || user?.id,
                leaveType: leaveType,
                startDate: startDate,
                endDate: endDate,
                total_days: totalDays,
                reason: reason,
                contact_number: contact
            };

            console.log("📦 [LEAVE_APPLY] Sending Payload:", values);
            setStatusText("Connecting to server...");

            const result = await createLeave.mutateAsync(values);
            console.log("✅ [LEAVE_APPLY] Success:", result);

            setStatusText("Success! Logging result...");
            setIsSubmitted(true);
            toast.success("Leave application sent successfully!");
            
            setTimeout(() => setLocation("/employee/leave"), 200) ;
        } catch (error: any) {
            console.error("💥 [LEAVE_APPLY] Final Catch Error:", error);
            const msg = error.message || "Network Error. Please try again.";
            setStatusText(`Error: ${msg}`);
            toast.error(msg);
        }
    };

    if (isSubmitted) {
        return (
            <Layout>
                <div className="max-w-xl mx-auto py-24 text-center animate-in fade-in zoom-in duration-500">
                    <div className="relative inline-block mb-10">
                        <div className="absolute inset-0 bg-emerald-500/20 rounded-full blur-[40px] animate-pulse" />
                        <div className="relative h-32 w-32 bg-emerald-500 rounded-[2.5rem] flex items-center justify-center shadow-2xl shadow-emerald-200">
                            <CheckCircle2 className="h-16 w-16 text-white" />
                        </div>
                    </div>
                    <h1 className="text-4xl font-black text-[#1F2937] uppercase tracking-tight mb-4">Request Sent!</h1>
                    <p className="text-[#6B7280] font-bold uppercase tracking-widest text-xs opacity-75 mb-10 leading-relaxed">
                        Your application has been submitted to the admin portal.
                    </p>
                    <div className="flex flex-col items-center gap-4">
                        <Button 
                            onClick={() => setLocation("/employee/leave")}
                            className="bg-blue-600 rounded-2xl h-14 px-8 font-black text-xs uppercase tracking-widest text-white shadow-xl shadow-blue-200"
                        >
                            View Application Status
                        </Button>
                        <p className="text-[10px] text-[#6B7280] font-bold uppercase animate-pulse">Redirecting to history...</p>
                    </div>
                </div>
            </Layout>
        );
    }

    return (
        <Layout>
            <div className="max-w-4xl mx-auto space-y-8 pb-16 animate-in fade-in slide-in-from-bottom-4 duration-700">

                {/* Header Section */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-10 rounded-[2.5rem] border border-[#E5E7EB] shadow-sm relative overflow-hidden">
                    <div className="absolute top-0 right-0 w-[500px] h-[500px] bg-[#2563EB]/5 rounded-full blur-[120px] pointer-events-none" />
                    <div className="relative z-10 flex items-center gap-6">
                        <div className="p-4 bg-blue-600 rounded-3xl shadow-xl shadow-blue-200">
                            <Send className="h-8 w-8 text-white -rotate-45" />
                        </div>
                        <div>
                            <h1 className="text-4xl font-black font-display text-[#1F2937] tracking-tight uppercase mb-1">Apply for Leave</h1>
                            <p className="text-[#6B7280] text-xs font-bold uppercase tracking-[0.25em] opacity-70">Submit your time-off request for approval</p>
                        </div>
                    </div>
                    <Button 
                        variant="ghost" 
                        onClick={() => setLocation("/employee/dashboard")}
                        className="relative z-10 rounded-2xl text-[#6B7280] hover:text-[#1F2937] px-6 font-black text-xs uppercase tracking-widest"
                    >
                        <ArrowLeft className="w-4 h-4 mr-2" /> Back to Home
                    </Button>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
                    {/* Left Column: Form */}
                    <div className="lg:col-span-8">
                        <Card className="bg-white border-[#E5E7EB] rounded-[2.5rem] shadow-xl overflow-hidden">
                            <CardContent className="p-10">
                                <div className="space-y-10">
                                    
                                    {/* Status Monitor (Always Visible) */}
                                    <div className="flex items-center justify-between px-6 py-4 rounded-[2rem] bg-indigo-50 border border-indigo-100 shadow-inner">
                                        <div className="flex items-center gap-3">
                                            <div className={cn("h-3 w-3 rounded-full animate-pulse", statusText.includes("Error") ? "bg-red-500" : "bg-blue-500")} />
                                            <p className="text-[10px] font-black text-indigo-700 uppercase tracking-widest">
                                                Status: {statusText || "System Ready"}
                                            </p>
                                        </div>
                                        <p className="text-[10px] font-bold text-indigo-400 uppercase tracking-widest">
                                            Submission: {createLeave.isPending ? "In progress..." : "Ready"}
                                        </p>
                                    </div>
                                    
                                    {/* 1. Identity Preview (Simplified) */}
                                    <div className="flex items-center gap-4 bg-slate-50 p-6 rounded-[2rem] border border-slate-100 shadow-inner">
                                        <div className="h-12 w-12 rounded-2xl bg-blue-600 flex items-center justify-center text-white font-black text-lg">
                                            {user?.username?.[0] || 'U'}
                                        </div>
                                        <div>
                                            <p className="text-[10px] font-black text-blue-600 uppercase tracking-widest opacity-70">Requesting As</p>
                                            <h4 className="font-black text-[#1F2937] uppercase">{user?.username || "Employee"} • {user?.employee_id || "EMP-001"}</h4>
                                        </div>
                                    </div>

                                    {/* 2. Form Fields */}
                                    <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                                        <div className="space-y-2 md:col-span-2">
                                            <Label className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.2em] ml-2">Type of Leave</Label>
                                            <Select value={leaveType} onValueChange={setLeaveType}>
                                                <SelectTrigger className="w-full h-14 bg-white text-[#1F2937] border-[#E5E7EB] rounded-2xl font-bold shadow-sm focus:ring-2 focus:ring-blue-500/20">
                                                    <SelectValue placeholder="Select type" />
                                                </SelectTrigger>
                                                <SelectContent className="bg-white border-[#E5E7EB] rounded-2xl font-bold">
                                                    <SelectItem value="Casual Leave" className="rounded-xl">🏡 Casual Leave</SelectItem>
                                                    <SelectItem value="Sick Leave" className="rounded-xl">🤒 Sick Leave</SelectItem>
                                                    <SelectItem value="Emergency Leave" className="rounded-xl">🚨 Emergency Leave</SelectItem>
                                                    <SelectItem value="Vacation Leave" className="rounded-xl">✈️ Vacation Leave</SelectItem>
                                                </SelectContent>
                                            </Select>
                                        </div>

                                        <div className="space-y-2">
                                            <Label className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.2em] ml-2">Start Date</Label>
                                            <div className="relative relative-date-wrapper">
                                                <input
                                                    type="date"
                                                    value={startDate ? format(startDate, 'yyyy-MM-dd') : ''}
                                                    onChange={(e) => setStartDate(e.target.value ? new Date(e.target.value) : undefined)}
                                                    className="w-full h-14 bg-white border border-[#E5E7EB] rounded-2xl font-bold shadow-sm px-4 focus:ring-2 focus:outline-none focus:ring-blue-500/20 text-[#1F2937]"
                                                />
                                            </div>
                                        </div>

                                        <div className="space-y-2">
                                            <Label className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.2em] ml-2">End Date</Label>
                                            <div className="relative relative-date-wrapper">
                                                <input
                                                    type="date"
                                                    value={endDate ? format(endDate, 'yyyy-MM-dd') : ''}
                                                    min={startDate ? format(startDate, 'yyyy-MM-dd') : undefined}
                                                    onChange={(e) => setEndDate(e.target.value ? new Date(e.target.value) : undefined)}
                                                    className="w-full h-14 bg-white border border-[#E5E7EB] rounded-2xl font-bold shadow-sm px-4 focus:ring-2 focus:outline-none focus:ring-blue-500/20 text-[#1F2937]"
                                                />
                                            </div>
                                        </div>

                                        <div className="space-y-2 md:col-span-2">
                                            <Label className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.2em] ml-2">Reason for Absence</Label>
                                            <Textarea 
                                                value={reason} 
                                                onChange={e => setReason(e.target.value)} 
                                                placeholder="Brief explanation for your request..." 
                                                className="bg-white text-[#1F2937] border-[#E5E7EB] rounded-3xl p-6 font-bold shadow-sm min-h-[120px] focus:ring-2 focus:ring-blue-500/20" 
                                            />
                                        </div>

                                        <div className="space-y-2 md:col-span-2">
                                            <Label className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.2em] ml-2">Emergency Contact</Label>
                                            <Input 
                                                value={contact} 
                                                onChange={e => setContact(e.target.value)} 
                                                placeholder="+91 XXXXX XXXXX" 
                                                className="bg-white text-[#1F2937] border-[#E5E7EB] h-14 rounded-2xl font-bold shadow-sm focus:ring-2 focus:ring-blue-500/20" 
                                                type="tel" 
                                            />
                                        </div>
                                    </div>

                                    {/* Action Button */}
                                    <div className="pt-6">
                                        <Button 
                                            type="button"
                                            onClick={handleSubmit} 
                                            disabled={createLeave.isPending} 
                                            className="w-full h-16 rounded-3xl bg-blue-600 text-white hover:bg-blue-700 font-black text-sm uppercase tracking-[0.2em] shadow-xl shadow-blue-200 transition-all hover:scale-[1.02] active:scale-[0.98]"
                                        >
                                            {createLeave.isPending ? (
                                                <><Loader2 className="h-5 w-5 animate-spin mr-3" /> Processing...</>
                                            ) : (
                                                <><Send className="h-5 w-5 mr-3 -rotate-45" /> Send Request</>
                                            )}
                                        </Button>
                                    </div>
                                </div>
                            </CardContent>
                        </Card>
                    </div>

                    {/* Right Column: Information */}
                    <div className="lg:col-span-4 space-y-6">
                        <Card className="bg-blue-50 border-blue-100 rounded-[2.5rem] shadow-sm overflow-hidden p-10">
                            <div className="flex flex-col items-center text-center">
                                <div className="h-24 w-24 bg-white rounded-full flex items-center justify-center border-4 border-white shadow-xl mb-6">
                                    <span className="text-4xl font-black text-blue-600">{totalDays}</span>
                                </div>
                                <h3 className="text-xl font-black text-blue-900 uppercase tracking-tight">Total Days</h3>
                                <p className="text-blue-700/60 text-[10px] font-black uppercase tracking-widest mt-1">Calculated Duration</p>
                                {rangeHolidays.length > 0 && (
                                    <div className="mt-4 w-full rounded-2xl border border-blue-200 bg-white px-4 py-3 text-left">
                                        <p className="text-xs font-black uppercase tracking-wider text-blue-700">Company holiday excluded</p>
                                        <p className="mt-1 text-sm font-bold text-blue-950">
                                            {rangeHolidays.map((holiday: any) => holiday.name).join(", ")}
                                        </p>
                                    </div>
                                )}
                                
                                <div className="w-full h-px bg-blue-200/50 my-8" />
                                
                                <div className="space-y-6 w-full">
                                    <div className="flex items-center gap-4 text-left">
                                        <div className="h-10 w-10 bg-white rounded-2xl flex items-center justify-center border border-blue-100 shrink-0">
                                            <CalendarIcon className="h-5 w-5 text-blue-600" />
                                        </div>
                                        <div>
                                            <p className="text-[10px] font-black text-blue-600 uppercase tracking-widest opacity-50 font-display">Status</p>
                                            <p className="text-sm font-black text-blue-900 uppercase">Immediate Review</p>
                                        </div>
                                    </div>
                                    <div className="flex items-center gap-4 text-left">
                                        <div className="h-10 w-10 bg-white rounded-2xl flex items-center justify-center border border-blue-100 shrink-0">
                                            <ShieldCheck className="h-5 w-5 text-blue-600" />
                                        </div>
                                        <div>
                                            <p className="text-[10px] font-black text-blue-600 uppercase tracking-widest opacity-50 font-display">Privacy</p>
                                            <p className="text-sm font-black text-blue-900 uppercase">End-to-End Encrypted</p>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </Card>

                        <div className="bg-slate-50 border border-slate-200 rounded-[2.5rem] p-8">
                            <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest mb-4">Leave Policy Reminder</p>
                            <ul className="space-y-4">
                                {[
                                    "Sick leave requires documentation for > 2 days.",
                                    "Casual leave requires 24h notice.",
                                    "Approval reflects in admin portal instantly."
                                ].map((note, i) => (
                                    <li key={i} className="flex gap-3 text-xs font-bold text-slate-600 leading-relaxed">
                                        <span className="h-1.5 w-1.5 rounded-full bg-blue-600 mt-1.5 shrink-0" />
                                        {note}
                                    </li>
                                ))}
                            </ul>
                        </div>
                    </div>
                </div>
            </div>
        </Layout>
    );
}
