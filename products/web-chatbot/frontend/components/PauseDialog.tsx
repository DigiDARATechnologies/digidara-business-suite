"use client";

import { useEffect, useState } from "react";
import { Agent } from "../lib/agents";
import { CHANNEL_NAME, DEFAULT_AWAY_MESSAGE } from "../lib/agentStatus";
import { Button, FieldError, Spinner } from "./ui";

const MAX = 600;

const BEHAVIOUR: Record<string, string> = {
  website: "The chat window shows your message and visitors can't type until you resume.",
  whatsapp: "A customer's first message gets your message once, then the chat stays quiet.",
  messenger: "A customer's first message gets your message once, then the chat stays quiet.",
  instagram: "A customer's first message gets your message once, then the chat stays quiet.",
};

/** Asks the owner what customers should be told while the agent is paused (e.g. a phone number to call). */
export default function PauseDialog({
  agent,
  mode,
  busy,
  error,
  onCancel,
  onConfirm,
}: {
  agent: Agent;
  /** "pause" = switching the agent off now; "edit" = only changing the message of an already paused agent. */
  mode: "pause" | "edit";
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onConfirm: (message: string | null) => void;
}) {
  const [text, setText] = useState(agent.paused_message ?? "");
  const channel = CHANNEL_NAME[agent.channel] ?? agent.channel;

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape" && !busy) onCancel();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [busy, onCancel]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="pause-title"
      onClick={() => !busy && onCancel()}
    >
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-slate-600">
            <svg className="h-6 w-6" viewBox="0 0 20 20" fill="currentColor">
              <path d="M5.75 3a.75.75 0 00-.75.75v12.5c0 .414.336.75.75.75h1.5a.75.75 0 00.75-.75V3.75A.75.75 0 007.25 3h-1.5zM12.75 3a.75.75 0 00-.75.75v12.5c0 .414.336.75.75.75h1.5a.75.75 0 00.75-.75V3.75a.75.75 0 00-.75-.75h-1.5z" />
            </svg>
          </span>
          <div>
            <h3 id="pause-title" className="text-lg font-bold text-slate-900">
              {mode === "pause" ? `Pause your ${channel} agent?` : "Edit your away message"}
            </h3>
            <p className="mt-1 text-sm leading-6 text-slate-500">
              While paused, <strong className="text-slate-700">no AI replies are sent and no tokens are used</strong>. Messages are still saved so you can
              follow up from the Leads tab.
            </p>
          </div>
        </div>

        <div className="mt-5">
          <label htmlFor="away-message" className="mb-1.5 block text-sm font-semibold text-slate-800">
            What should customers see?
          </label>
          <textarea
            id="away-message"
            rows={4}
            maxLength={MAX}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="e.g. Thanks for your message! Our assistant is offline right now. Please call us on +91 98765 43210 (Mon–Sat, 9am–6pm) and we'll help you."
            className="w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10"
          />
          <div className="mt-1.5 flex items-center justify-between text-xs text-slate-400">
            <span>Add the phone number or email customers should use.</span>
            <span className="tabular-nums">{text.length}/{MAX}</span>
          </div>
          {!text.trim() && (
            <p className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-xs leading-5 text-slate-500">
              Left empty, customers see: “{DEFAULT_AWAY_MESSAGE}”
            </p>
          )}
        </div>

        <div className="mt-4 rounded-xl border border-indigo-100 bg-indigo-50/60 px-4 py-3 text-xs leading-5 text-indigo-900">
          <strong>On {channel}:</strong> {BEHAVIOUR[agent.channel] ?? BEHAVIOUR.website}
        </div>

        <FieldError>{error}</FieldError>

        <div className="mt-6 flex justify-end gap-3">
          <Button variant="secondary" onClick={onCancel} disabled={busy}>Cancel</Button>
          <Button onClick={() => onConfirm(text.trim() || null)} disabled={busy}>
            {busy && <Spinner />}
            {mode === "pause" ? "Pause agent" : "Save message"}
          </Button>
        </div>
      </div>
    </div>
  );
}
