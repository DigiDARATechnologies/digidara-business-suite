import React from "react";
import { FiSearch } from "react-icons/fi";

export default function FilterBar({ searchTerm, onSearchChange, searchPlaceholder = "Search...", children }) {
  return (
    <div className="flex flex-col gap-3 rounded-2xl border border-[#D9DCE6] bg-white p-3 shadow-[0_6px_18px_rgba(23,23,37,0.05)] lg:flex-row lg:items-center lg:justify-between">
      <div className="relative w-full lg:max-w-md">
        <FiSearch className="absolute left-3 top-1/2 -translate-y-1/2 text-[#737987]" size={17} />
        <input value={searchTerm} onChange={(event) => onSearchChange(event.target.value)} placeholder={searchPlaceholder} className="h-10 w-full rounded-xl border border-[#D4D7E1] bg-[#F8F9FC] pl-10 pr-3 text-sm font-medium text-[#171725] outline-none transition placeholder:text-[#777D8A] focus:border-[#6D4AFF] focus:bg-white focus:ring-2 focus:ring-[#6D4AFF]/18" />
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  );
}
