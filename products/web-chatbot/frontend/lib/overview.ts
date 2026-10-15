export type DayPoint = { date: string; tokens: number; conversations: number; leads: number };

export type AgentStats = {
  agent_id: string;
  agent_name: string;
  channel: string;
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  ai_replies: number;
  conversations: number;
  messages: number;
  leads: number;
};

export type CountItem = { key: string; count: number };

export type RecentLead = {
  id: string;
  name: string | null;
  channel: string;
  stage: string;
  lead_score: string | null;
  created_at: string;
};

export type Overview = {
  days: number;
  balance_tokens: number;
  unlimited?: boolean;
  trial_tokens: number;
  tokens_used: number;
  tokens_used_prev: number;
  input_tokens: number;
  output_tokens: number;
  ai_replies: number;
  conversations: number;
  conversations_prev: number;
  messages: number;
  leads: number;
  leads_prev: number;
  hot_leads: number;
  won_leads: number;
  conversion_rate: number;
  avg_tokens_per_reply: number;
  days_of_credit_left: number | null;
  series: DayPoint[];
  agents: AgentStats[];
  leads_by_stage: CountItem[];
  leads_by_score: CountItem[];
  conversations_by_channel: CountItem[];
  recent_leads: RecentLead[];
};

export async function fetchOverview(token: string, days: number): Promise<Overview> {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  const res = await fetch(`${base}/api/dashboard/overview?days=${days}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Failed to load dashboard");
  return res.json();
}
