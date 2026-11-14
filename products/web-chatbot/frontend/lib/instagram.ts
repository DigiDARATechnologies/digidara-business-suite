export type InstagramConnection = {
  connected: boolean;
  ig_account_id: string | null;
  ig_username: string | null;
  connected_at: string | null;
};
export type InstagramConnectInput = { code?: string; access_token?: string; ig_account_id?: string; redirect_uri?: string };

export const PUBLIC_APP_BASE_URL =
  process.env.NEXT_PUBLIC_APP_BASE_URL ||
  process.env.PUBLIC_APP_BASE_URL ||
  (typeof window !== "undefined" && window.location?.origin ? window.location.origin : "http://localhost:3000");

export function getOAuthRedirectUri(path: string = "/dashboard"): string {
  const rawBase =
    process.env.NEXT_PUBLIC_APP_BASE_URL ||
    process.env.PUBLIC_APP_BASE_URL ||
    (typeof window !== "undefined" && window.location?.origin ? window.location.origin : "http://localhost:3000");
  const base = rawBase.replace(/\/$/, "");
  return `${base}${path.startsWith("/") ? path : `/${path}`}`;
}

// The comments permission is only requested once comment automation is switched on (Meta must approve it first);
// asking for it earlier would make Instagram login fail for customers and break DM automation.
const DEFAULT_SCOPE = "instagram_business_basic,instagram_business_manage_messages";
export const COMMENTS_SCOPE = "instagram_business_manage_comments";

export function buildInstagramOAuthUrl(options: {
  appId?: string;
  redirectUri?: string;
  scope?: string;
  state?: string;
} = {}): string {
  const appId = options.appId || process.env.NEXT_PUBLIC_INSTAGRAM_APP_ID || "";
  const redirectUri = options.redirectUri || getOAuthRedirectUri();
  const params = new URLSearchParams({
    force_reauth: "true",
    client_id: appId,
    redirect_uri: redirectUri,
    response_type: "code",
    scope: options.scope || DEFAULT_SCOPE,
  });
  if (options.state) params.set("state", options.state);
  return `https://www.instagram.com/oauth/authorize?${params.toString()}`;
}

function apiUrl(path: string): string { return `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}${path}`; }
async function detail(res: Response): Promise<string> {
  try { const body = await res.json(); if (typeof body.detail === "string") return body.detail; } catch {}
  return "Something went wrong. Please try again.";
}

export async function getInstagramConnection(token: string, agentId: string): Promise<InstagramConnection> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/instagram/connection`), { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error(await detail(res));
  return res.json();
}
export async function connectInstagram(token: string, agentId: string, input: InstagramConnectInput): Promise<InstagramConnection> {
  const payload: InstagramConnectInput = {
    ...input,
    redirect_uri: input.redirect_uri || (input.code ? getOAuthRedirectUri() : undefined),
  };
  const res = await fetch(apiUrl(`/api/agents/${agentId}/instagram/connect`), { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify(payload) });
  if (!res.ok) throw new Error(await detail(res));
  return res.json();
}
export async function disconnectInstagram(token: string, agentId: string): Promise<void> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/instagram/connect`), { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error(await detail(res));
}

// Instagram's direct login has no JS SDK — it's a full-page redirect. The
// caller returns to `redirectUri` with ?code=...&state=... in the URL,
// which the dashboard page picks up (see AgentWorkspace's InstagramPanel).
export function launchInstagramLogin(state?: string, withComments = false): void {
  if (typeof window === "undefined") return;
  window.location.href = buildInstagramOAuthUrl({ state, scope: withComments ? `${DEFAULT_SCOPE},${COMMENTS_SCOPE}` : undefined });
}
