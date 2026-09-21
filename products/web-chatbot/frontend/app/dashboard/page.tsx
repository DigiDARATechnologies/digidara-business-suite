"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { Agent, AgentChannel, createAgent, listAgents } from "../../lib/agents";
import { clearSession, CurrentUser, fetchCurrentUser, fetchTenant, readSessionCookie, TenantInfo } from "../../lib/auth";
import { Lead, listLeads } from "../../lib/leads";
import { fetchUsageSummary, formatTokens, UsageSummary } from "../../lib/usage";
import { Button, Card, ChannelBadge, FieldError, Input, Label, Logo, Select, Spinner, Textarea } from "../../components/ui";
import AgentWorkspace from "./AgentWorkspace";

const CHANNELS: { value: AgentChannel; label: string }[] = [
  { value: "website", label: "Website" },
  { value: "whatsapp", label: "WhatsApp" },
  { value: "messenger", label: "Messenger" },
  { value: "instagram", label: "Instagram" },
];

const TONES = ["Friendly", "Professional", "Casual", "Formal", "Enthusiastic"];

export default function DashboardPage() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [tenant, setTenant] = useState<TenantInfo | null>(null);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loadingLeads, setLoadingLeads] = useState(false);
  const [activeChannel, setActiveChannel] = useState<AgentChannel>("website");

  function refreshUsage(sessionToken: string) {
    fetchUsageSummary(sessionToken)
      .then(setUsage)
      .catch(() => {
        /* non-critical; leave stale/absent usage rather than blocking the dashboard */
      });
  }

  function refreshLeads(sessionToken: string) {
    setLoadingLeads(true);
    listLeads(sessionToken)
      .then(setLeads)
      .catch(() => {
        // Leads are non-critical to loading the rest of the dashboard.
      })
      .finally(() => setLoadingLeads(false));
  }

  useEffect(() => {
    const sessionToken = readSessionCookie();
    if (!sessionToken) {
      router.push("/login?redirect=/dashboard");
      return;
    }
    setToken(sessionToken);

    Promise.all([fetchCurrentUser(sessionToken), listAgents(sessionToken), fetchTenant(sessionToken), listLeads(sessionToken)])
      .then(([currentUser, agentList, tenantData, leadList]) => {
        if (!currentUser) {
          router.push("/login?redirect=/dashboard");
          return;
        }
        setUser(currentUser);
        setAgents(agentList);
        setLeads(leadList);
        if (tenantData) setTenant(tenantData);
        refreshUsage(sessionToken);
      })
      .finally(() => setLoading(false));
  }, [router]);

  function handleLogout() {
    clearSession();
    router.push("/login");
  }

  function handleCreated(agent: Agent) {
    setAgents((prev) => [...prev, agent]);
    setShowForm(false);
    setSelectedAgentId(agent.id);
  }

  const selectedAgent = agents.find((a) => a.id === selectedAgentId) ?? null;

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <Spinner className="h-6 w-6 text-indigo-600" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-10 border-b border-slate-200/80 bg-white/70 backdrop-blur-md">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <Logo />
          <div className="flex items-center gap-4">
            {usage && (
              <span className="hidden items-center gap-1.5 rounded-full bg-gradient-to-r from-indigo-50 to-fuchsia-50 px-3 py-1 text-xs font-medium text-indigo-700 ring-1 ring-inset ring-indigo-600/10 sm:inline-flex">
                <TokenIcon />
                {formatTokens(usage.total_tokens_this_month)} tokens this month
              </span>
            )}
            <Link href="/dashboard/razorpay-test" className="hidden text-sm text-indigo-600 hover:underline sm:inline">Razorpay test</Link>
            <span className="hidden text-sm text-slate-500 sm:inline">{user?.email}</span>
            <Button variant="secondary" onClick={handleLogout} className="px-3 py-1.5">
              Log out
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto flex max-w-6xl flex-col gap-6 px-6 py-8 lg:flex-row lg:items-start">
        <aside className="w-full shrink-0 lg:sticky lg:top-24 lg:w-72">
          <div className="rounded-2xl border border-slate-200/80 bg-white p-3 shadow-sm">
            <p className="px-3 pb-3 pt-2 text-xs font-bold uppercase tracking-wider text-slate-400">Automation tools</p>
            <nav className="flex flex-col gap-1">
              {[
                { value: "website" as AgentChannel, label: "Website AI Chatbot Builder", detail: "Build your website assistant", icon: "W" },
                { value: "whatsapp" as AgentChannel, label: "WhatsApp AI Automation", detail: "Automate WhatsApp replies", icon: "WA" },
                { value: "instagram" as AgentChannel, label: "Instagram Automation", detail: "Manage Instagram messages", icon: "IG" },
                { value: "messenger" as AgentChannel, label: "Facebook Messenger", detail: "Automate Messenger chats", icon: "M" },
              ].map((item) => {
                const active = activeChannel === item.value;
                const count = agents.filter((agent) => agent.channel === item.value).length;
                return (
                  <button
                    key={item.value}
                    type="button"
                    onClick={() => {
                      setActiveChannel(item.value);
                      setSelectedAgentId(null);
                      setShowForm(false);
                    }}
                    className={`flex items-center gap-3 rounded-xl px-3 py-3 text-left transition ${active ? "bg-indigo-50 text-indigo-700 ring-1 ring-indigo-600/10" : "text-slate-600 hover:bg-slate-50"}`}
                  >
                    <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-xs font-bold ${active ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-500"}`}>{item.icon}</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold">{item.label}</span>
                      <span className={`block truncate text-xs ${active ? "text-indigo-500" : "text-slate-400"}`}>{item.detail}</span>
                    </span>
                    <span className={`text-xs font-bold ${active ? "text-indigo-600" : "text-slate-400"}`}>{count}</span>
                  </button>
                );
              })}
            </nav>
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col gap-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Automation workspace</h1>
            <p className="text-sm text-slate-500">Manage every automation from one place, separated by channel.</p>
          </div>
          {!showForm && <Button onClick={() => setShowForm(true)}>+ Create Agent</Button>}
        </div>

        <div className="grid grid-cols-2 gap-2 rounded-2xl border border-slate-200/80 bg-white p-2 sm:grid-cols-4">
          {CHANNELS.map((channel) => {
            const count = agents.filter((agent) => agent.channel === channel.value).length;
            return (
              <div key={channel.value} className="rounded-xl bg-slate-50 px-4 py-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-slate-800">{channel.label}</span>
                  <span className="flex h-6 min-w-6 items-center justify-center rounded-full bg-white px-1.5 text-xs font-bold text-indigo-600 ring-1 ring-slate-200">
                    {count}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500">{count === 1 ? "automation" : "automations"}</p>
              </div>
            );
          })}
        </div>

        {showForm && token && (
          <CreateAgentForm token={token} onCreated={handleCreated} onCancel={() => setShowForm(false)} />
        )}

        {agents.length === 0 ? (
          <Card className="flex flex-col items-center gap-3 border-dashed p-14 text-center">
            <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-50 to-fuchsia-50 text-indigo-500 ring-1 ring-inset ring-indigo-600/10">
              <svg className="h-7 w-7" viewBox="0 0 20 20" fill="currentColor">
                <path fillRule="evenodd" d="M10 2c-4.418 0-8 2.91-8 6.5 0 1.75.87 3.34 2.28 4.5-.09.72-.32 1.68-.98 2.6a.5.5 0 00.54.77c1.35-.34 2.4-.94 3.1-1.42.65.15 1.34.23 2.06.23 4.418 0 8-2.91 8-6.5S14.418 2 10 2z" clipRule="evenodd" />
              </svg>
            </span>
            <p className="font-semibold text-slate-800">No agents yet</p>
            <p className="max-w-xs text-sm text-slate-500">Create your first agent to start handling conversations and turning them into leads.</p>
            {!showForm && (
              <Button onClick={() => setShowForm(true)} className="mt-1">
                + Create your first agent
              </Button>
            )}
          </Card>
        ) : (
          <div className="flex flex-col gap-6">
            {CHANNELS.filter((channel) => channel.value === activeChannel).map((channel) => {
              const channelAgents = agents.filter((agent) => agent.channel === channel.value);
              return (
                <section key={channel.value} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
                  <div className="mb-4 flex items-center justify-between border-b border-slate-100 pb-4">
                    <div>
                      <h2 className="font-semibold text-slate-900">{channel.label} automation</h2>
                      <p className="text-xs text-slate-500">Configure the agent and connection dedicated to {channel.label}.</p>
                    </div>
                    <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
                      {channelAgents.length} {channelAgents.length === 1 ? "agent" : "agents"}
                    </span>
                  </div>
                  {channelAgents.length === 0 ? (
                    <p className="rounded-xl border border-dashed border-slate-200 px-4 py-6 text-center text-sm text-slate-400">
                      No {channel.label} automation yet.
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                      {channelAgents.map((agent) => {
                        const isSelected = selectedAgentId === agent.id;
                        const tokens = usage?.agents.find((a) => a.agent_id === agent.id)?.tokens_this_month ?? 0;
                        return (
                          <button
                            key={agent.id}
                            onClick={() => setSelectedAgentId(isSelected ? null : agent.id)}
                            className={`group flex flex-col gap-3 rounded-2xl border p-5 text-left transition hover:-translate-y-0.5 hover:shadow-md ${
                              isSelected ? "border-indigo-500 bg-indigo-50/40 ring-2 ring-indigo-500/20" : "border-slate-200/80 bg-slate-50/40"
                            }`}
                          >
                            <div className="flex items-start justify-between">
                              <span className="flex h-9 w-9 items-center justify-center rounded-full text-sm font-semibold text-white shadow-sm" style={{ backgroundColor: agent.brand_color || "#4f46e5" }}>
                                {agent.name.charAt(0).toUpperCase()}
                              </span>
                              <span className="text-xs font-medium text-indigo-600">{isSelected ? "Open" : "Manage →"}</span>
                            </div>
                            <div>
                              <p className="font-semibold text-slate-900">{agent.name}</p>
                              <p className="text-sm text-slate-500">{agent.tone}</p>
                            </div>
                            <div className="mt-auto border-t border-slate-200/70 pt-3 text-xs text-slate-400">
                              {formatTokens(tokens)} tokens this month
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </section>
              );
            })}
          </div>
        )}

        <Card className="overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
            <div>
              <h2 className="font-semibold text-slate-900">Recent leads</h2>
              <p className="text-xs text-slate-500">Contacts captured from website and WhatsApp conversations.</p>
            </div>
            <Button variant="secondary" className="px-3 py-1.5" onClick={() => token && refreshLeads(token)} loading={loadingLeads}>
              Refresh
            </Button>
          </div>
          {leads.length === 0 ? (
            <p className="px-5 py-8 text-center text-sm text-slate-500">No leads yet. A new WhatsApp message will appear here automatically.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {leads.map((lead) => (
                <div key={lead.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                  <div className="min-w-0">
                    <p className="font-medium text-slate-900">{lead.name || lead.phone || "WhatsApp visitor"}</p>
                    <p className="mt-0.5 truncate text-sm text-slate-500">
                      {[lead.email, lead.phone].filter(Boolean).join(" · ") || "Contact details not provided"}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <ChannelBadge channel={lead.channel} label={lead.channel.charAt(0).toUpperCase() + lead.channel.slice(1)} />
                    <span className="rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700">{lead.stage}</span>
                    <span className="text-xs text-slate-400">{new Date(lead.created_at).toLocaleString()}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {selectedAgent && token && (
          <AgentWorkspace
            token={token}
            agent={selectedAgent}
            widgetKey={tenant?.widget_key ?? null}
            onMessageSent={() => refreshUsage(token)}
            onAgentUpdated={(updated) => {
              setAgents((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
            }}
            onFinish={() => setSelectedAgentId(null)}
          />
        )}
        </div>
      </main>
    </div>
  );
}

function TokenIcon() {
  return (
    <svg className="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor">
      <path d="M10 2a8 8 0 100 16 8 8 0 000-16zm.75 4a.75.75 0 00-1.5 0v3.25H6a.75.75 0 000 1.5h3.25V14a.75.75 0 001.5 0v-3.25H14a.75.75 0 000-1.5h-3.25V6z" />
    </svg>
  );
}

function CreateAgentForm({
  token,
  onCreated,
  onCancel,
}: {
  token: string;
  onCreated: (agent: Agent) => void;
  onCancel: () => void;
}) {
  const [name, setName] = useState("");
  const [channel, setChannel] = useState<AgentChannel>("website");
  const [tone, setTone] = useState(TONES[0]);
  const [rules, setRules] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const agent = await createAgent(token, { name, channel, tone, rules });
      onCreated(agent);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create agent");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card className="p-6">
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <Label htmlFor="agent-name">Agent name</Label>
            <Input
              id="agent-name"
              type="text"
              required
              placeholder="e.g. Sales Assistant"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <p className="mt-1 text-xs text-slate-400">Shown to visitors as who they&apos;re chatting with.</p>
          </div>
          <div>
            <Label htmlFor="agent-channel">Channel</Label>
            <Select id="agent-channel" value={channel} onChange={(e) => setChannel(e.target.value as AgentChannel)}>
              {CHANNELS.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </Select>
            <p className="mt-1 text-xs text-slate-400">Where this agent will handle conversations.</p>
          </div>
        </div>

        <div>
          <Label htmlFor="agent-tone">Tone / personality</Label>
          <Select id="agent-tone" value={tone} onChange={(e) => setTone(e.target.value)}>
            {TONES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </Select>
          <p className="mt-1 text-xs text-slate-400">How the agent should sound when it replies.</p>
        </div>

        <div>
          <Label htmlFor="agent-rules">Anything specific it should know or follow? (optional)</Label>
          <Textarea
            id="agent-rules"
            rows={3}
            placeholder="e.g. Always mention our 30-day return policy."
            value={rules}
            onChange={(e) => setRules(e.target.value)}
          />
          <p className="mt-1 text-xs text-slate-400">Ground rules or facts the agent should always follow in replies.</p>
        </div>

        <FieldError>{error}</FieldError>

        <div className="flex gap-3">
          <Button type="submit" loading={submitting}>
            {submitting ? "Creating..." : "Create agent"}
          </Button>
          <Button type="button" variant="secondary" onClick={onCancel}>
            Cancel
          </Button>
        </div>
      </form>
    </Card>
  );
}
