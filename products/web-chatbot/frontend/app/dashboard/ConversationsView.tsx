"use client";

import { Fragment, ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { ChannelIcon, Spinner } from "../../components/ui";
import { previewOf } from "../../lib/messageMarkers";
import { MessageContent, hasRichContent } from "./ConversationMedia";
import {
  ConversationDetail,
  ConversationItem,
  getConversation,
  listConversations,
  sendReply,
  setHumanMode,
} from "../../lib/conversations";

const CHANNEL_LABEL: Record<string, string> = { website: "Website", whatsapp: "WhatsApp", messenger: "Messenger", instagram: "Instagram" };
const CHANNEL_FILTERS = ["all", "website", "whatsapp", "messenger", "instagram"] as const;
type ChannelFilter = (typeof CHANNEL_FILTERS)[number];

// Full class names so Tailwind keeps them.
const CHANNEL_CHIP: Record<string, string> = {
  website: "bg-indigo-50 text-indigo-700 ring-indigo-200",
  whatsapp: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  messenger: "bg-blue-50 text-blue-700 ring-blue-200",
  instagram: "bg-pink-50 text-pink-700 ring-pink-200",
};
const SCORE_PILL: Record<string, string> = {
  Hot: "bg-red-50 text-red-700 ring-red-200",
  Warm: "bg-amber-50 text-amber-700 ring-amber-200",
  Cold: "bg-blue-50 text-blue-700 ring-blue-200",
};
const SCORE_DOT: Record<string, string> = { Hot: "bg-red-500", Warm: "bg-amber-400", Cold: "bg-blue-400" };
const PAGE = 30;
const POLL_MS = 15000;

const asDate = (iso: string) => new Date(iso.endsWith("Z") ? iso : iso + "Z");

function timeAgo(iso: string | null): string {
  if (!iso) return "";
  const mins = Math.max(0, Math.round((Date.now() - asDate(iso).getTime()) / 60000));
  if (mins < 1) return "now";
  if (mins < 60) return `${mins}m`;
  if (mins < 1440) return `${Math.round(mins / 60)}h`;
  if (mins < 10080) return `${Math.round(mins / 1440)}d`;
  return asDate(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

function dayLabel(iso: string): string {
  const d = asDate(iso);
  const today = new Date();
  const yesterday = new Date(today.getTime() - 86400000);
  if (d.toDateString() === today.toDateString()) return "Today";
  if (d.toDateString() === yesterday.toDateString()) return "Yesterday";
  return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
}

const clock = (iso: string) => asDate(iso).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
const fullDate = (iso: string) => asDate(iso).toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });

/** Plain text with **bold** and "- " bullet lines, built as React nodes (never injected as HTML). */
function RichText({ text }: { text: string }) {
  return (
    <>
      {text.split("\n").map((line, i) => {
        const bullet = /^\s*[-*•]\s+(.*)$/.exec(line);
        const body = bullet ? bullet[1] : line;
        const parts = body.split(/(\*\*[^*]+\*\*)/g).map((part, j) =>
          part.startsWith("**") && part.endsWith("**") && part.length > 4 ? <strong key={j}>{part.slice(2, -2)}</strong> : <Fragment key={j}>{part}</Fragment>,
        );
        return (
          <div key={i} className={bullet ? "flex gap-2 pl-1" : line.trim() === "" ? "h-2" : undefined}>
            {bullet && <span aria-hidden>•</span>}
            <span>{parts}</span>
          </div>
        );
      })}
    </>
  );
}

const initialOf = (label: string) => (label.replace(/[^A-Za-z]/g, "").charAt(0) || "?").toUpperCase();

function Avatar({ label, channel, size = "md" }: { label: string; channel?: string; size?: "sm" | "md" | "lg" }) {
  const box = size === "lg" ? "h-16 w-16 text-2xl" : size === "sm" ? "h-8 w-8 text-xs" : "h-11 w-11 text-sm";
  return (
    <span className={`relative flex ${box} shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-600 font-semibold text-white shadow-sm`}>
      {initialOf(label)}
      {channel && (
        <span className="absolute -bottom-0.5 -right-0.5 rounded-full bg-white p-0.5 shadow ring-1 ring-slate-200">
          <ChannelIcon channel={channel} className={size === "lg" ? "h-5 w-5" : "h-3.5 w-3.5"} />
        </span>
      )}
    </span>
  );
}

function BotAvatar() {
  return (
    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-violet-500 to-indigo-600 text-white shadow-sm" title="AI assistant">
      <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
        <path d="M10 2l1.8 4.7L16.5 8.5l-4.7 1.8L10 15l-1.8-4.7L3.5 8.5l4.7-1.8L10 2zM15.5 13l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2z" />
      </svg>
    </span>
  );
}

function YouAvatar() {
  return (
    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-emerald-500 to-teal-600 text-[11px] font-bold text-white shadow-sm" title="You">
      YOU
    </span>
  );
}

function ChannelChip({ channel }: { channel: string }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ring-inset ${CHANNEL_CHIP[channel] ?? "bg-slate-100 text-slate-600 ring-slate-200"}`}>
      <ChannelIcon channel={channel} className="h-3 w-3" />
      {CHANNEL_LABEL[channel] ?? channel}
    </span>
  );
}

function ScorePill({ score }: { score: string }) {
  return <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ring-1 ring-inset ${SCORE_PILL[score]}`}>{score}</span>;
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 py-2 text-sm">
      <dt className="shrink-0 text-slate-400">{label}</dt>
      <dd className="min-w-0 break-words text-right font-medium text-slate-700">{children}</dd>
    </div>
  );
}

/** Everything about the customer: who they are, the lead, any human-handoff and the AI summary. */
function DetailsPanel({ detail }: { detail: ConversationDetail }) {
  const lead = detail.lead;
  const count = detail.messages.length + (detail.messages_truncated ? "+" : "");
  const lastAt = detail.messages[detail.messages.length - 1]?.created_at;
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col items-center gap-2 text-center">
        <Avatar label={detail.visitor_label} channel={detail.channel} size="lg" />
        <p className="text-base font-bold text-slate-900">{detail.visitor_label}</p>
        <div className="flex flex-wrap items-center justify-center gap-1.5">
          <ChannelChip channel={detail.channel} />
          {lead?.lead_score && <ScorePill score={lead.lead_score} />}
        </div>
      </div>

      {detail.needs_human && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-800 dark:text-red-200">
          <p className="flex items-center gap-1.5 font-semibold"><span aria-hidden>🙋</span> Waiting for a person</p>
          {detail.handoff_reason && <p className="mt-1 text-xs leading-5 text-red-700/90 dark:text-red-300">{detail.handoff_reason}</p>}
          <p className="mt-1.5 text-[11px] text-red-700/80 dark:text-red-300/90">Type your reply in the box below the chat.</p>
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white px-3.5 py-1">
        <h3 className="pt-2.5 text-[11px] font-bold uppercase tracking-wider text-slate-400">Contact</h3>
        <dl className="divide-y divide-slate-100">
          <Row label="Phone">{lead?.phone ?? <span className="font-normal text-slate-400">Not shared</span>}</Row>
          <Row label="Email">{lead?.email ?? <span className="font-normal text-slate-400">Not shared</span>}</Row>
          <Row label="Lead stage">{lead ? lead.stage : <span className="font-normal text-slate-400">No lead</span>}</Row>
        </dl>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white px-3.5 py-1">
        <h3 className="pt-2.5 text-[11px] font-bold uppercase tracking-wider text-slate-400">Conversation</h3>
        <dl className="divide-y divide-slate-100">
          <Row label="Answered by">{detail.agent_name || "Your agent"}</Row>
          <Row label="Replying now">{detail.human_mode ? <span className="text-emerald-600">You (AI paused)</span> : "AI assistant"}</Row>
          <Row label="Started">{fullDate(detail.started_at)}</Row>
          {lastAt && <Row label="Last message">{fullDate(lastAt)}</Row>}
          <Row label="Messages">{count}</Row>
        </dl>
      </section>

      {lead?.conversation_summary && (
        <section className="rounded-xl border border-indigo-100 bg-indigo-50/70 px-3.5 py-3">
          <h3 className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-indigo-600">
            <svg className="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor"><path d="M10 2l1.8 4.7L16.5 8.5l-4.7 1.8L10 15l-1.8-4.7L3.5 8.5l4.7-1.8L10 2z" /></svg>
            AI summary
          </h3>
          <p className="mt-1.5 whitespace-pre-wrap text-sm leading-6 text-slate-700">{lead.conversation_summary}</p>
        </section>
      )}

      {lead?.lead_score_reason && (
        <section className="rounded-xl border border-slate-200 bg-white px-3.5 py-3">
          <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Why this score</h3>
          <p className="mt-1.5 text-sm leading-6 text-slate-600">{lead.lead_score_reason}</p>
        </section>
      )}
    </div>
  );
}

function ListSkeleton() {
  return (
    <ul className="divide-y divide-slate-100" aria-hidden>
      {[0, 1, 2, 3, 4].map((i) => (
        <li key={i} className="flex animate-pulse items-start gap-3 px-4 py-4">
          <span className="h-11 w-11 rounded-full bg-slate-200" />
          <span className="flex-1 space-y-2">
            <span className="block h-3 w-1/2 rounded bg-slate-200" />
            <span className="block h-3 w-4/5 rounded bg-slate-100" />
            <span className="block h-3 w-1/3 rounded bg-slate-100" />
          </span>
        </li>
      ))}
    </ul>
  );
}

export default function ConversationsView({ token }: { token: string | null }) {
  const [items, setItems] = useState<ConversationItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [channel, setChannel] = useState<ChannelFilter>("all");
  const [needsHuman, setNeedsHuman] = useState(false);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState(""); // debounced
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ConversationDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const loadedCount = useRef(PAGE);
  const composerRef = useRef<HTMLTextAreaElement>(null);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [modeBusy, setModeBusy] = useState(false);

  useEffect(() => {
    const t = setTimeout(() => setQuery(search), 350);
    return () => clearTimeout(t);
  }, [search]);

  const filters = { channel: channel === "all" ? undefined : channel, q: query, needsHuman };
  const filtered = Boolean(query || channel !== "all" || needsHuman);

  const loadList = useCallback(
    async (showSpinner: boolean) => {
      if (!token) return;
      if (showSpinner) setLoading(true);
      try {
        const data = await listConversations(token, { ...filters, limit: Math.min(100, Math.max(PAGE, loadedCount.current)), offset: 0 });
        setItems(data.items);
        setTotal(data.total);
        setError(null);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load conversations.");
      } finally {
        if (showSpinner) setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [token, channel, query, needsHuman],
  );

  // Reload from the top whenever a filter changes; keep refreshing quietly so new messages show up on their own.
  useEffect(() => {
    loadedCount.current = PAGE;
    void loadList(true);
  }, [loadList]);

  useEffect(() => {
    const id = setInterval(() => { if (!document.hidden) void loadList(false); }, POLL_MS);
    return () => clearInterval(id);
  }, [loadList]);

  const loadDetail = useCallback(
    async (id: string, showSpinner: boolean) => {
      if (!token) return;
      if (showSpinner) { setDetailLoading(true); setDetailError(null); }
      try {
        setDetail(await getConversation(token, id));
      } catch (err) {
        if (showSpinner) setDetailError(err instanceof Error ? err.message : "Could not load this conversation.");
      } finally {
        if (showSpinner) setDetailLoading(false);
      }
    },
    [token],
  );

  useEffect(() => {
    setDraft("");
    setSendError(null);
  }, [selectedId]);

  useEffect(() => {
    if (!selectedId) { setDetail(null); return; }
    setDetail(null);
    void loadDetail(selectedId, true);
    const id = setInterval(() => { if (!document.hidden) void loadDetail(selectedId, false); }, POLL_MS);
    return () => clearInterval(id);
  }, [selectedId, loadDetail]);

  // Jump to the newest message when a conversation opens or grows.
  const messageCount = detail?.messages.length ?? 0;
  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [detail?.id, messageCount]);

  // Grow the reply box with what is typed (up to a few lines).
  useEffect(() => {
    const el = composerRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
    el.style.overflowY = el.scrollHeight > 140 ? "auto" : "hidden"; // no scroll arrows until it is really long
  }, [draft, detail?.id]);

  async function handleSend() {
    const text = draft.trim();
    if (!token || !selectedId || !text || sending) return;
    setSending(true);
    setSendError(null);
    try {
      const res = await sendReply(token, selectedId, text);
      setDraft("");
      // Show it straight away; the next refresh confirms it.
      setDetail((d) => (d && d.id === selectedId ? { ...d, human_mode: true, messages: [...d.messages, res.message] } : d));
      void loadList(false);
      composerRef.current?.focus();
    } catch (err) {
      setSendError(err instanceof Error ? err.message : "Could not send your reply.");
    } finally {
      setSending(false);
    }
  }

  async function toggleMode(enabled: boolean) {
    if (!token || !selectedId || modeBusy) return;
    setModeBusy(true);
    setSendError(null);
    try {
      const res = await setHumanMode(token, selectedId, enabled);
      setDetail((d) => (d && d.id === selectedId ? { ...d, human_mode: res.human_mode } : d));
      void loadList(false);
    } catch (err) {
      setSendError(err instanceof Error ? err.message : "Could not change who is replying.");
    } finally {
      setModeBusy(false);
    }
  }

  async function loadMore() {
    if (!token) return;
    setLoadingMore(true);
    try {
      const data = await listConversations(token, { ...filters, limit: PAGE, offset: items.length });
      setItems((prev) => [...prev, ...data.items.filter((n) => !prev.some((p) => p.id === n.id))]);
      setTotal(data.total);
      loadedCount.current = items.length + data.items.length;
    } catch {
      /* the list stays as it is */
    } finally {
      setLoadingMore(false);
    }
  }

  return (
    <div className="grid h-[calc(100vh-9.5rem)] min-h-[580px] grid-cols-1 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm lg:grid-cols-[340px_minmax(0,1fr)] xl:grid-cols-[340px_minmax(0,1fr)_310px]">
      {/* ── 1. Conversation list ── */}
      <section className={`${selectedId ? "hidden lg:flex" : "flex"} min-h-0 flex-col border-r border-slate-200`}>
        <div className="flex flex-col gap-3 border-b border-slate-100 p-4">
          <div className="flex items-end justify-between">
            <div>
              <h2 className="text-lg font-bold leading-tight text-slate-900">Conversations</h2>
              <p className="text-xs text-slate-400">{total} {total === 1 ? "chat" : "chats"}{filtered ? " match" : " in total"}</p>
            </div>
            <button
              type="button"
              onClick={() => void loadList(true)}
              className="rounded-lg p-2 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
              title="Refresh"
              aria-label="Refresh conversations"
            >
              <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
            </button>
          </div>

          <div className="relative">
            <svg className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M21 21l-4.35-4.35M17 10.5a6.5 6.5 0 11-13 0 6.5 6.5 0 0113 0z" />
            </svg>
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search messages, names, phone..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50/60 py-2.5 pl-9 pr-3 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-500/10"
            />
          </div>

          <div className="grid grid-cols-5 gap-1 rounded-xl bg-slate-100 p-1" role="group" aria-label="Filter by channel">
            {CHANNEL_FILTERS.map((c) => {
              const label = c === "all" ? "All channels" : CHANNEL_LABEL[c];
              const active = channel === c;
              return (
                <button
                  key={c}
                  type="button"
                  onClick={() => setChannel(c)}
                  title={label}
                  aria-label={label}
                  aria-pressed={active}
                  className={`flex items-center justify-center rounded-lg py-1.5 text-xs font-semibold transition ${
                    active ? "bg-white text-indigo-700 shadow-sm ring-1 ring-slate-200" : "text-slate-500 hover:bg-white/60 hover:text-slate-800"
                  }`}
                >
                  {c === "all" ? "All" : <ChannelIcon channel={c} className={`h-[18px] w-[18px] ${active ? "" : "opacity-70"}`} />}
                </button>
              );
            })}
          </div>

          <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-600">
            <span className="flex items-center gap-2"><span aria-hidden>🙋</span> Only customers waiting for a person</span>
            <button
              type="button"
              role="switch"
              aria-checked={needsHuman}
              onClick={() => setNeedsHuman((v) => !v)}
              className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors ${needsHuman ? "bg-red-500" : "bg-slate-300"}`}
            >
              <span className={`inline-block h-4 w-4 rounded-full bg-white shadow transition-transform ${needsHuman ? "translate-x-4" : "translate-x-0.5"}`} />
            </button>
          </label>
        </div>

        <div className="thin-scrollbar min-h-0 flex-1 overflow-y-auto">
          {loading ? (
            <ListSkeleton />
          ) : error ? (
            <p className="p-6 text-sm text-red-600">{error}</p>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center gap-2 px-6 py-16 text-center">
              <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 text-2xl">💬</span>
              <p className="text-sm font-semibold text-slate-700">{filtered ? "No conversations match" : "No conversations yet"}</p>
              <p className="text-xs leading-5 text-slate-400">
                {filtered ? "Try a different search or filter." : "When customers chat with your assistant, you will read every message here."}
              </p>
            </div>
          ) : (
            <ul>
              {items.map((c) => {
                const active = c.id === selectedId;
                const fromBot = c.last_message?.sender === "agent" && !c.last_message.human;
                const fromYou = Boolean(c.last_message?.human);
                return (
                  <li key={c.id} className="border-b border-slate-100">
                    <button
                      type="button"
                      onClick={() => setSelectedId(c.id)}
                      className={`flex w-full items-start gap-3 border-l-4 px-4 py-3.5 text-left transition ${
                        active ? "border-indigo-500 bg-indigo-50/70" : "border-transparent hover:bg-slate-50"
                      }`}
                    >
                      <Avatar label={c.visitor_label} channel={c.channel} />
                      <span className="min-w-0 flex-1">
                        <span className="flex items-center justify-between gap-2">
                          <span className="flex min-w-0 items-center gap-1.5">
                            <span className="truncate text-sm font-semibold text-slate-900">{c.visitor_label}</span>
                            {c.lead?.lead_score && <span title={`${c.lead.lead_score} lead`} className={`h-2 w-2 shrink-0 rounded-full ${SCORE_DOT[c.lead.lead_score]}`} />}
                          </span>
                          <span className="shrink-0 text-[11px] text-slate-400">{timeAgo(c.last_message_at)}</span>
                        </span>
                        <span className="mt-0.5 flex items-center gap-1 text-xs text-slate-500">
                          <span className={`shrink-0 font-semibold ${fromYou ? "text-emerald-600" : fromBot ? "text-indigo-500" : "text-slate-400"}`}>{fromYou ? "You:" : fromBot ? "Bot:" : "Customer:"}</span>
                          <span className="truncate">{c.last_message ? previewOf(c.last_message.text) : "No messages"}</span>
                        </span>
                        <span className="mt-2 flex flex-wrap items-center gap-1.5">
                          <ChannelChip channel={c.channel} />
                          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500">{c.message_count} msgs</span>
                          {c.human_mode ? (
                            <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700 ring-1 ring-inset ring-emerald-200">You're handling</span>
                          ) : c.needs_human ? (
                            <span className="rounded-full bg-red-50 px-2 py-0.5 text-[10px] font-bold text-red-600 ring-1 ring-inset ring-red-200">Needs a person</span>
                          ) : null}
                        </span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
          {!loading && items.length < total && (
            <div className="p-3">
              <button
                type="button"
                onClick={loadMore}
                disabled={loadingMore}
                className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white py-2 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 disabled:opacity-60"
              >
                {loadingMore && <Spinner className="h-3 w-3" />} Load more ({total - items.length} more)
              </button>
            </div>
          )}
        </div>
      </section>

      {/* ── 2. The chat ── */}
      <section className={`${selectedId ? "flex" : "hidden lg:flex"} min-h-0 min-w-0 flex-col`}>
        {!selectedId ? (
          <div className="m-auto flex max-w-sm flex-col items-center gap-3 p-8 text-center">
            <span className="flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-50 to-fuchsia-50 text-3xl ring-1 ring-indigo-100">💬</span>
            <p className="text-lg font-bold text-slate-800">Select a conversation</p>
            <p className="text-sm leading-6 text-slate-500">Choose a chat on the left to read exactly what the customer asked and how your AI assistant answered.</p>
          </div>
        ) : detailLoading && !detail ? (
          <div className="flex items-center gap-2 p-8 text-sm text-slate-400"><Spinner className="h-4 w-4" /> Loading conversation...</div>
        ) : detailError ? (
          <div className="p-8">
            <p className="text-sm text-red-600">{detailError}</p>
            <button type="button" onClick={() => setSelectedId(null)} className="mt-3 text-xs font-semibold text-indigo-600">← Back to the list</button>
          </div>
        ) : detail ? (
          <>
            <header className="flex items-center gap-3 border-b border-slate-200 bg-white px-5 py-3.5">
              <button type="button" onClick={() => setSelectedId(null)} className="-ml-1 rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden" aria-label="Back to conversations">
                <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M15 19l-7-7 7-7" /></svg>
              </button>
              <Avatar label={detail.visitor_label} channel={detail.channel} />
              <div className="min-w-0 flex-1">
                <p className="truncate font-bold leading-tight text-slate-900">{detail.visitor_label}</p>
                <p className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
                  <ChannelChip channel={detail.channel} />
                  <span>Answered by {detail.agent_name || "your agent"}</span>
                </p>
              </div>
              {detail.needs_human && !detail.human_mode && (
                <span className="hidden shrink-0 rounded-full bg-red-50 px-3 py-1 text-xs font-bold text-red-600 ring-1 ring-inset ring-red-200 dark:text-red-300 md:inline-flex">🙋 Needs a person</span>
              )}
              <div className="flex shrink-0 items-center gap-2">
                <span
                  className={`hidden items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ring-1 ring-inset sm:inline-flex ${
                    detail.human_mode ? "bg-emerald-50 text-emerald-700 ring-emerald-200" : "bg-indigo-50 text-indigo-700 ring-indigo-200"
                  }`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${detail.human_mode ? "bg-emerald-500" : "bg-indigo-500"}`} />
                  {detail.human_mode ? "You're handling this chat" : "AI is replying"}
                </span>
                <button
                  type="button"
                  onClick={() => void toggleMode(!detail.human_mode)}
                  disabled={modeBusy}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition disabled:opacity-60 ${
                    detail.human_mode
                      ? "bg-gradient-to-r from-indigo-600 to-violet-600 text-white shadow-sm hover:brightness-110"
                      : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {modeBusy && <Spinner className="h-3 w-3" />}
                  {detail.human_mode ? "Resume AI" : "Take over"}
                </button>
              </div>
            </header>

            <div
              ref={scrollRef}
              className="thin-scrollbar min-h-0 flex-1 overflow-y-auto bg-slate-50/70 px-4 py-5 sm:px-8"
              style={{ backgroundImage: "radial-gradient(rgba(99,102,241,0.07) 1px, transparent 1px)", backgroundSize: "18px 18px" }}
            >
              <div className="mx-auto flex max-w-3xl flex-col gap-3">
                {/* On narrower screens the details panel is folded into the chat. */}
                <details className="group rounded-xl border border-slate-200 bg-white xl:hidden">
                  <summary className="flex cursor-pointer list-none items-center justify-between px-4 py-2.5 text-sm font-semibold text-slate-700">
                    Customer details
                    <span className="text-slate-400 transition group-open:rotate-180">⌄</span>
                  </summary>
                  <div className="border-t border-slate-100 p-4"><DetailsPanel detail={detail} /></div>
                </details>

                {detail.messages_truncated && <p className="text-center text-xs text-slate-400">Showing the most recent {detail.messages.length} messages.</p>}

                {detail.messages.map((m, i): ReactNode => {
                  const prev = detail.messages[i - 1];
                  const newDay = !prev || dayLabel(prev.created_at) !== dayLabel(m.created_at);
                  const you = m.human;
                  const bot = m.sender === "agent" && !you;
                  const mine = m.sender === "agent"; // right-hand side: the AI or you
                  return (
                    <Fragment key={m.id}>
                      {newDay && (
                        <div className="my-2 flex items-center justify-center">
                          <span className="rounded-full bg-white px-3 py-1 text-[11px] font-semibold text-slate-500 shadow-sm ring-1 ring-slate-200">{dayLabel(m.created_at)}</span>
                        </div>
                      )}
                      <div className={`flex items-end gap-2.5 ${mine ? "flex-row-reverse" : ""}`}>
                        {you ? <YouAvatar /> : bot ? <BotAvatar /> : <Avatar label={detail.visitor_label} size="sm" />}
                        <div className={`flex max-w-[78%] flex-col ${mine ? "items-end" : "items-start"}`}>
                          <span className="mb-1 flex items-center gap-1.5 px-1 text-[11px]">
                            <span className="font-semibold text-slate-600">{you ? "You" : bot ? "AI assistant" : detail.visitor_label}</span>
                            <span className="text-slate-400">{clock(m.created_at)}</span>
                          </span>
                          <div
                            className={`rounded-2xl px-4 py-2.5 text-sm leading-6 shadow-sm ${
                              you
                                ? "rounded-br-md bg-gradient-to-br from-emerald-500 to-teal-600 text-white"
                                : bot
                                  ? "rounded-br-md bg-gradient-to-br from-indigo-600 to-violet-600 text-white"
                                  : "rounded-bl-md border border-slate-200 bg-white text-slate-800"
                            }`}
                          >
                            {hasRichContent(m) ? <MessageContent message={m} token={token} /> : <RichText text={m.text} />}
                          </div>
                        </div>
                      </div>
                    </Fragment>
                  );
                })}
              </div>
            </div>

            <div className="border-t border-slate-200 bg-white px-4 py-3 sm:px-6">
              {detail.needs_human && !detail.human_mode && (
                <p className="mb-2 flex items-center gap-2 rounded-lg bg-red-50 px-3 py-1.5 text-xs font-medium text-red-700 dark:text-red-300">
                  <span aria-hidden>🙋</span> This customer asked for a person. Your reply below goes straight to them.
                </p>
              )}
              {!detail.reply_allowed ? (
                <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:text-amber-200">
                  <span aria-hidden>🔒</span>
                  <span>{detail.reply_blocked_reason ?? "You can't reply to this conversation right now."}</span>
                </div>
              ) : (
                <>
                  <div className="flex items-end gap-2.5">
                    <textarea
                      ref={composerRef}
                      value={draft}
                      rows={1}
                      maxLength={detail.max_reply_chars}
                      onChange={(e) => setDraft(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void handleSend(); }
                      }}
                      placeholder={`Reply to ${detail.visitor_label} on ${CHANNEL_LABEL[detail.channel] ?? detail.channel}...`}
                      className="max-h-36 min-h-[44px] flex-1 resize-none rounded-xl border border-slate-200 bg-slate-50/60 px-4 py-3 text-sm leading-5 text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-emerald-500 focus:bg-white focus:ring-4 focus:ring-emerald-500/10"
                    />
                    <button
                      type="button"
                      onClick={() => void handleSend()}
                      disabled={sending || !draft.trim()}
                      className="flex h-11 shrink-0 items-center gap-2 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 px-5 text-sm font-semibold text-white shadow-md shadow-emerald-500/25 transition hover:-translate-y-px disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:translate-y-0"
                    >
                      {sending ? <Spinner className="h-4 w-4" /> : (
                        <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor"><path d="M3.105 2.289a.75.75 0 00-.826.95l1.414 4.925A1.5 1.5 0 005.135 9.25h6.115a.75.75 0 010 1.5H5.135a1.5 1.5 0 00-1.442 1.086l-1.414 4.926a.75.75 0 00.826.95 28.897 28.897 0 0015.293-7.155.75.75 0 000-1.114A28.897 28.897 0 003.105 2.289z" /></svg>
                      )}
                      Send
                    </button>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between gap-3 px-1 text-[11px] text-slate-400">
                    <span>
                      {detail.human_mode
                        ? "The AI is paused in this chat. Click Resume AI to hand it back."
                        : "Sending a reply pauses the AI in this chat, so the customer only hears from you."}
                    </span>
                    <span className={`shrink-0 tabular-nums ${draft.length > detail.max_reply_chars * 0.9 ? "text-amber-600" : ""}`}>
                      Enter to send · Shift+Enter for a new line{draft.length > detail.max_reply_chars * 0.7 ? ` · ${draft.length}/${detail.max_reply_chars}` : ""}
                    </span>
                  </div>
                </>
              )}
              {sendError && <p className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-xs font-medium text-red-700 dark:text-red-300">{sendError}</p>}
            </div>
          </>
        ) : null}
      </section>

      {/* ── 3. Customer details (wide screens) ── */}
      <aside className="thin-scrollbar hidden min-h-0 overflow-y-auto border-l border-slate-200 bg-slate-50/50 p-5 xl:block">
        {detail ? (
          <DetailsPanel detail={detail} />
        ) : (
          <div className="flex h-full flex-col items-center justify-center gap-2 text-center">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-xl">👤</span>
            <p className="text-sm font-semibold text-slate-600">Customer details</p>
            <p className="text-xs leading-5 text-slate-400">Contact info, lead score and the AI summary appear here when you open a chat.</p>
          </div>
        )}
      </aside>
    </div>
  );
}
