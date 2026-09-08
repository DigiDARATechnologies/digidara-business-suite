import React from "react";
import { FiArrowRight, FiCpu, FiMessageCircle, FiShield } from "react-icons/fi";
import { buildManagementBrief } from "./reportPresentationUtils";

export default function AIManagementBrief({ report, brief = buildManagementBrief(report), onExplain, onAskAI, onReviewInvoices }) {
  return (
    <section className="rounded-[18px] border border-violet-100 bg-[#F7F3FF] p-4 sm:p-5" aria-labelledby="management-brief-title">
      <div className="flex items-center gap-2 text-xs font-black uppercase tracking-[0.12em] text-violet-700">
        <FiCpu aria-hidden="true" />
        <h3 id="management-brief-title">AI Management Brief</h3>
      </div>
      <p className="mt-3 text-lg font-black leading-7 text-[#172033] sm:text-xl">{brief.headline}</p>

      <ul className="mt-4 space-y-2">
        {brief.findings.map((finding) => (
          <li key={finding} className="flex gap-2 text-sm leading-5 text-slate-700">
            <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-violet-600" aria-hidden="true" />
            {finding}
          </li>
        ))}
      </ul>

      <div className="mt-4 grid gap-3 border-t border-violet-100 pt-4 sm:grid-cols-2">
        <div>
          <p className="text-[11px] font-black uppercase tracking-wide text-slate-500">Why it matters</p>
          <p className="mt-1 text-sm leading-5 text-slate-700">{brief.whyItMatters}</p>
        </div>
        <div>
          <p className="text-[11px] font-black uppercase tracking-wide text-slate-500">Recommended decision</p>
          <p className="mt-1 text-sm font-bold leading-5 text-[#3F1D73]">{brief.recommendedDecision}</p>
        </div>
      </div>

      <div className="mt-4 flex flex-col gap-3 border-t border-violet-100 pt-3">
        <span className="inline-flex items-center gap-2 text-xs font-semibold text-slate-500">
          <FiShield className="text-emerald-600" aria-hidden="true" /> {brief.confidence}
        </span>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={onExplain} className="inline-flex min-h-9 items-center gap-1 rounded-xl border border-violet-200 bg-white px-3 text-xs font-black text-violet-800 hover:bg-violet-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-violet-700">Why AI highlighted this <FiArrowRight aria-hidden="true" /></button>
          <button type="button" onClick={onAskAI} className="inline-flex min-h-9 items-center gap-1 rounded-xl border border-violet-200 bg-white px-3 text-xs font-black text-violet-800 hover:bg-violet-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-violet-700"><FiMessageCircle aria-hidden="true" /> Ask AI to explain</button>
          <button type="button" onClick={onReviewInvoices} className="inline-flex min-h-9 items-center gap-1 rounded-xl px-3 text-xs font-black text-slate-700 hover:bg-white/70 focus-visible:outline focus-visible:outline-2 focus-visible:outline-violet-700">Review unpaid invoices</button>
        </div>
      </div>
    </section>
  );
}
