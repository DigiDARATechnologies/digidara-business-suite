"use client";

import { Agent } from "../lib/agents";
import { agentStatus, CHANNEL_NAME, missingSteps } from "../lib/agentStatus";
import { ChannelIcon } from "./ui";

// Full class names so Tailwind keeps them.
const BANNER: Record<string, string> = {
  website: "from-indigo-500 via-violet-500 to-fuchsia-500",
  whatsapp: "from-emerald-500 via-emerald-600 to-teal-600",
  messenger: "from-blue-500 via-blue-600 to-indigo-600",
  instagram: "from-fuchsia-600 via-pink-500 to-orange-400",
};

const BAR: Record<string, string> = {
  website: "from-indigo-500 to-fuchsia-500",
  whatsapp: "from-emerald-500 to-teal-500",
  messenger: "from-blue-500 to-indigo-500",
  instagram: "from-fuchsia-500 to-orange-400",
};

/** One agent on the dashboard: channel-coloured banner, live status, setup progress and what is still missing. */
export default function AgentCard({
  agent,
  tokens,
  isSelected,
  onToggle,
  onOpenStep,
  onCopyEmbed,
  canCopyEmbed,
  copied,
  onTogglePause,
  onEditAwayMessage,
  pauseBusy,
}: {
  agent: Agent;
  tokens: string;
  isSelected: boolean;
  onToggle: () => void;
  onOpenStep: (stepId: string) => void;
  onCopyEmbed?: () => void;
  canCopyEmbed?: boolean;
  copied?: boolean;
  onTogglePause?: () => void;
  onEditAwayMessage?: () => void;
  pauseBusy?: boolean;
}) {
  const st = agentStatus(agent);
  const checklist = agent.setup_checklist ?? [];
  const missing = missingSteps(agent);
  const done = checklist.length - missing.length;
  const pct = checklist.length ? Math.round((done / checklist.length) * 100) : 0;
  const channelName = CHANNEL_NAME[agent.channel] ?? agent.channel;
  // Only agents that can actually answer customers (or are already paused) get the switch.
  const canPause = Boolean(onTogglePause) && ((agent.setup_completed && agent.channel_connected) || agent.paused);

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={onToggle}
      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onToggle(); } }}
      className={`group relative flex cursor-pointer flex-col overflow-hidden rounded-2xl border bg-white text-left shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:shadow-xl focus:outline-none focus-visible:ring-4 focus-visible:ring-indigo-500/30 ${
        isSelected ? "border-indigo-300 ring-2 ring-indigo-400/40 shadow-lg shadow-indigo-500/10" : "border-slate-200 hover:border-slate-300"
      }`}
    >
      {/* Banner */}
      <div className={`relative h-24 bg-gradient-to-br ${BANNER[agent.channel] ?? BANNER.website} ${agent.paused ? "saturate-0 opacity-70" : ""}`}>
        <div aria-hidden className="pointer-events-none absolute -right-8 -top-10 h-36 w-36 rounded-full bg-white/15 blur-xl" />
        <div aria-hidden className="pointer-events-none absolute -bottom-12 left-1/3 h-28 w-28 rounded-full bg-black/10 blur-2xl" />
        <span className="absolute left-4 top-4 inline-flex items-center gap-1.5 rounded-full bg-white/20 px-2.5 py-1 text-[11px] font-semibold text-white ring-1 ring-white/30 backdrop-blur">
          <ChannelIcon channel={agent.channel} className="h-3.5 w-3.5" />
          {channelName}
        </span>
        <span className={`absolute right-4 top-4 inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider shadow-sm ${st.badge}`}>
          {st.pulse && (
            <span className="relative flex h-1.5 w-1.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-500 opacity-60" />
              <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-500" />
            </span>
          )}
          {st.label}
        </span>
      </div>

      <div className="flex flex-1 flex-col gap-4 px-5 pb-5">
        {/* Avatar + name */}
        <div className="flex items-start gap-3">
          <span
            className="relative z-10 -mt-8 flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl text-2xl font-black text-white shadow-lg ring-4 ring-white"
            style={{ background: `linear-gradient(135deg, ${agent.brand_color || "#4f46e5"}, ${agent.brand_color || "#7c3aed"})` }}
          >
            {agent.avatar_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={agent.avatar_url} alt="" className="h-full w-full rounded-2xl object-cover" />
            ) : (
              agent.name.trim().charAt(0).toUpperCase()
            )}
          </span>
          <div className="min-w-0 pt-2">
            <p className="truncate text-base font-bold text-slate-900">{agent.name.trim()}</p>
            <p className="text-xs text-slate-500">{agent.tone} tone</p>
          </div>
        </div>

        <p className="text-sm leading-6 text-slate-600">{st.message}</p>

        {/* Pause / resume */}
        {canPause && (
          <div
            className={`rounded-xl border px-3.5 py-3 ${agent.paused ? "border-slate-200 bg-slate-50" : "border-emerald-100 bg-emerald-50/50"}`}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-3">
              <div className="min-w-0">
                <p className={`text-xs font-bold ${agent.paused ? "text-slate-600" : "text-emerald-700"}`}>
                  {agent.paused ? "Agent is paused" : "Agent is active"}
                </p>
                <p className="text-[11px] text-slate-500">{agent.paused ? "Turn on to resume replying" : "Turn off to pause replies"}</p>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={!agent.paused}
                aria-label={agent.paused ? "Resume agent" : "Pause agent"}
                disabled={pauseBusy}
                onClick={(e) => { e.stopPropagation(); onTogglePause?.(); }}
                className={`relative inline-flex h-7 w-12 shrink-0 items-center rounded-full transition-colors focus:outline-none focus-visible:ring-4 focus-visible:ring-emerald-500/30 disabled:opacity-60 ${
                  agent.paused ? "bg-slate-300" : "bg-emerald-500"
                }`}
              >
                <span className={`inline-block h-5 w-5 rounded-full bg-white shadow transition-transform ${agent.paused ? "translate-x-1" : "translate-x-6"}`} />
              </button>
            </div>
            {agent.paused && (
              <div className="mt-3 border-t border-slate-200 pt-2.5">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Customers see</p>
                <p className="mt-1 line-clamp-3 text-xs leading-5 text-slate-600">
                  {agent.paused_message || "The default away message."}
                </p>
                {onEditAwayMessage && (
                  <button
                    type="button"
                    onClick={(e) => { e.stopPropagation(); onEditAwayMessage(); }}
                    className="mt-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-800"
                  >
                    Edit message
                  </button>
                )}
              </div>
            )}
          </div>
        )}

        {/* Setup progress */}
        {checklist.length > 0 && (
          missing.length === 0 ? (
            <p className="flex items-center gap-2 rounded-xl bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-700">
              <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
                <path fillRule="evenodd" d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z" clipRule="evenodd" />
              </svg>
              Everything is set up
            </p>
          ) : (
            <div className="rounded-xl border border-amber-100 bg-amber-50/60 p-3">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-amber-800">
                  {missing.length} {missing.length === 1 ? "step" : "steps"} left
                </span>
                <span className="font-semibold tabular-nums text-slate-500">{done}/{checklist.length} done</span>
              </div>
              <span className="mt-2 block h-1.5 overflow-hidden rounded-full bg-amber-100">
                <span className={`block h-full rounded-full bg-gradient-to-r ${BAR[agent.channel] ?? BAR.website}`} style={{ width: `${Math.max(pct, 4)}%` }} />
              </span>
              <ul className="mt-3 flex flex-col gap-1.5">
                {missing.slice(0, 3).map((item) => (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={(e) => { e.stopPropagation(); onOpenStep(item.id); }}
                      className="flex w-full items-center justify-between gap-2 rounded-lg bg-white px-3 py-1.5 text-left text-xs font-medium text-slate-700 ring-1 ring-amber-100 transition hover:bg-amber-50 hover:text-slate-900"
                    >
                      <span className="flex items-center gap-2">
                        <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
                        {item.action}
                      </span>
                      <span className="text-indigo-500">→</span>
                    </button>
                  </li>
                ))}
                {missing.length > 3 && <li className="px-1 text-[11px] text-slate-400">+ {missing.length - 3} more</li>}
              </ul>
            </div>
          )
        )}

        {/* Footer */}
        <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
          <button
            type="button"
            onClick={(e) => { e.stopPropagation(); onToggle(); }}
            className={`rounded-lg px-4 py-2 text-xs font-semibold transition ${
              isSelected
                ? "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                : "bg-gradient-to-r from-indigo-500 to-fuchsia-600 text-white shadow-md shadow-indigo-500/25 hover:-translate-y-px"
            }`}
          >
            {isSelected ? "Close" : agent.setup_completed ? "Edit agent" : "Continue setup →"}
          </button>
          {agent.channel === "website" && onCopyEmbed && (
            <button
              type="button"
              disabled={!canCopyEmbed}
              onClick={(e) => { e.stopPropagation(); onCopyEmbed(); }}
              title="Copy the script tag to paste into your website"
              className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {copied ? "✓ Copied" : "Copy embed code"}
            </button>
          )}
          <span className="ml-auto text-[11px] text-slate-400">{tokens} tokens this month</span>
        </div>
      </div>
    </div>
  );
}
