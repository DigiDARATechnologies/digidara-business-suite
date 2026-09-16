import React, { useEffect, useRef } from "react";
import { FiCheckCircle, FiX } from "react-icons/fi";

export default function AIExplainabilityDrawer({ open, onClose, insights, reasons }) {
  const panelRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const previousFocus = document.activeElement;
    const panel = panelRef.current;
    panel?.querySelector("button")?.focus();
    const handleKeyDown = (event) => {
      if (event.key === "Escape") onClose();
      if (event.key !== "Tab" || !panel) return;
      const focusable = [...panel.querySelectorAll('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])')];
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      previousFocus?.focus?.();
    };
  }, [onClose, open]);

  if (!open) return null;
  const sections = [
    { title: "Why AI suggested this", items: reasons },
    { title: "Data used", items: insights.dataUsed },
    { title: "Current limitations", items: insights.dataQuality?.missingData },
  ];

  return (
    <div className="fixed inset-0 z-[120]" role="presentation">
      <button type="button" className="absolute inset-0 h-full w-full bg-slate-950/35 backdrop-blur-[2px]" onClick={onClose} aria-label="Close AI explanation" />
      <section ref={panelRef} role="dialog" aria-modal="true" aria-labelledby="ai-explanation-title" className="absolute inset-x-0 bottom-0 max-h-[82dvh] overflow-y-auto rounded-t-[24px] bg-white p-5 shadow-2xl motion-safe:animate-slide-up md:inset-y-0 md:left-auto md:w-[430px] md:rounded-none md:rounded-l-[24px] md:p-6">
        <div className="flex items-start justify-between gap-4">
          <div><p className="text-xs font-bold text-violet-700">Verified AI reasoning</p><h2 id="ai-explanation-title" className="mt-1 text-xl font-black text-slate-950">How this guidance was prepared</h2></div>
          <button type="button" onClick={onClose} className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-50" aria-label="Close explanation"><FiX /></button>
        </div>
        <div className="mt-5 rounded-xl bg-blue-50 p-3 text-sm text-blue-900">
          <p className="flex items-center gap-2 font-black"><FiCheckCircle /> {insights.confidence?.level} data confidence</p>
          <p className="mt-1 leading-5">{insights.confidence?.reason}</p>
        </div>
        <div className="mt-5 space-y-5">
          {sections.map(({ title, items }) => <section key={title}><h3 className="text-sm font-black text-slate-900">{title}</h3>{items?.length ? <ul className="mt-2 list-disc space-y-2 pl-5 text-sm leading-5 text-slate-600">{items.map((item) => <li key={item}>{item}</li>)}</ul> : <p className="mt-2 text-sm text-slate-500">No additional limitations were reported.</p>}</section>)}
        </div>
        {insights.fallbackUsed && <p className="mt-5 rounded-xl bg-violet-50 p-3 text-xs font-semibold leading-5 text-violet-800">Rule-based wording is shown because the optional AI wording service is unavailable. Financial values remain deterministic.</p>}
      </section>
    </div>
  );
}
