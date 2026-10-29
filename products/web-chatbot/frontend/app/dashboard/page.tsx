"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { Agent, AgentChannel, TONES, createAgent, listAgents, updateAgent } from "../../lib/agents";
import { buildEmbedSnippet } from "../../lib/embed";
import { clearSession, CurrentUser, fetchCurrentUser, fetchTenant, readSessionCookie, TenantInfo } from "../../lib/auth";
import { deleteLead, generateLeadSummary, Lead, LeadPage, listLeadsPage, updateLead } from "../../lib/leads";
import { fetchUsageSummary, formatTokens, UsageSummary } from "../../lib/usage";
import { Button, Card, ChannelBadge, ChannelIcon, FieldError, Input, Label, Select, Spinner, SystemPromptExamples, Textarea } from "../../components/ui";
import { fetchBilling, formatCompact } from "../../lib/billing";
import AgentWorkspace, { StepId } from "./AgentWorkspace";
import AgentCard from "../../components/AgentCard";
import SetupAttention from "../../components/SetupAttention";
import PauseDialog from "../../components/PauseDialog";
import BillingView from "./BillingView";
import OverviewView from "./OverviewView";
import ConversationsView from "./ConversationsView";
import CrmConnectionView from "./CrmConnectionView";
import { AutomationLockup } from "../../components/AutomationLockup";
import "./dash.css";
import { SuiteDashboardCard, SUITE_PROMOS } from "../../components/marketing/SuitePromo";
import { HelpView } from "../help/HelpView";

/* ─── Constants ─────────────────────────────────────────────────── */

const CHANNELS: { value: AgentChannel; label: string; gradient: string; border: string }[] = [
  { value: "website",   label: "Website",   gradient: "from-indigo-500 to-violet-600",  border: "border-indigo-500/40" },
  { value: "whatsapp",  label: "WhatsApp",  gradient: "from-emerald-500 to-teal-600",   border: "border-emerald-500/40" },
  { value: "messenger", label: "Messenger", gradient: "from-blue-500 to-cyan-600",      border: "border-blue-500/40" },
  { value: "instagram", label: "Instagram", gradient: "from-pink-500 to-rose-600",      border: "border-pink-500/40" },
];

const NAV_ITEMS: { value: AgentChannel; label: string; detail: string }[] = [
  { value: "website",   label: "Website AI Chatbot",   detail: "Build your website assistant" },
  { value: "whatsapp",  label: "WhatsApp AI Automation",  detail: "Automate WhatsApp replies" },
  { value: "instagram", label: "Instagram AI Automation", detail: "Manage Instagram messages" },
  { value: "messenger", label: "Facebook Messenger AI Automation",   detail: "Automate Messenger chats" },
];

/** Sidebar status for a channel: Live once an agent is set up, connected and not paused. */
function channelStatus(list: Agent[]): { label: string; dot: string; text: string } {
  if (list.length === 0) return { label: "Not set up", dot: "bg-white/25", text: "text-white/50" };
  if (list.some(a => a.setup_completed && a.channel_connected && !a.paused))
    return { label: "Live", dot: "bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,0.8)]", text: "text-emerald-300" };
  if (list.every(a => a.paused)) return { label: "Paused", dot: "bg-slate-400", text: "text-slate-300" };
  return { label: "Setup incomplete", dot: "bg-amber-400", text: "text-amber-300" };
}

/* ─── Page ──────────────────────────────────────────────────────── */

export default function DashboardPage() {
  const router = useRouter();
  const [token, setToken]               = useState<string | null>(null);
  const [user, setUser]                 = useState<CurrentUser | null>(null);
  const [agents, setAgents]             = useState<Agent[]>([]);
  const [loading, setLoading]           = useState(true);
  const [showForm, setShowForm]         = useState(false);
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
  const [usage, setUsage]               = useState<UsageSummary | null>(null);
  const [tenant, setTenant]             = useState<TenantInfo | null>(null);
  const [leadTotal, setLeadTotal]         = useState(0);
  const [leadsKey, setLeadsKey]           = useState(0);
  const [loadingLeads, setLoadingLeads] = useState(false);
  const [activeChannel, setActiveChannel] = useState<AgentChannel>("website");
  const [view, setView] = useState<"overview" | "channels" | "conversations" | "leads" | "billing" | "crm-connection" | "help">("overview");
  const [balance, setBalance] = useState<number | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  // Set when Instagram's login redirect lands back here (?code=...&state=<agent id>).
  const [oauthReturnAgentId, setOauthReturnAgentId] = useState<string | null>(null);
  // Wizard step to open an agent on (set by the "steps left" shortcuts on the cards).
  const [openStep, setOpenStep] = useState<StepId | null>(null);
  // Pause / resume: the agent whose away-message dialog is open, and any request in flight.
  const [pauseDialog, setPauseDialog] = useState<{ agent: Agent; mode: "pause" | "edit" } | null>(null);
  const [pauseBusyId, setPauseBusyId] = useState<string | null>(null);
  const [pauseError, setPauseError] = useState<string | null>(null);
  // Sidebar is a fixed 256px column -- on narrow viewports it has to become an
  // off-canvas drawer instead of always-visible, or the content column next to
  // it never fits (see "horizontal overflow at 390px" bug).
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [groups, setGroups] = useState({ automations: true, workspace: true, account: true, suite: true });
  const toggleGroup = (g: "automations" | "workspace" | "account" | "suite") => setGroups((x) => ({ ...x, [g]: !x[g] }));
  const [collapsed, setCollapsed] = useState(false);
  useEffect(() => { try { setCollapsed(localStorage.getItem("sidebar") === "collapsed"); } catch { /* ignore */ } }, []);
  const toggleCollapsed = () => setCollapsed((c) => { const n = !c; try { localStorage.setItem("sidebar", n ? "collapsed" : "open"); } catch { /* ignore */ } return n; });

  function refreshUsage(t: string) {
    fetchUsageSummary(t).then(setUsage).catch(() => {});
    fetchBilling(t).then((b) => setBalance(b.unlimited ? Infinity : b.balance_tokens)).catch(() => {});
    setRefreshKey((k) => k + 1);
  }

  function refreshLeads(t: string) {
    setLoadingLeads(true);
    listLeadsPage(t, { limit: 1 }).then((pg) => setLeadTotal(pg.counts.All)).catch(() => {}).finally(() => setLoadingLeads(false));
    setLeadsKey((k) => k + 1);
  }

  function goToChannel(channel: AgentChannel) {
    setView("channels"); setActiveChannel(channel); setSelectedAgentId(null); setOpenStep(null); setShowForm(false);
    setSidebarOpen(false);
  }

  useEffect(() => {
    const sessionToken = readSessionCookie();
    const here = window.location.pathname + window.location.search;
    const loginUrl = `/login?redirect=${encodeURIComponent(here)}`;
    if (!sessionToken) { router.push(loginUrl); return; }
    setToken(sessionToken);
    Promise.all([fetchCurrentUser(sessionToken), listAgents(sessionToken), fetchTenant(sessionToken), listLeadsPage(sessionToken, { limit: 1 })])
      .then(([currentUser, agentList, tenantData, leadList]) => {
        if (!currentUser) { router.push(loginUrl); return; }
        setUser(currentUser);
        setAgents(agentList);
        setLeadTotal(leadList.counts.All);
        if (tenantData) setTenant(tenantData);
        refreshUsage(sessionToken);
        // Back from Instagram login: reopen that agent's Connect step so it can finish the connection.
        const params = new URLSearchParams(window.location.search);
        if (params.get("view") === "crm-connection") setView("crm-connection");
        if (params.get("code") || params.get("error")) {
          const state = params.get("state") || "";
          const isMessenger = state.startsWith("fbm_");
          const channel = isMessenger ? "messenger" : "instagram";
          const returning = agentList.find(a => a.id === (isMessenger ? state.slice(4) : state) && a.channel === channel);
          setView("channels"); setActiveChannel(channel);
          if (returning) { setOauthReturnAgentId(returning.id); setSelectedAgentId(returning.id); }
        }
      })
      .finally(() => setLoading(false));
  }, [router]);

  function toggleAgent(agent: Agent) {
    setOpenStep(null);
    setSelectedAgentId((cur) => (cur === agent.id ? null : agent.id));
  }

  /** Open an agent's workspace straight on the step that fixes something. */
  function openAgentStep(agent: Agent, step?: string) {
    setView("channels"); setActiveChannel(agent.channel); setShowForm(false); setSidebarOpen(false);
    setOpenStep((step as StepId | undefined) ?? null);
    setSelectedAgentId(agent.id);
  }

  async function savePause(agent: Agent, patch: { paused?: boolean; paused_message?: string | null }) {
    if (!token) return;
    setPauseBusyId(agent.id);
    setPauseError(null);
    try {
      const updated = await updateAgent(token, agent.id, patch);
      setAgents(prev => prev.map(a => (a.id === updated.id ? updated : a)));
      setPauseDialog(null);
    } catch (err) {
      setPauseError(err instanceof Error ? err.message : "Could not update the agent. Please try again.");
    } finally {
      setPauseBusyId(null);
    }
  }

  /** Resume straight away; pausing first asks what customers should be told. */
  function togglePause(agent: Agent) {
    if (agent.paused) { void savePause(agent, { paused: false }); return; }
    setPauseError(null);
    setPauseDialog({ agent, mode: "pause" });
  }

  function handleLogout() { clearSession(); router.push("/login"); }
  // A new agent just appears as a card; setup opens only when the user asks for it.
  function handleCreated(agent: Agent) { setAgents(p => [...p, agent]); setShowForm(false); }

  // Last setup step: remember on the server that this agent is set up, so its
  // card switches from "Set up agent" to "Edit" on every device.
  async function handleFinish(agent: Agent) {
    setSelectedAgentId(null);
    if (agent.setup_completed || !token) return;
    try {
      const updated = await updateAgent(token, agent.id, { setup_completed: true });
      setAgents(prev => prev.map(a => (a.id === updated.id ? updated : a)));
    } catch {
      /* the card just keeps offering "Set up agent"; nothing is lost */
    }
  }

  const [copiedAgentId, setCopiedAgentId] = useState<string | null>(null);
  function copyEmbed(agent: Agent) {
    const key = tenant?.widget_key ?? null;
    if (!key) return;
    navigator.clipboard.writeText(buildEmbedSnippet(agent, key)).then(() => {
      setCopiedAgentId(agent.id);
      setTimeout(() => setCopiedAgentId(null), 2000);
    });
  }

  // Bring the workspace into view when a card is opened.
  useEffect(() => {
    if (!selectedAgentId) return;
    const t = setTimeout(() => document.getElementById("agent-workspace")?.scrollIntoView({ behavior: "smooth", block: "start" }), 80);
    return () => clearTimeout(t);
  }, [selectedAgentId]);

  const selectedAgent = agents.find(a => a.id === selectedAgentId) ?? null;
  const activeChannelMeta = CHANNELS.find(c => c.value === activeChannel)!;
  // One agent per channel per tenant — once a channel has its agent, hide
  // the create button in favor of managing the existing one.
  const activeChannelHasAgent = agents.some(a => a.channel === activeChannel);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas">
        <div className="flex flex-col items-center gap-4">
          <div className="relative flex h-16 w-16 items-center justify-center">
            <div className="absolute inset-0 animate-ping rounded-full bg-blue-500/20" />
            <img src="/dilogo.png" alt="Digidara" className="relative h-14 w-14 rounded-full object-contain shadow-xl shadow-blue-500/25" />
          </div>
          <p className="text-sm text-fg-3">Loading your workspace…</p>
        </div>
      </div>
    );
  }

  return (
    <div className="dz flex min-h-screen bg-slate-50" data-collapsed={collapsed}>

      {/* ── Ambient background ── */}
      <div aria-hidden className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute left-72 top-0 h-[500px] w-[700px] rounded-full bg-indigo-200/40 blur-[120px] dark:bg-indigo-600/20" />
        <div className="absolute right-0 top-[40%] h-[300px] w-[400px] rounded-full bg-fuchsia-200/30 blur-[100px] dark:bg-fuchsia-600/15" />
      </div>

      {/* ── Mobile backdrop (closes the drawer on tap) ── */}
      {sidebarOpen && (
        <div
          aria-hidden
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 z-20 bg-slate-900/50 md:hidden"
        />
      )}

      {/* ── Left Sidebar: fixed on desktop, off-canvas drawer on mobile ── */}
      <aside
        className={`fixed inset-y-0 left-0 z-30 flex w-72 flex-col border-r border-white/5 dz-sidebar transition-transform duration-200 md:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >

        {/* Brand: plain logo, no card, to leave room for the automations */}
        <div className="dz-brand flex shrink-0 items-center justify-between border-b border-white/5 px-5 py-4">
          <span className="dz-brand-logo"><AutomationLockup onDark /></span>
          <button type="button" onClick={toggleCollapsed} className="dz-toggle hidden h-8 w-8 items-center justify-center rounded-lg text-white/70 transition hover:bg-white/10 hover:text-white md:flex" aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} title={collapsed ? "Expand sidebar" : "Collapse sidebar"}>
            <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8} style={{ transform: collapsed ? "rotate(180deg)" : "none" }}><path strokeLinecap="round" strokeLinejoin="round" d="M11 19l-7-7 7-7m8 14l-7-7 7-7" /></svg>
          </button>
        </div>

        {/* Nav */}
        <div className="sidebar-scroll flex-1 overflow-y-auto p-3">
          <button type="button" onClick={() => toggleGroup("workspace")} aria-expanded={groups.workspace} className="dz-group-head">
            <svg className="dz-group-ico" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.7}><path strokeLinecap="round" strokeLinejoin="round" d="M4 19V9m6 10V5m6 14v-7m4 7H2" /></svg>
            <span className="dz-group-label">Workspace</span>
            <svg className="dz-chev" style={{ transform: groups.workspace ? "rotate(180deg)" : "none" }} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
          </button>
          <nav className={`dz-group-body mb-4 flex flex-col gap-1 ${groups.workspace ? "" : "hidden"}`}>
            {([
              { v: "overview" as const, label: "Overview", path: "M4 19V9m6 10V5m6 14v-7m4 7H2", badge: null },
              { v: "conversations" as const, label: "Conversations", path: "M8 10h8M8 14h5m-9 6l2.5-3H19a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v14z", badge: null },
              { v: "leads" as const, label: "Leads", path: "M17 20h5v-1a4 4 0 00-3-3.87M9 20H4v-1a4 4 0 013-3.87m5-5.13a4 4 0 100-8 4 4 0 000 8zm6 3a4 4 0 10-8 0h8z", badge: leadTotal },
            ]).map((it) => (
              <button
                key={it.v}
                type="button"
                title={it.label}
                onClick={() => { setView(it.v); setSelectedAgentId(null); setShowForm(false); setSidebarOpen(false); }}
                aria-current={view === it.v ? "page" : undefined}
                className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left transition-all duration-200 ${
                  view === it.v
                    ? "bg-gradient-to-r from-indigo-600/30 to-fuchsia-600/10 text-white ring-1 ring-indigo-500/30"
                    : "text-white/55 hover:bg-white/5 hover:text-white/85"
                }`}
              >
                <svg className="h-5 w-5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d={it.path} />
                </svg>
                <span className={`min-w-0 flex-1 truncate text-[15px] font-semibold ${view === it.v ? "text-white" : ""}`}>{it.label}</span>
                {it.badge !== null && (
                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-bold ${view === it.v ? "bg-indigo-500/30 text-indigo-300" : "bg-white/5 text-white/55"}`}>{it.badge}</span>
                )}
              </button>
            ))}
          </nav>

          <button type="button" onClick={() => toggleGroup("automations")} aria-expanded={groups.automations} className="dz-group-head">
            <svg className="dz-group-ico" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.7}><path strokeLinecap="round" strokeLinejoin="round" d="M8 10h8M8 14h5m-9 6l2.5-3H19a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v14z" /></svg>
            <span className="dz-group-label">Automations</span>
            <span className="dz-group-count">{agents.length}</span>
            <svg className="dz-chev" style={{ transform: groups.automations ? "rotate(180deg)" : "none" }} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
          </button>
          <nav className={`dz-group-body mb-4 flex flex-col gap-1 ${groups.automations ? "" : "hidden"}`}>
            {NAV_ITEMS.map((item) => {
              const active = view === "channels" && activeChannel === item.value;
              const mine   = agents.filter(a => a.channel === item.value);
              const status = channelStatus(mine);
              return (
                <button
                  key={item.value}
                  type="button"
                  onClick={() => goToChannel(item.value)}
                  title={item.label}
                  aria-current={active ? "page" : undefined}
                  className={`group flex w-full items-center gap-3 rounded-xl border px-3 py-2 text-left transition-all duration-200 ${
                    active
                      ? "border-indigo-400/40 bg-gradient-to-r from-indigo-600/35 to-fuchsia-600/15 text-white shadow-lg shadow-indigo-900/30"
                      : "border-white/5 bg-white/[0.03] text-white/70 hover:border-white/15 hover:bg-white/[0.07] hover:text-white"
                  }`}
                >
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center transition-transform group-hover:scale-110">
                    <ChannelIcon channel={item.value} className="h-7 w-7 drop-shadow-md" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-bold leading-snug text-white">{item.label}</span>
                    <span className="mt-0.5 flex items-center gap-1.5 text-xs font-medium">
                      <span className={`h-2 w-2 shrink-0 rounded-full ${status.dot}`} />
                      <span className={status.text}>{status.label}</span>
                      {mine.length > 0 && <span className="text-white/40">· {mine.length}</span>}
                    </span>
                  </span>
                </button>
              );
            })}
          </nav>

          <button type="button" onClick={() => toggleGroup("suite")} aria-expanded={groups.suite} className="dz-group-head">
            <svg className="dz-group-ico" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.7}><path strokeLinecap="round" strokeLinejoin="round" d="M12 3l2.4 4.9 5.4.8-3.9 3.8.9 5.4L12 15.3 7.2 17.9l.9-5.4L4.2 8.7l5.4-.8L12 3z" /></svg>
            <span className="dz-group-label">More from BizDARA</span>
            <svg className="dz-chev" style={{ transform: groups.suite ? "rotate(180deg)" : "none" }} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
          </button>
          <nav className={`dz-group-body dz-suite flex flex-col ${groups.suite ? "" : "hidden"}`}>
            {SUITE_PROMOS.map(({ id, name, url, Icon }) => (
              <a key={id} href={url} target="_blank" rel="noopener noreferrer" title={name} className="dz-suite-link">
                <Icon size={20} />
                <span className="min-w-0 flex-1 truncate text-[15px]">{id === "voice" ? "Voice AI" : "AI CRM"}</span>
                <svg className="dz-ext" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M7 17L17 7M9 7h8v8" /></svg>
              </a>
            ))}
          </nav>
        </div>

        {/* Account: pinned so it is always visible, only Automations and Workspace scroll */}
        <div className="dz-pinned shrink-0 border-t border-white/10 pb-1">
          <button type="button" onClick={() => toggleGroup("account")} aria-expanded={groups.account} className="dz-group-head">
            <svg className="dz-group-ico" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.7}><path strokeLinecap="round" strokeLinejoin="round" d="M5.121 17.804A9 9 0 1118.88 17.8M15 11a3 3 0 11-6 0 3 3 0 016 0z" /></svg>
            <span className="dz-group-label">Account</span>
            <svg className="dz-chev" style={{ transform: groups.account ? "rotate(180deg)" : "none" }} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
          </button>
          <nav className={`dz-group-body flex flex-col ${groups.account ? "" : "hidden"}`}>
            {([
              { v: "crm-connection" as const, label: "CRM connection", path: "M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1", badge: null },
              { v: "billing" as const, label: "Billing & usage", path: "M3 10h18M5 6h14a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2zm3 8h3", badge: balance },
              { v: "help" as const, label: "Help & policies", path: "M8.228 9c.549-1.165 2.03-2 3.772-2 2.21 0 4 1.343 4 3 0 1.4-1.278 2.575-3.006 2.907-.542.104-.994.54-.994 1.093m0 3h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z", badge: null },
            ]).map((it) => (
              <button
                key={it.v}
                type="button"
                title={it.label}
                onClick={() => { setView(it.v); setSelectedAgentId(null); setShowForm(false); setSidebarOpen(false); }}
                aria-current={view === it.v ? "page" : undefined}
                className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left transition-all duration-200 ${
                  view === it.v
                    ? "bg-gradient-to-r from-indigo-600/30 to-fuchsia-600/10 text-white ring-1 ring-indigo-500/30"
                    : "text-white/55 hover:bg-white/5 hover:text-white/85"
                }`}
              >
                <svg className="h-5 w-5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d={it.path} />
                </svg>
                <span className={`min-w-0 flex-1 truncate text-[15px] font-semibold ${view === it.v ? "text-white" : ""}`}>{it.label}</span>
                {it.badge !== null && (
                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-bold ${it.badge <= 0 ? "bg-red-500/20 text-red-300" : view === it.v ? "bg-indigo-500/30 text-indigo-300" : "bg-white/5 text-white/55"}`}>
                    {it.badge === Infinity ? "∞" : it.badge <= 0 ? "0" : formatCompact(it.badge)}
                  </span>
                )}
              </button>
            ))}
          </nav>
        </div>

        {/* User info at bottom */}
        <div className="border-t border-white/5 p-3">
          <div className="flex items-center gap-3 rounded-xl px-3 py-2">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-sm font-bold text-white">
              {user?.email?.charAt(0).toUpperCase() ?? "U"}
            </span>
            <span className="min-w-0 flex-1 truncate text-sm text-white/70">{user?.email}</span>
            <button
              onClick={handleLogout}
              title="Log out"
              className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-white/55 transition hover:bg-white/10 hover:text-white/70"
            >
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
              </svg>
            </button>
          </div>
        </div>
      </aside>

      {/* ── Right: top bar + content ───────────────── */}
      <div className="dz-main flex min-h-screen min-w-0 flex-1 flex-col md:pl-72">

        {/* Top bar */}
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white/80 px-4 py-3 backdrop-blur-xl sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 text-slate-500 transition hover:bg-slate-50 md:hidden"
            >
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>
            <span className="flex h-8 w-8 shrink-0 items-center justify-center">
              {view === "conversations" ? (
                <svg className="h-7 w-7 text-indigo-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M8 10h8M8 14h5m-9 6l2.5-3H19a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v14z" />
                </svg>
              ) : view === "leads" ? (
                <svg className="h-7 w-7 text-indigo-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M17 20h5v-1a4 4 0 00-3-3.87M9 20H4v-1a4 4 0 013-3.87m5-5.13a4 4 0 100-8 4 4 0 000 8zm6 3a4 4 0 10-8 0h8z" />
                </svg>
              ) : view === "overview" || view === "billing" || view === "help" ? (
                <svg className="h-7 w-7 text-indigo-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d={view === "help" ? "M8.228 9c.549-1.165 2.03-2 3.772-2 2.21 0 4 1.343 4 3 0 1.4-1.278 2.575-3.006 2.907-.542.104-.994.54-.994 1.093m0 3h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" : view === "overview" ? "M4 19V9m6 10V5m6 14v-7m4 7H2" : "M3 10h18M5 6h14a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2zm3 8h3"} />
                </svg>
              ) : (
                <ChannelIcon channel={activeChannel} className="h-7 w-7 drop-shadow-md" />
              )}
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-bold text-slate-900">
                {view === "conversations" ? "Conversations" : view === "leads" ? "Leads" : view === "overview" ? "Overview" : view === "billing" ? "Billing & usage" : view === "crm-connection" ? "CRM connection" : view === "help" ? "Help & policies" : (NAV_ITEMS.find((n) => n.value === activeChannel)?.label ?? activeChannelMeta.label)}
              </p>
              <p className="truncate text-[10px] text-slate-400">
                {view === "conversations"
                  ? "Every customer chat, with your assistant's replies"
                  : view === "leads"
                  ? "All captured contacts across channels"
                  : view === "overview"
                    ? "How your agents are performing"
                    : view === "help"
                      ? "Help centre, terms, privacy and support"
                    : view === "billing"
                      ? "Token credits, top-ups and usage per agent"
                      : "Automation workspace"}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {balance !== null && (
              <button
                type="button"
                onClick={() => { setView("billing"); setSelectedAgentId(null); setShowForm(false); }}
                title="Token credit balance — click to manage billing"
                className={`hidden items-center gap-2 rounded-xl border px-3 py-1.5 transition sm:flex ${
                  balance <= 0 ? "border-red-200 bg-red-50 hover:bg-red-100" : "border-indigo-200 bg-indigo-50 hover:bg-indigo-100"
                }`}
              >
                <svg className={`h-3.5 w-3.5 ${balance <= 0 ? "text-red-500" : "text-indigo-500"}`} viewBox="0 0 20 20" fill="currentColor">
                  <path d="M10 2a8 8 0 100 16 8 8 0 000-16zm.75 4a.75.75 0 00-1.5 0v3.25H6a.75.75 0 000 1.5h3.25V14a.75.75 0 001.5 0v-3.25H14a.75.75 0 000-1.5h-3.25V6z" />
                </svg>
                <span className={`text-xs font-semibold ${balance <= 0 ? "text-red-600" : "text-indigo-600"}`}>
                  {balance === Infinity ? "Unlimited tokens" : balance <= 0 ? "Out of tokens" : `${formatCompact(balance)} tokens left`}
                </span>
              </button>
            )}
            {view === "channels" && !showForm && !activeChannelHasAgent && (
              <button
                onClick={() => setShowForm(true)}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 to-fuchsia-600 px-4 py-2 text-sm font-semibold text-white shadow-lg shadow-indigo-500/25 transition hover:-translate-y-px hover:shadow-indigo-500/40"
              >
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
                </svg>
                Create Agent
              </button>
            )}
          </div>
        </header>

        {/* Scrollable content */}
        <main className="relative z-10 flex flex-1 flex-col gap-5 p-6">
          {view === "overview" ? (
            <>
              <SetupAttention agents={agents} onContinue={openAgentStep} />
              <OverviewView token={token} email={user?.email} refreshKey={refreshKey} onOpenBilling={() => setView("billing")} />
              <SuiteDashboardCard />
            </>
          ) : view === "billing" ? (
            <BillingView token={token} email={user?.email} onBalanceChange={() => token && refreshUsage(token)} />
          ) : view === "help" ? (
            <HelpView />
          ) : view === "crm-connection" ? (
            <CrmConnectionView token={token} role={user?.role} />
          ) : view === "conversations" ? (
            <ConversationsView token={token} />
          ) : view === "leads" ? (
            <LeadsPage token={token} refreshKey={leadsKey} onRefresh={() => token && refreshLeads(token)} />
          ) : (
          <>
          {/* Hero banner */}
          <div className={`relative overflow-hidden rounded-3xl border ${activeChannelMeta.border} bg-white p-6 shadow-sm`}>
            <div aria-hidden className={`absolute -right-10 -top-10 h-40 w-40 rounded-full bg-gradient-to-br ${activeChannelMeta.gradient} opacity-20 blur-3xl`} />
            <div className="relative flex items-center justify-between">
              <div>
                <div className="mb-3 flex items-center gap-3">
                  <span className="flex h-11 w-11 items-center justify-center">
                    <ChannelIcon channel={activeChannel} className="h-10 w-10 drop-shadow-xl" />
                  </span>
                  <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                    AI agents for growing businesses
                  </span>
                </div>
                <h1 className="text-2xl font-black text-slate-900">{NAV_ITEMS.find((n) => n.value === activeChannel)?.label ?? activeChannelMeta.label}</h1>
                <p className="mt-1.5 max-w-md text-sm text-slate-500">
                  {activeChannelHasAgent
                    ? "One agent per channel — manage your existing agent below."
                    : "Turn every conversation into a lead with a focused assistant built for this channel."}
                </p>
              </div>
            </div>
          </div>

          {/* Create agent form */}
          {showForm && token && (
            <CreateAgentForm token={token} channel={activeChannel} onCreated={handleCreated} onCancel={() => setShowForm(false)} />
          )}

          {/* Agents or empty state */}
          {agents.length === 0 ? (
            <div className="flex flex-col items-center gap-5 rounded-3xl border border-dashed border-slate-300 bg-white p-16 text-center">
              <div className="relative">
                <div className="absolute -inset-4 rounded-full bg-indigo-200/40 blur-2xl" />
                <span className="relative flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-3xl shadow-lg shadow-indigo-500/25">
                  🤖
                </span>
              </div>
              <div>
                <p className="font-bold text-slate-900">Launch your first automation</p>
                <p className="mt-1 max-w-sm text-sm text-slate-500">
                  Turn conversations into qualified leads with an AI assistant for your {activeChannelMeta.label} channel.
                </p>
              </div>
              {!showForm && (
                <button
                  onClick={() => setShowForm(true)}
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 to-fuchsia-600 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-500/25 transition hover:-translate-y-px"
                >
                  + Create your first agent
                </button>
              )}
            </div>
          ) : (
            <div className="flex flex-col gap-5">
              {CHANNELS.filter(c => c.value === activeChannel).map(channel => {
                const channelAgents = agents.filter(a => a.channel === channel.value);
                return (
                  <section key={channel.value} className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
                    <div className="mb-4 flex items-center justify-between border-b border-slate-100 pb-4">
                      <div>
                        <h2 className="font-bold text-slate-900">{channel.label} automation</h2>
                        <p className="text-xs text-slate-400">Configure the agent dedicated to {channel.label}.</p>
                      </div>
                      <span className={`rounded-full border ${channel.border} bg-slate-50 px-3 py-1 text-xs font-semibold text-slate-600`}>
                        {channelAgents.length} {channelAgents.length === 1 ? "agent" : "agents"}
                      </span>
                    </div>
                    {channelAgents.length === 0 ? (
                      <p className="rounded-2xl border border-dashed border-slate-200 px-4 py-6 text-center text-sm text-slate-400">
                        No {channel.label} automation yet. Create one above.
                      </p>
                    ) : (
                      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                        {channelAgents.map(agent => (
                          <AgentCard
                            key={agent.id}
                            agent={agent}
                            tokens={formatTokens(usage?.agents.find(a => a.agent_id === agent.id)?.tokens_this_month ?? 0)}
                            isSelected={selectedAgentId === agent.id}
                            onToggle={() => toggleAgent(agent)}
                            onOpenStep={(step) => openAgentStep(agent, step)}
                            onCopyEmbed={() => copyEmbed(agent)}
                            canCopyEmbed={Boolean(tenant?.widget_key)}
                            copied={copiedAgentId === agent.id}
                            onTogglePause={() => togglePause(agent)}
                            onEditAwayMessage={() => { setPauseError(null); setPauseDialog({ agent, mode: "edit" }); }}
                            pauseBusy={pauseBusyId === agent.id}
                          />
                        ))}
                      </div>
                    )}
                  </section>
                );
              })}
            </div>
          )}

          {/* Agent workspace */}
          {selectedAgent && token && (
            <div id="agent-workspace" className="scroll-mt-24">
            <AgentWorkspace
              key={`${selectedAgent.id}:${openStep ?? ""}`}
              editing={selectedAgent.setup_completed}
              token={token}
              agent={selectedAgent}
              widgetKey={tenant?.widget_key ?? null}
              initialStep={openStep ?? (selectedAgent.id === oauthReturnAgentId ? (selectedAgent.channel === "messenger" ? "messenger" : "instagram") : undefined)}
              onAgentUpdated={updated => setAgents(prev => prev.map(a => a.id === updated.id ? updated : a))}
              onFinish={() => handleFinish(selectedAgent)}
            />
            </div>
          )}
          </>
          )}
        </main>
      </div>

      {pauseDialog && (
        <PauseDialog
          key={pauseDialog.agent.id + pauseDialog.mode}
          agent={pauseDialog.agent}
          mode={pauseDialog.mode}
          busy={pauseBusyId === pauseDialog.agent.id}
          error={pauseError}
          onCancel={() => setPauseDialog(null)}
          onConfirm={(message) =>
            savePause(pauseDialog.agent, pauseDialog.mode === "pause" ? { paused: true, paused_message: message } : { paused_message: message })
          }
        />
      )}
    </div>
  );
}

const LEAD_SCORE_STYLES: Record<string, string> = {
  Hot: "border-red-200 bg-red-50 text-red-600",
  Warm: "border-amber-200 bg-amber-50 text-amber-600",
  Cold: "border-sky-200 bg-sky-50 text-sky-600",
};

const LEAD_SCORE_DOTS: Record<string, string> = {
  Hot: "🔴",
  Warm: "🟡",
  Cold: "🔵",
};

function LeadScoreBadge({ score, reason }: { score: string; reason: string | null }) {
  return (
    <span
      title={reason ?? undefined}
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider ${LEAD_SCORE_STYLES[score] ?? "border-slate-200 bg-slate-50 text-slate-500"}`}
    >
      <span>{LEAD_SCORE_DOTS[score] ?? "⚪"}</span>
      {score}
    </span>
  );
}

/* ─── Leads Page ────────────────────────────────────────────────── */

const LEAD_SCORE_FILTERS = ["All", "Hot", "Warm", "Cold"] as const;
const LEAD_CHANNEL_FILTERS = ["All", "website", "whatsapp", "messenger", "instagram"] as const;

const LEAD_STAGES = ["New", "Contacted", "Qualified", "Won", "Lost"] as const;

const LEADS_PER_PAGE = 20;

function LeadsPage({ token, refreshKey, onRefresh }: { token: string | null; refreshKey: number; onRefresh: () => void }) {
  const [scoreFilter, setScoreFilter] = useState<(typeof LEAD_SCORE_FILTERS)[number]>("All");
  const [channelFilter, setChannelFilter] = useState<(typeof LEAD_CHANNEL_FILTERS)[number]>("All");
  const [page, setPage] = useState(1);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [data, setData] = useState<LeadPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const leads = data?.items ?? [];
  const total = data?.total ?? 0;
  const counts = data?.counts ?? { Hot: 0, Warm: 0, Cold: 0, All: 0 };
  const pages = Math.max(1, Math.ceil(total / LEADS_PER_PAGE));

  useEffect(() => {
    if (!token) return;
    let stale = false;
    setLoading(true);
    listLeadsPage(token, { limit: LEADS_PER_PAGE, offset: (page - 1) * LEADS_PER_PAGE, score: scoreFilter, channel: channelFilter })
      .then((d) => {
        if (stale) return;
        // a page past the end (e.g. after deleting the last lead on it) steps back
        if (d.items.length === 0 && d.total > 0 && page > 1) { setPage(Math.max(1, Math.ceil(d.total / LEADS_PER_PAGE))); return; }
        setData(d);
        setError(null);
      })
      .catch((e) => { if (!stale) setError(e instanceof Error ? e.message : "Could not load leads."); })
      .finally(() => { if (!stale) setLoading(false); });
    return () => { stale = true; };
  }, [token, page, scoreFilter, channelFilter, refreshKey]);

  function changeScore(v: (typeof LEAD_SCORE_FILTERS)[number]) { setScoreFilter(v); setPage(1); }
  function changeChannel(v: (typeof LEAD_CHANNEL_FILTERS)[number]) { setChannelFilter(v); setPage(1); }
  function goTo(n: number) { setPage(Math.min(Math.max(1, n), pages)); setEditingId(null); window.scrollTo({ top: 0, behavior: "smooth" }); }

  // window of page numbers around the current one
  const pageNumbers: (number | "…")[] = [];
  for (let n = 1; n <= pages; n++) {
    if (n === 1 || n === pages || Math.abs(n - page) <= 1) pageNumbers.push(n);
    else if (pageNumbers[pageNumbers.length - 1] !== "…") pageNumbers.push("…");
  }
  const from = total === 0 ? 0 : (page - 1) * LEADS_PER_PAGE + 1;
  const to = Math.min(page * LEADS_PER_PAGE, total);

  return (
    <div className="flex flex-col gap-5">
      {/* Summary tiles */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {(["Hot", "Warm", "Cold"] as const).map((score) => (
          <button
            key={score}
            onClick={() => changeScore(scoreFilter === score ? "All" : score)}
            className={`flex flex-col gap-1 rounded-2xl border p-4 text-left shadow-sm transition-all hover:-translate-y-0.5 ${
              scoreFilter === score ? LEAD_SCORE_STYLES[score] : "border-slate-200 bg-white hover:border-slate-300"
            }`}
          >
            <span className="text-xl font-black text-slate-900">{counts[score]}</span>
            <span className="text-xs font-semibold text-slate-500">{LEAD_SCORE_DOTS[score]} {score}</span>
          </button>
        ))}
        <div className="flex flex-col gap-1 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <span className="text-xl font-black text-slate-900">{counts.All}</span>
          <span className="text-xs font-semibold text-slate-500">Total leads</span>
        </div>
      </div>

      {/* Leads table */}
      <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="font-bold text-slate-900">All Leads</h2>
            <p className="text-xs text-slate-400">Contacts captured across every connected channel.</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Select value={channelFilter} onChange={(e) => changeChannel(e.target.value as typeof channelFilter)} className="w-auto py-1.5 text-xs">
              {LEAD_CHANNEL_FILTERS.map((c) => (
                <option key={c} value={c}>{c === "All" ? "All channels" : c.charAt(0).toUpperCase() + c.slice(1)}</option>
              ))}
            </Select>
            <Select value={scoreFilter} onChange={(e) => changeScore(e.target.value as typeof scoreFilter)} className="w-auto py-1.5 text-xs">
              {LEAD_SCORE_FILTERS.map((s) => (
                <option key={s} value={s}>{s === "All" ? "All scores" : s}</option>
              ))}
            </Select>
            <button
              onClick={onRefresh}
              disabled={loading}
              className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-500 transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-800 disabled:opacity-50"
            >
              {loading ? <Spinner className="h-3 w-3" /> : (
                <svg className="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
              )}
              Refresh
            </button>
          </div>
        </div>
        {error ? (
          <div className="px-5 py-10 text-center text-sm text-red-600">{error}</div>
        ) : !data && loading ? (
          <div className="flex items-center justify-center gap-2 px-5 py-16 text-sm text-slate-400"><Spinner className="h-4 w-4" />Loading leads…</div>
        ) : leads.length === 0 ? (
          <div className="flex flex-col items-center gap-3 px-5 py-16 text-center">
            <span className="text-3xl">📭</span>
            <p className="text-sm text-slate-400">
              {counts.All === 0 ? "No leads yet. Conversations will appear here automatically." : "No leads match this filter."}
            </p>
          </div>
        ) : (
          <div className={`divide-y divide-slate-100 transition-opacity ${loading ? "opacity-60" : ""}`}>
            {leads.map((lead) =>
              editingId === lead.id ? (
                <LeadEditRow
                  key={lead.id}
                  token={token}
                  lead={lead}
                  onCancel={() => setEditingId(null)}
                  onSaved={() => { setEditingId(null); onRefresh(); }}
                />
              ) : (
                <div key={lead.id} className="px-5 py-4 transition hover:bg-slate-50">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-sm font-semibold text-white">
                      {(lead.name || lead.phone || "?").charAt(0).toUpperCase()}
                    </span>
                    <div className="min-w-0">
                      <p className="font-medium text-slate-900">{lead.name || lead.phone || "Anonymous visitor"}</p>
                      <p className="mt-0.5 truncate text-xs text-slate-400">
                        {[lead.email, lead.phone].filter(Boolean).join(" · ") || "No contact details"}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <ChannelBadge channel={lead.channel} label={lead.channel.charAt(0).toUpperCase() + lead.channel.slice(1)} />
                    {lead.lead_score && <LeadScoreBadge score={lead.lead_score} reason={lead.lead_score_reason} />}
                    <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-indigo-600">
                      {lead.stage}
                    </span>
                    <span className="text-[10px] text-slate-400">
                      {new Date(lead.created_at).toLocaleString()}
                    </span>
                    <button
                      type="button"
                      onClick={() => setEditingId(lead.id)}
                      className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[10px] font-semibold text-slate-500 transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-800"
                    >
                      Edit
                    </button>
                    <LeadDeleteButton token={token} lead={lead} onDeleted={onRefresh} />
                  </div>
                </div>
                <LeadSummary token={token} lead={lead} onUpdated={onRefresh} />
                </div>
              )
            )}
          </div>
        )}

        {/* Pager */}
        {total > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-4">
            <p className="text-xs text-slate-500">Showing <b className="text-slate-800">{from}–{to}</b> of <b className="text-slate-800">{total}</b> leads</p>
            {pages > 1 && (
              <nav className="flex items-center gap-1" aria-label="Leads pages">
                <button type="button" onClick={() => goTo(page - 1)} disabled={page === 1 || loading} className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 disabled:opacity-40">‹ Previous</button>
                {pageNumbers.map((n, i) => n === "…" ? (
                  <span key={`gap-${i}`} className="px-1.5 text-xs text-slate-400">…</span>
                ) : (
                  <button
                    key={n}
                    type="button"
                    onClick={() => goTo(n)}
                    aria-current={n === page ? "page" : undefined}
                    disabled={loading}
                    className={`min-w-[2rem] rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${n === page ? "bg-indigo-600 text-white" : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"}`}
                  >
                    {n}
                  </button>
                ))}
                <button type="button" onClick={() => goTo(page + 1)} disabled={page === pages || loading} className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 disabled:opacity-40">Next ›</button>
              </nav>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/** Two-step delete: the first click asks, the second erases the lead and its chat messages. */
function LeadDeleteButton({ token, lead, onDeleted }: { token: string | null; lead: Lead; onDeleted: () => void }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      await deleteLead(token, lead.id);
      onDeleted();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete the lead.");
      setBusy(false);
    }
  }

  if (!confirming) {
    return (
      <button
        type="button"
        onClick={() => setConfirming(true)}
        className="rounded-lg border border-red-200 bg-white px-2.5 py-1 text-[10px] font-semibold text-red-600 transition hover:bg-red-50"
      >
        Delete
      </button>
    );
  }
  return (
    <span className="flex flex-wrap items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-2.5 py-1">
      <span className="text-[11px] font-medium text-red-700">Delete this lead and its chat? This cannot be undone.</span>
      <button type="button" onClick={run} disabled={busy} className="flex items-center gap-1 rounded-md bg-red-600 px-2 py-0.5 text-[11px] font-bold text-white transition hover:bg-red-700 disabled:opacity-60">
        {busy && <Spinner className="h-3 w-3" />}
        {busy ? "Deleting..." : "Yes, delete"}
      </button>
      <button type="button" onClick={() => setConfirming(false)} disabled={busy} className="text-[11px] font-semibold text-slate-500 hover:text-slate-800">Cancel</button>
      {error && <span className="basis-full text-[11px] text-red-600">{error}</span>}
    </span>
  );
}

function LeadSummary({ token, lead, onUpdated }: { token: string | null; lead: Lead; onUpdated: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run() {
    if (!token) return;
    setBusy(true);
    setError(null);
    try {
      await generateLeadSummary(token, lead.id);
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not write the summary.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-3 rounded-xl border border-indigo-100 bg-indigo-50/60 px-4 py-3">
      <div className="flex items-center justify-between gap-3">
        <p className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-indigo-600">
          <svg className="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor"><path d="M10 2l1.8 4.7L16.5 8.5l-4.7 1.8L10 15l-1.8-4.7L3.5 8.5l4.7-1.8L10 2zM15.5 13l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2z" /></svg>
          Conversation summary
        </p>
        <button
          type="button"
          onClick={run}
          disabled={busy}
          className="flex items-center gap-1.5 text-[11px] font-semibold text-indigo-600 transition hover:text-indigo-800 disabled:opacity-50"
        >
          {busy && <Spinner className="h-3 w-3" />}
          {busy ? "Writing..." : lead.conversation_summary ? "Refresh" : "Generate summary"}
        </button>
      </div>
      {lead.conversation_summary ? (
        <p className="mt-1.5 whitespace-pre-wrap text-sm leading-6 text-slate-700">{lead.conversation_summary}</p>
      ) : (
        <p className="mt-1.5 text-xs text-slate-400">No summary yet. It is written automatically once the visitor shares contact details.</p>
      )}
      {error && <p className="mt-1.5 text-xs text-red-600">{error}</p>}
    </div>
  );
}

function LeadEditRow({ token, lead, onCancel, onSaved }: {
  token: string | null; lead: Lead; onCancel: () => void; onSaved: () => void;
}) {
  const [name, setName] = useState(lead.name || "");
  const [email, setEmail] = useState(lead.email || "");
  const [phone, setPhone] = useState(lead.phone || "");
  const [stage, setStage] = useState(lead.stage);
  const [score, setScore] = useState<string>(lead.lead_score ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSave() {
    if (!token) return;
    setSaving(true);
    setError(null);
    try {
      await updateLead(token, lead.id, {
        name: name.trim() || undefined,
        email: email.trim() || undefined,
        phone: phone.trim() || undefined,
        stage,
        ...(score && score !== lead.lead_score ? { lead_score: score as "Hot" | "Warm" | "Cold" } : {}),
      });
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save lead");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col gap-3 bg-indigo-50/40 px-5 py-4">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-5">
        <div>
          <Label>Name</Label>
          <Input type="text" value={name} onChange={(e) => setName(e.target.value)} />
        </div>
        <div>
          <Label>Email</Label>
          <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div>
          <Label>Phone</Label>
          <Input type="text" value={phone} onChange={(e) => setPhone(e.target.value)} />
        </div>
        <div>
          <Label>Stage</Label>
          <Select value={stage} onChange={(e) => setStage(e.target.value)}>
            {LEAD_STAGES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </Select>
        </div>
        <div>
          <Label>Category</Label>
          <Select value={score} onChange={(e) => setScore(e.target.value)}>
            {!lead.lead_score && <option value="">Not scored yet</option>}
            <option value="Hot">🔴 Hot</option>
            <option value="Warm">🟡 Warm</option>
            <option value="Cold">🔵 Cold</option>
          </Select>
        </div>
      </div>
      <FieldError>{error}</FieldError>
      <div className="flex items-center gap-2">
        <Button type="button" loading={saving} onClick={handleSave}>{saving ? "Saving..." : "Save"}</Button>
        <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
      </div>
    </div>
  );
}

/* ─── Create Agent Form ─────────────────────────────────────────── */

function CreateAgentForm({ token, channel, onCreated, onCancel }: {
  token: string; channel: AgentChannel; onCreated: (a: Agent) => void; onCancel: () => void;
}) {
  const [name, setName]         = useState("");
  const [tone, setTone]         = useState(TONES[0]);
  const [rules, setRules]       = useState("");
  const [error, setError]       = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const ch = CHANNELS.find(c => c.value === channel)!;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault(); setError(null); setSubmitting(true);
    try { onCreated(await createAgent(token, { name, channel, tone, rules })); }
    catch (err) { setError(err instanceof Error ? err.message : "Failed to create agent"); }
    finally { setSubmitting(false); }
  }

  return (
    <Card className="overflow-hidden p-6">
      <div className="mb-6 flex items-center gap-3">
        <span className="flex h-11 w-11 items-center justify-center">
          <ChannelIcon channel={channel} className="h-10 w-10 drop-shadow-lg" />
        </span>
        <div>
          <p className="font-bold text-slate-900">New {ch.label} Agent</p>
          <p className="text-xs text-slate-400">This agent will handle {ch.label} conversations.</p>
        </div>
        <button onClick={onCancel} className="ml-auto rounded-xl border border-slate-200 bg-white p-2 text-slate-400 transition hover:bg-slate-50 hover:text-slate-600">
          <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
            <path fillRule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clipRule="evenodd" />
          </svg>
        </button>
      </div>
      <form onSubmit={handleSubmit} className="flex flex-col gap-5">
        <div>
          <Label>Agent name</Label>
          <Input type="text" required placeholder="e.g. Sales Assistant" value={name} onChange={e => setName(e.target.value)} />
          <p className="mt-1 text-xs text-slate-400">Shown to visitors as who they&apos;re chatting with.</p>
        </div>
        <div>
          <Label>Tone of voice</Label>
          <Select value={tone} onChange={e => setTone(e.target.value)}>
            {TONES.map(t => <option key={t} value={t}>{t}</option>)}
          </Select>
          <p className="mt-1 text-xs text-slate-400">How the agent should sound when it replies.</p>
        </div>
        <div>
          <Label>System prompt <span className="normal-case text-slate-400">(optional)</span></Label>
          <Textarea
            rows={5}
            placeholder={"e.g. You're a warm, patient travel consultant for a holiday packages company. Always confirm the traveler's destination and dates before quoting prices. Never discuss competitors. If unsure, offer to connect them with a human agent."}
            value={rules}
            onChange={e => setRules(e.target.value)}
          />
          <p className="mt-1 text-xs text-slate-400">
            Describe exactly how this agent should think and behave — its personality, what it should always or never do. This is injected into every reply the agent generates, on every connected channel. You can change this anytime from the agent&apos;s Settings step.
          </p>
          <SystemPromptExamples onPick={(text) => setRules(text)} />
        </div>
        <FieldError>{error}</FieldError>
        <div className="flex gap-3 pt-1">
          <Button type="submit" loading={submitting}>{submitting ? "Creating…" : "Create agent"}</Button>
          <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
        </div>
      </form>
    </Card>
  );
}
