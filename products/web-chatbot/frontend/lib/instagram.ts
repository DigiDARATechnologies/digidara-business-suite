import { META_APP_ID } from "./whatsapp";

export type InstagramConnection = {
  connected: boolean;
  ig_account_id: string | null;
  ig_username: string | null;
  page_id: string | null;
  connected_at: string | null;
};
export type InstagramConnectInput = { page_id: string; code?: string; access_token?: string };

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
  const res = await fetch(apiUrl(`/api/agents/${agentId}/instagram/connect`), { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify(input) });
  if (!res.ok) throw new Error(await detail(res));
  return res.json();
}
export async function disconnectInstagram(token: string, agentId: string): Promise<void> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/instagram/connect`), { method: "DELETE", headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error(await detail(res));
}

export type InstagramLoginResult = { code: string; pageId: string };
export async function launchInstagramLogin(): Promise<InstagramLoginResult> {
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
      const pageId = window.prompt("Enter the Facebook Page ID linked to your Instagram Professional account:")?.trim();
      if (!pageId) return reject(new Error("A Facebook Page ID is required."));
      resolve({ code, pageId });
    }, { config_id: process.env.NEXT_PUBLIC_INSTAGRAM_CONFIG_ID, response_type: "code", override_default_response_type: true });
  });
}
