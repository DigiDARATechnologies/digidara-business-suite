import { useState, useEffect } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Sparkles, Send, DollarSign, ShieldCheck, AlertCircle, ArrowRight } from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

interface PayslipExplainerModalProps {
  isOpen: boolean;
  onClose: () => void;
  employeeId?: number;
  month?: string;
}

export function PayslipAiExplainerModal({
  isOpen,
  onClose,
  employeeId,
  month = new Date().toISOString().slice(0, 7),
}: PayslipExplainerModalProps) {
  const [loading, setLoading] = useState<boolean>(false);
  const [asking, setAsking] = useState<boolean>(false);
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [question, setQuestion] = useState<string>("");

  const fetchExplanation = async (userQuestion?: string) => {
    try {
      if (userQuestion) {
        setAsking(true);
      } else {
        setLoading(true);
      }
      setError(null);

      const payload: any = { month };
      if (employeeId) payload.employee_id = employeeId;
      if (userQuestion) payload.question = userQuestion;

      const res = await fetchWithAuth("/api/ai/payroll/explain", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const json = await res.json();
      if (json.success && json.data) {
        setData(json.data);
      } else {
        setError(json.message || "Unable to generate payslip explanation.");
      }
    } catch (e: any) {
      setError(e.message || "Failed to reach AI explainer service.");
    } finally {
      setLoading(false);
      setAsking(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      fetchExplanation();
    } else {
      setData(null);
      setError(null);
      setQuestion("");
    }
  }, [isOpen, month, employeeId]);

  const handleAsk = (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim() || asking) return;
    fetchExplanation(question.trim());
    setQuestion("");
  };

  const fmt = (val: number | undefined) => {
    if (typeof val !== "number") return "₹0";
    return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(val);
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-2xl bg-white p-6 rounded-2xl border border-slate-200 shadow-xl max-h-[90vh] overflow-y-auto">
        <DialogHeader className="mb-4">
          <div className="flex items-center gap-2.5">
            <span className="p-2 rounded-xl bg-indigo-100 text-indigo-700">
              <Sparkles className="h-5 w-5" />
            </span>
            <div>
              <DialogTitle className="text-xl font-bold text-slate-900">
                AI Payslip Explainer
              </DialogTitle>
              <DialogDescription className="text-xs text-slate-500">
                Deterministic breakdown & plain-English narrative for {month}
              </DialogDescription>
            </div>
          </div>
        </DialogHeader>

        {loading ? (
          <div className="space-y-4 py-8 animate-pulse">
            <div className="h-20 bg-indigo-50/60 rounded-xl" />
            <div className="h-32 bg-slate-100 rounded-xl" />
            <div className="h-10 bg-slate-100 rounded-xl" />
          </div>
        ) : error ? (
          <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 flex items-center gap-3">
            <AlertCircle className="h-5 w-5 shrink-0 text-amber-600" />
            <p className="text-xs font-medium">{error}</p>
          </div>
        ) : data ? (
          <div className="space-y-5">
            {/* Summary figures */}
            <div className="grid grid-cols-3 gap-3 p-4 rounded-xl bg-slate-50 border border-slate-200/80">
              <div>
                <p className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Gross Pay</p>
                <p className="text-sm font-extrabold text-slate-900">{fmt(data.gross_salary)}</p>
              </div>
              <div>
                <p className="text-[10px] font-bold text-rose-500 uppercase tracking-wider">Deductions</p>
                <p className="text-sm font-extrabold text-rose-600">-{fmt(data.total_deductions)}</p>
              </div>
              <div>
                <p className="text-[10px] font-bold text-emerald-600 uppercase tracking-wider">Net Take-Home</p>
                <p className="text-base font-extrabold text-emerald-700">{fmt(data.net_salary)}</p>
              </div>
            </div>

            {/* AI Narrative */}
            <div className="p-4 rounded-xl bg-indigo-50/50 border border-indigo-100 space-y-2">
              <div className="flex items-center gap-1.5 text-xs font-bold text-indigo-800">
                <Sparkles className="h-3.5 w-3.5" />
                <span>Plain-Language Summary</span>
              </div>
              <p className="text-xs text-slate-700 leading-relaxed whitespace-pre-line">
                {data.ai_explanation}
              </p>
            </div>

            {/* Deductions Breakdown */}
            {data.deductions_breakdown && (
              <div className="space-y-2">
                <p className="text-xs font-bold text-slate-700">Deduction Details</p>
                <div className="grid grid-cols-3 gap-2 text-xs">
                  <div className="p-2.5 rounded-lg border border-slate-200 bg-white">
                    <span className="text-slate-400 block text-[10px]">Provident Fund (PF)</span>
                    <span className="font-bold text-slate-800">{fmt(data.deductions_breakdown.pf)}</span>
                  </div>
                  <div className="p-2.5 rounded-lg border border-slate-200 bg-white">
                    <span className="text-slate-400 block text-[10px]">TDS / Income Tax</span>
                    <span className="font-bold text-slate-800">{fmt(data.deductions_breakdown.tds)}</span>
                  </div>
                  <div className="p-2.5 rounded-lg border border-slate-200 bg-white">
                    <span className="text-slate-400 block text-[10px]">Other Deductions</span>
                    <span className="font-bold text-slate-800">{fmt(data.deductions_breakdown.other)}</span>
                  </div>
                </div>
              </div>
            )}

            {/* Q&A section */}
            <form onSubmit={handleAsk} className="flex gap-2 pt-2">
              <Input
                placeholder="Ask about this payslip (e.g., 'How was my TDS calculated?')..."
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                disabled={asking}
                className="text-xs"
              />
              <Button
                type="submit"
                disabled={asking || !question.trim()}
                className="bg-indigo-600 hover:bg-indigo-700 text-white shrink-0 px-4"
              >
                {asking ? "Thinking..." : <Send className="h-3.5 w-3.5" />}
              </Button>
            </form>
          </div>
        ) : null}

        <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-400">
          <span className="flex items-center gap-1">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
            Verified against database record
          </span>
          <Button variant="ghost" size="sm" onClick={onClose} className="text-xs">
            Close
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
