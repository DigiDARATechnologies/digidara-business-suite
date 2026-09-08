import React, { useState } from "react";
import { FiChevronDown, FiChevronUp, FiCpu } from "react-icons/fi";

const tone = {
  HIGH: "bg-[#FCEAEC] text-[#B84759]",
  MEDIUM: "bg-[#FFF4DF] text-[#A66D18]",
  LIMITED: "bg-[#E8EFFB] text-[#4169B7]",
  LOW: "bg-[#E5F4EF] text-[#26886F]",
  INFO: "bg-[#E8EFFB] text-[#4169B7]",
};

export default function ModuleIntelligencePanel({ title, summary, confidence, children, limitations = [] }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <section className="rounded-2xl border border-[#C9BFF4] bg-white p-4 shadow-[0_8px_22px_rgba(35,25,67,0.07)]">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-[#5B3FE6] text-white shadow-sm"><FiCpu /></span>
          <div>
            <p className="text-xs font-semibold text-[#5B3FE6]">✦ Verified intelligence</p>
            <h2 className="mt-0.5 text-lg font-bold text-[#171725]">{title}</h2>
            <p className="mt-1 text-sm text-[#5D6270]">{summary}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {confidence && <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${tone[confidence.level] || tone.LIMITED}`}>{confidence.level} data confidence</span>}
          <button type="button" onClick={() => setExpanded((value) => !value)} className="flex items-center gap-1 rounded-xl border border-[#D4D7E1] bg-white px-3 py-2 text-xs font-semibold text-[#343846] hover:border-[#A99AF0] hover:bg-[#F7F5FF] hover:text-[#4B30BD]">
            {expanded ? <FiChevronUp /> : <FiChevronDown />} {expanded ? "Hide details" : "Explain this"}
          </button>
        </div>
      </div>
      {expanded && (
        <div className="mt-4 border-t border-[#DDD7E8] pt-4">
          {children}
          <div className="mt-4 rounded-xl bg-[#E8EFFB] p-3 text-xs leading-5 text-[#314F87]">
            <p className="font-bold">Data availability</p>
            <p>{confidence?.reason}</p>
            {limitations.map((item) => <p key={item}>• {item}</p>)}
          </div>
        </div>
      )}
    </section>
  );
}
