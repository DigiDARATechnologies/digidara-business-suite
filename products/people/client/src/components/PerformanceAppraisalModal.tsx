import { useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Loader2, Sparkles, CheckCircle2, AlertCircle, Copy, Check, BarChart2, Calendar, ShieldCheck } from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";

interface PerformanceAppraisalModalProps {
  isOpen: boolean;
  onClose: () => void;
  employee: {
    id: number;
    name?: string;
    designation?: string;
    department?: string;
  } | null;
}

export function PerformanceAppraisalModal({ isOpen, onClose, employee }: PerformanceAppraisalModalProps) {
  const [periodDays, setPeriodDays] = useState("90");
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [result, setResult] = useState<any | null>(null);

  const handleGenerate = async () => {
    if (!employee?.id) return;
    setLoading(true);
    setResult(null);

    try {
      const res = await fetchWithAuth("/api/ai/performance/generate-draft", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          employee_id: employee.id,
          period_days: parseInt(periodDays, 10),
        }),
      });

      const data = await res.json();
      if (!res.ok || !data.success) {
        throw new Error(data.message || "Failed to generate appraisal draft");
      }

      setResult(data.data);
      toast.success("Appraisal draft generated successfully");
    } catch (err: any) {
      toast.error(err.message || "Unable to generate performance draft");
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = () => {
    if (!result?.draft) return;
    const d = result.draft;
    const text = `PERFORMANCE APPRAISAL DRAFT (${result.period_days || periodDays} Days)
Employee: ${employee?.name || "Employee"} (${employee?.designation || ""})
Overall Rating: ${d.overall_rating}

SUMMARY:
${d.manager_summary || ""}

ACHIEVEMENTS:
${(d.achievements || []).map((a: string) => `• ${a}`).join("\n")}

KEY STRENGTHS:
${(d.strengths || []).map((s: string) => `• ${s}`).join("\n")}

AREAS FOR IMPROVEMENT:
${(d.areas_for_improvement || []).map((i: string) => `• ${i}`).join("\n")}

DISCLAIMER:
${d.disclaimer || "AI-generated draft for manager review only."}
`;
    navigator.clipboard.writeText(text);
    setCopied(true);
    toast.success("Copied draft to clipboard");
    setTimeout(() => setCopied(false), 2000);
  };

  const handleClose = () => {
    setResult(null);
    onClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && handleClose()}>
      <DialogContent className="max-w-2xl max-h-[85vh] overflow-y-auto bg-white rounded-2xl p-6 sm:p-7">
        <DialogHeader className="border-b border-slate-100 pb-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-xl bg-violet-50 text-violet-600 border border-violet-100">
                <Sparkles className="w-5 h-5" />
              </div>
              <div>
                <DialogTitle className="text-lg font-bold text-slate-900">
                  AI Performance Appraisal Draft
                </DialogTitle>
                <p className="text-xs text-slate-500 mt-0.5">
                  Synthesize attendance, activity, and achievements into an objective review
                </p>
              </div>
            </div>
            <Badge variant="outline" className="text-xs bg-slate-50 text-slate-600 font-medium">
              Employee #{employee?.id}
            </Badge>
          </div>
        </DialogHeader>

        <div className="space-y-5 py-4">
          {/* Target employee banner & period selector */}
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <p className="text-xs text-slate-500 font-medium">Evaluating Employee</p>
              <h4 className="text-sm font-bold text-slate-800">{employee?.name || "Unknown"}</h4>
              <p className="text-xs text-slate-600">
                {employee?.designation || "Staff"} • {employee?.department || "General"}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <div className="w-36">
                <Select value={periodDays} onValueChange={setPeriodDays} disabled={loading}>
                  <SelectTrigger className="h-9 text-xs bg-white border-slate-300">
                    <SelectValue placeholder="Period" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="30">Last 30 Days</SelectItem>
                    <SelectItem value="60">Last 60 Days</SelectItem>
                    <SelectItem value="90">Last 90 Days (Quarter)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <Button
                onClick={handleGenerate}
                disabled={loading}
                className="h-9 bg-violet-600 hover:bg-violet-700 text-white text-xs font-semibold px-4 rounded-lg flex items-center gap-1.5 shadow-sm"
              >
                {loading ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    Analyzing...
                  </>
                ) : (
                  <>
                    <Sparkles className="w-3.5 h-3.5" />
                    {result ? "Regenerate" : "Generate Draft"}
                  </>
                )}
              </Button>
            </div>
          </div>

          {/* Result view */}
          {result && (
            <div className="space-y-4">
              {/* Metrics summary */}
              {result.metrics_summary && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                  <div className="p-3 bg-blue-50/70 border border-blue-100 rounded-xl">
                    <p className="text-[11px] font-semibold text-blue-600 uppercase tracking-wider">Attendance</p>
                    <p className="text-lg font-bold text-blue-900 mt-0.5">
                      {result.metrics_summary.present_days || 0} / {result.metrics_summary.total_attendance_days || 0}
                    </p>
                    <p className="text-[10px] text-blue-500">Days present</p>
                  </div>
                  <div className="p-3 bg-amber-50/70 border border-amber-100 rounded-xl">
                    <p className="text-[11px] font-semibold text-amber-600 uppercase tracking-wider">Late Arrivals</p>
                    <p className="text-lg font-bold text-amber-900 mt-0.5">
                      {result.metrics_summary.late_days || 0}
                    </p>
                    <p className="text-[10px] text-amber-500">Recorded late</p>
                  </div>
                  <div className="p-3 bg-emerald-50/70 border border-emerald-100 rounded-xl">
                    <p className="text-[11px] font-semibold text-emerald-600 uppercase tracking-wider">Completed Tasks</p>
                    <p className="text-lg font-bold text-emerald-900 mt-0.5">
                      {result.metrics_summary.completed_tasks || 0}
                    </p>
                    <p className="text-[10px] text-emerald-500">Tasks logged</p>
                  </div>
                  <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl">
                    <p className="text-[11px] font-semibold text-slate-600 uppercase tracking-wider">Pending Tasks</p>
                    <p className="text-lg font-bold text-slate-900 mt-0.5">
                      {result.metrics_summary.pending_tasks || 0}
                    </p>
                    <p className="text-[10px] text-slate-500">Open items</p>
                  </div>
                </div>
              )}

              {/* Rating header */}
              {result.draft && (
                <div className="p-4 rounded-xl border border-violet-100 bg-gradient-to-r from-violet-50/50 to-indigo-50/30">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-semibold text-slate-600">Overall Assessment</span>
                    <Badge className="bg-violet-600 text-white font-semibold text-xs px-2.5 py-0.5">
                      {result.draft.overall_rating || "Evaluated"}
                    </Badge>
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed font-normal">
                    {result.draft.manager_summary}
                  </p>
                </div>
              )}

              {/* Achievements & Strengths */}
              {result.draft?.achievements?.length > 0 && (
                <div className="space-y-1.5">
                  <h5 className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                    Key Accomplishments ({result.period_days || periodDays} Days)
                  </h5>
                  <ul className="space-y-1 pl-1">
                    {result.draft.achievements.map((ach: string, i: number) => (
                      <li key={i} className="text-xs text-slate-600 flex items-start gap-2">
                        <span className="text-emerald-500 font-bold">•</span>
                        <span>{ach}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {result.draft?.strengths?.length > 0 && (
                <div className="space-y-1.5">
                  <h5 className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5 text-amber-500" />
                    Demonstrated Strengths
                  </h5>
                  <ul className="space-y-1 pl-1">
                    {result.draft.strengths.map((str: string, i: number) => (
                      <li key={i} className="text-xs text-slate-600 flex items-start gap-2">
                        <span className="text-amber-500 font-bold">•</span>
                        <span>{str}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {result.draft?.areas_for_improvement?.length > 0 && (
                <div className="space-y-1.5">
                  <h5 className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                    <AlertCircle className="w-3.5 h-3.5 text-sky-600" />
                    Growth & Focus Areas
                  </h5>
                  <ul className="space-y-1 pl-1">
                    {result.draft.areas_for_improvement.map((area: string, i: number) => (
                      <li key={i} className="text-xs text-slate-600 flex items-start gap-2">
                        <span className="text-sky-500 font-bold">•</span>
                        <span>{area}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Disclaimer */}
              <div className="p-3 bg-amber-50/60 border border-amber-200/70 rounded-xl flex items-start gap-2 text-[11px] text-amber-900">
                <ShieldCheck className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <p>
                  {result.draft?.disclaimer ||
                    "This draft was synthesized from verifiable attendance records and activities. The reviewer retains full authority to modify or finalize the appraisal."}
                </p>
              </div>
            </div>
          )}
        </div>

        <DialogFooter className="border-t border-slate-100 pt-4 flex items-center justify-between sm:justify-between">
          <Button variant="ghost" size="sm" onClick={handleClose} className="text-xs text-slate-600">
            Close
          </Button>
          {result?.draft && (
            <Button
              variant="outline"
              size="sm"
              onClick={handleCopy}
              className="text-xs flex items-center gap-1.5 border-slate-200 text-slate-700 hover:bg-slate-50"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? "Copied" : "Copy Draft"}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
