import { META_APP_ID } from "./whatsapp";

export type MessengerConnection = { connected: boolean; page_id: string | null; page_name: string | null; connected_at: string | null };
export type MessengerConnectInput = { page_id: string; page_name?: string; code?: string; access_token?: string; selection_token?: string; redirect_uri?: string };
export type MessengerPageOption = { id: string; name: string | null };
export type MessengerPages = { selection_token: string; pages: MessengerPageOption[] };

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

export function buildFacebookOAuthUrl(options: {
  clientId?: string;
  redirectUri?: string;
  configId?: string;
  scope?: string;
  state?: string;
} = {}): string {
  const clientId = options.clientId || META_APP_ID;
  const redirectUri = options.redirectUri || getOAuthRedirectUri();
  const params = new URLSearchParams({
    client_id: clientId,
    redirect_uri: redirectUri,
    response_type: "code",
  });
  const configId = options.configId || process.env.NEXT_PUBLIC_MESSENGER_CONFIG_ID;
  if (configId) params.set("config_id", configId);
  if (options.scope) params.set("scope", options.scope);
  if (options.state) params.set("state", options.state);
  return `https://www.facebook.com/v21.0/dialog/oauth?${params.toString()}`;
}

function apiUrl(path: string): string { return `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}${path}`; }
async function detail(res: Response): Promise<string> {
  try { const body = await res.json(); if (typeof body.detail === "string") return body.detail; } catch {}
  return "Something went wrong. Please try again.";
}

export async function getMessengerConnection(token: string, agentId: string): Promise<MessengerConnection> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/messenger/connection`), { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error(await detail(res));
  return res.json();
}
export async function connectMessenger(token: string, agentId: string, input: MessengerConnectInput): Promise<MessengerConnection> {
  // Codes from the JS SDK popup are exchanged without a redirect_uri (same as WhatsApp);
  // only a caller that ran a redirect-based login passes one explicitly.
  const payload: MessengerConnectInput = { ...input };
  const res = await fetch(apiUrl(`/api/agents/${agentId}/messenger/connect`), { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify(payload) });
  if (!res.ok) throw new Error(await detail(res));
  return res.json();
}
// Step 1 of self-serve connect: Facebook Login code -> the Pages this customer manages.
export async function listMessengerPages(token: string, agentId: string, code: string, redirectUri?: string): Promise<MessengerPages> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/messenger/pages`), { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify({ code, redirect_uri: redirectUri }) });
  if (!res.ok) throw new Error(await detail(res));
  return res.json();
}
export async function disconnectMessenger(token: string, agentId: string): Promise<void> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/messenger/connect`), { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error(await detail(res));
}

// Full-page redirect login: Facebook sends the browser back to /dashboard?code=...&state=fbm_<agentId>,
// so the redirect_uri used to redeem the code is known (getOAuthRedirectUri), unlike the JS SDK popup.
export const MESSENGER_STATE_PREFIX = "fbm_";
export function launchMessengerRedirectLogin(agentId: string): void {
  if (typeof window === "undefined") return;
  window.location.href = buildFacebookOAuthUrl({ state: `${MESSENGER_STATE_PREFIX}${agentId}` });
}

export type MessengerLoginResult = { code: string };
export async function launchMessengerLogin(): Promise<MessengerLoginResult> {
  if (typeof window === "undefined") throw new Error("Not running in a browser.");
  if (!window.FB) {
    await new Promise<void>((resolve, reject) => {
      window.fbAsyncInit = () => { window.FB!.init({ appId: META_APP_ID, autoLogAppEvents: true, xfbml: false, version: "v21.0" }); resolve(); };
      const script = document.createElement("script"); script.src = "https://connect.facebook.net/en_US/sdk.js"; script.async = true; script.defer = true;
      script.onerror = () => reject(new Error("Could not load Facebook Login.")); document.body.appendChild(script);
    });
  }
  return new Promise((resolve, reject) => {
    window.FB!.login((response) => {
      const code = response.authResponse?.code;
      if (!code) return reject(new Error("Facebook Login was cancelled."));
      resolve({ code });
    }, {
      config_id: process.env.NEXT_PUBLIC_MESSENGER_CONFIG_ID,
      response_type: "code",
      override_default_response_type: true,
    });
  });
}
