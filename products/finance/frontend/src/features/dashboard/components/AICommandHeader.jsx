import React from "react";
import { FiActivity, FiDownload } from "react-icons/fi";
import { useAuth } from "../../../context/AuthContext";

const greeting = () => {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
};

export default function AICommandHeader({ headline, onExport, exportDisabled }) {
  const { user } = useAuth();
  const name = user?.username || "Admin";

  return (
    <header className="dashboard-command-header relative overflow-hidden rounded-[22px] border border-slate-200 bg-[#101828] px-4 py-5 text-white shadow-[0_22px_55px_-35px_rgba(16,24,40,0.75)] sm:px-6 sm:py-6">
      <div className="pointer-events-none absolute inset-y-0 right-0 w-2/5 bg-[linear-gradient(135deg,rgba(91,63,230,0.16),rgba(22,128,95,0.16))]" />
      <div className="relative flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
        <div className="min-w-0 max-w-4xl">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/10 px-2.5 py-1 text-[11px] font-semibold text-white"><FiActivity /> Live finance desk</span>
            <span className="text-xs font-semibold text-slate-300">DigiDARA Intelligence</span>
          </div>
          <h1 className="mt-3 text-2xl font-bold leading-tight tracking-tight text-white sm:text-3xl">{greeting()}, {name}. Your finance desk is ready.</h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-300 sm:text-base">{headline || "Building a decision-ready view from your latest finance records..."}</p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <button type="button" onClick={onExport} disabled={exportDisabled} className="dashboard-export-button inline-flex h-9 items-center gap-2 rounded-lg border border-white/15 bg-white px-3 text-xs font-semibold text-slate-950 shadow-sm transition hover:bg-slate-100 disabled:opacity-50"><FiDownload /> Export data</button>
        </div>
      </div>
    </header>
  );
}
