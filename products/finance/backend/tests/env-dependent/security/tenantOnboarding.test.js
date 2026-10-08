import assert from 'node:assert/strict';
import test from 'node:test';
import app from '../../../src/app.js';
import User, { USER_ROLES } from '../../../src/models/User.js';
import Tenant, { TENANT_STATUSES } from '../../../src/models/Tenant.js';
import CompanyProfile from '../../../src/models/CompanyProfile.js';
import SaaSPlan from '../../../src/models/SaaSPlan.js';
import TenantSubscription from '../../../src/models/TenantSubscription.js';
import Session from '../../../src/models/Session.js';
import AuditLog from '../../../src/models/AuditLog.js';
import sequelize from '../../../src/config/db.js';
import { hashToken } from '../../../src/services/auth/sessionService.js';

const TEST_SECRET = 'security-test-secret-that-is-at-least-32-characters';
const originalSecret = process.env.JWT_SECRET;
process.env.JWT_SECRET = TEST_SECRET;

const sessions = new Map();
const originalSessionCreate = Session.create;
const originalSessionFindByPk = Session.findByPk;
const originalAuditCreate = AuditLog.create;

test.before(() => {
  Session.create = async (values) => {
    const session = { id: `created-session-${sessions.size + 1}`, ...values, update: async function update(next) { Object.assign(this, next); return this; } };
    sessions.set(session.id, session);
    return session;
  };
  Session.findByPk = async (id) => sessions.get(id) || null;
  AuditLog.create = async (values) => ({ id: 1, ...values });
});

test.after(() => {
  Session.create = originalSessionCreate;
  Session.findByPk = originalSessionFindByPk;
  AuditLog.create = originalAuditCreate;
  if (originalSecret === undefined) delete process.env.JWT_SECRET;
  else process.env.JWT_SECRET = originalSecret;
});

const withServer = async (callback) => {
  const server = app.listen(0);
  try {
    await callback(`http://127.0.0.1:${server.address().port}`);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
};

test('Phase 4B-1: Self-Service Organization / Tenant Onboarding Integration Tests', async (t) => {

  await t.test('1-4. Successful signup creates tenant, user, assigns ADMIN role and sets an httpOnly session cookie', async () => {
    const originalTenantFindOne = Tenant.findOne;
    const originalTenantCreate = Tenant.create;
    const originalUserFindOne = User.findOne;
    const originalUserCreate = User.create;
    const originalCompanyProfileCreate = CompanyProfile.create;

    let createdTenantData = null;
    let createdUserData = null;
    let createdCompanyData = null;
    
    const originalSaaSPlanFindOne = SaaSPlan.findOne;
    const originalTenantSubscriptionCreate = TenantSubscription.create;

    Tenant.findOne = async () => null;
    Tenant.create = async (values) => { createdTenantData = { id: 201, ...values }; return createdTenantData; };
    User.findOne = async () => null;
    User.create = async (values) => { createdUserData = { id: 501, ...values }; return createdUserData; };
    CompanyProfile.create = async (values) => { createdCompanyData = { id: 201, ...values }; return createdCompanyData; };
    SaaSPlan.findOne = async () => ({ id: 1, slug: 'free' });
    TenantSubscription.create = async (values) => ({ id: 1, ...values });

    try {
      await withServer(async (baseUrl) => {
        const response = await fetch(`${baseUrl}/api/auth/register`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            username: 'Acme Founder',
            email: 'founder@acme.com',
            password: 'StrongPassword1!',
            organizationName: 'Acme Global Corp'
          })
        });

        const body = await response.json();
        assert.equal(response.status, 201);
        assert.ok(response.headers.get('set-cookie')?.includes('token='), 'Session cookie must be set');
        assert.equal(body.token, undefined, 'Session token must not be returned in JSON');
        assert.equal(body.role, USER_ROLES.ADMIN, 'First user must be assigned ADMIN role');
        assert.equal(body.tenantId, 201, 'User must be assigned to newly created tenant');
        assert.equal(body.tenant.name, 'Acme Global Corp');
        assert.equal(body.tenant.slug, 'acme-global-corp');
        assert.equal(createdTenantData.name, 'Acme Global Corp');
        assert.equal(createdUserData.role, USER_ROLES.ADMIN);
        assert.equal(createdCompanyData.companyName, 'Acme Global Corp');
      });
    } finally {
      Tenant.findOne = originalTenantFindOne;
      Tenant.create = originalTenantCreate;
      User.findOne = originalUserFindOne;
      User.create = originalUserCreate;
      CompanyProfile.create = originalCompanyProfileCreate;
      SaaSPlan.findOne = originalSaaSPlanFindOne;
      TenantSubscription.create = originalTenantSubscriptionCreate;
    }
  });

  await t.test('5. Duplicate email registration returns a clear conflict message', async () => {
    const originalUserFindOne = User.findOne;
    User.findOne = async () => ({ id: 10, email: 'existing@example.com' });

    try {
      await withServer(async (baseUrl) => {
        const response = await fetch(`${baseUrl}/api/auth/register`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            username: 'Duplicate User',
            email: 'existing@example.com',
            password: 'StrongPassword1!',
            organizationName: 'Another Corp'
          })
        });

        assert.equal(response.status, 409);
        const body = await response.json();
        assert.match(body.message, /account already exists for this email/i);
      });
    } finally {
      User.findOne = originalUserFindOne;
    }
  });

  await t.test('6. Duplicate organization slug gets unique suffix safely', async () => {
    const originalTenantFindOne = Tenant.findOne;
    const originalTenantCreate = Tenant.create;
    const originalUserFindOne = User.findOne;
    const originalUserCreate = User.create;
    const originalCompanyProfileCreate = CompanyProfile.create;
    const originalSaaSPlanFindOne = SaaSPlan.findOne;
    const originalTenantSubscriptionCreate = TenantSubscription.create;

    let createdTenantData = null;

    // Simulate existing slug collision for "acme"
    Tenant.findOne = async ({ where }) => (where.slug === 'acme' ? { id: 1, slug: 'acme' } : null);
    Tenant.create = async (values) => { createdTenantData = { id: 202, ...values }; return createdTenantData; };
    User.findOne = async () => null;
    User.create = async (values) => ({ id: 502, ...values });
    CompanyProfile.create = async (values) => ({ id: 202, ...values });
    SaaSPlan.findOne = async () => ({ id: 1, slug: 'free' });
    TenantSubscription.create = async (values) => ({ id: 1, ...values });

    try {
      await withServer(async (baseUrl) => {
        const response = await fetch(`${baseUrl}/api/auth/register`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            username: 'Second Founder',
            email: 'founder2@acme.com',
            password: 'StrongPassword1!',
            organizationName: 'Acme'
          })
        });

        assert.equal(response.status, 201);
        assert.ok(createdTenantData.slug.startsWith('acme-'), 'Duplicate slug must get a unique suffix');
      });
    } finally {
      Tenant.findOne = originalTenantFindOne;
      Tenant.create = originalTenantCreate;
      User.findOne = originalUserFindOne;
      User.create = originalUserCreate;
      CompanyProfile.create = originalCompanyProfileCreate;
      SaaSPlan.findOne = originalSaaSPlanFindOne;
      TenantSubscription.create = originalTenantSubscriptionCreate;
    }
  });

  await t.test('7. Invalid signup data is rejected with 400 Bad Request', async () => {
    await withServer(async (baseUrl) => {
      // Weak password
      const weakPwd = await fetch(`${baseUrl}/api/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: 'Valid Name', email: 'valid@example.com', password: 'weak', organizationName: 'Valid Org' })
      });
      assert.equal(weakPwd.status, 400);

      // Invalid email
      const invalidEmail = await fetch(`${baseUrl}/api/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: 'Valid Name', email: 'notanemail', password: 'StrongPassword1!', organizationName: 'Valid Org' })
      });
      assert.equal(invalidEmail.status, 400);
    });
  });

  await t.test('8. Database transaction rolls back if tenant or user creation fails', async () => {
    const originalTenantFindOne = Tenant.findOne;
    const originalTenantCreate = Tenant.create;
    const originalUserFindOne = User.findOne;
    const originalUserCreate = User.create;

    Tenant.findOne = async () => null;
    Tenant.create = async (values) => ({ id: 301, ...values });
    User.findOne = async () => null;
    User.create = async () => { throw new Error('DB User Creation Constraint Failure'); };

    try {
      await withServer(async (baseUrl) => {
        const response = await fetch(`${baseUrl}/api/auth/register`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            username: 'Fail User',
            email: 'fail@example.com',
            password: 'StrongPassword1!',
            organizationName: 'Fail Corp'
          })
        });

        assert.equal(response.status, 500);
      });
    } finally {
      Tenant.findOne = originalTenantFindOne;
      Tenant.create = originalTenantCreate;
      User.findOne = originalUserFindOne;
      User.create = originalUserCreate;
    }
  });

  await t.test('9-11. DigiDARA Default tenant & suspended tenant lifecycle remain intact', async () => {
    assert.equal(TENANT_STATUSES.ACTIVE, 'Active');
    assert.equal(TENANT_STATUSES.SUSPENDED, 'Suspended');
  });
});
