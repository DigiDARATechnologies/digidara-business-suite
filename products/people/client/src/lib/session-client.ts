import { purgeLegacyChatHistory, resetChatPrivacy } from './chat-privacy.ts';

purgeLegacyChatHistory(); // Upgrade: old, unclassified chat text is never restored.
/** Shared by explicit API calls and the global interceptor. No cookie credentials. */
const transport = globalThis.fetch.bind(globalThis);
let refreshing: Promise<boolean> | null = null;
let loggingOut = false;

/**
 * PBA-02 / N5 — Session generation epoch.
 *
 * A monotonically incrementing integer captured at request-start.  It changes
 * on every meaningful identity transition (login, logout, account switch) so
 * that a delayed response that arrived after such a transition can detect it
 * does not belong to the current session and must NOT retry or clear the new
 * session's credentials.
 *
 * Normal token rotation within the same logical session does NOT bump the
 * generation — only identity transitions do.
 */
const generationKey = 'people_session_generation';
let sessionGeneration = Number(localStorage.getItem(generationKey) || 0);

export function currentGeneration(): number {
    const stored = Number(localStorage.getItem(generationKey) || 0);
    sessionGeneration = Math.max(sessionGeneration, Number.isSafeInteger(stored) ? stored : 0);
    return sessionGeneration;
}

function bumpGeneration() {
    sessionGeneration = currentGeneration() + 1;
    localStorage.setItem(generationKey, String(sessionGeneration));
}

export function clearSession() {
    resetChatPrivacy();
    localStorage.removeItem('jwt_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user');
    bumpGeneration();
    window.dispatchEvent(new Event('people:session-changed'));
}

export function storeTokens(data: { token: string; refresh_token: string }) {
    localStorage.setItem('jwt_token', data.token);
    localStorage.setItem('refresh_token', data.refresh_token);
}

/**
 * Called by the login flow after tokens are stored.
 * Bumps the generation so any stale pre-login requests cannot interfere.
 */
export function onLogin() {
    bumpGeneration();
    resetChatPrivacy();
}

function requireLogin(generation = currentGeneration()) {
    if (currentGeneration() !== generation) return;
    clearSession();
    if (!window.location.pathname.includes('login') && !window.location.pathname.includes('signup')) {
        window.location.assign('/login');
    }
}

async function rotate(expiredToken: string | null): Promise<boolean> {
    if (loggingOut) return false;
    // Another request/tab may already have replaced this access token.
    if (localStorage.getItem('jwt_token') !== expiredToken) return !!localStorage.getItem('jwt_token');
    const refresh = localStorage.getItem('refresh_token');
    if (!refresh) return false;
    try {
        const response = await transport('/api/refresh-token', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: refresh }), signal: AbortSignal.timeout(15000),
        });
        const data = await response.json();
        if (!response.ok || typeof data.token !== 'string' || typeof data.refresh_token !== 'string') return false;
        // A logout/new login during the request must never be undone by its response.
        if (loggingOut || localStorage.getItem('refresh_token') !== refresh) return false;
        storeTokens(data);
        const storedUser = localStorage.getItem('user');
        if (storedUser && data.role) {
            localStorage.setItem('user', JSON.stringify({
                ...JSON.parse(storedUser),
                role: data.role,
                ...(data.role_key ? { role_key: data.role_key } : {}),
            }));
            window.dispatchEvent(new Event('people:session-changed'));
        }
        return true;
    } catch {
        // Do not retry a refresh whose outcome is unknown: its token may have rotated.
        return false;
    }
}

export function refreshSession(expiredToken = localStorage.getItem('jwt_token')): Promise<boolean> {
    if (!refreshing) {
        const run = (): Promise<boolean> => rotate(expiredToken);
        // Web Locks coordinate tabs when available. The promise also coordinates
        // all requests in this tab on browsers without that API.
        refreshing = Promise.resolve(
            navigator.locks ? navigator.locks.request('people-refresh', run) : run()
        ).finally(() => { refreshing = null; });
    }
    return refreshing;
}

export async function logoutSession() {
    loggingOut = true;
    resetChatPrivacy(); // Hide private output immediately, even if logout is offline/slow.
    const refresh = localStorage.getItem('refresh_token');
    try {
        if (refreshing) await refreshing;
        // Even an already-rotated ancestor authenticates family logout. Capture
        // before awaiting so a failed-refresh cleanup cannot hide it from logout.
        if (refresh) await transport('/api/logout', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: refresh }), signal: AbortSignal.timeout(15000),
        });
    } catch {
        // Local credentials are always removed, including when offline.
    } finally {
        clearSession();
        loggingOut = false;
    }
}

export async function authenticatedFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
    const source = input instanceof Request ? input.url : String(input);
    const url = new URL(source, window.location.origin);
    if (url.origin !== window.location.origin || !url.pathname.startsWith('/api/')) return transport(input, init);
    const publicAuth = ['/api/login', '/api/refresh-token', '/api/logout', '/api/signup',
        '/api/forgot-password', '/api/verify-reset-token', '/api/reset-password-now', '/api/activate-account'];
    if (publicAuth.includes(url.pathname)) return transport(input, init);
    const original = input instanceof Request ? input.clone() : new Request(url);
    const request = new Request(original, init);
    const token = localStorage.getItem('jwt_token');

    // PBA-02: Capture the session generation at request-start.
    const requestGeneration = currentGeneration();

    const send = (access: string | null) => {
        const copy = request.clone();
        const headers = new Headers(copy.headers);
        if (access) headers.set('Authorization', `Bearer ${access}`);
        else headers.delete('Authorization');
        return transport(new Request(copy, { headers }));
    };
    const response = await send(token);
    if (response.status !== 401 && response.status !== 403) return response;
    const data = await response.clone().json().catch(() => ({}));
    if (response.status === 401 && data.code === 'TOKEN_EXPIRED' && token) {
        // PBA-02: Stale generation check — if the session has changed since this
        // request was started (logout / login / account switch), do NOT refresh
        // or retry under the new identity.  Return the original 401 so the caller
        // can handle it, but do NOT clear the new session's credentials.
        if (currentGeneration() !== requestGeneration) {
            return response;
        }
        if (await refreshSession(token)) {
            if (currentGeneration() !== requestGeneration) return response;
            const retried = await send(localStorage.getItem('jwt_token'));
            if (retried.status === 401) requireLogin(requestGeneration);
            return retried; // Exactly one retry, never recurse.
        }
        if (localStorage.getItem('jwt_token') === token) requireLogin(requestGeneration);
    } else if (['SESSION_REVOKED', 'INVALID_TOKEN', 'NO_TOKEN', 'ACCOUNT_INACTIVE', 'TENANT_INACTIVE'].includes(data.code)) {
        // PBA-02: Do not clear a newer session because of a stale response.
        if (currentGeneration() === requestGeneration) {
            requireLogin(requestGeneration);
        }
    }
    return response;
}
