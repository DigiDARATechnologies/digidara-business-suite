import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('../src/pages/settings.tsx', import.meta.url), 'utf8');
const checkinSource = readFileSync(new URL('../src/hooks/use-checkin-reliable.ts', import.meta.url), 'utf8');
const employeeAttendanceSource = readFileSync(new URL('../src/pages/employee/attendance.tsx', import.meta.url), 'utf8');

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

test('each organization can configure its own primary office geofence', () => {
  assert.ok(source.includes('office_latitude: compData.data.office_latitude'));
  assert.ok(source.includes('office_longitude: compData.data.office_longitude'));
  assert.ok(source.includes('geofence_radius_meters: compData.data.geofence_radius_meters'));
  assert.ok(source.includes('Primary office geofence'));
  assert.ok(source.includes('Allowed Radius (metres)'));
});

test('settings do not contain a shared office coordinate fallback', () => {
  assert.equal(source.includes('10.8315'), false);
  assert.equal(source.includes('78.6937'), false);
  assert.equal(checkinSource.includes('OFFICE_LATITUDE'), false);
  assert.equal(checkinSource.includes('OFFICE_LONGITUDE'), false);
  assert.equal(checkinSource.includes('BYPASS_GEOFENCING'), false);
  assert.ok(checkinSource.includes('organization’s office fence'));
});

test('employee attendance exposes office geofence check-in and check-out controls', () => {
  assert.ok(employeeAttendanceSource.includes('Office Check In'));
  assert.ok(employeeAttendanceSource.includes('Office Check Out'));
  assert.ok(employeeAttendanceSource.includes('handleCheckInToggle'));
  assert.ok(employeeAttendanceSource.includes('organization’s configured GPS geofence'));
});
