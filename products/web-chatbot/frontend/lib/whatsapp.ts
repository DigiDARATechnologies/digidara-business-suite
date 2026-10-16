// Meta app: Digidara-Automation-Business. Public/non-secret — safe to embed
// client-side. Override via NEXT_PUBLIC_META_APP_ID at build time if needed.
export const META_APP_ID = process.env.NEXT_PUBLIC_META_APP_ID || "698441159664391";
const META_GRAPH_SDK_VERSION = "v21.0";

export type WhatsAppConnection = {
  connected: boolean;
  display_phone_number: string | null;
  phone_number_id: string | null;
  waba_id: string | null;
  connected_at: string | null;
};

export type WhatsAppConnectInput = {
  phone_number_id: string;
  waba_id: string;
  display_phone_number?: string;
  code?: string;
  access_token?: string;
  /** Only when the token belongs to the customer's own Meta app. */
  app_secret?: string;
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

export async function getWhatsAppConnection(token: string, agentId: string): Promise<WhatsAppConnection> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/whatsapp/connection`), {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export async function connectWhatsApp(
  token: string,
  agentId: string,
  input: WhatsAppConnectInput
): Promise<WhatsAppConnection> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/whatsapp/connect`), {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    body: JSON.stringify(input),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export async function disconnectWhatsApp(token: string, agentId: string): Promise<void> {
  const res = await fetch(apiUrl(`/api/agents/${agentId}/whatsapp/connect`), {
    method: "DELETE",
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
}

/* --- Meta Embedded Signup (production connect path) --------------------- */

declare global {
  interface Window {
    FB?: {
      init: (opts: { appId: string; autoLogAppEvents?: boolean; xfbml?: boolean; version: string }) => void;
      login: (
        callback: (response: { authResponse?: { code?: string } }) => void,
        opts: Record<string, unknown>
      ) => void;
    };
    fbAsyncInit?: () => void;
  }
}

let fbSdkPromise: Promise<void> | null = null;

function loadFacebookSdk(appId: string): Promise<void> {
  if (typeof window === "undefined") return Promise.reject(new Error("Not running in a browser."));
  if (window.FB) return Promise.resolve();
  if (fbSdkPromise) return fbSdkPromise;

  fbSdkPromise = new Promise((resolve, reject) => {
    window.fbAsyncInit = () => {
      window.FB!.init({ appId, autoLogAppEvents: true, xfbml: false, version: META_GRAPH_SDK_VERSION });
      resolve();
    };
    const script = document.createElement("script");
    script.src = "https://connect.facebook.net/en_US/sdk.js";
    script.async = true;
    script.defer = true;
    script.onerror = () => reject(new Error("Could not load Meta's signup script. Check your connection and try again."));
    document.body.appendChild(script);
  });
  return fbSdkPromise;
}

export type EmbeddedSignupResult = { code: string; phoneNumberId: string; wabaId: string };

/**
 * Launches Meta's WhatsApp Embedded Signup popup. Resolves with the
 * authorization code plus the phone_number_id/waba_id Meta posts back via
 * window "message" events during the flow — all three are required by our
 * backend's /whatsapp/connect endpoint to complete the connection.
 *
 * Requires a real Facebook Business login and an app that's been through
 * Meta's Embedded Signup setup (see the "test mode" manual-connect path in
 * WhatsAppPanel for testing before that's fully in place).
 */
export function launchWhatsAppEmbeddedSignup(): Promise<EmbeddedSignupResult> {
  const configId = process.env.NEXT_PUBLIC_META_CONFIG_ID;
  if (!configId) {
    return Promise.reject(new Error("WhatsApp signup configuration is missing. Set NEXT_PUBLIC_META_CONFIG_ID and rebuild the frontend."));
  }
  return loadFacebookSdk(META_APP_ID).then(
    () =>
      new Promise<EmbeddedSignupResult>((resolve, reject) => {
        let signupData: { phone_number_id?: string; waba_id?: string } = {};

        function handleMessage(event: MessageEvent) {
          if (typeof event.origin !== "string" || !event.origin.endsWith("facebook.com")) return;
          try {
            const data = JSON.parse(event.data);
            if (data.type !== "WA_EMBEDDED_SIGNUP") return;
            if (data.event === "FINISH" || data.event === "FINISH_ONBOARDING") {
              signupData = data.data || {};
            } else if (data.event === "CANCEL" || data.event === "ERROR") {
              window.removeEventListener("message", handleMessage);
              reject(new Error(data.data?.error_message || "WhatsApp signup was cancelled."));
            }
          } catch {
            // Not JSON, or not meant for us — ignore.
          }
        }
        window.addEventListener("message", handleMessage);

        window.FB!.login(
          (response) => {
            window.removeEventListener("message", handleMessage);
            const code = response?.authResponse?.code;
            if (!code || !signupData.phone_number_id || !signupData.waba_id) {
              reject(new Error("WhatsApp signup did not complete. Please try again."));
              return;
            }
            resolve({ code, phoneNumberId: signupData.phone_number_id, wabaId: signupData.waba_id });
          },
          {
            config_id: configId,
            response_type: "code",
            override_default_response_type: true,
            extras: { sessionInfoVersion: "3" },
          }
        );
      })
  );
}
