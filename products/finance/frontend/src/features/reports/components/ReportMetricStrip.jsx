import React from "react";

const inr = (value) => `Rs. ${Number(value || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const percent = (value) => `${Number(value || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 })}%`;

export default function ReportMetricStrip({ report }) {
  const { sections } = report;
  const metrics = [
    { label: "Billed", value: inr(sections.financialPosition.totalBilledAmount), tone: "border-blue-100 bg-blue-50/70" },
    { label: "Collected", value: inr(sections.financialPosition.collectedRevenue), tone: "border-emerald-100 bg-emerald-50/70" },
    { label: "Outstanding", value: inr(sections.financialPosition.outstandingAmount), tone: "border-amber-100 bg-amber-50/80" },
    { label: "Expenses", value: inr(sections.expenseAnalysis.totalExpenses), tone: "border-rose-100 bg-rose-50/70" },
    { label: "Net Profit", value: inr(sections.profitability.netProfit), tone: "border-violet-100 bg-violet-50/70" },
    { label: "Collection Rate", value: percent(sections.collectionAnalysis.collectionRate), tone: "border-cyan-100 bg-cyan-50/70" },
  ];

  return (
    <section aria-labelledby="verified-position-title">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 id="verified-position-title" className="text-sm font-black text-[#172033]">Verified Financial Facts</h3>
        <span className="text-[11px] font-semibold text-emerald-700">ERP records verified</span>
      </div>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-3 xl:grid-cols-6">
        {metrics.map((metric) => (
          <div key={metric.label} className={`min-w-0 rounded-2xl border p-3 ${metric.tone}`}>
            <p className="text-[11px] font-bold text-slate-500">{metric.label}</p>
            <p className="num-tabular mt-1 truncate text-sm font-black text-[#172033] sm:text-base" title={metric.value}>{metric.value}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
