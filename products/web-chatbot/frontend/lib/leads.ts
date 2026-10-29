export type Lead = {
  id: string;
  conversation_id: string;
  name: string | null;
  email: string | null;
  phone: string | null;
  custom_fields: Record<string, string> | null;
  stage: string;
  channel: string;
  lead_score: "Hot" | "Warm" | "Cold" | null;
  lead_score_reason: string | null;
  conversation_summary: string | null;
  created_at: string;
};

function apiUrl(path: string): string {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  return `${base}${path}`;
}

export async function listLeads(token: string, limit: number = 20): Promise<Lead[]> {
  const res = await fetch(apiUrl(`/api/leads?limit=${limit}`), {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Could not load leads.");
  return res.json();
}

export type LeadPage = { items: Lead[]; total: number; counts: { Hot: number; Warm: number; Cold: number; All: number } };

/** One server-filtered page of leads (newest first) plus the Hot/Warm/Cold counts. */
export async function listLeadsPage(
  token: string,
  opts: { limit?: number; offset?: number; score?: string; channel?: string } = {},
): Promise<LeadPage> {
  const q = new URLSearchParams({ limit: String(opts.limit ?? 20), offset: String(opts.offset ?? 0) });
  if (opts.score && opts.score !== "All") q.set("score", opts.score);
  if (opts.channel && opts.channel !== "All") q.set("channel", opts.channel);
  const res = await fetch(apiUrl(`/api/leads/page?${q}`), { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error("Could not load leads.");
  return res.json();
}

export type LeadUpdateInput = Partial<Pick<Lead, "name" | "email" | "phone" | "stage" | "lead_score">>;

export async function updateLead(token: string, leadId: string, input: LeadUpdateInput): Promise<Lead> {
  const res = await fetch(apiUrl(`/api/leads/${leadId}`), {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(input),
  });
  if (!res.ok) {
    const detail = await res.json().catch(() => null);
    throw new Error((detail && typeof detail.detail === "string" && detail.detail) || "Could not update lead.");
  }
  return res.json();
}

/** (Re)write the AI summary of a lead's conversation. */
export async function generateLeadSummary(token: string, leadId: string): Promise<Lead> {
  const res = await fetch(apiUrl(`/api/leads/${leadId}/summary`), {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    const detail = await res.json().catch(() => null);
    throw new Error((detail && typeof detail.detail === "string" && detail.detail) || "Could not write the summary.");
  }
  return res.json();
}

/** Erase a lead and its conversation messages. Cannot be undone. */
export async function deleteLead(token: string, leadId: string): Promise<void> {
  const res = await fetch(apiUrl(`/api/leads/${leadId}`), {
    method: "DELETE",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    const detail = await res.json().catch(() => null);
    throw new Error((detail && typeof detail.detail === "string" && detail.detail) || "Could not delete the lead.");
  }
}
