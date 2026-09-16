import assert from 'node:assert/strict';
import test from 'node:test';
import CompanyProfile from '../../../src/models/CompanyProfile.js';
import { buildPaidInvoicePdf } from '../../../src/services/invoices/invoicePdfService.js';
import { paidInvoiceEmailContent } from '../../../src/services/invoices/paidInvoiceDeliveryService.js';

const invoice = { id: 4, invoiceNumber: 'INV-2026-0004', currency: 'INR', amount: 11800, issueDate: '2026-08-27', paymentStatus: 'Paid', studentId: 7, clientName: 'Edwin', clientEmail: 'edwin@example.com', student: { name: 'Edwin', email: 'edwin@example.com' }, items: [{ description: 'Course fee', quantity: 1, unitPrice: 10000, lineTotal: 11800 }], payments: [{ amount: 11800, paymentDate: '2026-08-27', status: 'completed' }] };

test('paid invoice email is addressed to the resolved client or student and contains payment details', () => {
  const content = paidInvoiceEmailContent({ invoice, recipientName: invoice.student.name, email: invoice.student.email });
  assert.equal(content.to, 'edwin@example.com');
  assert.match(content.subject, /INV-2026-0004/);
  assert.match(content.text, /Dear Edwin,/);
  assert.match(content.text, /Payment Status: Paid/);
  assert.match(content.html, /Payment Confirmation/);
});

test('paid invoice PDF is a valid attachment generated from invoice data', async () => {
  const original = CompanyProfile.findOne; CompanyProfile.findOne = async () => null;
  try { const pdf = await buildPaidInvoicePdf(invoice); assert.equal(pdf.subarray(0, 5).toString(), '%PDF-'); assert.ok(pdf.length > 2000); }
  finally { CompanyProfile.findOne = original; }
});
