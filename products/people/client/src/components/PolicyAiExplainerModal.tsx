import { useState, useEffect } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Sparkles, Globe, CheckCircle2, HelpCircle, AlertCircle, FileText } from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

interface PolicyItem {
  id: number;
  title: string;
  content: string;
}

interface PolicyAiExplainerModalProps {
  isOpen: boolean;
  onClose: () => void;
  policy: PolicyItem | null;
}

const LANGUAGES = [
  { code: "en", label: "English" },
  { code: "hi", label: "Hindi (हिन्दी)" },
  { code: "ta", label: "Tamil (தமிழ்)" },
  { code: "te", label: "Telugu (తెలుగు)" },
];

export function PolicyAiExplainerModal({
  isOpen,
  onClose,
  policy,
}: PolicyAiExplainerModalProps) {
  const [lang, setLang] = useState<string>("en");
  const [loading, setLoading] = useState<boolean>(false);
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchSimplifiedPolicy = async (targetLang: string) => {
    if (!policy) return;
    try {
      setLoading(true);
      setError(null);

      const res = await fetchWithAuth("/api/ai/policies/simplify", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          policy_id: policy.id,
          policy_title: policy.title,
          policy_content: policy.content,
          language: targetLang,
        }),
      });

      const json = await res.json();
      if (json.success && json.data) {
        setData(json.data);
      } else {
        setError(json.message || "Failed to simplify policy.");
      }
    } catch (e: any) {
      setError(e.message || "Network error while simplifying policy.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen && policy) {
      fetchSimplifiedPolicy(lang);
    } else {
      setData(null);
      setError(null);
    }
  }, [isOpen, policy]);

  const handleLanguageChange = (newLang: string) => {
    setLang(newLang);
    fetchSimplifiedPolicy(newLang);
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-w-2xl bg-white p-6 rounded-2xl border border-slate-200 shadow-xl max-h-[88vh] overflow-y-auto">
        <DialogHeader className="mb-3">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-2.5">
              <span className="p-2 rounded-xl bg-purple-100 text-purple-700">
                <Sparkles className="h-5 w-5" />
              </span>
              <div>
                <DialogTitle className="text-xl font-bold text-slate-900">
                  AI Policy Simplifier
                </DialogTitle>
                <DialogDescription className="text-xs text-slate-500">
                  {policy?.title || "Policy Explainer"}
                </DialogDescription>
              </div>
            </div>

            {/* Language Selector */}
            <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-xl">
              <Globe className="h-3.5 w-3.5 text-slate-500 ml-1.5" />
              {LANGUAGES.map((l) => (
                <button
                  key={l.code}
                  type="button"
                  onClick={() => handleLanguageChange(l.code)}
                  className={`text-[11px] font-bold px-2 py-1 rounded-lg transition-all ${
                    lang === l.code
                      ? "bg-white text-purple-700 shadow-xs"
                      : "text-slate-500 hover:text-slate-800"
                  }`}
                >
                  {l.label.split(" ")[0]}
                </button>
              ))}
            </div>
          </div>
        </DialogHeader>

        {loading ? (
          <div className="space-y-4 py-8 animate-pulse">
            <div className="h-16 bg-purple-50/50 rounded-xl" />
            <div className="h-28 bg-slate-100 rounded-xl" />
            <div className="h-24 bg-slate-100 rounded-xl" />
          </div>
        ) : error ? (
          <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 flex items-center gap-3">
            <AlertCircle className="h-5 w-5 shrink-0 text-amber-600" />
            <p className="text-xs font-medium">{error}</p>
          </div>
        ) : data ? (
          <div className="space-y-5">
            {/* Plain-language Summary */}
            <div className="p-4 rounded-xl bg-gradient-to-r from-purple-50/60 to-indigo-50/40 border border-purple-100 space-y-1.5">
              <p className="text-[11px] font-bold text-purple-900 uppercase tracking-wider">
                Plain-Language Overview
              </p>
              <p className="text-xs text-slate-800 leading-relaxed">
                {data.plain_language_summary}
              </p>
            </div>

            {/* Key Takeaways */}
            {data.key_takeaways && data.key_takeaways.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                  Key Takeaways
                </p>
                <ul className="space-y-1.5 text-xs text-slate-700">
                  {data.key_takeaways.map((item: string, idx: number) => (
                    <li key={idx} className="flex items-start gap-2 bg-slate-50 p-2 rounded-lg border border-slate-100">
                      <span className="font-bold text-purple-600 shrink-0">•</span>
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* Employee Action Items */}
            {data.employee_action_items && data.employee_action_items.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                  <FileText className="h-3.5 w-3.5 text-blue-600" />
                  What You Need to Do
                </p>
                <ul className="space-y-1.5 text-xs text-slate-700">
                  {data.employee_action_items.map((action: string, idx: number) => (
                    <li key={idx} className="flex items-start gap-2 bg-blue-50/40 p-2 rounded-lg border border-blue-100">
                      <span className="font-bold text-blue-600 shrink-0">{idx + 1}.</span>
                      <span>{action}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {/* FAQs */}
            {data.frequently_asked_questions && data.frequently_asked_questions.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                  <HelpCircle className="h-3.5 w-3.5 text-amber-600" />
                  Frequently Asked Questions
                </p>
                <div className="space-y-2 text-xs">
                  {data.frequently_asked_questions.map((faq: any, idx: number) => (
                    <div key={idx} className="p-2.5 rounded-lg border border-slate-200 bg-white">
                      <p className="font-bold text-slate-900 mb-1">Q: {faq.question}</p>
                      <p className="text-slate-600">A: {faq.answer}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : null}

        <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-end">
          <Button variant="outline" size="sm" onClick={onClose} className="text-xs">
            Close
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
