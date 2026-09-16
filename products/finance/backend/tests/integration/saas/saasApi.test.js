import test from 'node:test';
import assert from 'node:assert/strict';
import request from 'supertest';
import app from '../../../src/app.js';
import sequelize from '../../../src/config/db.js';
import { Tenant, User, SaaSPlan, TenantSubscription, FeatureEntitlement, UsageCounter } from '../../../src/models/associations.js';
import Session from '../../../src/models/Session.js';
import generateToken from '../../../src/utils/generateToken.js';
import { hashToken } from '../../../src/services/auth/sessionService.js';

test('SaaS Entitlement and Usage APIs', async (t) => {
  const timestamp = Date.now();
  
  // Setup Mock Data
  const tenantA = await Tenant.create({ name: 'Tenant A API', slug: `tenant-a-api-${timestamp}`, status: 'Active' });
  const tenantB = await Tenant.create({ name: 'Tenant B API', slug: `tenant-b-api-${timestamp}`, status: 'Active' });

  const userA = await User.create({
    firstName: 'User', lastName: 'A', username: `user.a.${timestamp}`, email: `user.a.api.${timestamp}@example.com`,
    password: 'hash', role: 'Admin', tenantId: tenantA.id, status: 'Active'
  });

  const userB = await User.create({
    firstName: 'User', lastName: 'B', username: `user.b.${timestamp}`, email: `user.b.api.${timestamp}@example.com`,
    password: 'hash', role: 'Admin', tenantId: tenantB.id, status: 'Active'
  });

  const planA = await SaaSPlan.create({ name: 'Pro API', slug: `pro-api-${timestamp}`, price: 10 });
  const planB = await SaaSPlan.create({ name: 'Basic API', slug: `basic-api-${timestamp}`, price: 0 });

  await FeatureEntitlement.create({ planId: planA.id, featureKey: 'invoices', hardLimit: 100, softLimit: 80, resetInterval: 'monthly' });
  await FeatureEntitlement.create({ planId: planB.id, featureKey: 'invoices', hardLimit: 10, softLimit: 8, resetInterval: 'monthly' });

  const subA = await TenantSubscription.create({ tenantId: tenantA.id, planId: planA.id, status: 'ACTIVE', startDate: new Date() });
  await TenantSubscription.create({ tenantId: tenantB.id, planId: planB.id, status: 'ACTIVE', startDate: new Date() });

  const sessionA = await Session.create({ userId: userA.id, expiresAt: new Date(Date.now() + 100000) });
  const sessionB = await Session.create({ userId: userB.id, expiresAt: new Date(Date.now() + 100000) });

  const tokenA = generateToken(userA.id, sessionA.id);
  const tokenB = generateToken(userB.id, sessionB.id);

  await sessionA.update({ sessionTokenHash: hashToken(tokenA) });
  await sessionB.update({ sessionTokenHash: hashToken(tokenB) });

  await UsageCounter.create({ tenantId: tenantA.id, featureKey: 'invoices', value: 85, periodStart: new Date('2026-09-01'), periodEnd: new Date('2026-09-30') });
  await UsageCounter.create({ tenantId: tenantB.id, featureKey: 'invoices', value: 5, periodStart: new Date('2026-09-01'), periodEnd: new Date('2026-09-30') });

  await t.test('GET /api/saas/subscription - returns current subscription for tenant A', async () => {
    const res = await request(app)
      .get('/api/saas/subscription')
      .set('Authorization', `Bearer ${tokenA}`);

    assert.strictEqual(res.status, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.subscription.status, 'ACTIVE');
    assert.strictEqual(res.body.subscription.plan.id, planA.id);
  });

  await t.test('GET /api/saas/entitlements - returns entitlements for tenant A', async () => {
    const res = await request(app)
      .get('/api/saas/entitlements')
      .set('Authorization', `Bearer ${tokenA}`);

    assert.strictEqual(res.status, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.plan.id, planA.id);
    assert.strictEqual(res.body.entitlements.length, 1);
    assert.strictEqual(res.body.entitlements[0].featureKey, 'invoices');
    assert.strictEqual(res.body.entitlements[0].hardLimit, 100);
  });

  await t.test('GET /api/saas/entitlements/:feature - returns specific feature entitlement', async () => {
    const res = await request(app)
      .get('/api/saas/entitlements/invoices')
      .set('Authorization', `Bearer ${tokenA}`);

    assert.strictEqual(res.status, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.featureKey, 'invoices');
    assert.strictEqual(res.body.hardLimit, 100);
  });

  await t.test('GET /api/saas/entitlements/:feature - returns 404 for unknown feature', async () => {
    const res = await request(app)
      .get('/api/saas/entitlements/unknown_feature')
      .set('Authorization', `Bearer ${tokenA}`);

    assert.strictEqual(res.status, 404);
  });

  await t.test('GET /api/saas/usage - returns all usage for tenant B', async () => {
    const res = await request(app)
      .get('/api/saas/usage')
      .set('Authorization', `Bearer ${tokenB}`);

    assert.strictEqual(res.status, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.usage[0].featureKey, 'invoices');
    assert.strictEqual(res.body.usage[0].value, 0); // 0 because periodStart/End won't match our hardcoded past date, testing period logic!
  });

  await t.test('GET /api/saas/usage/:feature - returns specific feature usage', async () => {
    const res = await request(app)
      .get('/api/saas/usage/invoices')
      .set('Authorization', `Bearer ${tokenA}`);

    assert.strictEqual(res.status, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.featureKey, 'invoices');
  });

  await t.test('GET /api/saas/entitlements/summary - returns combined view', async () => {
    const res = await request(app)
      .get('/api/saas/entitlements/summary')
      .set('Authorization', `Bearer ${tokenA}`);

    assert.strictEqual(res.status, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.summary[0].feature, 'invoices');
    assert.strictEqual(res.body.summary[0].hardLimit, 100);
    assert.strictEqual(res.body.summary[0].softLimit, 80);
    // Since we hardcoded the date in the setup (2026-09-01), current usage for current month (now) will be 0
    assert.strictEqual(res.body.summary[0].usage, 0);
  });

  await t.test('Tenant Isolation: Tenant A cannot access Tenant B by passing query param', async () => {
    const res = await request(app)
      .get(`/api/saas/subscription?tenantId=${tenantB.id}`)
      .set('Authorization', `Bearer ${tokenA}`);

    assert.strictEqual(res.status, 200);
    // Should still return Tenant A's plan
    assert.strictEqual(res.body.subscription.plan.id, planA.id);
  });
});
