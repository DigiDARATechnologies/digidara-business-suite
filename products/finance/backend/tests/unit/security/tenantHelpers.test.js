import assert from 'node:assert/strict';
import test from 'node:test';
import { tenantCreate, tenantFind, tenantFindAll } from '../../../src/utils/tenantHelpers.js';

test('tenantFind keeps record ID and tenant scope non-overridable', async () => {
  let receivedOptions;
  const Model = {
    findOne: async (options) => {
      receivedOptions = options;
      return { id: 41, tenantId: 7 };
    },
  };

  const record = await tenantFind(Model, 41, 7, {
    where: { id: 999, tenantId: 999, status: 'Active' },
    include: ['relatedRecords'],
  });

  assert.deepEqual(receivedOptions.where, { id: 41, tenantId: 7, status: 'Active' });
  assert.deepEqual(receivedOptions.include, ['relatedRecords']);
  assert.equal(record.id, 41);
});

test('tenantFind does not expose a record if a model returns another tenant', async () => {
  const Model = { findOne: async () => ({ id: 41, tenantId: 8 }) };
  assert.equal(await tenantFind(Model, 41, 7), null);
});

test('tenantFindAll keeps tenant scope non-overridable', async () => {
  let receivedOptions;
  const Model = {
    findAll: async (options) => {
      receivedOptions = options;
      return [];
    },
  };

  await tenantFindAll(Model, 7, { where: { tenantId: 999, status: 'Active' } });
  assert.deepEqual(receivedOptions.where, { tenantId: 7, status: 'Active' });
});

test('tenantCreate always writes the authenticated tenant ID', async () => {
  let receivedData;
  const Model = { create: async (data) => { receivedData = data; return data; } };

  await tenantCreate(Model, { name: 'Scoped record', tenantId: 999 }, 7);
  assert.equal(receivedData.tenantId, 7);
});
