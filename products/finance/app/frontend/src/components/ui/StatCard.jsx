import React from "react";
import { motion } from "framer-motion";
import { FiArrowDownRight, FiArrowUpRight } from "react-icons/fi";
import useFlashOnChange from "../../hooks/useFlashOnChange";

const tones = {
  revenue: ["bg-[#EAF7F2] text-[#126B50]", "bg-[#16805F]"],
  pending: ["bg-[#FFF7E8] text-[#94600F]", "bg-[#B7791F]"],
  expense: ["bg-[#FFF1F3] text-[#B52F42]", "bg-[#C74455]"],
  profit: ["bg-[#EBE7FF] text-[#4B30BD]", "bg-[#5B3FE6]"],
  invoice: ["bg-[#EAF0FC] text-[#315DAF]", "bg-[#3F6FCA]"],
  client: ["bg-[#EBE7FF] text-[#4B30BD]", "bg-[#5B3FE6]"],
  student: ["bg-[#EBE7FF] text-[#4B30BD]", "bg-[#5B3FE6]"],
  report: ["bg-[#EAF0FC] text-[#315DAF]", "bg-[#3F6FCA]"],
  sky: ["bg-[#EAF0FC] text-[#315DAF]", "bg-[#3F6FCA]"],
  blue: ["bg-[#EAF0FC] text-[#315DAF]", "bg-[#3F6FCA]"],
  teal: ["bg-[#EAF7F2] text-[#126B50]", "bg-[#16805F]"],
  mint: ["bg-[#EAF7F2] text-[#126B50]", "bg-[#16805F]"],
  purple: ["bg-[#EBE7FF] text-[#4B30BD]", "bg-[#5B3FE6]"],
  green: ["bg-[#EAF7F2] text-[#126B50]", "bg-[#16805F]"],
  amber: ["bg-[#FFF7E8] text-[#94600F]", "bg-[#B7791F]"],
  rose: ["bg-[#FFF1F3] text-[#B52F42]", "bg-[#C74455]"],
  slate: ["bg-[#F0F1F6] text-[#555B69]", "bg-[#737987]"],
};

export default function StatCard({ title, value, helper, icon: Icon, tone = "purple", trend, onClick }) {
  const palette = tones[tone] || tones.purple;
  const isUp = trend?.isUp ?? true;
  const flashClass = useFlashOnChange(value);

  return (
    <motion.section
      whileHover={onClick ? { y: -4, scale: 1.01 } : { y: -2 }}
      onClick={onClick}
      transition={{ duration: 0.18 }}
      className={`relative overflow-hidden rounded-2xl border border-[#D9DCE6] bg-white p-4 shadow-[0_8px_24px_rgba(23,23,37,0.07)] transition-all ${
        onClick ? "cursor-pointer hover:border-[#6D4AFF] hover:shadow-[0_12px_28px_rgba(109,74,255,0.15)] group" : ""
      }`}
    >
      <span className={`absolute inset-y-0 left-0 w-1 ${palette[1]}`} aria-hidden="true" />
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 pl-1">
          <p className="text-sm font-semibold text-[#4F5563] group-hover:text-[#6D4AFF] transition-colors">{title}</p>
          <p className={`num-tabular mt-2 inline-flex rounded-md px-1 text-[26px] font-bold leading-tight tracking-[-0.025em] text-[#171725] transition ${flashClass}`}>{value}</p>
        </div>
        {Icon && <div className={`rounded-xl p-2.5 ${palette[0]}`}><Icon size={19} /></div>}
      </div>
      <div className="mt-3 flex items-center justify-between gap-3 pl-1">
        <p className="truncate text-xs font-medium text-[#646A78] flex items-center gap-1">
          {helper}
          {onClick && <span className="text-[10px] text-[#6D4AFF] font-bold opacity-0 group-hover:opacity-100 transition-opacity">· Click details →</span>}
        </p>
        {trend && (
          <span className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-xs font-bold ${isUp ? "bg-[#EAF7F2] text-[#126B50]" : "bg-[#FFF1F3] text-[#B52F42]"}`}>
            {isUp ? <FiArrowUpRight size={13} /> : <FiArrowDownRight size={13} />}
            <span className="num-tabular">{trend.value}</span>
          </span>
        )}
      </div>
    </motion.section>
  );
}
