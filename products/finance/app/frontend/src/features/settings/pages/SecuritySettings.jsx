import React, { useEffect, useState } from "react";
import { FiClock, FiKey, FiMonitor, FiShield } from "react-icons/fi";
import api from "../../../services/api";

const device = (value) => value ? value.replace(/\s+/g, " ").slice(0, 90) : "Unknown browser or device";
const date = (value) => value ? new Date(value).toLocaleString() : "Not available";
const strongPassword = (value) => value.length >= 10 && /[a-z]/.test(value) && /[A-Z]/.test(value) && /\d/.test(value) && /[^A-Za-z0-9]/.test(value);

export default function SecuritySettings() {
  const [sessions, setSessions] = useState([]);
  const [form, setForm] = useState({ currentPassword: "", newPassword: "", confirmPassword: "" });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const loadSessions = () => api.get("/auth/sessions").then(({ data }) => setSessions(data)).catch(() => setError("Active sessions could not be loaded."));
  useEffect(() => { loadSessions(); }, []);
  const changePassword = async (event) => {
    event.preventDefault(); setError(""); setMessage("");
    if (form.newPassword !== form.confirmPassword) return setError("New password confirmation does not match.");
    if (!strongPassword(form.newPassword)) return setError("New password must be at least 10 characters and include uppercase, lowercase, number, and symbol.");
    try { const { data } = await api.post("/auth/change-password", { currentPassword: form.currentPassword, newPassword: form.newPassword }); setMessage(data.message); setForm({ currentPassword: "", newPassword: "", confirmPassword: "" }); await loadSessions(); }
    catch (requestError) { setError(requestError.response?.data?.message || "Password could not be changed."); }
  };
  const revokeOthers = async () => { setError(""); const { data } = await api.post("/auth/sessions/revoke-others"); setMessage(data.message); await loadSessions(); };
  return <div className="max-w-3xl space-y-5 pb-8">
    <header className="rounded-2xl border border-[var(--product-border)] bg-white p-6 shadow-sm"><div className="flex items-center gap-3"><span className="rounded-xl bg-[#EBE7FF] p-3 text-[#4B30BD]"><FiShield /></span><div><h1 className="text-2xl font-bold">Security Settings</h1><p className="text-sm text-[#5D6270]">Manage your password and attributable sessions.</p></div></div></header>
    {(message || error) && <p className={`rounded-xl p-3 text-sm font-semibold ${error ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}>{error || message}</p>}
    <section className="rounded-2xl border border-[var(--product-border)] bg-white p-5 shadow-sm"><h2 className="flex items-center gap-2 text-lg font-bold"><FiKey className="text-[#5B3FE6]" /> Change password</h2><form onSubmit={changePassword} className="mt-4 grid gap-3 sm:grid-cols-2"><input required type="password" autoComplete="current-password" placeholder="Current password" value={form.currentPassword} onChange={(e) => setForm({ ...form, currentPassword: e.target.value })} className="h-11 rounded-xl border border-[#D4D7E1] px-3 text-sm sm:col-span-2" /><input required minLength={10} type="password" autoComplete="new-password" placeholder="New strong password" value={form.newPassword} onChange={(e) => setForm({ ...form, newPassword: e.target.value })} className="h-11 rounded-xl border border-[#D4D7E1] px-3 text-sm" /><input required minLength={10} type="password" autoComplete="new-password" placeholder="Confirm new password" value={form.confirmPassword} onChange={(e) => setForm({ ...form, confirmPassword: e.target.value })} className="h-11 rounded-xl border border-[#D4D7E1] px-3 text-sm" /><p className="text-xs font-semibold text-[#686372] sm:col-span-2">Use 10+ characters with uppercase, lowercase, number, and symbol.</p><button className="h-11 rounded-xl bg-[#5B3FE6] px-4 text-sm font-bold text-white sm:col-span-2 sm:justify-self-end">Update password</button></form></section>
    <section className="rounded-2xl border border-[var(--product-border)] bg-white p-5 shadow-sm"><div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="flex items-center gap-2 text-lg font-bold"><FiMonitor className="text-[#5B3FE6]" /> Active sessions</h2><p className="mt-1 text-sm text-[#5D6270]">Raw token identifiers are never displayed.</p></div><button onClick={revokeOthers} className="rounded-xl border border-[#D4D7E1] px-3 py-2 text-xs font-bold text-[#4B30BD]">Sign out other sessions</button></div><div className="mt-4 space-y-2">{sessions.map((session) => <div key={session.id} className="flex items-start justify-between gap-3 rounded-xl border border-[#E2E4EA] p-3"><div><p className="text-sm font-bold">{session.current ? "Current device" : device(session.userAgent)}</p><p className="mt-1 flex items-center gap-1 text-xs text-[#686372]"><FiClock /> Last active {date(session.lastSeenAt)}</p></div><span className={`rounded-full px-2 py-1 text-[10px] font-bold ${session.active ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600"}`}>{session.active ? "Active" : "Ended"}</span></div>)}</div></section>
  </div>;
}
