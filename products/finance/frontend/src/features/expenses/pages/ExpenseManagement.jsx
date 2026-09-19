import React, { useCallback, useEffect, useMemo, useState } from "react";
import { FiArchive, FiCalendar, FiDownload, FiEdit2, FiEye, FiLayers, FiPlus, FiRepeat, FiTag, FiTrash2, FiTrendingDown, FiX } from "react-icons/fi";
import { getExpenses, createExpense, updateExpense, deleteExpense } from "../services/expenseService";
import Modal from "../../../components/ui/Modal";
import ExpenseForm from "../components/ExpenseForm";
import ExpenseExtractionPanel from "../components/ExpenseExtractionPanel";
import { exportToExcel } from "../../../utils/exportUtils";
import { useToast } from "../../../context/ToastContext";
import PageHeader from "../../../components/ui/PageHeader";
import FilterBar from "../../../components/ui/FilterBar";
import EmptyState from "../../../components/ui/EmptyState";
import LoadingState from "../../../components/ui/LoadingState";
import ActionButton from "../../../components/ui/ActionButton";
import DataTable from "../../../components/ui/DataTable";
import Pagination from "../../../components/ui/Pagination";

const inr = (value) => `Rs. ${Number(value || 0).toLocaleString("en-IN")}`;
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

export default function ExpenseManagement() {
  const { addToast } = useToast();
  const [expenses, setExpenses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [editingExpense, setEditingExpense] = useState(null);
  const [viewExpense, setViewExpense] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteReason, setDeleteReason] = useState("");
  const [deletingExpense, setDeletingExpense] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [activeCardModal, setActiveCardModal] = useState(null);

  const [dateFilterMode, setDateFilterMode] = useState("all");
  const [dateFilterValue, setDateFilterValue] = useState("");
  const [dateRangeStart, setDateRangeStart] = useState("");
  const [dateRangeEnd, setDateRangeEnd] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("all");
  const [selectedType, setSelectedType] = useState("all");

  // Pagination states
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const fetchExpenses = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getExpenses();
      setExpenses(data.map((expense) => ({ ...expense, amount: Number(expense.amount) || 0 })));
    } catch (err) {
      addToast(err.response?.data?.message || "Failed to load expenses", "error");
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => { fetchExpenses(); }, [fetchExpenses]);

  // Reset pagination to page 1 whenever filters change
  useEffect(() => {
    setCurrentPage(1);
  }, [searchTerm, dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, selectedCategory, selectedType]);

  const categories = useMemo(() => {
    const cats = new Set(expenses.map((e) => e.category).filter(Boolean));
    return Array.from(cats);
  }, [expenses]);

  const handleResetFilters = () => {
    setSearchTerm("");
    setDateFilterMode("all");
    setDateFilterValue("");
    setDateRangeStart("");
    setDateRangeEnd("");
    setSelectedCategory("all");
    setSelectedType("all");
  };

  const isFiltered = searchTerm || dateFilterMode !== "all" || dateFilterValue || dateRangeStart || dateRangeEnd || selectedCategory !== "all" || selectedType !== "all";

  const filteredExpenses = useMemo(() => {
    return expenses.filter((expense) => {
      if (searchTerm) {
        const term = searchTerm.toLowerCase();
        const matchesSearch = [expense.category, expense.expenseType, expense.description, expense.expenseDate]
          .some((value) => String(value || "").toLowerCase().includes(term));
        if (!matchesSearch) return false;
      }
      if (selectedCategory !== "all" && expense.category !== selectedCategory) {
        return false;
      }
      if (selectedType !== "all" && expense.expenseType !== selectedType) {
        return false;
      }
      const expDate = isoDate(expense.expenseDate || expense.createdAt);
      const matchesDate = dateFilterMode === "all"
        || (dateFilterMode === "day" && expDate === dateFilterValue)
        || (dateFilterMode === "month" && monthValue(expense.expenseDate || expense.createdAt) === dateFilterValue)
        || (dateFilterMode === "year" && yearValue(expense.expenseDate || expense.createdAt) === dateFilterValue)
        || (dateFilterMode === "range" && withinDateRange(expDate, dateRangeStart, dateRangeEnd));
      if (!matchesDate) return false;
      return true;
    });
  }, [dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, expenses, searchTerm, selectedCategory, selectedType]);

  const paginatedExpenses = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredExpenses.slice(start, start + pageSize);
  }, [filteredExpenses, currentPage, pageSize]);

  const total = filteredExpenses.reduce((sum, expense) => sum + expense.amount, 0);
  const directTotal = filteredExpenses.filter((expense) => expense.expenseType === "Direct").reduce((sum, expense) => sum + expense.amount, 0);
  const indirectTotal = filteredExpenses.filter((expense) => expense.expenseType !== "Direct").reduce((sum, expense) => sum + expense.amount, 0);
  const subscriptionTotal = filteredExpenses.filter((expense) => expense.isSubscription).reduce((sum, expense) => sum + expense.amount, 0);

  const handleSave = async (payload) => {
    if (editingExpense) {
      await updateExpense(editingExpense.id, payload);
      addToast("Expense updated successfully", "success");
    } else {
      await createExpense(payload);
      addToast("Expense recorded successfully", "success");
    }
    setFormOpen(false);
    setEditingExpense(null);
    fetchExpenses();
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    if (!deleteReason.trim()) {
      addToast("Please enter a deletion reason.", "error");
      return;
    }
    setDeletingExpense(true);
    try {
      await deleteExpense(deleteTarget.id, deleteReason.trim());
      addToast("Expense deleted successfully", "success");
      setDeleteTarget(null);
      setDeleteReason("");
      await fetchExpenses();
    } catch (error) {
      addToast(error.response?.data?.message || "Could not delete this expense.", "error");
    } finally {
      setDeletingExpense(false);
    }
  };

  if (loading) return <LoadingState text="Loading expenses..." />;

  const getBreakdown = () => {
    if (activeCardModal === 'total') return filteredExpenses;
    if (activeCardModal === 'direct') return filteredExpenses.filter(e => e.expenseType === 'Direct');
    if (activeCardModal === 'indirect') return filteredExpenses.filter(e => e.expenseType !== 'Direct');
    if (activeCardModal === 'subscriptions') return filteredExpenses.filter(e => e.isSubscription);
    return filteredExpenses;
  };

  return (
    <div className="space-y-6">
      <PageHeader
        tone="rose"
        eyebrow="Expenses"
        title="Cost Management"
        description="Record, review, and control operational costs with category-level visibility."
        actions={
          <>
            <ActionButton variant="secondary" icon={FiDownload} onClick={() => exportToExcel(filteredExpenses.map(({ isSubscription: _isSubscription, ...expense }) => expense), "Expenses_Export")}>Export</ActionButton>
            <ActionButton icon={FiPlus} onClick={() => { setEditingExpense(null); setFormOpen(true); }}>Record expense</ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {[
          { id: "total", title: "Total Expenses", value: inr(total), helper: isFiltered ? "Filtered spend" : "Recorded spend", meta: "Spend", icon: FiTrendingDown, card: "border-rose-200 bg-[linear-gradient(135deg,#FFF1F2_0%,#FFFFFF_58%,#FFE4E6_100%)]", accent: "bg-rose-500", iconTone: "bg-rose-600 text-white shadow-rose-200" },
          { id: "direct", title: "Direct Costs", value: inr(directTotal), helper: "Project and delivery costs", meta: "Direct", icon: FiLayers, card: "border-amber-200 bg-[linear-gradient(135deg,#FFFBEB_0%,#FFFFFF_58%,#FEF3C7_100%)]", accent: "bg-amber-500", iconTone: "bg-amber-500 text-white shadow-amber-200" },
          { id: "indirect", title: "Indirect Costs", value: inr(indirectTotal), helper: "Operations and overheads", meta: "Indirect", icon: FiArchive, card: "border-sky-200 bg-[linear-gradient(135deg,#EFF8FF_0%,#FFFFFF_58%,#DBEAFE_100%)]", accent: "bg-sky-500", iconTone: "bg-sky-600 text-white shadow-sky-200" },
          { id: "subscriptions", title: "Recurring Spend", value: inr(subscriptionTotal), helper: `${filteredExpenses.filter((expense) => expense.isSubscription).length} subscriptions in view`, meta: "Recurring", icon: FiRepeat, card: "border-violet-200 bg-[linear-gradient(135deg,#F5F3FF_0%,#FFFFFF_58%,#EDE9FE_100%)]", accent: "bg-violet-500", iconTone: "bg-violet-600 text-white shadow-violet-200" },
        ].map(({ id, title, value, helper, meta, icon: Icon, card, accent, iconTone }) => (
          <button key={id} type="button" onClick={() => setActiveCardModal(id)} className={`group relative min-h-[148px] overflow-hidden rounded-2xl border p-4 text-left shadow-[0_12px_30px_rgba(15,23,42,0.08)] transition hover:-translate-y-1 hover:shadow-[0_18px_38px_rgba(15,23,42,0.14)] ${card}`}>
            <span className={`absolute inset-x-0 top-0 h-1 ${accent}`} aria-hidden="true" />
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <span className="inline-flex rounded-full bg-white/80 px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-slate-500 shadow-sm">{meta}</span>
                <p className="mt-3 text-sm font-black text-slate-600">{title}</p>
                <p className="num-tabular mt-1 break-words text-[26px] font-black leading-tight text-slate-950">{value}</p>
              </div>
              <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-2xl shadow-lg ${iconTone}`}><Icon size={20} aria-hidden="true" /></span>
            </div>
            <div className="mt-4 flex items-center justify-between gap-3">
              <p className="min-w-0 truncate text-xs font-bold text-slate-500">{helper}</p>
              <span className="shrink-0 text-[10px] font-black uppercase text-violet-700 opacity-0 transition group-hover:opacity-100">Details</span>
            </div>
          </button>
        ))}
      </div>

      <ExpenseExtractionPanel onApproved={fetchExpenses} />

      <FilterBar searchTerm={searchTerm} onSearchChange={setSearchTerm} searchPlaceholder="Search by category, type, date, or description...">
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={dateFilterMode} onChange={(event) => { setDateFilterMode(event.target.value); setDateFilterValue(""); setDateRangeStart(""); setDateRangeEnd(""); }}>
          <option value="all">All Expense Dates</option>
          <option value="day">Expense Day</option>
          <option value="month">Expense Month</option>
          <option value="year">Expense Year</option>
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

        <select value={selectedType} onChange={(event) => setSelectedType(event.target.value)} className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700">
          <option value="all">All Types</option>
          <option value="Direct">Direct Expense</option>
          <option value="Indirect">Indirect Expense</option>
        </select>

        <select value={selectedCategory} onChange={(event) => setSelectedCategory(event.target.value)} className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700">
          <option value="all">All Categories</option>
          {categories.map((cat) => <option key={cat} value={cat}>{cat}</option>)}
        </select>

        {isFiltered && (
          <button onClick={handleResetFilters} className="flex h-11 items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3 text-sm font-bold text-rose-700 transition hover:bg-rose-100" title="Reset all filters">
            <FiX size={14} /> Clear
          </button>
        )}
      </FilterBar>

      <DataTable scroll={false}>
          <table className="w-full table-fixed text-left text-sm">
            <thead className="sticky top-0 z-10 bg-[#F0F1F6] text-xs uppercase tracking-wider text-[#555B69]">
              <tr>
                <th className="w-[24%] px-4 py-3">Expense</th>
                <th className="w-[18%] px-4 py-3">Classification</th>
                <th className="w-[17%] px-4 py-3">Date</th>
                <th className="w-[17%] px-4 py-3 text-right">Amount</th>
                <th className="w-[14%] px-4 py-3">Source</th>
                <th className="w-[10%] px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {paginatedExpenses.length ? paginatedExpenses.map((expense) => (
                <tr key={expense.id} className="transition-colors hover:bg-rose-50/35">
                  <td className="px-4 py-4 align-top">
                    <div className="flex items-start gap-3">
                      <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-rose-50 text-rose-700"><FiTag size={16} /></span>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-black text-slate-950">{expense.category || "Uncategorized"}</p>
                        <p className="mt-1 line-clamp-2 text-xs font-semibold leading-5 text-slate-500">{expense.description || "No description recorded"}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${
                      expense.expenseType === "Direct"
                        ? "bg-amber-50 text-amber-700"
                        : "bg-sky-50 text-sky-700"
                    }`}>
                      {expense.expenseType || "Indirect"} Expense
                    </span>
                    {expense.isSubscription && (
                      <span className="mt-2 inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[10px] font-extrabold text-indigo-700">
                        <FiRepeat size={10} /> Recurring
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-4 align-top">
                    <p className="text-xs font-bold text-slate-500">Spent on</p>
                    <p className="mt-1 text-sm font-black text-slate-900">{formatDate(expense.expenseDate)}</p>
                    {expense.isSubscription && <p className="mt-2 text-xs font-semibold text-indigo-700">Expires {formatDate(expense.expiryDate)}</p>}
                  </td>
                  <td className="num-tabular px-4 py-4 align-top text-right">
                    <p className="text-base font-black text-slate-950">{inr(expense.amount)}</p>
                    <p className="mt-1 text-[10px] font-black uppercase text-slate-400">{expense.currency || "INR"}</p>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <p className="truncate text-xs font-bold text-slate-500">{expense.projectReference || expense.source || "Manual entry"}</p>
                    <p className="mt-1 text-[10px] font-black uppercase text-slate-400">{expense.createdAt ? `Added ${formatDate(expense.createdAt)}` : "Ledger record"}</p>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <div className="flex justify-end gap-1.5">
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-sky-50 hover:text-sky-700" onClick={() => setViewExpense(expense)} title="View expense" aria-label={`View ${expense.category} expense`}><FiEye /></button>
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-[var(--purple-100)] hover:text-[var(--purple-700)]" onClick={() => { setEditingExpense(expense); setFormOpen(true); }} title="Edit expense"><FiEdit2 /></button>
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-700" onClick={() => { setDeleteTarget(expense); setDeleteReason(""); }} aria-label={`Delete ${expense.category} expense`} title="Delete"><FiTrash2 /></button>
                    </div>
                  </td>
                </tr>
              )) : (
                <tr><td colSpan="6" className="p-6"><EmptyState title="No expenses found" description="Record an expense or adjust your search/date filters." /></td></tr>
              )}
            </tbody>
          </table>
          <Pagination
            currentPage={currentPage}
            totalItems={filteredExpenses.length}
            pageSize={pageSize}
            onPageChange={setCurrentPage}
            onPageSizeChange={setPageSize}
          />
      </DataTable>

      {/* Card Detail Popup Modal */}
      <Modal
        isOpen={!!activeCardModal}
        onClose={() => setActiveCardModal(null)}
        title={
          activeCardModal === 'total' ? 'All Recorded Expenses' :
          activeCardModal === 'direct' ? 'Direct Expenses Breakdown' :
          activeCardModal === 'indirect' ? 'Indirect Expenses Breakdown' :
          'Recurring Expense Breakdown'
        }
      >
        {activeCardModal && (
          <div className="space-y-4">
            <div className="rounded-xl bg-[#F8F9FC] p-4 border border-[#D9DCE6] flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                  {activeCardModal === 'total' && 'Total Expense Amount'}
                  {activeCardModal === 'direct' && 'Direct Attributable Expenses'}
                  {activeCardModal === 'indirect' && 'Indirect Operating & Overhead Costs'}
                  {activeCardModal === 'subscriptions' && 'Recurring Subscription Spend'}
                </p>
                <p className="text-2xl font-extrabold text-slate-950 mt-1">
                  {activeCardModal === 'total' && inr(total)}
                  {activeCardModal === 'direct' && inr(directTotal)}
                  {activeCardModal === 'indirect' && inr(indirectTotal)}
                  {activeCardModal === 'subscriptions' && inr(subscriptionTotal)}
                </p>
              </div>
              <div className="text-right">
                <span className="inline-flex items-center rounded-full bg-rose-100 px-3 py-1 text-xs font-extrabold text-rose-700">
                  {getBreakdown().length} records
                </span>
              </div>
            </div>

            <div className="max-h-96 overflow-y-auto rounded-xl border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-[#F0F1F6] text-slate-600 font-bold uppercase tracking-wider">
                  <tr>
                    <th className="p-3">Date</th>
                    <th className="p-3">Category</th>
                    <th className="p-3">Type</th>
                    <th className="p-3">Description</th>
                    <th className="p-3 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {getBreakdown().map((exp) => (
                    <tr key={exp.id} className="hover:bg-slate-50">
                      <td className="p-3 font-semibold text-slate-800">{exp.expenseDate}</td>
                      <td className="p-3 font-bold text-slate-900">{exp.category}</td>
                      <td className="p-3">
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${exp.expenseType === 'Direct' ? 'bg-amber-100 text-amber-800' : 'bg-sky-100 text-sky-800'}`}>
                          {exp.expenseType || 'Indirect'}
                        </span>
                      </td>
                      <td className="p-3 text-slate-600 max-w-xs truncate">{exp.description || 'N/A'}</td>
                      <td className="p-3 text-right font-bold text-rose-700">{inr(exp.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex justify-end pt-2">
              <ActionButton variant="secondary" onClick={() => setActiveCardModal(null)}>
                Close
              </ActionButton>
            </div>
          </div>
        )}
      </Modal>

      <Modal isOpen={formOpen} onClose={() => setFormOpen(false)} title={editingExpense ? "Edit expense" : "Record expense"}>
        <ExpenseForm initialData={editingExpense} onSubmit={handleSave} onCancel={() => setFormOpen(false)} />
      </Modal>

      <Modal isOpen={!!viewExpense} onClose={() => setViewExpense(null)} title="Expense details">
        {viewExpense && (
          <div className="space-y-4">
            <div className="rounded-2xl border border-rose-100 bg-rose-50 p-4">
              <p className="text-xs font-black uppercase tracking-wide text-rose-700">Expense record</p>
              <h3 className="mt-2 text-xl font-black text-slate-950">{viewExpense.category || "Uncategorized"}</h3>
              <p className="mt-1 text-sm font-semibold text-slate-600">{viewExpense.description || "No description recorded"}</p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl border border-slate-200 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Amount</p><p className="mt-1 text-lg font-black text-slate-950">{inr(viewExpense.amount)}</p></div>
              <div className="rounded-xl border border-slate-200 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Expense date</p><p className="mt-1 text-lg font-black text-slate-950">{formatDate(viewExpense.expenseDate)}</p></div>
              <div className="rounded-xl border border-slate-200 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Type</p><p className="mt-1 text-lg font-black text-slate-950">{viewExpense.expenseType || "Indirect"} Expense</p></div>
              <div className="rounded-xl border border-slate-200 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Source</p><p className="mt-1 text-lg font-black text-slate-950">{viewExpense.projectReference || viewExpense.source || "Manual entry"}</p></div>
              <div className="rounded-xl border border-slate-200 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Recurring</p><p className="mt-1 text-lg font-black text-slate-950">{viewExpense.isSubscription ? "Yes" : "No"}</p></div>
              <div className="rounded-xl border border-slate-200 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Expiry date</p><p className="mt-1 text-lg font-black text-slate-950">{formatDate(viewExpense.expiryDate)}</p></div>
            </div>
            <div className="flex justify-end"><ActionButton variant="secondary" onClick={() => setViewExpense(null)}>Close</ActionButton></div>
          </div>
        )}
      </Modal>

      <Modal isOpen={!!deleteTarget} onClose={() => { if (!deletingExpense) { setDeleteTarget(null); setDeleteReason(""); } }} title="Delete expense">
        <div className="space-y-4">
          <p className="text-sm text-slate-600">Delete this <span className="font-bold text-slate-950">{deleteTarget?.category}</span> expense?</p>
          <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4">
            <p className="text-xs font-black uppercase tracking-wide text-emerald-800">Expense ledger record</p>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              <div className="rounded-xl bg-white/80 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Amount</p><p className="mt-1 text-lg font-black text-slate-950">{deleteTarget ? inr(deleteTarget.amount) : inr(0)}</p></div>
              <div className="rounded-xl bg-white/80 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Type</p><p className="mt-1 text-lg font-black text-slate-950">{deleteTarget?.expenseType || "Expense"}</p></div>
              <div className="rounded-xl bg-white/80 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Date</p><p className="mt-1 text-lg font-black text-slate-950">{deleteTarget?.expenseDate || "Not set"}</p></div>
            </div>
          </div>
          <label className="block">
            <span className="text-xs font-black uppercase tracking-wide text-slate-500">Reason for deletion</span>
            <textarea className="mt-2 min-h-24 w-full rounded-xl border border-slate-200 bg-white p-3 text-sm font-semibold text-slate-700 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100" value={deleteReason} onChange={(event) => setDeleteReason(event.target.value)} placeholder="Enter the reason before deleting this expense record" />
          </label>
        </div>
        <div className="mt-6 flex justify-end gap-3">
          <ActionButton variant="secondary" onClick={() => { setDeleteTarget(null); setDeleteReason(""); }}>Cancel</ActionButton>
          <ActionButton variant="danger" onClick={confirmDelete} disabled={deletingExpense || !deleteReason.trim()}>{deletingExpense ? "Deleting..." : "Delete"}</ActionButton>
        </div>
      </Modal>
    </div>
  );
}
