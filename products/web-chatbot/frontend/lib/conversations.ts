export type LeadBrief = {
  id: string;
  name: string | null;
  email: string | null;
  phone: string | null;
  lead_score: "Hot" | "Warm" | "Cold" | null;
  stage: string;
};

export type ConversationItem = {
  id: string;
  channel: string;
  agent_id: string;
  agent_name: string;
  visitor_label: string;
  lead: LeadBrief | null;
  last_message: { sender: "visitor" | "agent"; text: string; human: boolean } | null;
  last_message_at: string | null;
  started_at: string;
  message_count: number;
  needs_human: boolean;
  /** A person (not the AI) is handling this chat. */
  human_mode: boolean;
};

export type ConversationList = { items: ConversationItem[]; total: number };

export type TranscriptMessage = {
  id: string;
  sender: "visitor" | "agent";
  text: string;
  created_at: string;
  /** Typed by a person at the business, not the AI. */
  human: boolean;
  /** Pictures the customer sent with this message. */
  media?: { id: string; kind: "image" | "sticker" | string; mime: string }[];
};

export type ConversationDetail = {
  id: string;
  channel: string;
  agent_id: string;
  agent_name: string;
  visitor_label: string;
  started_at: string;
  needs_human: boolean;
  handoff_requested_at: string | null;
  handoff_reason: string | null;
  human_mode: boolean;
  /** False when the platform won't accept a reply right now (24-hour window closed, account disconnected...). */
  reply_allowed: boolean;
  reply_blocked_reason: string | null;
  max_reply_chars: number;
  lead: (LeadBrief & { lead_score_reason: string | null; conversation_summary: string | null }) | null;
  messages: TranscriptMessage[];
  messages_truncated: boolean;
};

function apiUrl(path: string): string {
  return `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}${path}`;
}

async function failure(res: Response, fallback: string): Promise<Error> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return new Error(body.detail);
    if (Array.isArray(body.detail) && body.detail[0]?.msg) return new Error(String(body.detail[0].msg));
  } catch {
    /* fall through */
  }
  return new Error(fallback);
}

async function getJson<T>(path: string, token: string): Promise<T> {
  const res = await fetch(apiUrl(path), { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw res.status === 404 ? new Error("Conversation not found.") : await failure(res, "Could not load conversations.");
  return res.json();
}

async function postJson<T>(path: string, token: string, body: unknown, fallback: string): Promise<T> {
  const res = await fetch(apiUrl(path), {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw await failure(res, fallback);
  return res.json();
}

export function listConversations(
  token: string,
  opts: { channel?: string; q?: string; needsHuman?: boolean; limit?: number; offset?: number } = {},
): Promise<ConversationList> {
  const p = new URLSearchParams();
  if (opts.channel) p.set("channel", opts.channel);
  if (opts.q?.trim()) p.set("q", opts.q.trim());
  if (opts.needsHuman) p.set("needs_human", "true");
  p.set("limit", String(opts.limit ?? 30));
  p.set("offset", String(opts.offset ?? 0));
  return getJson<ConversationList>(`/api/conversations?${p.toString()}`, token);
}

export const getConversation = (token: string, id: string) => getJson<ConversationDetail>(`/api/conversations/${id}`, token);

/** Send a message to the customer as the business. The chat switches to human mode (the AI stays quiet). */
export const sendReply = (token: string, id: string, text: string) =>
  postJson<{ message: TranscriptMessage; human_mode: boolean }>(`/api/conversations/${id}/reply`, token, { text }, "Could not send your reply.");

/** Take over a chat (enabled) or hand it back to the AI ("Resume AI"). */
export const setHumanMode = (token: string, id: string, enabled: boolean) =>
  postJson<{ human_mode: boolean }>(`/api/conversations/${id}/human-mode`, token, { enabled }, "Could not change who is replying.");

/** A picture a customer sent. It sits behind the login, so it is fetched with the token and shown from a blob. */
export async function fetchMediaBlob(token: string, mediaId: string): Promise<Blob> {
  const res = await fetch(apiUrl(`/api/conversations/media/${mediaId}`), { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error("Could not load the picture.");
  return res.blob();
}
