import assert from 'node:assert/strict';
import test from 'node:test';
import { classifyEmailSubmission } from '../../../src/services/email/emailService.js';

test('SMTP acceptance is confirmed only for the intended recipient', () => {
  assert.deepEqual(
    classifyEmailSubmission({ accepted: ['Customer@Example.com'], rejected: [], messageId: 'm-1', response: '250 2.0.0 queued' }, 'customer@example.com'),
    { accepted: true, reason: 'provider_accepted', messageId: 'm-1', response: '250 2.0.0 queued' },
  );
});

test('rejected, pending, missing, and mock responses are not reported as sent', () => {
  assert.equal(classifyEmailSubmission({ accepted: [], rejected: ['customer@example.com'] }, 'customer@example.com').reason, 'recipient_rejected');
  assert.equal(classifyEmailSubmission({ accepted: [], pending: ['customer@example.com'] }, 'customer@example.com').reason, 'recipient_pending');
  assert.equal(classifyEmailSubmission({ messageId: 'm-2' }, 'customer@example.com').reason, 'acceptance_not_confirmed');
  assert.equal(classifyEmailSubmission({ simulated: true, messageId: 'mock-1' }, 'customer@example.com').reason, 'mock_transport');
});
