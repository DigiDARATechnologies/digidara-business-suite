import assert from 'node:assert/strict';
import test from 'node:test';
import { Op } from 'sequelize';

import Contract from '../../../src/models/Contract.js';
import { nextContractNumber } from '../../../src/controllers/contracts/contractController.js';

test('contract number lookup uses a tenant-scoped LIKE predicate', async () => {
  const originalFindAll = Contract.findAll;
  const year = new Date().getFullYear();

  Contract.findAll = async (options) => {
    assert.equal(options.where.tenantId, 17);
    assert.equal(options.where.contractNumber[Op.like], `CON-${year}-%`);
    assert.equal(Object.hasOwn(options.where, 'comparator'), false);
    return [
      { contractNumber: `CON-${year}-0002` },
      { contractNumber: `CON-${year}-0007` },
    ];
  };

  try {
    assert.equal(await nextContractNumber(17), `CON-${year}-0008`);
  } finally {
    Contract.findAll = originalFindAll;
  }
});
