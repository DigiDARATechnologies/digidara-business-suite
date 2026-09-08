import React from "react";
import { FiActivity, FiAlertCircle, FiCheckCircle, FiMinusCircle } from "react-icons/fi";

const statusTone = (status) => {
  if (status === "Excellent") return { ring: "#16a34a", badge: "border-green-200 bg-green-50 text-green-700" };
  if (status === "Good") return { ring: "#7c3aed", badge: "border-violet-200 bg-violet-50 text-violet-700" };
  if (status === "Needs Attention") return { ring: "#d97706", badge: "border-amber-200 bg-amber-50 text-amber-700" };
  return { ring: "#e11d48", badge: "border-rose-200 bg-rose-50 text-rose-700" };
};

const componentLabels = {
  collectionRate: "Collections",
  profitMargin: "Profitability",
  outstandingPressure: "Cash availability",
  overdueInvoiceRatio: "Overdue control",
  expenseToRevenueRatio: "Expense control",
  expenseDiscipline: "Expense discipline",
  revenueTrend: "Revenue trend",
  operatingTrend: "Operating trend",
  riskAdjustment: "Risk adjustment",
};

const componentValue = (key, component = {}) => {
  if ((key === "revenueTrend" || key === "operatingTrend") && component.limitation && component.value == null) return "Not enough history";
  if (key === "riskAdjustment") return `${component.points || 0} points`;
  return `${component.points || 0} out of ${component.weight || 0}`;
};

const componentScoreRatio = (component = {}) => {
  const weight = Number(component.weight || 0);
  if (weight <= 0) return 0;
  return Math.min(Math.max(Number(component.points || 0) / weight, 0), 1);
};

const componentImpact = (component = {}) => Math.max(Number(component.weight || 0) - Number(component.points || 0), 0);

const componentBarWidth = (component = {}) => `${Math.round(componentScoreRatio(component) * 100)}%`;

const sentencePart = (value) => String(value || "").trim().replace(/[.?!]+$/, "").toLowerCase();

const buildHealthReason = (health, positives, concerns, riskAdjustment, hasData) => {
  if (!hasData) return health?.plainLanguageStatus || health?.explanation || "More finance records are required before the business health score can be trusted.";
  const strength = health?.mainStrength?.title || positives[0]?.label;
  const concern = riskAdjustment?.reasons?.[0] || health?.mainConcern?.title || concerns[0]?.label;
  if (strength && concern) return `${health?.status || "Current"} health because ${sentencePart(strength)}, while ${sentencePart(concern)}.`;
  return health?.plainLanguageStatus || health?.explanation || "The score combines collections, profitability, cash availability, overdue control, expense discipline, trend, and risk deductions.";
};

export default function HealthScoreCard({ health }) {
  const hasData = health?.hasMeaningfulData !== false;
  const score = Math.min(Math.max(Number(health?.score || 0), 0), 100);
  const tone = statusTone(health?.status);
  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;
  const basisRows = Object.entries(health?.components || {}).filter(([key]) => key !== "riskAdjustment");
  const riskAdjustment = health?.components?.riskAdjustment;
  const scoredRows = basisRows.map(([key, component]) => ({
    key,
    component,
    label: componentLabels[key] || key,
    ratio: componentScoreRatio(component),
    impact: componentImpact(component),
  }));
  const positiveDrivers = [...scoredRows].sort((a, b) => b.ratio - a.ratio).slice(0, 2);
  const concernDrivers = [...scoredRows].sort((a, b) => b.impact - a.impact).slice(0, 2);
  const visibleDrivers = [...scoredRows].sort((a, b) => b.component.weight - a.component.weight).slice(0, 5);
  const reason = buildHealthReason(health, positiveDrivers, concernDrivers, riskAdjustment, hasData);
  const riskReasons = riskAdjustment?.reasons || [];

  return (
    <article className="flex h-full min-h-[274px] flex-col overflow-hidden rounded-[18px] border border-slate-200 bg-white shadow-[0_14px_34px_-26px_rgba(15,23,42,0.45)]">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-4 py-3 sm:px-5">
        <div className="flex items-center gap-2 text-violet-700">
          <FiActivity />
          <div>
            <p className="text-[10px] font-black uppercase tracking-[0.12em] text-violet-600">Business health</p>
            <h2 className="text-sm font-black text-slate-950">Executive score</h2>
          </div>
        </div>
        <span className={`inline-flex rounded-full border px-2.5 py-1 text-[10px] font-black uppercase tracking-wide ${hasData ? tone.badge : "border-cyan-200 bg-cyan-50 text-cyan-700"}`}>
          {hasData ? health?.status : "More data needed"}
        </span>
      </div>

      <div className="flex flex-1 flex-col p-4 sm:p-5">
        <div className="flex items-center gap-4">
          <div
            className="relative h-[88px] w-[88px] shrink-0"
            role={hasData ? "meter" : undefined}
            aria-label={hasData ? "Business health score" : "Business health score unavailable"}
            aria-valuemin={hasData ? 0 : undefined}
            aria-valuemax={hasData ? 100 : undefined}
            aria-valuenow={hasData ? score : undefined}
          >
            <svg className="h-full w-full -rotate-90" viewBox="0 0 100 100" aria-hidden="true">
              <circle cx="50" cy="50" r={radius} fill="none" stroke="#e5e7eb" strokeWidth="9" />
              {hasData && <circle cx="50" cy="50" r={radius} fill="none" stroke={tone.ring} strokeWidth="9" strokeLinecap="round" strokeDasharray={circumference} strokeDashoffset={offset} />}
            </svg>
            <div className="absolute inset-0 grid place-items-center text-center">
              <div>
                <p className="num-tabular text-2xl font-black leading-none text-slate-950">{hasData ? score.toLocaleString("en-IN", { maximumFractionDigits: 1 }) : "-"}</p>
                <p className="mt-1 text-[9px] font-bold text-slate-500">{hasData ? "/ 100" : "No score"}</p>
              </div>
            </div>
          </div>
          <div className="min-w-0 flex-1">
            <p className="text-[10px] font-black uppercase tracking-[0.12em] text-slate-500">Current position</p>
            <h3 className="mt-1 text-xl font-black leading-7 text-slate-950">{hasData ? `${health?.status || "Measured"} health` : "More data needed"}</h3>
            <p className="mt-2 text-sm font-semibold leading-6 text-slate-600">{health?.plainLanguageStatus || reason}</p>
          </div>
        </div>

        <div className="mt-4 border-t border-slate-100 pt-4">
          <p className="text-[10px] font-black uppercase tracking-[0.12em] text-slate-500">Reason</p>
          <p className="mt-1 text-sm font-bold leading-6 text-slate-900">{reason}</p>
        </div>

        <div className="mt-4 grid gap-3 text-xs sm:grid-cols-2 xl:grid-cols-1 2xl:grid-cols-2">
          <div className="border-l-4 border-emerald-500 pl-3">
            <div className="flex items-start gap-2">
              <FiCheckCircle className="mt-0.5 shrink-0 text-emerald-600" />
              <p className="min-w-0 leading-5">
                <strong className="block text-[10px] uppercase tracking-wide text-emerald-700">Strength</strong>
                <span className="break-words font-semibold text-slate-700">{health?.mainStrength?.title || "Finance records can be strengthened"}</span>
              </p>
            </div>
          </div>
          <div className="border-l-4 border-amber-500 pl-3">
            <div className="flex items-start gap-2">
              <FiAlertCircle className="mt-0.5 shrink-0 text-amber-600" />
              <p className="min-w-0 leading-5">
                <strong className="block text-[10px] uppercase tracking-wide text-amber-700">Concern</strong>
                <span className="break-words font-semibold text-slate-700">{health?.mainConcern?.title || "More finance data is needed"}</span>
              </p>
            </div>
          </div>
        </div>

        <div id="business-health-details" className="mt-4 border-t border-slate-100 pt-4">
          <div className="mb-2 flex items-center justify-between gap-3">
            <p className="text-[10px] font-black uppercase tracking-[0.12em] text-slate-500">Score drivers</p>
            {riskAdjustment && <span className="num-tabular text-[10px] font-black uppercase tracking-wide text-rose-700">{componentValue("riskAdjustment", riskAdjustment)}</span>}
          </div>
          <div className="space-y-2 text-xs">
            {visibleDrivers.map(({ key, component, label }) => (
              <div key={key} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1">
                <span className="min-w-0 break-words font-semibold text-slate-700">{label}</span>
                <span className="num-tabular text-right font-black text-slate-950">{componentValue(key, component)}</span>
                <div className="col-span-2 h-1.5 overflow-hidden bg-slate-100">
                  <div className="h-full bg-violet-600" style={{ width: componentBarWidth(component) }} />
                </div>
              </div>
            ))}
            {!basisRows.length && (
              <div className="border-t border-slate-100 pt-2 font-semibold text-slate-600">
                Add invoices, collections, and expenses to calculate health.
              </div>
            )}
          </div>
        </div>

        <div className="mt-auto border-t border-slate-100 pt-3">
          <div className="flex flex-col gap-2">
            <p className="text-xs font-semibold text-slate-500">Based on verified records, not manual guesswork.</p>
            {riskReasons.length > 0 && (
              <div className="flex items-start gap-2 text-xs font-semibold leading-5 text-rose-800">
                <FiMinusCircle className="mt-0.5 shrink-0" />
                <span>{riskReasons.join(" ")}</span>
              </div>
            )}
            </div>
          </div>
        </div>
    </article>
  );
}
