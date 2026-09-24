import { run } from 'node:test';
import * as assert from 'node:assert/strict';
import { test } from 'node:test';
import sequelize from './src/config/db.js';
import { generateReport } from './src/controllers/reports/reportController.js';
import Invoice from './src/models/Invoice.js';
import Expense from './src/models/Expense.js';

test('generateReport API works', async () => {
  await sequelize.sync();
  
  // mock req and res
  const req = {
    user: { tenantId: 1 },
    body: { startDate: '2020-01-01', endDate: '2030-01-01', type: 'financial' }
  };
  
  let result = null;
  const res = {
    json: (data) => { result = data; }
  };
  const next = (err) => { throw err; };
  
  await generateReport(req, res, next);
  
  console.log(result);
  assert.ok(result.success, 'should be success');
  assert.ok(result.data.summary, 'should have summary');
});
