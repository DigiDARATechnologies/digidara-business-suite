import React, { useCallback, useEffect, useMemo, useState } from "react";
import { FiArrowRight, FiBriefcase, FiCalendar, FiClock, FiDownload, FiExternalLink, FiEye, FiFilePlus, FiFileText, FiPlus, FiRefreshCw, FiShield, FiTrash2, FiUploadCloud } from "react-icons/fi";
import { Link } from "react-router-dom";
import { getClients } from "../../clients/services/clientService";
import { getProjects } from "../../projects/services/projectService";
import ContractForm from "../components/ContractForm";
import { createClientContract, deleteContract, getContracts, openContractDocument, uploadContractDocument } from "../services/contractService";
import { getContractTypeDisplay } from "../utils/contractType";
import { exportToExcel } from "../../../utils/exportUtils";
import ActionButton from "../../../components/ui/ActionButton";
import DataTable from "../../../components/ui/DataTable";
import EmptyState from "../../../components/ui/EmptyState";
import FilterBar from "../../../components/ui/FilterBar";
import LoadingState from "../../../components/ui/LoadingState";
import Modal from "../../../components/ui/Modal";
import PageHeader from "../../../components/ui/PageHeader";
import Pagination from "../../../components/ui/Pagination";
import StatusBadge from "../../../components/ui/StatusBadge";
import { useToast } from "../../../context/ToastContext";
import { useAuth } from "../../../context/AuthContext";

const statuses = ["Draft", "Under Review", "Ready to Send", "Pending Signature", "Active", "Cancelled", "Terminated"];
const uploadTypes = ["Signed Contract", "Proposal", "Statement of Work", "Purchase Order", "Amendment", "NDA", "Agreement", "Other"];
const money = (value, currency = "INR") => value === null || value === undefined || value === "" ? "Not set" : `${currency} ${Number(value || 0).toLocaleString("en-IN")}`;
const dateValue = (value) => value ? new Date(value) : null;
const isoDate = (value) => {
  const date = dateValue(value);
  return date && !Number.isNaN(date.getTime()) ? date.toISOString().slice(0, 10) : "";
};
const monthValue = (value) => isoDate(value).slice(0, 7);
const yearValue = (value) => isoDate(value).slice(0, 4);
const readableDate = (value, fallback = "Not set") => {
  const date = dateValue(value);
  return date && !Number.isNaN(date.getTime()) ? date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : fallback;
};
const withinDateRange = (date, start, end) => {
  if (!date) return false;
  if (start && date < start) return false;
  if (end && date > end) return false;
  return true;
};
const isProtectedContract = (contract) => ["Ready to Send", "Pending Signature", "Sent to Client", "Sent", "Accepted", "Active"].includes(contract?.status);

export default function ContractList() {
  const { addToast } = useToast();
  const { user } = useAuth();
  const isAdmin = user?.role === "Admin";
  const [contracts, setContracts] = useState([]);
  const [clients, setClients] = useState([]);
  const [projects, setProjects] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [clientFilter, setClientFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [typeFilter, setTypeFilter] = useState("all");
  const [dateFilterMode, setDateFilterMode] = useState("all");
  const [dateFilterValue, setDateFilterValue] = useState("");
  const [dateRangeStart, setDateRangeStart] = useState("");
  const [dateRangeEnd, setDateRangeEnd] = useState("");
  const [loading, setLoading] = useState(true);
  const [adding, setAdding] = useState(false);
  const [selectedClientId, setSelectedClientId] = useState("");
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteReason, setDeleteReason] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [uploadTarget, setUploadTarget] = useState(null);
  const [upload, setUpload] = useState({ file: null, documentType: "Signed Contract", description: "" });
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [reviewTarget, setReviewTarget] = useState(null);
  const [activeCardModal, setActiveCardModal] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const normalizeContract = (contract) => ({
    ...contract,
    status: contract.status || contract.derivedStatus || "Draft",
    derivedStatus: contract.derivedStatus || contract.status || "Draft",
    contractValue: Number(contract.totalValue ?? contract.contractValue) || 0,
    documentCount: Number(contract.documentCount ?? contract.documents?.length) || 0,
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [contractRows, clientRows, projectRows] = await Promise.all([getContracts(), getClients(), getProjects()]);
      setContracts((contractRows || []).map(normalizeContract));
      setClients(clientRows || []);
      setProjects(projectRows || []);
    } catch (error) {
      addToast(error.response?.data?.message || "Unable to load contracts.", "error");
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { setCurrentPage(1); }, [clientFilter, dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, searchTerm, statusFilter, typeFilter]);

  const availableProjects = useMemo(() => projects.filter((project) => Number(project.clientId || project.client?.id) === Number(selectedClientId)), [projects, selectedClientId]);
  const contractTypes = useMemo(() => [...new Set(contracts.map((contract) => getContractTypeDisplay(contract)).filter(Boolean))], [contracts]);

  const filteredContracts = useMemo(() => {
    const term = searchTerm.toLowerCase();
    return contracts.filter((contract) => {
      const clientName = contract.client?.clientName || contract.project?.client?.clientName || "";
      const company = contract.client?.company || contract.project?.client?.company || "";
      const projectName = contract.project?.projectName || "";
      const type = getContractTypeDisplay(contract);
      const matchesSearch = [contract.title, contract.contractNumber, clientName, company, projectName, type, contract.workType, contract.paymentTerms].some((value) => String(value || "").toLowerCase().includes(term));
      const contractClientId = Number(contract.clientId || contract.client?.id || contract.project?.clientId || contract.project?.client?.id);
      const matchesClient = clientFilter === "all" || contractClientId === Number(clientFilter);
      const matchesStatus = statusFilter === "all" || contract.status === statusFilter || contract.derivedStatus === statusFilter;
      const matchesType = typeFilter === "all" || type === typeFilter;
      const filterDateSource = contract.contractDate || contract.startDate || contract.effectiveDate || contract.createdAt;
      const contractDate = isoDate(filterDateSource);
      const matchesDate = dateFilterMode === "all"
        || (dateFilterMode === "day" && contractDate === dateFilterValue)
        || (dateFilterMode === "month" && monthValue(filterDateSource) === dateFilterValue)
        || (dateFilterMode === "year" && yearValue(filterDateSource) === dateFilterValue)
        || (dateFilterMode === "range" && withinDateRange(contractDate, dateRangeStart, dateRangeEnd));
      return matchesSearch && matchesClient && matchesStatus && matchesType && matchesDate;
    });
  }, [clientFilter, contracts, dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, searchTerm, statusFilter, typeFilter]);

  const paginatedContracts = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredContracts.slice(start, start + pageSize);
  }, [currentPage, filteredContracts, pageSize]);

  const totalValue = filteredContracts.reduce((sum, contract) => sum + contract.contractValue, 0);
  const activeContracts = filteredContracts.filter((contract) => contract.status === "Active").length;
  const pendingSignature = filteredContracts.filter((contract) => ["Pending Signature", "Sent to Client", "Sent", "Accepted"].includes(contract.status)).length;
  const draftOrReview = filteredContracts.filter((contract) => ["Draft", "Under Review", "Ready to Send"].includes(contract.status)).length;
  const documentTotal = filteredContracts.reduce((sum, contract) => sum + contract.documentCount, 0);
  const protectedCount = filteredContracts.filter(isProtectedContract).length;

  const cardRecords = {
    total: filteredContracts,
    active: filteredContracts.filter((contract) => contract.status === "Active"),
    pending: filteredContracts.filter((contract) => ["Pending Signature", "Sent to Client", "Sent", "Accepted"].includes(contract.status)),
    value: filteredContracts.filter((contract) => contract.contractValue > 0),
    documents: filteredContracts.filter((contract) => contract.documentCount > 0),
  };

  const closeCreate = () => { setAdding(false); setSelectedClientId(""); setSelectedProjectId(""); };
  const closeUpload = () => {
    if (uploading) return;
    setUploadTarget(null);
    setUpload({ file: null, documentType: "Signed Contract", description: "" });
    setUploadError("");
  };

  const create = async (payload) => {
    if (!selectedClientId || !selectedProjectId) throw new Error("Select a client and project before creating the contract.");
    await createClientContract({ ...payload, clientId: Number(selectedClientId), projectId: Number(selectedProjectId) });
    closeCreate();
    addToast("Contract created successfully.", "success");
    await load();
  };

  const submitUpload = async (event) => {
    event.preventDefault();
    if (!uploadTarget || uploading) return;
    if (!upload.file) {
      setUploadError("Choose a PDF, JPG, JPEG, or PNG file.");
      return;
    }
    setUploading(true);
    setUploadError("");
    try {
      await uploadContractDocument(uploadTarget.id, upload);
      addToast(upload.documentType === "Signed Contract" ? "Signed contract uploaded successfully." : "Contract document uploaded successfully.", "success");
      setUploadTarget(null);
      setUpload({ file: null, documentType: "Signed Contract", description: "" });
      await load();
    } catch (error) {
      setUploadError(error.response?.data?.message || "Document upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const reviewDocument = (document) => {
    openContractDocument(document.id).catch((error) => addToast(error.response?.data?.message || "Unable to open document.", "error"));
  };

  const confirmDelete = async () => {
    if (!deleteTarget || deleting) return;
    if (!isAdmin) {
      addToast("Only an Admin can delete contract records.", "error");
      return;
    }
    if (!deleteReason.trim()) {
      addToast("Please enter a deletion reason.", "error");
      return;
    }
    setDeleting(true);
    try {
      await deleteContract(deleteTarget.id, deleteReason.trim());
      addToast("Contract deleted successfully.", "success");
      setDeleteTarget(null);
      setDeleteReason("");
      await load();
    } catch (error) {
      addToast(error.response?.data?.message || "Unable to delete the contract.", "error");
    } finally {
      setDeleting(false);
    }
  };

  if (loading && !contracts.length) return <LoadingState text="Loading contracts..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        tone="purple"
        eyebrow="Contract Management"
        title="Contracts"
        description="Control client contracts from draft, review, signature, active status, documents, and value."
        actions={
          <>
            <ActionButton variant="secondary" icon={FiDownload} onClick={() => exportToExcel(filteredContracts, "Contracts_Export")}>Export</ActionButton>
            <ActionButton icon={FiPlus} onClick={() => setAdding(true)}>Add Contract</ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-5">
        {[
          { id: "total", title: "Total Contracts", value: filteredContracts.length, helper: `${protectedCount} protected records`, meta: "Register", icon: FiFileText, card: "border-sky-200 bg-[linear-gradient(135deg,#EFF8FF_0%,#FFFFFF_58%,#DBEAFE_100%)]", accent: "bg-sky-500", iconTone: "bg-sky-600 text-white shadow-sky-200" },
          { id: "active", title: "Active", value: activeContracts, helper: "Currently in force", meta: "Live", icon: FiShield, card: "border-emerald-200 bg-[linear-gradient(135deg,#ECFDF5_0%,#FFFFFF_58%,#D1FAE5_100%)]", accent: "bg-emerald-500", iconTone: "bg-emerald-600 text-white shadow-emerald-200" },
          { id: "pending", title: "Pending Sign", value: pendingSignature, helper: "Awaiting client action", meta: "Signature", icon: FiClock, card: "border-amber-200 bg-[linear-gradient(135deg,#FFFBEB_0%,#FFFFFF_58%,#FEF3C7_100%)]", accent: "bg-amber-500", iconTone: "bg-amber-500 text-white shadow-amber-200" },
          { id: "value", title: "Contract Value", value: money(totalValue), helper: `${draftOrReview} draft/review stage`, meta: "Value", icon: FiBriefcase, card: "border-violet-200 bg-[linear-gradient(135deg,#F5F3FF_0%,#FFFFFF_58%,#EDE9FE_100%)]", accent: "bg-violet-500", iconTone: "bg-violet-600 text-white shadow-violet-200" },
          { id: "documents", title: "Documents", value: documentTotal, helper: "Generated and uploaded", meta: "Files", icon: FiFileText, card: "border-cyan-200 bg-[linear-gradient(135deg,#ECFEFF_0%,#FFFFFF_58%,#CFFAFE_100%)]", accent: "bg-cyan-500", iconTone: "bg-cyan-600 text-white shadow-cyan-200" },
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

      <FilterBar searchTerm={searchTerm} onSearchChange={setSearchTerm} searchPlaceholder="Search contracts by title, number, client, project, type...">
        <select aria-label="Filter contracts by client" className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={clientFilter} onChange={(event) => setClientFilter(event.target.value)}>
          <option value="all">All Clients</option>{clients.map((client) => <option key={client.id} value={client.id}>{client.clientName}</option>)}
        </select>
        <select aria-label="Filter contracts by status" className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
          <option value="all">All Statuses</option>{statuses.map((status) => <option key={status} value={status}>{status}</option>)}
        </select>
        <select aria-label="Filter contracts by type" className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}>
          <option value="all">All Types</option>{contractTypes.map((type) => <option key={type} value={type}>{type}</option>)}
        </select>
        <select aria-label="Filter contracts by date" className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={dateFilterMode} onChange={(event) => { setDateFilterMode(event.target.value); setDateFilterValue(""); setDateRangeStart(""); setDateRangeEnd(""); }}>
          <option value="all">All Contract Dates</option>
          <option value="day">Contract Day</option>
          <option value="month">Contract Month</option>
          <option value="year">Contract Year</option>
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
        <ActionButton variant="secondary" icon={FiRefreshCw} onClick={load} disabled={loading}>{loading ? "Refreshing..." : "Refresh"}</ActionButton>
      </FilterBar>

      <section className="rounded-2xl border border-violet-200 bg-[linear-gradient(135deg,#F8F7FF_0%,#FFFFFF_55%,#EEF7FF_100%)] p-4 shadow-[0_8px_24px_rgba(23,23,37,0.06)]">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          {[
            { label: "Create", note: "Contract record", tone: "bg-violet-600 text-white" },
            { label: "Attach", note: "Upload documents", tone: "bg-cyan-600 text-white" },
            { label: "Control", note: "Manage or delete", tone: "bg-rose-600 text-white" },
          ].map((step, index, items) => (
            <React.Fragment key={step.label}>
              <div className="flex min-w-0 flex-1 items-center gap-3 rounded-xl bg-white/85 p-3">
                <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl text-sm font-black shadow-sm ${step.tone}`}>{index + 1}</span>
                <div className="min-w-0">
                  <p className="text-sm font-black text-slate-950">{step.label}</p>
                  <p className="truncate text-xs font-bold text-slate-500">{step.note}</p>
                </div>
              </div>
              {index < items.length - 1 && <FiArrowRight className="hidden shrink-0 text-violet-500 md:block" size={22} aria-hidden="true" />}
            </React.Fragment>
          ))}
        </div>
      </section>

      <DataTable scroll={false}>
        <table className="w-full table-fixed text-left text-sm">
          <thead className="sticky top-0 z-10 bg-[#F0F1F6] text-xs uppercase tracking-wider text-[#555B69]">
            <tr>
              <th className="w-[24%] px-4 py-3">Contract</th>
              <th className="w-[20%] px-4 py-3">Client</th>
              <th className="w-[16%] px-4 py-3">Dates</th>
              <th className="w-[13%] px-4 py-3">Value</th>
              <th className="w-[9%] px-4 py-3">Status</th>
              <th className="w-[18%] px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {paginatedContracts.length ? paginatedContracts.map((contract) => {
              const clientName = contract.client?.clientName || contract.project?.client?.clientName || "Unlinked client";
              const projectName = contract.project?.projectName || "Client-owned contract";
              const contractType = getContractTypeDisplay(contract);
              const protectedRecord = isProtectedContract(contract);
              return (
                <tr key={contract.id} className="transition-colors hover:bg-[var(--purple-50)]">
                  <td className="px-4 py-4 align-top">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-black text-slate-950">{contract.title || "Untitled contract"}</p>
                      <p className="mt-1 truncate text-xs font-bold text-slate-500">{contract.contractNumber || "No number"}</p>
                      <p className="mt-2 truncate text-xs font-black text-violet-700">{contractType}</p>
                      {contract.workType && <p className="mt-1 truncate text-xs font-bold text-cyan-700">{contract.workType}</p>}
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <p className="truncate text-sm font-black text-slate-950">{clientName}</p>
                    <p className="mt-1 truncate text-xs font-semibold text-slate-600">{projectName}</p>
                    {(contract.client?.company || contract.project?.client?.company) && <p className="mt-1 truncate text-xs font-bold text-slate-500">{contract.client?.company || contract.project?.client?.company}</p>}
                  </td>
                  <td className="px-4 py-4 align-top">
                    <p className="text-xs font-bold text-slate-500">Contract</p>
                    <p className="text-sm font-black text-slate-900">{readableDate(contract.contractDate, "Not recorded")}</p>
                    <p className="mt-2 text-xs font-semibold text-slate-600">{readableDate(contract.startDate)} - {readableDate(contract.endDate, "Open")}</p>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <p className="num-tabular text-sm font-black text-slate-950">{money(contract.contractValue, contract.currency)}</p>
                    <button type="button" onClick={() => setReviewTarget(contract)} disabled={!contract.documentCount} className="mt-2 inline-flex items-center gap-1 rounded-lg bg-cyan-50 px-2 py-1 text-xs font-black text-cyan-700 disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-400"><FiFileText size={13} aria-hidden="true" /> {contract.documentCount} docs</button>
                  </td>
                  <td className="px-4 py-4 align-top"><StatusBadge status={contract.derivedStatus || contract.status} />{protectedRecord && <p className="mt-2 text-[11px] font-black text-emerald-700">Protected</p>}</td>
                  <td className="px-4 py-4 align-top">
                    <div className="grid justify-end gap-1.5 xl:grid-cols-2">
                      <Link to={`/contracts/${contract.id}`} className="inline-flex min-h-9 items-center justify-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-black text-slate-700 hover:bg-violet-50 hover:text-violet-700" title="Manage contract"><FiExternalLink size={14} /> Manage</Link>
                      <button type="button" onClick={() => setReviewTarget(contract)} disabled={!contract.documentCount} className="inline-flex min-h-9 items-center justify-center gap-1 rounded-lg border border-violet-200 bg-violet-50 px-2.5 text-xs font-black text-violet-700 hover:bg-violet-100 disabled:cursor-not-allowed disabled:border-slate-200 disabled:bg-slate-50 disabled:text-slate-400" title="Review uploaded documents"><FiFileText size={14} /> Review</button>
                      <button type="button" onClick={() => { setUploadTarget(contract); setUpload({ file: null, documentType: contract.status === "Active" ? "Agreement" : "Signed Contract", description: "" }); setUploadError(""); }} className="inline-flex min-h-9 items-center justify-center gap-1 rounded-lg border border-cyan-200 bg-cyan-50 px-2.5 text-xs font-black text-cyan-700 hover:bg-cyan-100" title="Upload document"><FiUploadCloud size={14} /> Upload</button>
                      <button type="button" onClick={() => { setDeleteTarget(contract); setDeleteReason(""); }} className="inline-flex min-h-9 items-center justify-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 text-xs font-black text-rose-700 hover:bg-rose-100" title={isAdmin ? "Delete contract" : "Admin permission required"}><FiTrash2 size={14} /> Delete</button>
                    </div>
                  </td>
                </tr>
              );
            }) : (
              <tr><td colSpan="6" className="p-6"><EmptyState title="No contracts found" description="Add a contract or adjust your filters to see contract records." /></td></tr>
            )}
          </tbody>
        </table>
        <Pagination currentPage={currentPage} totalItems={filteredContracts.length} pageSize={pageSize} onPageChange={setCurrentPage} onPageSizeChange={setPageSize} />
      </DataTable>

      <Modal isOpen={!!activeCardModal} onClose={() => setActiveCardModal(null)} title="Contract card details">
        {activeCardModal && (() => {
          const records = cardRecords[activeCardModal] || [];
          return (
            <div className="space-y-4">
              <div className="rounded-2xl border border-[#D9DCE6] bg-[#F8F9FC] p-4">
                <p className="text-xs font-black uppercase tracking-wider text-slate-500">Contracts in this card</p>
                <div className="mt-3 grid gap-3 sm:grid-cols-3">
                  <div className="rounded-xl bg-white p-3 shadow-sm"><p className="text-[11px] font-black uppercase text-slate-500">Records</p><p className="mt-1 text-xl font-black text-slate-950">{records.length}</p></div>
                  <div className="rounded-xl bg-white p-3 shadow-sm"><p className="text-[11px] font-black uppercase text-violet-700">Value</p><p className="num-tabular mt-1 text-xl font-black text-slate-950">{money(records.reduce((sum, contract) => sum + contract.contractValue, 0))}</p></div>
                  <div className="rounded-xl bg-white p-3 shadow-sm"><p className="text-[11px] font-black uppercase text-cyan-700">Documents</p><p className="mt-1 text-xl font-black text-slate-950">{records.reduce((sum, contract) => sum + contract.documentCount, 0)}</p></div>
                </div>
              </div>
              <div className="max-h-[28rem] overflow-y-auto rounded-xl border border-slate-200">
                <table className="w-full min-w-[760px] text-left text-xs">
                  <thead className="sticky top-0 bg-[#F0F1F6] font-bold uppercase tracking-wider text-slate-600">
                    <tr><th className="p-3">Contract</th><th className="p-3">Client / project</th><th className="p-3">Dates</th><th className="p-3 text-right">Value</th><th className="p-3 text-center">Docs</th><th className="p-3">Status</th></tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {records.length ? records.map((contract) => (
                      <tr key={contract.id} className="hover:bg-slate-50">
                        <td className="p-3"><p className="font-bold text-slate-900">{contract.title || "Untitled contract"}</p><p className="text-[11px] text-slate-500">{contract.contractNumber || "No number"}</p></td>
                        <td className="p-3"><p className="font-bold text-slate-800">{contract.client?.clientName || contract.project?.client?.clientName || "Unlinked client"}</p><p className="text-[11px] text-slate-500">{contract.project?.projectName || "Client-owned contract"}</p></td>
                        <td className="p-3 text-slate-600">{readableDate(contract.contractDate, "Not recorded")} / {readableDate(contract.startDate)} to {readableDate(contract.endDate, "Open")}</td>
                        <td className="p-3 text-right font-bold text-slate-900">{money(contract.contractValue, contract.currency)}</td>
                        <td className="p-3 text-center font-bold text-slate-700">{contract.documentCount}</td>
                        <td className="p-3"><StatusBadge status={contract.derivedStatus || contract.status} /></td>
                      </tr>
                    )) : (
                      <tr><td colSpan="6" className="p-6 text-center text-sm font-bold text-slate-500">No records available for this card with the current filters.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
              <div className="flex justify-end pt-2"><ActionButton variant="secondary" onClick={() => setActiveCardModal(null)}>Close</ActionButton></div>
            </div>
          );
        })()}
      </Modal>

      <Modal isOpen={adding} onClose={closeCreate} title="Add Contract">
        <div className="mb-4 grid gap-4 sm:grid-cols-2">
          <label className="text-xs font-bold uppercase tracking-wide text-slate-600">Client *<select className="mt-1 h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100" value={selectedClientId} required onChange={(event) => { setSelectedClientId(event.target.value); setSelectedProjectId(""); }}><option value="">Select client</option>{clients.map((client) => <option key={client.id} value={client.id}>{client.clientName}</option>)}</select></label>
          <label className="text-xs font-bold uppercase tracking-wide text-slate-600">Project *<select className="mt-1 h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100 disabled:bg-slate-50 disabled:text-slate-400" value={selectedProjectId} required disabled={!selectedClientId} onChange={(event) => setSelectedProjectId(event.target.value)}><option value="">{selectedClientId ? "Select project" : "Select a client first"}</option>{availableProjects.map((project) => <option key={project.id} value={project.id}>{project.projectName}</option>)}</select>{selectedClientId && !availableProjects.length && <span className="mt-1 block text-xs font-medium normal-case tracking-normal text-slate-500">This client has no projects. Create a project before adding a contract.</span>}</label>
        </div>
        <ContractForm canSubmit={Boolean(selectedClientId && selectedProjectId)} submitDisabledMessage="Select a client and project before creating the contract." onCancel={closeCreate} onSubmit={create} />
      </Modal>

      <Modal isOpen={Boolean(uploadTarget)} onClose={closeUpload} title="Upload Contract Document">
        <form onSubmit={submitUpload} className="space-y-4">
          <div className="rounded-2xl border border-cyan-200 bg-cyan-50 p-4">
            <p className="text-xs font-black uppercase tracking-wide text-cyan-800">Document target</p>
            <p className="mt-1 text-base font-black text-slate-950">{uploadTarget?.title || uploadTarget?.contractNumber || "Selected contract"}</p>
            <p className="mt-1 text-sm font-semibold text-slate-600">{uploadTarget?.client?.clientName || uploadTarget?.project?.client?.clientName || "Linked client"} / {uploadTarget?.project?.projectName || "Client-owned contract"}</p>
          </div>
          {uploadError && <p className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">{uploadError}</p>}
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="text-xs font-bold uppercase tracking-wide text-slate-600">
              Document file *
              <input type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" onChange={(event) => setUpload((current) => ({ ...current, file: event.target.files?.[0] || null }))} className="mt-1 w-full rounded-lg border border-slate-200 bg-white p-2 text-sm outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100" />
            </label>
            <label className="text-xs font-bold uppercase tracking-wide text-slate-600">
              Document type *
              <select value={upload.documentType} onChange={(event) => setUpload((current) => ({ ...current, documentType: event.target.value }))} className="mt-1 h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100">
                {uploadTypes.map((type) => <option key={type}>{type}</option>)}
              </select>
            </label>
          </div>
          <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
            Description
            <textarea value={upload.description} onChange={(event) => setUpload((current) => ({ ...current, description: event.target.value }))} placeholder="Optional note about this document" className="mt-1 min-h-24 w-full rounded-lg border border-slate-200 bg-white p-3 text-sm outline-none focus:border-violet-400" />
          </label>
          <div className="flex justify-end gap-3">
            <ActionButton type="button" variant="secondary" disabled={uploading} onClick={closeUpload}>Cancel</ActionButton>
            <ActionButton type="submit" icon={upload.documentType === "Signed Contract" ? FiUploadCloud : FiFilePlus} disabled={uploading}>{uploading ? "Uploading..." : "Upload Document"}</ActionButton>
          </div>
        </form>
      </Modal>

      <Modal isOpen={Boolean(reviewTarget)} onClose={() => setReviewTarget(null)} title="Review Uploaded Documents">
        <div className="space-y-4">
          <div className="rounded-2xl border border-violet-200 bg-violet-50 p-4">
            <p className="text-xs font-black uppercase tracking-wide text-violet-800">Contract</p>
            <p className="mt-1 text-base font-black text-slate-950">{reviewTarget?.title || reviewTarget?.contractNumber || "Selected contract"}</p>
            <p className="mt-1 text-sm font-semibold text-slate-600">{reviewTarget?.client?.clientName || reviewTarget?.project?.client?.clientName || "Linked client"}</p>
          </div>
          {reviewTarget?.documents?.length ? (
            <div className="overflow-hidden rounded-xl border border-slate-200">
              <table className="w-full text-left text-sm">
                <thead className="bg-[#F0F1F6] text-xs uppercase tracking-wider text-[#555B69]">
                  <tr><th className="p-3">Document</th><th className="p-3">Type</th><th className="p-3">Date</th><th className="p-3 text-right">Action</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {reviewTarget.documents.map((document) => (
                    <tr key={document.id}>
                      <td className="p-3"><p className="font-black text-slate-900">{document.originalFilename}</p>{document.description && <p className="mt-1 text-xs font-semibold text-slate-500">{document.description}</p>}</td>
                      <td className="p-3"><span className="rounded-lg bg-cyan-50 px-2 py-1 text-xs font-black text-cyan-700">{document.documentType}</span></td>
                      <td className="p-3 text-xs font-bold text-slate-600">{readableDate(document.createdAt, "Not recorded")}</td>
                      <td className="p-3 text-right"><ActionButton variant="secondary" icon={FiEye} onClick={() => reviewDocument(document)}>Open</ActionButton></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState title="No uploaded documents" description="Upload a document for this contract, then review it here." />
          )}
          <div className="flex justify-end">
            <ActionButton variant="secondary" onClick={() => setReviewTarget(null)}>Close</ActionButton>
          </div>
        </div>
      </Modal>

      <Modal isOpen={Boolean(deleteTarget)} onClose={() => { if (!deleting) { setDeleteTarget(null); setDeleteReason(""); } }} title="Delete Contract">
        <div className="space-y-3">
          <p className="text-sm text-slate-600">Delete <strong className="text-slate-950">{deleteTarget?.title || deleteTarget?.contractNumber}</strong>?</p>
          {!isAdmin && <p className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">Only an Admin can delete contract records.</p>}
          <div className={`rounded-2xl border p-4 ${isProtectedContract(deleteTarget || {}) ? "border-amber-200 bg-amber-50" : "border-emerald-200 bg-emerald-50"}`}>
            <p className={`text-xs font-black uppercase tracking-wide ${isProtectedContract(deleteTarget || {}) ? "text-amber-800" : "text-emerald-800"}`}>
              {isProtectedContract(deleteTarget || {}) ? "Linked workflow information" : "Draft contract record"}
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              <div className="rounded-xl bg-white/80 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Status</p><p className="mt-1 text-sm font-black text-slate-950">{deleteTarget?.status || "Draft"}</p></div>
              <div className="rounded-xl bg-white/80 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Documents</p><p className="mt-1 text-sm font-black text-slate-950">{deleteTarget?.documentCount || 0}</p></div>
              <div className="rounded-xl bg-white/80 p-3"><p className="text-[11px] font-black uppercase text-slate-500">Value</p><p className="mt-1 text-sm font-black text-slate-950">{money(deleteTarget?.contractValue, deleteTarget?.currency)}</p></div>
            </div>
            <p className={`mt-3 text-xs font-bold ${isProtectedContract(deleteTarget || {}) ? "text-amber-800" : "text-emerald-800"}`}>{isProtectedContract(deleteTarget || {}) ? "Sent, signed, active, or invoiced contracts are protected by the backend and cannot be deleted." : "The application will still require a proper reason before deleting this draft contract."}</p>
          </div>
          <label className="block">
            <span className="text-xs font-black uppercase tracking-wide text-slate-500">Reason for deletion</span>
            <textarea className="mt-2 min-h-24 w-full rounded-xl border border-slate-200 bg-white p-3 text-sm font-semibold text-slate-700 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100" value={deleteReason} onChange={(event) => setDeleteReason(event.target.value)} placeholder="Enter the reason before deleting this contract record" />
          </label>
        </div>
        <div className="mt-6 flex justify-end gap-3"><ActionButton variant="secondary" disabled={deleting} onClick={() => { setDeleteTarget(null); setDeleteReason(""); }}>Cancel</ActionButton><ActionButton variant="danger" icon={FiTrash2} disabled={deleting || !isAdmin || !deleteReason.trim()} onClick={confirmDelete}>{deleting ? "Deleting..." : "Delete Contract"}</ActionButton></div>
      </Modal>
    </div>
  );
}
