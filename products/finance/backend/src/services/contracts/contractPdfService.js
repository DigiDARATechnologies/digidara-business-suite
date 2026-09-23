import PDFDocument from 'pdfkit';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import CompanyProfile from '../../models/CompanyProfile.js';
import { getContractTypeDisplay } from './contractValidationService.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../..');
const logoPath = path.join(root, 'frontend', 'src', 'assets', 'logos', 'DD logo.jpg');
const CONTRACT_COMPANY_FALLBACK = Object.freeze({
  companyName: 'DigiDARA Technologies Private Limited',
  address: 'No 8, Periyasamy Tower, 2nd Floor, Chathiram Bus Stand Near, Trichy Tamil Nadu 620002',
  gst: '33AALCD2580N1ZB',
  phone: '9500406945',
  email: 'senthilkumar@digidaratechnologies.com',
  website: 'www.digidaratechnologies.com',
});
const safe = (value, fallback = 'Not specified') => String(value || '').trim() || fallback;
const date = (value) => value ? new Date(`${String(value).slice(0, 10)}T00:00:00Z`).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC' }) : 'Not specified';
const money = (value, currency) => value === null || value === undefined ? 'Not specified' : `${currency || 'INR'} ${Number(value).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const escapePdfText = (value) => safe(value).replace(/[\u2010-\u2015]/g, '-');
const website = (value) => safe(value, '').replace(/^https?:\/\//i, '').replace(/\/$/, '');

const drawLetterhead = (doc, company) => {
  if (fs.existsSync(logoPath)) {
    try { doc.image(logoPath, 54, 42, { fit: [82, 58], align: 'left', valign: 'center' }); } catch {}
  }
  const x = 174; const width = 367;
  doc.font('Helvetica-Bold').fontSize(13.5).fillColor('#111827').text(escapePdfText(company.companyName), x, 42, { width, align: 'right', lineBreak: false });
  doc.font('Helvetica').fontSize(8.3).fillColor('#475569').text(escapePdfText(company.address), x, 62, { width, align: 'right', lineGap: 1.5 });
  let y = Math.max(82, doc.y + 2);
  if (company.gst) {
    doc.font('Helvetica-Bold').fontSize(8.3).fillColor('#334155').text(`GSTIN: ${escapePdfText(company.gst)}`, x, y, { width, align: 'right', lineBreak: false });
    y += 12;
  }
  const contacts = [company.phone, company.email].filter(Boolean).map(escapePdfText).join(' | ');
  if (contacts) {
    doc.font('Helvetica').fontSize(8.3).fillColor('#475569').text(`Contact: ${contacts}`, x, y, { width, align: 'right', lineBreak: false });
    y += 12;
  }
  if (company.website) doc.font('Helvetica').fontSize(8.3).fillColor('#6d28d9').text(website(company.website), x, y, { width, align: 'right', lineBreak: false });
  doc.moveTo(54, 125).lineTo(541, 125).lineWidth(1.5).strokeColor('#7c3aed').stroke();
};

const section = (doc, title, body) => {
  if (doc.y > 690) doc.addPage();
  const headingY = doc.y + 8;
  doc.font('Helvetica-Bold').fontSize(11).fillColor('#5b21b6').text(title.toUpperCase(), 54, headingY, { width: 487, characterSpacing: 0.8 });
  doc.font('Helvetica').fontSize(10).fillColor('#263247').text(escapePdfText(body), 54, doc.y + 5, { width: 487, lineGap: 3, align: 'left' });
};
const detailRow = (doc, leftLabel, leftValue, rightLabel, rightValue) => {
  if (doc.y > 700) doc.addPage();
  const y = doc.y; const rowHeight = 46;
  doc.roundedRect(54, y, 487, rowHeight, 4).fillAndStroke('#f8fafc', '#e2e8f0');
  doc.moveTo(297.5, y).lineTo(297.5, y + rowHeight).lineWidth(0.7).strokeColor('#e2e8f0').stroke();
  doc.font('Helvetica-Bold').fontSize(7.5).fillColor('#64748b').text(leftLabel.toUpperCase(), 66, y + 9, { width: 219, lineBreak: false });
  doc.font('Helvetica').fontSize(9.5).fillColor('#111827').text(escapePdfText(leftValue), 66, y + 23, { width: 219, lineBreak: false, ellipsis: true });
  doc.font('Helvetica-Bold').fontSize(7.5).fillColor('#64748b').text(rightLabel.toUpperCase(), 310, y + 9, { width: 219, lineBreak: false });
  doc.font('Helvetica').fontSize(9.5).fillColor('#111827').text(escapePdfText(rightValue), 310, y + 23, { width: 219, lineBreak: false, ellipsis: true });
  doc.y = y + rowHeight + 7;
};

export const buildContractPdf = async (contract) => {
  const savedCompany = await CompanyProfile.findOne({ where: { tenantId: contract.tenantId } }).catch(() => null);
  const company = Object.fromEntries(Object.entries(CONTRACT_COMPANY_FALLBACK).map(([key, fallback]) => [key, safe(savedCompany?.[key], fallback)]));
  const companyName = company.companyName;
  const client = contract.project?.client || contract.client;
  const project = contract.project;
  return new Promise((resolve, reject) => {
    const chunks = [];
    const doc = new PDFDocument({ size: 'A4', margins: { top: 50, bottom: 54, left: 54, right: 54 }, bufferPages: true, info: { Title: contract.title || contract.contractNumber, Author: companyName, Subject: `Contract ${contract.contractNumber}` } });
    doc.on('data', (chunk) => chunks.push(chunk)); doc.on('error', reject); doc.on('end', () => resolve(Buffer.concat(chunks)));
    drawLetterhead(doc, company);
    doc.font('Helvetica-Bold').fontSize(22).fillColor('#111827').text(escapePdfText(contract.title || 'Contract Agreement'), 54, 149, { width: 487, align: 'center' });
    doc.font('Helvetica-Bold').fontSize(10).fillColor('#6d28d9').text(`${safe(contract.contractNumber)} | ${escapePdfText(getContractTypeDisplay(contract))}`, 54, doc.y + 7, { width: 487, align: 'center' });
    section(doc, 'Parties', `This agreement is between ${companyName} ("DigiDARA") and ${safe(client?.clientName || project?.student?.name, 'the Client')} ${client?.company ? `of ${client.company}` : ''}, in relation to the project identified below.`);
    detailRow(doc, 'Client / Customer', client?.clientName || project?.student?.name, 'Company', client?.company || 'Not specified');
    // Workflow states such as "Under Review" are internal controls and must not
    // be frozen into the client-facing PDF generated during the review stage.
    detailRow(doc, 'Project', project?.projectName, 'Contract Reference', contract.contractNumber);
    section(doc, 'Contract Details', 'The following dates and commercial values are taken from the saved Contract record.');
    detailRow(doc, 'Effective Date', date(contract.effectiveDate), 'Start Date', date(contract.startDate));
    detailRow(doc, 'End Date', date(contract.endDate), 'Contract Value', money(contract.totalValue ?? contract.contractValue, contract.currency));
    section(doc, 'Project / Scope', contract.description || `This contract relates to the ${safe(project?.projectName)} project. No additional scope has been recorded.`);
    section(doc, 'Commercial Terms', `Contract value: ${money(contract.totalValue ?? contract.contractValue, contract.currency)}\n\nPayment terms:\n${safe(contract.paymentTerms)}`);
    section(doc, 'Terms / Notes', contract.notes || 'No additional terms or notes have been recorded.');
    if (doc.y > 560) doc.addPage();
    section(doc, 'Signatures', 'By signing below, each party confirms acceptance of the recorded contract terms.');
    const signatureY = doc.y + 18;
    for (const [x, heading] of [[54, 'For DigiDARA'], [310, 'For Client']]) {
      doc.font('Helvetica-Bold').fontSize(10).fillColor('#111827').text(heading, x, signatureY, { width: 220 });
      doc.font('Helvetica').fontSize(9).fillColor('#475569').text('Authorized Signatory\n\nName: __________________________\nTitle:  __________________________\nSignature: _______________________\nDate:   __________________________', x, signatureY + 25, { width: 220, lineGap: 8 });
    }
    const range = doc.bufferedPageRange();
    for (let index = range.start; index < range.start + range.count; index += 1) {
      doc.switchToPage(index);
      doc.page.margins.bottom = 0;
      doc.font('Helvetica').fontSize(8).fillColor('#94a3b8').text(`${companyName} | ${safe(contract.contractNumber)} | Page ${index + 1} of ${range.count}`, 54, 812, { width: 487, align: 'center', lineBreak: false });
    }
    doc.end();
  });
};
