import React from "react";

export default function StatusBadge({ status = "Active" }) {
  const normalized = String(status || "Active");
  const styles = {
    Active: { badge: "bg-[#EAF7F2] text-[#126B50] ring-[#A9D7C8]", dot: "bg-[#16805F]" },
    Paid: { badge: "bg-[#EAF7F2] text-[#126B50] ring-[#A9D7C8]", dot: "bg-[#16805F]" },
    Partial: { badge: "bg-[#E8EFFB] text-[#4169B7] ring-[#CAD8F0]", dot: "bg-[#547ED6]" },
    Completed: { badge: "bg-[#EAF7F2] text-[#126B50] ring-[#A9D7C8]", dot: "bg-[#16805F]" },
    Pending: { badge: "bg-[#FFF7E8] text-[#94600F] ring-[#E8CB93]", dot: "bg-[#B7791F]" },
    Unpaid: { badge: "bg-[#FFF7E8] text-[#94600F] ring-[#E8CB93]", dot: "bg-[#B7791F]" },
    Draft: { badge: "bg-[#F0EDF6] text-[#696474] ring-[#DDD7E8]", dot: "bg-[#898390]" },
    Inactive: { badge: "bg-[#F0EDF6] text-[#696474] ring-[#DDD7E8]", dot: "bg-[#898390]" },
    Overdue: { badge: "bg-[#FFF1F3] text-[#B52F42] ring-[#E9BBC2]", dot: "bg-[#C74455]" },
    Cancelled: { badge: "bg-[#FFF1F3] text-[#B52F42] ring-[#E9BBC2]", dot: "bg-[#C74455]" },
  };
  const style = styles[normalized] || styles.Active;

  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-bold ring-1 ${style.badge}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
      {normalized}
    </span>
  );
}
