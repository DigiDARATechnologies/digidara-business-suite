import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../src/App.tsx', import.meta.url), 'utf8');
const layout = readFileSync(new URL('../src/components/layout.tsx', import.meta.url), 'utf8');
const guard = readFileSync(new URL('../src/components/protected-route.tsx', import.meta.url), 'utf8');
const list = readFileSync(new URL('../src/pages/platform/organizations.tsx', import.meta.url), 'utf8');
const details = readFileSync(new URL('../src/pages/platform/organization-details.tsx', import.meta.url), 'utf8');

test('platform pages use a dedicated PLATFORM_SUPER_ADMIN route guard', () => {
  assert.ok(app.includes('path="/platform/organizations"'));
  assert.ok(app.includes('path="/platform/organizations/:id"'));
  assert.ok(app.match(/platformOnly=\{true\}/g)?.length === 2);
  assert.ok(guard.includes('user.role_key === "PLATFORM_SUPER_ADMIN"'));
});

test('platform navigation is hidden unless the exact platform role is present', () => {
  assert.ok(layout.includes('user?.role_key === "PLATFORM_SUPER_ADMIN"'));
  assert.ok(layout.includes('isPlatformAdmin ? [...platformMenuItems, ...menuItems] : menuItems'));
});

test('organization UI supports search, pagination, details and status updates', () => {
  assert.ok(list.includes('/api/platform/organizations?'));
  assert.ok(list.includes('Search name, slug, or administrator email'));
  assert.ok(list.includes('pagination.total_pages'));
  assert.ok(list.includes('/status'));
  assert.ok(details.includes('/api/platform/organizations/${tenantId}'));
  assert.ok(details.includes('Recent organization audit events'));
  assert.ok(list.includes('Create and invite admin'));
  assert.ok(details.includes('Add and invite'));
  assert.ok(details.includes('Delete organization'));
  assert.ok(details.includes('confirm_email'));
  assert.ok(details.includes('confirm_slug'));
  assert.ok(details.includes('/employees/${employee.id}/status'));
  assert.ok(details.includes('Suspend'));
  assert.ok(details.includes('Activate'));
  assert.ok(details.includes('Delete permanently'));
});

test('safe first version does not implement tenant impersonation or switching', () => {
  const source = `${list}\n${details}`.toLowerCase();
  assert.equal(source.includes('impersonat'), false);
  assert.equal(source.includes('switch organization'), false);
});
