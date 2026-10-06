import React, { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { FiCopy, FiDownload, FiPrinter, FiX } from "react-icons/fi";
import AIReportPreview from "./AIReportPreview";

export default function FormalReportModal({ open, report, onClose, onCopy, onDownload, onPrint, exporting }) {
  const dialogRef = useRef(null);
  const closeRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const previousOverflow = document.body.style.overflow;
    const previouslyFocused = document.activeElement;
    document.body.style.overflow = "hidden";
    document.body.classList.add("formal-report-open");
    closeRef.current?.focus();

    const handleKeyDown = (event) => {
      if (event.key === "Escape") onClose();
      if (event.key === "Tab") {
        const focusable = [...dialogRef.current.querySelectorAll("button:not([disabled]), [href], input, select, textarea, [tabindex]:not([tabindex='-1'])")];
        if (!focusable.length) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.body.classList.remove("formal-report-open");
      window.removeEventListener("keydown", handleKeyDown);
      previouslyFocused?.focus?.();
    };
  }, [open, onClose]);

  if (!open || !report) return null;

  return createPortal(
    <div ref={dialogRef} className="formal-report-modal fixed inset-0 z-[120] flex flex-col bg-[#F6F7FB]" role="dialog" aria-modal="true" aria-labelledby="formal-report-title">
      <header className="no-print flex flex-col gap-3 border-b border-slate-200 bg-white px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div>
          <p className="text-xs font-black uppercase tracking-wide text-violet-700">Formal report preview</p>
          <h2 id="formal-report-title" className="mt-0.5 text-lg font-black text-slate-950">{report.period.label}</h2>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" onClick={(event) => { event.preventDefault(); onCopy?.(); }} className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-xs font-black text-slate-700"><FiCopy /> Copy report</button>
          <button type="button" onClick={onPrint} className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-xs font-black text-slate-700"><FiPrinter /> Print</button>
          <button type="button" onClick={onDownload} disabled={exporting} className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-violet-700 px-3 text-xs font-black text-white disabled:opacity-60"><FiDownload /> {exporting ? "Preparing PDF" : "Download PDF"}</button>
          <button ref={closeRef} type="button" onClick={onClose} className="grid h-10 w-10 place-items-center rounded-xl text-slate-500 hover:bg-slate-100" aria-label="Close formal report preview"><FiX size={20} /></button>
        </div>
      </header>
      <div className="flex-1 overflow-y-auto p-3 sm:p-6">
        <AIReportPreview report={report} id="ai-report-preview" />
      </div>
    </div>,
    document.body,
  );
}
