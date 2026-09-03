import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  AlertCircle,
  CheckCircle2,
  XCircle,
  Clock,
  Loader2,
  LogOut,
  CalendarDays,
  FileText,
  AlertTriangle,
  Info,
} from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";

interface ResignationRequest {
  id: number;
  reason: string;
  comments?: string;
  applied_date: string;
  status: string;
  approved_date?: string;
  notice_period_end_date?: string;
  rejection_reason?: string;
  rejected_date?: string;
}

const STATUS_CONFIG: Record<string, { label: string; color: string; icon: React.ReactNode }> = {
  Pending: {
    label: "Pending Review",
    color: "bg-amber-100 text-amber-800 border-amber-200",
    icon: <Clock className="h-3.5 w-3.5" />,
  },
  "Notice Period": {
    label: "Notice Period",
    color: "bg-blue-100 text-blue-800 border-blue-200",
    icon: <CalendarDays className="h-3.5 w-3.5" />,
  },
  Approved: {
    label: "Approved",
    color: "bg-emerald-100 text-emerald-800 border-emerald-200",
    icon: <CheckCircle2 className="h-3.5 w-3.5" />,
  },
  Rejected: {
    label: "Rejected",
    color: "bg-red-100 text-red-800 border-red-200",
    icon: <XCircle className="h-3.5 w-3.5" />,
  },
  Resigned: {
    label: "Resigned",
    color: "bg-gray-200 text-gray-700 border-gray-300",
    icon: <LogOut className="h-3.5 w-3.5" />,
  },
};

export default function EmployeeResignation() {
  const [reason, setReason] = useState("");
  const [comments, setComments] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [history, setHistory] = useState<ResignationRequest[]>([]);
  const [confirmed, setConfirmed] = useState(false);

  const fetchStatus = async () => {
    setLoading(true);
    try {
      const res = await fetchWithAuth("/api/resignation/status");
      const data = await res.json();
      if (data.success) setHistory(data.data || []);
    } catch {
      toast.error("Could not load resignation status.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStatus();
  }, []);

  const activeRequest = history.find((r) =>
    ["Pending", "Notice Period"].includes(r.status)
  );
  const latestRejectedRequest =
    !activeRequest && history.find((r) => r.status === "Rejected" && r.rejection_reason);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reason.trim()) return toast.error("Reason for resignation is required.");
    if (!confirmed)
      return toast.error("Please confirm that you understand this action cannot be undone.");

    setSubmitting(true);
    try {
      const res = await fetchWithAuth("/api/resignation/apply", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason: reason.trim(), comments: comments.trim() || undefined }),
      });
      const data = await res.json();
      if (res.ok && data.success) {
        toast.success("Your resignation request has been submitted successfully.");
        setReason("");
        setComments("");
        setConfirmed(false);
        fetchStatus();
      } else {
        toast.error(data.error || "Failed to submit resignation request.");
      }
    } catch {
      toast.error("Network error. Please try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const formatDate = (d?: string) =>
    d ? new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "—";

  return (
    <Layout>
      <div className="resignation-page w-full min-w-0 space-y-6 pb-16 animate-in fade-in duration-500">
        {/* Header */}
        <div className="bg-white p-7 rounded-2xl border border-gray-200 shadow-sm">
          <div className="flex min-w-0 items-center gap-3">
            <div className="p-2.5 bg-red-50 rounded-xl border border-red-100">
              <LogOut className="h-6 w-6 text-red-600" />
            </div>
            <div className="min-w-0">
              <h1 className="text-2xl font-bold text-gray-900">Resignation</h1>
              <p className="text-gray-500 mt-0.5 text-sm">
                Submit your resignation request and track its status here.
              </p>
            </div>
          </div>
        </div>

        {/* Active Status Banner */}
        {activeRequest && (
          <div
            className={`resignation-status-banner flex flex-wrap items-start gap-4 p-5 rounded-2xl border sm:flex-nowrap ${
              activeRequest.status === "Notice Period"
                ? "bg-blue-50 border-blue-200"
                : "bg-amber-50 border-amber-200"
            }`}
          >
            <div
              className={`p-2 rounded-lg ${
                activeRequest.status === "Notice Period"
                  ? "bg-blue-100 text-blue-700"
                  : "bg-amber-100 text-amber-700"
              }`}
            >
              <Info className="h-5 w-5" />
            </div>
            <div className="min-w-0 flex-1">
              <p
                className={`font-semibold text-sm ${
                  activeRequest.status === "Notice Period" ? "text-blue-900" : "text-amber-900"
                }`}
              >
                {activeRequest.status === "Notice Period"
                  ? `You are in your Notice Period — ending on ${formatDate(activeRequest.notice_period_end_date)}`
                  : "You have a resignation request pending approval."}
              </p>
              <p
                className={`text-xs mt-1 ${
                  activeRequest.status === "Notice Period" ? "text-blue-700" : "text-amber-700"
                }`}
              >
                Applied on {formatDate(activeRequest.applied_date)}
                {activeRequest.approved_date && ` · Approved on ${formatDate(activeRequest.approved_date)}`}
              </p>
            </div>
            <Badge className={`resignation-status-badge ${STATUS_CONFIG[activeRequest.status]?.color} border font-semibold gap-1.5 flex items-center`}>
              {STATUS_CONFIG[activeRequest.status]?.icon}
              {STATUS_CONFIG[activeRequest.status]?.label}
            </Badge>
          </div>
        )}

        {latestRejectedRequest && (
          <div className="resignation-status-banner flex flex-wrap items-start gap-4 rounded-2xl border border-red-200 bg-red-50 p-5 sm:flex-nowrap">
            <div className="shrink-0 rounded-lg bg-red-100 p-2 text-red-700">
              <XCircle className="h-5 w-5" />
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-bold text-red-900">Your resignation request was rejected</p>
              <p className="mt-1 text-xs font-semibold uppercase tracking-wide text-red-600">
                Reason from admin
              </p>
              <p className="mt-1 text-sm leading-relaxed text-red-800 [overflow-wrap:anywhere]">
                {latestRejectedRequest.rejection_reason}
              </p>
              <p className="mt-2 text-xs text-red-600">
                Applied on {formatDate(latestRejectedRequest.applied_date)}
                {latestRejectedRequest.rejected_date &&
                  ` · Rejected on ${formatDate(latestRejectedRequest.rejected_date)}`}
              </p>
            </div>
            <Badge className="resignation-status-badge flex items-center gap-1.5 border border-red-200 bg-red-100 font-semibold text-red-800">
              <XCircle className="h-3.5 w-3.5" />
              Rejected
            </Badge>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
          {/* Apply Form */}
          <div className="lg:col-span-3">
            <Card className="resignation-form-card bg-white border-gray-200 rounded-2xl shadow-sm h-full">
              <div className="p-6 border-b border-gray-100 flex items-center gap-3">
                <div className="p-2 bg-red-50 rounded-lg border border-red-100">
                  <FileText className="h-5 w-5 text-red-600" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-gray-900">Apply for Resignation</h2>
                  <p className="text-xs text-gray-500 mt-0.5">
                    Please fill in the details below.
                  </p>
                </div>
              </div>
              <CardContent className="p-6">
                {activeRequest ? (
                  <div className="flex flex-col items-center justify-center py-10 text-center gap-3 opacity-70">
                    <AlertTriangle className="h-10 w-10 text-amber-400" />
                    <p className="text-sm font-semibold text-gray-600">
                      You already have an active resignation request.
                    </p>
                    <p className="text-xs text-gray-400">
                      You cannot submit another request while one is in progress.
                    </p>
                  </div>
                ) : (
                  <form onSubmit={handleSubmit} className="resignation-form min-w-0 space-y-5">
                    {/* Reason */}
                    <div className="resignation-field grid w-full min-w-0 gap-2">
                      <Label htmlFor="resignation-reason" className="block text-sm font-semibold text-gray-700">
                        Reason for Resignation <span className="text-red-500">*</span>
                      </Label>
                      <Textarea
                        id="resignation-reason"
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                        placeholder="Provide your primary reason for resigning..."
                        className="resignation-textarea block box-border w-full max-w-full min-w-0 bg-gray-50 text-gray-800 border-gray-200 min-h-[110px] rounded-lg focus:ring-red-400 focus:border-red-300 placeholder:text-gray-400 text-sm resize-none"
                        required
                      />
                    </div>

                    {/* Comments */}
                    <div className="resignation-field grid w-full min-w-0 gap-2">
                      <Label htmlFor="resignation-comments" className="block text-sm font-semibold text-gray-700">
                        Additional Comments{" "}
                        <span className="text-gray-400 font-normal">(Optional)</span>
                      </Label>
                      <Textarea
                        id="resignation-comments"
                        value={comments}
                        onChange={(e) => setComments(e.target.value)}
                        placeholder="Any additional information you'd like to share..."
                        className="resignation-textarea block box-border w-full max-w-full min-w-0 bg-gray-50 text-gray-800 border-gray-200 min-h-[80px] rounded-lg focus:ring-red-400 focus:border-red-300 placeholder:text-gray-400 text-sm resize-none"
                      />
                    </div>

                    {/* Warning */}
                    <div className="resignation-notice flex items-start gap-3 p-4 bg-red-50 border border-red-100 rounded-xl">
                      <AlertTriangle className="h-5 w-5 text-red-500 shrink-0 mt-0.5" />
                      <div>
                        <p className="text-sm text-red-700 font-semibold">
                          Important Notice
                        </p>
                        <p className="text-xs text-red-600 mt-1 leading-relaxed">
                          Once approved, you will be placed under a <strong>2-month notice period</strong>.
                          After your notice period ends, your status will automatically change to <strong>Resigned</strong>.
                        </p>
                      </div>
                    </div>

                    {/* Confirmation Checkbox */}
                    <label className="resignation-confirmation flex items-start gap-3 cursor-pointer p-3 rounded-lg border border-gray-200 hover:bg-gray-50 transition-colors">
                      <input
                        type="checkbox"
                        checked={confirmed}
                        onChange={(e) => setConfirmed(e.target.checked)}
                        className="resignation-checkbox mt-0.5 h-4 w-4 shrink-0 accent-red-600"
                      />
                      <span className="text-sm text-gray-700 font-medium leading-snug">
                        I understand that submitting this resignation request will initiate the offboarding process and cannot be undone once approved.
                      </span>
                    </label>

                    {/* Actions */}
                    <div className="resignation-actions flex flex-wrap justify-end gap-3 pt-2 border-t border-gray-100">
                      <Button
                        type="button"
                        variant="outline"
                        className="resignation-action border-gray-200 text-gray-600 hover:bg-gray-50 rounded-lg px-6 h-11"
                        onClick={() => {
                          setReason("");
                          setComments("");
                          setConfirmed(false);
                        }}
                      >
                        Clear
                      </Button>
                      <Button
                        type="submit"
                        disabled={submitting}
                        className="resignation-action bg-red-600 hover:bg-red-700 text-white rounded-lg px-8 h-11 font-semibold shadow-sm transition-all"
                      >
                        {submitting ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin mr-2" />
                            Submitting...
                          </>
                        ) : (
                          "Submit Resignation"
                        )}
                      </Button>
                    </div>
                  </form>
                )}
              </CardContent>
            </Card>
          </div>

          {/* My Resignation History */}
          <div className="lg:col-span-2">
            <Card className="resignation-history-card bg-white border-gray-200 rounded-2xl shadow-sm h-full">
              <div className="p-6 border-b border-gray-100 flex items-center gap-3">
                <div className="p-2 bg-gray-100 rounded-lg border border-gray-200">
                  <FileText className="h-5 w-5 text-gray-600" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-gray-900">My Status</h2>
                  <p className="text-xs text-gray-500 mt-0.5">History of your resignation requests.</p>
                </div>
              </div>
              <CardContent className="p-4">
                {loading ? (
                  <div className="flex flex-col items-center justify-center py-12 gap-3">
                    <Loader2 className="h-7 w-7 animate-spin text-gray-400" />
                    <p className="text-sm text-gray-500">Loading status...</p>
                  </div>
                ) : history.length === 0 ? (
                  <div className="flex flex-col items-center justify-center py-12 gap-3 opacity-60">
                    <LogOut className="h-10 w-10 text-gray-300" />
                    <p className="text-sm font-semibold text-gray-500">No requests yet</p>
                    <p className="text-xs text-gray-400 text-center">
                      Your resignation history will appear here.
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    {history.map((req) => {
                      const cfg = STATUS_CONFIG[req.status] || STATUS_CONFIG["Pending"];
                      return (
                        <div
                          key={req.id}
                          className="resignation-history-item min-w-0 p-4 rounded-xl border border-gray-100 bg-gray-50 space-y-2.5 hover:shadow-sm transition-all"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="text-xs text-gray-500 font-medium">
                              Applied: {formatDate(req.applied_date)}
                            </span>
                            <Badge className={`resignation-status-badge ${cfg.color} border font-semibold gap-1.5 flex items-center text-[11px]`}>
                              {cfg.icon}
                              {cfg.label}
                            </Badge>
                          </div>
                          <p className="text-sm text-gray-700 font-medium line-clamp-2">{req.reason}</p>
                          {req.status === "Rejected" && req.rejection_reason && (
                            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2">
                              <p className="text-[11px] font-bold uppercase tracking-wide text-red-600">
                                Admin Rejection Reason
                              </p>
                              <p className="mt-1 text-sm text-red-800 [overflow-wrap:anywhere]">
                                {req.rejection_reason}
                              </p>
                              {req.rejected_date && (
                                <p className="mt-1 text-xs text-red-600">
                                  Rejected: {formatDate(req.rejected_date)}
                                </p>
                              )}
                            </div>
                          )}
                          {req.approved_date && (
                            <p className="text-xs text-gray-500">
                              Approved: {formatDate(req.approved_date)}
                            </p>
                          )}
                          {req.notice_period_end_date && (
                            <div className="resignation-notice-date flex items-center gap-1.5 text-xs text-blue-700 bg-blue-50 border border-blue-100 rounded-lg px-2.5 py-1.5 font-medium">
                              <CalendarDays className="h-3.5 w-3.5" />
                              Notice ends: {formatDate(req.notice_period_end_date)}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </Layout>
  );
}
