import React from "react";
import { FiDatabase, FiArrowRight } from "react-icons/fi";

export default function DataConfidenceBar({ report, onViewQuality }) {
  const hasLimitedHistory = report.dataLimitations.length > 0
    || [report.sections.revenueAnalysis.direction, report.sections.expenseAnalysis.direction]
      .includes("insufficient_data");

  return (
    <section className="flex flex-col gap-3 rounded-2xl border border-blue-100 bg-blue-50/70 p-4 sm:flex-row sm:items-center sm:justify-between" aria-labelledby="data-confidence-title">
      <div className="flex min-w-0 gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-white text-blue-700"><FiDatabase aria-hidden="true" /></span>
        <div>
          <h3 id="data-confidence-title" className="text-xs font-black uppercase tracking-[0.1em] text-blue-800">AI Data Confidence</h3>
          <p className="mt-1 text-sm font-bold text-blue-950">Current totals are verified. {hasLimitedHistory ? "Historical payment trend analysis is limited." : "Available period comparisons are supported by recorded history."}</p>
          <p className="mt-1 text-xs text-blue-800"><strong>High</strong> for current totals · <strong>{hasLimitedHistory ? "Limited" : "Available"}</strong> for historical movement</p>
        </div>
      </div>
      <button type="button" onClick={onViewQuality} className="inline-flex min-h-10 shrink-0 items-center justify-center gap-2 rounded-xl border border-blue-200 bg-white px-3 text-xs font-black text-blue-800 hover:bg-blue-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-700">View data quality <FiArrowRight aria-hidden="true" /></button>
    </section>
  );
}
