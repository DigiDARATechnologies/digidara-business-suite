import {
  CheckCircle2,
  Clock3,
  CreditCard,
  KeyRound,
  Mail,
  Moon,
  Phone,
  Plus,
  Search,
  ShieldCheck,
  Sun,
  UserCog,
  UserRound,
  Users,
  X,
} from "lucide-react";
import { FormEvent, useEffect, useMemo, useState } from "react";
import toast from "react-hot-toast";
import { createAdmin } from "../api/auth";
import { getErrorMessage } from "../api/client";
import { useSystemData, useUsageSummary } from "../api/insights";
import { AdminHero, AdminSection, AdminStat } from "../components/admin/AdminHero";
import { PlanSubscriptionPanel } from "../components/PlanSubscriptionPanel";
import "../styles/admin.css";

type StoredUser = { full_name?: string; email?: string; role_code?: string; workspace_slug?: string; tenant_name?: string };

function storedUser(): StoredUser {
  try {
    return JSON.parse(localStorage.getItem("digidara-user") || "{}") as StoredUser;
  } catch {
    return {};
  }
}

function initials(name: string): string {
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .map((part) => part[0])
      .slice(0, 2)
      .join("")
      .toUpperCase() || "?"
  );
}

function formatDateTime(value?: string | null): string {
  if (!value) return "Never";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

const AdminLoading = ({ text = "Loading…" }: { text?: string }) => <div className="admin-section admin-placeholder">{text}</div>;

/* ------------------------------------------------------------------ Team & Roles */

interface TeamMember {
  id: number;
  full_name: string;
  email: string;
  role_code: string;
  is_active: number | boolean;
  mfa_enabled?: number | boolean;
  last_login_at?: string | null;
}

type RoleFilter = "all" | "admin" | "agent";

export function TeamAdmin() {
  const q = useSystemData("team");
  const members = (q.data || []) as TeamMember[];
  const me = storedUser();
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState<RoleFilter>("all");

  const counts = useMemo(
    () => ({
      total: members.length,
      admin: members.filter((m) => m.role_code === "admin").length,
      agent: members.filter((m) => m.role_code === "agent").length,
      active: members.filter((m) => Boolean(m.is_active)).length,
    }),
    [members],
  );

  const visible = members.filter((m) => {
    if (roleFilter !== "all" && m.role_code !== roleFilter) return false;
    const term = search.trim().toLowerCase();
    return !term || m.full_name?.toLowerCase().includes(term) || m.email?.toLowerCase().includes(term);
  });

  return (
    <div className="admin-page">
      <section className="admin-stats">
        <AdminStat icon={Users} label="Team members" value={counts.total} tone="blue" />
        <AdminStat icon={ShieldCheck} label="Administrators" value={counts.admin} tone="violet" />
        <AdminStat icon={UserRound} label="Agents" value={counts.agent} tone="teal" />
        <AdminStat icon={CheckCircle2} label="Active accounts" value={counts.active} tone="amber" />
      </section>

      <AdminSection
        title="Members"
        description="Everyone who can sign in to this workspace."
        actions={
          <div className="admin-toolbar">
            <button className="accent-btn" onClick={() => setOpen(true)}>
              <Plus size={16} />
              Add team member
            </button>
            <label className="admin-search">
              <Search size={16} />
              <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search name or email" aria-label="Search team members" />
            </label>
            <div className="admin-segmented" role="tablist" aria-label="Filter by role">
              {(["all", "admin", "agent"] as RoleFilter[]).map((role) => (
                <button key={role} type="button" role="tab" aria-selected={roleFilter === role} className={roleFilter === role ? "active" : ""} onClick={() => setRoleFilter(role)}>
                  {role === "all" ? "All" : role === "admin" ? "Admins" : "Agents"}
                </button>
              ))}
            </div>
          </div>
        }
      >
        {q.isLoading ? (
          <div className="admin-placeholder">Loading team…</div>
        ) : q.isError ? (
          <div className="admin-placeholder">Unable to load team. {getErrorMessage(q.error)}</div>
        ) : !visible.length ? (
          <div className="admin-empty">
            <Users size={28} />
            <b>{members.length ? "No members match this filter" : "No team members yet"}</b>
            <p>{members.length ? "Try a different search or role." : "Add your first teammate to share the workload."}</p>
          </div>
        ) : (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Member</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Two-factor</th>
                  <th>Last sign-in</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((m) => {
                  const isMe = Boolean(me.email) && me.email?.toLowerCase() === m.email?.toLowerCase();
                  return (
                    <tr key={m.id}>
                      <td>
                        <div className="member-cell">
                          <span className={`member-avatar role-${m.role_code}`}>{initials(m.full_name || m.email)}</span>
                          <div>
                            <b>
                              {m.full_name}
                              {isMe && <span className="you-tag">You</span>}
                            </b>
                            <small>{m.email}</small>
                          </div>
                        </div>
                      </td>
                      <td>
                        <span className={`role-pill role-${m.role_code}`}>
                          {m.role_code === "admin" ? <ShieldCheck size={14} /> : <UserRound size={14} />}
                          {m.role_code === "admin" ? "Administrator" : m.role_code === "agent" ? "Agent" : m.role_code}
                        </span>
                      </td>
                      <td>
                        <span className={`state-pill ${m.is_active ? "on" : "off"}`}>{m.is_active ? "Active" : "Disabled"}</span>
                      </td>
                      <td className="muted-cell">{m.mfa_enabled ? "Enabled" : "Off"}</td>
                      <td className="muted-cell">{formatDateTime(m.last_login_at)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </AdminSection>

      {open && <AddMemberModal onClose={() => setOpen(false)} onCreated={() => q.refetch()} />}
    </div>
  );
}

function AddMemberModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => unknown }) {
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role_code: "agent" as "admin" | "agent" });
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await createAdmin(form);
      toast.success(form.role_code === "admin" ? "Administrator created." : "Team member created.");
      onClose();
      await onCreated();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  const roles = [
    { code: "agent" as const, icon: UserRound, title: "Agent", text: "Customers, campaigns, calls and leads." },
    { code: "admin" as const, icon: ShieldCheck, title: "Administrator", text: "Everything, plus billing, numbers and settings." },
  ];

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <form className="modal admin-modal" onClick={(e) => e.stopPropagation()} onSubmit={submit}>
        <div className="admin-modal-head">
          <span className="admin-hero-icon small"><UserCog size={20} /></span>
          <div>
            <h2>Add team member</h2>
            <p>They can sign in right away with the temporary password.</p>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>

        <div className="admin-form">
          <label>
            <span>Full name</span>
            <input className="field" required minLength={2} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </label>
          <label>
            <span>Email</span>
            <input className="field" required type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </label>
          <label>
            <span>Temporary password (10+ characters)</span>
            <input className="field" required type="password" minLength={10} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </label>
          <fieldset>
            <legend>Role</legend>
            <div className="role-choice">
              {roles.map((role) => (
                <label key={role.code} className={`role-option ${form.role_code === role.code ? "active" : ""}`}>
                  <input type="radio" name="role" value={role.code} checked={form.role_code === role.code} onChange={() => setForm({ ...form, role_code: role.code })} />
                  <role.icon size={20} />
                  <span>
                    <b>{role.title}</b>
                    <small>{role.text}</small>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        <div className="button-row">
          <button type="button" className="soft-btn" onClick={onClose}>Cancel</button>
          <button className="accent-btn" disabled={busy}>{busy ? "Creating…" : "Create member"}</button>
        </div>
      </form>
    </div>
  );
}

/* ------------------------------------------------------------------ Usage & Billing */

export function Billing() {
  const q = useUsageSummary();
  const d = q.data;

  return (
    <div className="admin-page">
      <AdminHero icon={CreditCard} title="Usage & Billing" description="Your plan, AI call minutes and add-ons." />

      <PlanSubscriptionPanel />

      {q.isLoading ? (
        <AdminLoading text="Loading usage…" />
      ) : q.isError || !d ? (
        <AdminLoading text="Usage data could not be loaded." />
      ) : (
        <>
          <section className="admin-stats two">
            <AdminStat icon={Phone} label="Calls this month" value={Number(d.calls).toLocaleString("en-IN")} tone="blue" />
            <AdminStat icon={Clock3} label="Minutes this month" value={(Number(d.seconds) / 60).toFixed(1)} tone="teal" />
          </section>

          <AdminSection title="Usage by customer" description="Calls and minutes for each customer this month.">
            {d.customers.length ? (
              <div className="admin-table-wrap">
                <table className="admin-table compact">
                  <thead>
                    <tr>
                      <th>Customer</th>
                      <th className="num">Calls</th>
                      <th className="num">Minutes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.customers.map((x) => (
                      <tr key={x.id}>
                        <td>
                          <div className="member-cell">
                            <span className="member-avatar">{initials(x.name || "?")}</span>
                            <b>{x.name}</b>
                          </div>
                        </td>
                        <td className="num">{x.calls}</td>
                        <td className="num strong">{(Number(x.seconds) / 60).toFixed(1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="admin-empty">
                <Phone size={28} />
                <b>No usage yet</b>
                <p>Usage appears here after your first completed call.</p>
              </div>
            )}
          </AdminSection>
        </>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ Settings */

type Theme = "light" | "dark";

function useTheme(): [Theme, (theme: Theme) => void] {
  const [theme, setThemeState] = useState<Theme>(() => (localStorage.getItem("digidara-theme") === "dark" ? "dark" : "light"));
  useEffect(() => {
    const sync = (event: Event) => setThemeState((event as CustomEvent<Theme>).detail);
    window.addEventListener("digidara-theme-change", sync);
    return () => window.removeEventListener("digidara-theme-change", sync);
  }, []);
  function setTheme(next: Theme) {
    document.documentElement.dataset.theme = next;
    localStorage.setItem("digidara-theme", next);
    setThemeState(next);
    window.dispatchEvent(new CustomEvent<Theme>("digidara-theme-change", { detail: next }));
  }
  return [theme, setTheme];
}

/** Light/dark picker shown in Settings → General. Stays in sync with the top-bar toggle. */
export function ThemeChooser() {
  const [theme, setTheme] = useTheme();
  return (
    <div className="theme-choice" role="radiogroup" aria-label="Theme">
      {(["light", "dark"] as Theme[]).map((option) => (
        <button key={option} type="button" role="radio" aria-checked={theme === option} className={`theme-option ${option} ${theme === option ? "active" : ""}`} onClick={() => setTheme(option)}>
          <span className="theme-preview" aria-hidden="true"><i /><i /><i /></span>
          <span className="theme-label">
            {option === "light" ? <Sun size={16} /> : <Moon size={16} />}
            {option === "light" ? "Light" : "Dark"}
          </span>
        </button>
      ))}
    </div>
  );
}

/** The signed-in account's details, shown in Settings → General. */
export function AccountDetails() {
  const user = storedUser();
  return (
    <dl className="account-list">
      <div><dt><UserRound size={16} />Name</dt><dd>{user.full_name || "—"}</dd></div>
      <div><dt><Mail size={16} />Email</dt><dd>{user.email || localStorage.getItem("digidara-user-email") || "—"}</dd></div>
      <div><dt><ShieldCheck size={16} />Role</dt><dd><span className={`role-pill role-${user.role_code || "admin"}`}>{user.role_code === "agent" ? "Agent" : "Administrator"}</span></dd></div>
      <div><dt><KeyRound size={16} />Workspace ID</dt><dd><code>{user.workspace_slug || localStorage.getItem("digidara-workspace-slug") || "—"}</code></dd></div>
    </dl>
  );
}
