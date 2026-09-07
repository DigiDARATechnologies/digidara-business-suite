export type AgentUsage = {
  agent_id: string;
  agent_name: string;
  tokens_this_month: number;
};

export type UsageSummary = {
  agents: AgentUsage[];
  total_tokens_this_month: number;
};

function apiUrl(path: string): string {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  return `${base}${path}`;
}

export async function fetchUsageSummary(token: string): Promise<UsageSummary> {
  const res = await fetch(apiUrl("/api/usage/summary"), {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to load usage");
  return res.json();
}

export function formatTokens(n: number): string {
  return n.toLocaleString();
}
