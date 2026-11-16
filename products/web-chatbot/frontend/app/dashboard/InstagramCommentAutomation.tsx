"use client";

import { useCallback, useEffect, useState } from "react";
import type { Agent } from "../../lib/agents";
import { getInstagramConnection } from "../../lib/instagram";
import { getMessengerConnection } from "../../lib/messenger";
import {
  CommentChannel, CommentEvent, CommentRule, CommentRuleInput, EVENT_STATUS, InstagramMedia, createCommentRule, deleteCommentRule, emptyRule,
  listCommentEvents, listCommentRules, listInstagramMedia, updateCommentRule,
} from "../../lib/instagramComments";
import { Button, Card, FieldError, Input, Label, Spinner, Textarea } from "../../components/ui";

type Draft = CommentRuleInput & { id?: string };

export function CommentAutomationComingSoon() {
  const steps = [
    ["Pick a reel", "Choose the reel or post and the words that trigger the automation, like “goa” or “price”."],
    ["Reply and DM automatically", "The AI replies under the comment and sends the details you wrote for that reel."],
    ["Optional follow-gate", "Send the details only after the person follows your account."],
  ];
  return (
    <Card className="overflow-hidden">
      <div className="relative bg-gradient-to-br from-indigo-50 via-white to-fuchsia-50 px-6 py-10 text-center sm:px-10">
        <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-white shadow-lg shadow-indigo-500/30">
          <svg className="h-7 w-7" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}><path strokeLinecap="round" strokeLinejoin="round" d="M7 8h10M7 12h6m-6 8l-3 1.5V6a2 2 0 012-2h12a2 2 0 012 2v10a2 2 0 01-2 2H7z" /></svg>
        </span>
        <span className="mt-4 inline-block rounded-full bg-fuchsia-100 px-3 py-1 text-xs font-bold uppercase tracking-wide text-fuchsia-700">Coming soon</span>
        <h2 className="mt-3 text-xl font-black text-slate-900">Turn reel comments into customers</h2>
        <p className="mx-auto mt-2 max-w-xl text-sm text-slate-500">
          Soon your AI will answer comments on your reels and posts, and send each person the right details in a private message. We are finishing Meta&apos;s approval for this feature and will switch it on for your account as soon as it is ready.
        </p>
      </div>
      <ol className="grid gap-4 border-t border-slate-100 p-6 sm:grid-cols-3">
        {steps.map(([title, body], i) => (
          <li key={title} className="flex gap-3">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-sm font-bold text-indigo-600">{i + 1}</span>
            <span><span className="block text-sm font-semibold text-slate-900">{title}</span><span className="mt-0.5 block text-sm text-slate-500">{body}</span></span>
          </li>
        ))}
      </ol>
    </Card>
  );
}

function timeAgo(iso: string): string {
  const then = new Date(iso.endsWith("Z") ? iso : `${iso}Z`).getTime();
  const mins = Math.max(0, Math.round((Date.now() - then) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  if (mins < 1440) return `${Math.round(mins / 60)}h ago`;
  return `${Math.round(mins / 1440)}d ago`;
}

const PAGE_SIZE = 10;

/** "Previous / Page 2 of 5 / Next" row; renders nothing when everything fits on one page. */
function Pager({ page, total, onPage }: { page: number; total: number; onPage: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  if (pages <= 1) return null;
  const from = page * PAGE_SIZE + 1;
  const to = Math.min(total, (page + 1) * PAGE_SIZE);
  return (
    <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-500">
      <span>Showing {from}–{to} of {total}</span>
      <div className="flex items-center gap-2">
        <Button variant="secondary" disabled={page === 0} onClick={() => onPage(page - 1)}>← Previous</Button>
        <span className="px-1 font-medium text-slate-700">Page {page + 1} of {pages}</span>
        <Button variant="secondary" disabled={page >= pages - 1} onClick={() => onPage(page + 1)}>Next →</Button>
      </div>
    </div>
  );
}

export default function InstagramCommentAutomation({ token, agent, channel = "instagram" }: { token: string; agent: Agent; channel?: CommentChannel }) {
  const fb = channel === "messenger";
  const [connected, setConnected] = useState<boolean | null>(null);
  const [rules, setRules] = useState<CommentRule[] | null>(null);
  const [events, setEvents] = useState<CommentEvent[]>([]);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<"rules" | "activity">("rules");
  const [rulePage, setRulePage] = useState(0);
  const [eventPage, setEventPage] = useState(0);

  const load = useCallback(async () => {
    try {
      const [conn, r, e] = await Promise.all([
        (fb ? getMessengerConnection(token, agent.id) : getInstagramConnection(token, agent.id)), listCommentRules(token, agent.id, channel), listCommentEvents(token, agent.id, channel),
      ]);
      setConnected(conn.connected);
      setRules(r);
      setEvents(e);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load Comment-to-DM.");
      setRules((prev) => prev ?? []);
    }
  }, [token, agent.id, channel, fb]);

  useEffect(() => { load(); }, [load]);

  async function toggle(rule: CommentRule) {
    try {
      const { id, handled, unlocked, created_at, ...input } = rule;
      void id; void handled; void unlocked; void created_at;
      await updateCommentRule(token, agent.id, rule.id, { ...input, enabled: !rule.enabled }, channel);
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Could not update the rule."); }
  }

  async function remove(rule: CommentRule) {
    if (!window.confirm(`Delete the rule “${rule.name || "Untitled"}”?`)) return;
    try { await deleteCommentRule(token, agent.id, rule.id, channel); await load(); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not delete the rule."); }
  }

  const safeRulePage = Math.min(rulePage, Math.max(0, Math.ceil((rules?.length ?? 0) / PAGE_SIZE) - 1));
  const safeEventPage = Math.min(eventPage, Math.max(0, Math.ceil(events.length / PAGE_SIZE) - 1));
  const pagedRules = (rules ?? []).slice(safeRulePage * PAGE_SIZE, (safeRulePage + 1) * PAGE_SIZE);
  const pagedEvents = events.slice(safeEventPage * PAGE_SIZE, (safeEventPage + 1) * PAGE_SIZE);

  if (draft) {
    return (
      <RuleEditor
        token={token} agent={agent} draft={draft} channel={channel}
        onCancel={() => setDraft(null)}
        onSaved={async () => { setDraft(null); await load(); }}
      />
    );
  }

  return (
    <div className="flex flex-col gap-5">
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-bold text-slate-900">Comment-to-DM</h2>
            <p className="mt-1 max-w-xl text-sm text-slate-500">
              {fb ? "When someone comments on a post on your Page, reply under the comment and send them a private message with the details you wrote for that post." : "When someone comments on a reel or post, reply under the comment and send them a private DM with the details you wrote for that reel."}
            </p>
          </div>
          <Button disabled={connected === false} onClick={() => setDraft(emptyRule())}>+ New rule</Button>
        </div>
        {connected === false && (
          <p className="mt-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            {fb ? "Your Facebook Page is not connected yet." : "Instagram is not connected yet."} Open the <b>DM Automation</b> tab and connect it first. If you connected before this feature
            existed, disconnect and connect again so {fb ? "Facebook" : "Instagram"} can grant comment access.
          </p>
        )}
        {error && <div className="mt-4"><FieldError>{error}</FieldError></div>}
      </Card>

      {/* Rules and Recent activity live in tabs, so activity is one click away instead of far down the page. */}
      <div role="tablist" aria-label="Comment-to-DM" className="flex w-fit gap-1 rounded-2xl border border-slate-200 bg-white p-1 shadow-sm">
        {([["rules", `Rules${rules ? ` (${rules.length})` : ""}`], ["activity", `Recent activity${events.length ? ` (${events.length})` : ""}`]] as const).map(([key, label]) => (
          <button
            key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)}
            className={`rounded-xl px-4 py-2 text-sm font-semibold transition ${tab === key ? "bg-indigo-600 text-white shadow" : "text-slate-600 hover:bg-slate-50"}`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "rules" && (rules === null ? (
        <div className="flex justify-center py-10 text-slate-400"><Spinner className="h-6 w-6" /></div>
      ) : rules.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
          <p className="font-semibold text-slate-900">No comment rules yet</p>
          <p className="mx-auto mt-1 max-w-md text-sm text-slate-500">
            Create a rule for {fb ? "a post" : "a reel"}: pick {fb ? "the post" : "the reel"}, add trigger words like “goa” or “info”, and write the details to send.
          </p>
        </div>
      ) : (
        <div>
          <div className="flex flex-col gap-3">
          {pagedRules.map((rule) => (
            <Card key={rule.id} className="flex flex-wrap items-center gap-4 p-4">
              <div className="h-16 w-16 shrink-0 overflow-hidden rounded-xl bg-slate-100">
                {rule.media_thumbnail
                  // eslint-disable-next-line @next/next/no-img-element
                  ? <img src={rule.media_thumbnail} alt="" referrerPolicy="no-referrer" onError={(e) => { e.currentTarget.style.visibility = "hidden"; }} className="h-full w-full object-cover" />
                  : <span className="flex h-full w-full items-center justify-center text-xs font-medium text-slate-400">All posts</span>}
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate font-semibold text-slate-900">{rule.name || (rule.media_caption ? rule.media_caption.slice(0, 50) : "Untitled rule")}</p>
                <p className="mt-0.5 truncate text-sm text-slate-500">
                  {rule.keywords.length ? `Triggers: ${rule.keywords.join(", ")}` : "Triggers: any comment"}
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-2 text-xs font-medium">
                  {!fb && (
                    <span className={`rounded-full px-2.5 py-0.5 ${rule.require_follow ? "bg-indigo-50 text-indigo-700" : "bg-slate-100 text-slate-600"}`}>
                      Follow-gate {rule.require_follow ? "on" : "off"}
                    </span>
                  )}
                  <span className="text-slate-500">{rule.handled} comments · {rule.unlocked} unlocked</span>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button" role="switch" aria-checked={rule.enabled} onClick={() => toggle(rule)}
                  title={rule.enabled ? "Turn off" : "Turn on"}
                  className={`relative h-6 w-11 rounded-full transition ${rule.enabled ? "bg-emerald-500" : "bg-slate-300"}`}
                >
                  <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${rule.enabled ? "left-[22px]" : "left-0.5"}`} />
                </button>
                <Button variant="secondary" onClick={() => setDraft({ ...rule })}>Edit</Button>
                <Button variant="danger" onClick={() => remove(rule)}>Delete</Button>
              </div>
            </Card>
          ))}
          </div>
          <Pager page={safeRulePage} total={rules.length} onPage={setRulePage} />
        </div>
      ))}

      {tab === "activity" && (
        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="font-bold text-slate-900">Recent activity</h3>
            <Button variant="ghost" onClick={load}>Refresh</Button>
          </div>
          {events.length === 0 ? (
            <p className="text-sm text-slate-400">Comments handled by your rules will appear here.</p>
          ) : (
            <>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-xs uppercase tracking-wide text-slate-400">
                  <th className="py-2 pr-4 font-semibold">Who</th><th className="py-2 pr-4 font-semibold">Comment</th>
                  <th className="py-2 pr-4 font-semibold">Status</th><th className="py-2 font-semibold">When</th>
                </tr>
              </thead>
              <tbody>
                {pagedEvents.map((ev) => {
                  const st = EVENT_STATUS[ev.status] ?? { label: ev.status, tone: "bg-slate-100 text-slate-600" };
                  return (
                    <tr key={ev.id} className="border-b border-slate-50 align-top">
                      <td className="py-2.5 pr-4 font-medium text-slate-800">{ev.commenter_username ? `@${ev.commenter_username}` : "—"}</td>
                      <td className="max-w-xs truncate py-2.5 pr-4 text-slate-600" title={ev.comment_text}>{ev.comment_text}</td>
                      <td className="py-2.5 pr-4">
                        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${st.tone}`} title={ev.error ?? undefined}>{st.label}</span>
                      </td>
                      <td className="whitespace-nowrap py-2.5 text-slate-500">{timeAgo(ev.created_at)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
              <Pager page={safeEventPage} total={events.length} onPage={setEventPage} />
            </>
          )}
        </Card>
      )}
    </div>
  );
}

const WIZARD_STEPS = [
  { id: "post", label: "Choose post", hint: "Which reel or post should this work on?" },
  { id: "trigger", label: "Trigger words", hint: "Which comments should start it?" },
  { id: "reply", label: "Public reply", hint: "What do you reply under the comment?" },
  { id: "dm", label: "Private message", hint: "What details do you send in the DM?" },
  { id: "follow", label: "Follow & review", hint: "Ask them to follow first, then check everything." },
] as const;

const TRIGGER_SUGGESTIONS = ["price", "info", "details", "link", "interested", "book"];

function splitWords(text: string): string[] {
  return text.split(/[,\n]/).map((k) => k.trim()).filter(Boolean);
}

function RuleEditor({
  token, agent, draft, channel, onCancel, onSaved,
}: { token: string; agent: Agent; draft: Draft; channel: CommentChannel; onCancel: () => void; onSaved: () => void }) {
  const fb = channel === "messenger";
  // Facebook cannot report who follows a Page, so there is no follow gate there: the last step is just a review.
  const steps = fb
    ? WIZARD_STEPS.map((st) => (st.id === "follow" ? { ...st, label: "Review", hint: "Check everything, then save." } : st.id === "post" ? { ...st, hint: "Which post should this work on?" } : st))
    : [...WIZARD_STEPS];
  const [form, setForm] = useState<Draft>(draft);
  const [keywords, setKeywords] = useState<string[]>(draft.keywords);
  const [keywordInput, setKeywordInput] = useState("");
  const [replyText, setReplyText] = useState(draft.public_replies.join("\n"));
  const [media, setMedia] = useState<InstagramMedia[] | null>(null);
  const [mediaError, setMediaError] = useState<string | null>(null);
  const [step, setStep] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setForm((f) => ({ ...f, [key]: value }));

  useEffect(() => {
    let cancelled = false;
    listInstagramMedia(token, agent.id, channel)
      .then((m) => { if (!cancelled) setMedia(m); })
      .catch((err) => { if (!cancelled) { setMedia([]); setMediaError(err instanceof Error ? err.message : fb ? "Could not load your posts." : "Could not load your reels."); } });
    return () => { cancelled = true; };
  }, [token, agent.id, channel]);

  function pick(m: InstagramMedia | null) {
    setForm((f) => ({
      ...f,
      media_id: m?.id ?? null,
      media_permalink: m?.permalink ?? null,
      media_caption: m?.caption ?? null,
      media_thumbnail: m?.thumbnail ?? null,
      name: f.name || (m?.caption ? m.caption.split("\n")[0].replace(/[*_#`]/g, "").trim().slice(0, 60) : ""),
    }));
  }

  function addKeywords(raw: string) {
    const added = splitWords(raw).map((k) => k.toLowerCase());
    if (!added.length) return;
    setKeywords((prev) => Array.from(new Set([...prev, ...added])).slice(0, 20));
    setKeywordInput("");
  }

  const replies = replyText.split("\n").map((r) => r.trim()).filter(Boolean);
  // A word typed but not yet confirmed with Enter still counts when the person moves on or saves.
  const allKeywords = Array.from(new Set([...keywords, ...splitWords(keywordInput).map((k) => k.toLowerCase())])).slice(0, 20);

  // Only the DM text is mandatory.
  const stepError = (i: number): string | null =>
    i === 3 && !form.dm_text.trim() ? "Write the message you want to send in the DM." : null;

  function goTo(i: number) {
    if (i > step && stepError(step)) { setError(stepError(step)); return; }
    if (keywordInput.trim()) addKeywords(keywordInput);
    setError(null);
    setStep(Math.max(0, Math.min(i, steps.length - 1)));
  }

  async function save() {
    const problem = stepError(3);
    if (problem) { setError(problem); setStep(3); return; }
    setError(null);
    setSaving(true);
    const { id, ...rest } = form;
    const payload: CommentRuleInput = { ...rest, keywords: allKeywords, public_replies: replies, require_follow: fb ? false : rest.require_follow };
    try {
      if (id) await updateCommentRule(token, agent.id, id, payload, channel);
      else await createCommentRule(token, agent.id, payload, channel);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the rule.");
      setSaving(false);
    }
  }

  const last = step === steps.length - 1;
  const gate = form.require_follow && !fb;
  const firstReply = replies[0] ?? "Thanks! Check your DM 📩";
  const sampleComment = allKeywords[0] ?? "info";
  const firstDm = gate ? form.follow_prompt : form.dm_text;
  const selectedMedia = media?.find((m) => m.id === form.media_id) ?? null;

  return (
    <div className="flex flex-col gap-5">
      {/* Header + progress */}
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-slate-900">{form.id ? "Edit rule" : "New comment rule"}</h2>
            <p className="mt-0.5 text-sm text-slate-500">Step {step + 1} of {steps.length}: {steps[step].hint}</p>
          </div>
          <Button variant="ghost" onClick={onCancel} disabled={saving}>Cancel</Button>
        </div>
        <ol className={`mt-5 grid gap-2 ${steps.length === 5 ? "grid-cols-5" : "grid-cols-4"}`}>
          {steps.map((st, i) => {
            const done = i < step;
            const active = i === step;
            return (
              <li key={st.id} className="min-w-0">
                <button type="button" onClick={() => goTo(i)} className="flex w-full flex-col items-start gap-2 text-left" aria-current={active ? "step" : undefined}>
                  <span className={`h-1.5 w-full rounded-full transition ${done ? "bg-indigo-500" : active ? "bg-gradient-to-r from-indigo-500 to-fuchsia-500" : "bg-slate-200"}`} />
                  <span className="flex min-w-0 items-center gap-2">
                    <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${done ? "bg-indigo-500 text-white" : active ? "bg-indigo-600 text-white shadow shadow-indigo-500/30" : "bg-slate-100 text-slate-500"}`}>
                      {done ? "✓" : i + 1}
                    </span>
                    <span className={`hidden truncate text-xs font-semibold sm:block ${active ? "text-slate-900" : done ? "text-slate-700" : "text-slate-400"}`}>{st.label}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      </Card>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_340px]">
        {/* Current step */}
        <Card className="p-6">
          {step === 0 && (
            <div>
              <h3 className="text-base font-bold text-slate-900">{fb ? "Choose the post" : "Choose the reel or post"}</h3>
              <p className="mt-1 text-sm text-slate-500">{fb ? "Pick the post this rule is for, or use it on all your Page posts." : "Pick the reel this rule is for, or use it on all your reels and posts."}</p>
              {media === null ? (
                <div className="flex items-center gap-2 py-8 text-sm text-slate-400"><Spinner /> {fb ? "Loading your posts…" : "Loading your reels…"}</div>
              ) : (
                <>
                  {mediaError && <div className="mt-3"><FieldError>{mediaError}</FieldError></div>}
                  <button
                    type="button" onClick={() => pick(null)}
                    className={`mt-4 flex w-full items-center gap-3 rounded-xl border-2 px-4 py-3 text-left transition ${!form.media_id ? "border-indigo-500 bg-indigo-50" : "border-slate-200 hover:border-slate-300"}`}
                  >
                    <span className={`flex h-5 w-5 items-center justify-center rounded-full border-2 ${!form.media_id ? "border-indigo-600 bg-indigo-600" : "border-slate-300"}`}>
                      {!form.media_id && <span className="h-2 w-2 rounded-full bg-white" />}
                    </span>
                    <span>
                      <span className="block text-sm font-semibold text-slate-900">{fb ? "All posts" : "All reels & posts"}</span>
                      <span className="block text-xs text-slate-500">{fb ? "The rule works on every post of your Page." : "The rule works on every reel and post of your account."}</span>
                    </span>
                  </button>
                  <p className="mb-2 mt-5 text-xs font-semibold uppercase tracking-wide text-slate-400">{fb ? "Or pick one post" : "Or pick one reel"}</p>
                  <div className="grid max-h-[420px] grid-cols-3 gap-3 overflow-y-auto pr-1 sm:grid-cols-4">
                    {media.map((m) => {
                      const on = form.media_id === m.id;
                      return (
                        <button
                          key={m.id} type="button" onClick={() => pick(m)} title={m.caption}
                          className={`relative aspect-[4/5] overflow-hidden rounded-xl border-2 bg-slate-100 transition ${on ? "border-indigo-500 ring-4 ring-indigo-500/15" : "border-transparent hover:border-slate-300"}`}
                        >
                          {m.thumbnail
                            // eslint-disable-next-line @next/next/no-img-element
                            ? <img src={m.thumbnail} alt="" referrerPolicy="no-referrer" onError={(e) => { e.currentTarget.style.visibility = "hidden"; }} className="h-full w-full object-cover" />
                            : <span className="flex h-full items-center justify-center text-xs text-slate-400">No preview</span>}
                          {m.type === "REELS" && <span className="absolute left-1.5 top-1.5 rounded bg-black/65 px-1.5 py-0.5 text-[10px] font-semibold text-white">Reel</span>}
                          {on && <span className="absolute right-1.5 top-1.5 flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-xs font-bold text-white">✓</span>}
                        </button>
                      );
                    })}
                  </div>
                  {form.media_id && !selectedMedia && (
                    <p className="mt-2 text-xs text-slate-400">The selected reel is not in your latest posts, but the rule still applies to it.</p>
                  )}
                </>
              )}
              <div className="mt-6">
                <Label htmlFor="cr-name">Rule name <span className="font-normal text-slate-400">(only you see this)</span></Label>
                <Input id="cr-name" value={form.name} maxLength={120} placeholder={fb ? "Goa tour offer" : "Goa tour reel"} onChange={(e) => set("name", e.target.value)} />
              </div>
            </div>
          )}

          {step === 1 && (
            <div>
              <h3 className="text-base font-bold text-slate-900">Which comments should trigger it?</h3>
              <p className="mt-1 text-sm text-slate-500">When a comment contains any of these words, your automation starts. Leave empty to reply to every comment.</p>
              <div className="mt-4 flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-2.5 focus-within:border-indigo-500 focus-within:ring-4 focus-within:ring-indigo-500/10">
                {keywords.map((k) => (
                  <span key={k} className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-3 py-1 text-sm font-medium text-indigo-700">
                    {k}
                    <button type="button" aria-label={`Remove ${k}`} onClick={() => setKeywords((prev) => prev.filter((x) => x !== k))} className="text-indigo-400 hover:text-indigo-700">×</button>
                  </span>
                ))}
                <input
                  value={keywordInput} onChange={(e) => setKeywordInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === ",") { e.preventDefault(); addKeywords(keywordInput); }
                    else if (e.key === "Backspace" && !keywordInput && keywords.length) setKeywords((prev) => prev.slice(0, -1));
                  }}
                  onBlur={() => addKeywords(keywordInput)}
                  placeholder={keywords.length ? "Add another word…" : "Type a word and press Enter"}
                  className="min-w-[160px] flex-1 bg-transparent px-2 py-1 text-sm outline-none placeholder:text-slate-400"
                />
              </div>
              <p className="mt-2 text-xs text-slate-400">Capital letters don&apos;t matter, and a word is found inside longer comments, so “Please share the link” matches “link”.</p>
              <p className="mb-2 mt-5 text-xs font-semibold uppercase tracking-wide text-slate-400">Popular words — click to add</p>
              <div className="flex flex-wrap gap-2">
                {TRIGGER_SUGGESTIONS.filter((w) => !keywords.includes(w)).map((w) => (
                  <button key={w} type="button" onClick={() => addKeywords(w)} className="rounded-full border border-slate-200 px-3 py-1 text-sm text-slate-600 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700">+ {w}</button>
                ))}
              </div>
              {allKeywords.length === 0 && (
                <p className="mt-5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">No words added: every comment on this post will get a reply and a DM.</p>
              )}
            </div>
          )}

          {step === 2 && (
            <div>
              <h3 className="text-base font-bold text-slate-900">Reply under the comment</h3>
              <p className="mt-1 text-sm text-slate-500">This short public reply tells the person to check their messages.</p>
              <Label htmlFor="cr-replies" className="mt-4">Public reply</Label>
              <Textarea id="cr-replies" rows={4} value={replyText} onChange={(e) => setReplyText(e.target.value)} placeholder="Thanks! Check your DM 📩" />
              <p className="mt-2 text-xs text-slate-400">Write one reply per line. If you add several, one is chosen at random, so your replies don&apos;t look repeated.</p>
              <p className="mb-2 mt-5 text-xs font-semibold uppercase tracking-wide text-slate-400">Quick ideas — click to add</p>
              <div className="flex flex-wrap gap-2">
                {["Thanks! Check your DM 📩", "Sent you the details in DM 🙌", "Just messaged you! Check your inbox 💌"].map((r) => (
                  <button key={r} type="button" onClick={() => setReplyText((t) => (t.trim() ? `${t.trim()}\n${r}` : r))} className="rounded-full border border-slate-200 px-3 py-1 text-sm text-slate-600 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700">+ {r}</button>
                ))}
              </div>
            </div>
          )}

          {step === 3 && (
            <div>
              <h3 className="text-base font-bold text-slate-900">The details you send in the DM</h3>
              <p className="mt-1 text-sm text-slate-500">Write exactly what this {fb ? "post" : "reel"} promises: price, dates, what is included, and your booking link. Your AI continues the chat from here.</p>
              <Label htmlFor="cr-dm" className="mt-4">Private message</Label>
              <Textarea
                id="cr-dm" rows={9} maxLength={1000} value={form.dm_text} onChange={(e) => { set("dm_text", e.target.value); setError(null); }}
                placeholder={"Goa 4N/5D package\n₹18,000 per person · hotel, breakfast, airport pickup\nBook here: https://…"}
              />
              <p className="mt-2 flex justify-between text-xs text-slate-400">
                <span>Tip: keep it short and put your link or phone number at the end.</span>
                <span className={form.dm_text.length > 900 ? "font-semibold text-amber-600" : ""}>{form.dm_text.length}/1000</span>
              </p>
            </div>
          )}

          {step === 4 && (
            <div>
              <h3 className="text-base font-bold text-slate-900">{fb ? "Review your rule" : "Ask them to follow first?"}</h3>
              <p className="mt-1 text-sm text-slate-500">{fb ? "Check the summary below, then save. Each matching comment gets a public reply and a private message." : "Optional. When on, the details are only sent after we confirm the person follows your account."}</p>
              {!fb && <button
                type="button" role="switch" aria-checked={form.require_follow} onClick={() => set("require_follow", !form.require_follow)}
                className={`mt-4 flex w-full items-center justify-between gap-4 rounded-xl border-2 px-4 py-3.5 text-left transition ${form.require_follow ? "border-indigo-500 bg-indigo-50" : "border-slate-200 hover:border-slate-300"}`}
              >
                <span>
                  <span className="block text-sm font-semibold text-slate-900">Require a follow</span>
                  <span className="block text-xs text-slate-500">Great for growing followers with every comment.</span>
                </span>
                <span className={`relative h-6 w-11 shrink-0 rounded-full transition ${form.require_follow ? "bg-indigo-600" : "bg-slate-300"}`}>
                  <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${form.require_follow ? "left-[22px]" : "left-0.5"}`} />
                </span>
              </button>}
              {gate && (
                <div className="mt-5 grid gap-4">
                  <div>
                    <Label htmlFor="cr-fp">First DM (asks them to follow)</Label>
                    <Textarea id="cr-fp" rows={3} maxLength={1000} value={form.follow_prompt} onChange={(e) => set("follow_prompt", e.target.value)} />
                  </div>
                  <div>
                    <Label htmlFor="cr-nf">If they haven&apos;t followed yet</Label>
                    <Textarea id="cr-nf" rows={2} maxLength={1000} value={form.not_following_text} onChange={(e) => set("not_following_text", e.target.value)} />
                  </div>
                  <div className="max-w-xs">
                    <Label htmlFor="cr-btn">Button text <span className="font-normal text-slate-400">(max 20 characters)</span></Label>
                    <Input id="cr-btn" maxLength={20} value={form.button_label} onChange={(e) => set("button_label", e.target.value)} />
                  </div>
                  <p className="text-xs text-slate-400">We check up to 3 times, then stop. The person can also reply with any message instead of tapping the button.</p>
                </div>
              )}

              <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50 p-4">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Review</p>
                <dl className="mt-3 grid gap-2.5 text-sm">
                  {[
                    ["Post", selectedMedia ? (selectedMedia.caption.split("\n")[0].slice(0, 50) || "Selected reel") : form.media_id ? "Selected reel" : "All reels & posts"],
                    ["Triggers", allKeywords.length ? allKeywords.join(", ") : "Any comment"],
                    ["Public reply", firstReply],
                    ...(fb ? [] : [["Follow first", form.require_follow ? "Yes" : "No"]]),
                  ].map(([k, v]) => (
                    <div key={k} className="flex gap-3"><dt className="w-24 shrink-0 text-slate-500">{k}</dt><dd className="min-w-0 flex-1 truncate font-medium text-slate-800">{v}</dd></div>
                  ))}
                </dl>
              </div>
            </div>
          )}

          {error && <div className="mt-5"><FieldError>{error}</FieldError></div>}

          <div className="mt-6 flex items-center justify-between gap-3 border-t border-slate-100 pt-5">
            <Button variant="secondary" onClick={() => goTo(step - 1)} disabled={step === 0 || saving}>← Back</Button>
            {last
              ? <Button loading={saving} onClick={save}>Save rule</Button>
              : <Button onClick={() => goTo(step + 1)}>Next →</Button>}
          </div>
        </Card>

        {/* Live preview */}
        <div className="lg:sticky lg:top-24">
          <Card className="p-4">
            <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-slate-400">Live preview</p>
            <div className="flex flex-col gap-3 text-sm">
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs font-semibold text-slate-500">1. Customer comments</p>
                <p className="mt-1 text-slate-800">{sampleComment}</p>
                <p className="mt-2 border-l-2 border-slate-200 pl-3 text-slate-600"><span className="text-xs font-semibold text-slate-500">2. You reply:</span><br />{firstReply}</p>
              </div>
              <div className="rounded-xl bg-indigo-50 p-3">
                <p className="text-xs font-semibold text-indigo-600">3. Private DM</p>
                <p className="mt-1 whitespace-pre-wrap text-slate-800">{firstDm || "Your details will appear here."}</p>
                {gate && (
                  <span className="mt-2 inline-block rounded-full border border-indigo-300 bg-white px-3 py-1 text-xs font-semibold text-indigo-700">{form.button_label || "I'm following ✅"}</span>
                )}
              </div>
              {gate && (
                <div className="rounded-xl bg-emerald-50 p-3">
                  <p className="text-xs font-semibold text-emerald-700">4. After they follow</p>
                  <p className="mt-1 whitespace-pre-wrap text-slate-800">{form.dm_text || "Your details will appear here."}</p>
                </div>
              )}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

/** Announcement card on the Overview page: "Coming soon" until the feature is switched on for this account. */
export function CommentAutomationPromo({ enabled, hasInstagram, onOpen }: { enabled: boolean; hasInstagram: boolean; onOpen: () => void }) {
  return (
    <div className="relative overflow-hidden rounded-3xl border border-pink-200 bg-gradient-to-r from-pink-50 via-white to-indigo-50 p-5 shadow-sm sm:p-6">
      <div className="flex flex-wrap items-center gap-4">
        <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-pink-500 to-fuchsia-600 text-white shadow-lg shadow-pink-500/25">
          <svg className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}><path strokeLinecap="round" strokeLinejoin="round" d="M7 8h10M7 12h6m-6 8l-3 1.5V6a2 2 0 012-2h12a2 2 0 012 2v10a2 2 0 01-2 2H7z" /></svg>
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-bold text-slate-900">Comment-to-DM for Instagram &amp; Facebook</h3>
            <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide ${enabled ? "bg-emerald-100 text-emerald-700" : "bg-fuchsia-100 text-fuchsia-700"}`}>{enabled ? "New" : "Coming soon"}</span>
          </div>
          <p className="mt-0.5 text-sm text-slate-500">
            {enabled
              ? "Reply to comments on your reels and posts and send the details privately. Instagram also supports an optional follow-first step."
              : "Soon your AI will reply to comments on your reels and posts and send people the details in a private message. We will switch it on for you as soon as Meta approves it."}
          </p>
        </div>
        {hasInstagram && <Button variant="secondary" onClick={onOpen}>{enabled ? "Set it up" : "Open Instagram"}</Button>}
      </div>
    </div>
  );
}
