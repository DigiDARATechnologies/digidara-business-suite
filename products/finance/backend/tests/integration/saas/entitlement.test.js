import test from 'node:test';
import assert from 'node:assert/strict';
import sequelize from '../../../src/config/db.js';
import { Tenant, SaaSPlan, TenantSubscription, FeatureEntitlement, UsageCounter } from '../../../src/models/associations.js';
import EntitlementService from '../../../src/services/saas/entitlementService.js';

test('Feature Entitlements and Usage Counters constraints and services', async (t) => {
  // Relies on global migration/sync setup from the test runner

  await UsageCounter.sync();

  const timestamp = Date.now();
  const tenantA = await Tenant.create({ name: 'Tenant A', slug: `tenant-a-${timestamp}`, status: 'Active' });
  const tenantB = await Tenant.create({ name: 'Tenant B', slug: `tenant-b-${timestamp}`, status: 'Active' });

  const basicPlan = await SaaSPlan.create({ name: 'Basic', slug: `basic-${timestamp}`, price: 0 });

  // FeatureEntitlement creation
  await FeatureEntitlement.create({ planId: basicPlan.id, featureKey: 'invoices', hardLimit: 10, softLimit: 8, resetInterval: 'monthly' });

  await t.test('Unique constraint on FeatureEntitlement prevents duplicates', async () => {
    await assert.rejects(
      FeatureEntitlement.create({ planId: basicPlan.id, featureKey: 'invoices', hardLimit: 5, resetInterval: 'monthly' }),
      (err) => err.name === 'SequelizeUniqueConstraintError'
    );
  });

  await t.test('UsageCounter unique constraint', async () => {
    await UsageCounter.create({ tenantId: tenantA.id, featureKey: 'invoices', value: 5, periodStart: new Date('2026-09-01'), periodEnd: new Date('2026-09-30') });
    await assert.rejects(
      UsageCounter.create({ tenantId: tenantA.id, featureKey: 'invoices', value: 1, periodStart: new Date('2026-09-01'), periodEnd: new Date('2026-09-30') }),
      (err) => err.name === 'SequelizeUniqueConstraintError'
    );
  });

  await t.test('EntitlementService gets current plan', async () => {
    await TenantSubscription.create({ tenantId: tenantA.id, planId: basicPlan.id, status: 'ACTIVE', startDate: new Date() });
    const plan = await EntitlementService.getCurrentTenantPlan(tenantA.id);
    assert.equal(plan.id, basicPlan.id);
  });

  await t.test('EntitlementService lazy creation and increment', async () => {
    const periodStart = new Date('2026-10-01');
    const periodEnd = new Date('2026-10-31');
    const counter = await EntitlementService.incrementUsage(tenantA.id, 'invoices', 1, periodStart, periodEnd);
    assert.equal(counter.value, 1);

    const counter2 = await EntitlementService.incrementUsage(tenantA.id, 'invoices', 2, periodStart, periodEnd);
    assert.equal(counter2.value, 3);
  });

  await t.test('EntitlementService hard limit enforcement', async () => {
    const periodStart = new Date('2026-11-01');
    const periodEnd = new Date('2026-11-30');
    // increment by 10 (hits hard limit of 10 perfectly)
    const c1 = await EntitlementService.incrementUsage(tenantA.id, 'invoices', 10, periodStart, periodEnd);
    assert.equal(c1.value, 10);

    // increment by 1 (should fail)
    await assert.rejects(
      EntitlementService.incrementUsage(tenantA.id, 'invoices', 1, periodStart, periodEnd),
      (err) => err.message.includes('Hard limit reached')
    );

    // usage should rollback to 10
    const current = await EntitlementService.getUsage(tenantA.id, 'invoices', periodStart, periodEnd);
    assert.equal(current.value, 10);
  });

  await t.test('Tenant B cannot access Tenant A usage', async () => {
    const usageB = await EntitlementService.getUsage(tenantB.id, 'invoices', new Date('2026-10-01'), new Date('2026-10-31'));
    assert.equal(usageB, null); // completely isolated
  });

  await t.test('Concurrency: hard limits prevent race conditions', async () => {
    const periodStart = new Date('2026-12-01');
    const periodEnd = new Date('2026-12-31');
    
    // Set usage to 8, hard limit is 10
    await UsageCounter.create({ tenantId: tenantA.id, featureKey: 'invoices', value: 8, periodStart, periodEnd });
    
    // Try 5 simultaneous increments of 1
    const promises = [];
    for (let i = 0; i < 5; i++) {
      promises.push(
        EntitlementService.incrementUsage(tenantA.id, 'invoices', 1, periodStart, periodEnd)
      );
    }
    
    const results = await Promise.allSettled(promises);
    const fulfilled = results.filter(r => r.status === 'fulfilled');
    const rejected = results.filter(r => r.status === 'rejected');
    
    // 2 should succeed, 3 should fail
    assert.equal(fulfilled.length, 2);
    assert.equal(rejected.length, 3);
    
    // Verify final usage is exactly 10
    const current = await EntitlementService.getUsage(tenantA.id, 'invoices', periodStart, periodEnd);
    assert.equal(current.value, 10);
  });

  await t.test('Plan changes reflect new limits and downgrade safety', async () => {
    const periodStart = new Date('2027-01-01');
    const periodEnd = new Date('2027-01-31');
    
    // Set usage to 10
    await UsageCounter.create({ tenantId: tenantA.id, featureKey: 'invoices', value: 10, periodStart, periodEnd });
    
    // Fails because limit is 10
    await assert.rejects(
      EntitlementService.incrementUsage(tenantA.id, 'invoices', 1, periodStart, periodEnd),
      (err) => err.message.includes('Hard limit reached')
    );
    
    // Upgrade plan
    const proPlan = await SaaSPlan.create({ name: 'Pro', slug: `pro-${timestamp}`, price: 100 });
    await FeatureEntitlement.create({ planId: proPlan.id, featureKey: 'invoices', hardLimit: 100, softLimit: 80, resetInterval: 'monthly' });
    await TenantSubscription.update({ planId: proPlan.id }, { where: { tenantId: tenantA.id } });
    
    // Now it should succeed
    const c1 = await EntitlementService.incrementUsage(tenantA.id, 'invoices', 1, periodStart, periodEnd);
    assert.equal(c1.value, 11);
    
    // Downgrade back to basic
    await TenantSubscription.update({ planId: basicPlan.id }, { where: { tenantId: tenantA.id } });
    
    // Existing data is NOT deleted, usage remains 11, but new increments fail
    const current = await EntitlementService.getUsage(tenantA.id, 'invoices', periodStart, periodEnd);
    assert.equal(current.value, 11);
    
    await assert.rejects(
      EntitlementService.incrementUsage(tenantA.id, 'invoices', 1, periodStart, periodEnd),
      (err) => err.message.includes('Hard limit reached')
    );
  });
});
