import assert from 'node:assert/strict';
import test from 'node:test';
import { requireStudentsModule } from '../../../src/middleware/moduleMiddleware.js';

const runMiddleware = (studentsModuleEnabled) => new Promise((resolve) => {
  const response = {
    statusCode: null,
    body: null,
    status(code) { this.statusCode = code; return this; },
    json(body) { this.body = body; resolve({ nextCalled: false, response: this }); },
  };
  requireStudentsModule({ tenant: { studentsModuleEnabled } }, response, () => resolve({ nextCalled: true, response }));
});

test('Students module allows access only when enabled for the tenant', async () => {
  const result = await runMiddleware(true);
  assert.equal(result.nextCalled, true);
});

test('Students module blocks disabled tenants with a clear 403 response', async () => {
  const result = await runMiddleware(false);
  assert.equal(result.nextCalled, false);
  assert.equal(result.response.statusCode, 403);
  assert.equal(result.response.body.code, 'STUDENTS_MODULE_DISABLED');
});
