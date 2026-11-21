// Super Admin console unlock (second credential on top of the company login).
// The token lives only in this tab's sessionStorage, so closing the tab locks
// the console. The server is authoritative: it checks the token's signature,
// owner, login session and 30-minute lifetime on every request.
import api from "../api/client";

const KEY = "crm-super-admin-unlock";
const HEADER = "X-Super-Admin-Unlock";

function read() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) || "null");
    if (saved?.token && saved.expiresAt > Date.now()) return saved;
  } catch { /* storage unavailable or corrupt */ }
  return null;
}

export function unlockExpiresAt() {
  return read()?.expiresAt || 0;
}

export function saveUnlock(token, expiresInSeconds) {
  try {
    sessionStorage.setItem(KEY, JSON.stringify({ token, expiresAt: Date.now() + expiresInSeconds * 1000 }));
  } catch { /* the console simply asks again */ }
}

export function clearUnlock() {
  try { sessionStorage.removeItem(KEY); } catch { /* nothing to clear */ }
}

function withUnlock(config = {}) {
  const token = read()?.token;
  return token ? { ...config, headers: { ...(config.headers || {}), [HEADER]: token } } : config;
}

export function isLockedError(error) {
  return error?.response?.status === 403 && error.response.data?.code === "super_admin_locked";
}

/** api.* for /super-admin calls, with the unlock token attached. */
export const adminApi = {
  get: (url, config) => api.get(url, withUnlock(config)),
  post: (url, data, config) => api.post(url, data, withUnlock(config)),
  patch: (url, data, config) => api.patch(url, data, withUnlock(config)),
  delete: (url, config) => api.delete(url, withUnlock(config)),
};
