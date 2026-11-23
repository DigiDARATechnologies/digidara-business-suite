import { useState, useEffect } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  TrendingDown,
  ShieldAlert,
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  RefreshCw,
  Sparkles,
  UserCheck,
  ChevronRight,
  Info
} from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";

interface RetentionRiskCardProps {
  className?: string;
}

export function RetentionRiskCard({ className = "" }: RetentionRiskCardProps) {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const [selectedEmployee, setSelectedEmployee] = useState<any | null>(null);

  const fetchInsights = async () => {
    setLoading(true);
    try {
      const res = await fetchWithAuth("/api/ai/attrition/insights");
      if (res.ok) {
        const json = await res.json();
        if (json.success && json.data) {
          setData(json.data);
          if (json.data.flagged_employees?.length > 0 && !selectedEmployee) {
            setSelectedEmployee(json.data.flagged_employees[0]);
          }
        }
      }
    } catch (e) {
      console.error("Failed to load retention insights", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchInsights();
  }, []);

  const dist = data?.risk_distribution || { HIGH: 0, MEDIUM: 0, LOW: 0, INSUFFICIENT_DATA: 0 };
  const total = data?.total_evaluated || 0;
  const flagged = data?.flagged_employees || [];

  return (
    <Card className={`bg-white border-slate-200/90 shadow-xs rounded-2xl overflow-hidden ${className}`}>
      <CardHeader className="p-5 sm:p-6 border-b border-slate-200/80 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="shrink-0 p-2.5 bg-rose-50 text-rose-600 rounded-xl border border-rose-100">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <CardTitle className="text-lg font-bold text-slate-900 font-display tracking-tight">
                AI Retention & Flight Risk Insights
              </CardTitle>
              <Badge className="bg-purple-50 text-purple-700 border-purple-200 text-[10px] font-bold">
                Predictive AI
              </Badge>
            </div>
            <p className="text-slate-500 text-xs font-medium mt-0.5">
              Identifies early disengagement and burnout signals from verified attendance and leave shifts
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={fetchInsights}
            disabled={loading}
            className="rounded-lg border-slate-200 text-slate-700 hover:bg-slate-50 text-xs font-semibold h-8.5 px-3 flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </CardHeader>

      <CardContent className="p-5 sm:p-6 space-y-6">
        {/* Risk Distribution Summary */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          <div className="p-4 rounded-xl border border-rose-100 bg-rose-50/50">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold text-rose-700 uppercase tracking-wider">High Risk</span>
              <AlertTriangle className="w-4 h-4 text-rose-600" />
            </div>
            <p className="text-2xl font-black text-rose-900 mt-2 font-display tabular-nums">
              {dist.HIGH || 0}
            </p>
            <p className="text-[10px] text-rose-600 font-medium mt-0.5">Priority check-in advised</p>
          </div>

          <div className="p-4 rounded-xl border border-amber-100 bg-amber-50/50">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold text-amber-700 uppercase tracking-wider">Medium Risk</span>
              <TrendingDown className="w-4 h-4 text-amber-600" />
            </div>
            <p className="text-2xl font-black text-amber-900 mt-2 font-display tabular-nums">
              {dist.MEDIUM || 0}
            </p>
            <p className="text-[10px] text-amber-600 font-medium mt-0.5">Emerging pattern shifts</p>
          </div>

          <div className="p-4 rounded-xl border border-emerald-100 bg-emerald-50/50">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold text-emerald-700 uppercase tracking-wider">Low Risk</span>
              <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            </div>
            <p className="text-2xl font-black text-emerald-900 mt-2 font-display tabular-nums">
              {dist.LOW || 0}
            </p>
            <p className="text-[10px] text-emerald-600 font-medium mt-0.5">Stable engagement</p>
          </div>

          <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/60">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold text-slate-600 uppercase tracking-wider">Assessed</span>
              <UserCheck className="w-4 h-4 text-slate-500" />
            </div>
            <p className="text-2xl font-black text-slate-900 mt-2 font-display tabular-nums">
              {total}
            </p>
            <p className="text-[10px] text-slate-500 font-medium mt-0.5">{dist.INSUFFICIENT_DATA || 0} pending data</p>
          </div>
        </div>

        {/* Flagged Employees & Detailed Signal Panel */}
        {flagged.length > 0 && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 pt-1">
            {/* Employee List */}
            <div className="lg:col-span-5 space-y-2 border-slate-100 lg:border-r lg:pr-4">
              <p className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
                Recent Monitored Profiles
              </p>
              <div className="space-y-1.5 max-h-[260px] overflow-y-auto pr-1">
                {flagged.map((emp: any) => {
                  const isSelected = selectedEmployee?.employee_id === emp.employee_id;
                  const isHigh = emp.risk_level === "HIGH";
                  const isMed = emp.risk_level === "MEDIUM";
                  return (
                    <div
                      key={emp.employee_id}
                      onClick={() => setSelectedEmployee(emp)}
                      className={`p-3 rounded-xl border cursor-pointer transition-all flex items-center justify-between ${
                        isSelected
                          ? "bg-slate-900 text-white border-slate-900 shadow-sm"
                          : "bg-slate-50/70 hover:bg-slate-100/80 border-slate-200/80 text-slate-800"
                      }`}
                    >
                      <div className="min-w-0 pr-2">
                        <div className="flex items-center gap-2">
                          <p className={`text-xs font-bold truncate ${isSelected ? "text-white" : "text-slate-900"}`}>
                            {emp.name}
                          </p>
                          <Badge
                            className={`text-[9px] px-1.5 py-0 font-bold ${
                              isHigh
                                ? "bg-rose-500 text-white"
                                : isMed
                                ? "bg-amber-500 text-white"
                                : "bg-emerald-500 text-white"
                            }`}
                          >
                            {emp.risk_level}
                          </Badge>
                        </div>
                        <p className={`text-[11px] truncate ${isSelected ? "text-slate-300" : "text-slate-500"}`}>
                          {emp.designation} • {emp.department}
                        </p>
                      </div>
                      <ChevronRight className={`w-4 h-4 shrink-0 ${isSelected ? "text-white" : "text-slate-400"}`} />
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Selected Employee Signal & Recommended Action */}
            <div className="lg:col-span-7">
              {selectedEmployee ? (
                <div className="p-4 rounded-xl border border-slate-200 bg-slate-50/40 space-y-3.5">
                  <div className="flex items-center justify-between border-b border-slate-200/80 pb-2.5">
                    <div>
                      <h4 className="text-sm font-bold text-slate-900">{selectedEmployee.name}</h4>
                      <p className="text-xs text-slate-500">
                        {selectedEmployee.designation} • {selectedEmployee.department}
                      </p>
                    </div>
                    <Badge
                      className={`text-xs px-2.5 py-0.5 font-bold ${
                        selectedEmployee.risk_level === "HIGH"
                          ? "bg-rose-100 text-rose-800 border-rose-300"
                          : selectedEmployee.risk_level === "MEDIUM"
                          ? "bg-amber-100 text-amber-800 border-amber-300"
                          : "bg-emerald-100 text-emerald-800 border-emerald-300"
                      }`}
                    >
                      {selectedEmployee.risk_level} FLIGHT RISK
                    </Badge>
                  </div>

                  {/* Signals */}
                  <div>
                    <p className="text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1.5 flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5 text-purple-600" />
                      Observed Signals
                    </p>
                    <ul className="space-y-1">
                      {selectedEmployee.signals?.map((sig: string, idx: number) => (
                        <li key={idx} className="text-xs text-slate-700 flex items-start gap-1.5">
                          <span className="text-slate-400 font-bold">•</span>
                          <span>{sig}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* Recommendations */}
                  <div>
                    <p className="text-[11px] font-bold text-slate-600 uppercase tracking-wider mb-1.5 flex items-center gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                      Suggested Actionable Steps
                    </p>
                    <ul className="space-y-1">
                      {selectedEmployee.actions?.map((act: string, idx: number) => (
                        <li key={idx} className="text-xs text-slate-700 flex items-start gap-1.5">
                          <span className="text-emerald-500 font-bold">✓</span>
                          <span>{act}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              ) : (
                <div className="h-full flex items-center justify-center p-6 text-center text-xs text-slate-400">
                  Select an employee to inspect signal breakdown
                </div>
              )}
            </div>
          </div>
        )}

        {/* Disclaimer / Governance Notice */}
        <div className="p-3 bg-slate-50 border border-slate-200/80 rounded-xl flex items-start gap-2.5 text-[11px] text-slate-600">
          <Info className="w-4 h-4 text-slate-500 shrink-0 mt-0.5" />
          <p>
            <strong>Retention Intelligence Governance:</strong> Indicators are computed from factual attendance and leave patterns to support proactive HR engagement. They are strictly non-punitive and must never be used for adverse employment decisions.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
