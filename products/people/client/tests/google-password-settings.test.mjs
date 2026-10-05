import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const settings = readFileSync(new URL('../src/pages/settings.tsx', import.meta.url), 'utf8');

test('Google-linked accounts use the verified reset flow to set a People password', () => {
  assert.match(settings, /has_google_identity/);
  assert.match(settings, /has_people_password/);
  assert.match(settings, /This account signs in with Google/);
  assert.match(settings, /Set People Password/);
  assert.match(settings, /forgot-password\?email=/);
});
