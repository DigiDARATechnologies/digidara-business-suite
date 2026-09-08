import React, { useMemo, useRef, useState } from "react";
import { FiBarChart2, FiCheckCircle, FiChevronDown, FiDatabase, FiMessageCircle, FiTrendingUp } from "react-icons/fi";

const tabs = [
  { id: "overview", label: "Overview" },
  { id: "revenue", label: "Revenue" },
  { id: "expenses", label: "Expenses" },
  { id: "collections", label: "Collections" },
  { id: "health", label: "Business Health" },
  { id: "quality", label: "Data Quality" },
];

const directionLabel = (direction) => {
  if (direction === "improving") return "Improving";
  if (direction === "declining") return "Needs attention";
  if (direction === "stable") return "Stable";
  return "Comparison unavailable";
};

const healthMeaning = (sections) => {
  if (sections.profitability.netProfit >= 0 && sections.collectionAnalysis.outstandingAmount > 0) {
    return "The business is profitable, but collection performance requires attention.";
  }
  if (sections.profitability.netProfit < 0) return "Expenses are placing pressure on the current financial position.";
  return "Current profitability and collection indicators are within the verified operating position.";
};

export default function ReportAnalysisTabs({ report, activeTab, onTabChange, onAskAI, onCopySummary, onOpenFormal, onOpenInvoices }) {
  const [scoreOpen, setScoreOpen] = useState(false);
  const [limitationsOpen, setLimitationsOpen] = useState(false);
  const tabRefs = useRef({});
  const { sections } = report;
  const hasComparison = useMemo(() => [
    sections.revenueAnalysis.direction,
    sections.expenseAnalysis.direction,
    sections.profitability.direction,
  ].some((direction) => direction !== "insufficient_data"), [sections]);

  const activateByOffset = (currentId, offset) => {
    const index = tabs.findIndex((tab) => tab.id === currentId);
    const next = tabs[(index + offset + tabs.length) % tabs.length];
    onTabChange(next.id);
    tabRefs.current[next.id]?.focus();
  };

  const tabContent = {
    overview: (
      <div className="grid gap-4 lg:grid-cols-[0.8fr_1.2fr]">
        <section className="rounded-2xl bg-violet-50 p-4">
          <p className="text-xs font-black uppercase tracking-wide text-violet-700">Business Health</p>
          <div className="mt-3 flex items-end gap-2">
            <span className="num-tabular text-3xl font-black text-[#3F1D73]">{sections.businessHealth.score}</span>
            <span className="pb-1 text-sm font-bold text-violet-600">/ 100</span>
          </div>
          <p className="mt-1 font-black text-[#172033]">{sections.businessHealth.status}</p>
          <p className="mt-2 text-sm leading-5 text-slate-600">{healthMeaning(sections)}</p>
          <button type="button" onClick={() => onTabChange("health")} className="mt-3 text-xs font-black text-violet-700">View score breakdown</button>
        </section>
        <section>
          <p className="text-xs font-black uppercase tracking-wide text-slate-500">Ask the report</p>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            <button type="button" onClick={() => onAskAI(`Explain the finance report for ${report.period.label} using verified ERP data.`)} className="rounded-xl border border-slate-200 p-3 text-left text-sm font-bold text-slate-700 hover:border-violet-200 hover:bg-violet-50"><FiMessageCircle className="mb-2 text-violet-700" />Explain this period</button>
            <button type="button" onClick={() => onAskAI(`Why does collection performance require attention for ${report.period.label}? Use verified invoice data only.`)} className="rounded-xl border border-slate-200 p-3 text-left text-sm font-bold text-slate-700 hover:border-violet-200 hover:bg-violet-50"><FiTrendingUp className="mb-2 text-violet-700" />Why are collections low?</button>
            <button type="button" onClick={() => onAskAI(`What should management do next for ${report.period.label}? Use the highest-priority verified recommendation.`)} className="rounded-xl border border-slate-200 p-3 text-left text-sm font-bold text-slate-700 hover:border-violet-200 hover:bg-violet-50"><FiCheckCircle className="mb-2 text-violet-700" />What should management do?</button>
            <button type="button" onClick={onCopySummary} className="rounded-xl border border-slate-200 p-3 text-left text-sm font-bold text-slate-700 hover:border-violet-200 hover:bg-violet-50"><FiBarChart2 className="mb-2 text-violet-700" />Summarize for management</button>
            <button type="button" disabled={!hasComparison} onClick={() => onAskAI(`Compare the available verified finance periods related to ${report.period.label}.`)} className="rounded-xl border border-slate-200 p-3 text-left text-sm font-bold text-slate-700 hover:border-violet-200 hover:bg-violet-50 disabled:cursor-not-allowed disabled:opacity-45">Compare available periods</button>
            <button type="button" onClick={onOpenFormal} className="rounded-xl border border-slate-200 p-3 text-left text-sm font-bold text-slate-700 hover:border-violet-200 hover:bg-violet-50">Generate formal report</button>
          </div>
        </section>
      </div>
    ),
    revenue: (
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="sm:col-span-2"><p className="text-sm leading-6 text-slate-700">{sections.revenueAnalysis.summary}</p><p className="mt-3 text-xs leading-5 text-slate-500">Revenue uses paid invoices grouped by invoice issue date because payment-received dates are not stored.</p></div>
        <div className="rounded-xl bg-blue-50 p-3"><p className="text-xs font-bold text-blue-700">Verified movement</p><p className="mt-1 font-black text-blue-950">{directionLabel(sections.revenueAnalysis.direction)}</p><p className="mt-2 text-xs text-blue-800">{sections.revenueAnalysis.paidInvoiceCount} paid invoice{sections.revenueAnalysis.paidInvoiceCount === 1 ? "" : "s"}</p></div>
      </div>
    ),
    expenses: (
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="sm:col-span-2"><p className="text-sm leading-6 text-slate-700">{sections.expenseAnalysis.summary}</p><p className="mt-3 text-xs leading-5 text-slate-500">Review expense categories in the standard reports before reducing costs that may support essential operations.</p></div>
        <div className="rounded-xl bg-rose-50 p-3"><p className="text-xs font-bold text-rose-700">Cost pressure</p><p className="mt-1 font-black text-rose-950">{directionLabel(sections.expenseAnalysis.direction)}</p><p className="mt-2 text-xs text-rose-800">Expense ratio: {sections.expenseAnalysis.expenseToRevenueRatio}%</p></div>
      </div>
    ),
    collections: (
      <div>
        <p className="text-sm leading-6 text-slate-700">{sections.collectionAnalysis.summary}</p>
        <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
          {[['Paid', sections.collectionAnalysis.paidInvoiceCount], ['Unpaid', sections.collectionAnalysis.unpaidInvoiceCount], ['Pending', sections.collectionAnalysis.pendingInvoiceCount], ['Overdue', sections.collectionAnalysis.overdueInvoiceCount]].map(([label, value]) => <div key={label} className="rounded-xl bg-slate-50 p-3"><p className="text-xs font-bold text-slate-500">{label}</p><p className="mt-1 text-lg font-black text-slate-950">{value}</p></div>)}
        </div>
        <div className="mt-4 flex flex-wrap gap-3"><button type="button" onClick={() => onAskAI(`Explain the verified collection position for ${report.period.label} and the safest follow-up action.`)} className="text-xs font-black text-violet-700">Ask AI for follow-up guidance</button><button type="button" onClick={onOpenInvoices} className="text-xs font-black text-slate-700">Open invoice report</button></div>
      </div>
    ),
    health: (
      <div>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"><div><p className="text-3xl font-black text-[#3F1D73]">{sections.businessHealth.score}<span className="text-sm text-violet-600"> / 100</span></p><p className="mt-1 font-black text-slate-950">{sections.businessHealth.status}</p></div><p className="max-w-xl text-sm leading-6 text-slate-600">{healthMeaning(sections)}</p></div>
        <div className="mt-4 grid gap-2 sm:grid-cols-2"><p className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-900"><strong className="block text-xs uppercase tracking-wide text-emerald-700">Main strength</strong>{sections.profitability.netProfit >= 0 ? "Positive profitability" : "Verified expense visibility"}</p><p className="rounded-xl bg-amber-50 p-3 text-sm text-amber-900"><strong className="block text-xs uppercase tracking-wide text-amber-700">Main concern</strong>{sections.collectionAnalysis.outstandingAmount > 0 ? "Outstanding invoices remain unresolved" : sections.profitability.netProfit < 0 ? "Expenses exceed collected revenue" : "Maintain current controls"}</p></div>
        <div className="mt-4 flex flex-wrap gap-3"><button type="button" onClick={() => setScoreOpen((current) => !current)} className="inline-flex items-center gap-1 text-xs font-black text-violet-700" aria-expanded={scoreOpen} aria-controls="health-score-components">View score breakdown <FiChevronDown className={scoreOpen ? "rotate-180" : ""} /></button><button type="button" onClick={() => onAskAI(`Explain the verified Business Health Score for ${report.period.label}, including its main strength and concern. Do not recalculate it.`)} className="text-xs font-black text-slate-700">Ask AI to explain this score</button></div>
        {scoreOpen && <div id="health-score-components" className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-5">{Object.entries(sections.businessHealth.components).map(([key, component]) => <div key={key} className="rounded-xl bg-slate-50 p-3"><p className="break-words text-[11px] font-bold capitalize text-slate-500">{key.replace(/([A-Z])/g, " $1")}</p><p className="mt-1 text-sm font-black text-slate-900">{component.points} pts</p><p className="mt-1 text-[11px] text-slate-500">Weight {component.weight}%</p></div>)}</div>}
      </div>
    ),
    quality: (
      <div className="rounded-xl bg-blue-50 p-4">
        <div className="flex gap-3"><FiDatabase className="mt-0.5 shrink-0 text-blue-700" /><div><p className="font-black text-blue-950">Current totals are verified.</p><p className="mt-1 text-sm leading-5 text-blue-900">Historical trend analysis is limited because payment-received dates and invoice-status history are not stored.</p></div></div>
        <button type="button" onClick={() => setLimitationsOpen((current) => !current)} className="mt-3 inline-flex items-center gap-1 text-xs font-black text-blue-800" aria-expanded={limitationsOpen} aria-controls="report-limitations">View all limitations <FiChevronDown className={limitationsOpen ? "rotate-180" : ""} /></button>
        {limitationsOpen && <ul id="report-limitations" className="mt-3 space-y-2 border-t border-blue-100 pt-3">{report.dataLimitations.map((item) => <li key={item} className="text-xs leading-5 text-blue-900">• {item}</li>)}</ul>}
      </div>
    ),
  };

  return (
    <section className="rounded-[18px] border border-slate-200 bg-white shadow-sm" aria-labelledby="analysis-title">
      <h3 id="analysis-title" className="sr-only">Report analysis</h3>
      <div className="overflow-x-auto border-b border-slate-200 px-2 sm:px-4">
        <div role="tablist" aria-label="Financial report analysis" className="flex min-w-max gap-1">
          {tabs.map((tab) => (
            <button key={tab.id} ref={(node) => { tabRefs.current[tab.id] = node; }} type="button" role="tab" id={`tab-${tab.id}`} aria-selected={activeTab === tab.id} aria-controls={`panel-${tab.id}`} tabIndex={activeTab === tab.id ? 0 : -1} onClick={() => onTabChange(tab.id)} onKeyDown={(event) => { if (["ArrowRight", "ArrowLeft", "Home", "End"].includes(event.key)) event.preventDefault(); if (event.key === "ArrowRight") activateByOffset(tab.id, 1); if (event.key === "ArrowLeft") activateByOffset(tab.id, -1); if (event.key === "Home") { onTabChange(tabs[0].id); tabRefs.current[tabs[0].id]?.focus(); } if (event.key === "End") { const last = tabs[tabs.length - 1]; onTabChange(last.id); tabRefs.current[last.id]?.focus(); } }} className={`border-b-2 px-3 py-3 text-xs font-black transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-violet-700 ${activeTab === tab.id ? "border-violet-700 text-violet-800" : "border-transparent text-slate-500 hover:text-slate-800"}`}>{tab.label}</button>
          ))}
        </div>
      </div>
      <div role="tabpanel" id={`panel-${activeTab}`} aria-labelledby={`tab-${activeTab}`} tabIndex="0" className="p-4 outline-none sm:p-5">{tabContent[activeTab]}</div>
    </section>
  );
}
