import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { FiAlertCircle, FiCalendar, FiCreditCard, FiDownload, FiEdit2, FiEye, FiPlus, FiTrash2, FiUserCheck, FiUsers } from "react-icons/fi";
import { getStudents, createStudent, updateStudent, deleteStudent } from "../services/studentService";
import Modal from "../../../components/ui/Modal";
import StudentForm from "../components/StudentForm";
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
const formatDate = (value, fallback = "Not set") => {
  const date = new Date(value);
  return value && !Number.isNaN(date.getTime())
    ? date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })
    : fallback;
};
const monthValue = (value) => {
  const date = new Date(value);
  return value && !Number.isNaN(date.getTime()) ? `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}` : "";
};
const yearValue = (value) => {
  const date = new Date(value);
  return value && !Number.isNaN(date.getTime()) ? String(date.getFullYear()) : "";
};
const dateValue = (value) => {
  const date = value ? new Date(value) : null;
  if (!date || Number.isNaN(date.getTime())) return "";
  const pad = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};
const collectionPercent = (student) => {
  const fees = Number(student.fees || 0);
  if (fees <= 0) return 0;
  return Math.min(100, Math.round((Number(student.paidAmount || 0) / fees) * 100));
};
const deleteConnections = (checks = {}) => [
  { label: "Invoices", count: Number(checks.invoiceCount) || 0 },
  { label: "Payments", count: Number(checks.paymentCount) || 0 },
  { label: "Projects", count: Number(checks.projectCount) || 0 },
];
const hasDeleteConnections = (checks = {}) => deleteConnections(checks).some((item) => item.count > 0);
const standardCourses = [
  "Python Full Stack Development",
  "AI & ML",
  "Gen AI & Agentic AI",
  "Digital Marketing",
  "Prompt Engineering & AI Tools Mastery",
  "Data Science & Analytics",
];

export default function StudentFinance() {
  const { user } = useAuth();
  const isAdmin = user?.role === "Admin";
  const { addToast } = useToast();
  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [courseFilter, setCourseFilter] = useState("all");
  const [joiningFilterType, setJoiningFilterType] = useState("all");
  const [joiningDay, setJoiningDay] = useState("");
  const [joiningMonth, setJoiningMonth] = useState("");
  const [joiningYear, setJoiningYear] = useState("");
  const [editingStudent, setEditingStudent] = useState(null);
  const [viewStudent, setViewStudent] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteReason, setDeleteReason] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [activeCardModal, setActiveCardModal] = useState(null);

  // Pagination states
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const normalizeStudent = useCallback((student) => ({
    ...student,
    fees: Number(student.fees) || 0,
    paidAmount: Number(student.paidAmount) || 0,
    outstandingBalance: Number(student.outstandingBalance) || 0,
    status: student.status || "Active",
    deletionCheck: {
      invoiceCount: Number(student.deletionCheck?.invoiceCount ?? student.invoiceCount) || 0,
      paymentCount: Number(student.deletionCheck?.paymentCount ?? student.paymentCount) || 0,
      projectCount: Number(student.deletionCheck?.projectCount) || 0,
    },
  }), []);

  const fetchStudents = useCallback(async () => {
    setLoading(true);
    try {
      const data = await getStudents();
      setStudents(data.map(normalizeStudent));
    } catch (err) {
      addToast(err.response?.data?.message || "Failed to load students", "error");
    } finally {
      setLoading(false);
    }
  }, [addToast, normalizeStudent]);

  useEffect(() => { fetchStudents(); }, [fetchStudents]);

  // Reset pagination to page 1 whenever filters change
  useEffect(() => {
    setCurrentPage(1);
  }, [searchTerm, statusFilter, courseFilter, joiningFilterType, joiningDay, joiningMonth, joiningYear]);

  const filteredStudents = useMemo(() => {
    const term = searchTerm.toLowerCase();
    return students.filter((student) => {
      const matchesSearch = [student.name, student.email, student.course, student.phone].some((value) =>
        String(value || "").toLowerCase().includes(term)
      );
      const matchesStatus = statusFilter === "all" || student.status === statusFilter;
      const matchesCourse = courseFilter === "all" || student.course === courseFilter;
      const joinedAt = student.createdAt || student.updatedAt;
      const matchesJoiningDate =
        joiningFilterType === "all"
        || (joiningFilterType === "day" && dateValue(joinedAt) === joiningDay)
        || (joiningFilterType === "month" && monthValue(joinedAt) === joiningMonth)
        || (joiningFilterType === "year" && yearValue(joinedAt) === joiningYear);
      return matchesSearch && matchesStatus && matchesCourse && matchesJoiningDate;
    });
  }, [courseFilter, joiningDay, joiningFilterType, joiningMonth, joiningYear, searchTerm, statusFilter, students]);

  const paginatedStudents = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredStudents.slice(start, start + pageSize);
  }, [filteredStudents, currentPage, pageSize]);

  const courses = useMemo(() => [...new Set([...standardCourses, ...students.map((student) => student.course).filter(Boolean)])], [students]);
  const totalFees = students.reduce((sum, student) => sum + student.fees, 0);
  const totalPaid = students.reduce((sum, student) => sum + student.paidAmount, 0);
  const totalOutstanding = students.reduce((sum, student) => sum + student.outstandingBalance, 0);
  const activeCount = students.filter((student) => student.status === "Active").length;
  const inactiveCount = students.length - activeCount;
  const outstandingCount = students.filter((student) => student.outstandingBalance > 0).length;
  const collectionRate = totalFees > 0 ? Math.round((totalPaid / totalFees) * 100) : 0;

  const handleSave = async (payload) => {
    if (editingStudent) {
      await updateStudent(editingStudent.id, payload);
      addToast("Student updated successfully", "success");
    } else {
      await createStudent(payload);
      addToast("Student added successfully", "success");
    }
    setFormOpen(false);
    setEditingStudent(null);
    fetchStudents();
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    if (!isAdmin) {
      addToast("Only an Admin can delete student records.", "error");
      return;
    }
    if (hasDeleteConnections(deleteTarget.deletionCheck)) {
      addToast("This student has connected financial records and cannot be deleted.", "error");
      return;
    }
    if (!deleteReason.trim()) {
      addToast("Please enter a deletion reason.", "error");
      return;
    }
    await deleteStudent(deleteTarget.id, deleteReason.trim());
    addToast("Student deleted successfully", "success");
    setDeleteTarget(null);
    setDeleteReason("");
    fetchStudents();
  };

  if (loading) return <LoadingState text="Loading student finance..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        tone="mint"
        eyebrow="Student Finance"
        title="Student Finance"
        description="Manage student records, fee invoices, outstanding balances, and account activity."
        actions={
          <>
            <ActionButton variant="secondary" icon={FiDownload} onClick={() => exportToExcel(filteredStudents, "Students_Export")}>Export</ActionButton>
            <Link to="/invoice/create" className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-violet-200 bg-violet-50 px-4 text-sm font-black text-violet-800 transition hover:bg-violet-100">
              <FiCreditCard /> Raise Student Invoice
            </Link>
            <ActionButton icon={FiPlus} onClick={() => { setEditingStudent(null); setFormOpen(true); }}>Add Student</ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {[
          { id: "total_students", title: "Total Students", value: students.length, helper: `${activeCount} active, ${inactiveCount} inactive`, meta: "Student base", icon: FiUsers, card: "border-sky-200 bg-[linear-gradient(135deg,#EFF8FF_0%,#FFFFFF_58%,#DBEAFE_100%)]", accent: "bg-sky-500", iconTone: "bg-sky-600 text-white shadow-sky-200" },
          { id: "total_fees", title: "Total Fees", value: inr(totalFees), helper: `${courses.length} course${courses.length === 1 ? "" : "s"} recorded`, meta: "Fee value", icon: FiUserCheck, card: "border-emerald-200 bg-[linear-gradient(135deg,#ECFDF5_0%,#FFFFFF_58%,#D1FAE5_100%)]", accent: "bg-emerald-500", iconTone: "bg-emerald-600 text-white shadow-emerald-200" },
          { id: "total_paid", title: "Fees Collected", value: inr(totalPaid), helper: `${collectionRate}% collection against fees`, meta: "Collected", icon: FiCreditCard, card: "border-teal-200 bg-[linear-gradient(135deg,#F0FDFA_0%,#FFFFFF_58%,#CCFBF1_100%)]", accent: "bg-teal-500", iconTone: "bg-teal-600 text-white shadow-teal-200" },
          { id: "outstanding", title: "Outstanding", value: inr(totalOutstanding), helper: `${outstandingCount} student${outstandingCount === 1 ? "" : "s"} with balance`, meta: "To collect", icon: FiAlertCircle, card: "border-amber-200 bg-[linear-gradient(135deg,#FFFBEB_0%,#FFFFFF_58%,#FEF3C7_100%)]", accent: "bg-amber-500", iconTone: "bg-amber-500 text-white shadow-amber-200" },
        ].map(({ id, title, value, helper, meta, icon: Icon, card, accent, iconTone }) => (
          <button key={id} type="button" onClick={() => setActiveCardModal(id)} className={`group relative min-h-[148px] overflow-hidden rounded-2xl border p-4 text-left shadow-[0_12px_30px_rgba(15,23,42,0.08)] transition hover:-translate-y-1 hover:shadow-[0_18px_38px_rgba(15,23,42,0.14)] ${card}`}>
            <span className={`absolute inset-x-0 top-0 h-1 ${accent}`} aria-hidden="true" />
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <span className="inline-flex rounded-full bg-white/80 px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-slate-500 shadow-sm">{meta}</span>
                <p className="mt-3 text-sm font-black text-slate-600">{title}</p>
                <p className="num-tabular mt-1 break-words text-[28px] font-black leading-tight text-slate-950">{value}</p>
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

      <div className="flex justify-end">
        <Link to="/invoice/create" className="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-emerald-700 px-4 text-sm font-black text-white hover:bg-emerald-800">
          Raise invoice
        </Link>
      </div>

      <FilterBar searchTerm={searchTerm} onSearchChange={setSearchTerm} searchPlaceholder="Search students by name, email, course...">
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
          <option value="all">All Status</option>
          <option value="Active">Active</option>
          <option value="Inactive">Inactive</option>
        </select>
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={courseFilter} onChange={(event) => setCourseFilter(event.target.value)}>
          <option value="all">All Courses</option>
          {courses.map((course) => <option key={course} value={course}>{course}</option>)}
        </select>
        <select className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={joiningFilterType} onChange={(event) => setJoiningFilterType(event.target.value)}>
          <option value="all">All Joining Dates</option>
          <option value="day">Joining Day</option>
          <option value="month">Joining Month</option>
          <option value="year">Joining Year</option>
        </select>
        {joiningFilterType === "day" && (
          <input type="date" className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={joiningDay} onChange={(event) => setJoiningDay(event.target.value)} />
        )}
        {joiningFilterType === "month" && (
          <input type="month" className="h-11 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={joiningMonth} onChange={(event) => setJoiningMonth(event.target.value)} />
        )}
        {joiningFilterType === "year" && (
          <input type="number" min="2000" max="2100" placeholder="Year" className="h-11 w-28 rounded-xl border border-[var(--border)] bg-[var(--color-brand-card)] px-3 text-sm font-bold text-slate-700" value={joiningYear} onChange={(event) => setJoiningYear(event.target.value)} />
        )}
      </FilterBar>

      <DataTable scroll={false}>
          <table className="w-full table-fixed text-left text-sm">
            <thead className="sticky top-0 z-10 bg-[#F0F1F6] text-xs uppercase tracking-wider text-[#555B69]">
              <tr>
                <th className="w-[30%] px-4 py-3">Student details</th>
                <th className="w-[24%] px-4 py-3">Course & joining</th>
                <th className="w-[24%] px-4 py-3">Fee position</th>
                <th className="w-[12%] px-4 py-3">Status</th>
                <th className="w-[10%] px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {paginatedStudents.length ? paginatedStudents.map((student) => (
                <tr key={student.id} className="transition-colors hover:bg-[var(--purple-50)]">
                  <td className="px-4 py-4 align-top">
                    <div className="rounded-xl bg-slate-50/80 p-3">
                      <p className="break-words text-base font-black text-slate-950">{student.name}</p>
                      <p className="mt-1 break-words text-xs font-semibold text-slate-600">{student.email}</p>
                      <p className="mt-2 inline-flex rounded-lg bg-white px-2 py-1 text-xs font-bold text-slate-600">{student.phone || "No phone recorded"}</p>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <div className="rounded-xl bg-violet-50/80 p-3">
                      <span className="inline-flex max-w-full rounded-full bg-white px-2.5 py-1 text-xs font-black text-violet-700">
                        <span className="truncate">{student.course || "Unassigned"}</span>
                      </span>
                      <div className="mt-3 rounded-lg bg-white px-2.5 py-2">
                        <p className="text-[10px] font-black uppercase tracking-wide text-violet-600">Joined</p>
                        <p className="mt-0.5 inline-flex items-center gap-1 text-sm font-black text-slate-950"><FiCalendar className="text-violet-600" />{formatDate(student.createdAt)}</p>
                      </div>
                      <p className="mt-2 text-xs font-semibold text-slate-600">Fee due: {formatDate(student.feeDueDate)}</p>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top">
                    <div className="rounded-xl bg-emerald-50/70 p-3">
                      <div className="grid gap-2 text-xs font-semibold text-slate-600 sm:grid-cols-3">
                        <span>Fees <strong className="block text-sm text-slate-900">{inr(student.fees)}</strong></span>
                        <span>Paid <strong className="block text-sm text-emerald-700">{inr(student.paidAmount)}</strong></span>
                        <span>Due <strong className="block text-sm text-amber-700">{inr(student.outstandingBalance)}</strong></span>
                      </div>
                      <div className="mt-3">
                        <div className="flex items-center justify-between gap-2 text-[11px] font-black text-slate-600"><span>{collectionPercent(student)}% collected</span><span>{student.outstandingBalance <= 0 && student.fees > 0 ? "Clear" : "Due"}</span></div>
                        <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-white"><div className="h-full rounded-full bg-emerald-500" style={{ width: `${collectionPercent(student)}%` }} /></div>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-4 align-top"><StatusBadge status={student.status} /></td>
                  <td className="px-4 py-4 align-top">
                    <div className="flex justify-end gap-2">
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-sky-50 hover:text-sky-700" onClick={() => setViewStudent(student)} title="View"><FiEye /></button>
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-[var(--purple-100)] hover:text-[var(--purple-700)]" onClick={() => { setEditingStudent(student); setFormOpen(true); }}><FiEdit2 /></button>
                      <button className="rounded-lg p-2 text-slate-500 hover:bg-rose-50 hover:text-rose-700" onClick={() => { setDeleteTarget(student); setDeleteReason(""); }} aria-label={`Delete ${student.name}`} title={isAdmin ? "Delete" : "Admin permission required"}><FiTrash2 /></button>
                    </div>
                  </td>
                </tr>
              )) : (
                <tr><td colSpan="5" className="p-6"><EmptyState title="No students found" description="Add a student or adjust your filters to see results." /></td></tr>
              )}
            </tbody>
          </table>
          <Pagination
            currentPage={currentPage}
            totalItems={filteredStudents.length}
            pageSize={pageSize}
            onPageChange={setCurrentPage}
            onPageSizeChange={setPageSize}
          />
      </DataTable>

      {/* StatCard Detail Popup Modal */}
      <Modal
        isOpen={!!activeCardModal}
        onClose={() => setActiveCardModal(null)}
        title={
          activeCardModal === 'total_students' ? 'All Registered Students' :
          activeCardModal === 'total_fees' ? 'Course Fees Breakdown' :
          activeCardModal === 'total_paid' ? 'Completed Payments Breakdown' :
          'Outstanding Student Fee Balances'
        }
      >
        {activeCardModal && (
          <div className="space-y-4">
            <div className="rounded-xl bg-[#F8F9FC] p-4 border border-[#D9DCE6] flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                  {activeCardModal === 'total_students' && 'Total Active & Registered Students'}
                  {activeCardModal === 'total_fees' && 'Total Recorded Course Fee Value'}
                  {activeCardModal === 'total_paid' && 'Total Completed Student Payments'}
                  {activeCardModal === 'outstanding' && 'Total Remaining Fee Balance'}
                </p>
                <p className="text-2xl font-extrabold text-slate-950 mt-1">
                  {activeCardModal === 'total_students' && `${students.length} Students`}
                  {activeCardModal === 'total_fees' && inr(totalFees)}
                  {activeCardModal === 'total_paid' && inr(totalPaid)}
                  {activeCardModal === 'outstanding' && inr(totalOutstanding)}
                </p>
              </div>
              <div className="text-right">
                <span className="inline-flex items-center rounded-full bg-purple-100 px-3 py-1 text-xs font-extrabold text-purple-700">
                  {students.length} total records
                </span>
              </div>
            </div>

            <div className="max-h-96 overflow-y-auto rounded-xl border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-[#F0F1F6] text-slate-600 font-bold uppercase tracking-wider">
                  <tr>
                    <th className="p-3">Student</th>
                    <th className="p-3">Course</th>
                    {activeCardModal === 'total_students' && <th className="p-3">Status</th>}
                    {activeCardModal === 'total_fees' && <th className="p-3 text-right">Course Fees</th>}
                    {activeCardModal === 'total_paid' && (
                      <>
                        <th className="p-3 text-right">Fees</th>
                        <th className="p-3 text-right">Paid Amount</th>
                      </>
                    )}
                    {activeCardModal === 'outstanding' && (
                      <>
                        <th className="p-3 text-right">Fees</th>
                        <th className="p-3 text-right">Paid</th>
                        <th className="p-3 text-right">Outstanding</th>
                      </>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {students.map((student) => (
                    <tr key={student.id} className="hover:bg-slate-50">
                      <td className="p-3">
                        <p className="font-bold text-slate-900">{student.name}</p>
                        <p className="text-[11px] text-slate-500">{student.email}</p>
                      </td>
                      <td className="p-3">
                        <span className="rounded-full bg-[var(--purple-100)] px-2 py-0.5 text-[11px] font-bold text-[var(--purple-700)]">
                          {student.course || "Unassigned"}
                        </span>
                      </td>
                      {activeCardModal === 'total_students' && (
                        <td className="p-3"><StatusBadge status={student.status} /></td>
                      )}
                      {activeCardModal === 'total_fees' && (
                        <td className="p-3 text-right font-bold text-slate-900">{inr(student.fees)}</td>
                      )}
                      {activeCardModal === 'total_paid' && (
                        <>
                          <td className="p-3 text-right font-semibold text-slate-700">{inr(student.fees)}</td>
                          <td className="p-3 text-right font-bold text-green-700">{inr(student.paidAmount)}</td>
                        </>
                      )}
                      {activeCardModal === 'outstanding' && (
                        <>
                          <td className="p-3 text-right font-semibold text-slate-700">{inr(student.fees)}</td>
                          <td className="p-3 text-right font-semibold text-green-700">{inr(student.paidAmount)}</td>
                          <td className="p-3 text-right font-bold text-amber-700">{inr(student.outstandingBalance)}</td>
                        </>
                      )}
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

      <Modal isOpen={formOpen} onClose={() => setFormOpen(false)} title={editingStudent ? "Edit Student" : "Add Student"}>
        <StudentForm initialData={editingStudent} onSubmit={handleSave} onCancel={() => setFormOpen(false)} />
      </Modal>

      <Modal isOpen={!!viewStudent} onClose={() => setViewStudent(null)} title="Student details">
        {viewStudent && (
          <div className="space-y-4">
            <div className="rounded-2xl bg-slate-50 p-4">
              <p className="text-xl font-black text-slate-950">{viewStudent.name}</p>
              <p className="mt-1 text-sm font-semibold text-slate-600">{viewStudent.course || "Unassigned course"}</p>
              <p className="mt-1 text-sm text-slate-500">{viewStudent.email}</p>
              <p className="mt-1 text-sm text-slate-500">{viewStudent.phone || "No phone recorded"}</p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl bg-violet-50 p-3"><p className="text-xs font-black uppercase text-violet-700">Joining date</p><p className="mt-1 text-lg font-black text-slate-950">{formatDate(viewStudent.createdAt)}</p></div>
              <div className="rounded-xl bg-cyan-50 p-3"><p className="text-xs font-black uppercase text-cyan-700">Fee due date</p><p className="mt-1 text-lg font-black text-slate-950">{formatDate(viewStudent.feeDueDate)}</p></div>
              <div className="rounded-xl bg-emerald-50 p-3"><p className="text-xs font-black uppercase text-emerald-700">Paid amount</p><p className="num-tabular mt-1 text-lg font-black text-emerald-700">{inr(viewStudent.paidAmount)}</p></div>
              <div className="rounded-xl bg-amber-50 p-3"><p className="text-xs font-black uppercase text-amber-700">Outstanding</p><p className="num-tabular mt-1 text-lg font-black text-amber-700">{inr(viewStudent.outstandingBalance)}</p></div>
            </div>
            <div className="rounded-xl bg-emerald-50/70 p-3">
              <div className="flex items-center justify-between gap-2 text-xs font-black text-slate-600"><span>{collectionPercent(viewStudent)}% collected</span><span>{viewStudent.outstandingBalance <= 0 && viewStudent.fees > 0 ? "Clear" : "Due"}</span></div>
              <div className="mt-2 h-2 overflow-hidden rounded-full bg-white"><div className="h-full rounded-full bg-emerald-500" style={{ width: `${collectionPercent(viewStudent)}%` }} /></div>
            </div>
            <div className="flex justify-end"><ActionButton variant="secondary" onClick={() => setViewStudent(null)}>Close</ActionButton></div>
          </div>
        )}
      </Modal>

      <Modal isOpen={!!deleteTarget} onClose={() => { setDeleteTarget(null); setDeleteReason(""); }} title="Delete Student">
        <div className="space-y-4">
          <p className="text-sm text-slate-600">Delete <span className="font-bold text-slate-950">{deleteTarget?.name}</span>? This action cannot be undone.</p>
          {!isAdmin && (
            <p className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-700">Only an Admin can delete student records.</p>
          )}
          <div className={`rounded-2xl border p-4 ${hasDeleteConnections(deleteTarget?.deletionCheck) ? "border-amber-200 bg-amber-50" : "border-emerald-200 bg-emerald-50"}`}>
            <p className={`text-xs font-black uppercase tracking-wide ${hasDeleteConnections(deleteTarget?.deletionCheck) ? "text-amber-800" : "text-emerald-800"}`}>
              {hasDeleteConnections(deleteTarget?.deletionCheck) ? "Connected records found" : "No connected financial records"}
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              {deleteConnections(deleteTarget?.deletionCheck).map((item) => (
                <div key={item.label} className="rounded-xl bg-white/80 p-3">
                  <p className="text-[11px] font-black uppercase text-slate-500">{item.label}</p>
                  <p className="mt-1 text-lg font-black text-slate-950">{item.count}</p>
                </div>
              ))}
            </div>
            {hasDeleteConnections(deleteTarget?.deletionCheck) && (
              <p className="mt-3 text-xs font-bold text-amber-800">Deletion is blocked because this student is connected with financial or project history.</p>
            )}
          </div>
          <label className="block">
            <span className="text-xs font-black uppercase tracking-wide text-slate-500">Reason for deletion</span>
            <textarea
              className="mt-2 min-h-24 w-full rounded-xl border border-slate-200 bg-white p-3 text-sm font-semibold text-slate-700 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100"
              value={deleteReason}
              onChange={(event) => setDeleteReason(event.target.value)}
              placeholder="Enter the reason before deleting this student record"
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
