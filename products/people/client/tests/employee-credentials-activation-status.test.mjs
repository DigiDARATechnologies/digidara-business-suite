import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const page = readFileSync(new URL('../src/pages/employees/credentials.tsx', import.meta.url), 'utf8');
const route = readFileSync(new URL('../../backend/routes/auth.py', import.meta.url), 'utf8');

test('credentials API exposes membership-derived pending activation status', () => {
  assert.match(route, /WHEN tm\.status='ACTIVATION_REQUIRED' THEN 'Pending Activation'/);
  assert.match(route, /END as display_status/);
});

test('pending activation accounts are distinct from genuinely suspended accounts', () => {
  assert.match(page, /getCredentialDisplayStatus\(c\) === "Pending Activation"/);
  assert.match(page, /getCredentialDisplayStatus\(c\) === "Suspended"/);
  assert.ok(page.includes('Pending activation'));
  assert.ok(page.includes('Invite not accepted'));
});

test('activation resend is limited to activation-required memberships', () => {
  const condition = 'membership_status === "ACTIVATION_REQUIRED"';
  assert.ok(page.split(condition).length >= 3);
});
