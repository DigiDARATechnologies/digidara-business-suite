import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FiBriefcase, FiCommand, FiFileText, FiSearch, FiSettings, FiTrendingDown, FiUsers } from "react-icons/fi";
import { getInvoices } from "../../features/invoices/services/invoiceService";
import { getClients } from "../../features/clients/services/clientService";
import { getStudents } from "../../features/students/services/studentService";
import { useAuth } from "../../context/AuthContext";

const staticResults = [
  { label: "Dashboard", description: "Review finance performance", to: "/dashboard", Icon: FiCommand },
  { label: "Create invoice", description: "Start a new invoice", to: "/invoice/create", Icon: FiFileText },
  { label: "Invoices", description: "Open billing records", to: "/invoice", Icon: FiFileText },
  { label: "Add expense", description: "Record operating spend", to: "/expenses", Icon: FiTrendingDown },
  { label: "Add client", description: "Open client finance", to: "/client-finance", Icon: FiBriefcase },
  { label: "Add student", description: "Open student finance", to: "/student-finance", Icon: FiUsers },
  { label: "Reports", description: "Review finance reports", to: "/reports", Icon: FiCommand },
  { label: "Settings", description: "Manage workspace settings", to: "/settings", Icon: FiSettings },
];

const scoreResult = (result, query) => {
  const haystack = `${result.label} ${result.description}`.toLowerCase();
  const needle = query.trim().toLowerCase();
  if (!needle) return 1;
  if (haystack.includes(needle)) return 3;
  let position = 0;
  for (const char of needle) {
    position = haystack.indexOf(char, position);
    if (position === -1) return 0;
    position += 1;
  }
  return 1;
};

export default function CommandPalette() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const studentsModuleEnabled = user?.studentsModuleEnabled === true;
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [records, setRecords] = useState([]);

  useEffect(() => {
    const onKeyDown = (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen((value) => !value);
      }
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    if (!open) return;
    let active = true;
    Promise.allSettled([getInvoices(), getClients(), studentsModuleEnabled ? getStudents() : Promise.resolve([])]).then((results) => {
      if (!active) return;
      const [invoices, clients, students] = results.map((result) => result.status === "fulfilled" ? result.value : []);
      setRecords([
        ...invoices.map((invoice) => ({
          label: invoice.invoiceNumber || `Invoice ${invoice.id}`,
          description: invoice.clientName || invoice.clientCompany || "Invoice record",
          to: `/invoice/${invoice.id}`,
          Icon: FiFileText,
        })),
        ...clients.map((client) => ({
          label: client.clientName || client.company || `Client ${client.id}`,
          description: client.company || client.email || "Client record",
          to: "/client-finance",
          Icon: FiBriefcase,
        })),
        ...students.map((student) => ({
          label: student.name || `Student ${student.id}`,
          description: student.course || student.email || "Student record",
          to: "/student-finance",
          Icon: FiUsers,
        })),
      ]);
    });
    return () => {
      active = false;
    };
  }, [open, studentsModuleEnabled]);

  const results = useMemo(() => (
    [...staticResults.filter((result) => studentsModuleEnabled || result.to !== "/student-finance"), ...records]
      .map((result) => ({ ...result, score: scoreResult(result, query) }))
      .filter((result) => result.score > 0)
      .sort((a, b) => b.score - a.score || a.label.localeCompare(b.label))
      .slice(0, 12)
  ), [query, records, studentsModuleEnabled]);

  const selectResult = (result) => {
    navigate(result.to);
    setOpen(false);
    setQuery("");
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-slate-950/45 px-4 pt-[12vh] backdrop-blur-sm">
      <div className="glass-panel w-full max-w-2xl overflow-hidden rounded-[24px] border border-white/70 shadow-[0_30px_90px_-36px_rgba(15,23,42,0.55)]">
        <div className="flex items-center gap-3 border-b border-[var(--border)] bg-white/90 px-4 py-3">
          <FiSearch className="text-[var(--purple-700)]" size={20} />
          <input
            autoFocus
            aria-label={studentsModuleEnabled ? "Search pages, invoices, clients, or students" : "Search pages, invoices, or clients"}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={studentsModuleEnabled ? "Search pages, invoices, clients, or students" : "Search pages, invoices, or clients"}
            className="h-11 flex-1 border-0 bg-transparent text-sm font-semibold text-slate-900 outline-none placeholder:text-slate-400 focus:ring-0"
          />
          <span className="rounded-lg border border-[var(--border)] bg-[var(--purple-50)] px-2 py-1 text-xs font-bold text-[var(--purple-700)]">Esc</span>
        </div>
        <div className="max-h-[440px] overflow-y-auto p-2">
          {results.length ? results.map(({ label, description, to, Icon }) => (
            <button
              key={`${label}-${to}`}
              type="button"
              onClick={() => selectResult({ to })}
              className="flex w-full items-center gap-3 rounded-2xl px-3 py-3 text-left transition hover:bg-[var(--purple-100)]"
            >
              <span className="grid h-10 w-10 place-items-center rounded-xl bg-[var(--purple-100)] text-[var(--purple-700)] ring-1 ring-[var(--purple-100)]">
                <Icon size={18} />
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-extrabold text-slate-950">{label}</span>
                <span className="block truncate text-xs font-medium text-slate-500">{description}</span>
              </span>
            </button>
          )) : (
            <div className="px-6 py-10 text-center">
              <p className="text-sm font-extrabold text-slate-950">No matching command</p>
              <p className="mt-1 text-sm text-slate-500">Try a page, invoice number, client, or student name.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
