import { useCallback, useEffect, useState } from "react";
import { Link } from "wouter";
import { Building2, ChevronLeft, ChevronRight, Plus, Search, ShieldCheck, Users } from "lucide-react";
import { toast } from "sonner";

import { Layout } from "@/components/layout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

type Organization = {
  id: number;
  name: string;
  display_name: string;
  slug: string;
  status: "ACTIVE" | "INACTIVE" | "SUSPENDED";
  country: string;
  timezone: string;
  currency: string;
  employee_count: number;
  active_employee_count: number;
  admin_name?: string | null;
  admin_email?: string | null;
  created_at: string;
  is_current_organization: boolean;
};

type Pagination = { page: number; page_size: number; total: number; total_pages: number };

const statusClass: Record<string, string> = {
  ACTIVE: "border-emerald-200 bg-emerald-50 text-emerald-700",
  SUSPENDED: "border-amber-200 bg-amber-50 text-amber-700",
  INACTIVE: "border-slate-200 bg-slate-100 text-slate-600",
};

export default function PlatformOrganizations() {
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [pagination, setPagination] = useState<Pagination>({ page: 1, page_size: 20, total: 0, total_pages: 1 });
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState<number | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ name: "", slug: "", admin_name: "", admin_email: "", country: "India", timezone: "Asia/Kolkata", currency: "INR" });

  const loadOrganizations = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: "20" });
      if (search.trim()) params.set("search", search.trim());
      if (status) params.set("status", status);
      const response = await fetchWithAuth(`/api/platform/organizations?${params}`);
      const payload = await response.json();
      if (!response.ok || !payload.success) throw new Error(payload.error || "Unable to load organizations");
      setOrganizations(payload.data || []);
      setPagination(payload.pagination);
    } catch (error: any) {
      toast.error(error.message || "Unable to load organizations");
    } finally {
      setLoading(false);
    }
  }, [page, search, status]);

  useEffect(() => {
    const timer = window.setTimeout(() => void loadOrganizations(), 250);
    return () => window.clearTimeout(timer);
  }, [loadOrganizations]);

  const updateStatus = async (organization: Organization) => {
    const nextStatus = organization.status === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
    const verb = nextStatus === "ACTIVE" ? "activate" : "suspend";
    if (!window.confirm(`${verb[0].toUpperCase()}${verb.slice(1)} ${organization.display_name}?`)) return;
    setUpdating(organization.id);
    try {
      const response = await fetchWithAuth(`/api/platform/organizations/${organization.id}/status`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: nextStatus }),
      });
      const payload = await response.json();
      if (!response.ok || !payload.success) throw new Error(payload.error || "Status update failed");
      toast.success(payload.message);
      await loadOrganizations();
    } catch (error: any) {
      toast.error(error.message || "Status update failed");
    } finally {
      setUpdating(null);
    }
  };

  const createOrganization = async () => {
    setCreating(true);
    try {
      const response = await fetchWithAuth("/api/platform/organizations", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(form) });
      const payload = await response.json();
      if (!response.ok || !payload.success) throw new Error(payload.error || "Organization creation failed");
      toast.success(payload.message);
      setCreateOpen(false);
      setForm({ name: "", slug: "", admin_name: "", admin_email: "", country: "India", timezone: "Asia/Kolkata", currency: "INR" });
      setPage(1);
      await loadOrganizations();
    } catch (error: any) {
      toast.error(error.message || "Organization creation failed");
    } finally {
      setCreating(false);
    }
  };

  return (
    <Layout>
      <div className="mx-auto w-full max-w-7xl space-y-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <div className="mb-2 flex items-center gap-2 text-xs font-black uppercase tracking-[0.2em] text-blue-600">
              <ShieldCheck className="h-4 w-4" /> Platform Administration
            </div>
            <h1 className="text-3xl font-black tracking-tight text-slate-900">Organizations</h1>
            <p className="mt-1 text-sm text-slate-500">Manage organization access without entering tenant workspaces.</p>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:flex">
            <Button className="col-span-2 sm:col-span-1 sm:self-center" onClick={() => setCreateOpen(true)}><Plus className="mr-2 h-4 w-4" />Add organization</Button>
            <Card className="min-w-40 border-slate-200 shadow-none">
              <CardContent className="p-4"><p className="text-xs font-bold uppercase text-slate-500">Organizations</p><p className="mt-1 text-2xl font-black">{pagination.total}</p></CardContent>
            </Card>
            <Card className="min-w-40 border-slate-200 shadow-none">
              <CardContent className="p-4"><p className="text-xs font-bold uppercase text-slate-500">On this page</p><p className="mt-1 text-2xl font-black">{organizations.length}</p></CardContent>
            </Card>
          </div>
        </div>

        <Card className="border-slate-200 shadow-sm">
          <CardContent className="flex flex-col gap-3 p-4 sm:flex-row">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <Input aria-label="Search organizations" value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Search name, slug, or administrator email" className="pl-9" />
            </div>
            <select aria-label="Filter organization status" value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }} className="h-10 rounded-md border border-slate-200 bg-white px-3 text-sm">
              <option value="">All statuses</option>
              <option value="ACTIVE">Active</option>
              <option value="SUSPENDED">Suspended</option>
              <option value="INACTIVE">Inactive</option>
            </select>
          </CardContent>
        </Card>

        <Card className="overflow-hidden border-slate-200 shadow-sm">
          <CardHeader className="border-b border-slate-100 bg-slate-50/60"><CardTitle className="text-base">Organization directory</CardTitle></CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[900px] text-left text-sm">
                <thead className="border-b bg-white text-xs uppercase tracking-wider text-slate-500">
                  <tr><th className="px-5 py-4">Organization</th><th className="px-5 py-4">Administrator</th><th className="px-5 py-4">Employees</th><th className="px-5 py-4">Status</th><th className="px-5 py-4 text-right">Actions</th></tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {loading ? (
                    <tr><td colSpan={5} className="px-5 py-12 text-center text-slate-500">Loading organizations…</td></tr>
                  ) : organizations.length === 0 ? (
                    <tr><td colSpan={5} className="px-5 py-12 text-center text-slate-500">No organizations match this filter.</td></tr>
                  ) : organizations.map((organization) => (
                    <tr key={organization.id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-4"><div className="flex items-center gap-3"><span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600"><Building2 className="h-5 w-5" /></span><div><p className="font-bold text-slate-900">{organization.display_name}</p><p className="text-xs text-slate-500">{organization.slug} · {organization.country}</p></div></div></td>
                      <td className="px-5 py-4"><p className="font-medium text-slate-800">{organization.admin_name || "Not assigned"}</p><p className="text-xs text-slate-500">{organization.admin_email || "No administrator email"}</p></td>
                      <td className="px-5 py-4"><div className="flex items-center gap-2"><Users className="h-4 w-4 text-slate-400" /><span className="font-bold">{organization.employee_count}</span><span className="text-xs text-slate-500">({organization.active_employee_count} active)</span></div></td>
                      <td className="px-5 py-4"><Badge variant="outline" className={statusClass[organization.status]}>{organization.status}</Badge></td>
                      <td className="px-5 py-4"><div className="flex justify-end gap-2"><Button asChild size="sm" variant="outline"><Link href={`/platform/organizations/${organization.id}`}>View details</Link></Button><Button size="sm" variant={organization.status === "ACTIVE" ? "outline" : "default"} title={organization.is_current_organization ? "Current platform organization is protected" : undefined} disabled={updating === organization.id || organization.is_current_organization} onClick={() => void updateStatus(organization)}>{updating === organization.id ? "Updating…" : organization.is_current_organization ? "Protected" : organization.status === "ACTIVE" ? "Suspend" : "Activate"}</Button></div></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex items-center justify-between border-t bg-slate-50/50 px-5 py-4">
              <p className="text-xs text-slate-500">Page {pagination.page} of {pagination.total_pages} · {pagination.total} total</p>
              <div className="flex gap-2"><Button size="sm" variant="outline" disabled={page <= 1 || loading} onClick={() => setPage((value) => Math.max(1, value - 1))}><ChevronLeft className="h-4 w-4" /> Previous</Button><Button size="sm" variant="outline" disabled={page >= pagination.total_pages || loading} onClick={() => setPage((value) => value + 1)}>Next <ChevronRight className="h-4 w-4" /></Button></div>
            </div>
          </CardContent>
        </Card>
        <Dialog open={createOpen} onOpenChange={setCreateOpen}>
          <DialogContent className="max-w-2xl">
            <DialogHeader><DialogTitle>Create organization</DialogTitle><DialogDescription>Create a tenant and invite its first Company Admin to activate their account.</DialogDescription></DialogHeader>
            <div className="grid gap-4 py-2 sm:grid-cols-2">
              <div className="space-y-2"><Label>Organization name</Label><Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
              <div className="space-y-2"><Label>Slug (optional)</Label><Input value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} placeholder="generated-from-name" /></div>
              <div className="space-y-2"><Label>Administrator name</Label><Input value={form.admin_name} onChange={(e) => setForm({ ...form, admin_name: e.target.value })} /></div>
              <div className="space-y-2"><Label>Administrator email</Label><Input type="email" value={form.admin_email} onChange={(e) => setForm({ ...form, admin_email: e.target.value })} /></div>
              <div className="space-y-2"><Label>Country</Label><Input value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })} /></div>
              <div className="space-y-2"><Label>Timezone</Label><Input value={form.timezone} onChange={(e) => setForm({ ...form, timezone: e.target.value })} /></div>
              <div className="space-y-2"><Label>Currency</Label><Input maxLength={3} value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value.toUpperCase() })} /></div>
            </div>
            <DialogFooter><Button variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button><Button disabled={creating || !form.name.trim() || !form.admin_name.trim() || !form.admin_email.trim()} onClick={() => void createOrganization()}>{creating ? "Creating…" : "Create and invite admin"}</Button></DialogFooter>
          </DialogContent>
        </Dialog>
      </div>
    </Layout>
  );
}
