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
