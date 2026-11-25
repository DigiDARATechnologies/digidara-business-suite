import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Users, Plus, Pencil, Trash2, Loader2, X, Search, UserCheck, UserX, UserPlus, AlertTriangle, FileText, Sparkles } from "lucide-react";
import { getEmployeesPage, getStats, createEmployee, updateEmployee, deleteEmployee, type EmployeeStats } from "@/services/api";
import { toast } from "sonner";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { PerformanceAppraisalModal } from "@/components/PerformanceAppraisalModal";

export default function EmployeeProfiles() {
    const [employees, setEmployees] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    // Deep links from the dashboard / global search: ?q=, ?status=, ?department=
    const urlParams = new URLSearchParams(window.location.search);
    const [searchQuery, setSearchQuery] = useState(urlParams.get("q") || "");
    const [debouncedQuery, setDebouncedQuery] = useState((urlParams.get("q") || "").trim());
    const [statusFilter, setStatusFilter] = useState(urlParams.get("status") || "all");
    const [departmentFilter, setDepartmentFilter] = useState("all");
    const [sortBy, setSortBy] = useState("");
    const [serverPage, setServerPage] = useState(1);
    const [paginationMeta, setPaginationMeta] = useState({ total: 0, total_pages: 1, page: 1, page_size: 100 });
    const [departments, setDepartments] = useState<any[]>([]);
    const [employeeStats, setEmployeeStats] = useState<EmployeeStats | null>(null);

    const [modalOpen, setModalOpen] = useState(false);
    const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
    const [deletingEmployee, setDeletingEmployee] = useState<any>(null);
    const [editingId, setEditingId] = useState<number | null>(null);
    const [submitting, setSubmitting] = useState(false);
    const [deleting, setDeleting] = useState(false);
    const [appraisalModalOpen, setAppraisalModalOpen] = useState(false);
    const [selectedAppraisalEmployee, setSelectedAppraisalEmployee] = useState<any | null>(null);

    const emptyForm = {
        firstName: "", lastName: "", employeeId: "", email: "",
        phone: "", department: "", designation: "",
        joiningDate: new Date().toISOString().split('T')[0], status: "Active",
        upiId: "",
        bankName: "", bankAccount: "", bankIfsc: "",
        basic_salary: "0", hra: "0", allowances: "0", pf_deduction: "0", tds: "0"
    };
    const [formData, setFormData] = useState(emptyForm);

    useEffect(() => {
        fetchWithAuth('/api/departments').then(r => r.ok ? r.json() : null).then(v => {
            const list = v?.data || [];
            setDepartments(list);
            const wanted = new URLSearchParams(window.location.search).get("department");
            if (wanted) {
                const match = list.find((d: any) => String(d.id) === wanted || String(d.name).toLowerCase() === wanted.toLowerCase());
                if (match) setDepartmentFilter(String(match.id));
            }
        }).catch(() => setDepartments([]));
    }, []);

    // Server-side search debounce: avoid one request per keystroke
    useEffect(() => {
        const timer = setTimeout(() => setDebouncedQuery(searchQuery.trim()), 300);
        return () => clearTimeout(timer);
    }, [searchQuery]);

    // Any filter change resets to the first page
    useEffect(() => { setServerPage(1); }, [debouncedQuery, statusFilter, departmentFilter, sortBy]);

    const fetchEmployees = async () => {
        try {
            setLoading(true);
            // Server-side search/filter: name/email/designation/ID via search,
            // department via department_id, and the effective employment status
            // (including approved leave today) via status -- all server-side so the
            // pagination totals match exactly what the directory displays.
            const serverStatus = statusFilter === "all" ? undefined : statusFilter;
            const [sortField, sortDirection] = sortBy ? sortBy.split("-") : [];
            const [result, stats] = await Promise.all([getEmployeesPage({
                search: debouncedQuery || undefined,
                department_id: departmentFilter !== "all" ? Number(departmentFilter) : undefined,
                status: serverStatus,
                sort: sortField || undefined,
                order: sortDirection || undefined,
                page: serverPage,
                page_size: 100
            }), getStats().catch(() => null)]);
            setEmployees(result.data || []);
            if (result.pagination) setPaginationMeta(result.pagination);
            if (stats) setEmployeeStats(stats);
        } catch (err: any) {
            toast.error(err.message || "Failed to load employees");
        } finally {
            setLoading(false);
        }
    };

    // Refetch from the server whenever filters or pagination change
    useEffect(() => { fetchEmployees(); /* eslint-disable-line react-hooks/exhaustive-deps */ }, [debouncedQuery, statusFilter, departmentFilter, serverPage, sortBy]);

    // The server already applied search/department/status (including the stored
    // selected filter, so only the Terminated exclusion stays local.
    const filteredEmployees = employees.filter((emp: any) => {
        if (emp.status === "Terminated") return false;
        return true;
    });

    const activeEmployees = employees.filter(e => e.status !== "Terminated");
    const fallbackActiveCount = activeEmployees.filter(e => e.status === "Active").length;
    const fallbackNewHiresCount = activeEmployees.filter(e => {
        const d = new Date(e.joiningDate || e.joining_date || "");
        const now = new Date();
        return d.getMonth() === now.getMonth() && d.getFullYear() === now.getFullYear();
    }).length;
    const totalCount = employeeStats?.total ?? activeEmployees.length;
    const activeCount = employeeStats?.active ?? fallbackActiveCount;
    const newHiresCount = employeeStats?.new_this_month ?? fallbackNewHiresCount;

    // ─── Delete handlers ────────────────────────────────────────────────────────
    const openDeleteDialog = (emp: any) => {
        setDeletingEmployee(emp);
        setDeleteDialogOpen(true);
    };

    const confirmDelete = async () => {
        if (!deletingEmployee) return;
        setDeleting(true);
        try {
            await deleteEmployee(deletingEmployee.id);
            toast.success(`${deletingEmployee.name} has been removed from the employee list.`);
            setDeleteDialogOpen(false);
            setDeletingEmployee(null);
            await fetchEmployees();
        } catch (err: any) {
            toast.error(err.message || "Failed to remove employee. Please try again.");
        } finally {
            setDeleting(false);
        }
    };

    // ─── Modal handlers ─────────────────────────────────────────────────────────
    const openAddModal = () => {
        setEditingId(null);
        setFormData(emptyForm);
        setModalOpen(true);
    };

    const openEditModal = (emp: any) => {
        setEditingId(emp.id);
        setFormData({
            firstName: emp.firstName || emp.first_name || "",
            lastName: emp.lastName || emp.last_name || "",
            employeeId: emp.employeeId || emp.id?.toString() || "",
            email: emp.email || "",
            phone: emp.phone || "",
            department: emp.department || "",
            designation: emp.designation || emp.role || "",
            joiningDate: emp.joiningDate ? new Date(emp.joiningDate).toISOString().split('T')[0] : 
                        (emp.joining_date ? new Date(emp.joining_date).toISOString().split('T')[0] : ""),
            status: emp.status || "Active",
            upiId: emp.upiId || emp.upi_id || "",
            basic_salary: emp.basic_salary?.toString() || "0",
            hra: emp.hra?.toString() || "0",
            allowances: emp.allowances?.toString() || "0",
            pf_deduction: emp.pf_deduction?.toString() || "0",
            tds: emp.tds?.toString() || "0",
            bankName: emp.bank_name || "",
            bankAccount: emp.bank_account || "",
            bankIfsc: emp.bank_ifsc || ""
        });
        setModalOpen(true);
    };

    const handleChange = (e: any) => {
        const { name, value } = e.target;
        setFormData(prev => ({ ...prev, [name]: value }));
    };

    const handleSelectChange = (name: string, value: string) => {
        setFormData(prev => ({ ...prev, [name]: value }));
    };

    const handleSubmit = async (e: any) => {
        e.preventDefault();
        // Department is mandatory for everyone except Administrator/Admin accounts
        // (new employees are always the Employee role, so the Add form always
        // requires it).
        const isAdminRole = ["administrator", "admin"].includes((formData.designation || "").trim().toLowerCase());
        if (!formData.firstName || !formData.lastName || !formData.email || !formData.designation || (!isAdminRole && !formData.department)) {
            toast.error(isAdminRole || formData.department
                ? "Please fill in all required fields marked with *"
                : "Please select a department");
            return;
        }
        setSubmitting(true);
        const payload = {
            firstName: formData.firstName.trim(),
            lastName: formData.lastName.trim(),
            email: formData.email.trim().toLowerCase(),
            phone: formData.phone.trim(),
            department: formData.department.trim(),
            // This dialog edits the employee's job title, not their account
            // permission role. Sending `role` here makes arbitrary job titles
            // fail the backend's security-role validation.
            designation: formData.designation.trim(),
            joiningDate: formData.joiningDate,
            status: formData.status,
            upi_id: formData.upiId.trim(),
            basic_salary: parseFloat(formData.basic_salary || "0"),
            hra: parseFloat(formData.hra || "0"),
            allowances: parseFloat(formData.allowances || "0"),
            pf_deduction: parseFloat(formData.pf_deduction || "0"),
            tds: parseFloat(formData.tds || "0"),
            salary: (parseFloat(formData.basic_salary || "0") + parseFloat(formData.hra || "0") + parseFloat(formData.allowances || "0")),
            bank_name: formData.bankName?.trim(),
            bank_account: formData.bankAccount?.trim(),
            bank_ifsc: formData.bankIfsc?.trim()
        };
        try {
            if (editingId) {
                await updateEmployee(editingId, payload);
                toast.success("Employee profile updated successfully.");
            } else {
                await createEmployee(payload);
                toast.success("New employee added. A login account has been created automatically.");
            }
            setModalOpen(false);
            await fetchEmployees();
        } catch (err: any) {
            toast.error(err.message || "Failed to save employee. Please try again.");
        } finally {
            setSubmitting(false);
        }
    };

    const getStatusBadge = (status: string) => {
        if (status === "Active") return <Badge className="bg-emerald-100 text-emerald-700 border-emerald-200 font-semibold text-xs">Active</Badge>;
        if (status === "On Leave") return <Badge className="bg-amber-100 text-amber-700 border-amber-200 font-semibold text-xs">On Leave</Badge>;
        return <Badge className="bg-gray-100 text-gray-500 border-gray-200 font-semibold text-xs">{status}</Badge>;
    };

    const formatDate = (val: string) => {
        if (!val) return "—";
        try {
            const d = new Date(val);
            return isNaN(d.getTime()) ? "—" : d.toLocaleDateString('en-IN', { year: 'numeric', month: 'short', day: 'numeric' });
        } catch { return "—"; }
    };

    // Department is optional only for Administrator/Admin accounts; employees
    // must always have one. Drives the required-asterisk in the modal form.
    const isAdminRoleLabel = ["administrator", "admin"].includes((formData.designation || "").trim().toLowerCase());

    if (loading) return (
        <Layout>
            <div className="flex h-[60vh] items-center justify-center">
                <Loader2 className="h-8 w-8 animate-spin text-blue-500" />
                <span className="ml-3 text-[#6B7280] font-medium">Loading employees...</span>
            </div>
        </Layout>
    );

    return (
        <Layout>
            <div className="employee-management-page min-w-0 space-y-6 pb-10">

                {/* Page Header */}
                <div className="employee-management-header flex flex-col md:flex-row md:items-center justify-between gap-4">
                    <div className="min-w-0">
                        <h1 className="text-2xl font-bold text-slate-900 tracking-tight font-display">Employee Directory</h1>
                        <p className="text-slate-500 mt-0.5 text-xs">Add, edit, and manage all your team members and records in one place.</p>
                    </div>
                    <Button
                        onClick={openAddModal}
                        className="employee-management-primary-action flex items-center gap-1.5 bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs px-4 py-2 rounded-lg shadow-xs transition-all"
                    >
                        <Plus className="w-4 h-4" />
                        Add New Employee
                    </Button>
                </div>

                {/* KPI Cards */}
                <div className="employee-management-summary-grid grid grid-cols-1 sm:grid-cols-3 auto-rows-fr gap-4">
                    <div className="employee-management-summary-card h-full min-w-0 bg-white border border-slate-200/90 rounded-xl p-5 flex items-center gap-4 shadow-xs">
                        <div className="h-10 w-10 rounded-lg bg-blue-50 text-blue-600 border border-blue-100 flex items-center justify-center shrink-0">
                            <Users className="w-5 h-5" />
                        </div>
                        <div className="min-w-0">
                            <p className="text-xs font-medium text-slate-500">Total Employees</p>
                            <p className="text-2xl font-bold text-slate-900 tabular-nums mt-0.5">{totalCount}</p>
                            <p className="text-[11px] text-slate-400 mt-0.5">Currently on the team</p>
                        </div>
                    </div>
                    <div className="employee-management-summary-card h-full min-w-0 bg-white border border-slate-200/90 rounded-xl p-5 flex items-center gap-4 shadow-xs">
                        <div className="h-10 w-10 rounded-lg bg-emerald-50 text-emerald-600 border border-emerald-100 flex items-center justify-center shrink-0">
                            <UserCheck className="w-5 h-5" />
                        </div>
                        <div className="min-w-0">
                            <p className="text-xs font-medium text-slate-500">Currently Active</p>
                            <p className="text-2xl font-bold text-slate-900 tabular-nums mt-0.5">{activeCount}</p>
                            <p className="text-[11px] text-slate-400 mt-0.5">Active, not on approved leave today</p>
                        </div>
                    </div>
                    <div className="employee-management-summary-card h-full min-w-0 bg-white border border-slate-200/90 rounded-xl p-5 flex items-center gap-4 shadow-xs">
                        <div className="h-10 w-10 rounded-lg bg-violet-50 text-violet-600 border border-violet-100 flex items-center justify-center shrink-0">
                            <UserPlus className="w-5 h-5" />
                        </div>
                        <div className="min-w-0">
                            <p className="text-xs font-medium text-slate-500">New This Month</p>
                            <p className="text-2xl font-bold text-slate-900 tabular-nums mt-0.5">{newHiresCount}</p>
                            <p className="text-[11px] text-slate-400 mt-0.5">Joined in {new Date().toLocaleString('en', { month: 'long' })}</p>
                        </div>
                    </div>
                </div>

                {/* Employee Table Card */}
                <Card className="employee-directory-card bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
                    <CardHeader className="p-4 sm:p-5 border-b border-slate-200/80">
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                            <div className="min-w-0">
                                <div className="flex flex-wrap items-center gap-2">
                                    <CardTitle className="text-base font-bold text-slate-900">
                                        Employee Directory
                                    </CardTitle>
                                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600 border border-slate-200">
                                        {paginationMeta.total} records
                                    </span>
                                </div>
                                <p className="mt-0.5 text-xs text-slate-500">
                                    Review employee identity, role, payment, status, and management actions.
                                </p>
                            </div>
                            <div className="employee-directory-filters flex w-full flex-wrap flex-col gap-2.5 sm:w-auto sm:flex-row sm:items-center">
                                {/* Search */}
                                <div className="employee-directory-search relative flex min-w-0 items-center">
                                    <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-slate-400 z-10" />
                                    <input
                                        type="text"
                                        placeholder="Search employees..."
                                        value={searchQuery}
                                        onChange={e => setSearchQuery(e.target.value)}
                                        className="h-9 w-full pl-9 pr-3 text-xs border border-slate-200 rounded-lg bg-slate-50/50 text-slate-900 placeholder:text-slate-400 focus:bg-white focus:outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/10 sm:w-64 transition-all"
                                    />
                                </div>
                                {/* Status Filter */}
                                <select
                                    value={statusFilter}
                                    onChange={e => setStatusFilter(e.target.value)}
                                    className="employee-directory-status-filter h-9 text-xs border border-slate-200 rounded-lg bg-white text-slate-700 px-2.5 focus:outline-none focus:border-blue-500 sm:w-32"
                                >
                                    <option value="all">All Status</option>
                                    <option value="Active">Active</option>
                                    <option value="On Leave">On Leave</option>
                                    <option value="Inactive">Inactive</option>
                                </select>
                                {/* Department Filter */}
                                <select
                                    value={departmentFilter}
                                    onChange={e => setDepartmentFilter(e.target.value)}
                                    className="employee-directory-department-filter h-9 text-xs border border-slate-200 rounded-lg bg-white text-slate-700 px-2.5 focus:outline-none focus:border-blue-500 sm:w-36"
                                >
                                    <option value="all">All Departments</option>
                                    {departments.filter((d: any) => d.is_active).map((d: any) => (
                                        <option key={d.id} value={d.id}>{d.name}</option>
                                    ))}
                                </select>
                                {/* Sort */}
                                <select
                                    value={sortBy}
                                    onChange={e => setSortBy(e.target.value)}
                                    className="employee-directory-sort h-9 text-xs border border-slate-200 rounded-lg bg-white text-slate-700 px-2.5 focus:outline-none focus:border-blue-500 sm:w-36"
                                    aria-label="Sort employees"
                                >
                                    <option value="">Sort: ID</option>
                                    <option value="name-asc">Name A → Z</option>
                                    <option value="name-desc">Name Z → A</option>
                                    <option value="joining_date-desc">Newest</option>
                                    <option value="joining_date-asc">Longest</option>
                                </select>
                                {/* Reset */}
                                <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={() => {
                                        setSearchQuery("");
                                        setStatusFilter("all");
                                        setDepartmentFilter("all");
                                        setSortBy("");
                                        setServerPage(1);
                                    }}
                                    className="h-9 shrink-0 border-slate-200 rounded-lg bg-white text-slate-600 hover:bg-slate-50 px-3 text-xs font-medium"
                                    aria-label="Reset filters"
                                >
                                    <X className="w-3.5 h-3.5 mr-1" />
                                    Reset
                                </Button>
                            </div>
                        </div>
                    </CardHeader>
                    <CardContent className="p-0">
                        <div className="employee-directory-table-wrap">
                            <table
                                className="employee-directory-table w-full caption-bottom text-sm"
                                aria-label="Employee directory"
                            >
                                <caption className="sr-only">
                                    Employee directory with role, joining date, payment, status, and management actions.
                                </caption>
                                <TableHeader className="employee-directory-table-header">
                                    <TableRow className="bg-[#F9FAFB] hover:bg-[#F9FAFB]">
                                        <TableHead scope="col" className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Employee</TableHead>
                                        <TableHead scope="col" className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Role &amp; Department</TableHead>
                                        <TableHead scope="col" className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Joining Date</TableHead>
                                        <TableHead scope="col" className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Payment UPI</TableHead>
                                        <TableHead scope="col" className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Status</TableHead>
                                        <TableHead scope="col" className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider text-right">Actions</TableHead>
                                    </TableRow>
                                </TableHeader>
                                <TableBody>
                                    {filteredEmployees.map((emp: any) => (
                                        <TableRow key={emp.id} className="employee-directory-row border-[#F3F4F6] transition-colors">
                                            <TableCell data-label="Employee" className="py-4 px-6">
                                                <div className="employee-directory-identity flex items-center gap-3">
                                                    <div className="h-9 w-9 rounded-full bg-gradient-to-br from-blue-400 to-violet-500 flex items-center justify-center text-white font-bold text-sm flex-shrink-0">
                                                        {(emp.name || "?").charAt(0).toUpperCase()}
                                                    </div>
                                                    <div className="min-w-0">
                                                        <span className="employee-directory-id">#{emp.employeeNumber ?? emp.id}</span>
                                                        <p className="text-sm font-semibold text-[#1F2937]" title={emp.name || "Unknown Employee"}>{emp.name || "Unknown Employee"}</p>
                                                        <p className="text-xs text-[#6B7280]" title={emp.email || "Email not available"}>{emp.email || "Email not available"}</p>
                                                    </div>
                                                </div>
                                            </TableCell>
                                            <TableCell data-label="Role & Department" className="py-4 px-6">
                                                <div className="employee-directory-role">
                                                    <p title={emp.role || emp.designation || "Not assigned"}>{emp.role || emp.designation || "Not assigned"}</p>
                                                    <span title={emp.department || "Not assigned"}>{emp.department || "Not assigned"}</span>
                                                </div>
                                            </TableCell>
                                            <TableCell data-label="Joining Date" className="py-4 px-6 text-sm text-[#6B7280]">
                                                {formatDate(emp.joiningDate || emp.joining_date)}
                                            </TableCell>
                                            <TableCell data-label="Payment UPI" className="py-4 px-6">
                                                <span className="text-xs font-mono text-[#374151] bg-[#F3F4F6] px-2 py-1 rounded-lg">
                                                    {emp.upiId || emp.upi_id || "Not configured"}
                                                </span>
                                            </TableCell>
                                            <TableCell data-label="Status" className="py-4 px-6">{getStatusBadge(emp.status)}</TableCell>
                                            <TableCell data-label="Actions" className="py-4 px-6 text-right">
                                                <div className="flex justify-end gap-2">
                                                    <Button
                                                        size="sm"
                                                        variant="ghost"
                                                        onClick={() => window.location.href = `/employees/profile/${emp.id}`}
                                                        className="employee-directory-action employee-directory-action-view"
                                                        aria-label={`View ${emp.name || "employee"}`}
                                                        title="View profile"
                                                    >
                                                        <Search className="h-4 w-4" />
                                                        <span>View</span>
                                                    </Button>
                                                    <Button
                                                        size="sm"
                                                        variant="ghost"
                                                        onClick={() => window.location.href = `/payroll-run/history?employeeId=${encodeURIComponent(String(emp.id))}&openPayslip=latest`}
                                                        className="employee-directory-action employee-directory-action-payroll"
                                                        aria-label={`View latest payslip for ${emp.name || "employee"}`}
                                                        title="View latest payslip"
                                                    >
                                                        <FileText className="h-4 w-4" />
                                                        <span className="sr-only">View latest payslip</span>
                                                    </Button>
                                                    <Button
                                                        size="sm"
                                                        variant="ghost"
                                                        onClick={() => {
                                                            setSelectedAppraisalEmployee(emp);
                                                            setAppraisalModalOpen(true);
                                                        }}
                                                        className="employee-directory-action text-violet-600 hover:text-violet-700 hover:bg-violet-50"
                                                        aria-label={`AI Performance Appraisal for ${emp.name || "employee"}`}
                                                        title="AI Performance Appraisal"
                                                    >
                                                        <Sparkles className="h-4 w-4 text-violet-600" />
                                                        <span className="sr-only">AI Performance Appraisal</span>
                                                    </Button>
                                                    <Button
                                                        size="sm"
                                                        variant="ghost"
                                                        onClick={() => openEditModal(emp)}
                                                        className="employee-directory-action employee-directory-action-edit"
                                                        aria-label={`Edit ${emp.name || "employee"}`}
                                                        title="Edit employee"
                                                    >
                                                        <Pencil className="h-4 w-4" />
                                                        <span className="sr-only">Edit employee</span>
                                                    </Button>
                                                    <Button
                                                        size="sm"
                                                        variant="ghost"
                                                        onClick={() => openDeleteDialog(emp)}
                                                        className="employee-directory-action employee-directory-action-remove"
                                                        aria-label={`Remove ${emp.name || "employee"}`}
                                                        title="Remove employee"
                                                    >
                                                        <Trash2 className="h-4 w-4" />
                                                        <span className="sr-only">Remove employee</span>
                                                    </Button>
                                                </div>
                                            </TableCell>
                                        </TableRow>
                                    ))}
                                    {filteredEmployees.length === 0 && (
                                        <TableRow className="employee-directory-empty-row">
                                            <TableCell colSpan={6} className="py-20 text-center">
                                                <div className="flex flex-col items-center gap-3 opacity-40">
                                                    <Users className="w-14 h-14 text-[#6B7280]" />
                                                    <p className="text-sm font-semibold text-[#6B7280]">
                                                        {searchQuery ? `No employees match "${searchQuery}"` : "No employees found"}
                                                    </p>
                                                </div>
                                            </TableCell>
                                        </TableRow>
                                    )}
                                </TableBody>
                            </table>
                        </div>
{/* Server-side pagination footer: operates on the filtered result set */}
                        {paginationMeta.total_pages > 1 && (
                            <div className="employee-directory-pagination flex items-center justify-between border-t border-[#F3F4F6] px-6 py-4">
                                <p className="text-xs font-semibold text-[#6B7280]">
                                    Showing {filteredEmployees.length} of {paginationMeta.total} employees (page {paginationMeta.page} of {paginationMeta.total_pages})
                                </p>
                                <div className="flex gap-2">
                                    <Button
                                        size="sm"
                                        variant="outline"
                                        disabled={serverPage <= 1 || loading}
                                        onClick={() => setServerPage(p => Math.max(1, p - 1))}
                                        aria-label="Previous page"
                                    >
                                        Previous
                                    </Button>
                                    <Button
                                        size="sm"
                                        variant="outline"
                                        disabled={serverPage >= paginationMeta.total_pages || loading}
                                        onClick={() => setServerPage(p => p + 1)}
                                        aria-label="Next page"
                                    >
                                        Next
                                    </Button>
                                </div>
                            </div>
                        )}
                    </CardContent>
                </Card>

                {/* ─── Add / Edit Employee Modal ─────────────────────────────────────── */}
                <Dialog open={modalOpen} onOpenChange={setModalOpen}>
                    <DialogContent className="max-w-2xl bg-white border border-[#E5E7EB] rounded-3xl p-0 overflow-hidden">
                        <DialogHeader className="px-8 pt-8 pb-4 border-b border-[#F3F4F6]">
                            <DialogTitle className="text-xl font-bold text-[#1F2937]">
                                {editingId ? "Edit Employee Profile" : "Add New Employee"}
                            </DialogTitle>
                            <p className="text-sm text-[#6B7280] mt-1">
                                {editingId ? "Update the employee's information below." : "Fill in the details to add a new team member. A login account will be created automatically."}
                            </p>
                        </DialogHeader>
                        <form onSubmit={handleSubmit}>
                            <div className="px-8 py-6 grid grid-cols-2 gap-5 max-h-[65vh] overflow-y-auto">
                                <div className="space-y-1.5">
                                    <Label htmlFor="firstName" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">First Name <span className="text-red-500">*</span></Label>
                                    <Input id="firstName" name="firstName" placeholder="e.g. Priya" value={formData.firstName} onChange={handleChange}
                                        className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400 placeholder:text-[#9CA3AF]" required />
                                </div>
                                <div className="space-y-1.5">
                                    <Label htmlFor="lastName" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Last Name <span className="text-red-500">*</span></Label>
                                    <Input id="lastName" name="lastName" placeholder="e.g. Sharma" value={formData.lastName} onChange={handleChange}
                                        className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400 placeholder:text-[#9CA3AF]" required />
                                </div>
                                <div className="space-y-1.5 col-span-2">
                                    <Label htmlFor="email" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Work Email <span className="text-red-500">*</span></Label>
                                    <Input id="email" type="email" name="email" placeholder="e.g. priya@company.com" value={formData.email} onChange={handleChange}
                                        className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400 placeholder:text-[#9CA3AF]" required />
                                </div>
                                <div className="space-y-1.5">
                                    <Label htmlFor="phone" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Phone Number</Label>
                                    <Input id="phone" type="tel" name="phone" placeholder="e.g. 9876543210" value={formData.phone} onChange={handleChange}
                                        className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400 placeholder:text-[#9CA3AF]" />
                                </div>
                                <div className="space-y-1.5">
                                    <Label htmlFor="joiningDate" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Joining Date</Label>
                                    <Input id="joiningDate" type="date" name="joiningDate" value={formData.joiningDate} onChange={handleChange}
                                        className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400" />
                                </div>
                                <div className="space-y-1.5">
                                    <Label htmlFor="department" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">
                                        Department
                                        {!isAdminRoleLabel && <span className="text-red-500">*</span>}
                                    </Label>
                                    <Select value={formData.department} onValueChange={v => handleSelectChange('department', v)}>
                                        <SelectTrigger id="department" className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400">
                                            <SelectValue placeholder="Select department" />
                                        </SelectTrigger>
                                        <SelectContent className="bg-white border-[#E5E7EB]">
                                            {departments.map(department => <SelectItem key={department.id} value={department.name}>{department.name}</SelectItem>)}
                                        </SelectContent>
                                    </Select>
                                </div>
                                <div className="space-y-1.5">
                                    <Label htmlFor="designation" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Job Role / Designation <span className="text-red-500">*</span></Label>
                                    <Input id="designation" name="designation" placeholder="e.g. Software Engineer" value={formData.designation} onChange={handleChange}
                                        className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400 placeholder:text-[#9CA3AF]" required />
                                </div>
                                <div className="space-y-1.5 col-span-2 grid grid-cols-2 gap-5 pt-4 border-t border-[#F3F4F6]">
                                    <div className="space-y-1.5">
                                        <Label htmlFor="upiId" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">UPI Address for Payments</Label>
                                        <Input id="upiId" name="upiId" placeholder="e.g. name@oksbi" value={formData.upiId} onChange={handleChange}
                                            className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400 placeholder:text-[#9CA3AF] font-mono" />
                                    </div>
                                    <div className="space-y-1.5">
                                        <Label htmlFor="bankName" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Bank Name</Label>
                                        <Input id="bankName" name="bankName" placeholder="e.g. HDFC Bank" value={(formData as any).bankName} onChange={handleChange}
                                            className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400" />
                                    </div>
                                    <div className="space-y-1.5">
                                        <Label htmlFor="bankAccount" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Account Number</Label>
                                        <Input id="bankAccount" name="bankAccount" placeholder="e.g. 501004523..." value={(formData as any).bankAccount} onChange={handleChange}
                                            className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400 font-mono" />
                                    </div>
                                    <div className="space-y-1.5">
                                        <Label htmlFor="bankIfsc" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Bank IFSC Code</Label>
                                        <Input id="bankIfsc" name="bankIfsc" placeholder="e.g. HDFC0001234" value={(formData as any).bankIfsc} onChange={handleChange}
                                            className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400 font-mono" />
                                    </div>
                                </div>
                                <div className="space-y-1.5 col-span-2">
                                     <Label htmlFor="status" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Employment Status</Label>
                                     <Select value={formData.status} onValueChange={v => handleSelectChange('status', v)}>
                                         <SelectTrigger id="status" className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400">
                                             <SelectValue />
                                         </SelectTrigger>
                                         <SelectContent className="bg-white border-[#E5E7EB]">
                                             <SelectItem value="Active">Active</SelectItem>
                                             <SelectItem value="On Leave">On Leave</SelectItem>
                                             <SelectItem value="Inactive">Inactive</SelectItem>
                                         </SelectContent>
                                     </Select>
                                 </div>

                                 {/* Salary Configuration */}
                                 <div className="col-span-2 pt-4 border-t border-[#F3F4F6]">
                                     <h3 className="text-sm font-bold text-[#2456E5] uppercase tracking-widest mb-4">Salary Configuration</h3>
                                     <div className="grid grid-cols-2 gap-5">
                                         <div className="space-y-1.5">
                                             <Label htmlFor="basic_salary" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Basic Salary</Label>
                                             <Input id="basic_salary" type="number" name="basic_salary" placeholder="0.00" value={formData.basic_salary} onChange={handleChange}
                                                 className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400" />
                                         </div>
                                         <div className="space-y-1.5">
                                             <Label htmlFor="hra" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">HRA</Label>
                                             <Input id="hra" type="number" name="hra" placeholder="0.00" value={formData.hra} onChange={handleChange}
                                                 className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400" />
                                         </div>
                                         <div className="space-y-1.5">
                                             <Label htmlFor="allowances" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Allowances</Label>
                                             <Input id="allowances" type="number" name="allowances" placeholder="0.00" value={formData.allowances} onChange={handleChange}
                                                 className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-[#1F2937] focus:border-blue-400" />
                                         </div>
                                         <div className="space-y-1.5">
                                             <Label htmlFor="pf_deduction" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">PF Deduction</Label>
                                             <Input id="pf_deduction" type="number" name="pf_deduction" placeholder="0.00" value={formData.pf_deduction} onChange={handleChange}
                                                 className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-red-600 focus:border-red-400 font-semibold" />
                                         </div>
                                         <div className="space-y-1.5">
                                             <Label htmlFor="tds" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">TDS</Label>
                                             <Input id="tds" type="number" name="tds" placeholder="0.00" value={formData.tds} onChange={handleChange}
                                                 className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] text-red-600 focus:border-red-400 font-semibold" />
                                         </div>
                                         <div className="space-y-1.5">
                                             <Label htmlFor="takeHome" className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Take Home (Estimate)</Label>
                                             <div id="takeHome" className="h-11 rounded-xl border-2 border-emerald-100 bg-emerald-50/50 flex items-center px-4 text-emerald-700 font-black text-lg" role="status" aria-live="polite">
                                                 ₹ {(parseFloat(formData.basic_salary || "0") + parseFloat(formData.hra || "0") + parseFloat(formData.allowances || "0") - parseFloat(formData.pf_deduction || "0") - parseFloat(formData.tds || "0")).toLocaleString()}
                                             </div>
                                         </div>
                                     </div>
                                 </div>
                            </div>
                            <DialogFooter className="px-8 py-5 border-t border-[#F3F4F6] bg-[#F9FAFB] flex gap-3 justify-end">
                                <Button type="button" variant="outline" onClick={() => setModalOpen(false)}
                                    className="rounded-xl border-[#E5E7EB] text-[#6B7280] hover:bg-white font-semibold px-5">
                                    Cancel
                                </Button>
                                <Button type="submit" disabled={submitting}
                                    className="rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold px-6 shadow-md transition-all">
                                    {submitting ? <><Loader2 className="w-4 h-4 animate-spin mr-2" />Saving...</> : editingId ? "Save Changes" : "Add Employee"}
                                </Button>
                            </DialogFooter>
                        </form>
                    </DialogContent>
                </Dialog>

                {/* ─── Delete Confirmation Dialog ──────────────────────────────────── */}
                <Dialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
                    <DialogContent className="max-w-md bg-white border border-[#E5E7EB] rounded-3xl p-0 overflow-hidden">
                        <div className="p-8">
                            <div className="flex items-center gap-4 mb-5">
                                <div className="p-3 rounded-2xl bg-red-100 text-red-600">
                                    <AlertTriangle className="w-6 h-6" />
                                </div>
                                <div>
                                    <h3 className="text-lg font-bold text-[#1F2937]">Remove Employee</h3>
                                    <p className="text-sm text-[#6B7280]">This action cannot be undone easily.</p>
                                </div>
                            </div>
                            <p className="text-sm text-[#374151] leading-relaxed">
                                You are about to remove <strong className="text-[#1F2937]">{deletingEmployee?.name}</strong> from
                                the team. Their account will be deactivated and they will no longer be able to log in.
                                All historical records (attendance, payroll) will be preserved.
                            </p>
                            <div className="flex gap-3 mt-7">
                                <Button variant="outline" onClick={() => setDeleteDialogOpen(false)} className="flex-1 rounded-xl border-[#E5E7EB] font-semibold">
                                    Cancel
                                </Button>
                                <Button onClick={confirmDelete} disabled={deleting}
                                    className="flex-1 rounded-xl bg-red-600 hover:bg-red-700 text-white font-semibold shadow-md transition-all">
                                    {deleting ? <><Loader2 className="w-4 h-4 animate-spin mr-2" />Removing...</> : "Yes, Remove Employee"}
                                </Button>
                            </div>
                        </div>
                    </DialogContent>
                </Dialog>

                <PerformanceAppraisalModal
                    isOpen={appraisalModalOpen}
                    onClose={() => {
                        setAppraisalModalOpen(false);
                        setSelectedAppraisalEmployee(null);
                    }}
                    employee={selectedAppraisalEmployee}
                />

            </div>
        </Layout>
    );
}
