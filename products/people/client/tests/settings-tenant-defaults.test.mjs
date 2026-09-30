import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('../src/pages/settings.tsx', import.meta.url), 'utf8');

test('settings contains no organization-specific fallback data', () => {
  for (const forbidden of [
    'DigiDARA Technologies',
    'Periyasamy Tower',
    'REG-2024-889',
    'support@digidaratechnologies.com',
  ]) {
    assert.equal(source.includes(forbidden), false, forbidden);
  }
});

test('company values are replaced from the tenant-scoped API without stale text fallbacks', () => {
  assert.ok(source.includes("fetchWithAuth('/api/company/')"));
  assert.ok(source.includes('company_name: compData.data.company_name ?? ""'));
  assert.ok(source.includes('support_email: compData.data.support_email ?? ""'));
  assert.equal(source.includes('compData.data.company_name || prev.company_name'), false);
});

test('settings labels communicate organization scope', () => {
  assert.ok(source.includes('Organization Settings'));
  assert.ok(source.includes('Current organization configuration and company profile'));
  assert.equal(source.includes('Global Settings'), false);
});

test('missing employee department is not silently changed to Staff', () => {
  assert.equal(source.includes('user?.department || "Staff"'), false);
});
