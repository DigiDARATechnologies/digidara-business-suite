"use client";

import { useCallback, useEffect, useState } from "react";
import type { Agent } from "../../lib/agents";
import { getInstagramConnection } from "../../lib/instagram";
import {
  CommentEvent, CommentRule, CommentRuleInput, EVENT_STATUS, InstagramMedia, createCommentRule, deleteCommentRule, emptyRule,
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
          Soon your AI will answer comments on your reels and posts, and send each person the right details in a private message. We are finishing Instagram&apos;s approval for this feature and will switch it on for your account as soon as it is ready.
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

export default function InstagramCommentAutomation({ token, agent }: { token: string; agent: Agent }) {
  const [connected, setConnected] = useState<boolean | null>(null);
  const [rules, setRules] = useState<CommentRule[] | null>(null);
  const [events, setEvents] = useState<CommentEvent[]>([]);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [conn, r, e] = await Promise.all([
        getInstagramConnection(token, agent.id), listCommentRules(token, agent.id), listCommentEvents(token, agent.id),
      ]);
      setConnected(conn.connected);
      setRules(r);
      setEvents(e);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load comment automation.");
      setRules((prev) => prev ?? []);
    }
  }, [token, agent.id]);

  useEffect(() => { load(); }, [load]);

  async function toggle(rule: CommentRule) {
    try {
      const { id, handled, unlocked, created_at, ...input } = rule;
      void id; void handled; void unlocked; void created_at;
      await updateCommentRule(token, agent.id, rule.id, { ...input, enabled: !rule.enabled });
      await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Could not update the rule."); }
  }

  async function remove(rule: CommentRule) {
    if (!window.confirm(`Delete the rule “${rule.name || "Untitled"}”?`)) return;
    try { await deleteCommentRule(token, agent.id, rule.id); await load(); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not delete the rule."); }
  }

  if (draft) {
    return (
      <RuleEditor
        token={token} agent={agent} draft={draft}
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
            <h2 className="font-bold text-slate-900">Comment automation</h2>
            <p className="mt-1 max-w-xl text-sm text-slate-500">
              When someone comments on a reel or post, reply under the comment and send them a private DM with the details you wrote for that reel.
            </p>
          </div>
          <Button disabled={connected === false} onClick={() => setDraft(emptyRule())}>+ New rule</Button>
        </div>
        {connected === false && (
          <p className="mt-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            Instagram is not connected yet. Open the <b>DM Automation</b> tab and connect your account first. If you connected before this feature
            existed, disconnect and connect again so Instagram can grant comment access.
          </p>
        )}
        {error && <div className="mt-4"><FieldError>{error}</FieldError></div>}
      </Card>

      {rules === null ? (
        <div className="flex justify-center py-10 text-slate-400"><Spinner className="h-6 w-6" /></div>
      ) : rules.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
          <p className="font-semibold text-slate-900">No comment rules yet</p>
          <p className="mx-auto mt-1 max-w-md text-sm text-slate-500">
            Create a rule for a reel: pick the reel, add trigger words like “goa” or “info”, and write the details to send.
          </p>
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {rules.map((rule) => (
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
                  <span className={`rounded-full px-2.5 py-0.5 ${rule.require_follow ? "bg-indigo-50 text-indigo-700" : "bg-slate-100 text-slate-600"}`}>
                    Follow-gate {rule.require_follow ? "on" : "off"}
                  </span>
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
      )}

      <Card className="p-5">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="font-bold text-slate-900">Recent activity</h3>
          <Button variant="ghost" onClick={load}>Refresh</Button>
        </div>
        {events.length === 0 ? (
          <p className="text-sm text-slate-400">Comments handled by your rules will appear here.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-xs uppercase tracking-wide text-slate-400">
                  <th className="py-2 pr-4 font-semibold">Who</th><th className="py-2 pr-4 font-semibold">Comment</th>
                  <th className="py-2 pr-4 font-semibold">Status</th><th className="py-2 font-semibold">When</th>
                </tr>
              </thead>
              <tbody>
                {events.map((ev) => {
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
        )}
      </Card>
    </div>
  );
}

function RuleEditor({
  token, agent, draft, onCancel, onSaved,
}: { token: string; agent: Agent; draft: Draft; onCancel: () => void; onSaved: () => void }) {
  const [form, setForm] = useState<Draft>(draft);
  const [keywordText, setKeywordText] = useState(draft.keywords.join(", "));
  const [replyText, setReplyText] = useState(draft.public_replies.join("\n"));
  const [media, setMedia] = useState<InstagramMedia[] | null>(null);
  const [mediaError, setMediaError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setForm((f) => ({ ...f, [key]: value }));

  useEffect(() => {
    let cancelled = false;
    listInstagramMedia(token, agent.id)
      .then((m) => { if (!cancelled) setMedia(m); })
      .catch((err) => { if (!cancelled) { setMedia([]); setMediaError(err instanceof Error ? err.message : "Could not load your reels."); } });
    return () => { cancelled = true; };
  }, [token, agent.id]);

  function pick(m: InstagramMedia | null) {
    setForm((f) => ({
      ...f,
      media_id: m?.id ?? null,
      media_permalink: m?.permalink ?? null,
      media_caption: m?.caption ?? null,
      media_thumbnail: m?.thumbnail ?? null,
      name: f.name || (m?.caption ? m.caption.split("\n")[0].slice(0, 60) : ""),
    }));
  }

  async function save() {
    setError(null);
    if (!form.dm_text.trim()) { setError("Write the DM message that gets sent to the commenter."); return; }
    setSaving(true);
    const { id, ...rest } = form;
    const payload: CommentRuleInput = {
      ...rest,
      keywords: keywordText.split(/[,\n]/).map((k) => k.trim()).filter(Boolean),
      public_replies: replyText.split("\n").map((r) => r.trim()).filter(Boolean),
    };
    try {
      if (id) await updateCommentRule(token, agent.id, id, payload);
      else await createCommentRule(token, agent.id, payload);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save the rule.");
      setSaving(false);
    }
  }

  const firstReply = replyText.split("\n").map((r) => r.trim()).find(Boolean) ?? "Thanks! Check your DM 📩";
  const keywordPreview = keywordText.split(/[,\n]/).map((k) => k.trim()).filter(Boolean)[0] ?? "info";
  const firstDm = form.require_follow ? form.follow_prompt : form.dm_text;

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="flex flex-col gap-5">
        <Card className="p-5">
          <h2 className="font-bold text-slate-900">{form.id ? "Edit rule" : "New comment rule"}</h2>

          <div className="mt-5">
            <Label>1. Which reel or post?</Label>
            {media === null ? (
              <div className="flex items-center gap-2 py-4 text-sm text-slate-400"><Spinner /> Loading your reels…</div>
            ) : (
              <>
                {mediaError && <FieldError>{mediaError}</FieldError>}
                <div className="mt-2 grid grid-cols-3 gap-2 sm:grid-cols-4 md:grid-cols-5">
                  <button
                    type="button" onClick={() => pick(null)}
                    className={`flex aspect-square items-center justify-center rounded-xl border-2 p-2 text-center text-xs font-semibold ${!form.media_id ? "border-indigo-500 bg-indigo-50 text-indigo-700" : "border-slate-200 text-slate-500 hover:border-slate-300"}`}
                  >
                    All reels &amp; posts
                  </button>
                  {media.map((m) => (
                    <button
                      key={m.id} type="button" onClick={() => pick(m)} title={m.caption}
                      className={`relative aspect-square overflow-hidden rounded-xl border-2 bg-slate-100 ${form.media_id === m.id ? "border-indigo-500" : "border-transparent hover:border-slate-300"}`}
                    >
                      {m.thumbnail
                        // eslint-disable-next-line @next/next/no-img-element
                        ? <img src={m.thumbnail} alt="" referrerPolicy="no-referrer" onError={(e) => { e.currentTarget.style.visibility = "hidden"; }} className="h-full w-full object-cover" />
                        : <span className="flex h-full items-center justify-center text-xs text-slate-400">No preview</span>}
                      {m.type === "REELS" && <span className="absolute left-1 top-1 rounded bg-black/60 px-1.5 text-[10px] font-semibold text-white">Reel</span>}
                    </button>
                  ))}
                </div>
                {form.media_id && !media.some((m) => m.id === form.media_id) && (
                  <p className="mt-2 text-xs text-slate-400">The selected reel is not in your latest posts, but the rule still applies to it.</p>
                )}
              </>
            )}
          </div>

          <div className="mt-5 grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="cr-name">Rule name (only you see this)</Label>
              <Input id="cr-name" value={form.name} maxLength={120} placeholder="Goa tour reel" onChange={(e) => set("name", e.target.value)} />
            </div>
            <div>
              <Label htmlFor="cr-keywords">2. Trigger words</Label>
              <Input id="cr-keywords" value={keywordText} placeholder="goa, info, price — empty = any comment" onChange={(e) => setKeywordText(e.target.value)} />
              <p className="mt-1 text-xs text-slate-400">Separate with commas. A comment containing any of them triggers the rule.</p>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div>
            <Label htmlFor="cr-replies">3. Public reply under the comment</Label>
            <Textarea id="cr-replies" rows={3} value={replyText} onChange={(e) => setReplyText(e.target.value)} placeholder="Thanks! Check your DM 📩" />
            <p className="mt-1 text-xs text-slate-400">One reply per line. If you add several, one is picked at random so replies do not look repeated.</p>
          </div>
          <div className="mt-5">
            <Label htmlFor="cr-dm">4. Details sent in the private DM</Label>
            <Textarea
              id="cr-dm" rows={6} maxLength={1000} value={form.dm_text} onChange={(e) => set("dm_text", e.target.value)}
              placeholder={"Goa 4N/5D package\n₹18,000 per person · hotel, breakfast, airport pickup\nBook here: https://…"}
            />
            <p className="mt-1 flex justify-between text-xs text-slate-400">
              <span>Write exactly what this reel promises: price, dates, inclusions, booking link. The AI continues the chat from this.</span>
              <span>{form.dm_text.length}/1000</span>
            </p>
          </div>
        </Card>

        <Card className="p-5">
          <label className="flex cursor-pointer items-start gap-3">
            <input type="checkbox" className="mt-1 h-4 w-4 accent-indigo-600" checked={form.require_follow} onChange={(e) => set("require_follow", e.target.checked)} />
            <span>
              <span className="block text-sm font-semibold text-slate-900">5. Ask them to follow first</span>
              <span className="block text-sm text-slate-500">The details are only sent after we confirm they follow your account.</span>
            </span>
          </label>
          {form.require_follow && (
            <div className="mt-4 grid gap-4">
              <div>
                <Label htmlFor="cr-fp">First DM (asks them to follow)</Label>
                <Textarea id="cr-fp" rows={3} maxLength={1000} value={form.follow_prompt} onChange={(e) => set("follow_prompt", e.target.value)} />
              </div>
              <div>
                <Label htmlFor="cr-nf">If they have not followed yet</Label>
                <Textarea id="cr-nf" rows={2} maxLength={1000} value={form.not_following_text} onChange={(e) => set("not_following_text", e.target.value)} />
              </div>
              <div className="max-w-xs">
                <Label htmlFor="cr-btn">Button text (max 20 characters)</Label>
                <Input id="cr-btn" maxLength={20} value={form.button_label} onChange={(e) => set("button_label", e.target.value)} />
              </div>
              <p className="text-xs text-slate-400">We ask up to 3 times, then stop. They can also just reply with any message instead of tapping the button.</p>
            </div>
          )}
        </Card>

        {error && <FieldError>{error}</FieldError>}
        <div className="flex gap-3">
          <Button loading={saving} onClick={save}>Save rule</Button>
          <Button variant="secondary" onClick={onCancel} disabled={saving}>Cancel</Button>
        </div>
      </div>

      <div className="lg:sticky lg:top-24 lg:self-start">
        <Card className="p-4">
          <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-slate-400">Preview</p>
          <div className="flex flex-col gap-3 text-sm">
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-xs font-semibold text-slate-500">Customer comments</p>
              <p className="mt-1 text-slate-800">{keywordPreview}</p>
              <p className="mt-2 border-l-2 border-slate-200 pl-3 text-slate-600"><span className="text-xs font-semibold text-slate-500">You reply:</span><br />{firstReply}</p>
            </div>
            <div className="rounded-xl bg-indigo-50 p-3">
              <p className="text-xs font-semibold text-indigo-600">Private DM</p>
              <p className="mt-1 whitespace-pre-wrap text-slate-800">{firstDm || "Your details will appear here."}</p>
              {form.require_follow && (
                <span className="mt-2 inline-block rounded-full border border-indigo-300 bg-white px-3 py-1 text-xs font-semibold text-indigo-700">{form.button_label || "I'm following ✅"}</span>
              )}
            </div>
            {form.require_follow && (
              <div className="rounded-xl bg-emerald-50 p-3">
                <p className="text-xs font-semibold text-emerald-700">After they follow</p>
                <p className="mt-1 whitespace-pre-wrap text-slate-800">{form.dm_text || "Your details will appear here."}</p>
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
