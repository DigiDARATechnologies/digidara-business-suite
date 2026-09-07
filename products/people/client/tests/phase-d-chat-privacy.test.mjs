import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const values = new Map();
globalThis.localStorage = {
  get length() { return values.size; },
  key: i => [...values.keys()][i] ?? null,
  getItem: key => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, String(value)),
  removeItem: key => values.delete(key),
};
const events = new EventTarget();
globalThis.window = {
  location: { origin: 'https://people.example', pathname: '/dashboard', assign() {} },
  dispatchEvent: event => events.dispatchEvent(event),
  addEventListener: (...args) => events.addEventListener(...args),
  removeEventListener: (...args) => events.removeEventListener(...args),
};
Object.defineProperty(globalThis, 'navigator', { configurable: true, value: {} });
let transport = async () => Response.json({ success: true });
globalThis.fetch = (...args) => transport(...args);
values.set('digidara_chatbot_history_v2:old-user', 'PRIVATE_UPGRADE_MARKER');
const session = await import('../src/lib/session-client.ts');
const privacy = await import('../src/lib/chat-privacy.ts');
const upgradeWasPurged = !values.has('digidara_chatbot_history_v2:old-user');
const capture = () => ({ controller: new AbortController(), epoch: privacy.chatPrivacyEpoch(), generation: session.currentGeneration() });
const current = r => privacy.chatRequestIsCurrent(r.controller, r.epoch, r.generation, session.currentGeneration());

beforeEach(() => {
  values.clear();
  transport = async () => Response.json({ success: true });
  session.storeTokens({ token: 'access-A', refresh_token: 'refresh-A' });
  values.set('user', JSON.stringify({ id: 1 }));
  session.onLogin();
});

test('upgrade purges unclassified history before any widget restores it', () => {
  assert.equal(upgradeWasPurged, true);
  for (const key of ['digidara_chatbot_history_v2:A', 'digidara_chatbot_history_v2:public', 'digidara_chatbot_session_v1']) values.set(key, 'PRIVATE_OLD');
  values.set('theme', 'dark');
  privacy.purgeLegacyChatHistory();
  assert.equal([...values.keys()].some(k => k.startsWith('digidara_chatbot_')), false);
  assert.equal(values.get('theme'), 'dark');
});

test('logout invalidates private request before slow network completion', async () => {
  const request = capture();
  let finish;
  transport = () => new Promise(resolve => { finish = resolve; });
  values.set('digidara_chatbot_history_v2:A', 'PRIVATE_LOGOUT');
  const logout = session.logoutSession();
  assert.equal(current(request), false);
  assert.equal(values.has('digidara_chatbot_history_v2:A'), false);
  finish(Response.json({ success: true }));
  await logout;
  assert.equal(current(request), false);
});

test('account switch rejects delayed Account A output and accepts new B request', async () => {
  const old = capture();
  let resolve;
  const late = new Promise(done => { resolve = done; });
  session.storeTokens({ token: 'access-B', refresh_token: 'refresh-B' });
  values.set('user', JSON.stringify({ id: 2 }));
  session.onLogin();
  const displayed = [];
  resolve('PRIVATE_A');
  const result = await late;
  if (current(old)) displayed.push(result);
  assert.deepEqual(displayed, []);
  assert.equal(current(capture()), true);
});

test('same-session refresh retains current in-memory conversation', () => {
  const request = capture();
  session.storeTokens({ token: 'rotated-A', refresh_token: 'rotated-refresh-A' });
  assert.equal(current(request), true);
});

test('cross-tab session generation invalidates old output and notifies view', () => {
  const request = capture(); let calls = 0;
  const unsubscribe = privacy.subscribeChatPrivacy(() => calls++);
  values.set('people_session_generation', String(request.generation + 1));
  window.dispatchEvent(new Event('storage'));
  assert.equal(current(request), false);
  assert.equal(calls, 1);
  unsubscribe();
  window.dispatchEvent(new Event('storage'));
  assert.equal(calls, 1);
});

test('abort prevents late output after new-chat or unmount', () => {
  const request = capture(); request.controller.abort();
  assert.equal(current(request), false);
});

test('storage denial cannot cause unsafe restoration', () => {
  const key = localStorage.key;
  localStorage.key = () => { throw new Error('denied'); };
  assert.doesNotThrow(() => privacy.purgeLegacyChatHistory());
  localStorage.key = key;
});

test('widget wiring keeps text in memory and sends only current message', () => {
  const source = readFileSync(new URL('../src/components/ChatbotWidget.tsx', import.meta.url), 'utf8');
  assert.equal(source.includes('localStorage.setItem'), false);
  assert.equal(source.includes('historyStorageKey'), false);
  assert.equal(source.includes('JSON.stringify({ message: trimmed, history'), false);
  assert.ok(source.includes('chatRequestIsCurrent('));
  assert.ok(source.includes('useSyncExternalStore(subscribeChatPrivacy'));
  assert.ok(source.includes('<ChatbotSession key='));
});
