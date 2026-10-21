import Link from "next/link";
import { DataDeletionBody } from "./body";
import { ThemeToggle } from "../../components/ThemeToggle";

export const metadata = { title: "Data Deletion Instructions — Digidara" };

export default function DataDeletionPage() {
  return (
    <div className="tn-dark min-h-screen bg-[#080818] px-6 py-16 text-slate-300">
      <div className="mx-auto max-w-3xl">
        <div className="mb-8 flex items-center justify-between">
          <Link href="/" className="inline-flex items-center gap-2 text-sm text-slate-400 transition hover:text-white">
          <img src="/dilogo.png" alt="Digidara" className="h-6 w-6 rounded-full object-contain" />
          Digidara
        </Link>
          <ThemeToggle />
        </div>

        <h1 className="text-3xl font-black text-white">Data Deletion Instructions</h1>
        <p className="mt-2 text-sm text-slate-500">Last updated: October 21, 2026</p>

        <DataDeletionBody />
      </div>
    </div>
  );
}
