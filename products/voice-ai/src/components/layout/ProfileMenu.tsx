import { ChevronDown, CreditCard, HelpCircle, LogOut, Settings, UserRound, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useQueryClient, useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import type { Subscription } from "../../api/billing";
import { isAgent } from "../../utils/role";
import "./ProfileMenu.css";

export function ProfileMenu() {
  const queryClient = useQueryClient();
  async function onLogout() {
    await queryClient.cancelQueries();
    queryClient.clear();
    localStorage.removeItem("digidara-token");
    localStorage.removeItem("digidara-user");
    window.location.replace("/login");
  }
  const [open, setOpen] = useState(false);
  const [panel, setPanel] = useState<"profile" | "help" | null>(null);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const location = useLocation();
  const agent = isAgent();
  let user: { full_name?: string; email?: string; workspace_slug?: string; tenant_name?: string; role_code?: string } = {};
  try { user = JSON.parse(localStorage.getItem("digidara-user") || "{}") || {}; } catch { /* Missing session details use safe labels. */ }
  const name = user.full_name || "Account";
  const workspace = user.tenant_name || user.workspace_slug || "Workspace";
  const initials = name.split(/\s+/).map(word => word[0]).slice(0, 2).join("").toUpperCase();
  const subscription = useQuery({
    queryKey: ["billing", "subscription"],
    queryFn: async () => (await api.get<Subscription>("/billing/subscription")).data,
    enabled: open && !agent,
    retry: false,
    staleTime: 60_000,
  });
  const plan = subscription.data?.plan_code;
  useEffect(() => { setOpen(false); }, [location.pathname, location.search]);
  useEffect(() => {
    if (!open) return;
    const outside = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") { setOpen(false); trigger.current?.focus(); }
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => { document.removeEventListener("pointerdown", outside); document.removeEventListener("keydown", escape); };
  }, [open]);
  useEffect(() => {
    if (panel) dialog.current?.showModal();
    else if (dialog.current?.open) dialog.current.close();
  }, [panel]);
  function showPanel(next: "profile" | "help") { setOpen(false); setPanel(next); }
  return <>
    <div className="account-menu" ref={root} onBlur={event => {
      if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget as Node)) setOpen(false);
    }}>
      <button type="button" className="profile-btn" ref={trigger} aria-label="Account menu" aria-expanded={open} aria-controls="account-dropdown" onClick={() => setOpen(value => !value)}>
        <span>{initials}</span><b>{name}<small>{user.email || workspace}</small></b><ChevronDown size={16} />
      </button>
      {open && <nav id="account-dropdown" className="account-dropdown" aria-label="Account">
        <div className="account-menu-head"><strong>{name}</strong><small>{user.email || workspace}</small>{!agent && <small>{plan ? `${plan} plan` : subscription.isError ? "Plan unavailable" : "Loading plan…"}</small>}</div>
        {!agent && <Link to="/billing"><CreditCard size={18} />Manage Plan</Link>}
        <button type="button" onClick={() => showPanel("profile")}><UserRound size={18} />Profile</button>
        {!agent && <Link to="/settings"><Settings size={18} />Settings</Link>}
        <button type="button" onClick={() => showPanel("help")}><HelpCircle size={18} />Help</button>
        <button type="button" className="account-logout" onClick={() => { setOpen(false); void onLogout(); }}><LogOut size={18} />Log Out</button>
      </nav>}
    </div>
    <dialog className="account-dialog" ref={dialog} aria-labelledby="account-dialog-title" onClose={() => { setPanel(null); trigger.current?.focus(); }} onClick={event => { if (event.target === event.currentTarget) dialog.current?.close(); }}>
      <div className="account-dialog-body">
        <header><h2 id="account-dialog-title">{panel === "profile" ? "Profile" : "Voice AI Help"}</h2><button type="button" className="icon-btn" aria-label="Close" onClick={() => dialog.current?.close()}><X size={18} /></button></header>
        {panel === "profile" ? <dl><dt>Name</dt><dd>{name}</dd><dt>Email</dt><dd>{user.email || "Not available"}</dd><dt>Workspace</dt><dd>{workspace}</dd><dt>Role</dt><dd>{user.role_code || "Not available"}</dd></dl> : <>
          <p>Review recordings, transcripts and call summaries in Call History. Use Customers to manage contacts and Campaigns to organize calling.</p>
          <p>For account access or permissions, contact your workspace administrator. When reporting a call issue, include its call ID and time.</p>
          {!agent && <p>Manage your subscription in Usage &amp; Billing. Configure CRM connections, webhooks and permissions in Settings.</p>}
        </>}
      </div>
    </dialog>
  </>;
}
