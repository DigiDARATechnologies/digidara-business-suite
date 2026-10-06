import assert from 'node:assert/strict';
import test from 'node:test';
import CompanyProfile from '../../../src/models/CompanyProfile.js';
import { normalizeCompanyLogoDataUrl } from '../../../src/controllers/settings/settingsController.js';
import { migrations } from '../../../src/config/migrations.js';

const dataUrl = (mime, bytes) => `data:image/${mime};base64,${Buffer.from(bytes).toString('base64')}`;

test('Company Profile model and migration persist logo data per tenant', () => {
  assert.equal(CompanyProfile.rawAttributes.logoDataUrl.type.toString(), 'MEDIUMTEXT');
  assert.equal(CompanyProfile.rawAttributes.tenantId.allowNull, false);
  assert.ok(migrations.some(([name]) => name === '20261006000100-add-company-profile-logo.js'));
});

test('valid PNG and JPG logo data is accepted and removal remains explicit', () => {
  const png = dataUrl('png', [137, 80, 78, 71, 13, 10, 26, 10, 1]);
  const jpeg = dataUrl('jpeg', [255, 216, 255, 224, 1]);
  assert.equal(normalizeCompanyLogoDataUrl(png), png);
  assert.equal(normalizeCompanyLogoDataUrl(jpeg), jpeg);
  assert.equal(normalizeCompanyLogoDataUrl(null), null);
  assert.equal(normalizeCompanyLogoDataUrl(undefined), undefined);
});

test('invalid, mismatched, and oversized logo data is rejected', () => {
  assert.throws(() => normalizeCompanyLogoDataUrl('https://example.com/logo.png'), /valid PNG or JPG/);
  assert.throws(() => normalizeCompanyLogoDataUrl(dataUrl('png', [255, 216, 255, 224])), /does not match/);
  const oversized = dataUrl('jpeg', Buffer.concat([Buffer.from([255, 216, 255]), Buffer.alloc((2 * 1024 * 1024) + 1)]));
  assert.throws(() => normalizeCompanyLogoDataUrl(oversized), /2 MB or less/);
});
