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
  /** Messages the visitor sent; 0 means the lead has no conversation. */
  message_count?: number | null;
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

export type LeadFilters = {
  score?: string;
  channel?: string;
  stage?: string;
  /** Free text matched against name, email and phone. */
  q?: string;
  /** Whole calendar days, "YYYY-MM-DD", both included. */
  dateFrom?: string;
  dateTo?: string;
};

function filterParams(f: LeadFilters): URLSearchParams {
  const q = new URLSearchParams();
  if (f.score && f.score !== "All") q.set("score", f.score);
  if (f.channel && f.channel !== "All") q.set("channel", f.channel);
  if (f.stage && f.stage !== "All") q.set("stage", f.stage);
  if (f.q && f.q.trim()) q.set("q", f.q.trim());
  if (f.dateFrom) q.set("date_from", f.dateFrom);
  if (f.dateTo) q.set("date_to", f.dateTo);
  return q;
}

async function errorMessage(res: Response, fallback: string): Promise<string> {
  const detail = await res.json().catch(() => null);
  return (detail && typeof detail.detail === "string" && detail.detail) || fallback;
}

/** One server-filtered page of leads (newest first) plus the Hot/Warm/Cold counts. */
export async function listLeadsPage(
  token: string,
  opts: LeadFilters & { limit?: number; offset?: number } = {},
): Promise<LeadPage> {
  const q = filterParams(opts);
  q.set("limit", String(opts.limit ?? 20));
  q.set("offset", String(opts.offset ?? 0));
  const res = await fetch(apiUrl(`/api/leads/page?${q}`), { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error(await errorMessage(res, "Could not load leads."));
  return res.json();
}

/** Download the leads (optionally one date range and the same filters as the list) as a CSV file. */
export async function downloadLeadsCsv(token: string, filters: LeadFilters): Promise<void> {
  const res = await fetch(apiUrl(`/api/leads/export?${filterParams(filters)}`), { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error(await errorMessage(res, "Could not export leads."));
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  // Named here, not from the response header: the API is on another origin, which hides that header.
  link.download = `leads_${filters.dateFrom || "start"}_to_${filters.dateTo || "today"}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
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
