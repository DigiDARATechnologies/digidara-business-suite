import React, { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  FiBell,
  FiCalendar,
  FiClock,
  FiDownload,
  FiEdit2,
  FiEye,
  FiMail,
  FiPlus,
  FiRefreshCw,
  FiRepeat,
  FiSearch,
  FiTrash2,
  FiX,
} from "react-icons/fi";
import PageHeader from "../../../components/ui/PageHeader";
import ActionButton from "../../../components/ui/ActionButton";
import Modal from "../../../components/ui/Modal";
import LoadingState from "../../../components/ui/LoadingState";
import EmptyState from "../../../components/ui/EmptyState";
import FilterBar from "../../../components/ui/FilterBar";
import DataTable from "../../../components/ui/DataTable";
import Pagination from "../../../components/ui/Pagination";
import SubscriptionForm from "../components/SubscriptionForm";
import {
  createSubscription,
  deleteSubscription,
  getSubscriptionAnalytics,
  getSubscriptions,
  updateSubscription,
} from "../services/subscriptionService";
import { exportToExcel } from "../../../utils/exportUtils";
import { useAuth } from "../../../context/AuthContext";

const money = (currency, value) => `${currency || "INR"} ${Number(value || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
const formatDate = (value) => value ? new Date(value).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "Not set";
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
const urgencyTone = {
  Active: "bg-emerald-50 text-emerald-700 border-emerald-200",
  "Expiring Soon": "bg-amber-50 text-amber-800 border-amber-200",
  "Pending Renewal": "bg-rose-50 text-rose-700 border-rose-200",
  Expired: "bg-rose-100 text-rose-800 border-rose-200",
  Paused: "bg-slate-100 text-slate-700 border-slate-200",
  Cancelled: "bg-slate-200 text-slate-700 border-slate-300",
};
const statusOptions = [
  { value: "all", label: "All Status" },
  { value: "active", label: "Active" },
  { value: "expiring", label: "Expiring Soon" },
  { value: "pending", label: "Pending Renewal" },
  { value: "expired", label: "Expired" },
  { value: "paused", label: "Paused" },
  { value: "cancelled", label: "Cancelled" },
];

const matchesStatusFilter = (row, filter) => {
  if (filter === "all") return true;
  if (filter === "active") return row.status === "Active" && row.urgency === "Active";
  if (filter === "expiring") return row.urgency === "Expiring Soon";
  if (filter === "pending") return row.urgency === "Pending Renewal";
  if (filter === "expired") return row.urgency === "Expired";
  if (filter === "paused") return row.status === "Paused";
  if (filter === "cancelled") return row.status === "Cancelled";
  return true;
};

export default function SubscriptionList() {
  const { user } = useAuth();
  const admin = user?.role === "Admin";
  const [rows, setRows] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [deleteReason, setDeleteReason] = useState("");
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [dateFilterMode, setDateFilterMode] = useState("all");
  const [dateFilterValue, setDateFilterValue] = useState("");
  const [dateRangeStart, setDateRangeStart] = useState("");
  const [dateRangeEnd, setDateRangeEnd] = useState("");
  const [selectedStatus, setSelectedStatus] = useState("all");
  const [selectedFrequency, setSelectedFrequency] = useState("all");
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const load = async () => {
    setLoading(true);
    try {
      setError("");
      const [subscriptions, nextAnalytics] = await Promise.all([
        getSubscriptions(),
        getSubscriptionAnalytics(),
      ]);
      setRows(subscriptions);
      setAnalytics(nextAnalytics);
    } catch (e) {
      setError(e.response?.data?.message || e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);
  useEffect(() => { setCurrentPage(1); }, [search, dateFilterMode, dateFilterValue, dateRangeStart, dateRangeEnd, selectedStatus, selectedFrequency, selectedCategory]);

  const categories = useMemo(() => Array.from(new Set(rows.map((row) => row.category).filter(Boolean))).sort(), [rows]);
  const frequencies = useMemo(() => Array.from(new Set(rows.map((row) => row.frequency).filter(Boolean))).sort(), [rows]);
  const activeRows = rows.filter((row) => row.status === "Active");
  const dueSoonRows = rows.filter((row) => ["Expiring Soon", "Pending Renewal", "Expired"].includes(row.urgency));
  const contactReadyRows = rows.filter((row) => row.responsibleEmail || row.responsibleUser?.email || row.subscribedMobile);
  const monthlyByCurrency = Object.entries(analytics?.estimatedMonthlyByCurrency || {});

  const filtered = useMemo(() => rows.filter((row) => {
    const term = search.toLowerCase();
    if (term && ![row.name, row.vendor, row.category, row.department, row.responsibleEmail, row.subscribedMobile, row.responsibleUser?.username, row.responsibleUser?.email].some((value) => String(value || "").toLowerCase().includes(term))) return false;
    if (!matchesStatusFilter(row, selectedStatus)) return false;
    if (selectedFrequency !== "all" && row.frequency !== selectedFrequency) return false;
    if (selectedCategory !== "all" && row.category !== selectedCategory) return false;
    const renewalDate = isoDate(row.nextRenewalDate);
    const matchesDate = dateFilterMode === "all"
      || (dateFilterMode === "day" && renewalDate === dateFilterValue)
      || (dateFilterMode === "month" && monthValue(row.nextRenewalDate) === dateFilterValue)
      || (dateFilterMode === "year" && yearValue(row.nextRenewalDate) === dateFilterValue)
      || (dateFilterMode === "range" && withinDateRange(renewalDate, dateRangeStart, dateRangeEnd));
    return matchesDate;
  }), [dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, rows, search, selectedCategory, selectedFrequency, selectedStatus]);

  const paginated = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filtered.slice(start, start + pageSize);
  }, [currentPage, filtered, pageSize]);

  const resetFilters = () => {
    setSearch("");
    setDateFilterMode("all");
    setDateFilterValue("");
    setDateRangeStart("");
    setDateRangeEnd("");
    setSelectedStatus("all");
    setSelectedFrequency("all");
    setSelectedCategory("all");
  };
  const isFiltered = search || dateFilterMode !== "all" || dateFilterValue || dateRangeStart || dateRangeEnd || selectedStatus !== "all" || selectedFrequency !== "all" || selectedCategory !== "all";

  if (loading) return <LoadingState text="Loading subscriptions..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        tone="violet"
        eyebrow="Subscriptions"
        title="Bill & Subscription Tracker"
        description="Track recurring commitments, renewal owners, due dates, reminders, and payment history."
        actions={
          <>
            <ActionButton variant="secondary" icon={FiDownload} onClick={() => exportToExcel(filtered, "Subscriptions_Export")}>Export</ActionButton>
            <ActionButton icon={FiPlus} onClick={() => setOpen(true)}>Add subscription</ActionButton>
          </>
        }
      />

      {error && <p className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">{error}</p>}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {[
          { title: "Active Subscriptions", value: analytics?.activeCount || activeRows.length, helper: `${rows.length} total records`, meta: "Active", icon: FiRepeat, card: "border-violet-200 bg-[linear-gradient(135deg,#F5F3FF_0%,#FFFFFF_58%,#EDE9FE_100%)]", accent: "bg-violet-500", iconTone: "bg-violet-600 text-white shadow-violet-200" },
          { title: "Estimated Monthly", value: monthlyByCurrency.length ? monthlyByCurrency.map(([currency, amount]) => money(currency, amount)).join(" / ") : money("INR", 0), helper: "Normalized recurring spend", meta: "Monthly", icon: FiRefreshCw, card: "border-sky-200 bg-[linear-gradient(135deg,#EFF8FF_0%,#FFFFFF_58%,#DBEAFE_100%)]", accent: "bg-sky-500", iconTone: "bg-sky-600 text-white shadow-sky-200" },
          { title: "Renewals In 30 Days", value: analytics?.upcomingRenewals?.length || 0, helper: `${dueSoonRows.length} need attention`, meta: "Due soon", icon: FiClock, card: "border-amber-200 bg-[linear-gradient(135deg,#FFFBEB_0%,#FFFFFF_58%,#FEF3C7_100%)]", accent: "bg-amber-500", iconTone: "bg-amber-500 text-white shadow-amber-200" },
          { title: "Contact Ready", value: contactReadyRows.length, helper: "Email or mobile saved", meta: "Contact", icon: FiMail, card: "border-emerald-200 bg-[linear-gradient(135deg,#ECFDF5_0%,#FFFFFF_58%,#D1FAE5_100%)]", accent: "bg-emerald-500", iconTone: "bg-emerald-600 text-white shadow-emerald-200" },
        ].map(({ title, value, helper, meta, icon: Icon, card, accent, iconTone }) => (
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

      <FilterBar searchTerm={search} onSearchChange={setSearch} searchPlaceholder="Search subscription, vendor, email, mobile, owner, category...">
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={dateFilterMode} onChange={(event) => { setDateFilterMode(event.target.value); setDateFilterValue(""); setDateRangeStart(""); setDateRangeEnd(""); }}>
          <option value="all">All Renewal Dates</option>
          <option value="day">Renewal Day</option>
          <option value="month">Renewal Month</option>
          <option value="year">Renewal Year</option>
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
        <select value={selectedStatus} onChange={(event) => setSelectedStatus(event.target.value)} className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700">
          {statusOptions.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
        </select>
        <select value={selectedFrequency} onChange={(event) => setSelectedFrequency(event.target.value)} className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700">
          <option value="all">All Frequency</option>
          {frequencies.map((item) => <option key={item}>{item}</option>)}
        </select>
        <select value={selectedCategory} onChange={(event) => setSelectedCategory(event.target.value)} className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700">
          <option value="all">All Categories</option>
          {categories.map((item) => <option key={item}>{item}</option>)}
        </select>
        {isFiltered && <button onClick={resetFilters} className="flex h-11 items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3 text-sm font-bold text-rose-700 transition hover:bg-rose-100"><FiX size={14} /> Clear</button>}
      </FilterBar>

      <DataTable scroll={false}>
        <table className="w-full table-fixed text-left text-sm">
          <thead className="sticky top-0 z-10 bg-[#F0F1F6] text-xs uppercase tracking-wider text-[#555B69]">
            <tr>
              <th className="w-[24%] px-4 py-3">Subscription</th>
              <th className="w-[18%] px-4 py-3">Renewal</th>
              <th className="w-[16%] px-4 py-3">Cost</th>
              <th className="w-[18%] px-4 py-3">Contact</th>
              <th className="w-[14%] px-4 py-3">Reminder</th>
              <th className="w-[10%] px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {paginated.length ? paginated.map((row) => (
              <tr key={row.id} className="transition-colors hover:bg-violet-50/35">
                <td className="px-4 py-4 align-top">
                  <Link className="font-black text-violet-700 hover:text-violet-900" to={`/subscriptions/${row.id}`}>{row.name}</Link>
                  <p className="mt-1 truncate text-xs font-bold text-slate-500">{row.vendor} / {row.category}</p>
                  <p className="mt-1 truncate text-[11px] font-bold uppercase text-slate-400">{row.department || "No department"}</p>
                </td>
                <td className="px-4 py-4 align-top">
                  <p className="text-sm font-black text-slate-950">{formatDate(row.nextRenewalDate)}</p>
                  <p className="mt-1 text-xs font-bold text-slate-500">{row.frequency}{row.autoRenew ? " / auto renew" : ""}</p>
                  <span className={`mt-2 inline-flex rounded-full border px-2.5 py-1 text-[11px] font-black ${urgencyTone[row.urgency] || urgencyTone.Active}`}>{row.urgency}</span>
                </td>
                <td className="px-4 py-4 align-top">
                  <p className="num-tabular text-base font-black text-slate-950">{money(row.currency, row.cost)}</p>
                  <p className="mt-1 text-xs font-bold text-slate-500">{row.paymentMethod || "Payment source not set"}</p>
                </td>
                <td className="px-4 py-4 align-top">
                  <p className="truncate text-sm font-black text-slate-900">{row.responsibleUser?.username || row.responsibleEmail || row.subscribedMobile || "Fallback owner"}</p>
                  <p className="mt-1 truncate text-xs font-semibold text-slate-500">{row.responsibleUser?.email || row.responsibleEmail || "No email saved"}</p>
                  <p className="mt-1 truncate text-xs font-semibold text-slate-500">{row.subscribedMobile || "No mobile saved"}</p>
                </td>
                <td className="px-4 py-4 align-top">
                  <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-black ${row.remindersEnabled ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600"}`}><FiBell size={12} /> {row.remindersEnabled ? "On" : "Off"}</span>
                  <p className="mt-2 text-[11px] font-bold text-slate-500">Final 3 days: 3 email slots/day</p>
                </td>
                <td className="px-4 py-4 align-top">
                  <div className="flex justify-end gap-1.5">
                    <Link to={`/subscriptions/${row.id}`} className="rounded-lg p-2 text-slate-500 hover:bg-sky-50 hover:text-sky-700" aria-label={`View ${row.name}`} title="View"><FiEye /></Link>
                    <button type="button" onClick={() => setEditing(row)} className="rounded-lg p-2 text-slate-500 hover:bg-violet-100 hover:text-violet-700" aria-label={`Edit ${row.name}`} title="Edit"><FiEdit2 /></button>
                    {admin && <button type="button" onClick={() => { setDeleting(row); setDeleteReason(""); }} className="rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-700" aria-label={`Delete ${row.name}`} title="Delete"><FiTrash2 /></button>}
                  </div>
                </td>
              </tr>
            )) : (
              <tr><td colSpan={6} className="p-6"><EmptyState icon={FiSearch} title="No subscriptions found" description="Adjust the search, renewal date, status, frequency, or category filters." /></td></tr>
            )}
          </tbody>
        </table>
        <Pagination currentPage={currentPage} totalItems={filtered.length} pageSize={pageSize} onPageChange={setCurrentPage} onPageSizeChange={setPageSize} />
      </DataTable>

      <Modal isOpen={open} onClose={() => setOpen(false)} title="Add subscription">
        <SubscriptionForm onCancel={() => setOpen(false)} onSave={async (data) => { await createSubscription(data); setOpen(false); await load(); }} />
      </Modal>
      <Modal isOpen={!!editing} onClose={() => setEditing(null)} title="Edit subscription">
        {editing && <SubscriptionForm value={editing} onCancel={() => setEditing(null)} onSave={async (data) => { await updateSubscription(editing.id, data); setEditing(null); await load(); }} />}
      </Modal>
      <Modal isOpen={!!deleting} onClose={() => { setDeleting(null); setDeleteReason(""); }} title="Delete subscription">
        <div className="space-y-4">
          <p className="text-sm text-slate-600">Delete <strong>{deleting?.name}</strong>? Subscriptions with payment history cannot be deleted.</p>
          <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4">
            <p className="text-xs font-black uppercase tracking-wide text-amber-800">Linked information</p>
            <p className="mt-2 text-sm font-bold text-amber-800">Renewal-payment history blocks deletion. Use cancellation for subscriptions that have financial history.</p>
          </div>
          <label className="block">
            <span className="text-xs font-black uppercase tracking-wide text-slate-500">Reason for deletion</span>
            <textarea className="mt-2 min-h-24 w-full rounded-xl border border-slate-200 bg-white p-3 text-sm font-semibold text-slate-700 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100" value={deleteReason} onChange={(event) => setDeleteReason(event.target.value)} placeholder="Enter the reason before deleting this subscription record" />
          </label>
        </div>
        <div className="mt-6 flex justify-end gap-2">
          <ActionButton variant="secondary" onClick={() => { setDeleting(null); setDeleteReason(""); }}>Cancel</ActionButton>
          <ActionButton variant="danger" disabled={!deleteReason.trim()} onClick={async () => { try { await deleteSubscription(deleting.id, deleteReason.trim()); setDeleting(null); setDeleteReason(""); await load(); } catch (e) { setError(e.response?.data?.message || e.message); setDeleting(null); setDeleteReason(""); } }}>Delete</ActionButton>
        </div>
      </Modal>
    </div>
  );
}
