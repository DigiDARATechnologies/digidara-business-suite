import { useCallback, useEffect, useState } from "react";
import { Link, useLocation } from "wouter";
import { ArrowLeft, Ban, Building2, CheckCircle2, ChevronLeft, ChevronRight, Clock3, Mail, MapPin, Plus, Search, ShieldCheck, Trash2, Users } from "lucide-react";
import { toast } from "sonner";

import { Layout } from "@/components/layout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

const formatDate = (value?: string) => value ? new Date(value).toLocaleString() : "Not available";

export default function PlatformOrganizationDetails({ params }: { params: { id: string } }) {
  const tenantId = Number(params.id);
  const [, navigate] = useLocation();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [employees, setEmployees] = useState<any[]>([]);
  const [employeePage, setEmployeePage] = useState(1);
  const [employeeSearch, setEmployeeSearch] = useState("");
  const [employeePagination, setEmployeePagination] = useState({ page: 1, total: 0, total_pages: 1 });
  const [employeeLoading, setEmployeeLoading] = useState(true);
  const [addOpen, setAddOpen] = useState(false);
  const [adding, setAdding] = useState(false);
  const [updatingEmployeeId, setUpdatingEmployeeId] = useState<number | null>(null);
  const [employeeForm, setEmployeeForm] = useState({ first_name: "", last_name: "", email: "", phone: "", department: "General", designation: "Employee", joining_date: "" });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await fetchWithAuth(`/api/platform/organizations/${tenantId}`);
      const payload = await response.json();
      if (!response.ok || !payload.success) throw new Error(payload.error || "Unable to load organization");
      setData(payload.data);
    } catch (error: any) {
      toast.error(error.message || "Unable to load organization");
    } finally {
      setLoading(false);
    }
  }, [tenantId]);

  useEffect(() => { void load(); }, [load]);

  const loadEmployees = useCallback(async () => {
    setEmployeeLoading(true);
    try {
      const query = new URLSearchParams({ page: String(employeePage), page_size: "20" });
      if (employeeSearch.trim()) query.set("search", employeeSearch.trim());
      const response = await fetchWithAuth(`/api/platform/organizations/${tenantId}/employees?${query}`);
      const payload = await response.json();
      if (!response.ok || !payload.success) throw new Error(payload.error || "Unable to load employees");
      setEmployees(payload.data || []);
      setEmployeePagination(payload.pagination);
    } catch (error: any) {
      toast.error(error.message || "Unable to load employees");
    } finally {
      setEmployeeLoading(false);
    }
  }, [employeePage, employeeSearch, tenantId]);

  useEffect(() => { const timer = window.setTimeout(() => void loadEmployees(), 250); return () => window.clearTimeout(timer); }, [loadEmployees]);

  const updateStatus = async () => {
    if (!data) return;
    const nextStatus = data.organization.status === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
    if (!window.confirm(`${nextStatus === "ACTIVE" ? "Activate" : "Suspend"} ${data.organization.company_name || data.organization.name}?`)) return;
    setUpdating(true);
    try {
      const response = await fetchWithAuth(`/api/platform/organizations/${tenantId}/status`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status: nextStatus }) });
      const payload = await response.json();
      if (!response.ok || !payload.success) throw new Error(payload.error || "Status update failed");
      toast.success(payload.message);
      await load();
    } catch (error: any) {
      toast.error(error.message || "Status update failed");
    } finally {
      setUpdating(false);
    }
  };

  const deleteOrganization = async () => {
    const confirmation = window.prompt(`Permanent deletion removes every employee and record. Enter ${organization.slug} to continue:`);
    if (confirmation === null) return;
    try {
      const response = await fetchWithAuth(`/api/platform/organizations/${tenantId}`, { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirm_slug: confirmation }) });
      const payload = await response.json();
      if (!response.ok || !payload.success) throw new Error(payload.error || "Organization deletion failed");
      toast.success(payload.message);
      navigate("/platform/organizations");
    } catch (error: any) { toast.error(error.message || "Organization deletion failed"); }
  };

  const addEmployee = async () => {
    setAdding(true);
    try {
      const response = await fetchWithAuth(`/api/platform/organizations/${tenantId}/employees`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(employeeForm) });
      const payload = await response.json();
      if (!response.ok || !payload.success) throw new Error(payload.error || "Employee creation failed");
      toast.success(payload.message);
      setAddOpen(false);
      setEmployeeForm({ first_name: "", last_name: "", email: "", phone: "", department: "General", designation: "Employee", joining_date: "" });
      await Promise.all([load(), loadEmployees()]);
    } catch (error: any) { toast.error(error.message || "Employee creation failed"); }
    finally { setAdding(false); }
  };

  const deleteEmployee = async (employee: any) => {
    const confirmation = window.prompt(`Permanent deletion removes this employee's records. Enter ${employee.email} to continue:`);
    if (confirmation === null) return;
    try {
      const response = await fetchWithAuth(`/api/platform/organizations/${tenantId}/employees/${employee.id}`, { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ confirm_email: confirmation }) });
      const payload = await response.json();
      if (!response.ok || !payload.success) throw new Error(payload.error || "Employee deletion failed");
      toast.success(payload.message);
      await Promise.all([load(), loadEmployees()]);
    } catch (error: any) { toast.error(error.message || "Employee deletion failed"); }
  };

  const updateAdministratorStatus = async (employee: any) => {
    const currentStatus = String(employee.membership_status || "").toUpperCase();
    const nextStatus = currentStatus === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
    const action = nextStatus === "ACTIVE" ? "Activate" : "Suspend";
    if (!window.confirm(`${action} administrator ${employee.email}?`)) return;
    setUpdatingEmployeeId(employee.id);
    try {
      const response = await fetchWithAuth(`/api/platform/organizations/${tenantId}/employees/${employee.id}/status`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: nextStatus }),
      });
      const payload = await response.json();
      if (!response.ok || !payload.success) throw new Error(payload.error || "Administrator status update failed");
      toast.success(payload.message);
      await Promise.all([load(), loadEmployees()]);
    } catch (error: any) {
      toast.error(error.message || "Administrator status update failed");
    } finally {
      setUpdatingEmployeeId(null);
    }
  };

  if (loading) return <Layout><div className="flex min-h-[50vh] items-center justify-center text-slate-500">Loading organization…</div></Layout>;
  if (!data) return <Layout><div className="mx-auto max-w-xl py-20 text-center"><p className="text-slate-600">Organization details are unavailable.</p><Button asChild className="mt-4"><Link href="/platform/organizations">Back to organizations</Link></Button></div></Layout>;

  const organization = data.organization;
  return (
    <Layout>
      <div className="mx-auto w-full max-w-7xl space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div><Button asChild variant="ghost" className="mb-3 -ml-3"><Link href="/platform/organizations"><ArrowLeft className="mr-2 h-4 w-4" />Organizations</Link></Button><div className="flex items-center gap-3"><span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-blue-600"><Building2 className="h-6 w-6" /></span><div><h1 className="text-3xl font-black text-slate-900">{organization.company_name || organization.name}</h1><p className="text-sm text-slate-500">{organization.slug} · Tenant #{organization.id}</p></div></div></div>
          <div className="flex flex-wrap items-center gap-3"><Badge variant="outline" className={organization.status === "ACTIVE" ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-amber-200 bg-amber-50 text-amber-700"}>{organization.status}</Badge><Button disabled={updating || data.is_current_organization} variant={organization.status === "ACTIVE" ? "outline" : "default"} onClick={() => void updateStatus()}>{updating ? "Updating…" : organization.status === "ACTIVE" ? "Suspend organization" : "Activate organization"}</Button><Button variant="destructive" disabled={data.is_current_organization} onClick={() => void deleteOrganization()}><Trash2 className="mr-2 h-4 w-4" />Delete organization</Button></div>
        </div>
        {data.is_current_organization && <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-800"><ShieldCheck className="mr-2 inline h-4 w-4" />This organization hosts your current platform session and is protected from suspension.</div>}

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card><CardContent className="p-5"><Users className="mb-3 h-5 w-5 text-blue-600" /><p className="text-xs font-bold uppercase text-slate-500">Employees</p><p className="mt-1 text-2xl font-black">{organization.employee_count}</p><p className="text-xs text-slate-500">{organization.active_employee_count} active</p></CardContent></Card>
          <Card><CardContent className="p-5"><MapPin className="mb-3 h-5 w-5 text-blue-600" /><p className="text-xs font-bold uppercase text-slate-500">Location</p><p className="mt-1 font-bold">{organization.country || "Not provided"}</p><p className="text-xs text-slate-500">{organization.timezone}</p></CardContent></Card>
          <Card><CardContent className="p-5"><Mail className="mb-3 h-5 w-5 text-blue-600" /><p className="text-xs font-bold uppercase text-slate-500">Support</p><p className="mt-1 truncate font-bold">{organization.support_email || "Not provided"}</p><p className="text-xs text-slate-500">{organization.contact || "No phone"}</p></CardContent></Card>
          <Card><CardContent className="p-5"><Clock3 className="mb-3 h-5 w-5 text-blue-600" /><p className="text-xs font-bold uppercase text-slate-500">Created</p><p className="mt-1 text-sm font-bold">{formatDate(organization.created_at)}</p><p className="text-xs text-slate-500">Currency: {organization.currency}</p></CardContent></Card>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card><CardHeader><CardTitle className="text-base">Administrators</CardTitle></CardHeader><CardContent className="space-y-3">{data.administrators.length ? data.administrators.map((admin: any) => <div key={admin.membership_id} className="flex items-center justify-between gap-3 rounded-xl border p-4"><div className="min-w-0"><p className="truncate font-bold">{admin.name}</p><p className="truncate text-sm text-slate-500">{admin.email}</p></div><div className="text-right"><Badge variant="outline">{admin.role.replaceAll("_", " ")}</Badge><p className="mt-1 text-xs text-slate-500">{admin.status}</p></div></div>) : <p className="text-sm text-slate-500">No administrators are assigned.</p>}</CardContent></Card>
          <Card><CardHeader><CardTitle className="text-base">Company information</CardTitle></CardHeader><CardContent className="space-y-4 text-sm"><div><p className="text-xs font-bold uppercase text-slate-500">Registered name</p><p className="font-medium">{organization.company_name || organization.name}</p></div><div><p className="text-xs font-bold uppercase text-slate-500">Registration number</p><p className="font-medium">{organization.tax_id || "Not provided"}</p></div><div><p className="text-xs font-bold uppercase text-slate-500">Address</p><p className="font-medium">{organization.address || "Not provided"}</p></div></CardContent></Card>
        </div>

        <Card>
          <CardHeader className="gap-4 sm:flex-row sm:items-center sm:justify-between"><div><CardTitle className="text-base">Organization employees</CardTitle><p className="mt-1 text-sm text-slate-500">Add invited employees or permanently remove ordinary employee accounts.</p></div><Button disabled={organization.status !== "ACTIVE"} onClick={() => setAddOpen(true)}><Plus className="mr-2 h-4 w-4" />Add employee</Button></CardHeader>
          <CardContent className="p-0">
            <div className="border-y p-4"><div className="relative max-w-md"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" /><Input value={employeeSearch} onChange={(event) => { setEmployeeSearch(event.target.value); setEmployeePage(1); }} placeholder="Search employee name, email, or ID" className="pl-9" /></div></div>
            <div className="overflow-x-auto"><table className="w-full min-w-[800px] text-left text-sm"><thead className="border-b bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">ID</th><th className="px-5 py-3">Employee</th><th className="px-5 py-3">Department</th><th className="px-5 py-3">Role</th><th className="px-5 py-3">Status</th><th className="px-5 py-3 text-right">Action</th></tr></thead><tbody className="divide-y">{employeeLoading ? <tr><td colSpan={6} className="p-8 text-center text-slate-500">Loading employees…</td></tr> : employees.length ? employees.map((employee) => { const isAdministrator = ["COMPANY_ADMIN", "HR_ADMIN"].includes(employee.membership_role); const isActive = employee.membership_status === "ACTIVE"; return <tr key={employee.id}><td className="px-5 py-4 font-mono">#{employee.employee_number}</td><td className="px-5 py-4"><p className="font-bold">{employee.first_name} {employee.last_name}</p><p className="text-xs text-slate-500">{employee.email}</p></td><td className="px-5 py-4">{employee.department || "—"}</td><td className="px-5 py-4">{employee.membership_role?.replaceAll("_", " ") || employee.designation}</td><td className="px-5 py-4"><Badge variant="outline" className={isActive ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-amber-200 bg-amber-50 text-amber-700"}>{employee.membership_status || employee.status}</Badge></td><td className="px-5 py-4 text-right">{isAdministrator ? <Button size="sm" variant={isActive ? "outline" : "default"} disabled={updatingEmployeeId === employee.id || employee.membership_status === "ACTIVATION_REQUIRED"} title={employee.membership_status === "ACTIVATION_REQUIRED" ? "Administrator must complete account activation first" : undefined} onClick={() => void updateAdministratorStatus(employee)}>{isActive ? <Ban className="mr-2 h-4 w-4" /> : <CheckCircle2 className="mr-2 h-4 w-4" />}{updatingEmployeeId === employee.id ? "Updating…" : isActive ? "Suspend" : "Activate"}</Button> : <Button size="sm" variant="destructive" disabled={employee.membership_role !== "EMPLOYEE"} title={employee.membership_role !== "EMPLOYEE" ? "Platform administrators are protected" : undefined} onClick={() => void deleteEmployee(employee)}><Trash2 className="mr-2 h-4 w-4" />Delete</Button>}</td></tr>; }) : <tr><td colSpan={6} className="p-8 text-center text-slate-500">No employees found.</td></tr>}</tbody></table></div>
            <div className="flex items-center justify-between border-t bg-slate-50/50 px-5 py-4"><p className="text-xs text-slate-500">Page {employeePagination.page} of {employeePagination.total_pages} · {employeePagination.total} employees</p><div className="flex gap-2"><Button size="sm" variant="outline" disabled={employeePage <= 1} onClick={() => setEmployeePage((page) => Math.max(1, page - 1))}><ChevronLeft className="h-4 w-4" />Previous</Button><Button size="sm" variant="outline" disabled={employeePage >= employeePagination.total_pages} onClick={() => setEmployeePage((page) => page + 1)}>Next<ChevronRight className="h-4 w-4" /></Button></div></div>
          </CardContent>
        </Card>

        <Card><CardHeader><CardTitle className="text-base">Recent organization audit events</CardTitle></CardHeader><CardContent><div className="divide-y">{data.recent_audit_events.length ? data.recent_audit_events.map((event: any) => <div key={event.id} className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between"><div><p className="font-medium text-slate-800">{event.action}</p><p className="text-xs text-slate-500">{event.resource_type}{event.resource_id ? ` #${event.resource_id}` : ""}</p></div><div className="text-left sm:text-right"><Badge variant="outline">{event.result}</Badge><p className="mt-1 text-xs text-slate-500">{formatDate(event.created_at)}</p></div></div>) : <p className="py-6 text-center text-sm text-slate-500">No recent audit events.</p>}</div></CardContent></Card>
        <Dialog open={addOpen} onOpenChange={setAddOpen}><DialogContent className="max-w-2xl"><DialogHeader><DialogTitle>Add employee</DialogTitle><DialogDescription>The employee receives an activation invitation and a tenant-local employee number.</DialogDescription></DialogHeader><div className="grid gap-4 py-2 sm:grid-cols-2"><div className="space-y-2"><Label>First name</Label><Input value={employeeForm.first_name} onChange={(e) => setEmployeeForm({ ...employeeForm, first_name: e.target.value })} /></div><div className="space-y-2"><Label>Last name</Label><Input value={employeeForm.last_name} onChange={(e) => setEmployeeForm({ ...employeeForm, last_name: e.target.value })} /></div><div className="space-y-2"><Label>Email</Label><Input type="email" value={employeeForm.email} onChange={(e) => setEmployeeForm({ ...employeeForm, email: e.target.value })} /></div><div className="space-y-2"><Label>Phone (10 digits)</Label><Input value={employeeForm.phone} onChange={(e) => setEmployeeForm({ ...employeeForm, phone: e.target.value })} /></div><div className="space-y-2"><Label>Department</Label><Input value={employeeForm.department} onChange={(e) => setEmployeeForm({ ...employeeForm, department: e.target.value })} /></div><div className="space-y-2"><Label>Designation</Label><Input value={employeeForm.designation} onChange={(e) => setEmployeeForm({ ...employeeForm, designation: e.target.value })} /></div><div className="space-y-2"><Label>Joining date</Label><Input type="date" value={employeeForm.joining_date} onChange={(e) => setEmployeeForm({ ...employeeForm, joining_date: e.target.value })} /></div></div><DialogFooter><Button variant="outline" onClick={() => setAddOpen(false)}>Cancel</Button><Button disabled={adding || !employeeForm.first_name.trim() || !employeeForm.last_name.trim() || !employeeForm.email.trim()} onClick={() => void addEmployee()}>{adding ? "Adding…" : "Add and invite"}</Button></DialogFooter></DialogContent></Dialog>
      </div>
    </Layout>
  );
}
