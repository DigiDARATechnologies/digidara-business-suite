import test from 'node:test';
import assert from 'node:assert/strict';
import { requireEntitlement } from '../../../src/middleware/entitlementMiddleware.js';
import EntitlementService from '../../../src/services/saas/entitlementService.js';
import { EntitlementLimitError } from '../../../src/services/saas/entitlementService.js';

test('requireEntitlement middleware', async (t) => {
  await t.test('calls next when entitlement passes', async () => {
    const req = { tenant: { id: 1 }, user: { id: 10 } };
    const res = {};
    res.status = () => res;
    res.json = () => res;
    let nextCalled = false;
    const next = (err) => {
      assert.strictEqual(err, undefined);
      nextCalled = true;
    };
    
    // Mock the service
    const originalCheck = EntitlementService.checkEntitlement;
    const originalBounds = EntitlementService.getPeriodBounds;
    EntitlementService.checkEntitlement = async () => ({ warning: null, allowed: true });
    EntitlementService.getPeriodBounds = () => ({ periodStart: new Date(), periodEnd: new Date() });
    
    const middleware = requireEntitlement('invoices');
    await middleware(req, res, next);
    
    assert.strictEqual(nextCalled, true);
    assert.strictEqual(req.entitlementWarning, undefined);
    
    // Restore
    EntitlementService.checkEntitlement = originalCheck;
    EntitlementService.getPeriodBounds = originalBounds;
  });

  await t.test('attaches warning to req when entitlement passes with warning', async () => {
    const req = { tenant: { id: 1 }, user: { id: 10 } };
    const res = {};
    res.status = () => res;
    res.json = () => res;
    let nextCalled = false;
    const next = (err) => {
      assert.strictEqual(err, undefined);
      nextCalled = true;
    };
    
    const originalCheck = EntitlementService.checkEntitlement;
    const originalBounds = EntitlementService.getPeriodBounds;
    EntitlementService.checkEntitlement = async () => ({ warning: 'You have reached 80% of your invoices limit.', allowed: true });
    EntitlementService.getPeriodBounds = () => ({ periodStart: new Date(), periodEnd: new Date() });
    
    const middleware = requireEntitlement('invoices');
    await middleware(req, res, next);
    
    assert.strictEqual(nextCalled, true);
    assert.deepEqual(req.entitlementWarning, { code: 'ENTITLEMENT_SOFT_LIMIT', feature: 'invoices' });
    
    EntitlementService.checkEntitlement = originalCheck;
    EntitlementService.getPeriodBounds = originalBounds;
  });

  await t.test('returns 429 when limit is reached', async () => {
    const req = { tenant: { id: 1 }, user: { id: 10 }, ip: '127.0.0.1', get: () => 'test' };
    let statusCode = null;
    let jsonBody = null;
    const res = {
      status: (code) => { statusCode = code; return res; },
      json: (body) => { jsonBody = body; return res; }
    };
    let nextCalled = false;
    const next = (err) => {
      nextCalled = true;
    };
    
    const originalCheck = EntitlementService.checkEntitlement;
    const originalBounds = EntitlementService.getPeriodBounds;
    EntitlementService.checkEntitlement = async () => ({ allowed: false, currentUsage: 10, hardLimit: 10 });
    EntitlementService.getPeriodBounds = () => ({ periodStart: new Date(), periodEnd: new Date() });
    
    const middleware = requireEntitlement('invoices');
    await middleware(req, res, next);
    
    assert.strictEqual(nextCalled, false);
    assert.strictEqual(statusCode, 429);
    assert.strictEqual(jsonBody.code, 'ENTITLEMENT_LIMIT_REACHED');
    assert.strictEqual(jsonBody.feature, 'invoices');
    
    EntitlementService.checkEntitlement = originalCheck;
    EntitlementService.getPeriodBounds = originalBounds;
  });
});
