import React, { useCallback, useEffect, useMemo, useState } from "react";
import { FiCalendar, FiCreditCard, FiDownload, FiEdit2, FiEye, FiFileText, FiPlus, FiTrash2, FiTrendingUp } from "react-icons/fi";
import { getInvoices, createInvoice, updateInvoice, deleteInvoice } from "../services/invoiceService";
import InvoiceForm from "../components/InvoiceForm";
import Modal from "../../../components/ui/Modal";
import { exportInvoicePDF, exportToExcel } from "../../../utils/exportUtils";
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
import { useSearchParams } from "react-router-dom";
import PaymentModalContent from "../../payments/components/PaymentModalContent";
import { getInvoicePayments, recordInvoicePayment, reversePayment } from "../../payments/services/paymentService";
import { getCompanyProfile } from "../../settings/services/settingsService";

const inr = (value) => `Rs. ${Number(value || 0).toLocaleString("en-IN")}`;
const formatDate = (value) => value ? new Date(value).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "Not set";
const isoDate = (value) => {
  const date = value ? new Date(value) : null;
  return date && !Number.isNaN(date.getTime()) ? date.toISOString().slice(0, 10) : "";
};
const monthValue = (value) => isoDate(value).slice(0, 7);
const yearValue = (value) => isoDate(value).slice(0, 4);
const withinDateRange = (date, start, end) => {
  if (!date) return false;
  if (start && date < start) return false;
  if (end && date > end) return false;
  return true;
};
const INVOICE_STATUSES = ["Paid", "Partial", "Unpaid", "Overdue", "Pending"];

export default function InvoiceList() {
  const [searchParams] = useSearchParams();
  const { user } = useAuth();
  const isAdmin = user?.role === "Admin";
  const studentsModuleEnabled = user?.studentsModuleEnabled === true;
  const { addToast } = useToast();
  const [invoices, setInvoices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [recipientFilter, setRecipientFilter] = useState("All");
  const [dateFilterMode, setDateFilterMode] = useState("all");
  const [dateFilterValue, setDateFilterValue] = useState("");
  const [dateRangeStart, setDateRangeStart] = useState("");
  const [dateRangeEnd, setDateRangeEnd] = useState("");
  const [editingInvoice, setEditingInvoice] = useState(null);
  const [prefillInvoice, setPrefillInvoice] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteReason, setDeleteReason] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [previewInvoice, setPreviewInvoice] = useState(null);
  const [paymentTarget, setPaymentTarget] = useState(null);
  const [activeCardModal, setActiveCardModal] = useState(null);

  // Pagination states
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const normalizeInvoice = (invoice) => ({
    ...invoice,
    amount: Number(invoice.amount) || 0,
    clientName: invoice.clientName || invoice.clientCompany || "Client not recorded",
    description: invoice.items?.[0]?.description
      ? `${invoice.items[0].description}${invoice.items.length > 1 ? ` +${invoice.items.length - 1} more` : ""}`
      : "Item details unavailable (legacy invoice)",
    paymentStatus: invoice.paymentStatus || "Unpaid",
    invoiceStatus: invoice.invoiceStatus || "Sent",
    currency: invoice.currency || "INR",
    recipientType: studentsModuleEnabled ? (invoice.recipientType || (invoice.studentId ? "student" : invoice.clientId ? "client" : "unlinked")) : (invoice.clientId || invoice.studentId ? "client" : "unlinked"),
    paidAmount: Number(invoice.paidAmount) || 0,
    balanceDue: Number(invoice.balanceDue ?? invoice.amount) || 0,
  });

  const fetchInvoices = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getInvoices();
      setInvoices(data.map(normalizeInvoice));
    } catch (err) {
      addToast(err.response?.data?.message || "Failed to load invoices", "error");
    } finally {
      setLoading(false);
    }
  }, [addToast, studentsModuleEnabled]);

  useEffect(() => { fetchInvoices(); }, [fetchInvoices]);
  useEffect(() => {
    const requestedStatus = searchParams.get("status");
    if (requestedStatus && INVOICE_STATUSES.includes(requestedStatus)) setStatusFilter(requestedStatus);
  }, [searchParams]);

  // Reset pagination when filters change
  useEffect(() => {
    setCurrentPage(1);
  }, [dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, recipientFilter, searchTerm, statusFilter]);

  const filteredInvoices = useMemo(() => {
    const term = searchTerm.toLowerCase();
    return invoices.filter((invoice) => {
      const matchesSearch = [invoice.invoiceNumber, invoice.clientName, invoice.description].some((value) => String(value || "").toLowerCase().includes(term));
      const matchesStatus = statusFilter === "All" || invoice.paymentStatus === statusFilter || (statusFilter === "Pending" && invoice.paymentStatus === "Unpaid");
      const matchesRecipient = recipientFilter === "All" || invoice.recipientType === recipientFilter;
      const invoiceDate = isoDate(invoice.issueDate || invoice.createdAt);
      const matchesDate = dateFilterMode === "all"
        || (dateFilterMode === "day" && invoiceDate === dateFilterValue)
        || (dateFilterMode === "month" && monthValue(invoice.issueDate || invoice.createdAt) === dateFilterValue)
        || (dateFilterMode === "year" && yearValue(invoice.issueDate || invoice.createdAt) === dateFilterValue)
        || (dateFilterMode === "range" && withinDateRange(invoiceDate, dateRangeStart, dateRangeEnd));
      return matchesSearch && matchesStatus && matchesRecipient && matchesDate;
    });
  }, [dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, invoices, recipientFilter, searchTerm, statusFilter]);

  const paginatedInvoices = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredInvoices.slice(start, start + pageSize);
  }, [filteredInvoices, currentPage, pageSize]);

  const summary = useMemo(() => {
    const total = filteredInvoices.reduce((sum, invoice) => sum + invoice.amount, 0);
    const paid = filteredInvoices.reduce((sum, invoice) => sum + invoice.paidAmount, 0);
    const pending = filteredInvoices.reduce((sum, invoice) => sum + invoice.balanceDue, 0);
    const overdue = filteredInvoices.filter((invoice) => invoice.paymentStatus === "Overdue").reduce((sum, invoice) => sum + invoice.balanceDue, 0);
    return { total, paid, pending, overdue };
  }, [filteredInvoices]);

  const cardRecords = {
    total: filteredInvoices,
    paid: filteredInvoices.filter((invoice) => invoice.paymentStatus === "Paid"),
    pending: filteredInvoices.filter((invoice) => invoice.paymentStatus !== "Paid"),
    overdue: filteredInvoices.filter((invoice) => invoice.paymentStatus === "Overdue"),
  };

  const handleSave = async (payload) => {
    if (editingInvoice) {
      await updateInvoice(editingInvoice.id, payload);
      addToast("Invoice updated successfully", "success");
    } else {
      await createInvoice(payload);
      addToast("Invoice created successfully", "success");
    }
    setFormOpen(false);
    setEditingInvoice(null);
    setPrefillInvoice(null);
    fetchInvoices();
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    if (!isAdmin) {
      addToast("Only an Admin can delete invoice records.", "error");
      return;
    }
    if (Number(deleteTarget.paidAmount || 0) > 0) {
      addToast("This invoice has payment history and cannot be deleted.", "error");
      return;
    }
    if (!deleteReason.trim()) {
      addToast("Please enter a deletion reason.", "error");
      return;
    }
    await deleteInvoice(deleteTarget.id, deleteReason.trim());
    addToast("Invoice deleted successfully", "success");
    setDeleteTarget(null);
    setDeleteReason("");
    fetchInvoices();
  };

  const handlePdf = async (invoice) => {
    try {
      const profile = await getCompanyProfile();
      await exportInvoicePDF(invoice, profile);
      addToast("Invoice PDF downloaded", "success");
    } catch (err) {
      addToast("Failed to download PDF", "error");
    }
  };

  const handleCreateForSamePerson = (invoice) => {
    if (!invoice.clientId && (!studentsModuleEnabled || !invoice.studentId)) {
      addToast("This invoice is not linked to a customer.", "error");
      return;
    }
    setEditingInvoice(null);
    setPrefillInvoice({
      invoiceCategory: invoice.invoiceCategory,
      clientId: invoice.clientId || "",
      studentId: studentsModuleEnabled ? invoice.studentId || "" : "",
      clientName: invoice.clientName || "",
      clientEmail: invoice.clientEmail || "",
      clientPhone: invoice.clientPhone || "",
      clientCompany: invoice.clientCompany || "",
      clientGST: invoice.clientGST || "",
      clientAddress: invoice.clientAddress || "",
    });
    setFormOpen(true);
  };

  if (loading) return <LoadingState text="Loading invoices..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        tone="teal"
        eyebrow="Billing & Collections"
        title="Billing & Collections"
        description="Create invoices, monitor payment status, and prioritize collection activity."
        actions={
          <>
            <ActionButton variant="secondary" icon={FiDownload} onClick={() => {
              const exportData = filteredInvoices.map((inv) => ({
                "Invoice Number": inv.invoiceNumber,
                "Recipient Type": inv.recipientType === "student" ? "Student" : inv.recipientType === "client" ? "Customer" : "Unlinked",
                "Recipient Name": inv.clientName,
                "Description": inv.description,
                "Issue Date": formatDate(inv.issueDate),
                "Due Date": formatDate(inv.dueDate),
                "Status": inv.paymentStatus,
                "Currency": inv.currency,
                "Amount": inv.amount,
                "Paid Amount": inv.paidAmount,
                "Balance Due": inv.balanceDue
              }));
              exportToExcel(exportData, "Invoices_Export");
            }}>Export</ActionButton>
            <ActionButton icon={FiPlus} onClick={() => { setEditingInvoice(null); setPrefillInvoice(null); setFormOpen(true); }}>Create invoice</ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {[
          { id: "total", title: "Total Billed", value: inr(summary.total), helper: `${filteredInvoices.length} invoices in view`, meta: "Billing", icon: FiFileText, card: "border-sky-200 bg-[linear-gradient(135deg,#EFF8FF_0%,#FFFFFF_58%,#DBEAFE_100%)]", accent: "bg-sky-500", iconTone: "bg-sky-600 text-white shadow-sky-200" },
          { id: "paid", title: "Collected", value: inr(summary.paid), helper: "Payments received", meta: "Received", icon: FiTrendingUp, card: "border-emerald-200 bg-[linear-gradient(135deg,#ECFDF5_0%,#FFFFFF_58%,#D1FAE5_100%)]", accent: "bg-emerald-500", iconTone: "bg-emerald-600 text-white shadow-emerald-200" },
          { id: "pending", title: "Balance Due", value: inr(summary.pending), helper: "Open collection value", meta: "Pending", icon: FiCreditCard, card: "border-amber-200 bg-[linear-gradient(135deg,#FFFBEB_0%,#FFFFFF_58%,#FEF3C7_100%)]", accent: "bg-amber-500", iconTone: "bg-amber-500 text-white shadow-amber-200" },
          { id: "overdue", title: "Overdue", value: inr(summary.overdue), helper: "Past due balance", meta: "Risk", icon: FiCalendar, card: "border-rose-200 bg-[linear-gradient(135deg,#FFF1F2_0%,#FFFFFF_58%,#FFE4E6_100%)]", accent: "bg-rose-500", iconTone: "bg-rose-600 text-white shadow-rose-200" },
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

      {/*
        title="Invoice Intelligence"
        summary={`${intelligence.summary.immediateFollowUpCount} immediate follow-up · ${intelligence.summary.approachingDueCount} approaching due · ${intelligence.summary.collectionEfficiency}% collection efficiency`}
        confidence={intelligence.confidence}
        limitations={intelligence.dataLimitations}
      >
        <div className="grid gap-3 lg:grid-cols-2">
          {intelligence.priorityInvoices.slice(0, 4).map((item) => (
            <article key={item.id || item.invoiceNumber} className="rounded-xl border border-slate-200 p-3">
              <div className="flex items-center justify-between gap-2"><p className="font-black text-slate-950">{item.invoiceNumber}</p><span className={`rounded-full px-2 py-1 text-[10px] font-black ${item.priority === "HIGH" ? "bg-rose-50 text-rose-700" : item.priority === "MEDIUM" ? "bg-amber-50 text-amber-700" : "bg-green-50 text-green-700"}`}>{item.priority}</span></div>
              <p className="mt-1 text-sm font-bold text-slate-800">{inr(item.amount)} · {item.status}</p>
              <p className="mt-2 text-xs leading-5 text-slate-600">{item.whyHighlighted}</p>
              <p className="mt-1 text-xs font-semibold text-slate-700">Next: {item.suggestedAction}</p>
              <button type="button" onClick={() => item.id ? navigate(`/invoice/${item.id}`) : setSearchTerm(item.invoiceNumber)} className="mt-3 text-xs font-black text-violet-700">Review invoice →</button>
            </article>
          ))}
          {!intelligence.priorityInvoices.length && <p className="text-sm text-slate-600">No outstanding invoices require collection follow-up.</p>}
        </div>
      */}

      <FilterBar searchTerm={searchTerm} onSearchChange={setSearchTerm} searchPlaceholder="Search invoices by number, recipient, description...">
        <select value={recipientFilter} onChange={(event) => setRecipientFilter(event.target.value)} className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" aria-label="Filter invoices by recipient type">
          <option value="All">All recipients</option>
          <option value="client">Customers</option>
          {studentsModuleEnabled && <option value="student">Students</option>}
          <option value="unlinked">Manual / Unlinked</option>
        </select>
        <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" aria-label="Filter invoices by payment status">
          <option value="All">All statuses</option>
          {INVOICE_STATUSES.map((status) => <option key={status} value={status}>{status}</option>)}
        </select>
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={dateFilterMode} onChange={(event) => { setDateFilterMode(event.target.value); setDateFilterValue(""); setDateRangeStart(""); setDateRangeEnd(""); }}>
          <option value="all">All Issue Dates</option>
          <option value="day">Issue Day</option>
          <option value="month">Issue Month</option>
          <option value="year">Issue Year</option>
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
                <th className="w-[22%] px-4 py-3">Invoice</th>
                <th className="w-[22%] px-4 py-3">Recipient</th>
                <th className="w-[16%] px-4 py-3">Dates</th>
                <th className="w-[18%] px-4 py-3">Collection</th>
                <th className="w-[10%] px-4 py-3">Status</th>
                <th className="w-[12%] px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {paginatedInvoices.length ? paginatedInvoices.map((invoice) => (
                <tr key={invoice.id} className="transition-colors hover:bg-[var(--purple-50)]">
                  <td className="px-4 py-4 align-top">
                    <p className="truncate text-sm font-black text-slate-950">{invoice.invoiceNumber}</p>
                    <p className="mt-1 truncate text-xs font-semibold text-slate-500">{invoice.description}</p>
                  </td>
                  <td className="px-4 py-4 align-top text-slate-700">
                    <p className="truncate text-sm font-black text-slate-950">{invoice.clientName}</p>
                    <span className={`mt-1 inline-flex rounded-full px-2 py-0.5 text-[10px] font-black uppercase ${invoice.recipientType === "student" ? "bg-sky-50 text-sky-700" : invoice.recipientType === "client" ? "bg-violet-50 text-violet-700" : "bg-slate-100 text-slate-600"}`}>
                      {invoice.recipientType === "student" ? "Student" : invoice.recipientType === "client" ? "Customer" : "Unlinked"}
                    </span>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <p className="text-xs font-bold text-slate-500">Issue</p>
                    <p className="text-sm font-black text-slate-900">{formatDate(invoice.issueDate)}</p>
                    <p className="mt-2 text-xs font-semibold text-slate-600">Due {formatDate(invoice.dueDate)}</p>
                  </td>
                  <td className="num-tabular px-4 py-4 align-top">
                    <p className="text-sm font-black text-slate-950">{invoice.currency} {Number(invoice.amount).toLocaleString("en-IN")}</p>
                    <div className="mt-2 grid gap-1 text-[11px] font-bold">
                      <p className="flex justify-between gap-2 text-emerald-700"><span>Paid</span><strong>{invoice.currency} {Number(invoice.paidAmount).toLocaleString("en-IN")}</strong></p>
                      <p className="flex justify-between gap-2 text-amber-700"><span>Due</span><strong>{invoice.currency} {Number(invoice.balanceDue).toLocaleString("en-IN")}</strong></p>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <StatusBadge status={invoice.paymentStatus} />
                    <p className="mt-2 text-[10px] font-bold uppercase leading-4 text-slate-400">Auto calculated</p>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <div className="flex flex-wrap justify-end gap-1.5">
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-[var(--purple-100)] hover:text-[var(--purple-700)]" onClick={() => setPreviewInvoice(invoice)} title="Preview"><FiEye /></button>
                      {(studentsModuleEnabled || !invoice.studentId) && <button className="rounded-lg p-2 text-slate-500 hover:bg-[var(--purple-100)] hover:text-[var(--purple-700)]" onClick={() => { setEditingInvoice(invoice); setPrefillInvoice(null); setFormOpen(true); }} title="Edit"><FiEdit2 /></button>}
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-[var(--purple-100)] hover:text-[var(--purple-700)]" onClick={() => handlePdf(invoice)} title="Download PDF"><FiDownload /></button>
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-emerald-50 hover:text-emerald-700" onClick={() => setPaymentTarget(invoice)} title="Add or remove paid amount"><FiCreditCard /></button>
                      {(studentsModuleEnabled || !invoice.studentId) && <button className="rounded-lg p-2 text-slate-500 hover:bg-green-50 hover:text-green-700" onClick={() => handleCreateForSamePerson(invoice)} title="Create another invoice for this person"><FiPlus /></button>}
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-700" onClick={() => { setDeleteTarget(invoice); setDeleteReason(""); }} title={isAdmin ? "Delete" : "Admin permission required"}><FiTrash2 /></button>
                    </div>
                  </td>
                </tr>
              )) : (
              <tr><td colSpan="6" className="p-6"><EmptyState title="No invoices found" description="Create an invoice or adjust your filters to see billing records." /></td></tr>
              )}
            </tbody>
          </table>
          <Pagination
            currentPage={currentPage}
            totalItems={filteredInvoices.length}
            pageSize={pageSize}
            onPageChange={setCurrentPage}
            onPageSizeChange={setPageSize}
          />
      </DataTable>

      <Modal isOpen={formOpen} onClose={() => { setFormOpen(false); setPrefillInvoice(null); }} title={editingInvoice ? "Edit invoice" : prefillInvoice ? "Create another invoice" : "Create invoice"}>
        <InvoiceForm initialData={editingInvoice} prefillData={prefillInvoice} onSubmit={handleSave} onCancel={() => { setFormOpen(false); setPrefillInvoice(null); }} />
      </Modal>

      <Modal isOpen={!!previewInvoice} onClose={() => setPreviewInvoice(null)} title="Invoice preview">
        {previewInvoice && (
          <div className="space-y-6">
            <div className="rounded-2xl border border-[var(--border)] p-5">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <p className="text-xs font-bold uppercase tracking-widest text-[var(--purple-700)]">DigiDARA invoice</p>
                  <h2 className="mt-2 text-2xl font-bold text-slate-950">{previewInvoice.invoiceNumber}</h2>
                  <p className="mt-1 text-sm text-slate-500">{previewInvoice.clientName}</p>
                </div>
                <StatusBadge status={previewInvoice.paymentStatus} />
              </div>
              <div className="mt-6 grid grid-cols-2 gap-4 text-sm">
                <div><p className="text-slate-500">Issue date</p><p className="font-bold">{formatDate(previewInvoice.issueDate)}</p></div>
                <div><p className="text-slate-500">Due date</p><p className="font-bold">{formatDate(previewInvoice.dueDate)}</p></div>
                <div className="col-span-2"><p className="text-slate-500">Description</p><p className="font-bold">{previewInvoice.description}</p></div>
                <div className="num-tabular col-span-2 border-t border-[var(--border)] pt-4 text-right text-2xl font-extrabold text-slate-950">{inr(previewInvoice.amount)}</div>
                <div><p className="text-slate-500">Paid amount</p><p className="font-bold text-green-700">{inr(previewInvoice.paidAmount)}</p></div>
                <div><p className="text-slate-500">Balance due</p><p className="font-bold text-amber-700">{inr(previewInvoice.balanceDue)}</p></div>
                <div className="col-span-2"><p className="text-slate-500">Last payment</p><p className="font-bold">{formatDate(previewInvoice.lastPaymentDate)}</p></div>
              </div>
            </div>
            <div className="flex justify-end gap-3">
              <ActionButton variant="secondary" onClick={() => setPreviewInvoice(null)}>Close</ActionButton>
              <ActionButton icon={FiDownload} onClick={() => handlePdf(previewInvoice)}>Download PDF</ActionButton>
            </div>
          </div>
        )}
      </Modal>

      <Modal isOpen={!!deleteTarget} onClose={() => { setDeleteTarget(null); setDeleteReason(""); }} title="Delete invoice">
        <div className="space-y-4">
          <p className="text-sm text-slate-600">Delete invoice <span className="font-bold text-slate-950">{deleteTarget?.invoiceNumber}</span>? This action cannot be undone.</p>
          {!isAdmin && <p className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">Only an Admin can delete invoice records.</p>}
          <div className={`rounded-2xl border p-4 ${Number(deleteTarget?.paidAmount || 0) > 0 ? "border-amber-200 bg-amber-50" : "border-emerald-200 bg-emerald-50"}`}>
            <p className={`text-xs font-black uppercase tracking-wide ${Number(deleteTarget?.paidAmount || 0) > 0 ? "text-amber-800" : "text-emerald-800"}`}>
              {Number(deleteTarget?.paidAmount || 0) > 0 ? "Connected payment found" : "No connected payment history"}
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              <div className="rounded-xl bg-white/80 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Invoice amount</p><p className="mt-1 text-lg font-black text-slate-950">{deleteTarget ? inr(deleteTarget.amount) : inr(0)}</p></div>
              <div className="rounded-xl bg-white/80 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Paid</p><p className="mt-1 text-lg font-black text-slate-950">{deleteTarget ? inr(deleteTarget.paidAmount) : inr(0)}</p></div>
              <div className="rounded-xl bg-white/80 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Balance due</p><p className="mt-1 text-lg font-black text-slate-950">{deleteTarget ? inr(deleteTarget.balanceDue) : inr(0)}</p></div>
            </div>
            {Number(deleteTarget?.paidAmount || 0) > 0 && <p className="mt-3 text-xs font-bold text-amber-800">Deletion is blocked because this invoice is connected with payment history.</p>}
          </div>
          <label className="block">
            <span className="text-xs font-black uppercase tracking-wide text-slate-500">Reason for deletion</span>
            <textarea className="mt-2 min-h-24 w-full rounded-xl border border-slate-200 bg-white p-3 text-sm font-semibold text-slate-700 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100" value={deleteReason} onChange={(event) => setDeleteReason(event.target.value)} placeholder="Enter the reason before deleting this invoice record" />
          </label>
        </div>
        <div className="mt-6 flex justify-end gap-3">
          <ActionButton variant="secondary" onClick={() => { setDeleteTarget(null); setDeleteReason(""); }}>Cancel</ActionButton>
          <ActionButton variant="danger" onClick={handleDelete} disabled={!isAdmin || Number(deleteTarget?.paidAmount || 0) > 0 || !deleteReason.trim()}>Delete</ActionButton>
        </div>
      </Modal>

      {/* StatCard Detail Popup Modal */}
      <Modal
        isOpen={!!activeCardModal}
        onClose={() => setActiveCardModal(null)}
        title={
          activeCardModal === 'total' ? 'All Billed Invoices' :
          activeCardModal === 'paid' ? 'Paid Invoices Breakdown' :
          activeCardModal === 'pending' ? 'Pending Invoices Breakdown' :
          'Overdue Invoices Breakdown'
        }
      >
        {activeCardModal && (
          <div className="space-y-4">
            <div className="rounded-xl bg-[#F8F9FC] p-4 border border-[#D9DCE6] flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                  {activeCardModal === 'total' && 'Total Amount Invoiced'}
                  {activeCardModal === 'paid' && 'Total Collected Invoice Payments'}
                  {activeCardModal === 'pending' && 'Total Pending / Open Invoice Balance'}
                  {activeCardModal === 'overdue' && 'Total Overdue Payment Exposure'}
                </p>
                <p className="text-2xl font-extrabold text-slate-950 mt-1">
                  {activeCardModal === 'total' && inr(summary.total)}
                  {activeCardModal === 'paid' && inr(summary.paid)}
                  {activeCardModal === 'pending' && inr(summary.pending)}
                  {activeCardModal === 'overdue' && inr(summary.overdue)}
                </p>
              </div>
              <div className="text-right">
                <span className="inline-flex items-center rounded-full bg-teal-100 px-3 py-1 text-xs font-extrabold text-teal-800">
                  {(cardRecords[activeCardModal] || []).length} invoices
                </span>
              </div>
            </div>

            <div className="max-h-96 overflow-y-auto rounded-xl border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-[#F0F1F6] text-slate-600 font-bold uppercase tracking-wider">
                  <tr>
                    <th className="p-3">Invoice #</th>
                    <th className="p-3">Client</th>
                    <th className="p-3">Status</th>
                    <th className="p-3 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(cardRecords[activeCardModal] || [])
                    .map((inv) => (
                      <tr key={inv.id} className="hover:bg-slate-50">
                        <td className="p-3 font-bold text-slate-900">{inv.invoiceNumber}</td>
                        <td className="p-3">
                          <p className="font-bold text-slate-900">{inv.clientName || 'N/A'}</p>
                        </td>
                        <td className="p-3"><StatusBadge status={inv.paymentStatus} /></td>
                        <td className="p-3 text-right font-extrabold text-slate-900">{inr(inv.amount)}</td>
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

      <Modal isOpen={!!paymentTarget} onClose={() => setPaymentTarget(null)} title="Payment adjustment">
        {paymentTarget && <PaymentModalContent
          title={paymentTarget.invoiceNumber}
          balanceDue={paymentTarget.balanceDue}
          loadHistory={() => getInvoicePayments(paymentTarget.id)}
          recordPayment={(payload, key) => recordInvoicePayment(paymentTarget.id, payload, key)}
          reversePayment={(paymentId, reason) => reversePayment(paymentId, reason)}
          onCompleted={() => { addToast("Payment details updated successfully", "success"); setPaymentTarget(null); fetchInvoices(); }}
          onCancel={() => setPaymentTarget(null)}
        />}
      </Modal>

    </div>
  );
}
