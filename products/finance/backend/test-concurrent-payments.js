import { run } from 'node:test';
import * as assert from 'node:assert/strict';
import { test } from 'node:test';
import sequelize from './src/config/db.js';
import { recordInvoicePayment } from './src/services/payments/paymentService.js';
import Invoice from './src/models/Invoice.js';
import Project from './src/models/Project.js';
import Client from './src/models/Client.js';
import crypto from 'node:crypto';

test('Concurrent payments lock wait timeout', async () => {
  await sequelize.sync();
  const tenantId = 1;
  const rand = crypto.randomUUID();
  const client = await Client.create({ clientName: 'Test ' + rand, email: rand + '@test.com', tenantId });
  const project = await Project.create({ projectName: 'Test', clientId: client.id, tenantId, startDate: new Date() });
  const invoice = await Invoice.create({ invoiceNumber: 'INV-' + rand.split('-')[0], amount: 120, paymentStatus: 'Unpaid', tenantId, projectId: project.id, invoiceStatus: 'Sent', issueDate: new Date(), dueDate: new Date() });
  
  const promises = [];
  for (let i = 0; i < 12; i++) {
    const payload = { amount: 10, paymentDate: new Date(), paymentMethod: 'Card', referenceNumber: 'REF' + i };
    const idempotencyKey = crypto.randomUUID();
    promises.push(
      recordInvoicePayment(invoice.id, tenantId, payload, null, idempotencyKey)
        .then(() => 'success')
        .catch(e => e.message)
    );
  }
  
  const results = await Promise.all(promises);
  console.log(results);
  const successes = results.filter(r => r === 'success').length;
  console.log('Successes:', successes);
  assert.equal(successes, 12, 'All 12 should succeed');
});
