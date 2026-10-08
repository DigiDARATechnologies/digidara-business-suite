import assert from 'node:assert/strict';
import test from 'node:test';
import { buildFinanceFallbackReply } from '../../../src/services/finance/financeContextService.js';
import { classifyChatbotIntent } from '../../../src/services/ai/chatbot/chatbotIntentService.js';

test('an outstanding amount question returns the amount and overdue follow-up count', () => {
  const message = 'What is the outstanding amount?';
  assert.equal(classifyChatbotIntent(message), 'payment_query');

  const reply = buildFinanceFallbackReply({
    intent: 'payment_query',
    data: {
      invoiceCount: 2,
      paidInvoiceCount: 1,
      unpaidInvoiceCount: 0,
      pendingInvoiceCount: 0,
      overdueInvoiceCount: 1,
      outstandingAmount: 17700,
    },
  }, message);

  assert.match(reply, /Total outstanding amount is Rs\. 17,700\.00/);
  assert.match(reply, /1 overdue invoice requires follow-up/);
  assert.doesNotMatch(reply, /^There are 2 invoices:/);
});

test('a pending payments question returns the pending count instead of a generic invoice summary', () => {
  const message = 'Pending Payments';
  assert.equal(classifyChatbotIntent(message), 'payment_query');

  const reply = buildFinanceFallbackReply({
    intent: 'payment_query',
    data: {
      invoiceCount: 2,
      pendingInvoiceCount: 0,
      overdueInvoiceCount: 1,
      outstandingAmount: 23600,
    },
  }, message);

  assert.match(reply, /0 invoices are pending payment/);
  assert.match(reply, /1 overdue invoice requires collection follow-up/);
  assert.match(reply, /Rs\. 23,600\.00/);
  assert.doesNotMatch(reply, /^There are 2 invoices:/);
});
