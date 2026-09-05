import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';

const values = new Map();
globalThis.localStorage = {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, String(value)),
    removeItem: key => values.delete(key),
};
const redirects = [];
globalThis.window = {
    location: { origin: 'https://people.example', pathname: '/dashboard', assign: url => redirects.push(url) },
    dispatchEvent() {},
};
Object.defineProperty(globalThis, 'navigator', { configurable: true, value: {} });
let handler;
globalThis.fetch = (...args) => handler(...args);
const { authenticatedFetch, logoutSession, storeTokens } = await import('../src/lib/session-client.ts');
const json = (data, status = 200) => Response.json(data, { status });
const expired = () => json({ code: 'TOKEN_EXPIRED' }, 401);
const path = input => typeof input === 'string' ? input : input.url;
const assertCredentialsCleared = () => {
    assert.equal(localStorage.getItem('jwt_token'), null);
    assert.equal(localStorage.getItem('refresh_token'), null);
    assert.equal(localStorage.getItem('user'), null);
};

beforeEach(() => {
    values.clear(); redirects.length = 0;
    storeTokens({ token: 'access-A', refresh_token: 'refresh-A' });
    localStorage.setItem('user', JSON.stringify({ id: 1, role: 'Employee' }));
});

test('expired access rotates once and retries the original method/body', async () => {
    let rotations = 0; let requests = 0;
    handler = async (input, init) => {
        if (path(input) === '/api/refresh-token') {
            rotations++;
            assert.equal(JSON.parse(init.body).refresh_token, 'refresh-A');
            return json({ token: 'access-B', refresh_token: 'refresh-B' });
        }
        requests++;
        assert.equal(input.method, 'POST');
        assert.equal(await input.text(), '{"phone":"123"}');
        return input.headers.get('Authorization') === 'Bearer access-A' ? expired() : json({ ok: true });
    };
    const result = await authenticatedFetch('/api/profile', { method: 'POST', body: '{"phone":"123"}' });
    assert.equal(result.status, 200);
    assert.equal(rotations, 1); assert.equal(requests, 2);
    assert.equal(localStorage.getItem('refresh_token'), 'refresh-B');
});

test('concurrent expired requests share one rotation', async () => {
    let rotations = 0;
    handler = async input => {
        if (path(input) === '/api/refresh-token') {
            rotations++;
            await new Promise(resolve => setTimeout(resolve, 10));
            return json({ token: 'access-B', refresh_token: 'refresh-B' });
        }
        return input.headers.get('Authorization') === 'Bearer access-A' ? expired() : json({ ok: true });
    };
    const results = await Promise.all([authenticatedFetch('/api/a'), authenticatedFetch('/api/b')]);
    assert.deepEqual(results.map(r => r.status), [200, 200]);
    assert.equal(rotations, 1);
});

test('failed refresh clears every credential and requires login', async () => {
    let rotations = 0;
    handler = async input => {
        if (path(input) === '/api/refresh-token') { rotations++; return json({ code: 'SESSION_INVALID' }, 401); }
        return expired();
    };
    assert.equal((await authenticatedFetch('/api/profile')).status, 401);
    assert.equal(rotations, 1); assertCredentialsCleared();
    assert.deepEqual(redirects, ['/login']);
});

test('retry rejection does not recurse into another refresh', async () => {
    let rotations = 0; let requests = 0;
    handler = async input => {
        if (path(input) === '/api/refresh-token') { rotations++; return json({ token: 'access-B', refresh_token: 'refresh-B' }); }
        requests++; return expired();
    };
    assert.equal((await authenticatedFetch('/api/profile')).status, 401);
    assert.equal(rotations, 1); assert.equal(requests, 2); assertCredentialsCleared();
});

test('ordinary permission denial does not refresh or clear the session', async () => {
    handler = async () => json({ code: 'FORBIDDEN' }, 403);
    assert.equal((await authenticatedFetch('/api/admin')).status, 403);
    assert.equal(localStorage.getItem('refresh_token'), 'refresh-A');
});

test('logout sends refresh credential and clears locally even when offline', async () => {
    handler = async (input, init) => {
        assert.equal(path(input), '/api/logout');
        assert.equal(JSON.parse(init.body).refresh_token, 'refresh-A');
        throw new Error('offline');
    };
    await logoutSession();
    assertCredentialsCleared();
});

test('an in-flight refresh cannot restore credentials after logout', async () => {
    let logouts = 0;
    let release; let started;
    const ready = new Promise(resolve => { started = resolve; });
    handler = async input => {
        if (path(input) === '/api/refresh-token') {
            started();
            await new Promise(resolve => { release = resolve; });
            return json({ token: 'access-B', refresh_token: 'refresh-B' });
        }
        if (path(input) === '/api/logout') { logouts++; return json({ success: true }); }
        return expired();
    };
    const request = authenticatedFetch('/api/profile');
    await ready;
    const logout = logoutSession();
    release();
    await Promise.all([request, logout]);
    assertCredentialsCleared();
    assert.equal(logouts, 1);
});

test('external requests never receive browser session credentials', async () => {
    handler = async (input, init) => {
        assert.equal(input, 'https://external.example/api/profile');
        assert.equal(init, undefined);
        return json({ ok: true });
    };
    await authenticatedFetch('https://external.example/api/profile');
});

test('delayed expiry response uses tokens already rotated by another request', async () => {
    let rotations = 0; let release;
    handler = async input => {
        if (path(input) === '/api/refresh-token') { rotations++; return json({ token: 'access-B', refresh_token: 'refresh-B' }); }
        if (input.headers.get('Authorization') === 'Bearer access-B') return json({ ok: true });
        if (input.url.endsWith('/slow')) await new Promise(resolve => { release = resolve; });
        return expired();
    };
    const slow = authenticatedFetch('/api/slow');
    await authenticatedFetch('/api/fast');
    release();
    assert.equal((await slow).status, 200);
    assert.equal(rotations, 1);
});
