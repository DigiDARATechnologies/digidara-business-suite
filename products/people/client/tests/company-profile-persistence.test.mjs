import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('../src/pages/company-profile.tsx', import.meta.url), 'utf8');

test('company profile loads and saves through the tenant-scoped company API', () => {
  assert.ok(source.includes("fetchWithAuth('/api/company/')"));
  assert.ok(source.includes("method: 'POST'"));
  assert.ok(source.includes('profile_details: profileDetails'));
});

test('company profile has no DigiDARA or founder content hard-coded in the page', () => {
  for (const forbidden of ['DigiDARA Technologies Private Limited', 'U85499TN2024PTC175103', 'Senthil Rajamarthandan']) {
    assert.equal(source.includes(forbidden), false, forbidden);
  }
});

test('editable field component is stable and declared outside the page component', () => {
  assert.ok(source.indexOf('function Field(') < source.indexOf('export default function CompanyProfile()'));
  assert.equal(source.includes('const Field ='), false);
});

test('empty workspaces show neutral missing-detail states', () => {
  assert.ok(source.includes('Not provided'));
  assert.ok(source.includes('Leadership details not provided'));
});
