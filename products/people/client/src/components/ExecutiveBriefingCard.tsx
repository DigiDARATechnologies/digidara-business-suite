import { useState, useEffect } from "react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { Sparkles, RefreshCw, CheckCircle2, AlertCircle, ChevronDown, ChevronUp } from "lucide-react";
import { Button } from "@/components/ui/button";

interface BriefingData {
  briefing_date: string;
  headline: string;
  ai_narrative: string;
  attendance_summary: {
    total_employees: number;
    present: number;
    absent: number;
    late: number;
    wfh: number;
    attendance_rate_pct: number;
  };
  leave_summary: {
    pending_approvals: number;
    active_on_leave_today: number;
  };
  payroll_summary: {
    pending_count: number;
    is_cutoff_window: boolean;
  };
  workforce_summary: {
    headcount: number;
    pending_resignations: number;
  };
  recommendations: string[];
}

export function ExecutiveBriefingCard() {
  const [briefing, setBriefing] = useState<BriefingData | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [regenerating, setRegenerating] = useState<boolean>(false);
  const [collapsed, setCollapsed] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadBriefing = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await fetchWithAuth("/api/ai/briefing/today");
      if (res.ok) {
        const json = await res.json();
        if (json.success && json.data) {
          setBriefing(json.data);
        }
      }
    } catch (e: any) {
      setError(e.message || "Failed to load briefing");
    } finally {
      setLoading(false);
    }
  };

  const handleRegenerate = async () => {
    try {
      setRegenerating(true);
      const res = await fetchWithAuth("/api/ai/briefing/generate", { method: "POST" });
      if (res.ok) {
        const json = await res.json();
        if (json.success && json.data) {
          setBriefing(json.data);
        }
      }
    } catch (e) {
      // Ignore transient errors
    } finally {
      setRegenerating(false);
    }
  };

  useEffect(() => {
    loadBriefing();
  }, []);

  if (loading && !briefing) {
    return (
      <div className="rounded-2xl border border-indigo-100 bg-gradient-to-r from-indigo-50/50 via-white to-purple-50/30 p-4 shadow-xs flex items-center justify-between animate-pulse">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-indigo-200/60" />
          <div className="space-y-1.5">
            <div className="w-48 h-3.5 bg-indigo-200/60 rounded-md" />
            <div className="w-64 h-2.5 bg-slate-200 rounded-md" />
          </div>
        </div>
      </div>
    );
  }

  if (error || !briefing) {
    return null; // Fail-soft: if briefing unavailable, do not disrupt dashboard
  }

  const att = briefing.attendance_summary;
  const leave = briefing.leave_summary;

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition-all relative overflow-hidden">
      <div className="flex items-center justify-between gap-4 mb-3">
        <div className="flex items-center gap-2.5">
          <span className="flex items-center justify-center w-8 h-8 rounded-lg bg-blue-50 text-blue-600 border border-blue-100 shadow-2xs">
            <Sparkles className="w-4 h-4" />
          </span>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-[10px] font-bold uppercase tracking-wider text-blue-700 bg-blue-50 border border-blue-200/80 px-2 py-0.5 rounded">
                AI Executive Briefing
              </span>
              <span className="text-xs text-slate-400 font-medium">{briefing.briefing_date}</span>
            </div>
            <h2 className="text-base sm:text-lg font-bold text-slate-900 tracking-tight mt-0.5">
              {briefing.headline}
            </h2>
          </div>
        </div>

        <div className="flex items-center gap-1.5">
          <Button
            variant="ghost"
            size="sm"
            onClick={handleRegenerate}
            disabled={regenerating}
            className="h-8 px-2.5 text-xs text-slate-600 hover:text-blue-600 hover:bg-slate-100 rounded-lg"
          >
            <RefreshCw className={`w-3.5 h-3.5 mr-1.5 ${regenerating ? "animate-spin text-blue-600" : ""}`} />
            Refresh
          </Button>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setCollapsed(!collapsed)}
            className="h-8 w-8 text-slate-400 hover:text-slate-600 rounded-lg"
          >
            {collapsed ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
          </Button>
        </div>
      </div>

      {!collapsed && (
        <div className="space-y-4 pt-1">
          <p className="text-xs sm:text-sm text-slate-700 leading-relaxed font-normal bg-slate-50/80 p-3.5 rounded-lg border border-slate-200/80">
            {briefing.ai_narrative}
          </p>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            <div className="p-3 rounded-lg bg-white border border-slate-200 shadow-2xs">
              <p className="text-[10px] font-semibold text-slate-500 uppercase tracking-wider">Attendance Rate</p>
              <p className="text-xl font-bold text-emerald-600 tabular-nums">{att?.attendance_rate_pct || 0}%</p>
              <p className="text-[10px] text-slate-400 mt-0.5">{att?.present || 0} / {att?.total_employees || 0} Present</p>
            </div>
            <div className="p-3 rounded-lg bg-white border border-slate-200 shadow-2xs">
              <p className="text-[10px] font-semibold text-slate-500 uppercase tracking-wider">Late Arrivals</p>
              <p className="text-xl font-bold text-amber-600 tabular-nums">{att?.late || 0}</p>
              <p className="text-[10px] text-slate-400 mt-0.5">Recorded today</p>
            </div>
            <div className="p-3 rounded-lg bg-white border border-slate-200 shadow-2xs">
              <p className="text-[10px] font-semibold text-slate-500 uppercase tracking-wider">Pending Leaves</p>
              <p className="text-xl font-bold text-blue-600 tabular-nums">{leave?.pending_approvals || 0}</p>
              <p className="text-[10px] text-slate-400 mt-0.5">Needs review</p>
            </div>
            <div className="p-3 rounded-lg bg-white border border-slate-200 shadow-2xs">
              <p className="text-[10px] font-semibold text-slate-500 uppercase tracking-wider">Resignations</p>
              <p className="text-xl font-bold text-purple-600 tabular-nums">{briefing.workforce_summary?.pending_resignations || 0}</p>
              <p className="text-[10px] text-slate-400 mt-0.5">In review</p>
            </div>
          </div>

          {briefing.recommendations && briefing.recommendations.length > 0 && (
            <div className="space-y-1.5 pt-1">
              <p className="text-xs font-bold uppercase tracking-wider text-slate-600">Action Recommendations</p>
              <div className="space-y-1">
                {briefing.recommendations.map((rec, i) => (
                  <div key={i} className="flex items-start gap-2 text-xs text-slate-700 bg-slate-50 px-3 py-2 rounded-lg border border-slate-200/80">
                    <CheckCircle2 className="w-3.5 h-3.5 text-blue-600 shrink-0 mt-0.5" />
                    <span>{rec}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
