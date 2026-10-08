"use client";

import { ReactNode } from "react";
import { CustomerStatus } from "../../lib/admin";

const STATUS: Record<CustomerStatus, { label: string; cls: string }> = {
  active: { label: "Active", cls: "bg-emerald-500/10 text-emerald-600 ring-emerald-500/30 dark:text-emerald-300" },
  inactive: { label: "Inactive", cls: "bg-amber-500/10 text-amber-600 ring-amber-500/30 dark:text-amber-300" },
  new: { label: "New", cls: "bg-sky-500/10 text-sky-600 ring-sky-500/30 dark:text-sky-300" },
  out_of_credit: { label: "Out of credit", cls: "bg-rose-500/10 text-rose-600 ring-rose-500/30 dark:text-rose-300" },
};

export function StatusBadge({ status }: { status: CustomerStatus }) {
  const s = STATUS[status];
  return <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${s.cls}`}>
    <span className="h-1.5 w-1.5 rounded-full bg-current" />{s.label}
  </span>;
}

const TX: Record<string, string> = {
  paid: "bg-emerald-500/10 text-emerald-600 ring-emerald-500/30 dark:text-emerald-300",
  created: "bg-amber-500/10 text-amber-600 ring-amber-500/30 dark:text-amber-300",
  failed: "bg-rose-500/10 text-rose-600 ring-rose-500/30 dark:text-rose-300",
};

export function TxBadge({ status }: { status: string }) {
  return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold capitalize ring-1 ring-inset ${TX[status] ?? TX.created}`}>
    {status === "created" ? "pending" : status}
  </span>;
}

export function Pill({ children, tone = "indigo" }: { children: ReactNode; tone?: "indigo" | "slate" | "rose" | "amber" | "emerald" }) {
  const tones = {
    indigo: "bg-indigo-500/10 text-indigo-600 ring-indigo-500/30 dark:text-indigo-200",
    slate: "bg-slate-500/10 text-fg-2 ring-line",
    rose: "bg-rose-500/10 text-rose-600 ring-rose-500/30 dark:text-rose-300",
    amber: "bg-amber-500/10 text-amber-600 ring-amber-500/30 dark:text-amber-300",
    emerald: "bg-emerald-500/10 text-emerald-600 ring-emerald-500/30 dark:text-emerald-300",
  };
  return <span className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold capitalize ring-1 ring-inset ${tones[tone]}`}>{children}</span>;
}

/** Scrollable table shell with the project's theme tokens. */
export function Table({ head, children, empty }: { head: string[]; children: ReactNode; empty?: string }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-line text-[11px] uppercase tracking-wider text-fg-3">
            {head.map((h) => <th key={h} className="whitespace-nowrap px-4 py-3 font-semibold">{h}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-line text-fg-2">{children}</tbody>
      </table>
      {empty && <p className="py-10 text-center text-xs text-fg-3">{empty}</p>}
    </div>
  );
}

export const td = "whitespace-nowrap px-4 py-3";
