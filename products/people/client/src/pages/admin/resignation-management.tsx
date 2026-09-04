import { useState, useEffect, useCallback } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import {
  LogOut,
  Loader2,
  CheckCircle2,
  XCircle,
  Clock,
  CalendarDays,
  Search,
  Users,
  AlertTriangle,
  UserCheck,
} from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";

interface ResignationRequest {
  id: number;
  employee_id: number;
  employee_name: string;
  department: string;
  reason: string;
  comments?: string;
  applied_date: string;
  status: string;
  approved_by_name?: string;
  approved_date?: string;
  notice_period_end_date?: string;
  rejection_reason?: string;
  rejected_date?: string;
}

const STATUS_CONFIG: Record<string, { label: string; color: string; icon: React.ReactNode }> = {
  Pending: {
    label: "Pending",
    color: "bg-amber-100 text-amber-800 border-amber-200",
    icon: <Clock className="h-3 w-3" />,
  },
  "Notice Period": {
    label: "Notice Period",
    color: "bg-blue-100 text-blue-800 border-blue-200",
    icon: <CalendarDays className="h-3 w-3" />,
  },
  Approved: {
    label: "Approved",
    color: "bg-emerald-100 text-emerald-800 border-emerald-200",
    icon: <CheckCircle2 className="h-3 w-3" />,
  },
  Rejected: {
    label: "Rejected",
    color: "bg-red-100 text-red-800 border-red-200",
    icon: <XCircle className="h-3 w-3" />,
  },
  Resigned: {
    label: "Resigned",
    color: "bg-gray-200 text-gray-700 border-gray-300",
    icon: <LogOut className="h-3 w-3" />,
  },
};

const FILTER_TABS = ["All", "Pending", "Notice Period", "Resigned", "Rejected"];

export default function AdminResignationManagement() {
  const [requests, setRequests] = useState<ResignationRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState("All");
  const [search, setSearch] = useState("");
  const [actionLoading, setActionLoading] = useState<number | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [rejectRequest, setRejectRequest] = useState<ResignationRequest | null>(null);
  const [rejectionReason, setRejectionReason] = useState("");

  const fetchRequests = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetchWithAuth("/api/resignation/admin/requests");
      const data = await res.json();
      if (data.success) setRequests(data.data || []);
      else toast.error(data.error || "Failed to load resignation requests.");
    } catch {
      toast.error("Network error loading requests.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchRequests();
  }, [fetchRequests]);

  const handleApprove = async (id: number) => {
    setActionLoading(id);
    try {
      const res = await fetchWithAuth(`/api/resignation/admin/approve/${id}`, { method: "POST" });
      const data = await res.json();
      if (res.ok && data.success) {
        toast.success(
          `Resignation approved. Notice period ends on: ${data.data?.notice_period_end_date || "—"}`
        );
        fetchRequests();
      } else {
        toast.error(data.error || "Failed to approve request.");
      }
    } catch {
      toast.error("Network error.");
    } finally {
      setActionLoading(null);
    }
  };

  const openRejectDialog = (request: ResignationRequest) => {
    setRejectRequest(request);
    setRejectionReason("");
  };

  const handleReject = async () => {
    if (!rejectRequest) return;

    const reason = rejectionReason.trim();
    if (!reason) {
      toast.error("Enter a reason before rejecting this resignation.");
      return;
    }

    setActionLoading(rejectRequest.id);
    try {
      const res = await fetchWithAuth(`/api/resignation/admin/reject/${rejectRequest.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason }),
      });
      const data = await res.json();
      if (res.ok && data.success) {
        toast.success("Resignation request rejected.");
        setRejectRequest(null);
        setRejectionReason("");
        fetchRequests();
      } else {
        toast.error(data.error || "Failed to reject request.");
      }
    } catch {
      toast.error("Network error.");
    } finally {
      setActionLoading(null);
    }
  };

  const formatDate = (d?: string) =>
    d ? new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "—";

  const filtered = requests.filter((r) => {
    const matchTab = activeTab === "All" || r.status === activeTab;
    const matchSearch =
      search === "" ||
      r.employee_name?.toLowerCase().includes(search.toLowerCase()) ||
      r.department?.toLowerCase().includes(search.toLowerCase());
    return matchTab && matchSearch;
  });

  const counts = {
    All: requests.length,
    Pending: requests.filter((r) => r.status === "Pending").length,
    "Notice Period": requests.filter((r) => r.status === "Notice Period").length,
    Resigned: requests.filter((r) => r.status === "Resigned").length,
    Rejected: requests.filter((r) => r.status === "Rejected").length,
  };

  return (
    <Layout>
      <div className="w-full space-y-6 pb-16 animate-in fade-in duration-500">
        {/* Header */}
        <div className="bg-white p-7 rounded-2xl border border-gray-200 shadow-sm">
          <div className="flex flex-col sm:flex-row sm:items-center gap-4 justify-between">
            <div className="flex items-center gap-3">
              <div className="p-2.5 bg-red-50 rounded-xl border border-red-100">
                <LogOut className="h-6 w-6 text-red-600" />
              </div>
              <div>
                <h1 className="text-2xl font-bold text-gray-900">Resignation Management</h1>
                <p className="text-gray-500 mt-0.5 text-sm">
                  Review and manage employee resignation requests.
                </p>
              </div>
            </div>
            <div className="relative w-full sm:w-64">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
              <Input
                placeholder="Search name or department"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-9 h-10 bg-gray-50 border-gray-200 text-gray-800 rounded-lg text-sm"
              />
            </div>
          </div>
        </div>

        {/* Stats Cards */}
        <div className="grid min-w-0 grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 auto-rows-fr items-stretch gap-4">
          {[
            { label: "Total Requests", count: counts.All, color: "bg-gray-50 border-gray-200", text: "text-gray-800", icon: <Users className="h-5 w-5 text-gray-500" /> },
            { label: "Pending Review", count: counts.Pending, color: "bg-amber-50 border-amber-200", text: "text-amber-900", icon: <Clock className="h-5 w-5 text-amber-500" /> },
            { label: "Notice Period", count: counts["Notice Period"], color: "bg-blue-50 border-blue-200", text: "text-blue-900", icon: <CalendarDays className="h-5 w-5 text-blue-500" /> },
            { label: "Resigned", count: counts.Resigned, color: "bg-red-50 border-red-200", text: "text-red-900", icon: <UserCheck className="h-5 w-5 text-red-500" /> },
          ].map((s) => (
            <Card key={s.label} className={`${s.color} h-full min-w-0 rounded-2xl border`}>
              <CardContent className="h-full min-w-0 p-4 sm:p-5 flex items-center gap-3 sm:gap-4">
                <div className="shrink-0 p-2.5 bg-white rounded-xl shadow-sm border border-black/5">{s.icon}</div>
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide [overflow-wrap:anywhere]">{s.label}</p>
                  <p className={`text-2xl font-black tabular-nums break-words ${s.text}`}>{s.count}</p>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>

        {/* Filter Tabs */}
        <div className="flex gap-2 flex-wrap">
          {FILTER_TABS.map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 rounded-xl text-sm font-semibold transition-all border ${
                activeTab === tab
                  ? "bg-gray-900 text-white border-gray-900 shadow-sm"
                  : "bg-white text-gray-600 border-gray-200 hover:border-gray-300 hover:bg-gray-50"
              }`}
            >
              {tab}
              {(counts as any)[tab] !== undefined && (
                <span
                  className={`ml-2 px-1.5 py-0.5 rounded-md text-[11px] font-bold ${
                    activeTab === tab ? "bg-white/20 text-white" : "bg-gray-100 text-gray-600"
                  }`}
                >
                  {(counts as any)[tab]}
                </span>
              )}
            </button>
          ))}
        </div>

        {/* Requests Table */}
        <Card className="bg-white border-gray-200 rounded-2xl shadow-sm overflow-hidden">
          {loading ? (
            <div className="flex flex-col items-center justify-center py-20 gap-4">
              <Loader2 className="h-8 w-8 animate-spin text-gray-400" />
              <p className="text-sm text-gray-500">Loading resignation requests...</p>
            </div>
          ) : filtered.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-20 gap-4 opacity-60">
              <LogOut className="h-12 w-12 text-gray-300" />
              <p className="text-sm font-semibold text-gray-500">No resignation requests found</p>
              <p className="text-xs text-gray-400">
                {activeTab !== "All" ? `No requests with status "${activeTab}".` : "No resignation requests have been submitted yet."}
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full table-fixed text-left border-collapse min-w-[1200px]">
                <colgroup>
                  <col className="w-[17%]" />
                  <col className="w-[12%]" />
                  <col className="w-[13%]" />
                  <col className="w-[20%]" />
                  <col className="w-[13%]" />
                  <col className="w-[10%]" />
                  <col className="w-[15%]" />
                </colgroup>
                <thead>
                  <tr className="border-b border-gray-100 bg-gray-50">
                    {["Employee", "Department", "Applied On", "Reason", "Notice End", "Status", "Actions"].map((h) => (
                      <th
                        key={h}
                        className={`py-3.5 px-5 text-xs font-semibold uppercase tracking-wider text-gray-500 ${h === "Actions" ? "text-right" : ""}`}
                      >
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {filtered.map((req) => {
                    const cfg = STATUS_CONFIG[req.status] || STATUS_CONFIG["Pending"];
                    const isExpanded = expandedId === req.id;
                    return (
                      <>
                        <tr
                          key={req.id}
                          className="hover:bg-gray-50 transition-colors cursor-pointer"
                          onClick={() => setExpandedId(isExpanded ? null : req.id)}
                        >
                          <td className="py-4 px-5">
                            <div className="flex items-center gap-3">
                              <div className="h-8 w-8 rounded-full bg-gradient-to-br from-red-400 to-red-600 flex items-center justify-center text-white text-xs font-bold shrink-0">
                                {req.employee_name?.charAt(0) || "?"}
                              </div>
                              <span className="text-sm font-semibold text-gray-800">
                                {req.employee_name}
                              </span>
                            </div>
                          </td>
                          <td className="py-4 px-5 text-sm text-gray-600">
                            {req.department || "—"}
                          </td>
                          <td className="py-4 px-5 text-sm text-gray-600 whitespace-nowrap">
                            {formatDate(req.applied_date)}
                          </td>
                          <td className="py-4 px-5 text-sm text-gray-600 align-middle">
                            <div className="min-w-0 truncate" title={req.reason}>
                              {req.reason}
                            </div>
                          </td>
                          <td className="py-4 px-5 text-sm text-gray-600 whitespace-nowrap">
                            {req.notice_period_end_date ? (
                              <span className="text-blue-700 font-medium">
                                {formatDate(req.notice_period_end_date)}
                              </span>
                            ) : (
                              "—"
                            )}
                          </td>
                          <td className="py-4 px-5">
                            <Badge
                              className={`${cfg.color} border font-semibold gap-1.5 flex items-center w-fit text-[11px]`}
                            >
                              {cfg.icon}
                              {cfg.label}
                            </Badge>
                          </td>
                          <td className="py-4 px-5 text-right">
                            {req.status === "Pending" ? (
                              <div className="flex items-center justify-end gap-2" onClick={(e) => e.stopPropagation()}>
                                <Button
                                  size="sm"
                                  disabled={actionLoading === req.id}
                                  onClick={() => handleApprove(req.id)}
                                  className="h-8 px-3 text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg"
                                >
                                  {actionLoading === req.id ? (
                                    <Loader2 className="h-3 w-3 animate-spin" />
                                  ) : (
                                    <>
                                      <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
                                      Approve
                                    </>
                                  )}
                                </Button>
                                <Button
                                  size="sm"
                                  disabled={actionLoading === req.id}
                                  onClick={() => openRejectDialog(req)}
                                  variant="outline"
                                  className="h-8 px-3 text-xs font-semibold border-red-200 text-red-600 hover:bg-red-50 rounded-lg"
                                >
                                  {actionLoading === req.id ? (
                                    <Loader2 className="h-3 w-3 animate-spin" />
                                  ) : (
                                    <>
                                      <XCircle className="h-3.5 w-3.5 mr-1" />
                                      Reject
                                    </>
                                  )}
                                </Button>
                              </div>
                            ) : (
                              <span className="text-gray-300 px-3 text-sm">—</span>
                            )}
                          </td>
                        </tr>
                        {isExpanded && (
                          <tr key={`${req.id}-expanded`} className="bg-gray-50 border-b border-gray-100">
                            <td colSpan={7} className="px-5 py-4">
                              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
                                <div className="min-w-0">
                                  <p className="font-semibold text-gray-500 text-xs uppercase tracking-wide mb-1">Reason</p>
                                  <p className="text-gray-800 [overflow-wrap:anywhere]">{req.reason}</p>
                                </div>
                                {req.comments && (
                                  <div>
                                    <p className="font-semibold text-gray-500 text-xs uppercase tracking-wide mb-1">Comments</p>
                                    <p className="text-gray-700">{req.comments}</p>
                                  </div>
                                )}
                                {req.approved_by_name && (
                                  <div>
                                    <p className="font-semibold text-gray-500 text-xs uppercase tracking-wide mb-1">Approved By</p>
                                    <p className="text-gray-700">{req.approved_by_name} on {formatDate(req.approved_date)}</p>
                                  </div>
                                )}
                                {req.rejection_reason && (
                                  <div className="rounded-xl border border-red-200 bg-red-50 p-3">
                                    <p className="font-semibold text-red-600 text-xs uppercase tracking-wide mb-1">Rejection Reason</p>
                                    <p className="text-red-800 [overflow-wrap:anywhere]">{req.rejection_reason}</p>
                                    {req.rejected_date && (
                                      <p className="mt-1.5 text-xs text-red-600">Rejected on {formatDate(req.rejected_date)}</p>
                                    )}
                                  </div>
                                )}
                              </div>
                            </td>
                          </tr>
                        )}
                      </>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Dialog
          open={Boolean(rejectRequest)}
          onOpenChange={(open) => {
            if (!open && actionLoading === null) {
              setRejectRequest(null);
              setRejectionReason("");
            }
          }}
        >
          <DialogContent className="bg-white sm:max-w-[480px] rounded-2xl">
            <DialogHeader className="border-b border-gray-100 pb-4">
              <DialogTitle className="flex items-center gap-2 text-xl font-bold text-gray-900">
                <XCircle className="h-5 w-5 text-red-600" />
                Reject Resignation
              </DialogTitle>
              {rejectRequest && (
                <p className="mt-1 text-sm text-gray-500">
                  Provide a reason for rejecting {rejectRequest.employee_name}'s resignation.
                </p>
              )}
            </DialogHeader>

            <div className="space-y-4 pt-2">
              <div className="space-y-2">
                <Label htmlFor="resignation-rejection-reason" className="text-sm font-semibold text-gray-700">
                  Rejection Reason <span className="text-red-600">*</span>
                </Label>
                <Textarea
                  id="resignation-rejection-reason"
                  value={rejectionReason}
                  onChange={(e) => setRejectionReason(e.target.value.slice(0, 1000))}
                  placeholder="Explain why this resignation request is being rejected..."
                  className="min-h-[130px] resize-none border-gray-200 bg-gray-50 text-gray-900 focus:border-red-300 focus:ring-red-300"
                  disabled={actionLoading !== null}
                  autoFocus
                  required
                />
                <div className="flex items-center justify-between gap-3 text-xs">
                  <span className={rejectionReason.trim() ? "text-gray-500" : "font-medium text-red-600"}>
                    A reason is required to continue.
                  </span>
                  <span className="tabular-nums text-gray-400">{rejectionReason.length}/1000</span>
                </div>
              </div>

              <div className="flex justify-end gap-3 border-t border-gray-100 pt-4">
                <Button
                  type="button"
                  variant="outline"
                  disabled={actionLoading !== null}
                  onClick={() => {
                    setRejectRequest(null);
                    setRejectionReason("");
                  }}
                  className="border-gray-200"
                >
                  Cancel
                </Button>
                <Button
                  type="button"
                  onClick={handleReject}
                  disabled={!rejectionReason.trim() || actionLoading !== null}
                  className="bg-red-600 text-white hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {actionLoading !== null ? (
                    <>
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      Rejecting...
                    </>
                  ) : (
                    <>
                      <XCircle className="mr-2 h-4 w-4" />
                      Confirm Rejection
                    </>
                  )}
                </Button>
              </div>
            </div>
          </DialogContent>
        </Dialog>
      </div>
    </Layout>
  );
}
