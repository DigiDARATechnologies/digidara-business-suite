import React from "react";

export default function ChartCard({ title, description, actions, children, className = "" }) {
  return (
    <section className={`rounded-2xl border border-[#D9DCE6] bg-white p-5 shadow-[0_8px_24px_rgba(23,23,37,0.07)] ${className}`}>
      <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h2 className="text-lg font-bold tracking-[-0.01em] text-[#171725]">{title}</h2>
          {description && <p className="mt-1 text-sm text-[#5D6270]">{description}</p>}
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </div>
      {children}
    </section>
  );
}
