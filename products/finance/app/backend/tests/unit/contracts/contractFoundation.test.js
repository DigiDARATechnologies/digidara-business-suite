import assert from 'node:assert/strict';
import test from 'node:test';
import fs from 'node:fs/promises';
import Project from '../../../src/models/Project.js';
import Contract from '../../../src/models/Contract.js';
import ContractDocument from '../../../src/models/ContractDocument.js';
import Client from '../../../src/models/Client.js';
import '../../../src/models/associations.js';
import { CONTRACT_DOCUMENT_TYPES, CONTRACT_TYPES, derivedContractStatus, getContractTypeDisplay, validateContractDocumentMetadata, validateContractInput } from '../../../src/services/contracts/contractValidationService.js';
import { maxContractUploadBytes, removeContractDocumentFile, resolveContractDocumentPath, storeContractDocument, validateContractUpload } from '../../../src/services/contracts/contractDocumentStorageService.js';
import * as migration from '../../../migrations/20260825000100-create-contracts-and-documents.js';
import * as customTypeMigration from '../../../migrations/20260825000200-add-custom-contract-type.js';
import { migrations } from '../../../src/config/migrations.js';
import { contractTypeFormValues, getContractTypeDisplay as getFrontendContractTypeDisplay } from '../../../../frontend/src/features/contracts/utils/contractType.js';

test('Contracts support client ownership while preserving existing Project ownership', () => {
  assert.equal(Project.associations.contracts.target, Contract);
  assert.equal(Client.associations.contracts.target, Contract);
  assert.equal(Contract.associations.project.target, Project);
  assert.equal(Contract.associations.client.target, Client);
  assert.equal(Contract.associations.documents.target, ContractDocument);
  assert.equal(ContractDocument.associations.contract.target, Contract);
  assert.equal(Project.associations.contracts.associationType, 'HasMany');
});

test('contract validation requires title or number and accepts multiple contracts for one existing project', () => {
  assert.throws(() => validateContractInput({}), /title or contract number/i);
  const main = validateContractInput({ title: 'Main Contract', status: 'Active', currency: 'INR', contractType: 'Service Agreement' });
  const amendment = validateContractInput({ contractNumber: 'AMD-1', contractType: 'NDA', currency: 'USD' });
  assert.equal(main.title, 'Main Contract'); assert.equal(amendment.contractNumber, 'AMD-1');
});

test('all eight predefined contract types save and invalid API values are rejected', () => {
  assert.equal(CONTRACT_TYPES.length, 8);
  for (const contractType of CONTRACT_TYPES.filter((value) => value !== 'Other')) assert.equal(validateContractInput({ title: 'X', contractType }).contractType, contractType);
  assert.throws(() => validateContractInput({ title: 'X', contractType: 'Arbitrary Agreement' }), /Contract type must/);
});

test('Other requires trimmed custom text, persists it, and predefined selection clears stale custom text', () => {
  assert.throws(() => validateContractInput({ title: 'X', contractType: 'Other', customContractType: '   ' }), /Specify Contract Type/);
  const custom = validateContractInput({ title: 'X', contractType: 'Other', customContractType: '  AI Implementation Agreement  ' });
  assert.equal(custom.customContractType, 'AI Implementation Agreement'); assert.equal(getContractTypeDisplay(custom), 'AI Implementation Agreement');
  const switched = validateContractInput({ title: 'X', contractType: 'Consulting Agreement', customContractType: 'Stale custom value' });
  assert.equal(switched.customContractType, null); assert.equal(getContractTypeDisplay(switched), 'Consulting Agreement');
});

test('edit helper loads predefined, normalized custom, and historical custom values safely', () => {
  assert.deepEqual(contractTypeFormValues({ contractType: 'Consulting Agreement' }), { contractType: 'Consulting Agreement', customContractType: '' });
  assert.deepEqual(contractTypeFormValues({ contractType: 'Other', customContractType: 'Digital Transformation Agreement' }), { contractType: 'Other', customContractType: 'Digital Transformation Agreement' });
  assert.deepEqual(contractTypeFormValues({ contractType: 'Historical Custom Agreement' }), { contractType: 'Other', customContractType: 'Historical Custom Agreement' });
  assert.equal(getFrontendContractTypeDisplay({ contractType: 'Other', customContractType: 'Digital Transformation Agreement' }), 'Digital Transformation Agreement');
  assert.equal(getFrontendContractTypeDisplay({ contractType: 'Other' }), 'Other');
});

test('contract status, currency, dates, and value are validated deterministically', () => {
  assert.throws(() => validateContractInput({ title: 'X', status: 'Expired' }), /Status must/);
  assert.throws(() => validateContractInput({ title: 'X', currency: 'AED' }), /Currency must/);
  assert.throws(() => validateContractInput({ title: 'X', startDate: '2026-08-20', endDate: '2026-08-19' }), /End date/);
  assert.throws(() => validateContractInput({ title: 'X', effectiveDate: 'bad' }), /YYYY-MM-DD/);
  assert.throws(() => validateContractInput({ title: 'X', contractValue: -1 }), /non-negative/);
  assert.equal(derivedContractStatus({ status: 'Active', endDate: '2026-08-01' }, '2026-08-25'), 'Expired');
});

test('contract document types are bounded', () => {
  assert.ok(CONTRACT_DOCUMENT_TYPES.includes('Signed Contract'));
  assert.deepEqual(validateContractDocumentMetadata({ documentType: 'NDA', description: 'Mutual NDA' }), { documentType: 'NDA', description: 'Mutual NDA' });
  assert.throws(() => validateContractDocumentMetadata({ documentType: 'Executable' }), /Document type/);
});

test('valid PDF, JPG, and PNG signatures are accepted and hashed', () => {
  const pdf = validateContractUpload({ buffer: Buffer.from('%PDF-1.4\n%%EOF'), originalFilename: 'contract.pdf', declaredMimeType: 'application/pdf' });
  const jpg = validateContractUpload({ buffer: Buffer.from([0xff, 0xd8, 0xff, 0x00]), originalFilename: 'photo.jpeg', declaredMimeType: 'image/jpeg' });
  const png = validateContractUpload({ buffer: Buffer.from([137,80,78,71,13,10,26,10,0]), originalFilename: 'scan.png', declaredMimeType: 'image/png' });
  assert.match(pdf.sha256Hash, /^[a-f0-9]{64}$/); assert.equal(jpg.mimeType, 'image/jpeg'); assert.equal(png.extension, '.png');
});

test('invalid extension, MIME mismatch, signature mismatch, and oversized files are rejected', () => {
  assert.throws(() => validateContractUpload({ buffer: Buffer.from('%PDF-1.4'), originalFilename: 'contract.jpg', declaredMimeType: 'application/pdf' }), /extension/i);
  assert.throws(() => validateContractUpload({ buffer: Buffer.from('%PDF-1.4'), originalFilename: 'contract.pdf', declaredMimeType: 'image/png' }), /MIME/i);
  assert.throws(() => validateContractUpload({ buffer: Buffer.from('MZ executable'), originalFilename: 'contract.pdf', declaredMimeType: 'application/pdf' }), /not a valid/i);
  const previous = process.env.CONTRACT_UPLOAD_MAX_MB; process.env.CONTRACT_UPLOAD_MAX_MB = '0.000001';
  try { assert.throws(() => validateContractUpload({ buffer: Buffer.from('%PDF-1.4'), originalFilename: 'contract.pdf', declaredMimeType: 'application/pdf' }), /upload limit/i); } finally { if (previous === undefined) delete process.env.CONTRACT_UPLOAD_MAX_MB; else process.env.CONTRACT_UPLOAD_MAX_MB = previous; }
  assert.ok(maxContractUploadBytes() > 0);
});

test('protected storage uses generated filenames, persists bytes, and blocks traversal', async () => {
  const buffer = Buffer.from('%PDF-1.4\ncontract persistence\n%%EOF');
  const stored = await storeContractDocument(buffer, '.pdf');
  try { assert.notEqual(stored.storedFilename, 'contract.pdf'); assert.deepEqual(await fs.readFile(resolveContractDocumentPath(stored.storagePath)), buffer); assert.throws(() => resolveContractDocumentPath('../outside.pdf'), /Invalid contract document storage path/); } finally { await removeContractDocumentFile(stored.absolutePath); }
});

test('additive migration creates only Contracts and ContractDocuments and is registered before extensions', async () => {
  const tables = []; const created = []; const indexes = [];
  const qi = { showAllTables: async () => tables, createTable: async (name) => { tables.push(name); created.push(name); }, addIndex: async (table, fields, options) => indexes.push({ table, fields, name: options.name }), dropTable: async (name) => { tables.splice(tables.indexOf(name), 1); } };
  const Sequelize = { INTEGER: 'INTEGER', STRING: () => 'STRING', TEXT: 'TEXT', DATEONLY: 'DATEONLY', DATE: 'DATE', BIGINT: 'BIGINT', DECIMAL: () => 'DECIMAL', ENUM: (...values) => ({ values }) };
  await migration.up(qi, Sequelize);
  assert.deepEqual(created, ['Contracts', 'ContractDocuments']); assert.ok(indexes.some((index) => index.name === 'contracts_project_id_idx')); assert.ok(migrations.some(([name]) => name === '20260825000100-create-contracts-and-documents.js'));
  await migration.down(qi); assert.deepEqual(tables, []);
});

test('custom contract type migration is additive and preserves historical custom values', async () => {
  let hasCustom = false; const queries = [];
  const qi = { describeTable: async () => hasCustom ? { contractType: {}, customContractType: {} } : { contractType: {} }, addColumn: async (_table, column) => { assert.equal(column, 'customContractType'); hasCustom = true; }, removeColumn: async (_table, column) => { assert.equal(column, 'customContractType'); hasCustom = false; }, sequelize: { query: async (sql) => queries.push(sql) } };
  await customTypeMigration.up(qi, { STRING: 'STRING' });
  assert.equal(hasCustom, true); assert.match(queries[0], /customContractType = contractType/); assert.ok(migrations.some(([name]) => name === '20260825000200-add-custom-contract-type.js'));
  await customTypeMigration.down(qi); assert.equal(hasCustom, false); assert.match(queries[1], /contractType = customContractType/);
});
