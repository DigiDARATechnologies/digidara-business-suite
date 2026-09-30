import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { CheckCircle2, XCircle, Clock, MessageSquareText } from "lucide-react";
import { useLeaveRequests, useUpdateLeaveRequestStatus } from "@/hooks/use-leave";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";

const shortLeaveDateFormatter = new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    timeZone: "Asia/Kolkata"
});

const fullLeaveDateFormatter = new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    timeZone: "Asia/Kolkata"
});

const formatLeaveDate = (value: string | null | undefined, includeYear = false) => {
    if (!value) return "—";

    const parsedDate = new Date(value);
    if (Number.isNaN(parsedDate.getTime())) return "—";

    return (includeYear ? fullLeaveDateFormatter : shortLeaveDateFormatter).format(parsedDate);
};

const getIndiaDateKey = (value: Date) => {
    const parts = new Intl.DateTimeFormat("en-GB", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        timeZone: "Asia/Kolkata"
    }).formatToParts(value);
    const part = (type: string) => parts.find((item) => item.type === type)?.value || "";
    return `${part("year")}-${part("month")}-${part("day")}`;
};

const getLeaveDateKey = (value: string | null | undefined) => {
    if (!value) return "";
    const dateOnlyMatch = value.match(/^(\d{4}-\d{2}-\d{2})/);
    if (dateOnlyMatch) return dateOnlyMatch[1];

    const parsedDate = new Date(value);
    return Number.isNaN(parsedDate.getTime()) ? "" : getIndiaDateKey(parsedDate);
};

export default function ApprovalsMonitor() {


    const { data: leaves, isLoading, refetch } = useLeaveRequests();
    const updateStatusHook = useUpdateLeaveRequestStatus();
    const [rejectingId, setRejectingId] = useState<number | null>(null);
    const [rejectReason, setRejectReason] = useState("");
    const isOnLeaveTodayView =
        new URLSearchParams(window.location.search).get("view") === "on-leave-today";
    const todayKey = getIndiaDateKey(new Date());
    const displayedLeaves = isOnLeaveTodayView
        ? leaves.filter((leave: any) =>
            leave.status === "approved" &&
            getLeaveDateKey(leave.startDate) <= todayKey &&
            getLeaveDateKey(leave.endDate) >= todayKey
        )
        : leaves;

    const updateStatus = async (id: number, status: string, remark: string = "") => {
        try {
            await updateStatusHook.mutateAsync({ id, status, admin_remark: remark });
            // refetch will be triggered by the custom event in the hook, 
            // but we can also manually trigger it for safety
            refetch();
            setRejectingId(null);
            setRejectReason("");
        } catch (e) {
            console.error(e);
        }
    };

    const handleRejectClick = (id: number) => {
        setRejectingId(id);
        setRejectReason("");
    };

    const confirmReject = () => {
        if (!rejectingId) return;
        updateStatus(rejectingId, 'Rejected', rejectReason);
    };

    return (
        <Layout>
            <div className="space-y-10">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
                    <div>
                        <h1 className="text-4xl font-black font-display text-[#1F2937] tracking-tight uppercase">Decision Center</h1>
                        <p className="text-[#6B7280] mt-2 text-sm font-bold tracking-[0.2em] uppercase opacity-95">Review and manage employee leave requests</p>
                    </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-8">
                    <Card className="bg-blue-50 border-blue-200 shadow-sm group hover:shadow-md transition-all duration-500 overflow-hidden relative rounded-[2rem]">
                        <div className="absolute top-0 right-0 w-24 h-24 bg-blue-500/10 rounded-full blur-[40px] -mr-8 -mt-8"></div>
                        <CardContent className="p-7">
                            <div className="flex justify-between items-start mb-6">
                                <div className="p-3 rounded-2xl bg-white text-blue-700 border border-blue-200 group-hover:bg-blue-600 group-hover:text-white transition-all duration-300">
                                    <Clock className="w-5 h-5" />
                                </div>
                                <span className="text-[9px] font-black text-blue-900/60 uppercase tracking-[0.2em]">All History</span>
                            </div>
                            <p className="text-[10px] font-black text-blue-900/60 uppercase tracking-[0.2em] mb-1">Total Requests</p>
                            <h3 className="text-4xl font-black text-blue-950 font-display">{leaves?.length || 0}</h3>
                        </CardContent>
                    </Card>

                    <Card className="bg-amber-50 border-amber-200 shadow-sm group hover:shadow-md transition-all duration-500 overflow-hidden relative rounded-[2rem]">
                        <div className="absolute top-0 right-0 w-24 h-24 bg-amber-500/10 rounded-full blur-[40px] -mr-8 -mt-8"></div>
                        <CardContent className="p-7">
                            <div className="min-h-[50px] flex items-start justify-between gap-2 mb-6">
                                <div className="shrink-0 p-3 rounded-2xl bg-white text-amber-700 border border-amber-200 group-hover:bg-amber-600 group-hover:text-white transition-all duration-300 animate-pulse">
                                    <Clock className="w-5 h-5" />
                                </div>
                                <span className="shrink-0 inline-flex h-6 items-center whitespace-nowrap text-[9px] font-black text-amber-700 bg-amber-600/10 px-2 py-1 rounded-lg uppercase tracking-widest">Awaiting Review</span>
                            </div>
                            <p className="text-[10px] font-black text-amber-900/60 uppercase tracking-[0.2em] mb-1">Pending Actions</p>
                            <h3 className="text-4xl font-black text-amber-950 font-display">{leaves?.filter((l: any) => l.status === 'pending').length || 0}</h3>
                        </CardContent>
                    </Card>

                    <Card className="bg-emerald-50 border-emerald-200 shadow-sm group hover:shadow-md transition-all duration-500 overflow-hidden relative rounded-[2rem]">
                        <div className="absolute top-0 right-0 w-24 h-24 bg-emerald-500/10 rounded-full blur-[40px] -mr-8 -mt-8"></div>
                        <CardContent className="p-7">
                            <div className="flex justify-between items-start mb-6">
                                <div className="p-3 rounded-2xl bg-white text-emerald-700 border border-emerald-200 group-hover:bg-emerald-600 group-hover:text-white transition-all duration-300">
                                    <CheckCircle2 className="w-5 h-5" />
                                </div>
                                <span className="text-[9px] font-black text-emerald-700 bg-emerald-600/10 px-2 py-1 rounded-lg uppercase tracking-widest">Finalized</span>
                            </div>
                            <p className="text-[10px] font-black text-emerald-900/60 uppercase tracking-[0.2em] mb-1">Approved Cases</p>
                            <h3 className="text-4xl font-black text-emerald-950 font-display">{leaves?.filter((l: any) => l.status === 'approved').length || 0}</h3>
                        </CardContent>
                    </Card>

                    <Card className="bg-rose-50 border-rose-200 shadow-sm group hover:shadow-md transition-all duration-500 overflow-hidden relative rounded-[2rem]">
                        <div className="absolute top-0 right-0 w-24 h-24 bg-rose-500/10 rounded-full blur-[40px] -mr-8 -mt-8"></div>
                        <CardContent className="p-7">
                            <div className="flex justify-between items-start mb-6">
                                <div className="p-3 rounded-2xl bg-white text-rose-700 border border-rose-200 group-hover:bg-rose-600 group-hover:text-white transition-all duration-300">
                                    <XCircle className="w-5 h-5" />
                                </div>
                                <span className="text-[9px] font-black text-rose-700 bg-rose-600/10 px-2 py-1 rounded-lg uppercase tracking-widest">Declined</span>
                            </div>
                            <p className="text-[10px] font-black text-rose-900/60 uppercase tracking-[0.2em] mb-1">Rejected History</p>
                            <h3 className="text-4xl font-black text-rose-950 font-display">{leaves?.filter((l: any) => l.status === 'rejected').length || 0}</h3>
                        </CardContent>
                    </Card>
                </div>

                <Card className="bg-white border-[#E5E7EB] shadow-sm overflow-hidden rounded-[2rem]">
                    <CardHeader className="p-8 border-b border-[#E5E7EB] bg-transparent flex flex-row items-center justify-between">
                        <CardTitle className="text-xl font-black text-[#1F2937] font-display uppercase tracking-wider">
                            {isOnLeaveTodayView ? "Employees On Leave Today" : "Active Requests"}
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="p-0">
                        {isLoading ? (
                            <div className="py-24 text-center">
                                <div className="inline-flex p-4 rounded-full bg-transparent border border-[#E5E7EB] mb-6">
                                    <Clock className="w-8 h-8 text-[#2563EB] animate-pulse" />
                                </div>
                                <p className="text-[#6B7280] text-xs font-black uppercase tracking-[0.4em]">Fetching records...</p>
                            </div>
                        ) : (
                            <div className="overflow-x-auto custom-scrollbar">
                                <Table className="approvals-active-table">
                                    <TableHeader className="bg-white/50">
                                        <TableRow className="border-[#E5E7EB] hover:bg-transparent">
                                            <TableHead className="py-6 px-10 text-[11px] font-black text-[#6B7280] uppercase tracking-[0.2em]">Employee Name</TableHead>
                                            <TableHead className="approvals-leave-date-column py-6 px-10 text-[11px] font-black text-[#6B7280] uppercase tracking-[0.2em]">Leave Dates</TableHead>
                                            <TableHead className="py-6 px-10 text-[11px] font-black text-[#6B7280] uppercase tracking-[0.2em]">Reason for Leave</TableHead>
                                            <TableHead className="py-6 px-10 text-[11px] font-black text-[#6B7280] uppercase tracking-[0.2em]">Status</TableHead>
                                            <TableHead className="py-6 px-10 text-[11px] font-black text-[#6B7280] uppercase tracking-[0.2em] text-right">Action</TableHead>
                                        </TableRow>
                                    </TableHeader>
                                    <TableBody>
                                        {displayedLeaves.length === 0 ? (
                                            <TableRow>
                                                <TableCell colSpan={5} className="text-center py-20">
                                                    <div className="flex flex-col items-center opacity-30">
                                                        <CheckCircle2 className="w-16 h-16 mb-4 text-[#6B7280]" />
                                                        <p className="text-md font-black text-[#6B7280] uppercase tracking-[0.3em]">
                                                            {isOnLeaveTodayView ? "No employees are on leave today" : "No requests found"}
                                                        </p>
                                                    </div>
                                                </TableCell>
                                            </TableRow>
                                        ) : (
                                            displayedLeaves.map((leave: any) => (
                                                <TableRow key={leave.id} className="border-[#E5E7EB] hover:bg-white/30 transition-all duration-300">
                                                    <TableCell className="py-8 px-10">
                                                        <div>
                                                            <p className="text-sm font-bold text-[#1F2937]">{leave.first_name} {leave.last_name}</p>
                                                            <p className="text-[10px] text-[#2563EB] mt-1 font-black uppercase tracking-widest opacity-95">Employee ID: {leave.employee_number || leave.employee_id || 'N/A'}</p>
                                                        </div>
                                                    </TableCell>
                                                    <TableCell className="approvals-leave-date-column py-8 px-10">
                                                        <div className="approvals-leave-date-display text-xs font-bold text-[#1F2937] uppercase tracking-wider">
                                                            <Clock className="w-4 h-4 text-[#2563EB] opacity-50" aria-hidden="true" />
                                                            <span className="approvals-leave-date-value">{formatLeaveDate(leave.startDate)}</span>
                                                            <span className="approvals-leave-date-arrow" aria-hidden="true">→</span>
                                                            <span className="approvals-leave-date-value">{formatLeaveDate(leave.endDate, true)}</span>
                                                        </div>
                                                    </TableCell>
                                                    <TableCell className="py-8 px-10 text-xs text-[#6B7280] max-w-xs font-medium italic">
                                                        "{leave.reason}"
                                                    </TableCell>
                                                    <TableCell className="py-8 px-10">
                                                        <div className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border text-[10px] font-black uppercase tracking-[0.2em] ${leave.status === 'pending' ? 'bg-amber-500/10 text-amber-500 border-amber-500/20' :
                                                            leave.status === 'approved' ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20' :
                                                                'bg-rose-500/10 text-rose-500 border-rose-500/20'
                                                            }`}>
                                                            <div className={`w-1.5 h-1.5 rounded-full ${leave.status === 'pending' ? 'bg-amber-500 animate-pulse' :
                                                                leave.status === 'approved' ? 'bg-emerald-500' : 'bg-rose-500'
                                                                }`}></div>
                                                            {leave.status}
                                                        </div>
                                                    </TableCell>
                                                    <TableCell className="py-8 px-10 text-right">
                                                        <div className="flex justify-end gap-3">
                                                            {leave.status === 'pending' ? (
                                                                <>
                                                                    <Button
                                                                        onClick={() => updateStatus(leave.id, 'Approved')}
                                                                        className="h-10 px-4 rounded-xl bg-emerald-500/20 text-emerald-500 border border-emerald-500/30 hover:bg-emerald-600 hover:text-[#1F2937] transition-all font-black text-[10px] uppercase tracking-widest"
                                                                    >
                                                                        <CheckCircle2 className="w-3.5 h-3.5 mr-2" />
                                                                        Approve
                                                                    </Button>
                                                                    <Button
                                                                        onClick={() => handleRejectClick(leave.id)}
                                                                        className="h-10 px-4 rounded-xl bg-rose-500/20 text-rose-500 border border-rose-500/30 hover:bg-rose-600 hover:text-[#1F2937] transition-all font-black text-[10px] uppercase tracking-widest"
                                                                    >
                                                                        <XCircle className="w-3.5 h-3.5 mr-2" />
                                                                        Reject
                                                                    </Button>
                                                                </>
                                                            ) : (
                                                                <div className={`h-10 px-6 rounded-xl border flex items-center gap-2 text-[10px] font-black uppercase tracking-widest ${leave.status === 'approved' ? 'bg-emerald-500/10 text-emerald-500 border-emerald-500/20' :
                                                                    'bg-rose-500/10 text-rose-500 border-rose-500/20'
                                                                    }`}>
                                                                    {leave.status === 'approved' ? <CheckCircle2 className="w-4 h-4" /> : <XCircle className="w-4 h-4" />}
                                                                    Completed
                                                                </div>
                                                            )}
                                                            {String(leave.status || '').toLowerCase() !== 'pending' && (leave.approved_by_name || leave.approved_at || leave.rejected_at) && (
                                                                <p className="mt-1 text-[10px] font-bold text-[#6B7280] uppercase tracking-wider">
                                                                    {leave.approved_by_name ? `${String(leave.status).toLowerCase() === 'rejected' ? 'Rejected' : 'Approved'} by ${leave.approved_by_name}` : ''}
                                                                    {leave.approved_at ? ` · ${String(leave.approved_at).slice(0, 16).replace('T', ' ')}` : leave.rejected_at ? ` · ${String(leave.rejected_at).slice(0, 16).replace('T', ' ')}` : ''}
                                                                </p>
                                                            )}
                                                        </div>
                                                    </TableCell>
                                                </TableRow>
                                            ))
                                        )}
                                    </TableBody>
                                </Table>
                            </div>
                        )}
                    </CardContent>
                </Card>
            </div>

            <Dialog open={rejectingId !== null} onOpenChange={(open) => !open && setRejectingId(null)}>
                <DialogContent className="bg-white border-[#E5E7EB] rounded-[2rem] p-10 max-w-md">
                    <DialogHeader>
                        <DialogTitle className="text-xl font-black text-[#1F2937] uppercase tracking-tight mb-2">Rejection Feedback</DialogTitle>
                        <DialogDescription className="text-xs font-bold text-[#6B7280] uppercase tracking-widest leading-relaxed">
                            Please provide a reason for declining this request. This message will be shared with the employee.
                        </DialogDescription>
                    </DialogHeader>
                    <div className="py-6">
                        <Textarea 
                            placeholder="Type your reason here..." 
                            className="bg-[#F8F6F1] border-[#E5E7EB] rounded-2xl p-6 font-bold text-[#1F2937] focus:ring-2 focus:ring-rose-500/20 min-h-[120px]"
                            value={rejectReason}
                            onChange={(e) => setRejectReason(e.target.value)}
                        />
                    </div>
                    <DialogFooter className="gap-3">
                        <Button 
                            variant="ghost" 
                            onClick={() => setRejectingId(null)}
                            className="rounded-xl font-black text-[10px] uppercase tracking-widest text-[#6B7280]"
                        >
                            Cancel
                        </Button>
                        <Button 
                            onClick={confirmReject}
                            disabled={!rejectReason.trim()}
                            className="bg-rose-600 text-[#1F2937] hover:bg-rose-700 rounded-xl px-8 font-black text-[10px] uppercase tracking-widest shadow-xl shadow-rose-200 disabled:opacity-50"
                        >
                            Confirm Reject
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>
        </Layout>
    );
}
