import PDFDocument from 'pdfkit';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import CompanyProfile from '../../models/CompanyProfile.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../..');
const signaturePath = path.join(root, 'frontend', 'public', 'assets', 'DD Signature.png');
const clean = (value, fallback = '') => String(value ?? '').replace(/[\u2010-\u2015]/g, '-').trim() || fallback;
const date = (value) => value ? new Date(value).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : 'Not set';
const number = (value) => Number(value || 0);
const amount = (value) => number(value).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const small = ['', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen'];
const tens = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];
const belowHundred = (value) => value < 20 ? small[value] : `${tens[Math.floor(value / 10)]}${value % 10 ? ` ${small[value % 10]}` : ''}`;
const belowThousand = (value) => `${Math.floor(value / 100) ? `${small[Math.floor(value / 100)]} Hundred` : ''}${Math.floor(value / 100) && value % 100 ? ' ' : ''}${value % 100 ? belowHundred(value % 100) : ''}`;
const amountWords = (value) => { let remaining = Math.round(number(value)); if (!remaining) return 'Indian Rupee Zero Only'; const groups = [[10000000, 'Crore'], [100000, 'Lakh'], [1000, 'Thousand']]; const parts = []; for (const [divisor, label] of groups) { const group = Math.floor(remaining / divisor); if (group) parts.push(`${belowThousand(group)} ${label}`); remaining %= divisor; } if (remaining) parts.push(belowThousand(remaining)); return `Indian Rupee ${parts.join(' ')} Only`; };
const logoBuffer = (dataUrl) => {
  const match = String(dataUrl || '').match(/^data:image\/(?:png|jpeg);base64,([A-Za-z0-9+/]+={0,2})$/);
  return match ? Buffer.from(match[1], 'base64') : null;
};

export const buildPaidInvoicePdf = async (invoice) => {
  const savedCompany = await CompanyProfile.findOne({ where: { tenantId: invoice.tenantId } }).catch(() => null);
  const company = {
    companyName: savedCompany?.companyName || 'Finance Team',
    address: savedCompany?.address || '',
    gst: savedCompany?.gst || '',
    phone: savedCompany?.phone || '',
    email: savedCompany?.email || '',
    website: savedCompany?.website || '',
    logoDataUrl: savedCompany?.logoDataUrl || '',
  };
  const recipient = invoice.student || invoice.client; const recipientName = clean(recipient?.name || recipient?.clientName || invoice.clientName, 'Customer'); const recipientEmail = clean(recipient?.email || invoice.clientEmail);
  const items = invoice.items?.length ? invoice.items : [{ description: invoice.description || 'Invoice amount', quantity: 1, unitPrice: invoice.amount, lineSubtotal: invoice.subtotal || invoice.amount, taxRate: 0, taxAmount: 0 }];
  const payments = (invoice.payments || []).filter((payment) => payment.status === 'completed'); const paidAmount = payments.reduce((sum, payment) => sum + number(payment.amount), 0) || number(invoice.amount);
  const subtotal = number(invoice.subtotal) || items.reduce((sum, item) => sum + number(item.lineSubtotal || number(item.quantity || 1) * number(item.unitPrice)), 0); const taxAmount = number(invoice.taxAmount); const cgst = taxAmount / 2; const sgst = taxAmount / 2; const grandTotal = number(invoice.totalAmount || invoice.amount); const balanceDue = Math.max(0, grandTotal - paidAmount);
  return new Promise((resolve, reject) => {
    const chunks = []; const doc = new PDFDocument({ size: 'A4', margins: { top: 40, bottom: 44, left: 40, right: 40 }, bufferPages: true, info: { Title: `Tax Invoice ${invoice.invoiceNumber}`, Author: company.companyName } });
    doc.on('data', (chunk) => chunks.push(chunk)); doc.on('error', reject); doc.on('end', () => resolve(Buffer.concat(chunks)));
    const left = 40; const right = 555; const width = 515; const border = '#525252';
    doc.rect(left, 45, width, 748).lineWidth(0.7).strokeColor(border).stroke();
    doc.rect(left, 45, width, 112).stroke();
    const savedLogo = logoBuffer(company.logoDataUrl);
    if (savedLogo) { try { doc.image(savedLogo, 48, 50, { fit: [104, 100] }); } catch {} }
    doc.font('Helvetica-Bold').fontSize(11).fillColor('#111111').text(company.companyName, 174, 57, { width: 365 });
    doc.font('Helvetica').fontSize(7.2).text(company.address, 174, 76, { width: 250, lineGap: 2 });
    doc.text(`GSTIN: ${company.gst}\nContact: ${company.phone} | ${company.email}\n${company.website}`, 300, 98, { width: 239, align: 'right', lineGap: 2 });
    doc.font('Helvetica-Bold').fontSize(18).text('TAX INVOICE', 330, 130, { width: 209, align: 'right' });
    doc.roundedRect(461, 51, 78, 22, 3).fillAndStroke('#ecfdf5', '#16a34a'); doc.font('Helvetica-Bold').fontSize(9).fillColor('#15803d').text('PAID', 461, 58, { width: 78, align: 'center' });
    let y = 157;
    doc.rect(left, y, width, 72).strokeColor(border).stroke();
    const label = (name, value, offset, valueWidth = 360) => { doc.font('Helvetica').fontSize(7.4).fillColor('#111111').text(name, 49, y + offset, { width: 95 }); doc.font('Helvetica-Bold').text(`: ${clean(value, 'Not set')}`, 145, y + offset, { width: valueWidth, lineGap: 1 }); };
    label('Invoice Number', invoice.invoiceNumber, 7); label('Invoice Date', date(invoice.issueDate), 19); label('Terms', invoice.terms || 'Due on Receipt', 31, 390); label('Due Date', date(invoice.dueDate), 57);
    y += 72; doc.rect(left, y, width, 18).fillAndStroke('#f5f5f5', border); doc.font('Helvetica-Bold').fontSize(8).fillColor('#111111').text('Bill To', 49, y + 5);
    y += 18; const billHeight = 65; doc.rect(left, y, width, billHeight).stroke(); const billLines = [`Name: ${recipientName}`, invoice.clientCompany ? `Company: ${invoice.clientCompany}` : null, recipientEmail ? `Email: ${recipientEmail}` : null, invoice.clientPhone ? `Phone: ${invoice.clientPhone}` : null, invoice.clientGST ? `GSTIN: ${invoice.clientGST}` : null, invoice.clientAddress ? `Address: ${invoice.clientAddress}` : null].filter(Boolean); doc.font('Helvetica').fontSize(7.5).text(billLines.join('\n'), 49, y + 7, { width: 495, lineGap: 2.2 });
    y += billHeight;
    const columns = [{ t: 'S.No', w: 28 }, { t: 'Item & Description', w: 135 }, { t: 'HSN/SAC', w: 50 }, { t: 'Rate', w: 62 }, { t: 'CGST %', w: 45 }, { t: 'CGST Amt', w: 55 }, { t: 'SGST %', w: 45 }, { t: 'SGST Amt', w: 55 }, { t: 'Amount', w: 40 }];
    const tableHeader = () => { let x = left; doc.rect(left, y, width, 29).fillAndStroke('#f2f2f2', border); doc.font('Helvetica-Bold').fontSize(6.2).fillColor('#111111'); for (const column of columns) { doc.moveTo(x, y).lineTo(x, y + 29).stroke(); doc.text(column.t, x + 2, y + 10, { width: column.w - 4, align: 'center' }); x += column.w; } doc.moveTo(right, y).lineTo(right, y + 29).stroke(); y += 29; };
    tableHeader();
    items.forEach((item, index) => { const description = clean(item.description, 'Invoice item'); const rowHeight = Math.max(32, doc.heightOfString(description, { width: 127 }) + 12); if (y + rowHeight > 650) { doc.addPage(); doc.rect(left, 45, width, 748).strokeColor(border).stroke(); y = 58; tableHeader(); } const qty = number(item.quantity || 1); const rate = number(item.lineSubtotal || qty * number(item.unitPrice)); const itemTax = number(item.taxAmount); const ratePercent = number(item.taxRate) / 2; const values = [String(index + 1), description, clean(item.hsnSac || item.hsnSacCode, '9983'), amount(rate), `${amount(ratePercent)}%`, amount(itemTax / 2), `${amount(ratePercent)}%`, amount(itemTax / 2), amount(rate)]; let x = left; doc.rect(left, y, width, rowHeight).strokeColor(border).stroke(); doc.font('Helvetica').fontSize(6.4).fillColor('#111111'); values.forEach((value, columnIndex) => { const column = columns[columnIndex]; doc.moveTo(x, y).lineTo(x, y + rowHeight).stroke(); doc.text(value, x + 3, y + 7, { width: column.w - 6, align: columnIndex === 1 ? 'left' : columnIndex === 0 || columnIndex === 2 || columnIndex === 4 || columnIndex === 6 ? 'center' : 'right' }); x += column.w; }); doc.moveTo(right, y).lineTo(right, y + rowHeight).stroke(); y += rowHeight; });
    if (y > 590) { doc.addPage(); doc.rect(left, 45, width, 748).strokeColor(border).stroke(); y = 58; }
    const detailTop = y; const detailHeight = 233; const totalsX = 328; doc.rect(left, detailTop, width, detailHeight).stroke(); doc.moveTo(totalsX, detailTop).lineTo(totalsX, detailTop + 200).stroke();
    doc.font('Helvetica-Bold').fontSize(7.5).text('Amount in Words', 49, detailTop + 9); doc.font('Helvetica-BoldOblique').fontSize(7.2).text(amountWords(grandTotal), 49, detailTop + 24, { width: 265, lineGap: 2 });
    const totals = [['Sub Total', subtotal], ['CGST', cgst], ['SGST', sgst], ['Adjustment', number(invoice.adjustment)], ['Total', grandTotal], ['Payment Made', paidAmount], ['Balance Due', balanceDue]]; totals.forEach(([name, value], index) => { const rowY = detailTop + 9 + index * 15; const bold = ['Total', 'Balance Due'].includes(name); doc.font(bold ? 'Helvetica-Bold' : 'Helvetica').fontSize(7.4).fillColor('#111111').text(name, totalsX + 10, rowY, { width: 95, align: 'right' }); doc.fillColor(name === 'Payment Made' ? '#15803d' : '#111111').text(amount(value), totalsX + 115, rowY, { width: 100, align: 'right' }); });
    const signatureY = detailTop + 108; doc.moveTo(totalsX, signatureY).lineTo(right, signatureY).stroke(); if (fs.existsSync(signaturePath)) { try { doc.image(signaturePath, 381, signatureY + 3, { width: 125, height: 45 }); } catch {} } else doc.moveTo(370, signatureY + 46).lineTo(505, signatureY + 46).stroke();
    doc.font('Helvetica-Bold').fontSize(6.5).fillColor('#111111').text('Authorized Signature', 348, signatureY + 51, { width: 187, align: 'center' }); doc.text(company.companyName, 348, signatureY + 64, { width: 187, align: 'center' }); doc.font('Helvetica').text('Authorized Signatory', 348, signatureY + 76, { width: 187, align: 'center' });
    const thanksY = detailTop + 200; doc.moveTo(left, thanksY).lineTo(right, thanksY).stroke(); doc.font('Helvetica-Bold').fontSize(8).text('Thank you for your business.', left, thanksY + 8, { width, align: 'center' }); doc.font('Helvetica').fontSize(6.5).fillColor('#555555').text('We appreciate your trust and look forward to serving you again.', left, thanksY + 20, { width, align: 'center' });
    const range = doc.bufferedPageRange(); for (let index = range.start; index < range.start + range.count; index += 1) { doc.switchToPage(index); doc.page.margins.bottom = 0; doc.font('Helvetica').fontSize(7).fillColor('#777777').text(`${company.companyName} | ${clean(invoice.invoiceNumber)} | Page ${index + 1} of ${range.count}`, 40, 806, { width: 515, align: 'center', lineBreak: false }); }
    doc.end();
  });
};
