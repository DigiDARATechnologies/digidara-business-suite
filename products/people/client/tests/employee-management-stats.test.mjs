import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const page = readFileSync(new URL('../src/pages/employees/profiles.tsx', import.meta.url), 'utf8');

test('employee management summary cards use the unfiltered server statistics', () => {
  assert.ok(page.includes('getStats().catch(() => null)'));
  assert.ok(page.includes('employeeStats?.total'));
  assert.ok(page.includes('employeeStats?.active'));
  assert.ok(page.includes('employeeStats?.new_this_month'));
});

test('currently active definition is visible to administrators', () => {
  assert.ok(page.includes('Active, not on approved leave today'));
});

test('leave filter is backed by approved leave requests for today', () => {
  assert.ok(page.includes('<option value="On Leave">On Leave</option>'));
  assert.ok(!page.includes('<option value="Approved Leave Today">On Approved Leave Today</option>'));
});

test('quick edit sends a designation without overwriting the permission role', () => {
  const payload = page.match(/const payload = \{([\s\S]*?)\n\s*\};/)?.[1] || '';
  assert.match(payload, /designation:\s*formData\.designation\.trim\(\)/);
  assert.doesNotMatch(payload, /^\s*role\s*:/m);
  assert.ok(page.includes('name="designation"'));
});

test('employee directory displays the tenant-local employee number', () => {
  assert.ok(page.includes('#{emp.employeeNumber ?? emp.id}'));
  assert.ok(page.includes('/employees/profile/${emp.id}'));
});
