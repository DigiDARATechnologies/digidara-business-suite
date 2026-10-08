import { Agent } from "./agents";

export const CHANNEL_NAME: Record<string, string> = {
  website: "Website",
  whatsapp: "WhatsApp",
  messenger: "Messenger",
  instagram: "Instagram",
};

/** Same text the backend uses when the owner leaves the away message empty. */
export const DEFAULT_AWAY_MESSAGE =
  "Thanks for reaching out! Our assistant is taking a short break right now. Please contact us directly and our team will get back to you as soon as possible.";

export type AgentStatus = { label: string; badge: string; message: string; pulse: boolean };

/** What an agent card says. "Running" only once setup is finished AND the channel is linked. */
export function agentStatus(agent: Agent): AgentStatus {
  const channel = CHANNEL_NAME[agent.channel] ?? agent.channel;
  if (agent.paused) {
    return {
      label: "Paused",
      badge: "border-slate-300 bg-slate-100 text-slate-600",
      message: `Your ${channel} agent is paused. Customers see your away message and no AI replies are sent. Resume it any time.`,
      pulse: false,
    };
  }
  if (!agent.setup_completed) {
    return {
      label: "Setup in progress",
      badge: "border-amber-200 bg-amber-50 text-amber-700",
      message: `Complete the remaining steps to activate your ${channel} AI agent. It is not answering customers yet.`,
      pulse: false,
    };
  }
  if (!agent.channel_connected) {
    return {
      label: "Not connected",
      badge: "border-sky-200 bg-sky-50 text-sky-700",
      message: `Setup is done. Connect your ${channel} account to start answering customers.`,
      pulse: false,
    };
  }
  return {
    label: "Agent running",
    badge: "border-emerald-200 bg-emerald-50 text-emerald-700",
    message:
      agent.channel === "website"
        ? "Your Website AI agent is running and ready to chat with visitors."
        : `Your ${channel} AI agent is running and replying to customers.`,
    pulse: true,
  };
}

/** Checklist items that are not done yet, in wizard order. */
export function missingSteps(agent: Agent) {
  return (agent.setup_checklist ?? []).filter((i) => !i.done);
}

/** True when the agent is not set up, not linked, or has unfinished checklist items. */
export function needsAttention(agent: Agent): boolean {
  return !agent.setup_completed || !agent.channel_connected || missingSteps(agent).length > 0;
}
