import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  FiAlertCircle,
  FiAlertTriangle,
  FiCalendar,
  FiCheckCircle,
  FiClock,
  FiMail,
  FiRefreshCw,
  FiX,
  FiXCircle,
} from "react-icons/fi";
import { getPaymentReminders } from "../services/paymentReminderService";
import { useToast } from "../../../context/ToastContext";
import PageHeader from "../../../components/ui/PageHeader";
import EmptyState from "../../../components/ui/EmptyState";
import LoadingState from "../../../components/ui/LoadingState";
import ActionButton from "../../../components/ui/ActionButton";
import FilterBar from "../../../components/ui/FilterBar";
import DataTable from "../../../components/ui/DataTable";
import Pagination from "../../../components/ui/Pagination";

const formatDate = (value) =>
  value
    ? new Date(value).toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "Not sent";

const isoDate = (value) => {
  const date = value ? new Date(value) : null;
  if (!date || Number.isNaN(date.getTime())) return "";
  const pad = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};

const monthValue = (value) => isoDate(value).slice(0, 7);
const yearValue = (value) => isoDate(value).slice(0, 4);
const withinDateRange = (date, start, end) => {
  if (!date) return false;
  if (start && date < start) return false;
  if (end && date > end) return false;
  return true;
};

const inr = (value) =>
  `Rs. ${Number(value || 0).toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;

const tierLabel = {
  upcoming: "Upcoming",
  polite: "Polite",
  firm: "Firm",
  final_notice: "Final Notice",
};

const tierTone = {
  upcoming: "bg-emerald-50 text-emerald-700 border-emerald-200",
  polite: "bg-sky-50 text-sky-700 border-sky-200",
  firm: "bg-amber-50 text-amber-800 border-amber-200",
  final_notice: "bg-rose-50 text-rose-700 border-rose-200",
};

const cardItems = (stats, rows) => [
  {
    title: "Provider Accepted",
    value: stats.totalSent || rows.filter((row) => row.status === "sent").length,
    helper: "Accepted by SMTP; delivery is not guaranteed",
    meta: "Accepted",
    icon: FiMail,
    card: "border-violet-200 bg-[linear-gradient(135deg,#F5F3FF_0%,#FFFFFF_58%,#EDE9FE_100%)]",
    accent: "bg-violet-500",
    iconTone: "bg-violet-600 text-white shadow-violet-200",
  },
  {
    title: "Upcoming",
    value: stats.upcomingCount || 0,
    helper: "Before due date",
    meta: "Due soon",
    icon: FiClock,
    card: "border-emerald-200 bg-[linear-gradient(135deg,#ECFDF5_0%,#FFFFFF_58%,#D1FAE5_100%)]",
    accent: "bg-emerald-500",
    iconTone: "bg-emerald-600 text-white shadow-emerald-200",
  },
  {
    title: "Overdue Follow-ups",
    value: Number(stats.politeCount || 0) + Number(stats.firmCount || 0) + Number(stats.finalCount || 0),
    helper: "Polite, firm, and final notices",
    meta: "Outstanding",
    icon: FiAlertCircle,
    card: "border-amber-200 bg-[linear-gradient(135deg,#FFFBEB_0%,#FFFFFF_58%,#FEF3C7_100%)]",
    accent: "bg-amber-500",
    iconTone: "bg-amber-500 text-white shadow-amber-200",
  },
  {
    title: "Failed",
    value: stats.failedCount || rows.filter((row) => row.status === "failed").length,
    helper: "Needs email/config review",
    meta: "Failed",
    icon: FiAlertTriangle,
    card: "border-rose-200 bg-[linear-gradient(135deg,#FFF1F2_0%,#FFFFFF_58%,#FFE4E6_100%)]",
    accent: "bg-rose-500",
    iconTone: "bg-rose-600 text-white shadow-rose-200",
  },
];

function TierBadge({ tier }) {
  return (
    <span className={`inline-flex rounded-full border px-2.5 py-1 text-[11px] font-black ${tierTone[tier] || tierTone.polite}`}>
      {tierLabel[tier] || "Reminder"}
    </span>
  );
}

function StatusBadge({ status }) {
  const sent = status === "sent";
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-black ${sent ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
      {sent ? <FiCheckCircle size={13} /> : <FiXCircle size={13} />}
      {sent ? "SMTP Accepted" : "Failed"}
    </span>
  );
}

export default function PaymentReminders() {
  const { addToast } = useToast();
  const [reminders, setReminders] = useState([]);
  const [stats, setStats] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [tierFilter, setTierFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [dateFilterMode, setDateFilterMode] = useState("all");
  const [dateFilterValue, setDateFilterValue] = useState("");
  const [dateRangeStart, setDateRangeStart] = useState("");
  const [dateRangeEnd, setDateRangeEnd] = useState("");
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const fetchReminders = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getPaymentReminders({ limit: 250 });
      setReminders(data.reminders || []);
      setStats(data.stats || {});
    } catch (err) {
      const message = err.response?.data?.message || "Could not load reminder history.";
      setError(message);
      addToast(message, "error");
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => { fetchReminders(); }, [fetchReminders]);
  useEffect(() => { setCurrentPage(1); }, [search, tierFilter, statusFilter, dateFilterMode, dateFilterValue, dateRangeStart, dateRangeEnd]);

  const filtered = useMemo(() => reminders.filter((row) => {
    const term = search.trim().toLowerCase();
    if (term && ![
      row.invoice?.invoiceNumber,
      row.recipientName,
      row.recipientEmail,
      row.tier,
      row.status,
      row.sentBy,
      row.errorMessage,
    ].some((value) => String(value || "").toLowerCase().includes(term))) return false;
    if (tierFilter !== "all" && row.tier !== tierFilter) return false;
    if (statusFilter !== "all" && row.status !== statusFilter) return false;
    const sentDate = isoDate(row.sentAt);
    const matchesDate = dateFilterMode === "all"
      || (dateFilterMode === "day" && sentDate === dateFilterValue)
      || (dateFilterMode === "month" && monthValue(row.sentAt) === dateFilterValue)
      || (dateFilterMode === "year" && yearValue(row.sentAt) === dateFilterValue)
      || (dateFilterMode === "range" && withinDateRange(sentDate, dateRangeStart, dateRangeEnd));
    return matchesDate;
  }), [dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, reminders, search, statusFilter, tierFilter]);

  const paginated = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filtered.slice(start, start + pageSize);
  }, [currentPage, filtered, pageSize]);

  const clearFilters = () => {
    setSearch("");
    setTierFilter("all");
    setStatusFilter("all");
    setDateFilterMode("all");
    setDateFilterValue("");
    setDateRangeStart("");
    setDateRangeEnd("");
  };

  const isFiltered = search || tierFilter !== "all" || statusFilter !== "all" || dateFilterMode !== "all" || dateFilterValue || dateRangeStart || dateRangeEnd;

  return (
    <div className="space-y-6">
      <PageHeader
        tone="violet"
        eyebrow="Collections"
        title="Payment Reminders"
        description="Review invoice reminder delivery, recipients, reminder tier, and outstanding follow-up status."
        actions={<ActionButton variant="secondary" icon={FiRefreshCw} onClick={fetchReminders} disabled={loading}>Refresh</ActionButton>}
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {cardItems(stats, reminders).map(({ title, value, helper, meta, icon: Icon, card, accent, iconTone }) => (
          <div key={title} className={`relative min-h-[148px] overflow-hidden rounded-2xl border p-4 text-left shadow-[0_12px_30px_rgba(15,23,42,0.08)] ${card}`}>
            <span className={`absolute inset-x-0 top-0 h-1 ${accent}`} aria-hidden="true" />
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <span className="inline-flex rounded-full bg-white/80 px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-slate-500 shadow-sm">{meta}</span>
                <p className="mt-3 text-sm font-black text-slate-600">{title}</p>
                <p className="num-tabular mt-1 break-words text-[24px] font-black leading-tight text-slate-950">{value}</p>
              </div>
              <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-2xl shadow-lg ${iconTone}`}><Icon size={20} aria-hidden="true" /></span>
            </div>
            <p className="mt-4 truncate text-xs font-bold text-slate-500">{helper}</p>
          </div>
        ))}
      </div>

      <FilterBar searchTerm={search} onSearchChange={setSearch} searchPlaceholder="Search invoice, recipient, email, tier, status...">
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={dateFilterMode} onChange={(event) => { setDateFilterMode(event.target.value); setDateFilterValue(""); setDateRangeStart(""); setDateRangeEnd(""); }}>
          <option value="all">All Attempt Dates</option>
          <option value="day">Attempt Day</option>
          <option value="month">Attempt Month</option>
          <option value="year">Attempt Year</option>
          <option value="range">Date Range</option>
        </select>
        {dateFilterMode === "day" && <input type="date" className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={dateFilterValue} onChange={(event) => setDateFilterValue(event.target.value)} />}
        {dateFilterMode === "month" && <input type="month" className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={dateFilterValue} onChange={(event) => setDateFilterValue(event.target.value)} />}
        {dateFilterMode === "year" && <input type="number" min="2000" max="2100" placeholder="Year" className="h-11 w-24 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={dateFilterValue} onChange={(event) => setDateFilterValue(event.target.value)} />}
        {dateFilterMode === "range" && (
          <div className="flex flex-wrap items-center gap-2 rounded-xl bg-slate-50 px-2 py-1">
            <FiCalendar className="text-slate-500" aria-hidden="true" />
            <input type="date" className="h-9 rounded-lg border border-[var(--border)] bg-white px-2 text-sm font-bold text-slate-700" value={dateRangeStart} onChange={(event) => setDateRangeStart(event.target.value)} />
            <span className="text-xs font-black uppercase text-slate-400">to</span>
            <input type="date" className="h-9 rounded-lg border border-[var(--border)] bg-white px-2 text-sm font-bold text-slate-700" value={dateRangeEnd} onChange={(event) => setDateRangeEnd(event.target.value)} />
          </div>
        )}
        <select value={tierFilter} onChange={(event) => setTierFilter(event.target.value)} className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700">
          <option value="all">All Tiers</option>
          <option value="upcoming">Upcoming</option>
          <option value="polite">Polite</option>
          <option value="firm">Firm</option>
          <option value="final_notice">Final Notice</option>
        </select>
        <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700">
          <option value="all">All Status</option>
          <option value="sent">Sent</option>
          <option value="failed">Failed</option>
        </select>
        {isFiltered && <button onClick={clearFilters} className="flex h-11 items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3 text-sm font-bold text-rose-700 transition hover:bg-rose-100"><FiX size={14} /> Clear</button>}
      </FilterBar>

      {loading ? (
        <LoadingState text="Loading payment reminders..." />
      ) : error ? (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm font-semibold text-rose-700">{error}</div>
      ) : (
        <DataTable scroll={false}>
          <table className="w-full table-fixed text-left text-sm">
            <thead className="sticky top-0 z-10 bg-[#F0F1F6] text-xs uppercase tracking-wider text-[#555B69]">
              <tr>
                <th className="w-[21%] px-4 py-3">Invoice</th>
                <th className="w-[23%] px-4 py-3">Recipient</th>
                <th className="w-[15%] px-4 py-3">Reminder</th>
                <th className="w-[15%] px-4 py-3">Due Position</th>
                <th className="w-[16%] px-4 py-3">Attempted</th>
                <th className="w-[10%] px-4 py-3 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {paginated.length ? paginated.map((row) => (
                <tr key={row.id} className="transition-colors hover:bg-violet-50/35">
                  <td className="px-4 py-4 align-top">
                    <p className="truncate text-sm font-black text-slate-950">{row.invoice?.invoiceNumber || `Invoice #${row.invoiceId}`}</p>
                    <p className="num-tabular mt-1 text-xs font-bold text-slate-500">{inr(row.invoice?.amount || 0)}</p>
                    <p className="mt-1 text-[11px] font-black uppercase text-slate-400">Due {row.invoice?.dueDate || "Not set"}</p>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <p className="truncate text-sm font-black text-slate-900">{row.recipientName || "Valued Customer"}</p>
                    <p className="mt-1 truncate text-xs font-semibold text-slate-500">{row.recipientEmail || "No email recorded"}</p>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <TierBadge tier={row.tier} />
                    <p className="mt-2 truncate text-[11px] font-bold text-slate-500">{row.sentBy === "agent" ? "Scheduled run" : "Manual run"}</p>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <p className={`text-sm font-black ${Number(row.daysOverdue) > 0 ? "text-rose-700" : "text-emerald-700"}`}>
                      {Number(row.daysOverdue) <= 0
                        ? `Due in ${Math.abs(Number(row.daysOverdue || 0))} day${Math.abs(Number(row.daysOverdue || 0)) === 1 ? "" : "s"}`
                        : `${row.daysOverdue} day${Number(row.daysOverdue) === 1 ? "" : "s"} overdue`}
                    </p>
                    <p className="mt-1 text-[11px] font-bold text-slate-500">{row.invoice?.paymentStatus || "Unpaid"}</p>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <p className="text-sm font-black text-slate-900">{formatDate(row.sentAt)}</p>
                    {row.errorMessage && <p className="mt-1 line-clamp-2 text-[11px] font-semibold text-rose-600">{row.errorMessage}</p>}
                  </td>
                  <td className="px-4 py-4 text-right align-top"><StatusBadge status={row.status} /></td>
                </tr>
              )) : (
                <tr><td colSpan={6} className="p-6"><EmptyState icon={FiMail} title="No payment reminders found" description="Adjust the sent date, tier, status, or search filters." /></td></tr>
              )}
            </tbody>
          </table>
          <Pagination currentPage={currentPage} totalItems={filtered.length} pageSize={pageSize} onPageChange={setCurrentPage} onPageSizeChange={setPageSize} />
        </DataTable>
      )}
    </div>
  );
}
