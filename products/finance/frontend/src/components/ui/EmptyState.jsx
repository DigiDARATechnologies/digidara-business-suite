import React from "react";
import { FiInbox } from "react-icons/fi";

export default function EmptyState({ title = "This space is ready", description = "Add a record to start building the finance trail.", action, icon: Icon = FiInbox }) {
  return (
    <div className="flex min-h-[180px] flex-col items-center justify-center rounded-2xl border border-dashed border-[#CFC7DA] bg-[#FAF9FC] px-6 py-8 text-center">
      <div className="mb-4 rounded-xl bg-[#ECE6FB] p-3 text-[#674BD8]">
        <Icon size={26} />
      </div>
      <h3 className="text-base font-bold text-[#1E1C25]">{title}</h3>
      {description && <p className="mt-2 max-w-md text-sm leading-6 text-[#696474]">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
