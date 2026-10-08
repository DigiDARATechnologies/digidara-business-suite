"use client";

import { Agent } from "../lib/agents";
import { CHANNEL_NAME, missingSteps, needsAttention } from "../lib/agentStatus";
import { ChannelIcon } from "./ui";

/** Overview banner: which agents still need something, and a one-click way to fix each. */
export default function SetupAttention({ agents, onContinue }: { agents: Agent[]; onContinue: (agent: Agent, stepId: string | undefined) => void }) {
  const pending = agents.filter(needsAttention);
  if (pending.length === 0) return null;

  return (
    <section className="overflow-hidden rounded-2xl border border-amber-200 bg-gradient-to-br from-amber-50 to-orange-50 shadow-sm dark:border-amber-500/30 dark:from-amber-500/10 dark:to-orange-500/5">
      <div className="flex items-start gap-3 border-b border-amber-100 px-5 py-4">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-500 text-white shadow-md shadow-amber-500/30">
          <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 9v4m0 4h.01M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z" />
          </svg>
        </span>
        <div>
          <h2 className="text-sm font-bold text-amber-900 dark:text-amber-200">
            {pending.length === 1 ? "1 agent needs your attention" : `${pending.length} agents need your attention`}
          </h2>
          <p className="text-xs text-amber-800/80 dark:text-amber-200/75">Finish the steps below so your agents can start answering customers.</p>
        </div>
      </div>
      <ul className="divide-y divide-amber-100 dark:divide-amber-500/20">
        {pending.map((agent) => {
          const missing = missingSteps(agent);
          const channel = CHANNEL_NAME[agent.channel] ?? agent.channel;
          const detail = missing.length
            ? `${missing.length} ${missing.length === 1 ? "step" : "steps"} left: ${missing.map((m) => m.label).join(" · ")}`
            : !agent.setup_completed
              ? "Setup has not been marked finished yet"
              : `Connect your ${channel} account`;
          return (
            <li key={agent.id} className="flex flex-wrap items-center gap-3 px-5 py-3.5">
              <ChannelIcon channel={agent.channel} className="h-8 w-8" />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">{channel} agent · {agent.name.trim()}</p>
                <p className="truncate text-xs text-slate-600 dark:text-slate-300">{detail}</p>
              </div>
              <button
                type="button"
                onClick={() => onContinue(agent, missing[0]?.id)}
                className="rounded-lg bg-gradient-to-r from-indigo-500 to-fuchsia-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-indigo-500/25 transition hover:-translate-y-px"
              >
                Continue setup →
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
