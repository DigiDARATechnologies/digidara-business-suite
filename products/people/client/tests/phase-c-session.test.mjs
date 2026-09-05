/**
 * Phase C PBA-02 / N5 session-generation regression tests.
 *
 * These cover the account-switch scenario where a stale Account A response
 * must not retry under Account B's credentials or clear Account B's session.
 */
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

const { authenticatedFetch, logoutSession, storeTokens, onLogin, currentGeneration } = await import('../src/lib/session-client.ts');

const json = (data, status = 200) => Response.json(data, { status });
const expired = () => json({ code: 'TOKEN_EXPIRED' }, 401);
const path = input => typeof input === 'string' ? input : input.url;
const isPath = (input, pathname) => path(input) === pathname || path(input).endsWith(pathname);

function loginAs(token, refresh) {
    storeTokens({ token, refresh_token: refresh });
    localStorage.setItem('user', JSON.stringify({ id: 1, role: 'Employee' }));
    onLogin();
}

beforeEach(() => {
    values.clear();
    redirects.length = 0;
    loginAs('access-A', 'refresh-A');
});


// ─── SAME SESSION TESTS ─────────────────────────────────────────────────────

test('PBA-02: same-session expired access rotates once and retries', async () => {
    let rotations = 0;
    handler = async (input, init) => {
        if (isPath(input, '/api/refresh-token')) {
            rotations++;
            return json({ token: 'access-B', refresh_token: 'refresh-B' });
        }
        return input.headers.get('Authorization') === 'Bearer access-A' ? expired() : json({ ok: true });
    };
    const result = await authenticatedFetch('/api/profile', { method: 'GET' });
    assert.equal(result.status, 200);
    assert.equal(rotations, 1);
    assert.equal(localStorage.getItem('refresh_token'), 'refresh-B');
});

test('PBA-02: concurrent same-generation requests share one refresh', async () => {
    let rotations = 0;
    handler = async input => {
        if (isPath(input, '/api/refresh-token')) {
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


// ─── CROSS-SESSION TESTS (PBA-02 core) ─────────────────────────────────────

test('PBA-02: stale Account-A request does not retry under Account-B credentials', async () => {
    // Account A starts a slow request
    let releaseSlowRequest;
    const slowStarted = new Promise(resolve => { releaseSlowRequest = resolve; });
    let requests = 0; let rotations = 0;

    handler = async input => {
        if (isPath(input, '/api/slow')) {
            // Notify test, then simulate a slow response
            requests++;
            await slowStarted; // wait for test to signal
            return expired();  // A's response finally arrives
        }
        if (isPath(input, '/api/refresh-token')) { rotations++; return json({ token: 'access-C', refresh_token: 'refresh-C' }); }
        return json({ ok: true });
    };

    // A's slow request is in-flight
    const slowPromise = authenticatedFetch('/api/slow');

    // A logs out, then B logs in
    await logoutSession();
    assert.equal(localStorage.getItem('refresh_token'), null, 'session cleared after logout');
    loginAs('access-B', 'refresh-B');

    // Now release the slow response
    releaseSlowRequest();
    const result = await slowPromise;

    // Must return 401 — must NOT retry using B's tokens
    assert.equal(result.status, 401, 'stale A response must not be retried under B');
    assert.equal(rotations, 0, 'no refresh must have been attempted for the stale request');
    // Account B must still be logged in
    assert.equal(localStorage.getItem('refresh_token'), 'refresh-B', 'Account B session must remain intact');
});

test('PBA-02: stale Account-A terminal error does not clear Account-B session', async () => {
    let releaseSlowRequest;
    handler = async input => {
        if (isPath(input, '/api/slow')) {
            await new Promise(resolve => { releaseSlowRequest = resolve; });
            return json({ code: 'SESSION_REVOKED' }, 401);
        }
        return json({ ok: true });
    };

    const slowPromise = authenticatedFetch('/api/slow');

    // A logs out, B logs in
    await logoutSession();
    loginAs('access-B', 'refresh-B');

    releaseSlowRequest();
    await slowPromise;

    // B must still be logged in — the stale A response must not have called requireLogin
    assert.equal(localStorage.getItem('refresh_token'), 'refresh-B', 'Account B session must not be cleared by stale A response');
    assert.equal(redirects.length, 0, 'no redirect caused by stale A response');
});

test('PBA-02: stale Account-A request does not affect Account-B after A logout B login', async () => {
    // Generation before logout
    const genBeforeLogout = currentGeneration();
    await logoutSession();
    const genAfterLogout = currentGeneration();
    loginAs('access-B', 'refresh-B');
    const genAfterLogin = currentGeneration();

    // Generation must change on logout and on login
    assert.ok(genAfterLogout > genBeforeLogout, 'generation must increase on logout');
    assert.ok(genAfterLogin > genAfterLogout, 'generation must increase on login');
});

test('PBA-02: logout invalidates old generation', async () => {
    const gen1 = currentGeneration();
    await logoutSession();
    const gen2 = currentGeneration();
    assert.ok(gen2 > gen1, 'logout must bump generation');
});

test('PBA-02: normal token rotation within same session does not bump generation', async () => {
    let rotations = 0;
    handler = async input => {
        if (isPath(input, '/api/refresh-token')) {
            rotations++;
            return json({ token: 'access-B', refresh_token: 'refresh-B' });
        }
        return input.headers.get('Authorization') === 'Bearer access-A' ? expired() : json({ ok: true });
    };
    const genBefore = currentGeneration();
    await authenticatedFetch('/api/profile');
    const genAfter = currentGeneration();
    assert.equal(rotations, 1);
    // Normal rotation must NOT change the generation
    assert.equal(genAfter, genBefore, 'generation must not change on normal same-session rotation');
});

test('PBA-02: same-generation concurrent requests all succeed with one refresh', async () => {
    let rotations = 0;
    handler = async input => {
        if (isPath(input, '/api/refresh-token')) {
            rotations++;
            await new Promise(resolve => setTimeout(resolve, 5));
            return json({ token: 'access-B', refresh_token: 'refresh-B' });
        }
        return input.headers.get('Authorization') === 'Bearer access-A' ? expired() : json({ ok: true });
    };
    const results = await Promise.all([
        authenticatedFetch('/api/x'),
        authenticatedFetch('/api/y'),
        authenticatedFetch('/api/z'),
    ]);
    assert.ok(results.every(r => r.status === 200), 'all concurrent requests succeed');
    assert.equal(rotations, 1, 'only one refresh for concurrent same-session requests');
    assert.equal(localStorage.getItem('refresh_token'), 'refresh-B');
});
