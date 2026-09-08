import React, { useState } from "react";
import { FiAlertTriangle, FiArrowRight, FiCheckCircle, FiChevronDown, FiMessageCircle } from "react-icons/fi";

const inr = (value) => `Rs. ${Number(value || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export default function ManagementDecisionPanel({ report, onAskAI, onOpenInvoices }) {
  const [allOpen, setAllOpen] = useState(false);
  const { sections } = report;
  const risk = sections.risks[0];
  const opportunity = sections.opportunities[0];
  const recommendation = sections.recommendations[0];
  const exposure = risk?.amount ?? sections.collectionAnalysis.outstandingAmount;
  const affected = risk?.affectedInvoiceCount;

  return (
    <section className="rounded-[18px] border border-slate-200 bg-white p-4 shadow-sm sm:p-5" aria-labelledby="management-decision-title">
      <p className="text-xs font-black uppercase tracking-[0.12em] text-slate-500">Management Decision</p>
      <h3 id="management-decision-title" className="mt-2 flex items-start gap-2 text-lg font-black leading-6 text-[#172033]">
        <FiAlertTriangle className="mt-0.5 shrink-0 text-amber-600" aria-hidden="true" />
        {risk?.title || "No threshold-based financial risk was identified."}
      </h3>
      <p className="mt-2 text-sm leading-5 text-slate-600">
        {affected ? `${affected} invoice${affected === 1 ? " remains" : "s remain"} unresolved for this period.` : recommendation?.explanation}
      </p>

      {exposure > 0 && (
        <div className="mt-4 rounded-xl bg-amber-50 px-3 py-2.5">
          <p className="text-[11px] font-black uppercase tracking-wide text-amber-700">Verified exposure</p>
          <p className="num-tabular mt-1 text-xl font-black text-amber-900">{inr(exposure)}</p>
        </div>
      )}

      <div className="mt-4 border-l-2 border-violet-500 pl-3">
        <p className="text-[11px] font-black uppercase tracking-wide text-violet-700">Recommended action</p>
        <p className="mt-1 text-sm font-bold leading-5 text-[#3F1D73]">{recommendation?.suggestedAction}</p>
      </div>
      <div className="mt-4 flex gap-2 rounded-xl bg-emerald-50 px-3 py-2.5 text-sm text-emerald-900">
        <FiCheckCircle className="mt-0.5 shrink-0 text-emerald-600" aria-hidden="true" />
        <span><strong>Positive signal:</strong> {opportunity?.title || "Continue strengthening finance visibility."}</span>
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        <button type="button" onClick={onOpenInvoices} className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-violet-700 px-3 text-xs font-black text-white hover:bg-violet-800">
          Review unpaid invoices <FiArrowRight aria-hidden="true" />
        </button>
        <button type="button" onClick={onAskAI} className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-xs font-black text-slate-700 hover:bg-slate-50">
          <FiMessageCircle aria-hidden="true" /> Ask AI to explain
        </button>
      </div>

      {(sections.risks.length > 1 || sections.opportunities.length > 1 || sections.recommendations.length > 1) && (
        <div className="mt-4 border-t border-slate-100 pt-3">
          <button type="button" onClick={() => setAllOpen((current) => !current)} className="inline-flex items-center gap-1 text-xs font-black text-slate-600" aria-expanded={allOpen} aria-controls="all-management-findings">
            View all findings <FiChevronDown className={allOpen ? "rotate-180" : ""} aria-hidden="true" />
          </button>
          {allOpen && (
            <div id="all-management-findings" className="mt-3 space-y-2 text-xs leading-5 text-slate-600">
              {sections.risks.slice(1).map((item) => <p key={item.id}><strong>Risk:</strong> {item.title}</p>)}
              {sections.opportunities.slice(1).map((item) => <p key={item.id}><strong>Opportunity:</strong> {item.title}</p>)}
              {sections.recommendations.slice(1).map((item) => <p key={item.id}><strong>Action:</strong> {item.suggestedAction}</p>)}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
