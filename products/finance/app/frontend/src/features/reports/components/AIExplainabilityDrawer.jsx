import React, { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { FiCheckCircle, FiDatabase, FiInfo, FiX } from "react-icons/fi";

export default function AIExplainabilityDrawer({ open, onClose, report }) {
  const drawerRef = useRef(null);
  const closeRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const previouslyFocused = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closeRef.current?.focus();

    const handleKeyDown = (event) => {
      if (event.key === "Escape") onClose();
      if (event.key !== "Tab") return;
      const focusable = [...drawerRef.current.querySelectorAll("button:not([disabled]), [href], [tabindex]:not([tabindex='-1'])")];
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", handleKeyDown);
      previouslyFocused?.focus?.();
    };
  }, [open, onClose]);

  if (!open || !report) return null;

  const { sections } = report;
  const affected = sections.collectionAnalysis.unpaidInvoiceCount
    + sections.collectionAnalysis.pendingInvoiceCount
    + sections.collectionAnalysis.overdueInvoiceCount;
  const signals = [
    sections.collectionAnalysis.collectionRate < 70 && sections.financialPosition.totalBilledAmount > 0
      ? "Collection performance is below the preferred operating level."
      : "Collection performance did not trigger the low-collection threshold.",
    sections.collectionAnalysis.outstandingAmount > 0
      ? "Outstanding billed value remains unresolved."
      : "No outstanding billed value is recorded for this period.",
    affected > 0
      ? `${affected} invoice${affected === 1 ? " requires" : "s require"} payment follow-up.`
      : "No unpaid, pending, or overdue invoice requires follow-up.",
  ];

  return createPortal(
    <div className="fixed inset-0 z-[130] bg-slate-950/35" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <aside ref={drawerRef} className="absolute inset-y-0 right-0 flex w-full max-w-lg flex-col bg-white shadow-2xl" role="dialog" aria-modal="true" aria-labelledby="ai-explainability-title">
        <header className="flex items-start justify-between gap-4 border-b border-slate-200 px-5 py-4">
          <div><p className="text-xs font-black uppercase tracking-[0.12em] text-violet-700">Report explainability</p><h2 id="ai-explainability-title" className="mt-1 text-xl font-black text-[#172033]">Why AI highlighted this</h2><p className="mt-1 text-sm text-slate-500">{report.period.label}</p></div>
          <button ref={closeRef} type="button" onClick={onClose} className="grid h-10 w-10 shrink-0 place-items-center rounded-xl text-slate-500 hover:bg-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-violet-700" aria-label="Close report explanation"><FiX size={20} /></button>
        </header>

        <div className="flex-1 space-y-6 overflow-y-auto p-5">
          <section aria-labelledby="highlight-signals-title">
            <h3 id="highlight-signals-title" className="text-sm font-black text-slate-950">Verified signals</h3>
            <ul className="mt-3 space-y-3">{signals.map((signal) => <li key={signal} className="flex gap-2 text-sm leading-5 text-slate-700"><FiCheckCircle className="mt-0.5 shrink-0 text-violet-700" aria-hidden="true" />{signal}</li>)}</ul>
          </section>

          <section className="rounded-2xl bg-blue-50 p-4" aria-labelledby="explain-data-title">
            <h3 id="explain-data-title" className="flex items-center gap-2 text-sm font-black text-blue-950"><FiDatabase aria-hidden="true" /> Data used</h3>
            <ul className="mt-3 grid grid-cols-2 gap-2 text-xs leading-5 text-blue-900"><li>Invoice totals</li><li>Current payment statuses</li><li>Expense records</li><li>Business Health components</li></ul>
          </section>

          <section className="rounded-2xl bg-slate-50 p-4" aria-labelledby="explain-limitations-title">
            <h3 id="explain-limitations-title" className="flex items-center gap-2 text-sm font-black text-slate-950"><FiInfo aria-hidden="true" /> Current limitations</h3>
            <ul className="mt-3 space-y-2 text-xs leading-5 text-slate-600"><li>Payment-received dates are not stored.</li><li>Historical invoice-status changes are not stored.</li><li className="font-bold text-emerald-700">Current totals remain verified.</li></ul>
          </section>
        </div>
      </aside>
    </div>,
    document.body,
  );
}
