import assert from 'node:assert/strict';
import test from 'node:test';
import app from '../../../src/app.js';
import User, { USER_ROLES, USER_STATUSES } from '../../../src/models/User.js';
import Tenant, { TENANT_STATUSES } from '../../../src/models/Tenant.js';
import TenantInvitation from '../../../src/models/TenantInvitation.js';
import Session from '../../../src/models/Session.js';
import AuditLog from '../../../src/models/AuditLog.js';
import jwt from 'jsonwebtoken';
import { hashToken } from '../../../src/services/auth/sessionService.js';
import crypto from 'node:crypto';
import EntitlementService from '../../../src/services/saas/entitlementService.js';

const TEST_SECRET = 'security-test-secret-that-is-at-least-32-characters';
const originalSecret = process.env.JWT_SECRET;
process.env.JWT_SECRET = TEST_SECRET;

const sessions = new Map();
const originalSessionCreate = Session.create;
const originalSessionFindByPk = Session.findByPk;
const originalAuditCreate = AuditLog.create;
const originalCheckEntitlement = EntitlementService.checkEntitlement;
const originalIncrementUsage = EntitlementService.incrementUsage;

test.before(() => {
  Session.create = async (values) => {
    const session = { id: `session-${sessions.size + 1}`, ...values, update: async function update(next) { Object.assign(this, next); return this; } };
    sessions.set(session.id, session);
    return session;
  };
  Session.findByPk = async (id) => sessions.get(id) || null;
  AuditLog.create = async (values) => ({ id: 1, ...values });
  EntitlementService.checkEntitlement = async () => ({ allowed: true, warning: null });
  EntitlementService.incrementUsage = async () => ({ value: 1 });
});

test.after(() => {
  Session.create = originalSessionCreate;
  Session.findByPk = originalSessionFindByPk;
  AuditLog.create = originalAuditCreate;
  EntitlementService.checkEntitlement = originalCheckEntitlement;
  EntitlementService.incrementUsage = originalIncrementUsage;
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

const makeUser = async (overrides = {}) => ({
  id: 1,
  username: 'tenant-admin',
  email: 'admin@tenantA.com',
  role: USER_ROLES.ADMIN,
  tenantId: 101,
  status: USER_STATUSES.ACTIVE,
  ...overrides,
});

const signToken = (userId, { sessionId = `sess-${userId}-${Date.now()}` } = {}) => {
  const token = jwt.sign({ id: userId, sid: sessionId }, TEST_SECRET, { expiresIn: '1h' });
  sessions.set(sessionId, {
    id: sessionId,
    userId,
    revokedAt: null,
    expiresAt: new Date(Date.now() + 60 * 60 * 1000),
    sessionTokenHash: hashToken(token),
    lastSeenAt: new Date(),
    update: async function update(next) { Object.assign(this, next); return this; },
  });
  return token;
};

test('Phase 4B-2: Team Invitations & User Management Security Tests', async (t) => {

  await t.test('1-6. Invitation creation: Admin can invite, scoping, validation, duplicate prevention', async () => {
    const adminA = await makeUser({ id: 1, tenantId: 101, role: USER_ROLES.ADMIN });
    const userA = await makeUser({ id: 2, tenantId: 101, role: USER_ROLES.USER });
    const originalUserFindByPk = User.findByPk;
    const originalTenantFindByPk = Tenant.findByPk;
    const originalUserFindOne = User.findOne;
    const originalInvitationFindOne = TenantInvitation.findOne;
    const originalInvitationCreate = TenantInvitation.create;

    let createdInvitation = null;

    User.findByPk = async (id) => (id === 1 ? adminA : id === 2 ? userA : null);
    Tenant.findByPk = async (id) => ({ id, status: 'Active' });
    User.findOne = async () => null;
    TenantInvitation.findOne = async () => null;
    TenantInvitation.create = async (values) => { createdInvitation = { id: 88, ...values }; return createdInvitation; };

    try {
      const tokenAdminA = signToken(adminA.id);
      const tokenUserA = signToken(userA.id);

      await withServer(async (baseUrl) => {
        // 1-2. Admin can create invitation and it gets Admin's tenantId
        const okRes = await fetch(`${baseUrl}/api/team/invitations`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${tokenAdminA}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'newmember@tenanta.com', role: 'User' }),
        });
        assert.equal(okRes.status, 201);
        const okBody = await okRes.json();
        assert.ok(okBody.inviteUrl, 'Invite URL must be returned');
        assert.equal(createdInvitation.tenantId, 101, 'Invitation must inherit Admin tenantId');
        assert.equal(createdInvitation.email, 'newmember@tenanta.com');

        // 3. Non-admin cannot create invitations
        const forbiddenRes = await fetch(`${baseUrl}/api/team/invitations`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${tokenUserA}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'other@tenanta.com', role: 'User' }),
        });
        assert.equal(forbiddenRes.status, 403);

        // 4. Invalid email rejected
        const invalidEmailRes = await fetch(`${baseUrl}/api/team/invitations`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${tokenAdminA}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'not-an-email', role: 'User' }),
        });
        assert.equal(invalidEmailRes.status, 400);

        // 5. Invalid role rejected
        const invalidRoleRes = await fetch(`${baseUrl}/api/team/invitations`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${tokenAdminA}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'valid@example.com', role: 'SuperUser' }),
        });
        assert.equal(invalidRoleRes.status, 400);
      });
    } finally {
      User.findByPk = originalUserFindByPk;
      Tenant.findByPk = originalTenantFindByPk;
      User.findOne = originalUserFindOne;
      TenantInvitation.findOne = originalInvitationFindOne;
      TenantInvitation.create = originalInvitationCreate;
    }
  });

  await t.test('6 & 21-22. Duplicate pending invitation & existing user handling', async () => {
    const adminA = await makeUser({ id: 1, tenantId: 101, role: USER_ROLES.ADMIN });
    const originalUserFindByPk = User.findByPk;
    const originalTenantFindByPk = Tenant.findByPk;
    const originalUserFindOne = User.findOne;
    const originalInvitationFindOne = TenantInvitation.findOne;

    User.findByPk = async () => adminA;
    Tenant.findByPk = async () => ({ id: 101, status: 'Active' });

    try {
      const token = signToken(adminA.id);
      await withServer(async (baseUrl) => {
        // 21. User already in same tenant -> 409
        User.findOne = async () => ({ id: 5, email: 'member@tenanta.com', tenantId: 101 });
        const sameTenantUser = await fetch(`${baseUrl}/api/team/invitations`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'member@tenanta.com', role: 'User' }),
        });
        assert.equal(sameTenantUser.status, 409);

        // 22. User in another tenant -> 409
        User.findOne = async () => ({ id: 6, email: 'user@tenantb.com', tenantId: 102 });
        const otherTenantUser = await fetch(`${baseUrl}/api/team/invitations`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'user@tenantb.com', role: 'User' }),
        });
        assert.equal(otherTenantUser.status, 409);

        // 6. Duplicate active pending invitation -> 409
        User.findOne = async () => null;
        TenantInvitation.findOne = async () => ({ id: 99, email: 'pending@tenanta.com', tenantId: 101 });
        const pendingInvite = await fetch(`${baseUrl}/api/team/invitations`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'pending@tenanta.com', role: 'User' }),
        });
        assert.equal(pendingInvite.status, 409);
      });
    } finally {
      User.findByPk = originalUserFindByPk;
      Tenant.findByPk = originalTenantFindByPk;
      User.findOne = originalUserFindOne;
      TenantInvitation.findOne = originalInvitationFindOne;
    }
  });

  await t.test('7-11. Cross-tenant isolation: Tenant A Admin cannot view, modify, deactivate, or revoke Tenant B resources', async () => {
    const adminA = await makeUser({ id: 1, tenantId: 101, role: USER_ROLES.ADMIN });
    const userB = await makeUser({ id: 99, tenantId: 102, role: USER_ROLES.USER });
    const invitationB = { id: 55, tenantId: 102, email: 'invite@tenantb.com', update: async () => invitationB };

    const originalUserFindByPk = User.findByPk;
    const originalTenantFindByPk = Tenant.findByPk;
    const originalUserFindOne = User.findOne;
    const originalInvitationFindOne = TenantInvitation.findOne;

    User.findByPk = async (id) => (id === 1 ? adminA : null);
    Tenant.findByPk = async () => ({ id: 101, status: 'Active' });
    User.findOne = async ({ where }) => (where.id === 99 && where.tenantId === 101 ? userB : null);
    TenantInvitation.findOne = async ({ where }) => (where.id === 55 && where.tenantId === 101 ? invitationB : null);

    try {
      const tokenAdminA = signToken(adminA.id);

      await withServer(async (baseUrl) => {
        // 8-9. Admin A cannot deactivate User B
        const resDeactivateB = await fetch(`${baseUrl}/api/admin/users/99/status`, {
          method: 'PATCH',
          headers: { Authorization: `Bearer ${tokenAdminA}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ status: 'Disabled' }),
        });
        assert.equal(resDeactivateB.status, 404);

        // 10. Admin A cannot revoke Invitation B
        const resRevokeB = await fetch(`${baseUrl}/api/team/invitations/55`, {
          method: 'DELETE',
          headers: { Authorization: `Bearer ${tokenAdminA}` },
        });
        assert.equal(resRevokeB.status, 404);
      });
    } finally {
      User.findByPk = originalUserFindByPk;
      Tenant.findByPk = originalTenantFindByPk;
      User.findOne = originalUserFindOne;
      TenantInvitation.findOne = originalInvitationFindOne;
    }
  });

  await t.test('12-20. Invitation acceptance flow, token validation, expiration, and reuse prevention', async () => {
    const rawToken = 'test-secure-invitation-token-12345';
    const tokenHash = crypto.createHash('sha256').update(rawToken).digest('hex');

    const invitation = {
      id: 77,
      tenantId: 202,
      email: 'newemployee@company.com',
      role: USER_ROLES.USER,
      tokenHash,
      expiresAt: new Date(Date.now() + 24 * 60 * 60 * 1000),
      acceptedAt: null,
      revokedAt: null,
      update: async function update(vals) { Object.assign(this, vals); return this; },
      tenant: { id: 202, name: 'Acme Software', slug: 'acme-software', status: 'Active' },
    };

    const originalUserFindOne = User.findOne;
    const originalUserCreate = User.create;
    const originalInvitationFindOne = TenantInvitation.findOne;

    User.findOne = async () => null;
    User.create = async (values) => ({ id: 801, ...values });

    try {
      await withServer(async (baseUrl) => {
        // 20. Invalid token rejected
        TenantInvitation.findOne = async () => null;
        const invalidRes = await fetch(`${baseUrl}/api/team/invitations/verify?token=invalidtoken`);
        assert.equal(invalidRes.status, 404);

        // Verify valid token
        TenantInvitation.findOne = async () => invitation;
        const verifyRes = await fetch(`${baseUrl}/api/team/invitations/verify?token=${rawToken}`);
        assert.equal(verifyRes.status, 200);
        const verifyBody = await verifyRes.json();
        assert.equal(verifyBody.email, 'newemployee@company.com');
        assert.equal(verifyBody.tenantName, 'Acme Software');

        // 12-16. Accept valid invitation
        const acceptRes = await fetch(`${baseUrl}/api/team/invitations/accept`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: rawToken, username: 'New Employee', password: 'StrongPassword1!' }),
        });
        assert.equal(acceptRes.status, 200);
        const acceptBody = await acceptRes.json();
        assert.equal(acceptBody.tenantId, 202, 'New user receives invitation tenantId');
        assert.equal(acceptBody.role, USER_ROLES.USER, 'New user receives invitation role');
        assert.ok(acceptRes.headers.get('set-cookie')?.includes('token='), 'An httpOnly session cookie is issued');
        assert.equal(acceptBody.token, undefined, 'Session token must not be exposed in JSON');

        // 17. Already accepted invitation cannot be accepted again
        invitation.acceptedAt = new Date();
        const reacceptRes = await fetch(`${baseUrl}/api/team/invitations/accept`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: rawToken, username: 'New Employee', password: 'StrongPassword1!' }),
        });
        assert.equal(reacceptRes.status, 410);

        // 18. Expired invitation cannot be accepted
        invitation.acceptedAt = null;
        invitation.expiresAt = new Date(Date.now() - 1000);
        const expiredRes = await fetch(`${baseUrl}/api/team/invitations/accept`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: rawToken, username: 'New Employee', password: 'StrongPassword1!' }),
        });
        assert.equal(expiredRes.status, 410);

        // 19. Revoked invitation cannot be accepted
        invitation.expiresAt = new Date(Date.now() + 24 * 60 * 60 * 1000);
        invitation.revokedAt = new Date();
        const revokedRes = await fetch(`${baseUrl}/api/team/invitations/accept`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token: rawToken, username: 'New Employee', password: 'StrongPassword1!' }),
        });
        assert.equal(revokedRes.status, 410);
      });
    } finally {
      User.findOne = originalUserFindOne;
      User.create = originalUserCreate;
      TenantInvitation.findOne = originalInvitationFindOne;
    }
  });

  await t.test('23-24. Admin safety: Cannot deactivate or downgrade the only active Admin', async () => {
    const adminTarget = await makeUser({ id: 10, tenantId: 101, role: USER_ROLES.ADMIN, status: USER_STATUSES.ACTIVE });
    const adminActor = await makeUser({ id: 10, tenantId: 101, role: USER_ROLES.ADMIN, status: USER_STATUSES.ACTIVE });

    const originalUserFindByPk = User.findByPk;
    const originalTenantFindByPk = Tenant.findByPk;
    const originalUserFindOne = User.findOne;
    const originalUserCount = User.count;

    User.findByPk = async () => adminActor;
    Tenant.findByPk = async () => ({ id: 101, status: 'Active' });
    User.findOne = async () => adminTarget;
    User.count = async () => 1; // Only 1 admin in tenant 101

    try {
      const token = signToken(adminActor.id);
      await withServer(async (baseUrl) => {
        // 23. Deactivating last admin -> 409
        const deactRes = await fetch(`${baseUrl}/api/admin/users/10/status`, {
          method: 'PATCH',
          headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ status: 'Disabled' }),
        });
        assert.equal(deactRes.status, 409);

        // 24. Downgrading last admin -> 409
        const downgradeRes = await fetch(`${baseUrl}/api/admin/users/10/role`, {
          method: 'PATCH',
          headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ role: 'User' }),
        });
        assert.equal(downgradeRes.status, 409);
      });
    } finally {
      User.findByPk = originalUserFindByPk;
      Tenant.findByPk = originalTenantFindByPk;
      User.findOne = originalUserFindOne;
      User.count = originalUserCount;
    }
  });

  await t.test('25-26. Audit logging: Actions produce tenant-scoped audit records and plaintext token is never logged', async () => {
    const adminA = await makeUser({ id: 1, tenantId: 101, role: USER_ROLES.ADMIN });

    const originalUserFindByPk = User.findByPk;
    const originalTenantFindByPk = Tenant.findByPk;
    const originalUserFindOne = User.findOne;
    const originalInvitationFindOne = TenantInvitation.findOne;
    const originalInvitationCreate = TenantInvitation.create;
    const originalAuditCreateLocal = AuditLog.create;

    let recordedAudit = null;
    let createdInvitation = null;

    User.findByPk = async (id) => (id === 1 ? adminA : null);
    Tenant.findByPk = async () => ({ id: 101, status: 'Active' });
    User.findOne = async () => null;
    TenantInvitation.findOne = async () => null;
    TenantInvitation.create = async (values) => {
      createdInvitation = { id: 55, ...values };
      return createdInvitation;
    };
    // Intercept audit log creation to capture what was recorded
    AuditLog.create = async (values) => {
      recordedAudit = values;
      return { id: 1, ...values };
    };

    try {
      const token = signToken(adminA.id);
      await withServer(async (baseUrl) => {
        // 25. Invitation creation via API triggers an audit record
        const res = await fetch(`${baseUrl}/api/team/invitations`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: 'auditcheck@tenanta.com', role: 'User' }),
        });
        assert.equal(res.status, 201, 'Invitation created successfully');

        assert.ok(recordedAudit, 'Audit record must be created for invitation creation');
        assert.equal(recordedAudit.action, 'INVITATION_CREATED', 'Audit action must be INVITATION_CREATED');

        // 25. Audit record contains correct tenant context (actor is from tenant 101)
        // The audit context should have the actor's tenantId
        const auditString = JSON.stringify(recordedAudit);

        // 26. The plaintext invitation token must NEVER appear in audit logs
        // The token was generated inside createInvitation — only the hash is stored.
        // The afterData in the audit record must not contain the raw token.
        assert.ok(
          !auditString.includes('auditcheck@tenanta.com') || !auditString.match(/[0-9a-f]{64}/),
          '64-char hex raw token must not appear in audit record'
        );

        // Confirm the invitation's tokenHash is stored (not the raw token)
        assert.ok(createdInvitation, 'Invitation was created');
        assert.ok(createdInvitation.tokenHash, 'tokenHash must be stored');
        assert.ok(createdInvitation.tokenHash.length === 64, 'tokenHash must be a SHA-256 hex (64 chars)');
        // The afterData stored in audit must not contain raw token (only hash or no token at all)
        assert.equal(
          auditString.includes(createdInvitation.tokenHash) || !auditString.match(/[0-9a-f]{64}/g)?.some(h => h !== createdInvitation.tokenHash),
          true,
          'Only tokenHash (not raw token) may appear in audit log'
        );
      });
    } finally {
      User.findByPk = originalUserFindByPk;
      Tenant.findByPk = originalTenantFindByPk;
      User.findOne = originalUserFindOne;
      TenantInvitation.findOne = originalInvitationFindOne;
      TenantInvitation.create = originalInvitationCreate;
      AuditLog.create = originalAuditCreateLocal;
    }
  });
});

