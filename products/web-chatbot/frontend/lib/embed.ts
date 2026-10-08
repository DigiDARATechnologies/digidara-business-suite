import type { Agent } from "./agents";

/** The <script> tag a business pastes into its website to show the chat
 *  widget. Shared by the "Go live" step and the Copy button on agent cards so
 *  both always produce the same snippet. */
export function buildEmbedSnippet(agent: Agent, widgetKey: string | null): string {
  if (!widgetKey) return "Loading…";
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  const widgetSrc = typeof window !== "undefined" ? `${window.location.origin}/widget.js` : "/widget.js";
  const colorAttr = agent.brand_color ? `\n  data-color="${agent.brand_color}"` : "";
  const welcomeAttr = agent.welcome_message ? `\n  data-welcome="${agent.welcome_message.replace(/"/g, "&quot;")}"` : "";
  return `<script\n  src="${widgetSrc}"\n  data-agent-id="${agent.id}"\n  data-widget-key="${widgetKey}"\n  data-api-url="${apiUrl}"\n  data-bot-name="${agent.name}"${colorAttr}${welcomeAttr}\n  async\n></script>`;
}
