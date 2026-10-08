import assert from 'node:assert/strict';
import test from 'node:test';
import { publicOverdueInvoice, publicPaymentReminder } from '../../../src/services/ai/chatbot/agentTools.js';

test('overdue invoice chatbot data uses the remaining balance rather than the original amount', () => {
  const invoice = { id: 7, invoiceNumber: 'INV-007', amount: 1000, paymentStatus: 'Unpaid', dueDate: '2026-01-01', clientName: 'Acme' };
  const snapshot = {
    invoices: [invoice],
    payments: [{ invoiceId: 7, amount: 400, status: 'completed' }],
  };

  const result = publicOverdueInvoice(snapshot, invoice);
  assert.equal(result.amount, 600);
  assert.equal(result.balanceDue, 600);
  assert.equal(result.paymentStatus, 'partial');
});

test('payment reminder chatbot data excludes recipient addresses and failure details', () => {
  const result = publicPaymentReminder({
    invoice: { invoiceNumber: 'INV-007' },
    tier: 'firm',
    daysOverdue: 14,
    status: 'failed',
    sentAt: '2026-10-08T00:00:00.000Z',
    recipientEmail: 'private@example.test',
    errorMessage: 'provider-specific failure detail',
  });

  assert.deepEqual(result, {
    invoiceNumber: 'INV-007',
    tier: 'firm',
    daysOverdue: 14,
    status: 'failed',
    sentAt: '2026-10-08T00:00:00.000Z',
  });
});
