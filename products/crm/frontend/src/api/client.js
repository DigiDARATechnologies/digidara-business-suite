import axios from "axios";

const frontendHost = globalThis.location?.hostname;
const isLocalFrontend = frontendHost === "localhost" || frontendHost === "127.0.0.1";
// A stale VITE_API_URL (for example, an expired Dev Tunnel) must not hijack a
// CRM that is itself opened locally. Keep remote deployments configurable.
const baseURL = isLocalFrontend
  ? `http://${frontendHost}:5002/api`
  : import.meta.env.VITE_API_URL || "/api";
export const API_BASE_URL = baseURL;
// Keep network failures from leaving forms in a permanent loading state. The
// backend's slowest external request (WhatsApp) is capped at 15 seconds, so a
// 20-second browser timeout gives it time to return a useful error first.
const api = axios.create({ baseURL, timeout: 20_000, withCredentials: true });
let refreshPromise = null;

export const SESSION_IDLE_TIMEOUT_MS = 30 * 60 * 1000;
export const SESSION_RENEW_INTERVAL_MS = 15 * 60 * 1000;
export const SESSION_LAST_ACTIVITY_KEY = "session_last_activity";
export const SESSION_LAST_RENEWAL_KEY = "session_last_renewal";
export const SESSION_EVENT_KEY = "session_event";

// Remove JWTs left by older builds immediately. Authentication cookies are
// HttpOnly and therefore cannot be read or copied by application JavaScript.
if (globalThis.localStorage) {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
  localStorage.removeItem("user");
}

export function clearSession({ broadcast = true } = {}) {
  localStorage.removeItem("access_token");
  localStorage.removeItem("refresh_token");
  localStorage.removeItem("user");
  localStorage.removeItem(SESSION_LAST_ACTIVITY_KEY);
  localStorage.removeItem(SESSION_LAST_RENEWAL_KEY);
  if (broadcast) localStorage.setItem(SESSION_EVENT_KEY, `logout:${Date.now()}`);
}

export function sessionIsIdle(now = Date.now()) {
  const lastActivity = Number(localStorage.getItem(SESSION_LAST_ACTIVITY_KEY));
  return !Number.isFinite(lastActivity) || lastActivity <= 0 || now - lastActivity >= SESSION_IDLE_TIMEOUT_MS;
}

function isPublicAuthRequest(url = "") {
  return ["/auth/login", "/auth/signup", "/auth/verify-otp", "/auth/resend-otp", "/auth/refresh", "/auth/logout", "/auth/sso", "/auth/google/"]
    .some((path) => url.includes(path));
}

// Pages anyone may open while signed out. A 401 from the boot-time /auth/me
// check must not bounce these to /login -- an invitation, password-reset or
// email-verification link is opened by someone with no session yet (8 Oct
// 2026: an emailed invite link landed on /login instead of the invite form).
const PUBLIC_PATHS = new Set(["/", "/signup", "/login", "/forgot-password", "/terms", "/privacy", "/support"]);

function isPublicAuthPage(pathname = "") {
  return PUBLIC_PATHS.has(pathname) || /^\/t\/[^/]+\/login\/?$/.test(pathname) || /^\/account\/[^/]+\/?$/.test(pathname);
}

function cookieValue(name) {
  const prefix = `${name}=`;
  const value = document.cookie.split(";").map((item) => item.trim()).find((item) => item.startsWith(prefix));
  return value ? decodeURIComponent(value.slice(prefix.length)) : "";
}

function csrfTokenFor(url = "") {
  const usesRefreshCookie = url.includes("/auth/refresh") || url.includes("/auth/logout");
  return cookieValue(usesRefreshCookie ? "csrf_refresh_token" : "csrf_access_token");
}

export function refreshSession() {
  if (refreshPromise) return refreshPromise;
  if (sessionIsIdle()) return Promise.reject(new Error("Session is inactive"));
  const csrfToken = csrfTokenFor("/auth/refresh");
  if (!csrfToken) return Promise.reject(new Error("No refresh session"));

  refreshPromise = axios.post(`${baseURL}/auth/refresh`, null, {
    withCredentials: true,
    headers: { "X-CSRF-TOKEN": csrfToken },
  }).then(({ data }) => {
    localStorage.setItem(SESSION_LAST_RENEWAL_KEY, String(Date.now()));
    return data;
  }).finally(() => {
    refreshPromise = null;
  });
  return refreshPromise;
}

function redirectToLogin() {
  clearSession();
  if (!isPublicAuthPage(location.pathname)) location.href = "/login";
}

api.interceptors.request.use(async (config) => {
  const method = String(config.method || "get").toLowerCase();
  if (!["get", "head", "options"].includes(method)) {
    const csrfToken = csrfTokenFor(config.url);
    if (csrfToken) config.headers["X-CSRF-TOKEN"] = csrfToken;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (err) => {
    const request = err.config;
    if (err.response?.status === 403 && globalThis.window) {
      window.dispatchEvent(new Event("crm:permissions-invalidated"));
    }
    if (err.response?.status === 401 && request && !request._sessionRetry && !isPublicAuthRequest(request.url)) {
      request._sessionRetry = true;
      try {
        await refreshSession();
        delete request.headers.Authorization;
        return api(request);
      } catch {
        redirectToLogin();
      }
    } else if (err.response?.status === 401 && !isPublicAuthRequest(request?.url)) {
      redirectToLogin();
    }
    return Promise.reject(err);
  }
);

export default api;
