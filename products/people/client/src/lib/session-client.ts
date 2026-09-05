/** Shared by explicit API calls and the global interceptor. No cookie credentials. */
const transport = globalThis.fetch.bind(globalThis);
let refreshing: Promise<boolean> | null = null;
let loggingOut = false;

export function clearSession() {
    localStorage.removeItem('jwt_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user');
    window.dispatchEvent(new Event('people:session-changed'));
}

export function storeTokens(data: { token: string; refresh_token: string }) {
    localStorage.setItem('jwt_token', data.token);
    localStorage.setItem('refresh_token', data.refresh_token);
}

function requireLogin() {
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
            localStorage.setItem('user', JSON.stringify({ ...JSON.parse(storedUser), role: data.role }));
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
        const run = () => rotate(expiredToken);
        // Web Locks coordinate tabs when available. The promise also coordinates
        // all requests in this tab on browsers without that API.
        refreshing = (navigator.locks ? navigator.locks.request('people-refresh', run) : run())
            .finally(() => { refreshing = null; });
    }
    return refreshing;
}

export async function logoutSession() {
    loggingOut = true;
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
        if (await refreshSession(token)) {
            const retried = await send(localStorage.getItem('jwt_token'));
            if (retried.status === 401) requireLogin();
            return retried; // Exactly one retry, never recurse.
        }
        if (localStorage.getItem('jwt_token') === token) requireLogin();
    } else if (['SESSION_REVOKED', 'INVALID_TOKEN', 'NO_TOKEN', 'ACCOUNT_INACTIVE', 'TENANT_INACTIVE'].includes(data.code)) {
        requireLogin();
    }
    return response;
}
