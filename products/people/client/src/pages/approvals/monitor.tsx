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
            <div className="space-y-6 pb-12">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                    <div>
                        <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Leave Approvals Monitor</h1>
                        <p className="text-slate-500 mt-0.5 text-xs">Review, verify, and action employee leave applications and time-off requests</p>
                    </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                    <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl">
                        <CardContent className="p-4 sm:p-5 flex items-center gap-3.5">
                            <div className="h-10 w-10 rounded-lg bg-blue-50 text-blue-600 border border-blue-100 flex items-center justify-center shrink-0">
                                <Clock className="w-5 h-5" />
                            </div>
                            <div>
                                <p className="text-xs font-medium text-slate-500">Total Requests</p>
                                <h3 className="text-2xl font-bold text-slate-900 tabular-nums mt-0.5">{leaves?.length || 0}</h3>
                            </div>
                        </CardContent>
                    </Card>

                    <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl">
                        <CardContent className="p-4 sm:p-5 flex items-center gap-3.5">
                            <div className="h-10 w-10 rounded-lg bg-amber-50 text-amber-600 border border-amber-100 flex items-center justify-center shrink-0">
                                <Clock className="w-5 h-5" />
                            </div>
                            <div>
                                <p className="text-xs font-medium text-slate-500">Pending Review</p>
                                <h3 className="text-2xl font-bold text-slate-900 tabular-nums mt-0.5">{leaves?.filter((l: any) => l.status === 'pending').length || 0}</h3>
                            </div>
                        </CardContent>
                    </Card>

                    <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl">
                        <CardContent className="p-4 sm:p-5 flex items-center gap-3.5">
                            <div className="h-10 w-10 rounded-lg bg-emerald-50 text-emerald-600 border border-emerald-100 flex items-center justify-center shrink-0">
                                <CheckCircle2 className="w-5 h-5" />
                            </div>
                            <div>
                                <p className="text-xs font-medium text-slate-500">Approved</p>
                                <h3 className="text-2xl font-bold text-slate-900 tabular-nums mt-0.5">{leaves?.filter((l: any) => l.status === 'approved').length || 0}</h3>
                            </div>
                        </CardContent>
                    </Card>

                    <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl">
                        <CardContent className="p-4 sm:p-5 flex items-center gap-3.5">
                            <div className="h-10 w-10 rounded-lg bg-rose-50 text-rose-600 border border-rose-100 flex items-center justify-center shrink-0">
                                <XCircle className="w-5 h-5" />
                            </div>
                            <div>
                                <p className="text-xs font-medium text-slate-500">Declined</p>
                                <h3 className="text-2xl font-bold text-slate-900 tabular-nums mt-0.5">{leaves?.filter((l: any) => l.status === 'rejected').length || 0}</h3>
                            </div>
                        </CardContent>
                    </Card>
                </div>

                <Card className="bg-white border-slate-200/90 shadow-xs overflow-hidden rounded-xl">
                    <CardHeader className="p-4 sm:p-5 border-b border-slate-200/80 flex flex-row items-center justify-between">
                        <CardTitle className="text-base font-bold text-slate-900">
                            {isOnLeaveTodayView ? "Employees On Leave Today" : "Leave Applications"}
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="p-0">
                        {isLoading ? (
                            <div className="py-16 text-center">
                                <div className="inline-flex p-3 rounded-full bg-slate-50 border border-slate-200 mb-3">
                                    <Clock className="w-6 h-6 text-blue-600 animate-pulse" />
                                </div>
                                <p className="text-slate-500 text-xs font-semibold uppercase tracking-wider">Fetching records...</p>
                            </div>
                        ) : (
                            <div className="overflow-x-auto">
                                <Table className="w-full text-left text-sm">
                                    <TableHeader className="bg-slate-50/80 border-b border-slate-200">
                                        <TableRow className="border-0">
                                            <TableHead className="py-3 px-4 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Employee</TableHead>
                                            <TableHead className="py-3 px-4 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Leave Dates</TableHead>
                                            <TableHead className="py-3 px-4 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Reason</TableHead>
                                            <TableHead className="py-3 px-4 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Status</TableHead>
                                            <TableHead className="py-3 px-4 text-[11px] font-semibold text-slate-500 uppercase tracking-wider text-right">Actions</TableHead>
                                        </TableRow>
                                    </TableHeader>
                                    <TableBody className="divide-y divide-slate-100">
                                        {displayedLeaves.length === 0 ? (
                                            <TableRow>
                                                <TableCell colSpan={5} className="text-center py-12">
                                                    <div className="flex flex-col items-center text-slate-400">
                                                        <CheckCircle2 className="w-10 h-10 mb-2 opacity-60" />
                                                        <p className="text-sm font-medium text-slate-600">
                                                            {isOnLeaveTodayView ? "No employees are on leave today" : "No leave requests found"}
                                                        </p>
                                                    </div>
                                                </TableCell>
                                            </TableRow>
                                        ) : (
                                            displayedLeaves.map((leave: any) => (
                                                <TableRow key={leave.id} className="hover:bg-slate-50/60 transition-colors">
                                                    <TableCell className="py-3 px-4">
                                                        <div>
                                                            <p className="text-sm font-semibold text-slate-900">{leave.first_name} {leave.last_name}</p>
                                                            <p className="text-xs text-slate-500 mt-0.5">ID: {leave.employee_number || leave.employee_id || 'N/A'}</p>
                                                        </div>
                                                    </TableCell>
                                                    <TableCell className="py-3 px-4">
                                                        <div className="flex items-center gap-1.5 text-xs text-slate-700 font-medium">
                                                            <Clock className="w-3.5 h-3.5 text-slate-400" />
                                                            <span>{formatLeaveDate(leave.startDate)}</span>
                                                            <span className="text-slate-400">→</span>
                                                            <span>{formatLeaveDate(leave.endDate, true)}</span>
                                                        </div>
                                                    </TableCell>
                                                    <TableCell className="py-3 px-4 text-xs text-slate-600 max-w-xs font-normal">
                                                        "{leave.reason}"
                                                    </TableCell>
                                                    <TableCell className="py-3 px-4">
                                                        <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium capitalize border ${
                                                            leave.status === 'pending' ? 'bg-amber-50 text-amber-700 border-amber-200' :
                                                            leave.status === 'approved' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' :
                                                            'bg-rose-50 text-rose-700 border-rose-200'
                                                        }`}>
                                                            <span className={`w-1.5 h-1.5 rounded-full ${
                                                                leave.status === 'pending' ? 'bg-amber-500 animate-pulse' :
                                                                leave.status === 'approved' ? 'bg-emerald-500' : 'bg-rose-500'
                                                            }`} />
                                                            {leave.status}
                                                        </span>
                                                    </TableCell>
                                                    <TableCell className="py-3 px-4 text-right">
                                                        <div className="flex items-center justify-end gap-2">
                                                            {leave.status === 'pending' ? (
                                                                <>
                                                                    <Button
                                                                        size="sm"
                                                                        onClick={() => updateStatus(leave.id, 'Approved')}
                                                                        className="h-8 px-3 rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 text-xs font-medium shadow-2xs"
                                                                    >
                                                                        <CheckCircle2 className="w-3.5 h-3.5 mr-1.5" />
                                                                        Approve
                                                                    </Button>
                                                                    <Button
                                                                        size="sm"
                                                                        variant="outline"
                                                                        onClick={() => handleRejectClick(leave.id)}
                                                                        className="h-8 px-3 rounded-lg border-rose-200 text-rose-600 hover:bg-rose-50 text-xs font-medium"
                                                                    >
                                                                        <XCircle className="w-3.5 h-3.5 mr-1.5" />
                                                                        Reject
                                                                    </Button>
                                                                </>
                                                            ) : (
                                                                <div className="text-right">
                                                                    <span className={`inline-flex items-center gap-1 text-xs font-medium ${
                                                                        leave.status === 'approved' ? 'text-emerald-700' : 'text-rose-700'
                                                                    }`}>
                                                                        {leave.status === 'approved' ? <CheckCircle2 className="w-3.5 h-3.5" /> : <XCircle className="w-3.5 h-3.5" />}
                                                                        {leave.status === 'approved' ? 'Approved' : 'Declined'}
                                                                    </span>
                                                                    {String(leave.status || '').toLowerCase() !== 'pending' && (leave.approved_by_name || leave.approved_at || leave.rejected_at) && (
                                                                        <p className="text-[11px] text-slate-400 mt-0.5">
                                                                            {leave.approved_by_name ? `by ${leave.approved_by_name}` : ''}
                                                                            {leave.approved_at ? ` · ${String(leave.approved_at).slice(0, 10)}` : leave.rejected_at ? ` · ${String(leave.rejected_at).slice(0, 10)}` : ''}
                                                                        </p>
                                                                    )}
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
                        )}
                    </CardContent>
                </Card>
            </div>

            <Dialog open={rejectingId !== null} onOpenChange={(open) => !open && setRejectingId(null)}>
                <DialogContent className="bg-white border-slate-200 rounded-xl p-6 max-w-md shadow-lg">
                    <DialogHeader>
                        <DialogTitle className="text-base font-bold text-slate-900">Decline Request</DialogTitle>
                        <DialogDescription className="text-xs text-slate-500 mt-1">
                            Please provide a reason for declining this request. This message will be shared with the employee.
                        </DialogDescription>
                    </DialogHeader>
                    <div className="py-4">
                        <Textarea 
                            placeholder="Reason for declining..." 
                            className="bg-slate-50 border-slate-200 rounded-lg p-3 text-sm text-slate-900 focus:bg-white focus:border-blue-500 min-h-[100px]"
                            value={rejectReason}
                            onChange={(e) => setRejectReason(e.target.value)}
                        />
                    </div>
                    <DialogFooter className="gap-2 sm:gap-0">
                        <Button 
                            variant="outline" 
                            size="sm"
                            onClick={() => setRejectingId(null)}
                            className="rounded-lg text-xs font-medium text-slate-700 border-slate-200 hover:bg-slate-50"
                        >
                            Cancel
                        </Button>
                        <Button 
                            size="sm"
                            onClick={confirmReject}
                            disabled={!rejectReason.trim()}
                            className="bg-rose-600 text-white hover:bg-rose-700 rounded-lg px-4 text-xs font-medium shadow-xs disabled:opacity-50"
                        >
                            Confirm Decline
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>
        </Layout>
    );
}
