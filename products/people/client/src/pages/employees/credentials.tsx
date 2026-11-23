import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Label } from "@/components/ui/label";
import {
  Search, 
  Plus, 
  Key, 
  Users, 
  Edit, 
  Shield, 
  Lock,
  Eye, 
  EyeOff, 
  Building, 
  Clock, 
  UserX, 
  LogIn, 
  LogOut,
  Fingerprint, 
  CheckCircle, 
  XCircle, 
  Loader2, 
  DollarSign,
  User,
  Trash2,
  ShieldCheck,
  AlertCircle,
  UserCircle,
  HelpCircle
} from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { fetchAPI } from "@/services/api";
import { toast } from "sonner";

const emptyForm = {
  id: "", name: "", department: "", designation: "",
  email: "", username: "", password: "", role: "Employee", status: "Active"
};

const getCredentialDisplayStatus = (credential: any) =>
  credential.membership_status === "ACTIVATION_REQUIRED"
    ? "Pending Activation"
    : credential.display_status || credential.status || "Inactive";

export default function EmployeeCredentials() {
  const [credentials, setCredentials] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [roleFilter, setRoleFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");

  const [isModalOpen, setIsModalOpen] = useState(false);
  const [selectedDetail, setSelectedDetail] = useState<any>(null);
  const [isEditing, setIsEditing] = useState(false);
  const [formData, setFormData] = useState({ ...emptyForm });
  const [showPassword, setShowPassword] = useState(false);
  const [saving, setSaving] = useState(false);
  const [resending, setResending] = useState(false);

  const fetchCredentials = async () => {
    try {
      const data = await fetchAPI<any[]>("/credentials");
      setCredentials(data);
    } catch (error: any) {
      toast.error(error.message || "Could not load credentials. Please refresh.");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => { fetchCredentials(); }, []);

  // ─── Stats ──────────────────────────────────────────────────────────────────
  const totalAccounts = credentials.length;
  const activeAccounts = credentials.filter(c => getCredentialDisplayStatus(c) === "Active").length;
  const checkedInToday = credentials.filter(c => c.check_in_time).length;
  const pendingActivationAccounts = credentials.filter(c => getCredentialDisplayStatus(c) === "Pending Activation").length;
  const suspendedAccounts = credentials.filter(c => getCredentialDisplayStatus(c) === "Suspended").length;

  // ─── Filters ─────────────────────────────────────────────────────────────────
  const filteredCredentials = credentials.filter(c => {
    const q = searchTerm.toLowerCase();
    const matchSearch = !q ||
      (c.name || "").toLowerCase().includes(q) ||
      (c.email || "").toLowerCase().includes(q) ||
      (c.username || "").toLowerCase().includes(q) ||
      (c.department || "").toLowerCase().includes(q);
    const matchRole = roleFilter === "all" || (c.role || "").toLowerCase() === roleFilter.toLowerCase();
    const displayStatus = getCredentialDisplayStatus(c).toLowerCase();
    const matchStatus = statusFilter === "all" || displayStatus === statusFilter;
    return matchSearch && matchRole && matchStatus;
  });

  // ─── Assign Credentials ───────────────────────────────────────────────────
  const handleAssignCredentials = async () => {
    if (!formData.name || !formData.email || !formData.username || !formData.password) {
      toast.error("Please fill in all required fields: Name, Email, Username, and Password.");
      return;
    }
    setSaving(true);
    try {
      const response = await fetchWithAuth("/api/assign-credentials", {
        method: "POST",
        body: JSON.stringify(formData)
      });
      const result = await response.json();
      if (response.ok) {
        toast.success(`Login access granted to ${formData.name} successfully.`);
        setIsModalOpen(false);
        setFormData({ ...emptyForm });
        fetchCredentials();
      } else {
        toast.error(result.error || "Failed to assign credentials.");
      }
    } catch {
      toast.error("Network error. Please try again.");
    } finally {
      setSaving(false);
    }
  };

  // ─── Update Credentials ───────────────────────────────────────────────────
  const handleUpdateCredentials = async () => {
    if (!selectedDetail) return;
    setSaving(true);
    try {
      await fetchAPI(`/credentials/${selectedDetail.user_id}`, {
        method: "PUT",
        body: JSON.stringify({
          role: selectedDetail.role,
          status: selectedDetail.status,
          username: selectedDetail.username,
          email: selectedDetail.email,
          password: selectedDetail.password_plain // Include password if edited
        })
      });
      toast.success("Employee access permissions updated successfully.");
      setIsEditing(false);
      fetchCredentials();
    } catch (error: any) {
      toast.error(error.message || "Failed to update credentials.");
    } finally {
      setSaving(false);
    }
  };

  const handleResendActivation = async (account = selectedDetail) => {
    if (!account) return;
    setResending(true);
    try {
      const response = await fetchWithAuth(`/api/credentials/${account.user_id}/resend-activation`, {
        method: "POST",
      });
      // Rate limits arrive with a Retry-After hint, so answer them before the
      // content-type guard: the wait time is the useful part of the message.
      if (response.status === 429) {
        const retryAfter = Number(response.headers.get("Retry-After") || 0);
        const wait = retryAfter >= 3600 ? `${Math.round(retryAfter / 3600)} hour(s)`
          : retryAfter >= 60 ? `${Math.round(retryAfter / 60)} minute(s)` : "a moment";
        throw new Error(`Activation email limit reached. Please wait about ${wait} and send the link again later.`);
      }
      const contentType = response.headers.get("content-type") || "";
      if (!contentType.includes("application/json")) {
        throw new Error("The People service returned an invalid response. Please wait a moment and try again.");
      }
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.message || result.error || "Could not send the activation email.");
      }
      toast.success(`A new activation link was sent to ${account.email}.`);
    } catch (error: any) {
      toast.error(error.message || "Could not send the activation email.");
    } finally {
      setResending(false);
    }
  };

  const getRoleBadge = (role: string) => {
    if (role === "Administrator" || role === "Admin")
      return <Badge className="bg-purple-100 text-purple-700 border-purple-200 text-xs font-semibold">Admin</Badge>;
    if (role === "Manager")
      return <Badge className="bg-blue-100 text-blue-700 border-blue-200 text-xs font-semibold">Manager</Badge>;
    return <Badge className="bg-slate-100 text-slate-600 border-slate-200 text-xs font-semibold">Employee</Badge>;
  };

  const getStatusBadge = (credential: any) => {
    const status = getCredentialDisplayStatus(credential);
    if (status === "Active")
      return <Badge className="bg-emerald-100 text-emerald-700 border-emerald-200 text-xs font-semibold">Active</Badge>;
    if (status === "Pending Activation")
      return <Badge className="bg-amber-100 text-amber-700 border-amber-200 text-xs font-semibold">Pending activation</Badge>;
    if (status === "Suspended")
      return <Badge className="bg-red-100 text-red-700 border-red-200 text-xs font-semibold">Suspended</Badge>;
    return <Badge className="bg-gray-100 text-gray-500 border-gray-200 text-xs font-semibold">{status || "Inactive"}</Badge>;
  };

  if (isLoading) return (
    <Layout>
      <div className="flex h-[60vh] items-center justify-center gap-3">
        <Loader2 className="h-7 w-7 animate-spin text-blue-500" />
        <span className="text-[#6B7280] font-medium">Loading credentials...</span>
      </div>
    </Layout>
  );

  return (
    <Layout>
      <div className="space-y-6 pb-10">

        {/* ── Page Header ────────────────────────────────────────────────── */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h1 className="text-3xl font-black text-[#1F2937] tracking-tight">Employee Credentials</h1>
            <p className="text-[#6B7280] mt-1 text-sm">
              Manage login accounts, system access permissions, and view today's check-in status for every employee.
            </p>
          </div>
          <Button
            onClick={() => { setFormData({ ...emptyForm }); setIsModalOpen(true); }}
            className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold px-5 py-2.5 rounded-xl shadow-md transition-all"
          >
            <Plus className="w-4 h-4" />
            Assign New Access
          </Button>
        </div>

        {/* ── KPI Summary Cards ──────────────────────────────────────────── */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          <div className="bg-white border border-slate-200/90 rounded-xl p-4 flex items-center gap-3.5 shadow-xs">
            <div className="h-9 w-9 rounded-lg bg-blue-50 text-blue-600 border border-blue-100 flex items-center justify-center shrink-0">
              <Users className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[11px] font-medium text-slate-500">Total Accounts</p>
              <p className="text-xl font-bold text-slate-900 tabular-nums">{totalAccounts}</p>
              <p className="text-[10px] text-slate-400">All registered users</p>
            </div>
          </div>
          <div className="bg-white border border-slate-200/90 rounded-xl p-4 flex items-center gap-3.5 shadow-xs">
            <div className="h-9 w-9 rounded-lg bg-emerald-50 text-emerald-600 border border-emerald-100 flex items-center justify-center shrink-0">
              <Shield className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[11px] font-medium text-slate-500">Active Accounts</p>
              <p className="text-xl font-bold text-slate-900 tabular-nums">{activeAccounts}</p>
              <p className="text-[10px] text-slate-400">Can log in now</p>
            </div>
          </div>
          <div className="bg-white border border-slate-200/90 rounded-xl p-4 flex items-center gap-3.5 shadow-xs">
            <div className="h-9 w-9 rounded-lg bg-amber-50 text-amber-600 border border-amber-100 flex items-center justify-center shrink-0">
              <LogIn className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[11px] font-medium text-slate-500">Checked In Today</p>
              <p className="text-xl font-bold text-slate-900 tabular-nums">{checkedInToday}</p>
              <p className="text-[10px] text-slate-400">Currently at work</p>
            </div>
          </div>
          <div className="bg-white border border-slate-200/90 rounded-xl p-4 flex items-center gap-3.5 shadow-xs">
            <div className="h-9 w-9 rounded-lg bg-rose-50 text-rose-600 border border-rose-100 flex items-center justify-center shrink-0">
              <UserX className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[11px] font-medium text-slate-500">Suspended</p>
              <p className="text-xl font-bold text-slate-900 tabular-nums">{suspendedAccounts}</p>
              <p className="text-[10px] text-slate-400">Access blocked</p>
            </div>
          </div>
          <div className="bg-white border border-slate-200/90 rounded-xl p-4 flex items-center gap-3.5 shadow-xs">
            <div className="h-9 w-9 rounded-lg bg-amber-50 text-amber-600 border border-amber-100 flex items-center justify-center shrink-0">
              <Key className="w-4 h-4" />
            </div>
            <div>
              <p className="text-[11px] font-medium text-slate-500">Pending Activation</p>
              <p className="text-xl font-bold text-slate-900 tabular-nums">{pendingActivationAccounts}</p>
              <p className="text-[10px] text-slate-400">Invite not accepted</p>
            </div>
          </div>
        </div>

        {/* ── Search & Filter Bar ────────────────────────────────────────── */}
        <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
          <CardHeader className="p-4 sm:p-5 border-b border-slate-200/80">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <CardTitle className="text-base font-bold text-slate-900">
                Credentials Directory
                <span className="ml-2 text-sm text-[#6B7280] font-normal">({filteredCredentials.length} records)</span>
              </CardTitle>
              <div className="flex flex-wrap gap-3">
                {/* Search */}
                <div className="credentials-search-field relative">
                  <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-[#9CA3AF]" />
                  <input
                    type="text"
                    placeholder="Search credentials..."
                    value={searchTerm}
                    onChange={e => setSearchTerm(e.target.value)}
                    className="pl-9 pr-4 py-2 text-sm border border-[#E5E7EB] rounded-xl bg-[#F9FAFB] text-[#1F2937] placeholder:text-[#9CA3AF] focus:outline-none focus:border-blue-400 w-64 transition-all"
                  />
                </div>
                <select value={roleFilter} onChange={e => setRoleFilter(e.target.value)}
                  className="text-sm border border-[#E5E7EB] rounded-xl bg-[#F9FAFB] text-[#1F2937] px-3 py-2 focus:outline-none focus:border-blue-400">
                  <option value="all">All Roles</option>
                  <option value="admin">Admin</option>
                  <option value="manager">Manager</option>
                  <option value="employee">Employee</option>
                </select>
                <select value={statusFilter} onChange={e => setStatusFilter(e.target.value)}
                  className="text-sm border border-[#E5E7EB] rounded-xl bg-[#F9FAFB] text-[#1F2937] px-3 py-2 focus:outline-none focus:border-blue-400">
                  <option value="all">All Status</option>
                  <option value="active">Active</option>
                  <option value="pending activation">Pending Activation</option>
                  <option value="suspended">Suspended</option>
                  <option value="inactive">Inactive</option>
                </select>
                {(searchTerm || roleFilter !== "all" || statusFilter !== "all") && (
                  <button onClick={() => { setSearchTerm(""); setRoleFilter("all"); setStatusFilter("all"); }}
                    className="text-xs text-[#6B7280] hover:text-red-500 font-semibold flex items-center gap-1 transition-colors">
                    <XCircle className="w-4 h-4" /> Clear
                  </button>
                )}
              </div>
            </div>
          </CardHeader>

          <CardContent className="p-0">
            <div className="overflow-x-auto">
              {filteredCredentials.length > 0 ? (
                <Table>
                  <TableHeader>
                    <TableRow className="bg-[#F9FAFB] hover:bg-[#F9FAFB]">
                      <TableHead className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Employee</TableHead>
                      <TableHead className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Username</TableHead>
                      <TableHead className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Role</TableHead>
                      <TableHead className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Account Status</TableHead>
                      <TableHead className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">
                        <div className="flex items-center gap-1.5">
                          <DollarSign className="w-3.5 h-3.5 text-blue-500" />
                          UPI ID
                        </div>
                      </TableHead>
                      <TableHead className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">
                        <div className="flex items-center gap-1.5">
                          <LogIn className="w-3.5 h-3.5 text-emerald-500" />
                          Check-In (Today)
                        </div>
                      </TableHead>
                      <TableHead className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">
                        <div className="flex items-center gap-1.5">
                          <LogOut className="w-3.5 h-3.5 text-rose-400" />
                          Check-Out (Today)
                        </div>
                      </TableHead>
                      <TableHead className="credentials-last-login-column py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Last Login</TableHead>
                      <TableHead className="py-4 px-6 text-xs font-semibold text-[#6B7280] uppercase tracking-wider text-right">Actions</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {filteredCredentials.map((c) => (
                      <TableRow key={c.user_id} className="border-[#F3F4F6] hover:bg-[#F9FAFB] transition-colors">
                        {/* Employee Info */}
                        <TableCell className="py-4 px-6">
                          <div className="flex items-center gap-3">
                            <Avatar className="h-9 w-9 flex-shrink-0">
                              <AvatarFallback className="bg-gradient-to-br from-blue-400 to-violet-500 text-white text-sm font-bold">
                                {(c.name || "?").split(" ").map((n: string) => n[0]).join("").toUpperCase().slice(0, 2)}
                              </AvatarFallback>
                            </Avatar>
                            <div>
                              <p className="text-sm font-semibold text-[#1F2937]">{c.name || "—"}</p>
                              <p className="text-xs text-[#6B7280]">{c.email}</p>
                              {c.department && (
                                <p className="text-xs text-[#9CA3AF]">{c.department}{c.designation ? ` · ${c.designation}` : ""}</p>
                              )}
                            </div>
                          </div>
                        </TableCell>
                        {/* Username */}
                        <TableCell className="py-4 px-6">
                          <span className="text-sm font-mono text-[#374151] bg-slate-100 px-2.5 py-1 rounded-lg">@{c.username}</span>
                        </TableCell>
                        {/* Role */}
                        <TableCell className="py-4 px-6">{getRoleBadge(c.role)}</TableCell>
                        <TableCell className="py-4 px-6">
                          <span className="text-xs font-mono text-[#374151] bg-[#F3F4F6] px-2 py-1 rounded-lg">
                            {c.upi_id || "Not Set"}
                          </span>
                        </TableCell>
                        {/* Status */}
                        <TableCell className="py-4 px-6">{getStatusBadge(c)}</TableCell>
                        {/* Check-In Today */}
                        <TableCell className="py-4 px-6">
                          {c.check_in_time ? (
                            <div className="flex items-center gap-1.5">
                              <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                              <span className="text-sm font-semibold text-emerald-700">{c.check_in_time}</span>
                            </div>
                          ) : (
                            <span className="text-xs text-[#9CA3AF]">Not checked in</span>
                          )}
                        </TableCell>
                        {/* Check-Out Today */}
                        <TableCell className="py-4 px-6">
                          {c.check_out_time ? (
                            <div className="flex items-center gap-1.5">
                              <div className="w-2 h-2 rounded-full bg-rose-400" />
                              <span className="text-sm font-semibold text-rose-600">{c.check_out_time}</span>
                            </div>
                          ) : c.check_in_time ? (
                            <span className="text-xs text-amber-500 font-medium">Still at work</span>
                          ) : (
                            <span className="text-xs text-[#9CA3AF]">Not yet</span>
                          )}
                        </TableCell>
                        {/* Last Login */}
                        <TableCell className="credentials-last-login-column py-4 px-6 text-sm text-[#6B7280]">
                          {c.lastLogin === "Never" ? (
                            <span className="text-xs text-[#9CA3AF] italic">Never logged in</span>
                          ) : (
                            <span>{c.lastLogin}</span>
                          )}
                        </TableCell>
                        {/* Actions */}
                        <TableCell className="py-4 px-6 text-right">
                          {c.membership_status === "ACTIVATION_REQUIRED" && (
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => handleResendActivation(c)}
                              disabled={resending}
                              className="h-8 px-3 mr-2 rounded-lg bg-emerald-50 text-emerald-700 hover:bg-emerald-100 border border-emerald-100 text-xs font-semibold"
                            >
                              <Key className="w-3.5 h-3.5 mr-1" /> Send Activation
                            </Button>
                          )}
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => { setSelectedDetail({ ...c }); setIsEditing(false); }}
                            className="h-8 px-3 rounded-lg bg-blue-50 text-blue-600 hover:bg-blue-100 border border-blue-100 text-xs font-semibold"
                          >
                            <Edit className="w-3.5 h-3.5 mr-1" /> Manage
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              ) : (
                <div className="py-20 flex flex-col items-center justify-center gap-3 opacity-40">
                  <Fingerprint className="w-14 h-14 text-[#6B7280]" />
                  <p className="text-sm font-semibold text-[#6B7280]">
                    {searchTerm ? `No results for "${searchTerm}"` : "No credentials found"}
                  </p>
                </div>
              )}
            </div>
          </CardContent>
        </Card>

        {/* ─── Assign New Credentials Modal ─────────────────────────────── */}
        <Dialog open={isModalOpen} onOpenChange={setIsModalOpen}>
          <DialogContent className="max-w-2xl bg-white border border-[#E5E7EB] rounded-3xl p-0 overflow-hidden">
            <DialogHeader className="px-8 pt-8 pb-4 border-b border-[#F3F4F6]">
              <div className="flex items-center gap-3">
                <div className="p-2.5 rounded-xl bg-blue-100 text-blue-600">
                  <Key className="w-5 h-5" />
                </div>
                <div>
                  <DialogTitle className="text-xl font-bold text-[#1F2937]">Assign System Access</DialogTitle>
                  <p className="text-sm text-[#6B7280] mt-0.5">Create a new login account for an employee.</p>
                </div>
              </div>
            </DialogHeader>
            <div className="px-8 py-6 grid grid-cols-2 gap-5 max-h-[65vh] overflow-y-auto">
              {/* Employee Info Section */}
              <div className="col-span-2 flex items-center gap-2 text-xs font-semibold text-blue-600 uppercase tracking-wider">
                <Building className="w-4 h-4" /> Employee Information
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Full Name <span className="text-red-500">*</span></Label>
                <Input name="name" value={formData.name} onChange={e => setFormData(p => ({ ...p, name: e.target.value }))}
                  placeholder="e.g. Priya Sharma"
                  className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] placeholder:text-[#9CA3AF]" />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Department</Label>
                <Input name="department" value={formData.department} onChange={e => setFormData(p => ({ ...p, department: e.target.value }))}
                  placeholder="e.g. Development"
                  className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] placeholder:text-[#9CA3AF]" />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Designation</Label>
                <Input name="designation" value={formData.designation} onChange={e => setFormData(p => ({ ...p, designation: e.target.value }))}
                  placeholder="e.g. Software Engineer"
                  className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] placeholder:text-[#9CA3AF]" />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Work Email <span className="text-red-500">*</span></Label>
                <Input type="email" name="email" value={formData.email} onChange={e => setFormData(p => ({ ...p, email: e.target.value }))}
                  placeholder="priya@company.com"
                  className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] placeholder:text-[#9CA3AF]" />
              </div>
              {/* Login Credentials Section */}
              <div className="col-span-2 flex items-center gap-2 text-xs font-semibold text-blue-600 uppercase tracking-wider mt-2">
                <Lock className="w-4 h-4" /> Login Credentials
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Username <span className="text-red-500">*</span></Label>
                <Input name="username" value={formData.username} onChange={e => setFormData(p => ({ ...p, username: e.target.value }))}
                  placeholder="e.g. priya.sharma"
                  className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] font-mono placeholder:text-[#9CA3AF]" />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Temporary Password <span className="text-red-500">*</span></Label>
                <div className="relative">
                  <Input type={showPassword ? "text" : "password"} name="password" value={formData.password}
                    onChange={e => setFormData(p => ({ ...p, password: e.target.value }))}
                    placeholder="Min. 8 characters"
                    className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB] pr-10 placeholder:text-[#9CA3AF]" />
                  <button type="button" onClick={() => setShowPassword(v => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[#9CA3AF] hover:text-[#6B7280]">
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-[#374151] uppercase tracking-wider">System Role</Label>
                <Select value={formData.role} onValueChange={v => setFormData(p => ({ ...p, role: v }))}>
                  <SelectTrigger className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB]"><SelectValue /></SelectTrigger>
                  <SelectContent className="bg-white border-[#E5E7EB]">
                    <SelectItem value="Employee">Employee</SelectItem>
                    <SelectItem value="Manager">Manager</SelectItem>
                    <SelectItem value="Admin">Administrator</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Account Status</Label>
                <Select value={formData.status} onValueChange={v => setFormData(p => ({ ...p, status: v }))}>
                  <SelectTrigger className="h-11 rounded-xl border-[#E5E7EB] bg-[#F9FAFB]"><SelectValue /></SelectTrigger>
                  <SelectContent className="bg-white border-[#E5E7EB]">
                    <SelectItem value="Active">Active — Can log in</SelectItem>
                    <SelectItem value="Inactive">Inactive — No login</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
            <DialogFooter className="px-8 py-5 border-t border-[#F3F4F6] bg-[#F9FAFB]">
              <Button variant="outline" onClick={() => setIsModalOpen(false)}
                className="rounded-xl border-[#E5E7EB] font-semibold text-[#6B7280]">Cancel</Button>
              <Button onClick={handleAssignCredentials} disabled={saving}
                className="rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold px-6 shadow-md">
                {saving ? <><Loader2 className="w-4 h-4 animate-spin mr-2" />Saving...</> : <><Key className="w-4 h-4 mr-2" />Grant Access</>}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>

        {/* ─── Manage Access Side Panel ─────────────────────────────────── */}
        <Sheet open={!!selectedDetail} onOpenChange={(open) => { if (!open) setSelectedDetail(null); }}>
          <SheetContent className="sm:max-w-[480px] bg-white overflow-y-auto">
            {selectedDetail && (
              <>
                <SheetHeader className="pb-6 border-b border-[#F3F4F6]">
                  <div className="flex items-center gap-4">
                    <Avatar className="h-14 w-14">
                      <AvatarFallback className="bg-gradient-to-br from-blue-500 to-violet-500 text-white text-lg font-bold">
                        {(selectedDetail.name || "?").split(" ").map((n: string) => n[0]).join("").toUpperCase().slice(0, 2)}
                      </AvatarFallback>
                    </Avatar>
                    <div>
                      <SheetTitle className="text-lg font-bold text-[#1F2937]">{selectedDetail.name}</SheetTitle>
                      <p className="text-sm text-[#6B7280]">{selectedDetail.email}</p>
                      {selectedDetail.department && (
                        <p className="text-xs text-[#9CA3AF] mt-0.5">{selectedDetail.department} · {selectedDetail.designation}</p>
                      )}
                    </div>
                  </div>
                </SheetHeader>

                <div className="py-6 space-y-6">
                  {/* System Credentials */}
                  <div className="bg-blue-50 rounded-2xl p-5 border border-blue-100 space-y-4">
                    <p className="text-xs font-semibold text-blue-600 uppercase tracking-wider">System Access Details</p>
                    <div className="flex gap-4">
                      <div className="flex-1 p-3 bg-white rounded-xl border border-blue-200 flex items-center gap-3">
                        <div className="p-2 rounded-lg bg-blue-600 text-white shadow-sm">
                          <User className="w-3.5 h-3.5" />
                        </div>
                        <div>
                          <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest leading-none mb-1">Username</p>
                          <p className="text-sm font-mono font-bold text-blue-900">@{selectedDetail.username}</p>
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Today's Attendance */}
                  <div className="bg-slate-50 rounded-2xl p-5 border border-slate-100 space-y-4">
                    <p className="text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Today's Attendance</p>
                    <div className="flex gap-4">
                      <div className="flex-1 p-3 bg-emerald-50 rounded-xl border border-emerald-100 flex items-center gap-3">
                        <div className="p-2 rounded-lg bg-emerald-600 text-white shadow-sm">
                          <LogIn className="w-3.5 h-3.5" />
                        </div>
                        <div>
                          <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest leading-none mb-1">Check-In</p>
                          <p className="text-sm font-bold text-[#1F2937]">{selectedDetail.check_in_time || "Not Checked In"}</p>
                        </div>
                      </div>
                      <div className="flex-1 p-3 bg-red-50 rounded-xl border border-red-100 flex items-center gap-3">
                        <div className="p-2 rounded-lg bg-red-600 text-white shadow-sm">
                          <LogOut className="w-3.5 h-3.5" />
                        </div>
                        <div>
                          <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest leading-none mb-1">Check-Out</p>
                          <p className="text-sm font-bold text-[#1F2937]">{selectedDetail.check_out_time || "—"}</p>
                        </div>
                      </div>
                    </div>
                    <p className="text-xs text-[#9CA3AF]">
                      Last activity: <span className="font-medium text-[#6B7280]">{selectedDetail.lastLogin || "Never"}</span>
                    </p>
                    <div className="flex items-center gap-2 mt-4 pt-4 border-t border-slate-100">
                      <div className="p-2 rounded-lg bg-blue-50 text-blue-600">
                        <DollarSign className="w-4 h-4" />
                      </div>
                      <div>
                        <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest">Active UPI ID</p>
                        <p className="text-sm font-mono text-[#1F2937]">{selectedDetail.upi_id || "No UPI ID assigned"}</p>
                      </div>
                    </div>
                  </div>

                  {/* Access Control */}
                  <div className="space-y-4">
                    <p className="text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Access Control</p>
                    <div className="space-y-3">
                      <div className="space-y-1.5">
                        <Label className="text-xs font-semibold text-[#374151] uppercase tracking-wider">System Role</Label>
                        <Select value={selectedDetail.role}
                          onValueChange={v => setSelectedDetail({ ...selectedDetail, role: v })}
                          disabled={!isEditing}>
                          <SelectTrigger className={`h-11 rounded-xl ${isEditing ? 'border-blue-300 bg-white' : 'border-[#E5E7EB] bg-[#F9FAFB]'}`}>
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent className="bg-white border-[#E5E7EB]">
                            <SelectItem value="Employee">Employee</SelectItem>
                            <SelectItem value="Manager">Manager</SelectItem>
                            <SelectItem value="Admin">Administrator</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <div className="space-y-1.5">
                        <Label className="text-xs font-semibold text-[#374151] uppercase tracking-wider">Account Status</Label>
                        {selectedDetail.membership_status === "ACTIVATION_REQUIRED" ? (
                          <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2.5">
                            <p className="text-sm font-semibold text-amber-700">Pending activation</p>
                            <p className="text-xs text-amber-600">The employee must accept the activation invite before login access becomes active.</p>
                          </div>
                        ) : (
                          <Select value={selectedDetail.status}
                            onValueChange={v => setSelectedDetail({ ...selectedDetail, status: v })}
                            disabled={!isEditing}>
                            <SelectTrigger className={`h-11 rounded-xl ${isEditing ? 'border-blue-300 bg-white' : 'border-[#E5E7EB] bg-[#F9FAFB]'}`}>
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent className="bg-white border-[#E5E7EB]">
                              <SelectItem value="Active">Active — Can log in</SelectItem>
                              <SelectItem value="Suspended">Suspended — Blocked</SelectItem>
                            </SelectContent>
                          </Select>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Action Buttons */}
                  {selectedDetail.membership_status === "ACTIVATION_REQUIRED" && (
                    <Button variant="outline" className="w-full rounded-xl font-semibold border-emerald-200 text-emerald-700 hover:bg-emerald-50"
                      onClick={() => handleResendActivation()} disabled={resending}>
                      {resending ? <><Loader2 className="w-4 h-4 animate-spin mr-2" />Sending...</> : <><Key className="w-4 h-4 mr-2" />Resend Activation Email</>}
                    </Button>
                  )}
                  <div className="flex gap-3 pt-2">
                    {!isEditing ? (
                      <Button className="flex-1 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold shadow-md"
                        onClick={() => setIsEditing(true)}>
                        <Edit className="w-4 h-4 mr-2" /> Edit Permissions
                      </Button>
                    ) : (
                      <>
                        <Button variant="outline" className="flex-1 rounded-xl font-semibold border-[#E5E7EB]"
                          onClick={() => setIsEditing(false)}>Cancel</Button>
                        <Button className="flex-1 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold shadow-md"
                          onClick={handleUpdateCredentials} disabled={saving}>
                          {saving ? <><Loader2 className="w-4 h-4 animate-spin mr-2" />Saving...</> : <><CheckCircle className="w-4 h-4 mr-2" />Save Changes</>}
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              </>
            )}
          </SheetContent>
        </Sheet>

      </div>
    </Layout>
  );
}
