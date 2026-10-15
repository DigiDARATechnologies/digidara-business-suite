"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { Agent, AgentChannel, TONES, createAgent, listAgents, updateAgent } from "../../lib/agents";
import { buildEmbedSnippet } from "../../lib/embed";
import { clearSession, CurrentUser, fetchCurrentUser, fetchTenant, readSessionCookie, TenantInfo } from "../../lib/auth";
import { generateLeadSummary, Lead, listLeads, updateLead } from "../../lib/leads";
import { fetchUsageSummary, formatTokens, UsageSummary } from "../../lib/usage";
import { Button, Card, ChannelBadge, ChannelIcon, FieldError, Input, Label, Select, Spinner, SystemPromptExamples, Textarea } from "../../components/ui";
import { fetchBilling, formatCompact } from "../../lib/billing";
import { ThemeToggle } from "../../components/ThemeToggle";
import AgentWorkspace, { StepId } from "./AgentWorkspace";
import AgentCard from "../../components/AgentCard";
import SetupAttention from "../../components/SetupAttention";
import PauseDialog from "../../components/PauseDialog";
import BillingView from "./BillingView";
import OverviewView from "./OverviewView";
import ConversationsView from "./ConversationsView";
import CrmConnectionView from "./CrmConnectionView";

/* ─── Constants ─────────────────────────────────────────────────── */

const CHANNELS: { value: AgentChannel; label: string; gradient: string; border: string }[] = [
  { value: "website",   label: "Website",   gradient: "from-indigo-500 to-violet-600",  border: "border-indigo-500/40" },
  { value: "whatsapp",  label: "WhatsApp",  gradient: "from-emerald-500 to-teal-600",   border: "border-emerald-500/40" },
  { value: "messenger", label: "Messenger", gradient: "from-blue-500 to-cyan-600",      border: "border-blue-500/40" },
  { value: "instagram", label: "Instagram", gradient: "from-pink-500 to-rose-600",      border: "border-pink-500/40" },
];

const NAV_ITEMS: { value: AgentChannel; label: string; detail: string }[] = [
  { value: "website",   label: "Website AI Chatbot",   detail: "Build your website assistant" },
  { value: "whatsapp",  label: "WhatsApp Automation",  detail: "Automate WhatsApp replies" },
  { value: "instagram", label: "Instagram Automation", detail: "Manage Instagram messages" },
  { value: "messenger", label: "Facebook Messenger",   detail: "Automate Messenger chats" },
];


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
  const [leads, setLeads]               = useState<Lead[]>([]);
  const [loadingLeads, setLoadingLeads] = useState(false);
  const [activeChannel, setActiveChannel] = useState<AgentChannel>("website");
  const [view, setView] = useState<"overview" | "channels" | "conversations" | "leads" | "billing" | "crm-connection">("overview");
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

  function refreshUsage(t: string) {
    fetchUsageSummary(t).then(setUsage).catch(() => {});
    fetchBilling(t).then((b) => setBalance(b.unlimited ? Infinity : b.balance_tokens)).catch(() => {});
    setRefreshKey((k) => k + 1);
  }

  function refreshLeads(t: string) {
    setLoadingLeads(true);
    listLeads(t, 100).then(setLeads).catch(() => {}).finally(() => setLoadingLeads(false));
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
    Promise.all([fetchCurrentUser(sessionToken), listAgents(sessionToken), fetchTenant(sessionToken), listLeads(sessionToken, 100)])
      .then(([currentUser, agentList, tenantData, leadList]) => {
        if (!currentUser) { router.push(loginUrl); return; }
        setUser(currentUser);
        setAgents(agentList);
        setLeads(leadList);
        if (tenantData) setTenant(tenantData);
        refreshUsage(sessionToken);
        // Back from Instagram login: reopen that agent's Connect step so it can finish the connection.
        const params = new URLSearchParams(window.location.search);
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
    <div className="flex min-h-screen bg-slate-50">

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
        className={`fixed inset-y-0 left-0 z-30 flex w-64 flex-col border-r border-white/5 bg-[#09091f] transition-transform duration-200 md:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >

        {/* Brand */}
        <div className="border-b border-white/5 p-4">
          <div className="flex items-center gap-3 rounded-2xl bg-white/5 px-3 py-3">
            <img src="/dilogo.png" alt="Digidara" className="h-10 w-10 shrink-0 rounded-full object-contain drop-shadow-md" />
            <div>
              <p className="text-sm font-bold tracking-wide text-white">DIGIDARA</p>
              <p className="text-xs text-indigo-300/70">Automation Studio</p>
            </div>
          </div>
        </div>

        {/* Nav */}
        <div className="sidebar-scroll flex-1 overflow-y-auto p-3">
          <nav className="mb-4 flex flex-col gap-1">
            <button
              type="button"
              onClick={() => { setView("overview"); setSelectedAgentId(null); setShowForm(false); setSidebarOpen(false); }}
              className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-all duration-200 ${
                view === "overview"
                  ? "bg-gradient-to-r from-indigo-600/30 to-fuchsia-600/10 text-white ring-1 ring-indigo-500/30"
                  : "text-white/50 hover:bg-white/5 hover:text-white/80"
              }`}
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center transition-transform group-hover:scale-110">
                <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M4 19V9m6 10V5m6 14v-7m4 7H2" />
                </svg>
              </span>
              <span className="min-w-0 flex-1">
                <span className={`block truncate text-xs font-semibold ${view === "overview" ? "text-white" : ""}`}>Overview</span>
                <span className="block truncate text-[10px] text-white/55">Performance at a glance</span>
              </span>
            </button>
          </nav>

          <p className="mb-2 px-3 pt-2 text-[10px] font-bold uppercase tracking-widest text-white/50">
            CRM
          </p>
          <nav className="mb-4 flex flex-col gap-1">
            <button
              type="button"
              onClick={() => { setView("conversations"); setSelectedAgentId(null); setShowForm(false); setSidebarOpen(false); }}
              className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-all duration-200 ${
                view === "conversations"
                  ? "bg-gradient-to-r from-indigo-600/30 to-fuchsia-600/10 text-white ring-1 ring-indigo-500/30"
                  : "text-white/50 hover:bg-white/5 hover:text-white/80"
              }`}
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center transition-transform group-hover:scale-110">
                <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M8 10h8M8 14h5m-9 6l2.5-3H19a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v14z" />
                </svg>
              </span>
              <span className="min-w-0 flex-1">
                <span className={`block truncate text-xs font-semibold ${view === "conversations" ? "text-white" : ""}`}>Conversations</span>
                <span className="block truncate text-[10px] text-white/55">What customers ask &amp; the replies</span>
              </span>
            </button>
            <button
              type="button"
              onClick={() => { setView("leads"); setSelectedAgentId(null); setShowForm(false); setSidebarOpen(false); }}
              className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-all duration-200 ${
                view === "leads"
                  ? "bg-gradient-to-r from-indigo-600/30 to-fuchsia-600/10 text-white ring-1 ring-indigo-500/30"
                  : "text-white/50 hover:bg-white/5 hover:text-white/80"
              }`}
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center transition-transform group-hover:scale-110">
                <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M17 20h5v-1a4 4 0 00-3-3.87M9 20H4v-1a4 4 0 013-3.87m5-5.13a4 4 0 100-8 4 4 0 000 8zm6 3a4 4 0 10-8 0h8z" />
                </svg>
              </span>
              <span className="min-w-0 flex-1">
                <span className={`block truncate text-xs font-semibold ${view === "leads" ? "text-white" : ""}`}>Leads</span>
                <span className="block truncate text-[10px] text-white/55">All captured contacts</span>
              </span>
              <span className={`shrink-0 rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                view === "leads" ? "bg-indigo-500/30 text-indigo-300" : "bg-white/5 text-white/55"
              }`}>
                {leads.length}
              </span>
            </button>
          </nav>

          <p className="mb-2 px-3 pt-2 text-[10px] font-bold uppercase tracking-widest text-white/50">
            Automation Tools
          </p>
          <nav className="flex flex-col gap-1">

            {NAV_ITEMS.map((item) => {
              const active = view === "channels" && activeChannel === item.value;
              const count  = agents.filter(a => a.channel === item.value).length;
              return (
                <button
                  key={item.value}
                  type="button"
                  onClick={() => goToChannel(item.value)}
                  className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-all duration-200 ${
                    active
                      ? "bg-gradient-to-r from-indigo-600/30 to-fuchsia-600/10 text-white ring-1 ring-indigo-500/30"
                      : "text-white/50 hover:bg-white/5 hover:text-white/80"
                  }`}
                >
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center transition-transform group-hover:scale-110">
                    <ChannelIcon channel={item.value} className="h-7 w-7 drop-shadow-md" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className={`block truncate text-xs font-semibold ${active ? "text-white" : ""}`}>{item.label}</span>
                    <span className="block truncate text-[10px] text-white/55">{item.detail}</span>
                  </span>
                  <span className={`shrink-0 rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                    active ? "bg-indigo-500/30 text-indigo-300" : "bg-white/5 text-white/55"
                  }`}>
                    {count}
                  </span>
                </button>
              );
            })}
          </nav>

          <p className="mb-2 mt-4 px-3 pt-2 text-[10px] font-bold uppercase tracking-widest text-white/50">
            Account
          </p>
          <nav className="flex flex-col gap-1">
            <button type="button" onClick={() => { setView("crm-connection"); setSelectedAgentId(null); setShowForm(false); setSidebarOpen(false); }} className="rounded-xl px-3 py-2 text-left text-sm text-white/80 hover:bg-white/5" aria-current={view === "crm-connection" ? "page" : undefined}>CRM connection</button>
            <button
              type="button"
              onClick={() => { setView("billing"); setSelectedAgentId(null); setShowForm(false); setSidebarOpen(false); }}
              className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-all duration-200 ${
                view === "billing"
                  ? "bg-gradient-to-r from-indigo-600/30 to-fuchsia-600/10 text-white ring-1 ring-indigo-500/30"
                  : "text-white/50 hover:bg-white/5 hover:text-white/80"
              }`}
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center transition-transform group-hover:scale-110">
                <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M3 10h18M5 6h14a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2zm3 8h3" />
                </svg>
              </span>
              <span className="min-w-0 flex-1">
                <span className={`block truncate text-xs font-semibold ${view === "billing" ? "text-white" : ""}`}>Billing &amp; usage</span>
                <span className="block truncate text-[10px] text-white/55">Plan, AI tokens and channels</span>
              </span>
              {balance !== null && (
                <span className={`shrink-0 rounded-full px-1.5 py-0.5 text-[10px] font-bold ${balance <= 0 ? "bg-red-500/20 text-red-300" : view === "billing" ? "bg-indigo-500/30 text-indigo-300" : "bg-white/5 text-white/55"}`}>
                  {balance === Infinity ? "∞" : balance <= 0 ? "0" : formatCompact(balance)}
                </span>
              )}
            </button>
          </nav>
        </div>

        {/* User info at bottom */}
        <div className="border-t border-white/5 p-3">
          <div className="flex items-center gap-3 rounded-xl px-3 py-2">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-xs font-bold text-white">
              {user?.email?.charAt(0).toUpperCase() ?? "U"}
            </span>
            <span className="min-w-0 flex-1 truncate text-xs text-white/60">{user?.email}</span>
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
      <div className="flex min-h-screen min-w-0 flex-1 flex-col md:pl-64">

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
              ) : view === "overview" || view === "billing" ? (
                <svg className="h-7 w-7 text-indigo-500" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d={view === "overview" ? "M4 19V9m6 10V5m6 14v-7m4 7H2" : "M3 10h18M5 6h14a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2zm3 8h3"} />
                </svg>
              ) : (
                <ChannelIcon channel={activeChannel} className="h-7 w-7 drop-shadow-md" />
              )}
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-bold text-slate-900">
                {view === "conversations" ? "Conversations" : view === "leads" ? "Leads" : view === "overview" ? "Overview" : view === "billing" ? "Billing & usage" : view === "crm-connection" ? "CRM connection" : activeChannelMeta.label}
              </p>
              <p className="truncate text-[10px] text-slate-400">
                {view === "conversations"
                  ? "Every customer chat, with your assistant's replies"
                  : view === "leads"
                  ? "All captured contacts across channels"
                  : view === "overview"
                    ? "How your agents are performing"
                    : view === "billing"
                      ? "Token credits, top-ups and usage per agent"
                      : "Automation workspace"}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <ThemeToggle />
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
            </>
          ) : view === "billing" ? (
            <BillingView token={token} email={user?.email} onBalanceChange={() => token && refreshUsage(token)} />
          ) : view === "crm-connection" ? (
            <CrmConnectionView token={token} role={user?.role} />
          ) : view === "conversations" ? (
            <ConversationsView token={token} />
          ) : view === "leads" ? (
            <LeadsPage token={token} leads={leads} loading={loadingLeads} onRefresh={() => token && refreshLeads(token)} />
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
                <h1 className="text-2xl font-black text-slate-900">{activeChannelMeta.label}</h1>
                <p className="mt-1.5 max-w-md text-sm text-slate-500">
                  {activeChannelHasAgent
                    ? "One agent per channel — manage your existing agent below."
                    : "Turn every conversation into a lead with a focused assistant built for this channel."}
                </p>
              </div>
            </div>
          </div>

          {/* Channel stats */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {CHANNELS.map((ch) => {
              const count = agents.filter(a => a.channel === ch.value).length;
              const isActive = activeChannel === ch.value;
              return (
                <button
                  key={ch.value}
                  onClick={() => goToChannel(ch.value)}
                  className={`group flex flex-col gap-2 rounded-2xl border p-4 text-left shadow-sm transition-all hover:-translate-y-0.5 ${
                    isActive
                      ? `${ch.border} bg-gradient-to-br from-indigo-50 to-fuchsia-50/60`
                      : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="flex h-8 w-8 items-center justify-center">
                      <ChannelIcon channel={ch.value} className="h-7 w-7 drop-shadow-md" />
                    </span>
                    <span className={`text-xl font-black ${isActive ? "text-slate-900" : "text-slate-400"}`}>{count}</span>
                  </div>
                  <div>
                    <p className={`text-xs font-semibold ${isActive ? "text-slate-900" : "text-slate-500"}`}>{ch.label}</p>
                    <p className="text-[10px] text-slate-400">{count === 1 ? "automation" : "automations"}</p>
                  </div>
                </button>
              );
            })}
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

function LeadsPage({ token, leads, loading, onRefresh }: { token: string | null; leads: Lead[]; loading: boolean; onRefresh: () => void }) {
  const [scoreFilter, setScoreFilter] = useState<(typeof LEAD_SCORE_FILTERS)[number]>("All");
  const [channelFilter, setChannelFilter] = useState<(typeof LEAD_CHANNEL_FILTERS)[number]>("All");
  const [editingId, setEditingId] = useState<string | null>(null);

  const filtered = leads.filter(
    (lead) =>
      (scoreFilter === "All" || lead.lead_score === scoreFilter) &&
      (channelFilter === "All" || lead.channel === channelFilter)
  );

  return (
    <div className="flex flex-col gap-5">
      {/* Summary tiles */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {(["Hot", "Warm", "Cold"] as const).map((score) => (
          <button
            key={score}
            onClick={() => setScoreFilter(scoreFilter === score ? "All" : score)}
            className={`flex flex-col gap-1 rounded-2xl border p-4 text-left shadow-sm transition-all hover:-translate-y-0.5 ${
              scoreFilter === score ? LEAD_SCORE_STYLES[score] : "border-slate-200 bg-white hover:border-slate-300"
            }`}
          >
            <span className="text-xl font-black text-slate-900">{leads.filter((l) => l.lead_score === score).length}</span>
            <span className="text-xs font-semibold text-slate-500">{LEAD_SCORE_DOTS[score]} {score}</span>
          </button>
        ))}
        <div className="flex flex-col gap-1 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <span className="text-xl font-black text-slate-900">{leads.length}</span>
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
            <Select value={channelFilter} onChange={(e) => setChannelFilter(e.target.value as typeof channelFilter)} className="w-auto py-1.5 text-xs">
              {LEAD_CHANNEL_FILTERS.map((c) => (
                <option key={c} value={c}>{c === "All" ? "All channels" : c.charAt(0).toUpperCase() + c.slice(1)}</option>
              ))}
            </Select>
            <Select value={scoreFilter} onChange={(e) => setScoreFilter(e.target.value as typeof scoreFilter)} className="w-auto py-1.5 text-xs">
              {LEAD_SCORE_FILTERS.map((s) => (
                <option key={s} value={s}>{s === "All" ? "All scores" : s}</option>
              ))}
            </Select>
            <button
              onClick={onRefresh}
              disabled={loading}
              className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-500 transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-800 disabled:opacity-40"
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
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center gap-3 px-5 py-16 text-center">
            <span className="text-3xl">📭</span>
            <p className="text-sm text-slate-400">
              {leads.length === 0 ? "No leads yet. Conversations will appear here automatically." : "No leads match this filter."}
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {filtered.map((lead) =>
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
                  </div>
                </div>
                <LeadSummary token={token} lead={lead} onUpdated={onRefresh} />
                </div>
              )
            )}
          </div>
        )}
      </div>
    </div>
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
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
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
