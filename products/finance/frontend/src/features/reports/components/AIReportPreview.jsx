import React from "react";
import { FiAlertTriangle, FiCheckCircle, FiInfo, FiTarget } from "react-icons/fi";
import Logo from "../../../components/common/Logo";
import AIReportSection from "./AIReportSection";

const inr = (value) => `Rs. ${Number(value || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const percent = (value) => `${Number(value || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 })}%`;
const dateTime = (value) => new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

const Metric = ({ label, value }) => (
  <div className="report-metric rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5">
    <p className="text-[10px] font-bold uppercase tracking-wide text-slate-500">{label}</p>
    <p className="num-tabular mt-1 text-base font-black text-slate-950">{value}</p>
  </div>
);

export default function AIReportPreview({ report, id = "ai-report-preview" }) {
  const { sections } = report;
  const primaryRisk = sections.risks[0];
  const primaryOpportunity = sections.opportunities[0];
  const primaryRecommendation = sections.recommendations[0];

  return (
    <article id={id} className="formal-report-document mx-auto max-w-5xl overflow-hidden rounded-[20px] border border-slate-200 bg-white text-slate-900 shadow-sm">
      <header className="report-cover border-b border-slate-200 bg-slate-950 px-6 py-5 text-white sm:px-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div className="flex items-center gap-3">
            <span className="grid h-12 w-12 place-items-center rounded-xl bg-white p-1"><Logo size="h-10" /></span>
            <div><p className="text-xs font-bold text-violet-200">DigiDARA Finance ERP</p><h2 className="mt-1 text-xl font-black text-white sm:text-2xl">Verified Financial Management Report</h2></div>
          </div>
          <div className="sm:text-right"><p className="text-sm font-black text-white">{report.period.label}</p><p className="mt-1 text-xs text-slate-300">Generated {dateTime(report.generatedAt)}</p></div>
        </div>
      </header>

      <div className="space-y-4 p-5 sm:p-8">
        <section className="report-section flex flex-wrap items-center justify-between gap-2 rounded-xl bg-violet-50 px-3 py-2 text-xs text-violet-900">
          <span className="flex items-center gap-2 font-black"><FiCheckCircle /> Generated using existing ERP records.</span>
          <span>{report.fallbackUsed ? "Deterministic report" : "Management wording"}</span>
          <span>Report ID: {report.reportId}</span>
        </section>

        <AIReportSection title="Executive Summary">
          <p className="text-sm leading-6 text-slate-700">{report.executiveSummary}</p>
        </AIReportSection>

        <AIReportSection title="Verified Financial Position" description={sections.financialPosition.summary}>
          <div className="grid grid-cols-2 gap-2 lg:grid-cols-3">
            <Metric label="Billed" value={inr(sections.financialPosition.totalBilledAmount)} />
            <Metric label="Collected" value={inr(sections.financialPosition.collectedRevenue)} />
            <Metric label="Outstanding" value={inr(sections.financialPosition.outstandingAmount)} />
            <Metric label="Expenses" value={inr(sections.expenseAnalysis.totalExpenses)} />
            <Metric label="Net Profit" value={inr(sections.profitability.netProfit)} />
            <Metric label="Collection Rate" value={percent(sections.collectionAnalysis.collectionRate)} />
          </div>
        </AIReportSection>

        <AIReportSection title="Revenue and Expense Analysis">
          <div className="grid gap-4 md:grid-cols-2">
            <div><h4 className="text-sm font-black text-slate-950">Revenue</h4><p className="mt-1 text-sm leading-6 text-slate-700">{sections.revenueAnalysis.summary}</p><p className="mt-2 text-xs text-slate-500">Paid invoices: {sections.revenueAnalysis.paidInvoiceCount} · Direction: {sections.revenueAnalysis.direction.replace("_", " ")}</p></div>
            <div><h4 className="text-sm font-black text-slate-950">Expenses</h4><p className="mt-1 text-sm leading-6 text-slate-700">{sections.expenseAnalysis.summary}</p><p className="mt-2 text-xs text-slate-500">Expense-to-revenue ratio: {percent(sections.expenseAnalysis.expenseToRevenueRatio)} · Direction: {sections.expenseAnalysis.direction.replace("_", " ")}</p></div>
          </div>
        </AIReportSection>

        <AIReportSection title="Profitability and Collections">
          <div className="grid gap-4 md:grid-cols-2">
            <div><h4 className="text-sm font-black text-slate-950">Profitability</h4><p className="mt-1 text-sm leading-6 text-slate-700">{sections.profitability.summary}</p><p className="mt-2 text-xs text-slate-500">Profit margin: {percent(sections.profitability.profitMargin)}</p></div>
            <div><h4 className="text-sm font-black text-slate-950">Invoice collections</h4><p className="mt-1 text-sm leading-6 text-slate-700">{sections.collectionAnalysis.summary}</p><p className="mt-2 text-xs text-slate-500">Paid {sections.collectionAnalysis.paidInvoiceCount} · Unpaid {sections.collectionAnalysis.unpaidInvoiceCount} · Pending {sections.collectionAnalysis.pendingInvoiceCount} · Overdue {sections.collectionAnalysis.overdueInvoiceCount}</p></div>
          </div>
        </AIReportSection>

        <AIReportSection title="Business Health">
          <div className="flex flex-col gap-3 rounded-xl bg-violet-50 p-4 sm:flex-row sm:items-center">
            <div className="num-tabular text-3xl font-black text-violet-800">{sections.businessHealth.score}<span className="text-sm text-violet-600"> / 100</span></div>
            <div><p className="font-black text-slate-950">{sections.businessHealth.status}</p><p className="mt-1 text-sm leading-5 text-slate-600">{sections.businessHealth.summary}</p></div>
          </div>
        </AIReportSection>

        <AIReportSection title="Management Decision">
          <div className="management-decision-print rounded-xl border border-slate-200 p-4">
            <div className="flex gap-2"><FiAlertTriangle className="mt-0.5 shrink-0 text-amber-600" /><div><p className="text-xs font-black uppercase tracking-wide text-slate-500">Primary attention item</p><p className="mt-1 text-sm font-black text-slate-950">{primaryRisk?.title || "No threshold-based risk identified."}</p></div></div>
            {primaryRecommendation && <div className="mt-3 flex gap-2 border-t border-slate-100 pt-3"><FiTarget className="mt-0.5 shrink-0 text-violet-700" /><div><p className="text-xs font-black uppercase tracking-wide text-slate-500">Recommended action</p><p className="mt-1 text-sm leading-5 text-slate-700">{primaryRecommendation.suggestedAction}</p></div></div>}
            {primaryOpportunity && <div className="mt-3 flex gap-2 border-t border-slate-100 pt-3"><FiCheckCircle className="mt-0.5 shrink-0 text-emerald-600" /><div><p className="text-xs font-black uppercase tracking-wide text-slate-500">Positive opportunity</p><p className="mt-1 text-sm leading-5 text-slate-700">{primaryOpportunity.title}: {primaryOpportunity.explanation}</p></div></div>}
          </div>
          {(sections.risks.length > 1 || sections.recommendations.length > 1 || sections.opportunities.length > 1) && <div className="mt-3 space-y-1 text-xs leading-5 text-slate-600">{sections.risks.slice(1).map((item) => <p key={item.id}><strong>Additional risk:</strong> {item.title}</p>)}{sections.recommendations.slice(1).map((item) => <p key={item.id}><strong>Additional action:</strong> {item.suggestedAction}</p>)}{sections.opportunities.slice(1).map((item) => <p key={item.id}><strong>Additional opportunity:</strong> {item.title}</p>)}</div>}
        </AIReportSection>

        <AIReportSection title="Data Limitations">
          <ul className="space-y-2">{report.dataLimitations.map((item) => <li key={item} className="flex gap-2 text-xs leading-5 text-slate-600"><FiInfo className="mt-0.5 shrink-0 text-blue-600" />{item}</li>)}</ul>
        </AIReportSection>

        <footer className="report-footer flex flex-col justify-between gap-2 border-t border-slate-200 pt-4 text-[10px] text-slate-500 sm:flex-row">
          <span>{report.metadata.accountingBasis}</span>
          <span>{report.metadata.generatedUsing} / {report.metadata.currency} / {report.metadata.numericSource}</span>
        </footer>
      </div>
    </article>
  );
}
