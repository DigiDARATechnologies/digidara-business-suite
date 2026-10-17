import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { FiAlertTriangle, FiArrowRight, FiClock, FiDollarSign, FiFileText, FiRefreshCw, FiTarget, FiTrendingDown, FiTrendingUp } from "react-icons/fi";
import { getDashboardAiInsights } from "../services/aiInsightsService";
import AICommandHeader from "./AICommandHeader";

const inr = (value) => `Rs. ${Number(value || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

const timeLabel = (value) => {
  const date = new Date(value);
  return value && !Number.isNaN(date.getTime()) ? date.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }) : "Not updated";
};

const actionTitle = (id, fallback) => {
  if (/outstanding|collection|invoice|overdue/.test(id)) return "Follow up outstanding invoices";
  if (/expense|profitability/.test(id)) return "Review recorded expenses";
  if (/revenue|profit-decline/.test(id)) return "Review financial performance";
  if (id === "add-finance-records") return "Add current finance records";
  return fallback;
};

const buildNextAction = (insights, metricsOverride) => {
  const item = insights.attentionItems?.[0] || insights.recommendedActions?.[0];
  const metrics = metricsOverride || insights.metrics || {};
  if (!item) return { id: "no-action", priority: "low", title: "No immediate collection action is required", verifiedExposure: "No immediate exposure identified.", workflow: "Continue updating finance records as activity occurs.", actionLabel: "Open reports", route: "/reports" };
  const id = item.id || "";
  const collections = /outstanding|collection|invoice|overdue/.test(id);
  const profitability = /expense|profitability/.test(id);
  let verifiedExposure = "No separate financial exposure is available.";
  if (collections) verifiedExposure = inr(metrics.outstandingAmount);
  else if (profitability) verifiedExposure = metrics.netProfit < 0 ? `${inr(Math.abs(metrics.netProfit))} current loss` : `${inr(metrics.totalExpenses)} recorded expenses`;
  return { id, priority: item.severity || item.priority || "low", title: actionTitle(id, item.title), verifiedExposure, workflow: item.suggestedAction, actionLabel: item.actionLabel, route: item.route };
};

const crispAction = (value) => {
  const text = String(value || "").trim();
  if (!text) return "Review the highlighted finance item now.";
  const firstSentence = text.split(/(?<=[.!?])\s+/)[0];
  return firstSentence.length > 115 ? `${firstSentence.slice(0, 112).trim()}...` : firstSentence;
};

const metricCards = (metrics) => [
  { id: "collected", label: "Collected", value: inr(metrics.collectedRevenue), note: "Paid invoices", meta: "Revenue in", icon: FiDollarSign, iconTone: "bg-emerald-600 text-white shadow-emerald-200", card: "border-emerald-200 bg-[linear-gradient(135deg,#ECFDF5_0%,#FFFFFF_58%,#D1FAE5_100%)]", accent: "bg-emerald-500" },
  { id: "outstanding", label: "Outstanding", value: inr(metrics.outstandingAmount), note: "To collect", meta: "Receivable", icon: FiFileText, iconTone: "bg-amber-500 text-white shadow-amber-200", card: "border-amber-200 bg-[linear-gradient(135deg,#FFFBEB_0%,#FFFFFF_58%,#FEF3C7_100%)]", accent: "bg-amber-500" },
  { id: "expenses", label: "Expenses", value: inr(metrics.totalExpenses), note: "Recorded costs", meta: "Cost out", icon: FiTrendingDown, iconTone: "bg-rose-600 text-white shadow-rose-200", card: "border-rose-200 bg-[linear-gradient(135deg,#FFF1F2_0%,#FFFFFF_58%,#FFE4E6_100%)]", accent: "bg-rose-500" },
  { id: "net", label: metrics.netProfit >= 0 ? "Net profit" : "Net loss", value: inr(metrics.netProfit), note: "Collected minus costs", meta: "Net result", icon: metrics.netProfit >= 0 ? FiTrendingUp : FiTrendingDown, iconTone: metrics.netProfit >= 0 ? "bg-teal-600 text-white shadow-teal-200" : "bg-rose-600 text-white shadow-rose-200", card: metrics.netProfit >= 0 ? "border-teal-200 bg-[linear-gradient(135deg,#F0FDFA_0%,#FFFFFF_58%,#CCFBF1_100%)]" : "border-rose-200 bg-[linear-gradient(135deg,#FFF1F2_0%,#FFFFFF_58%,#FFE4E6_100%)]", accent: metrics.netProfit >= 0 ? "bg-teal-500" : "bg-rose-500" },
];

const detailDate = (value) => {
  const date = new Date(value);
  return value && !Number.isNaN(date.getTime()) ? date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "Not set";
};

function MetricDetailRows({ rows, emptyText }) {
  if (!rows?.length) return <p className="rounded-xl bg-white/75 px-3 py-2 text-xs font-semibold text-slate-500">{emptyText}</p>;
  return (
    <div className="mt-3 max-h-56 space-y-2 overflow-y-auto pr-1">
      {rows.map((row) => (
        <div key={row.id} className="rounded-xl border border-white/80 bg-white/85 p-3">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="truncate text-xs font-black text-slate-950">{row.title}</p>
              <p className="mt-1 text-[11px] font-semibold text-slate-500">{row.subtitle}</p>
            </div>
            <p className={`num-tabular shrink-0 text-xs font-black ${row.tone || "text-slate-950"}`}>{row.amount}</p>
          </div>
        </div>
      ))}
    </div>
  );
}

function InsightsSkeleton() {
  return <div className="space-y-4" aria-label="Loading AI finance insights"><span className="sr-only">Loading AI finance insights</span><div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">{[0, 1, 2, 3].map((item) => <div key={item} className="skeleton h-24 rounded-[16px]" />)}</div><div className="grid gap-4 lg:grid-cols-5"><div className="skeleton h-56 rounded-[20px] lg:col-span-3" /><div className="skeleton h-56 rounded-[20px] lg:col-span-2" /></div></div>;
}

export default function AIInsightsPanel({ onInsightsLoaded, onExport, exportDisabled, detailRecords, metricsOverride }) {
  const [insights, setInsights] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [openMetric, setOpenMetric] = useState("");

  const loadInsights = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true); else setLoading(true);
    setError("");
    try {
      const response = await getDashboardAiInsights();
      setInsights(response);
      onInsightsLoaded?.(response);
    } catch (requestError) {
      setError(requestError.response?.data?.message || "AI Insights could not be refreshed.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [onInsightsLoaded]);

  useEffect(() => { loadInsights(); }, [loadInsights]);
  const displayMetrics = useMemo(() => metricsOverride || insights?.metrics || {}, [insights?.metrics, metricsOverride]);
  const action = useMemo(() => insights ? buildNextAction(insights, displayMetrics) : null, [displayMetrics, insights]);

  return (
    <div className="space-y-4">
      <AICommandHeader headline={insights?.brief?.headline || insights?.health?.plainLanguageStatus} onExport={onExport} exportDisabled={exportDisabled} />
      {loading && !insights && <InsightsSkeleton />}
      {error && !insights && <section className="rounded-[20px] border border-rose-200 bg-rose-50 p-5 shadow-sm"><div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-center"><div className="flex items-start gap-3"><FiAlertTriangle className="mt-0.5 text-rose-700" /><div><h2 className="font-black text-slate-950">AI Insights could not be refreshed.</h2><p className="mt-1 text-sm text-slate-600">{error}</p></div></div><button type="button" onClick={() => loadInsights()} className="inline-flex items-center gap-2 rounded-xl bg-violet-700 px-4 py-2.5 text-sm font-bold text-white"><FiRefreshCw /> Retry</button></div></section>}

      {insights && <>
        {error && <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800"><span>Refresh failed. The last verified result remains visible.</span><div className="flex gap-2"><button type="button" onClick={() => loadInsights(true)} className="font-black underline">Retry</button><button type="button" onClick={() => setError("")} className="font-black underline">Use last result</button></div></div>}

        <section className="dashboard-verified-section" aria-labelledby="verified-metrics-title">
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div><p className="dashboard-verified-eyebrow text-xs font-semibold text-[#5B3FE6]">AI insight - verified signals</p><h2 id="verified-metrics-title" className="dashboard-verified-title mt-0.5 text-lg font-bold text-[#171725]">Current financial state</h2></div>
            <p className="dashboard-verified-note inline-flex items-center gap-1.5 text-[11px] font-bold text-slate-500"><span className="h-1.5 w-1.5 rounded-full bg-emerald-500" /> Calculated from verified records</p>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            {metricCards(displayMetrics).map(({ id, label, value, note, meta, icon: Icon, iconTone, card, accent }) => {
              const isOpen = openMetric === id;
              return (
                <button key={id} type="button" onClick={() => setOpenMetric(isOpen ? "" : id)} className={`dashboard-kpi-card group relative min-h-[148px] overflow-hidden rounded-2xl border p-4 text-left shadow-[0_12px_30px_rgba(15,23,42,0.08)] transition hover:-translate-y-1 hover:shadow-[0_18px_38px_rgba(15,23,42,0.14)] ${card}`} aria-expanded={isOpen}>
                  <span className={`absolute inset-x-0 top-0 h-1 ${accent}`} aria-hidden="true" />
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <span className="dashboard-kpi-meta inline-flex rounded-full bg-white/80 px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-slate-500 shadow-sm">{meta}</span>
                      <p className="dashboard-kpi-title mt-3 text-sm font-black text-slate-600">{label}</p>
                      <p className="dashboard-kpi-value num-tabular mt-1 break-words text-[28px] font-black leading-tight text-slate-950">{value}</p>
                    </div>
                    <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-2xl shadow-lg ${iconTone}`}><Icon size={20} aria-hidden="true" /></span>
                  </div>
                  <div className="mt-4 flex items-center justify-between gap-3">
                    <p className="dashboard-kpi-note min-w-0 truncate text-xs font-bold text-slate-500">{note}</p>
                    <span className="dashboard-kpi-link shrink-0 text-[10px] font-black uppercase text-violet-700">{isOpen ? "Hide details" : "View details"}</span>
                  </div>
                  {isOpen && (
                    <div className="mt-4 border-t border-white/80 pt-3">
                      <p className="text-[11px] font-black uppercase tracking-wide text-slate-500">{detailRecords?.[id]?.title || `${label} details`}</p>
                      <MetricDetailRows rows={detailRecords?.[id]?.rows || []} emptyText={detailRecords?.[id]?.empty || "No matching records found."} />
                    </div>
                  )}
                </button>
              );
            })}
          </div>
        </section>

        <div className="grid items-stretch gap-4">

          <article className="dashboard-decision-engine flex h-full min-h-[230px] flex-col overflow-hidden rounded-[18px] border border-slate-200 bg-white shadow-[0_14px_34px_-26px_rgba(15,23,42,0.45)]">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-4 py-3 sm:px-5">
              <div className="flex items-center gap-2 text-violet-700"><FiTarget /><div><p className="dashboard-decision-eyebrow text-[10px] font-black uppercase tracking-[0.12em] text-violet-600">AI decision engine</p><h2 className="dashboard-decision-title text-sm font-black text-slate-950">Next best action</h2></div></div>
              <span className="rounded-full bg-rose-50 px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-rose-700">{action.priority} priority</span>
            </div>
            <div className="grid flex-1 content-start gap-5 p-4 sm:p-5 lg:grid-cols-[minmax(0,1fr)_240px]">
              <div className="min-w-0">
                <p className="dashboard-decision-label text-xs font-black uppercase tracking-wide text-slate-500">Recommended action</p>
                <h3 className="dashboard-decision-action mt-2 text-2xl font-black leading-8 text-slate-950">{action.title}</h3>
                <div className="mt-4 rounded-xl border border-violet-100 bg-violet-50 p-4">
                  <p className="dashboard-decision-copy text-base font-black leading-6 text-[#3F1D73]">{crispAction(action.workflow)}</p>
                </div>
              </div>
              <div className="rounded-xl border border-violet-100 bg-violet-50 p-3 lg:text-right">
                <p className="dashboard-decision-exposure-label text-xs font-black uppercase tracking-wide text-violet-700">Verified exposure</p>
                <p className="dashboard-decision-exposure-value num-tabular mt-1 break-words text-lg font-black text-slate-950">{action.verifiedExposure}</p>
              </div>
            </div>
            <div className="mt-auto flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 sm:px-5">
              <Link to={action.route} className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-[#674BD8] px-4 text-sm font-black text-white hover:bg-[#5A3FC8]">{action.actionLabel}<FiArrowRight /></Link>
              <p className="dashboard-decision-updated flex items-center gap-1 text-xs text-slate-500"><FiClock /> Updated {timeLabel(insights.generatedAt)}</p>
            </div>
          </article>
        </div>
      </>}
    </div>
  );
}
