import assert from 'node:assert/strict';
import test from 'node:test';
import { buildExpenseDuplicateLookup } from '../../../src/controllers/expenses/expenseExtractionController.js';

test('expense duplicate lookup remains inside an administrator tenant', () => {
  const query = buildExpenseDuplicateLookup({ sha256Hash: 'a'.repeat(64), user: { id: 10, tenantId: 22, role: 'Admin' } });
  assert.equal(query.where.sha256Hash, 'a'.repeat(64));
  assert.equal(query.where.uploadedBy, undefined);
  assert.equal(query.include[0].where.tenantId, 22);
});

test('standard users receive duplicate warnings only for their own uploads', () => {
  const query = buildExpenseDuplicateLookup({ sha256Hash: 'b'.repeat(64), user: { id: 10, tenantId: 22, role: 'User' } });
  assert.equal(query.where.uploadedBy, 10);
  assert.equal(query.include[0].where.tenantId, 22);
});
