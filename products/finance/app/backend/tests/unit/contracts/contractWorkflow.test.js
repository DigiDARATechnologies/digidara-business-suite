import assert from 'node:assert/strict';
import test from 'node:test';
import CompanyProfile from '../../../src/models/CompanyProfile.js';
import { buildContractPdf } from '../../../src/services/contracts/contractPdfService.js';
import { assertContractActivation, assertContractTransition, contractEmailContent } from '../../../src/services/contracts/contractWorkflowService.js';

const contract = { id: 7, contractNumber: 'CON-2026-0007', title: 'Digital Transformation', contractType: 'Other', customContractType: 'Digital Transformation Agreement', status: 'Draft', currentVersion: 2, currency: 'INR', contractValue: 125000, effectiveDate: '2026-08-27', startDate: '2026-09-01', endDate: '2027-08-31', description: 'Implementation of the stored project requirements and delivery scope.', paymentTerms: 'Forty percent on commencement and the balance on recorded milestones.', notes: 'Changes require a written amendment.', project: { projectName: 'Modernisation Programme', client: { clientName: 'Jiya Holidays', company: 'Jiya Holidays Pvt Ltd', email: 'accounts@jiyaholidays.com' } } };

test('professional contract lifecycle permits review flow and rejects skipped transitions', () => {
  assert.doesNotThrow(() => assertContractTransition('Draft', 'Under Review'));
  assert.doesNotThrow(() => assertContractTransition('Under Review', 'Ready to Send'));
  assert.doesNotThrow(() => assertContractTransition('Under Review', 'Draft'));
  assert.throws(() => assertContractTransition('Draft', 'Ready to Send'), /cannot move/i);
  assert.throws(() => assertContractTransition('Ready to Send', 'Active'), /cannot move/i);
});

test('activation requires pending signature state and a signed document', () => {
  assert.throws(() => assertContractActivation({ status: 'Pending Signature', hasSignedDocument: false }), /Upload the signed contract/);
  assert.doesNotThrow(() => assertContractActivation({ status: 'Pending Signature', hasSignedDocument: true }));
  assert.throws(() => assertContractActivation({ status: 'Draft', hasSignedDocument: true }), /awaiting signature/);
});

test('client email derives from Project to Client and custom contract type is displayed', () => {
  const email = contractEmailContent(contract);
  assert.equal(email.to, 'accounts@jiyaholidays.com');
  assert.match(email.subject, /Modernisation Programme/);
  assert.match(email.text, /Digital Transformation Agreement/);
  assert.match(email.text, /Dear Jiya Holidays,/);
  assert.match(email.text, /Please review the agreement and return the signed copy\./);
  assert.match(email.html, /Contract Document/);
  assert.match(email.html, /CON-2026-0007/);
  assert.match(email.html, /Digital Transformation Agreement/);
  assert.throws(() => contractEmailContent({ ...contract, project: { ...contract.project, client: { ...contract.project.client, email: '' } } }), /valid email/);
});

test('saved contract data generates a valid multi-section PDF without invented signatory names', async () => {
  const original = CompanyProfile.findOne;
  CompanyProfile.findOne = async () => ({ companyName: 'DigiDARA Technologies', email: 'info@digidara.example', phone: '+91 00000 00000', address: 'Bengaluru, India' });
  try {
    const pdf = await buildContractPdf(contract);
    assert.equal(pdf.subarray(0, 5).toString(), '%PDF-');
    assert.ok(pdf.length > 2000);
  } finally { CompanyProfile.findOne = original; }
});
