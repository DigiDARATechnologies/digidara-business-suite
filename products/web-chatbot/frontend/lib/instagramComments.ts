export type CommentRule = {
  id: string;
  name: string;
  media_id: string | null;
  media_permalink: string | null;
  media_caption: string | null;
  media_thumbnail: string | null;
  keywords: string[];
  public_replies: string[];
  dm_text: string;
  require_follow: boolean;
  follow_prompt: string;
  not_following_text: string;
  button_label: string;
  enabled: boolean;
  handled: number;
  unlocked: number;
  created_at: string;
};

export type CommentRuleInput = Omit<CommentRule, "id" | "handled" | "unlocked" | "created_at">;

export type InstagramMedia = {
  id: string;
  caption: string;
  permalink: string;
  thumbnail: string;
  type: string;
  timestamp: string | null;
};

export type CommentEvent = {
  id: string;
  rule_id: string;
  commenter_username: string | null;
  comment_text: string;
  status: string;
  error: string | null;
  created_at: string;
};

export const DEFAULT_PUBLIC_REPLY = "Thanks! Check your DM 📩";
export const DEFAULT_FOLLOW_PROMPT = "Hi! Please follow our account first, then tap the button below and I'll send you the details 🙌";
export const DEFAULT_NOT_FOLLOWING = "I can't see the follow yet 🙂 Please follow our account, then tap the button again.";

export function emptyRule(): CommentRuleInput {
  return {
    name: "",
    media_id: null,
    media_permalink: null,
    media_caption: null,
    media_thumbnail: null,
    keywords: [],
    public_replies: [DEFAULT_PUBLIC_REPLY],
    dm_text: "",
    require_follow: false,
    follow_prompt: DEFAULT_FOLLOW_PROMPT,
    not_following_text: DEFAULT_NOT_FOLLOWING,
    button_label: "I'm following ✅",
    enabled: true,
  };
}

function apiUrl(path: string): string {
  return `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}${path}`;
}

async function detail(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail) && body.detail[0]?.msg) return String(body.detail[0].msg);
  } catch {}
  return "Something went wrong. Please try again.";
}

async function request<T>(token: string, path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(apiUrl(path), {
    ...init,
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}`, ...(init.headers ?? {}) },
  });
  if (!res.ok) throw new Error(await detail(res));
  return res.status === 204 ? (undefined as T) : res.json();
}

export type CommentChannel = "instagram" | "messenger";
const base = (agentId: string, channel: CommentChannel) => `/api/agents/${agentId}/${channel}`;

export const getCommentAutomationStatus = (token: string) => request<{ enabled: boolean }>(token, "/api/instagram/comment-automation/status");
export const listCommentRules = (token: string, agentId: string, channel: CommentChannel = "instagram") => request<CommentRule[]>(token, `${base(agentId, channel)}/comment-rules`);
export const createCommentRule = (token: string, agentId: string, body: CommentRuleInput, channel: CommentChannel = "instagram") =>
  request<CommentRule>(token, `${base(agentId, channel)}/comment-rules`, { method: "POST", body: JSON.stringify(body) });
export const updateCommentRule = (token: string, agentId: string, ruleId: string, body: CommentRuleInput, channel: CommentChannel = "instagram") =>
  request<CommentRule>(token, `${base(agentId, channel)}/comment-rules/${ruleId}`, { method: "PUT", body: JSON.stringify(body) });
export const deleteCommentRule = (token: string, agentId: string, ruleId: string, channel: CommentChannel = "instagram") =>
  request<void>(token, `${base(agentId, channel)}/comment-rules/${ruleId}`, { method: "DELETE" });
export const listInstagramMedia = (token: string, agentId: string, channel: CommentChannel = "instagram") => request<InstagramMedia[]>(token, `${base(agentId, channel)}/media`);
export const listCommentEvents = (token: string, agentId: string, channel: CommentChannel = "instagram") => request<CommentEvent[]>(token, `${base(agentId, channel)}/comment-events?limit=50`);

export const EVENT_STATUS: Record<string, { label: string; tone: string }> = {
  queued: { label: "Sending", tone: "bg-slate-100 text-slate-600" },
  completed: { label: "DM sent", tone: "bg-emerald-50 text-emerald-700" },
  waiting_follow: { label: "Waiting for follow", tone: "bg-amber-50 text-amber-700" },
  unlocked: { label: "Details sent", tone: "bg-emerald-50 text-emerald-700" },
  gave_up: { label: "Did not follow", tone: "bg-slate-100 text-slate-600" },
  failed: { label: "Failed", tone: "bg-red-50 text-red-700" },
};
