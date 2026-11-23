import { useState, useEffect } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { AlertCircle, Clock, CheckCircle2, Sparkles, RefreshCw, AlertTriangle, ShieldCheck } from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

interface AttendanceAnomalyModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export function AttendanceAnomalyModal({ isOpen, onClose }: AttendanceAnomalyModalProps) {
  const [loading, setLoading] = useState<boolean>(true);
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchAnomalies = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await fetchWithAuth("/api/ai/attendance/anomaly-explanation");
      const json = await res.json();
      if (json.success && json.data) {
        setData(json.data);
      } else {
        setError(json.message || "Failed to load anomaly explanations.");
      }
    } catch (e: any) {
      setError(e.message || "Network error loading anomalies.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchAnomalies();
    }
  }, [isOpen]);

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-2xl bg-white p-6 rounded-2xl border border-slate-200 shadow-xl max-h-[88vh] overflow-y-auto">
        <DialogHeader className="mb-3">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-2.5">
              <span className="p-2 rounded-xl bg-amber-100 text-amber-700">
                <Sparkles className="h-5 w-5" />
              </span>
              <div>
                <DialogTitle className="text-xl font-bold text-slate-900">
                  AI Attendance Anomaly Explainer
                </DialogTitle>
                <DialogDescription className="text-xs text-slate-500">
                  Identifies verified attendance irregularities and managerial next steps
                </DialogDescription>
              </div>
            </div>
            <Button variant="ghost" size="sm" onClick={fetchAnomalies} disabled={loading} className="text-xs text-slate-500">
              <RefreshCw className={`h-3.5 w-3.5 mr-1.5 ${loading ? "animate-spin" : ""}`} />
              Re-scan
            </Button>
          </div>
        </DialogHeader>

        {loading ? (
          <div className="space-y-4 py-8 animate-pulse">
            <div className="h-20 bg-amber-50/50 rounded-xl" />
            <div className="h-32 bg-slate-100 rounded-xl" />
          </div>
        ) : error ? (
          <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 flex items-center gap-3">
            <AlertCircle className="h-5 w-5 shrink-0 text-rose-600" />
            <p className="text-xs font-medium">{error}</p>
          </div>
        ) : data ? (
          <div className="space-y-5">
            {/* Overview Banner */}
            <div className="p-4 rounded-xl bg-gradient-to-r from-amber-50/60 via-orange-50/40 to-slate-50 border border-amber-200/80 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-amber-900 uppercase tracking-wider">
                  Pattern Summary ({data.month || "Current Month"})
                </span>
                <span className="text-xs font-extrabold px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-800 border border-amber-300">
                  {data.total_anomalies_detected} Anomalies Flagged
                </span>
              </div>
              <p className="text-xs text-slate-800 leading-relaxed">
                {data.ai_narrative_explanation}
              </p>
            </div>

            {/* Anomaly Breakdown Cards */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                <p className="text-[10px] font-bold text-slate-500 uppercase">Repeated Late (3+)</p>
                <p className="text-lg font-black text-amber-600 mt-1">
                  {data.repeated_late_arrivals?.length || 0}
                </p>
                <p className="text-[10px] text-slate-400 mt-0.5">Employees with chronic lateness</p>
              </div>

              <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                <p className="text-[10px] font-bold text-slate-500 uppercase">Missing Checkouts</p>
                <p className="text-lg font-black text-rose-600 mt-1">
                  {data.missing_checkouts_yesterday?.length || 0}
                </p>
                <p className="text-[10px] text-slate-400 mt-0.5">Unclosed entries from yesterday</p>
              </div>

              <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                <p className="text-[10px] font-bold text-slate-500 uppercase">Unusual Overtime</p>
                <p className="text-lg font-black text-indigo-600 mt-1">
                  {data.high_overtime_records?.length || 0}
                </p>
                <p className="text-[10px] text-slate-400 mt-0.5">Records exceeding 10.5h/day</p>
              </div>
            </div>

            {/* Actionable Recommendations */}
            {data.actionable_recommendations && data.actionable_recommendations.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                  Recommended HR Interventions
                </p>
                <ul className="space-y-1.5 text-xs text-slate-700">
                  {data.actionable_recommendations.map((action: string, idx: number) => (
                    <li key={idx} className="flex items-start gap-2 bg-emerald-50/40 p-2.5 rounded-lg border border-emerald-100">
                      <span className="font-bold text-emerald-700 shrink-0">{idx + 1}.</span>
                      <span>{action}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        ) : null}

        <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-400">
          <span className="flex items-center gap-1">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
            Verified against live attendance logs
          </span>
          <Button variant="outline" size="sm" onClick={onClose} className="text-xs">
            Close
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
