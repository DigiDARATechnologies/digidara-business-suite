import Invoice from '../../models/Invoice.js';
import InvoiceItem from '../../models/InvoiceItem.js';
import Payment from '../../models/Payment.js';
import Client from '../../models/Client.js';
import Student from '../../models/Student.js';
import InvoiceDeliveryHistory from '../../models/InvoiceDeliveryHistory.js';
import '../../models/associations.js';
import { sendEmail } from '../email/emailService.js';
import { recordAuditEvent } from '../audit/auditService.js';
import { buildPaidInvoicePdf } from './invoicePdfService.js';

const clean = (value) => String(value || '').replace(/[\r\n]+/g, ' ').trim();
const escapeHtml = (value) => clean(value).replace(/[&<>"']/g, (character) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[character]);
export const paidInvoiceEmailContent = ({ invoice, recipientName, email, companyProfile }) => {
  const companyName = companyProfile?.companyName || 'Finance Team';
  const invoiceNumber = clean(invoice.invoiceNumber);
  const formattedAmount = `${clean(invoice.currency || 'INR')} ${Number(invoice.amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`;
  const text = `Dear ${clean(recipientName)},\n\nThank you. We have received full payment for Invoice ${invoiceNumber}.\n\nInvoice Number: ${invoiceNumber}\nAmount Paid: ${formattedAmount}\nPayment Status: Paid\n\nPlease find the paid invoice attached for your records.\n\nRegards,\n${companyName}`;
  const html = `<div style="margin:0;background:#f5f3ff;padding:28px 12px;font-family:Arial,sans-serif;color:#1e293b"><div style="max-width:600px;margin:auto;background:#fff;border:1px solid #e2e8f0;border-radius:14px;overflow:hidden"><div style="background:#5b21b6;padding:24px 30px;color:#fff"><div style="font-size:21px;font-weight:700">${escapeHtml(companyName)}</div><div style="margin-top:4px;color:#ddd6fe;font-size:13px">Payment Confirmation</div></div><div style="padding:30px"><p>Dear <strong>${escapeHtml(recipientName)}</strong>,</p><p>Thank you. We have received full payment for Invoice <strong>${escapeHtml(invoiceNumber)}</strong>.</p><div style="margin:22px 0;padding:16px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px"><p style="margin:0 0 10px">Invoice Number: <strong>${escapeHtml(invoiceNumber)}</strong></p><p style="margin:0 0 10px">Amount Paid: <strong>${escapeHtml(formattedAmount)}</strong></p><p style="margin:0;color:#15803d">Payment Status: <strong>Paid</strong></p></div><p>Please find the paid invoice attached for your records.</p><p style="margin-bottom:0">Regards,<br><strong>${escapeHtml(companyName)}</strong></p></div></div></div>`;
  return { to: clean(email), subject: `Payment Received - Invoice ${invoiceNumber}`, text, html };
};
export const sendPaidInvoiceToRecipient = async (invoiceId, auditContext = null) => {
  const invoice = await Invoice.findByPk(invoiceId, { include: [{ model: Client, as: 'client', required: false }, { model: Student, as: 'student', required: false }, { model: InvoiceItem, as: 'items', required: false }, { model: Payment, as: 'payments', required: false }] });
  if (!invoice || String(invoice.paymentStatus).toLowerCase() !== 'paid') return { status: 'skipped', reason: 'invoice_not_paid' };
  const recipient = invoice.student || invoice.client; const recipientType = invoice.student ? 'Student' : 'Client';
  const recipientName = clean(recipient?.name || recipient?.clientName || invoice.clientName || 'Customer'); const email = clean(recipient?.email || invoice.clientEmail);
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return { status: 'skipped', reason: 'recipient_email_missing' };
  const [history, created] = await InvoiceDeliveryHistory.findOrCreate({ where: { invoiceId: invoice.id, deliveryType: 'Paid Invoice' }, defaults: { recipientType, recipientEmail: email, status: 'Pending' } });
  if (!created && history.status === 'Sent') return { status: 'duplicate', sentAt: history.sentAt, recipientEmail: history.recipientEmail };
  await history.update({ recipientType, recipientEmail: email, status: 'Pending', errorMessage: null });
  try {
    const { default: CompanyProfile } = await import('../../models/CompanyProfile.js');
    const companyProfile = await CompanyProfile.findOne({ where: { tenantId: invoice.tenantId } }).catch(() => null);
    const pdf = await buildPaidInvoicePdf(invoice);
    const invoiceNumber = clean(invoice.invoiceNumber); const content = paidInvoiceEmailContent({ invoice, recipientName, email, companyProfile });
    const safeInvoiceNumber = invoiceNumber.replace(/[^a-zA-Z0-9_-]+/g, '-');
    const companyPrefix = String(companyProfile?.companyName || 'Finance').replace(/[^a-zA-Z0-9_-]+/g, '_');
    const result = await sendEmail({ ...content, attachments: [{ filename: `${companyPrefix}_Tax_Invoice_${safeInvoiceNumber}.pdf`, content: pdf, contentType: 'application/pdf' }] });
    await history.update({ status: 'Sent', sentAt: new Date(), messageId: clean(result?.messageId).slice(0, 255) || null });
    if (auditContext) await recordAuditEvent({ action: 'PAID_INVOICE_EMAILED', entityType: 'Invoice', entityId: invoice.id, description: `Paid invoice emailed to ${email}.`, metadata: { invoiceDeliveryHistoryId: history.id, recipientType, recipientEmail: email }, context: auditContext });
    return { status: 'sent', recipientType, recipientEmail: email, sentAt: history.sentAt };
  } catch (error) {
    await history.update({ status: 'Failed', errorMessage: 'Paid invoice email delivery failed. Retry when email service is available.' });
    return { status: 'failed', recipientType, recipientEmail: email };
  }
};
