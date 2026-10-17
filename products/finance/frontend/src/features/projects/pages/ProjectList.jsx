import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FiBriefcase, FiCalendar, FiClock, FiDownload, FiEdit2, FiEye, FiFileText, FiFolder, FiPlus, FiTrash2, FiUserCheck } from "react-icons/fi";
import { getProjects, createProject, updateProject, deleteProject } from "../services/projectService";
import Modal from "../../../components/ui/Modal";
import ProjectForm from "../components/ProjectForm";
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
const dateKey = (value) => {
  const date = value ? new Date(value) : null;
  return date && !Number.isNaN(date.getTime()) ? date.toISOString().slice(0, 10) : "";
};
const monthKey = (value) => dateKey(value).slice(0, 7);
const yearKey = (value) => dateKey(value).slice(0, 4);
const readableDate = (value, fallback = "Not set") => {
  const date = value ? new Date(value) : null;
  return date && !Number.isNaN(date.getTime()) ? date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : fallback;
};
const withinDateRange = (date, start, end) => {
  if (!date) return false;
  if (start && date < start) return false;
  if (end && date > end) return false;
  return true;
};
const getComputedStatus = (project) => {
  if (project.status === "Completed") return "Completed";
  if (project.endDate && dateKey(project.endDate) < dateKey(new Date())) return "Overdue";
  return project.status || "Not Started";
};
const ownerLabel = (project) => project.client ? "Client" : project.student ? "Student" : "Unlinked";
const ownerName = (project) => project.client?.clientName || project.student?.name || "No owner linked";
const ownerDetail = (project) => project.client?.company || project.student?.course || project.client?.email || project.student?.email || "";
const deleteConnections = (checks = {}) => [
  { label: "Contracts", count: Number(checks.contractCount) || 0 },
  { label: "Invoices", count: Number(checks.invoiceCount) || 0 },
];
const hasDeleteConnections = (checks = {}) => deleteConnections(checks).some((item) => item.count > 0);

export default function ProjectList() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const isAdmin = user?.role === "Admin";
  const { addToast } = useToast();
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [ownerFilter, setOwnerFilter] = useState("all");
  const [dateFilterMode, setDateFilterMode] = useState("all");
  const [dateFilterValue, setDateFilterValue] = useState("");
  const [dateRangeStart, setDateRangeStart] = useState("");
  const [dateRangeEnd, setDateRangeEnd] = useState("");
  const [editingProject, setEditingProject] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteReason, setDeleteReason] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [activeCardModal, setActiveCardModal] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const normalizeProject = (project) => ({
    ...project,
    budget: Number(project.budget) || 0,
    computedStatus: getComputedStatus(project),
    deletionCheck: {
      contractCount: Number(project.deletionCheck?.contractCount) || 0,
      invoiceCount: Number(project.deletionCheck?.invoiceCount) || 0,
    },
  });

  const fetchProjects = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getProjects();
      setProjects(data.map(normalizeProject));
    } catch (err) {
      addToast(err.response?.data?.message || "Failed to load projects", "error");
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  useEffect(() => { fetchProjects(); }, [fetchProjects]);
  useEffect(() => { setCurrentPage(1); }, [dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, ownerFilter, searchTerm, statusFilter]);

  const filteredProjects = useMemo(() => {
    const term = searchTerm.toLowerCase();
    return projects.filter((project) => {
      const matchesSearch = [project.projectName, ownerName(project), ownerDetail(project), project.status].some((value) => String(value || "").toLowerCase().includes(term));
      const matchesStatus = statusFilter === "all" || project.computedStatus === statusFilter || project.status === statusFilter;
      const matchesOwner = ownerFilter === "all" || ownerLabel(project).toLowerCase() === ownerFilter;
      const projectDate = dateKey(project.startDate || project.createdAt);
      const matchesDate = dateFilterMode === "all"
        || (dateFilterMode === "day" && projectDate === dateFilterValue)
        || (dateFilterMode === "month" && monthKey(project.startDate || project.createdAt) === dateFilterValue)
        || (dateFilterMode === "year" && yearKey(project.startDate || project.createdAt) === dateFilterValue)
        || (dateFilterMode === "range" && withinDateRange(projectDate, dateRangeStart, dateRangeEnd));
      return matchesSearch && matchesStatus && matchesOwner && matchesDate;
    });
  }, [dateFilterMode, dateFilterValue, dateRangeEnd, dateRangeStart, ownerFilter, projects, searchTerm, statusFilter]);

  const paginatedProjects = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredProjects.slice(start, start + pageSize);
  }, [currentPage, filteredProjects, pageSize]);

  const totalProjects = filteredProjects.length;
  const inProgressCount = filteredProjects.filter((project) => project.computedStatus === "In Progress").length;
  const completedCount = filteredProjects.filter((project) => project.computedStatus === "Completed").length;
  const overdueCount = filteredProjects.filter((project) => project.computedStatus === "Overdue").length;
  const totalBudget = filteredProjects.reduce((sum, project) => sum + project.budget, 0);
  const clientLinkedCount = filteredProjects.filter((project) => project.clientId || project.client).length;
  const linkedContractCount = filteredProjects.reduce((sum, project) => sum + project.deletionCheck.contractCount, 0);
  const linkedInvoiceCount = filteredProjects.reduce((sum, project) => sum + project.deletionCheck.invoiceCount, 0);
  const activeShare = totalProjects > 0 ? Math.round((inProgressCount / totalProjects) * 100) : 0;
  const completedShare = totalProjects > 0 ? Math.round((completedCount / totalProjects) * 100) : 0;

  const cardRecords = {
    total: filteredProjects,
    in_progress: filteredProjects.filter((project) => project.computedStatus === "In Progress"),
    completed: filteredProjects.filter((project) => project.computedStatus === "Completed"),
    overdue: filteredProjects.filter((project) => project.computedStatus === "Overdue"),
    budget: filteredProjects.filter((project) => project.budget > 0),
  };

  const handleSave = async (payload) => {
    if (editingProject) {
      await updateProject(editingProject.id, payload);
      addToast("Project updated successfully", "success");
    } else {
      await createProject(payload);
      addToast("Project created successfully", "success");
    }
    setFormOpen(false);
    setEditingProject(null);
    fetchProjects();
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    if (!isAdmin) {
      addToast("Only an Admin can delete project records.", "error");
      return;
    }
    if (hasDeleteConnections(deleteTarget.deletionCheck)) {
      addToast("This project has connected contracts or invoices and cannot be deleted.", "error");
      return;
    }
    if (!deleteReason.trim()) {
      addToast("Please enter a deletion reason.", "error");
      return;
    }
    await deleteProject(deleteTarget.id, deleteReason.trim());
    addToast("Project deleted successfully", "success");
    setDeleteTarget(null);
    setDeleteReason("");
    fetchProjects();
  };

  if (loading) return <LoadingState text="Loading projects..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        tone="purple"
        eyebrow="Finance & Ops"
        title="Project Records"
        description="Track client projects with budgets, timelines, linked contracts, invoices, and audit-safe deletion."
        actions={
          <>
            <ActionButton variant="secondary" icon={FiDownload} onClick={() => exportToExcel(filteredProjects, "Projects_Export")}>Export</ActionButton>
            <ActionButton icon={FiPlus} onClick={() => { setEditingProject(null); setFormOpen(true); }}>Add Project</ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-5">
        {[
          { id: "total", label: "Total Projects", value: totalProjects, note: `${clientLinkedCount} client-linked`, meta: "Project base", icon: FiFolder, iconTone: "bg-blue-600 text-white shadow-blue-200", card: "border-blue-300 bg-[linear-gradient(135deg,#DBEAFE_0%,#F8FBFF_48%,#BFDBFE_100%)]", accent: "bg-blue-600" },
          { id: "in_progress", label: "In Progress", value: inProgressCount, note: `${activeShare}% active`, meta: "Live work", icon: FiClock, iconTone: "bg-cyan-600 text-white shadow-cyan-200", card: "border-cyan-300 bg-[linear-gradient(135deg,#CFFAFE_0%,#F7FEFF_48%,#A5F3FC_100%)]", accent: "bg-cyan-600" },
          { id: "completed", label: "Completed", value: completedCount, note: `${completedShare}% delivered`, meta: "Finished", icon: FiUserCheck, iconTone: "bg-emerald-600 text-white shadow-emerald-200", card: "border-emerald-300 bg-[linear-gradient(135deg,#D1FAE5_0%,#F7FFFB_48%,#A7F3D0_100%)]", accent: "bg-emerald-600" },
          { id: "overdue", label: "Overdue", value: overdueCount, note: overdueCount ? "Needs review" : "No overdue projects", meta: "Risk watch", icon: FiClock, iconTone: "bg-rose-600 text-white shadow-rose-200", card: "border-rose-300 bg-[linear-gradient(135deg,#FFE4E6_0%,#FFFAFA_48%,#FECDD3_100%)]", accent: "bg-rose-600" },
          { id: "budget", label: "Total Budget", value: inr(totalBudget), note: `${linkedContractCount} contracts, ${linkedInvoiceCount} invoices`, meta: "Budget", icon: FiBriefcase, iconTone: "bg-amber-500 text-white shadow-amber-200", card: "border-amber-300 bg-[linear-gradient(135deg,#FEF3C7_0%,#FFFCF2_48%,#FDE68A_100%)]", accent: "bg-amber-500" },
        ].map(({ id, label, value, note, meta, icon: Icon, iconTone, card, accent }) => (
          <button key={id} type="button" onClick={() => setActiveCardModal(id)} className={`group relative min-h-[148px] overflow-hidden rounded-2xl border p-4 text-left shadow-[0_12px_30px_rgba(15,23,42,0.08)] transition hover:-translate-y-1 hover:shadow-[0_18px_38px_rgba(15,23,42,0.14)] ${card}`}>
            <span className={`absolute inset-x-0 top-0 h-1 ${accent}`} aria-hidden="true" />
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <span className="inline-flex rounded-full bg-white/80 px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-slate-500 shadow-sm">{meta}</span>
                <p className="mt-3 text-sm font-black text-slate-600">{label}</p>
                <p className="num-tabular mt-1 break-words text-[28px] font-black leading-tight text-slate-950">{value}</p>
              </div>
              <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-2xl shadow-lg ${iconTone}`}><Icon size={20} aria-hidden="true" /></span>
            </div>
            <div className="mt-4 flex items-center justify-between gap-3">
              <p className="min-w-0 truncate text-xs font-bold text-slate-500">{note}</p>
              <span className="shrink-0 text-[10px] font-black uppercase text-violet-700 opacity-0 transition group-hover:opacity-100">Details</span>
            </div>
          </button>
        ))}
      </div>

      <FilterBar searchTerm={searchTerm} onSearchChange={setSearchTerm} searchPlaceholder="Search projects by name, owner, company, course...">
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
          <option value="all">All Statuses</option>
          <option value="Not Started">Not Started</option>
          <option value="In Progress">In Progress</option>
          <option value="Completed">Completed</option>
          <option value="Delayed">Delayed</option>
          <option value="Overdue">Overdue</option>
        </select>
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={ownerFilter} onChange={(event) => setOwnerFilter(event.target.value)}>
          <option value="all">All Owners</option>
          <option value="client">Client Projects</option>
        </select>
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={dateFilterMode} onChange={(event) => { setDateFilterMode(event.target.value); setDateFilterValue(""); setDateRangeStart(""); setDateRangeEnd(""); }}>
          <option value="all">All Start Dates</option>
          <option value="day">Start Day</option>
          <option value="month">Start Month</option>
          <option value="year">Start Year</option>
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
              <th className="w-[30%] px-4 py-3">Project details</th>
              <th className="w-[24%] px-4 py-3">Owner</th>
              <th className="w-[20%] px-4 py-3">Timeline</th>
              <th className="w-[14%] px-4 py-3">Finance links</th>
              <th className="w-[12%] px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {paginatedProjects.length ? paginatedProjects.map((project) => {
              const isOverdue = project.computedStatus === "Overdue";
              return (
                <tr key={project.id} className="transition-colors hover:bg-[var(--purple-50)]">
                  <td className="px-4 py-4 align-top">
                    <div className="rounded-xl bg-slate-50/80 p-3">
                      <p className="break-words text-base font-black text-slate-950">{project.projectName}</p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        <StatusBadge status={project.computedStatus} />
                        {isOverdue && <span className="rounded-full bg-rose-100 px-2 py-1 text-[11px] font-black text-rose-800">Past end date</span>}
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <div className={project.client ? "rounded-xl bg-sky-50/80 p-3" : project.student ? "rounded-xl bg-violet-50/80 p-3" : "rounded-xl bg-slate-50 p-3"}>
                      <span className="inline-flex rounded-full bg-white px-2.5 py-1 text-[11px] font-black uppercase text-slate-600">{ownerLabel(project)}</span>
                      <p className="mt-2 break-words text-sm font-black text-slate-950">{ownerName(project)}</p>
                      {ownerDetail(project) && <p className="mt-1 break-words text-xs font-semibold text-slate-600">{ownerDetail(project)}</p>}
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <div className="rounded-xl bg-emerald-50/70 p-3 text-xs font-semibold text-slate-600">
                      <p>Started <strong className="block text-sm text-slate-900">{readableDate(project.startDate)}</strong></p>
                      <p className="mt-2">Ends <strong className={`block text-sm ${isOverdue ? "text-rose-700" : "text-slate-900"}`}>{readableDate(project.endDate, "Ongoing")}</strong></p>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <div className="rounded-xl bg-amber-50/80 p-3">
                      <p className="text-[11px] font-black uppercase tracking-wide text-amber-700">Project budget</p>
                      <p className="num-tabular mt-1 text-sm font-black text-slate-950">{project.budget > 0 ? inr(project.budget) : "Not set"}</p>
                      <div className="mt-3 space-y-1.5 text-xs font-bold text-slate-600">
                        <p className="flex items-center justify-between gap-2"><span>Contracts</span><strong className="text-slate-950">{project.deletionCheck.contractCount}</strong></p>
                        <p className="flex items-center justify-between gap-2"><span>Invoices</span><strong className="text-slate-950">{project.deletionCheck.invoiceCount}</strong></p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <div className="flex justify-end gap-2">
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-violet-50 hover:text-violet-700" onClick={() => navigate(`/projects/${project.id}`)} title="View"><FiEye /></button>
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-[var(--purple-100)] hover:text-[var(--purple-700)]" onClick={() => { setEditingProject(project); setFormOpen(true); }} title="Edit"><FiEdit2 /></button>
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-700" onClick={() => { setDeleteTarget(project); setDeleteReason(""); }} title={isAdmin ? "Delete" : "Admin permission required"}><FiTrash2 /></button>
                    </div>
                  </td>
                </tr>
              );
            }) : (
              <tr><td colSpan="5" className="p-6"><EmptyState title="No projects found" description="Add a project or adjust your filters to see results." /></td></tr>
            )}
          </tbody>
        </table>
        <Pagination currentPage={currentPage} totalItems={filteredProjects.length} pageSize={pageSize} onPageChange={setCurrentPage} onPageSizeChange={setPageSize} />
      </DataTable>

      <Modal isOpen={!!activeCardModal} onClose={() => setActiveCardModal(null)} title="Project card details">
        {activeCardModal && (() => {
          const records = cardRecords[activeCardModal] || [];
          return (
            <div className="space-y-4">
              <div className="rounded-2xl border border-[#D9DCE6] bg-[#F8F9FC] p-4">
                <p className="text-xs font-black uppercase tracking-wider text-slate-500">Projects in this card</p>
                <div className="mt-3 grid gap-3 sm:grid-cols-3">
                  <div className="rounded-xl bg-white p-3 shadow-sm"><p className="text-[11px] font-black uppercase text-slate-500">Records</p><p className="mt-1 text-xl font-black text-slate-950">{records.length}</p></div>
                  <div className="rounded-xl bg-white p-3 shadow-sm"><p className="text-[11px] font-black uppercase text-violet-700">Budget</p><p className="num-tabular mt-1 text-xl font-black text-slate-950">{inr(records.reduce((sum, project) => sum + project.budget, 0))}</p></div>
                  <div className="rounded-xl bg-white p-3 shadow-sm"><p className="text-[11px] font-black uppercase text-amber-700">Linked records</p><p className="mt-1 text-xl font-black text-slate-950">{records.reduce((sum, project) => sum + project.deletionCheck.contractCount + project.deletionCheck.invoiceCount, 0)}</p></div>
                </div>
              </div>
              <div className="max-h-[28rem] overflow-y-auto rounded-xl border border-slate-200">
                <table className="w-full min-w-[760px] text-left text-xs">
                  <thead className="sticky top-0 bg-[#F0F1F6] font-bold uppercase tracking-wider text-slate-600">
                    <tr><th className="p-3">Project</th><th className="p-3">Owner</th><th className="p-3">Timeline</th><th className="p-3 text-right">Budget</th><th className="p-3 text-center">Links</th><th className="p-3">Status</th></tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {records.length ? records.map((project) => (
                      <tr key={project.id} className="hover:bg-slate-50">
                        <td className="p-3 font-bold text-slate-900">{project.projectName}</td>
                        <td className="p-3"><p className="font-bold text-slate-800">{ownerName(project)}</p><p className="text-[11px] text-slate-500">{ownerLabel(project)}</p></td>
                        <td className="p-3 text-slate-600">{readableDate(project.startDate)} to {readableDate(project.endDate, "Ongoing")}</td>
                        <td className="p-3 text-right font-bold text-slate-900">{project.budget > 0 ? inr(project.budget) : "No budget"}</td>
                        <td className="p-3 text-center font-bold text-slate-700">{project.deletionCheck.contractCount} contracts / {project.deletionCheck.invoiceCount} invoices</td>
                        <td className="p-3"><StatusBadge status={project.computedStatus} /></td>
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

      <Modal isOpen={formOpen} onClose={() => setFormOpen(false)} title={editingProject ? "Edit Project" : "Add Project"} modalClassName="project-form-modal">
        <ProjectForm initialData={editingProject} onSubmit={handleSave} onCancel={() => setFormOpen(false)} />
      </Modal>

      <Modal isOpen={!!deleteTarget} onClose={() => { setDeleteTarget(null); setDeleteReason(""); }} title="Delete Project">
        <div className="space-y-4">
          <p className="text-sm text-slate-600">Delete project <span className="font-bold text-slate-950">{deleteTarget?.projectName}</span>? This action cannot be undone.</p>
          {!isAdmin && <p className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">Only an Admin can delete project records.</p>}
          <div className={`rounded-2xl border p-4 ${hasDeleteConnections(deleteTarget?.deletionCheck) ? "border-amber-200 bg-amber-50" : "border-emerald-200 bg-emerald-50"}`}>
            <p className={`text-xs font-black uppercase tracking-wide ${hasDeleteConnections(deleteTarget?.deletionCheck) ? "text-amber-800" : "text-emerald-800"}`}>
              {hasDeleteConnections(deleteTarget?.deletionCheck) ? "Connected records found" : "No connected financial records"}
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {deleteConnections(deleteTarget?.deletionCheck).map((item) => (
                <div key={item.label} className="rounded-xl bg-white/80 p-3">
                  <p className="text-[11px] font-black uppercase text-slate-500">{item.label}</p>
                  <p className="mt-1 text-lg font-black text-slate-950">{item.count}</p>
                </div>
              ))}
            </div>
            {hasDeleteConnections(deleteTarget?.deletionCheck) && <p className="mt-3 text-xs font-bold text-amber-800">Deletion is blocked because this project is connected with contract or invoice history.</p>}
          </div>
          <label className="block">
            <span className="text-xs font-black uppercase tracking-wide text-slate-500">Reason for deletion</span>
            <textarea className="mt-2 min-h-24 w-full rounded-xl border border-slate-200 bg-white p-3 text-sm font-semibold text-slate-700 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100" value={deleteReason} onChange={(event) => setDeleteReason(event.target.value)} placeholder="Enter the reason before deleting this project record" />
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
