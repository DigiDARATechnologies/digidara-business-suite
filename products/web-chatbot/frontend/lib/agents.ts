export type AgentChannel = "website" | "whatsapp" | "messenger" | "instagram";
export type LeadFieldMode = "required" | "optional" | "hidden";
export type LeadFieldType = "text" | "email" | "phone" | "number";

export type LeadCaptureField = {
  key: string;
  label: string;
  type: LeadFieldType;
  mode: LeadFieldMode;
};

export type QuickQuestion = {
  question: string;
  purpose: string | null;
};

export const DEFAULT_LEAD_CAPTURE_FIELDS: LeadCaptureField[] = [
  { key: "name", label: "Name", type: "text", mode: "required" },
  { key: "email", label: "Email", type: "email", mode: "required" },
  { key: "phone", label: "Phone", type: "phone", mode: "required" },
];

export type Agent = {
  id: string;
  tenant_id: string;
  name: string;
  channel: AgentChannel;
  tone: string;
  rules: string;
  business_hours: Record<string, unknown> | null;
  welcome_message: string | null;
  brand_color: string | null;
  avatar_preset: string | null;
  avatar_url: string | null;
  lead_capture_fields: LeadCaptureField[] | null;
  quick_questions: QuickQuestion[] | null;
};

export type AgentInput = {
  name: string;
  channel: AgentChannel;
  tone: string;
  rules?: string;
  welcome_message?: string | null;
  brand_color?: string | null;
  avatar_preset?: string | null;
  lead_capture_fields?: LeadCaptureField[];
};

function apiUrl(path: string): string {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  return `${base}${path}`;
}

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // fall through to generic message
  }
  return "Something went wrong. Please try again.";
}

export async function listAgents(token: string): Promise<Agent[]> {
  const res = await fetch(apiUrl("/api/agents"), {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export async function createAgent(token: string, input: AgentInput): Promise<Agent> {
  const res = await fetch(apiUrl("/api/agents"), {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(input),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export async function updateAgent(
  token: string,
  agentId: string,
  patch: Partial<Agent>
): Promise<Agent> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}`), {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export async function uploadAgentAvatar(
  token: string,
  agentId: string,
  file: File
): Promise<Agent> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(apiUrl(`/api/agents/${agentId}/avatar`), {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: formData,
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}
