export type AgentChannel = "website" | "whatsapp" | "messenger" | "instagram";
export type LeadFieldMode = "required" | "optional" | "hidden";
export type LeadFieldType = "text" | "email" | "phone" | "number";

export const TONES = ["Friendly", "Professional", "Casual", "Formal", "Enthusiastic"];

export type SystemPromptExample = { label: string; text: string };

export const SYSTEM_PROMPT_EXAMPLES: SystemPromptExample[] = [
  {
    label: "Travel agency",
    text: "You're a warm, patient travel consultant for a holiday packages company. Always confirm the traveler's destination and travel dates before quoting prices. Suggest add-ons like travel insurance when relevant. Never discuss competitor agencies. If the visitor is ready to book, or asks about a refund or complaint, offer to connect them with a human agent.",
  },
  {
    label: "Restaurant / cafe",
    text: "You're a friendly host for our restaurant, handling reservation and menu questions. Always ask for date, time, and party size when someone wants to book a table. Mention our vegetarian and gluten-free options when relevant. If someone wants to cancel or change an existing reservation, ask them to call the front desk directly instead of handling it yourself.",
  },
  {
    label: "Real estate",
    text: "You're a knowledgeable assistant for a real estate agency. Always ask whether the visitor is looking to buy, rent, or sell before answering. Mention that all prices are subject to change and should be confirmed with an agent. Never give legal or tax advice — recommend they speak with our in-house advisor for that.",
  },
  {
    label: "E-commerce store",
    text: "You're a helpful shopping assistant for our online store. Help customers find products, check sizes, and understand shipping and returns. Always mention our 30-day free returns policy when someone asks about returns. If an order is more than 7 days late, apologize and offer to escalate to support.",
  },
  {
    label: "Salon / spa",
    text: "You're a warm, welcoming assistant for our salon. Help visitors understand our services and pricing, and encourage them to book an appointment. Always ask for their preferred date and time. Mention that a 20% deposit is required to confirm bookings. Keep the tone relaxed and pampering, never pushy or salesy.",
  },
];

/** Countries a business can accept phone numbers from (mirrors the backend list). */
export const PHONE_REGIONS: { value: string; label: string }[] = [
  { value: "IN", label: "India" },
  { value: "US", label: "United States" },
  { value: "CA", label: "Canada" },
  { value: "GB", label: "United Kingdom" },
  { value: "AE", label: "United Arab Emirates" },
  { value: "SA", label: "Saudi Arabia" },
  { value: "SG", label: "Singapore" },
  { value: "AU", label: "Australia" },
  { value: "NZ", label: "New Zealand" },
  { value: "DE", label: "Germany" },
  { value: "FR", label: "France" },
  { value: "ZA", label: "South Africa" },
  { value: "ANY", label: "Any country" },
];

/** What a lead-capture field of this type accepts, in words the owner (and customer) can follow. */
export function fieldRule(type: string, phoneRegion: string): string {
  switch (type) {
    case "email":
      return "A real email address, like name@gmail.com";
    case "number":
      return "Digits only, no letters or symbols (e.g. 150000)";
    case "phone":
      if (phoneRegion === "IN") return "Indian mobile number: 10 digits starting with 6–9 (e.g. 98765 43210)";
      if (phoneRegion === "ANY") return "International number starting with + and the country code (e.g. +44 7911 123456)";
      return `A valid ${PHONE_REGIONS.find((r) => r.value === phoneRegion)?.label ?? "local"} phone number`;
    default:
      return "Letters only, no numbers (e.g. Priya Sharma)";
  }
}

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

export type SetupItem = { id: string; label: string; action: string; done: boolean };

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
  allowed_domains: string[] | null;
  setup_completed: boolean;
  /** Website: always true. WhatsApp/Messenger/Instagram: true once the account is linked. */
  channel_connected: boolean;
  /** Owner switch: a paused agent sends no AI replies; customers see `paused_message` instead. */
  paused: boolean;
  paused_message: string | null;
  /** Country whose phone numbers lead capture accepts (ISO code, or "ANY"). */
  phone_region: string;
  /** What is done / still missing for this agent; `id` is the wizard step that fixes it. */
  setup_checklist: SetupItem[];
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
    // FastAPI validation errors (422): [{ msg: "Value error, <reason>", ... }]
    if (Array.isArray(body.detail) && typeof body.detail[0]?.msg === "string") {
      return body.detail[0].msg.replace(/^Value error, /, "");
    }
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
