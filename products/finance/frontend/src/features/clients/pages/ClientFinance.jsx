import React, { useCallback, useEffect, useMemo, useState } from "react";
import { FiBriefcase, FiCalendar, FiDownload, FiEdit2, FiEye, FiFileText, FiPlus, FiTrash2, FiTrendingUp } from "react-icons/fi";
import { getClients, createClient, updateClient, deleteClient } from "../services/clientService";
import Modal from "../../../components/ui/Modal";
import ClientForm from "../components/ClientForm";
import { exportToExcel } from "../../../utils/exportUtils";
import { useToast } from "../../../context/ToastContext";
import PageHeader from "../../../components/ui/PageHeader";
import FilterBar from "../../../components/ui/FilterBar";
import StatusBadge from "../../../components/ui/StatusBadge";
import EmptyState from "../../../components/ui/EmptyState";
import LoadingState from "../../../components/ui/LoadingState";
import ActionButton from "../../../components/ui/ActionButton";
import DataTable from "../../../components/ui/DataTable";
import Pagination from "../../../components/ui/Pagination";
import { useAuth } from "../../../context/AuthContext";

const inr = (value) => `Rs. ${Number(value || 0).toLocaleString("en-IN")}`;
const percent = (value, total) => total > 0 ? Math.round((Number(value || 0) / total) * 100) : 0;
const dateValue = (value) => value ? new Date(value) : null;
const isoDate = (value) => {
  const date = dateValue(value);
  return date && !Number.isNaN(date.getTime()) ? date.toISOString().slice(0, 10) : "";
};
const readableDate = (value) => {
  const date = dateValue(value);
  return date && !Number.isNaN(date.getTime()) ? date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "Not recorded";
};
const monthValue = (value) => isoDate(value).slice(0, 7);
const yearValue = (value) => isoDate(value).slice(0, 4);
const withinDateRange = (date, start, end) => {
  if (!date) return false;
  if (start && date < start) return false;
  if (end && date > end) return false;
  return true;
};
const deleteConnections = (checks = {}) => [
  { label: "Invoices", count: Number(checks.invoiceCount) || 0 },
  { label: "Payments", count: Number(checks.paymentCount) || 0 },
  { label: "Projects", count: Number(checks.projectCount) || 0 },
  { label: "Contracts", count: Number(checks.contractCount) || 0 },
];
const hasDeleteConnections = (checks = {}) => deleteConnections(checks).some((item) => item.count > 0);

export default function ClientFinance() {
  const { user } = useAuth();
  const isAdmin = user?.role === "Admin";
  const { addToast } = useToast();
  const [clients, setClients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [companyFilter, setCompanyFilter] = useState("all");
  const [dateFilterMode, setDateFilterMode] = useState("all");
  const [dateFilterValue, setDateFilterValue] = useState("");
  const [dateRangeStart, setDateRangeStart] = useState("");
  const [dateRangeEnd, setDateRangeEnd] = useState("");
  const [editingClient, setEditingClient] = useState(null);
  const [viewClient, setViewClient] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteReason, setDeleteReason] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [activeCardModal, setActiveCardModal] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const normalizeClient = (client) => ({
    ...client,
    amount: Number(client.amount) || 0,
    status: client.status || "Active",
    createdAt: client.createdAt || client.updatedAt || null,
    finance: {
      billedAmount: Number(client.finance?.billedAmount) || 0,
      collectedAmount: Number(client.finance?.collectedAmount) || 0,
      outstandingAmount: Number(client.finance?.outstandingAmount) || 0,
      invoiceCount: Number(client.finance?.invoiceCount) || 0,
      paidInvoiceCount: Number(client.finance?.paidInvoiceCount) || 0,
      unpaidInvoiceCount: Number(client.finance?.unpaidInvoiceCount) || 0,
      overdueInvoiceCount: Number(client.finance?.overdueInvoiceCount) || 0,
      paymentCount: Number(client.finance?.paymentCount) || 0,
    },
    deletionCheck: {
      invoiceCount: Number(client.deletionCheck?.invoiceCount ?? client.finance?.invoiceCount) || 0,
      paymentCount: Number(client.deletionCheck?.paymentCount ?? client.finance?.paymentCount) || 0,
      projectCount: Number(client.deletionCheck?.projectCount) || 0,
      contractCount: Number(client.deletionCheck?.contractCount) || 0,
    },
  });

  const fetchClients = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getClients();
      setClients(data.map(normalizeClient));
    } catch (err) {
      addToast(err.response?.data?.message || "Failed to load clients", "error");
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => { fetchClients(); }, [fetchClients]);
  useEffect(() => { setCurrentPage(1); }, [companyFilter, dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, searchTerm, statusFilter]);

  const companies = useMemo(() => [...new Set(clients.map((client) => client.company || "Not recorded"))], [clients]);
  const filteredClients = useMemo(() => {
    const term = searchTerm.toLowerCase();
    return clients.filter((client) => {
      const matchesSearch = [client.clientName, client.company, client.email].some((value) => String(value || "").toLowerCase().includes(term));
      const matchesStatus = statusFilter === "all" || client.status === statusFilter;
      const matchesCompany = companyFilter === "all" || (client.company || "Not recorded") === companyFilter;
      const clientDate = isoDate(client.createdAt);
      const matchesDate = dateFilterMode === "all"
        || (dateFilterMode === "day" && clientDate === dateFilterValue)
        || (dateFilterMode === "month" && monthValue(client.createdAt) === dateFilterValue)
        || (dateFilterMode === "year" && yearValue(client.createdAt) === dateFilterValue)
        || (dateFilterMode === "range" && withinDateRange(clientDate, dateRangeStart, dateRangeEnd));
      return matchesSearch && matchesStatus && matchesCompany && matchesDate;
    });
  }, [clients, companyFilter, dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, searchTerm, statusFilter]);

  const paginatedClients = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredClients.slice(start, start + pageSize);
  }, [filteredClients, currentPage, pageSize]);

  const activeClients = filteredClients.filter((client) => client.status === "Active").length;
  const totalContractValue = filteredClients.reduce((sum, client) => sum + client.amount, 0);
  const totalBilled = filteredClients.reduce((sum, client) => sum + client.finance.billedAmount, 0);
  const totalCollected = filteredClients.reduce((sum, client) => sum + client.finance.collectedAmount, 0);
  const totalOutstanding = filteredClients.reduce((sum, client) => sum + client.finance.outstandingAmount, 0);
  const totalUnbilledContract = filteredClients.reduce((sum, client) => sum + Math.max(0, client.amount - client.finance.billedAmount), 0);
  const billingProgress = percent(totalBilled, totalContractValue);
  const collectionProgress = percent(totalCollected, totalBilled);

  const cardModalConfig = {
    total_clients: { label: "Total clients", amountLabel: "Contract", records: filteredClients },
    contract_value: { label: "Contract value", amountLabel: "Contract", records: filteredClients },
    total_billed: { label: "Invoiced amount", amountLabel: "Invoiced", records: filteredClients.filter((client) => client.finance.billedAmount > 0) },
    total_collected: { label: "Collected amount", amountLabel: "Collected", records: filteredClients.filter((client) => client.finance.collectedAmount > 0) },
    unbilled_contract: { label: "Yet to invoice", amountLabel: "Yet to invoice", records: filteredClients.filter((client) => Math.max(0, client.amount - client.finance.billedAmount) > 0) },
  };

  const handleSave = async (payload) => {
    if (editingClient) {
      await updateClient(editingClient.id, payload);
      addToast("Client updated successfully", "success");
    } else {
      await createClient(payload);
      addToast("Client added successfully", "success");
    }
    setFormOpen(false);
    setEditingClient(null);
    fetchClients();
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    if (!isAdmin) {
      addToast("Only an Admin can delete client records.", "error");
      return;
    }
    if (hasDeleteConnections(deleteTarget.deletionCheck)) {
      addToast("This client has connected financial records and cannot be deleted.", "error");
      return;
    }
    if (!deleteReason.trim()) {
      addToast("Please enter a deletion reason.", "error");
      return;
    }
    await deleteClient(deleteTarget.id, deleteReason.trim());
    addToast("Client deleted successfully", "success");
    setDeleteTarget(null);
    setDeleteReason("");
    fetchClients();
  };

  if (loading) return <LoadingState text="Loading client finance..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        tone="amber"
        eyebrow="Client Finance"
        title="Client Accounts"
        description="Review client accounts by project contract value, billed, collected, and unbilled balance."
        actions={
          <>
            <ActionButton variant="secondary" icon={FiDownload} onClick={() => exportToExcel(filteredClients.map(({ finance, ...rest }) => rest), "Clients_Export")}>Export</ActionButton>
            <ActionButton icon={FiPlus} onClick={() => { setEditingClient(null); setFormOpen(true); }}>Add Client</ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-5">
        {[
          { id: "total_clients", title: "Total Clients", value: filteredClients.length, helper: `${activeClients} active in current view`, meta: "Client base", icon: FiBriefcase, card: "border-sky-200 bg-[linear-gradient(135deg,#EFF8FF_0%,#FFFFFF_58%,#DBEAFE_100%)]", accent: "bg-sky-500", iconTone: "bg-sky-600 text-white shadow-sky-200" },
          { id: "contract_value", title: "Contract Value", value: inr(totalContractValue), helper: "Agreed project budget", meta: "Agreement", icon: FiBriefcase, card: "border-violet-200 bg-[linear-gradient(135deg,#F5F3FF_0%,#FFFFFF_58%,#EDE9FE_100%)]", accent: "bg-violet-500", iconTone: "bg-violet-600 text-white shadow-violet-200" },
          { id: "total_billed", title: "Invoiced Amount", value: inr(totalBilled), helper: `${billingProgress}% of contract value`, meta: "Already billed", icon: FiFileText, card: "border-cyan-200 bg-[linear-gradient(135deg,#ECFEFF_0%,#FFFFFF_58%,#CFFAFE_100%)]", accent: "bg-cyan-500", iconTone: "bg-cyan-600 text-white shadow-cyan-200" },
          { id: "total_collected", title: "Collected Amount", value: inr(totalCollected), helper: `${collectionProgress}% of invoiced amount`, meta: "Received", icon: FiTrendingUp, card: "border-emerald-200 bg-[linear-gradient(135deg,#ECFDF5_0%,#FFFFFF_58%,#D1FAE5_100%)]", accent: "bg-emerald-500", iconTone: "bg-emerald-600 text-white shadow-emerald-200" },
          { id: "unbilled_contract", title: "Yet To Invoice", value: inr(totalUnbilledContract), helper: "Contract value not invoiced yet", meta: "Pending invoice", icon: FiBriefcase, card: "border-amber-200 bg-[linear-gradient(135deg,#FFFBEB_0%,#FFFFFF_58%,#FEF3C7_100%)]", accent: "bg-amber-500", iconTone: "bg-amber-500 text-white shadow-amber-200" },
        ].map(({ id, title, value, helper, meta, icon: Icon, card, accent, iconTone }) => (
          <button key={id} type="button" onClick={() => setActiveCardModal(id)} className={`group relative flex h-full min-h-[148px] min-w-0 flex-col overflow-hidden rounded-2xl border p-4 text-left shadow-[0_12px_30px_rgba(15,23,42,0.08)] transition hover:-translate-y-1 hover:shadow-[0_18px_38px_rgba(15,23,42,0.14)] ${card}`}>
            <span className={`absolute inset-x-0 top-0 h-1 ${accent}`} aria-hidden="true" />
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <span className="inline-flex rounded-full bg-white/80 px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-slate-500 shadow-sm">{meta}</span>
                <p className="mt-3 text-sm font-black text-slate-600">{title}</p>
                <p className="num-tabular mt-1 break-words text-[26px] font-black leading-tight text-slate-950">{value}</p>
              </div>
              <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-2xl shadow-lg ${iconTone}`}><Icon size={20} aria-hidden="true" /></span>
            </div>
            <div className="mt-auto flex min-h-8 items-end justify-between gap-3 pt-4">
              <p className="min-w-0 break-words text-xs font-bold leading-4 text-slate-500">{helper}</p>
              <span className="shrink-0 text-[10px] font-black uppercase text-violet-700 opacity-0 transition group-hover:opacity-100">Details</span>
            </div>
          </button>
        ))}
      </div>

      <FilterBar searchTerm={searchTerm} onSearchChange={setSearchTerm} searchPlaceholder="Search clients by name, company, email...">
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
          <option value="all">All Status</option>
          <option value="Active">Active</option>
          <option value="Inactive">Inactive</option>
        </select>
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={companyFilter} onChange={(event) => setCompanyFilter(event.target.value)}>
          <option value="all">All Companies</option>
          {companies.map((company) => <option key={company} value={company}>{company}</option>)}
        </select>
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={dateFilterMode} onChange={(event) => { setDateFilterMode(event.target.value); setDateFilterValue(""); setDateRangeStart(""); setDateRangeEnd(""); }}>
          <option value="all">All Added Dates</option>
          <option value="day">Added Day</option>
          <option value="month">Added Month</option>
          <option value="year">Added Year</option>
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
      </FilterBar>

      <DataTable scroll={false}>
        <table className="w-full table-fixed text-left text-sm">
          <thead className="sticky top-0 z-10 bg-[#F0F1F6] text-xs uppercase tracking-wider text-[#555B69]">
            <tr>
              <th className="w-[30%] px-4 py-3">Client details</th>
              <th className="w-[30%] px-4 py-3">Financial position</th>
              <th className="w-[18%] px-4 py-3">Invoices</th>
              <th className="w-[12%] px-4 py-3">Status</th>
              <th className="w-[10%] px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {paginatedClients.length ? paginatedClients.map((client) => {
              const unbilledContract = Math.max(0, client.amount - client.finance.billedAmount);
              return (
                <tr key={client.id} className="transition-colors hover:bg-[var(--accent-100)]/35">
                  <td className="px-4 py-4 align-top">
                    <div className="min-w-0 rounded-xl bg-slate-50/80 p-3">
                      <p className="break-words text-base font-black text-slate-950">{client.clientName}</p>
                      <p className="mt-1 break-words text-xs font-semibold text-slate-600">{client.email}</p>
                      <div className="mt-2 flex min-w-0 flex-wrap items-center gap-2">
                        <p className="inline-flex min-w-0 max-w-full rounded-lg bg-white px-2 py-1 text-xs font-bold text-slate-600"><span className="truncate">{client.company || "Company not recorded"}</span></p>
                        <p className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-sky-50 px-2 py-1 text-xs font-bold text-sky-700"><FiCalendar size={12} aria-hidden="true" /> Added {readableDate(client.createdAt)}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <div className="min-w-0 rounded-xl bg-cyan-50/70 p-3">
                      <div className="grid min-w-0 grid-cols-2 items-start gap-x-4 gap-y-3 text-xs font-semibold text-slate-600">
                        <span className="flex min-w-0 flex-col gap-1">Contract value <strong className="num-tabular break-words text-sm leading-5 text-slate-900">{inr(client.amount)}</strong></span>
                        <span className="flex min-w-0 flex-col gap-1">Invoiced <strong className="num-tabular break-words text-sm leading-5 text-cyan-800">{inr(client.finance.billedAmount)}</strong></span>
                        <span className="flex min-w-0 flex-col gap-1">Yet to invoice <strong className="num-tabular break-words text-sm leading-5 text-amber-700">{inr(unbilledContract)}</strong></span>
                        <span className="flex min-w-0 flex-col gap-1">Outstanding <strong className="num-tabular break-words text-sm leading-5 text-rose-700">{inr(client.finance.outstandingAmount)}</strong></span>
                      </div>
                      <div className="mt-3">
                        <div className="grid grid-cols-2 gap-2 text-[11px] font-black uppercase leading-4 tracking-wide text-slate-500">
                          <span>{percent(client.finance.billedAmount, client.amount)}% invoiced</span>
                          <span className="text-right">{percent(client.finance.collectedAmount, client.finance.billedAmount)}% collected</span>
                        </div>
                        <div className="mt-1 h-2 overflow-hidden rounded-full bg-white">
                          <div className="h-full rounded-full bg-cyan-500" style={{ width: `${Math.min(100, percent(client.finance.billedAmount, client.amount))}%` }} />
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <div className="min-w-0 rounded-xl bg-violet-50/80 p-3 text-xs font-semibold text-slate-600">
                      <div className="grid grid-cols-2 items-start gap-x-3 gap-y-2">
                        <p className="min-w-0 leading-4"><strong className="num-tabular block text-sm leading-5 text-slate-950">{client.finance.invoiceCount}</strong> total invoices</p>
                        <p className="min-w-0 leading-4"><strong className="num-tabular block text-sm leading-5 text-slate-950">{client.finance.paidInvoiceCount}</strong> paid</p>
                        <p className="min-w-0 leading-4"><strong className="num-tabular block text-sm leading-5 text-slate-700">{client.finance.unpaidInvoiceCount}</strong> open</p>
                        <p className="min-w-0 leading-4 text-rose-700"><strong className="num-tabular block text-sm leading-5">{client.finance.overdueInvoiceCount}</strong> overdue</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top"><div className="flex min-h-10 items-start"><StatusBadge status={client.status} /></div></td>
                  <td className="px-4 py-4 align-top">
                    <div className="flex items-center justify-end gap-2">
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-sky-50 hover:text-sky-700" onClick={() => setViewClient(client)} title="View"><FiEye /></button>
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-[var(--purple-100)] hover:text-[var(--purple-700)]" onClick={() => { setEditingClient(client); setFormOpen(true); }} title="Edit"><FiEdit2 /></button>
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-700" onClick={() => { setDeleteTarget(client); setDeleteReason(""); }} title={isAdmin ? "Delete" : "Admin permission required"}><FiTrash2 /></button>
                    </div>
                  </td>
                </tr>
              );
            }) : (
              <tr><td colSpan="5" className="p-6"><EmptyState title="No clients found" description="Add a client or adjust your filters to see results." /></td></tr>
            )}
          </tbody>
        </table>
        <Pagination currentPage={currentPage} totalItems={filteredClients.length} pageSize={pageSize} onPageChange={setCurrentPage} onPageSizeChange={setPageSize} />
      </DataTable>

      <Modal isOpen={!!activeCardModal} onClose={() => setActiveCardModal(null)} title="Client card details">
        {activeCardModal && (() => {
          const activeCard = cardModalConfig[activeCardModal];
          const records = activeCard.records;
          const modalContract = records.reduce((sum, client) => sum + client.amount, 0);
          const modalInvoiced = records.reduce((sum, client) => sum + client.finance.billedAmount, 0);
          const modalCollected = records.reduce((sum, client) => sum + client.finance.collectedAmount, 0);
          const modalOutstanding = records.reduce((sum, client) => sum + client.finance.outstandingAmount, 0);
          const modalYetToInvoice = records.reduce((sum, client) => sum + Math.max(0, client.amount - client.finance.billedAmount), 0);
          return (
            <div className="space-y-4">
              <div className="rounded-2xl border border-[#D9DCE6] bg-[#F8F9FC] p-4">
                <p className="text-xs font-black uppercase tracking-wider text-slate-500">{activeCard.label}</p>
                <div className="mt-3 grid gap-3 sm:grid-cols-3">
                  <div className="rounded-xl bg-white p-3 shadow-sm">
                    <p className="text-[11px] font-black uppercase text-slate-500">Matching clients</p>
                    <p className="mt-1 text-xl font-black text-slate-950">{records.length}</p>
                  </div>
                  <div className="rounded-xl bg-white p-3 shadow-sm">
                    <p className="text-[11px] font-black uppercase text-cyan-700">Invoiced</p>
                    <p className="num-tabular mt-1 text-xl font-black text-slate-950">{inr(modalInvoiced)}</p>
                  </div>
                  <div className="rounded-xl bg-white p-3 shadow-sm">
                    <p className="text-[11px] font-black uppercase text-amber-700">Yet to invoice</p>
                    <p className="num-tabular mt-1 text-xl font-black text-slate-950">{inr(modalYetToInvoice)}</p>
                  </div>
                </div>
                <div className="mt-3 grid gap-3 sm:grid-cols-3">
                  <div className="rounded-xl bg-violet-50 p-3"><p className="text-[11px] font-black uppercase text-violet-700">Contract value</p><p className="num-tabular mt-1 text-lg font-black text-slate-950">{inr(modalContract)}</p></div>
                  <div className="rounded-xl bg-emerald-50 p-3"><p className="text-[11px] font-black uppercase text-emerald-700">Collected</p><p className="num-tabular mt-1 text-lg font-black text-emerald-700">{inr(modalCollected)}</p></div>
                  <div className="rounded-xl bg-rose-50 p-3"><p className="text-[11px] font-black uppercase text-rose-700">Outstanding</p><p className="num-tabular mt-1 text-lg font-black text-rose-700">{inr(modalOutstanding)}</p></div>
                </div>
              </div>
              <div className="max-h-[28rem] overflow-y-auto rounded-xl border border-slate-200">
                <table className="w-full min-w-[780px] text-left text-xs">
                  <thead className="sticky top-0 bg-[#F0F1F6] font-bold uppercase tracking-wider text-slate-600">
                    <tr>
                      <th className="p-3">Client</th>
                      <th className="p-3">Added date</th>
                      <th className="p-3 text-right">Contract</th>
                      <th className="p-3 text-right">Invoiced</th>
                      <th className="p-3 text-right">Yet to invoice</th>
                      <th className="p-3 text-right">Collected</th>
                      <th className="p-3 text-right">Outstanding</th>
                      <th className="p-3 text-center">Invoices</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {records.length ? records.map((client) => {
                      const yetToInvoice = Math.max(0, client.amount - client.finance.billedAmount);
                      return (
                        <tr key={client.id} className="hover:bg-slate-50">
                          <td className="p-3"><p className="font-bold text-slate-900">{client.clientName}</p><p className="text-[11px] text-slate-500">{client.company || "Company not recorded"}</p></td>
                          <td className="p-3 font-semibold text-slate-600">{readableDate(client.createdAt)}</td>
                          <td className="p-3 text-right font-bold text-slate-900">{inr(client.amount)}</td>
                          <td className="p-3 text-right font-bold text-cyan-800">{inr(client.finance.billedAmount)}</td>
                          <td className="p-3 text-right font-bold text-amber-700">{inr(yetToInvoice)}</td>
                          <td className="p-3 text-right font-bold text-emerald-700">{inr(client.finance.collectedAmount)}</td>
                          <td className="p-3 text-right font-bold text-rose-700">{inr(client.finance.outstandingAmount)}</td>
                          <td className="p-3 text-center font-bold text-slate-700">{client.finance.invoiceCount} total / {client.finance.overdueInvoiceCount} overdue</td>
                        </tr>
                      );
                    }) : (
                      <tr><td colSpan="8" className="p-6 text-center text-sm font-bold text-slate-500">No records available for this card with the current filters.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
              <div className="flex justify-end pt-2"><ActionButton variant="secondary" onClick={() => setActiveCardModal(null)}>Close</ActionButton></div>
            </div>
          );
        })()}
      </Modal>

      <Modal isOpen={!!viewClient} onClose={() => setViewClient(null)} title="Client details">
        {viewClient && (
          <div className="space-y-4">
            <div className="rounded-2xl bg-slate-50 p-4">
              <p className="text-xl font-black text-slate-950">{viewClient.clientName}</p>
              <p className="mt-1 text-sm font-semibold text-slate-600">{viewClient.company || "Company not recorded"}</p>
              <p className="mt-1 text-sm text-slate-500">{viewClient.email}</p>
              <p className="mt-3 inline-flex items-center gap-2 rounded-xl bg-white px-3 py-2 text-xs font-black text-sky-700"><FiCalendar aria-hidden="true" /> Added {readableDate(viewClient.createdAt)}</p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl bg-violet-50 p-3"><p className="text-xs font-black uppercase text-violet-700">Contract value</p><p className="num-tabular mt-1 text-lg font-black text-slate-950">{inr(viewClient.amount)}</p></div>
              <div className="rounded-xl bg-cyan-50 p-3"><p className="text-xs font-black uppercase text-cyan-700">Invoiced</p><p className="num-tabular mt-1 text-lg font-black text-slate-950">{inr(viewClient.finance.billedAmount)}</p></div>
              <div className="rounded-xl bg-amber-50 p-3"><p className="text-xs font-black uppercase text-amber-700">Yet to invoice</p><p className="num-tabular mt-1 text-lg font-black text-amber-700">{inr(Math.max(0, viewClient.amount - viewClient.finance.billedAmount))}</p></div>
              <div className="rounded-xl bg-emerald-50 p-3"><p className="text-xs font-black uppercase text-emerald-700">Collected</p><p className="num-tabular mt-1 text-lg font-black text-emerald-700">{inr(viewClient.finance.collectedAmount)}</p></div>
              <div className="rounded-xl bg-rose-50 p-3"><p className="text-xs font-black uppercase text-rose-700">Outstanding</p><p className="num-tabular mt-1 text-lg font-black text-rose-700">{inr(viewClient.finance.outstandingAmount)}</p></div>
              <div className="rounded-xl bg-slate-50 p-3"><p className="text-xs font-black uppercase text-slate-500">Invoice progress</p><p className="mt-1 text-sm font-black text-slate-900">{percent(viewClient.finance.billedAmount, viewClient.amount)}% of contract invoiced</p></div>
            </div>
            <div className="rounded-xl bg-violet-50/70 p-3 text-sm font-semibold text-slate-700">
              {viewClient.finance.invoiceCount} invoices: {viewClient.finance.paidInvoiceCount} paid, {viewClient.finance.unpaidInvoiceCount} open, {viewClient.finance.overdueInvoiceCount} overdue.
            </div>
            <div className="flex justify-end"><ActionButton variant="secondary" onClick={() => setViewClient(null)}>Close</ActionButton></div>
          </div>
        )}
      </Modal>

      <Modal isOpen={formOpen} onClose={() => setFormOpen(false)} title={editingClient ? "Edit Client" : "Add Client"}>
        <ClientForm initialData={editingClient} onSubmit={handleSave} onCancel={() => setFormOpen(false)} />
      </Modal>

      <Modal isOpen={!!deleteTarget} onClose={() => { setDeleteTarget(null); setDeleteReason(""); }} title="Delete Client">
        <div className="space-y-4">
          <p className="text-sm text-slate-600">Delete <span className="font-bold text-slate-950">{deleteTarget?.clientName}</span>? This action cannot be undone.</p>
          {!isAdmin && (
            <p className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">Only an Admin can delete client records.</p>
          )}
          <div className={`rounded-2xl border p-4 ${hasDeleteConnections(deleteTarget?.deletionCheck) ? "border-amber-200 bg-amber-50" : "border-emerald-200 bg-emerald-50"}`}>
            <p className={`text-xs font-black uppercase tracking-wide ${hasDeleteConnections(deleteTarget?.deletionCheck) ? "text-amber-800" : "text-emerald-800"}`}>
              {hasDeleteConnections(deleteTarget?.deletionCheck) ? "Connected records found" : "No connected financial records"}
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-4">
              {deleteConnections(deleteTarget?.deletionCheck).map((item) => (
                <div key={item.label} className="rounded-xl bg-white/80 p-3">
                  <p className="text-[11px] font-black uppercase text-slate-500">{item.label}</p>
                  <p className="mt-1 text-lg font-black text-slate-950">{item.count}</p>
                </div>
              ))}
            </div>
            {hasDeleteConnections(deleteTarget?.deletionCheck) && (
              <p className="mt-3 text-xs font-bold text-amber-800">Deletion is blocked because this client is connected with financial, project, or contract history.</p>
            )}
          </div>
          <label className="block">
            <span className="text-xs font-black uppercase tracking-wide text-slate-500">Reason for deletion</span>
            <textarea
              className="mt-2 min-h-24 w-full rounded-xl border border-slate-200 bg-white p-3 text-sm font-semibold text-slate-700 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100"
              value={deleteReason}
              onChange={(event) => setDeleteReason(event.target.value)}
              placeholder="Enter the reason before deleting this client record"
            />
          </label>
        </div>
        <div className="mt-6 flex justify-end gap-3">
          <ActionButton variant="secondary" onClick={() => { setDeleteTarget(null); setDeleteReason(""); }}>Cancel</ActionButton>
          <ActionButton variant="danger" onClick={confirmDelete} disabled={!isAdmin || hasDeleteConnections(deleteTarget?.deletionCheck) || !deleteReason.trim()}>Delete</ActionButton>
        </div>
      </Modal>
    </div>
  );
}
