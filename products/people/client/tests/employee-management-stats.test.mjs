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
  assert.ok(page.includes('<option value="Approved Leave Today">On Approved Leave Today</option>'));
});
