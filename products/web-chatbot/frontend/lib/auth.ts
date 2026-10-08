export const SESSION_COOKIE = "session_token";
const SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 7; // 7 days, matches backend default

function apiUrl(path: string): string {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  return `${base}${path}`;
}

export type AuthResponse = {
  access_token: string;
  token_type: string;
  email: string;
  role: string;
  tenant_id: string;
};

// Returned instead of a session when the platform admin's password was right:
// a code was emailed and must be confirmed (see lib/admin.ts).
export type AdminOtpChallenge = { otp_required: true; challenge_id: string; sent_to: string };

export function isAdminOtpChallenge(r: AuthResponse | AdminOtpChallenge): r is AdminOtpChallenge {
  return (r as AdminOtpChallenge).otp_required === true;
}

export type ApiError = { detail: string };

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as ApiError | { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // fall through to generic message
  }
  return "Something went wrong. Please try again.";
}

export async function signup(businessName: string, email: string, password: string): Promise<AuthResponse> {
  const res = await fetch(apiUrl("/api/auth/signup"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ business_name: businessName, email, password }),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export async function login(email: string, password: string): Promise<AuthResponse | AdminOtpChallenge> {
  const res = await fetch(apiUrl("/api/auth/login"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

export type GoogleStatus = { enabled: boolean; signup_enabled: boolean };

export async function fetchGoogleStatus(): Promise<GoogleStatus> {
  try {
    const res = await fetch(apiUrl("/api/auth/google/status"));
    if (res.ok) return res.json();
  } catch {
    // treat an unreachable API as "Google sign-in not available"
  }
  return { enabled: false, signup_enabled: false };
}

// Full-page navigations: the backend redirects to Google and back.
export function googleLoginUrl(): string {
  return apiUrl("/api/auth/google/start");
}

export function googleSignupUrl(businessName: string): string {
  return apiUrl(`/api/auth/google/signup/start?business_name=${encodeURIComponent(businessName)}`);
}

export async function exchangeGoogleCode(code: string): Promise<AuthResponse> {
  const res = await fetch(apiUrl("/api/auth/google/exchange"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code }),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
  return res.json();
}

const GOOGLE_ERRORS: Record<string, string> = {
  no_account: "No account uses that Google email yet. Create an account first.",
  cancelled: "Google sign-in was cancelled.",
  expired: "That sign-in attempt expired. Please try again.",
  verification_failed: "We couldn't verify your Google account. Please try again.",
  disabled: "Google sign-in is not available right now.",
  invalid_request: "Google sign-in failed. Please try again.",
};

export function googleErrorMessage(code: string | null): string | null {
  if (!code) return null;
  return GOOGLE_ERRORS[code] || "Google sign-in failed. Please try again.";
}

export async function forgotPassword(email: string): Promise<void> {
  const res = await fetch(apiUrl("/api/auth/forgot-password"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  if (!res.ok) throw new Error(await parseErrorDetail(res));
}

export type CurrentUser = { email: string; role: string; tenant_id: string };

export async function fetchCurrentUser(token: string): Promise<CurrentUser | null> {
  const res = await fetch(apiUrl("/api/auth/me"), {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) return null;
  return res.json();
}

export type TenantInfo = {
  id: string;
  name: string;
  plan: string;
  widget_key: string;
  created_at: string;
};

export async function fetchTenant(token: string): Promise<TenantInfo | null> {
  const res = await fetch(apiUrl("/api/auth/tenant"), {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) return null;
  return res.json();
}

export function storeSession(token: string) {
  // Secure is only valid over HTTPS -- browsers silently refuse to set the
  // cookie at all if it's present on a plain-HTTP page, so this can't be
  // hardcoded on (would break local http://localhost dev).
  const secure = typeof location !== "undefined" && location.protocol === "https:" ? "; secure" : "";
  document.cookie = `${SESSION_COOKIE}=${token}; path=/; max-age=${SESSION_MAX_AGE_SECONDS}; samesite=lax${secure}`;
}

export function clearSession() {
  document.cookie = `${SESSION_COOKIE}=; path=/; max-age=0`;
}

export function readSessionCookie(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(?:^|; )${SESSION_COOKIE}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}
