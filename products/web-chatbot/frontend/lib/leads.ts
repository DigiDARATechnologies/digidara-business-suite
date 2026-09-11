export type Lead = {
  id: string;
  conversation_id: string;
  name: string | null;
  email: string | null;
  phone: string | null;
  custom_fields: Record<string, string> | null;
  stage: string;
  channel: string;
  created_at: string;
};

function apiUrl(path: string): string {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  return `${base}${path}`;
}

export async function listLeads(token: string): Promise<Lead[]> {
  const res = await fetch(apiUrl("/api/leads"), {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Could not load leads.");
  return res.json();
}
