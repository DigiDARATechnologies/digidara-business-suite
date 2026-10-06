import assert from 'node:assert/strict';
import test from 'node:test';
import { buildInvitationUrl, resolveFrontendUrl } from '../../../src/config/frontendUrl.js';
import { requireProductionSmtp } from '../../../src/config/smtp.js';
import { validatePasswordPolicy } from '../../../src/services/auth/passwordPolicy.js';
import fs from 'node:fs';

test('production invitation URL uses the configured public frontend URL', () => {
  const env = { NODE_ENV: 'production', FRONTEND_URL: 'https://finance.example.com/' };
  assert.equal(
    buildInvitationUrl('token with spaces', env),
    'https://finance.example.com/accept-invitation?token=token+with+spaces',
  );
});

test('production invitation URL can be inferred from a non-local CORS origin', () => {
  const env = {
    NODE_ENV: 'production',
    CORS_ORIGINS: 'http://localhost:5173,https://finance.digidaraaiagents.com',
  };
  assert.equal(resolveFrontendUrl(env), 'https://finance.digidaraaiagents.com');
});

test('production rejects a localhost-only invitation URL', () => {
  assert.throws(
    () => resolveFrontendUrl({ NODE_ENV: 'production', FRONTEND_URL: 'http://localhost:5173' }),
    /FRONTEND_URL must be configured/,
  );
});

test('production email delivery requires complete SMTP configuration', () => {
  assert.throws(
    () => requireProductionSmtp({ NODE_ENV: 'production', SMTP_HOST: 'smtp.example.com' }),
    /SMTP_USER, SMTP_PASS, SMTP_FROM_EMAIL/,
  );

  const config = requireProductionSmtp({
    NODE_ENV: 'production',
    SMTP_HOST: 'smtp.example.com',
    SMTP_PORT: '587',
    SMTP_USER: 'mailer',
    SMTP_PASS: 'secret',
    SMTP_FROM_EMAIL: 'billing@example.com',
  });
  assert.equal(config.host, 'smtp.example.com');
  assert.deepEqual(config.missing, []);
});

test('invitation notifications provide required delivery tracking fields', () => {
  const source = fs.readFileSync(new URL('../../../src/services/team/teamInvitationService.js', import.meta.url), 'utf8');
  const calls = source.match(/sendEmailNotification\(\{[\s\S]*?\}\);/g) || [];

  assert.equal(calls.length, 2);
  for (const call of calls) {
    assert.match(call, /entityType:\s*'TenantInvitation'/);
    assert.match(call, /entityId:/);
    assert.match(call, /scheduledDate:/);
  }
});

test('invitation acceptance uses the shared password policy without importing an auth controller', () => {
  assert.doesNotThrow(() => validatePasswordPolicy('StrongPass1!'));
  assert.throws(() => validatePasswordPolicy('password'), /too common/);

  const source = fs.readFileSync(new URL('../../../src/services/team/teamInvitationService.js', import.meta.url), 'utf8');
  assert.doesNotMatch(source, /authController\.js/);
  assert.match(source, /services\/auth\/passwordPolicy\.js|\.\.\/auth\/passwordPolicy\.js/);
});
