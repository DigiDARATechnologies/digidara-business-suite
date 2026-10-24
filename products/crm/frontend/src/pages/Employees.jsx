import { useEffect, useMemo, useState } from "react";
import { IconCamera, IconEdit, IconEye, IconEyeOff, IconShield, IconTrash, IconUserCheck, IconUserOff, IconUserPlus, IconUsers } from "@tabler/icons-react";
import { Link } from "react-router-dom";
import api from "../api/client";
import Badge from "../components/UI/Badge.jsx";
import Button from "../components/UI/Button.jsx";
import Card from "../components/UI/Card.jsx";
import Modal from "../components/UI/Modal.jsx";
import Toast from "../components/UI/Toast.jsx";
import HoverExplanation from "../components/UI/HoverExplanation.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { can } from "../permissions.js";
import ProfileAvatar from "../components/Layout/ProfileAvatar.jsx";
import { readProfileImage } from "../utils/profileImage.js";
import PhoneInput from "../components/shared/PhoneInput.jsx";
import { planAllowsFeature } from "../planAccess.js";

const emptyEmployee = { name: "", phone: "", email: "", password: "", confirm_password: "", branch: "", department: "", role: "staff" };
const emptyRole = { key: "", label: "", description: "", template: "staff", permissions: {} };

function uniqueRoles(roles = []) {
  const seen = new Set();
  return roles.filter((role) => {
    const identity = String(role.key || role.label || "").trim().toLowerCase();
    if (!identity || seen.has(identity)) return false;
    seen.add(identity);
    return true;
  });
}

export default function Employees() {
  const { user, subscription, updateCurrentUser } = useAuth();
  const [tab, setTab] = useState(() => new URLSearchParams(window.location.search).get("tab") === "roles" ? "roles" : "team");
  const [items, setItems] = useState([]);
  const [roleData, setRoleData] = useState({ roles: [], pages: [] });
  const [employeeOptions, setEmployeeOptions] = useState({ branches: [], departments: [] });
  const [form, setForm] = useState(emptyEmployee);
  const [roleForm, setRoleForm] = useState(emptyRole);
  const [editing, setEditing] = useState(null);
  const [showRoleForm, setShowRoleForm] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [createdLoginId, setCreatedLoginId] = useState("");
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState(null);

  const load = () => Promise.all([api.get("/employees"), api.get("/employees/roles"), api.get("/settings/employee-options")]).then(([employees, roles, options]) => {
    const normalizedRoles = uniqueRoles(roles.data.roles);
    setItems(employees.data);
    setRoleData({ ...roles.data, roles: normalizedRoles });
    setEmployeeOptions(options.data);
    setForm((current) => ({
      ...current,
      role: normalizedRoles.find((role) => role.key === current.role && role.is_active)?.key || normalizedRoles.find((role) => role.key === "staff")?.key || "staff",
      branch: options.data.branches.includes(current.branch) ? current.branch : options.data.branches[0] || "",
      department: options.data.departments.includes(current.department) ? current.department : options.data.departments[0] || "",
    }));
  });
  useEffect(() => { load().catch(() => setToast({ type: "error", message: "Could not load CRM users and roles." })); }, []);

  const customRolesEnabled = planAllowsFeature(subscription, "custom_roles");
  // Keep legacy custom roles visible after a downgrade so an administrator can
  // remove them and reassign their users. Only plan-eligible roles may be
  // assigned to employees or edited.
  const availableRoles = roleData.roles;
  const assignablePlanRoles = customRolesEnabled ? availableRoles : availableRoles.filter((role) => role.is_system);
  const activeRoles = assignablePlanRoles.filter((role) => role.is_active);
  const editingSelf = editing?.id === user?.id;
  const summary = useMemo(() => ({ active: items.filter((item) => item.is_active).length, inactive: items.filter((item) => !item.is_active).length, customRoles: roleData.roles.filter((role) => !role.is_system).length }), [items, roleData.roles]);
  const isAdministrator = user?.permission_role === "admin" || user?.role === "admin";
  const userLimit = subscription?.limits?.users;
  const includedSeatsFull = Number.isFinite(userLimit) && summary.active >= userLimit;
  const extraUserPrice = Number(subscription?.extra_user_price_paise || 29900) / 100;
  const assignableRoles = isAdministrator ? activeRoles : activeRoles.filter((role) => role.key === "staff");
  const tabs = ["team", ...(can(user, "employees", "create") && !includedSeatsFull ? ["add employee"] : []), ...(isAdministrator ? ["roles"] : [])];

  useEffect(() => {
    if (includedSeatsFull && tab === "add employee") setTab("team");
  }, [includedSeatsFull, tab]);

  const saveEmployee = (event) => {
    event.preventDefault();
    if (form.password !== form.confirm_password) return setToast({ type: "error", message: "Passwords must match." });
    setSaving(true);
    api.post("/employees", form).then(({ data }) => {
      setCreatedLoginId(data.login_id || "");
      setToast({ type: "success", message: `${data.name} can now sign in with ${data.login_id}.` });
      setForm({ ...emptyEmployee, branch: employeeOptions.branches[0] || "", department: employeeOptions.departments[0] || "", role: activeRoles.find((role) => role.key === "staff")?.key || activeRoles[0]?.key || "staff" });
      setTab("team");
      return load();
    }).catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Employee could not be added." }))
      .finally(() => setSaving(false));
  };

  const saveEdit = (event) => {
    event.preventDefault();
    if ((editing.password || editing.confirm_password) && editing.password !== editing.confirm_password) {
      setToast({ type: "error", message: "New passwords must match." });
      return;
    }
    setSaving(true);
    api.put(`/employees/${editing.id}`, editing).then(({ data }) => {
      if (data.id === user?.id) updateCurrentUser(data);
      setToast({ type: "success", message: "Employee access updated." });
      setEditing(null);
      return load();
    }).catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Employee could not be updated." }))
      .finally(() => setSaving(false));
  };

  const selectEmployeePhoto = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    try {
      const avatarUrl = await readProfileImage(file);
      setEditing((current) => ({ ...current, avatar_url: avatarUrl }));
    } catch (error) {
      setToast({ type: "error", message: error.message });
    }
  };

  const deleteEmployee = (employee) => {
    if (!window.confirm(`Permanently delete ${employee.name} from the database? This cannot be undone. Their leads, customers and tasks will be kept but unassigned.`)) return;
    api.delete(`/employees/${employee.id}`).then(({ data }) => {
      setToast({ type: "success", message: data?.message || "Employee access removed." });
      return load();
    }).catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Employee could not be deleted." }));
  };

  const startRole = (role = null) => {
    const template = role || roleData.roles.find((item) => item.key === "staff") || roleData.roles[0];
    setRoleForm(role ? { key: role.key, label: role.label, description: role.description || "", template: role.key, permissions: structuredClone(role.permissions || {}) } : { ...emptyRole, template: template?.key || "staff", permissions: structuredClone(template?.permissions || {}) });
    setShowRoleForm(true);
  };
  const applyTemplate = (key) => {
    const template = roleData.roles.find((role) => role.key === key);
    setRoleForm((current) => ({ ...current, template: key, permissions: structuredClone(template?.permissions || {}) }));
  };
  const setRolePermission = (page, action, allowed) => setRoleForm((current) => ({ ...current, permissions: { ...current.permissions, [page]: { ...(current.permissions[page] || {}), [action]: allowed } } }));
  const saveRole = (event) => {
    event.preventDefault();
    setSaving(true);
    const request = roleForm.key ? api.put(`/employees/roles/${roleForm.key}`, roleForm.key === "admin" || roleForm.key === "staff" ? { permissions: roleForm.permissions } : roleForm) : api.post("/employees/roles", roleForm);
    request.then(() => {
      setToast({ type: "success", message: roleForm.key ? "Role permissions updated." : "New CRM role created." });
      setShowRoleForm(false);
      setRoleForm(emptyRole);
      return load();
    }).catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Role could not be saved." }))
      .finally(() => setSaving(false));
  };
  const deleteRole = (role) => {
    const assigned = Number(role.user_count || 0);
    const reassignment = assigned ? ` ${assigned} assigned employee${assigned === 1 ? "" : "s"} will be moved to Staff.` : "";
    if (!window.confirm(`Permanently delete the ${role.label} role from the database?${reassignment} This cannot be undone.`)) return;
    api.delete(`/employees/roles/${role.key}`).then(({ data }) => {
      setToast({ type: "success", message: data?.message || "Role permanently deleted." });
      if (roleForm.key === role.key) {
        setShowRoleForm(false);
        setRoleForm(emptyRole);
      }
      return load();
    }).catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Role could not be deleted." }));
  };

  return <div className="page employees-page">
    <section className="employee-access-intro"><div><span>CRM access management</span><div className="title-with-explanation"><h2>People, roles and permissions</h2><HoverExplanation label="About employee access">Control who can sign in, what each role can see and who owns daily CRM execution.</HoverExplanation></div></div><div className="employee-access-count"><strong>{summary.active}{Number.isFinite(userLimit) ? ` / ${userLimit}` : ""}</strong><span>Active CRM users</span>{isAdministrator && can(user, "employees", "create") && (includedSeatsFull ? <Link className="btn primary employee-seat-action" to="/settings?tab=billing&extra_users=1">Add extra users · ₹{extraUserPrice.toLocaleString("en-IN")}/month</Link> : <button className="btn primary employee-seat-action" type="button" onClick={() => setTab("add employee")}><IconUserPlus size={16} /> Add employee</button>)}</div></section>
    <div className="employee-summary-grid"><Card><IconUsers /><span>Total users</span><strong>{items.length}</strong></Card><Card><IconUserCheck /><span>Active access</span><strong>{summary.active}</strong></Card><Card><IconUserOff /><span>Inactive access</span><strong>{summary.inactive}</strong></Card>{customRolesEnabled && <Card><IconShield /><span>Custom roles</span><strong>{summary.customRoles}</strong></Card>}</div>
    <div className="employee-tabs">{tabs.map((name) => <button type="button" className={tab === name ? "active" : ""} onClick={() => setTab(name)} key={name}>{name}</button>)}</div>

    {createdLoginId && <div className="notice employee-login-id"><strong>Login ID created</strong><span>{createdLoginId}</span><button onClick={() => setCreatedLoginId("")}>Dismiss</button></div>}

    {tab === "team" && <TeamGrid items={items} canEdit={can(user, "employees", "update")} canDelete={can(user, "employees", "delete")} currentUserId={user?.id} onEdit={setEditing} canInvite={can(user, "employees", "create")} onDelete={deleteEmployee} onResendInvite={(id) => api.post(`/employees/${id}/invitation/resend`).then(({data}) => setToast({type: "success", message: data.message})).catch(error => setToast({type: "error", message: error.response?.data?.message || "Invitation could not be resent."}))} />}
    {tab === "add employee" && can(user, "employees", "create") && <Card className="employee-create-card"><div className="employee-form-head"><div className="employee-form-icon"><IconUserPlus /></div><div><span>New CRM user</span><div className="title-with-explanation"><h2>Create employee access</h2><HoverExplanation label="About new employee access">The employee receives a unique login ID and the permissions assigned to the selected role.</HoverExplanation></div></div></div><EmployeeForm form={form} setForm={setForm} roles={assignableRoles} branches={employeeOptions.branches} departments={employeeOptions.departments} showPassword={showPassword} setShowPassword={setShowPassword} showConfirm={showConfirm} setShowConfirm={setShowConfirm} onSubmit={saveEmployee} saving={saving} /></Card>}
    {tab === "roles" && isAdministrator && <RolesWorkspace roles={availableRoles} canCreate={customRolesEnabled} onCreate={() => startRole()} onConfigure={startRole} onDelete={deleteRole} />}

    <Modal open={Boolean(editing)} title="Edit CRM user" onClose={() => setEditing(null)}>{editing && <EmployeeEditForm employee={editing} setEmployee={setEditing} roles={activeRoles} branches={employeeOptions.branches} departments={employeeOptions.departments} editingSelf={editingSelf} isAdministrator={isAdministrator} onPhotoChange={selectEmployeePhoto} onSubmit={saveEdit} onClose={() => setEditing(null)} saving={saving} />}</Modal>

    <Modal open={showRoleForm} title={roleForm.key ? `Configure ${roleForm.label}` : "Create CRM role"} onClose={() => setShowRoleForm(false)}><RoleForm form={roleForm} pages={roleData.pages} roles={roleData.roles} setForm={setRoleForm} setPermission={setRolePermission} applyTemplate={applyTemplate} onSubmit={saveRole} onClose={() => setShowRoleForm(false)} saving={saving} /></Modal>
    <Toast toast={toast} />
  </div>;
}

function TeamGrid({ items, canEdit, canDelete, currentUserId, onEdit, onDelete, onResendInvite, canInvite }) {
  return <div className="employee-grid access-grid">{items.map((employee) => <Card className={`employee-access-card ${employee.is_active ? "" : "inactive"}`} key={employee.id}><header><ProfileAvatar user={employee} className="big" /><div><strong>{employee.name}</strong><span>{employee.login_id}</span></div><Badge tone={employee.is_active ? "teal" : "red"}>{employee.is_active ? "Active" : employee.signup_method === "invite" && !employee.email_verified_at ? "Invitation pending" : "Inactive"}</Badge></header><div className="employee-role-line"><IconShield size={16} /><strong>{employee.role_label}</strong><span>{employee.department || "No department"}</span></div><dl><div><dt>Email</dt><dd>{employee.email}</dd></div><div><dt>Phone</dt><dd>{employee.phone || "—"}</dd></div><div><dt>Branch</dt><dd>{employee.branch || "—"}</dd></div><div><dt>Last login</dt><dd>{employee.last_login ? new Date(employee.last_login).toLocaleDateString() : "Never"}</dd></div></dl>{(canEdit || canDelete || canInvite) && <footer>{canInvite && employee.signup_method === "invite" && !employee.is_active && !employee.email_verified_at && <button className="btn ghost" onClick={() => onResendInvite(employee.id)}>Resend invitation</button>}{canEdit && <button className="btn ghost" onClick={() => onEdit({ ...employee, role: employee.role_key, password: "", confirm_password: "" })}><IconEdit size={16} /> Edit access</button>}{canDelete && <button className="danger-btn" disabled={employee.id === currentUserId} title={employee.id === currentUserId ? "You cannot delete your own account." : "Permanently delete employee"} onClick={() => onDelete(employee)}><IconTrash size={16} /> Delete</button>}</footer>}</Card>)}{!items.length && <div className="empty">No CRM users have been added.</div>}</div>;
}

function EmployeeEditForm({ employee, setEmployee, roles, branches, departments, editingSelf, isAdministrator, onPhotoChange, onSubmit, onClose, saving }) {
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const set = (key, value) => setEmployee((current) => ({ ...current, [key]: value }));
  return <form className="employee-edit-form" onSubmit={onSubmit}>
    <div className="employee-edit-person"><ProfileAvatar user={employee} className="big" /><div><strong>{employee.name}</strong><span>{employee.login_id} · {employee.email}</span></div><div className="employee-photo-actions"><label className="btn ghost"><IconCamera size={16} />{employee.avatar_url ? "Change photo" : "Upload photo"}<input className="visually-hidden" type="file" accept="image/png,image/jpeg,image/webp" onChange={onPhotoChange} /></label>{employee.avatar_url && <button className="danger-btn" type="button" onClick={() => set("avatar_url", null)}>Remove</button>}</div></div>
    <label className="field"><span>Full name*</span><input value={employee.name || ""} onChange={(e) => set("name", e.target.value)} required /></label>
    <label className="field"><span>Phone number*</span><PhoneInput value={employee.phone || ""} onChange={(phone) => set("phone", phone)} required /></label>
    <label className="field"><span>Email address*</span><input type="email" value={employee.email || ""} onChange={(e) => set("email", e.target.value)} required /><small>Email receives the six-digit login code when WhatsApp is unavailable.</small></label>
    <label className="field"><span>Login ID*</span><input value={employee.login_id || ""} onChange={(e) => set("login_id", e.target.value.toLowerCase().replace(/[^a-z0-9._-]/g, ""))} minLength={3} maxLength={50} required /><small>Letters, numbers, dots, underscores and hyphens only.</small></label>
    <label className="field"><span>Role*</span><select disabled={editingSelf || !isAdministrator} value={employee.role_key} onChange={(e) => setEmployee((current) => ({ ...current, role: e.target.value, role_key: e.target.value }))}>{roles.map((role) => <option value={role.key} key={role.key}>{role.label}</option>)}</select>{(editingSelf || !isAdministrator) && <small>{editingSelf ? "Your own role is protected." : "Only an administrator can change roles."}</small>}</label>
    <label className="field"><span>Department*</span><select value={employee.department || departments[0] || ""} onChange={(e) => set("department", e.target.value)} required>{withCurrentOption(departments, employee.department).map((value) => <option key={value}>{value}</option>)}</select></label>
    <label className="field"><span>Branch*</span><select value={employee.branch || branches[0] || ""} onChange={(e) => set("branch", e.target.value)} required>{withCurrentOption(branches, employee.branch).map((value) => <option key={value}>{value}</option>)}</select></label>
    <label className="field employee-readonly-field"><span>Last login</span><input value={employee.last_login ? new Date(employee.last_login).toLocaleString() : "Never"} readOnly /><small>Updated automatically after successful authentication.</small></label>
    <div className="employee-password-heading"><strong>Reset password</strong><span>Leave both fields empty to keep the current password.</span></div>
    <label className="field password-field"><span>New password</span><input type={showPassword ? "text" : "password"} minLength={8} value={employee.password || ""} onChange={(e) => set("password", e.target.value)} autoComplete="new-password" /><button type="button" onClick={() => setShowPassword((value) => !value)} aria-label={showPassword ? "Hide new password" : "Show new password"}>{showPassword ? <IconEyeOff size={18} /> : <IconEye size={18} />}</button></label>
    <label className="field password-field"><span>Confirm new password</span><input type={showConfirm ? "text" : "password"} minLength={8} value={employee.confirm_password || ""} onChange={(e) => set("confirm_password", e.target.value)} autoComplete="new-password" /><button type="button" onClick={() => setShowConfirm((value) => !value)} aria-label={showConfirm ? "Hide password confirmation" : "Show password confirmation"}>{showConfirm ? <IconEyeOff size={18} /> : <IconEye size={18} />}</button></label>
    <label className="employee-active-control"><input type="checkbox" disabled={editingSelf} checked={Boolean(employee.is_active)} onChange={(e) => set("is_active", e.target.checked)} /><span><strong>CRM access active</strong><small>{editingSelf ? "Your own access is protected." : "Inactive users cannot sign in."}</small></span></label>
    <div className="employee-modal-actions"><Button variant="ghost" type="button" onClick={onClose}>Cancel</Button><Button disabled={saving}>{saving ? "Saving..." : "Save all changes"}</Button></div>
  </form>;
}

function EmployeeForm({ form, setForm, roles, branches, departments, showPassword, setShowPassword, showConfirm, setShowConfirm, onSubmit, saving }) {
  const set = (key, value) => setForm((current) => ({ ...current, [key]: value }));
  return <form className="employee-access-form" onSubmit={onSubmit}><label className="field"><span>Full name*</span><input value={form.name} onChange={(e) => set("name", e.target.value)} required /></label><label className="field"><span>Phone number*</span><PhoneInput value={form.phone} onChange={(value) => set("phone", value)} required /></label><label className="field"><span>Email address*</span><input type="email" value={form.email} onChange={(e) => set("email", e.target.value)} required /></label><label className="field"><span>CRM role*</span><select value={form.role} onChange={(e) => set("role", e.target.value)} required>{roles.map((role) => <option value={role.key} key={role.key}>{role.label}</option>)}</select><small>Role controls every page and action this employee may use.</small></label><label className="field"><span>Department*</span><select value={form.department} onChange={(e) => set("department", e.target.value)} required>{departments.map((value) => <option key={value}>{value}</option>)}</select></label><label className="field"><span>Branch*</span><select value={form.branch} onChange={(e) => set("branch", e.target.value)} required>{branches.map((value) => <option key={value}>{value}</option>)}</select></label><label className="field password-field"><span>Password*</span><input type={showPassword ? "text" : "password"} minLength={8} value={form.password} onChange={(e) => set("password", e.target.value)} required /><button type="button" onClick={() => setShowPassword((value) => !value)}>{showPassword ? <IconEyeOff size={18} /> : <IconEye size={18} />}</button></label><label className="field password-field"><span>Confirm password*</span><input type={showConfirm ? "text" : "password"} minLength={8} value={form.confirm_password} onChange={(e) => set("confirm_password", e.target.value)} required /><button type="button" onClick={() => setShowConfirm((value) => !value)}>{showConfirm ? <IconEyeOff size={18} /> : <IconEye size={18} />}</button></label><div className="employee-create-action"><Button disabled={saving}>{saving ? "Creating access..." : "Create employee access"}</Button></div></form>;
}

function withCurrentOption(options, current) {
  if (!current || options.some((value) => value.toLowerCase() === String(current).toLowerCase())) return options;
  return [current, ...options];
}

function RolesWorkspace({ roles, canCreate, onCreate, onConfigure, onDelete }) {
  return <><div className="role-workspace-head"><div><span>Role library</span><div className="title-with-explanation"><h2>{canCreate ? "Reusable CRM access roles" : "Basic admin and staff permissions"}</h2><HoverExplanation label="About CRM roles">{canCreate ? "Create a role once, configure its permissions, then assign it to any employee." : "Configure the included Administrator and Staff roles. Custom roles are available with Premium."}</HoverExplanation></div></div>{canCreate ? <Button onClick={onCreate}>+ Add role</Button> : <Link className="btn primary" to="/settings?tab=billing&upgrade=custom_roles">+ Add role · Premium</Link>}</div><div className="role-card-grid">{roles.map((role) => { const canConfigure = role.is_system || canCreate; return <Card className={`role-card ${role.is_active ? "" : "inactive"}`} key={role.key}><header><div className="role-icon"><IconShield /></div><Badge tone={role.is_system ? "teal" : role.is_active ? "purple" : "red"}>{role.is_system ? "System" : role.is_active ? "Custom" : "Inactive"}</Badge></header><h3>{role.label}</h3><p>{role.description || "Custom CRM access role"}</p><div className="role-users"><strong>{role.active_user_count}</strong><span>Active users · {role.user_count} total</span></div><small>{countAllowed(role.permissions)} allowed activities</small><div className="role-card-actions">{canConfigure && <button className="btn ghost" onClick={() => onConfigure(role)}>Configure permissions</button>}{!role.is_system && <button className="danger-btn" onClick={() => onDelete(role)}>Delete role</button>}</div></Card>; })}</div></>;
}

function RoleForm({ form, pages, roles, setForm, setPermission, applyTemplate, onSubmit, onClose, saving }) {
  const system = form.key === "admin" || form.key === "staff";
  return <form className="role-form" onSubmit={onSubmit}>{!system && <div className="role-basics"><label className="field"><span>Role name*</span><input value={form.label} onChange={(e) => setForm({ ...form, label: e.target.value })} placeholder="Example: Sales Manager" required /></label><label className="field"><span>Start from</span><select value={form.template} onChange={(e) => applyTemplate(e.target.value)}>{roles.filter((role) => role.is_active).map((role) => <option value={role.key} key={role.key}>{role.label}</option>)}</select></label><label className="field wide"><span>Description</span><input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="What this role is responsible for" /></label></div>}<div className="role-permission-note"><IconShield size={18} /><span><strong>Set least-privilege access</strong><small>Enable only the pages and actions needed for this role.</small></span></div><div className="role-permission-list">{pages.map((page) => <section key={page.key}><header><strong>{page.label}</strong><button type="button" onClick={() => page.actions.forEach((action) => setPermission(page.key, action, true))}>Allow all</button></header><div>{page.actions.map((action) => <label key={action}><input type="checkbox" checked={Boolean(form.permissions?.[page.key]?.[action])} onChange={(e) => setPermission(page.key, action, e.target.checked)} /><span>{action.replaceAll("_", " ")}</span></label>)}</div></section>)}</div><div className="employee-modal-actions"><Button variant="ghost" type="button" onClick={onClose}>Cancel</Button><Button disabled={saving}>{saving ? "Saving role..." : form.key ? "Save permissions" : "Create role"}</Button></div></form>;
}

function countAllowed(permissions = {}) {
  return Object.values(permissions).reduce((total, page) => total + Object.values(page || {}).filter(Boolean).length, 0);
}
