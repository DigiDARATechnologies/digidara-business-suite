import React from "react";

export default function AIReportSection({ title, description, children, className = "" }) {
  return (
    <section className={`report-section border-t border-slate-200 pt-4 ${className}`}>
      <div className="mb-3">
        <h3 className="text-base font-black text-slate-950">{title}</h3>
        {description && <p className="mt-1 text-xs leading-5 text-slate-500">{description}</p>}
      </div>
      {children}
    </section>
  );
}
