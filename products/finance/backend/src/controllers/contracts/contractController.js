import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import { Op } from 'sequelize';
import sequelize from '../../config/db.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import { tenantFind, tenantFindAll, tenantCreate, ensureTenantOwnership } from '../../utils/tenantHelpers.js';
import Contract from '../../models/Contract.js';
import ContractDocument from '../../models/ContractDocument.js';
import ContractMilestone from '../../models/ContractMilestone.js';
import ContractVersion from '../../models/ContractVersion.js';
import ContractTemplate from '../../models/ContractTemplate.js';
import ContractSection from '../../models/ContractSection.js';
import ContractSendHistory from '../../models/ContractSendHistory.js';
import Invoice from '../../models/Invoice.js';
import Project from '../../models/Project.js';
import Client from '../../models/Client.js';
import Student from '../../models/Student.js';
import User from '../../models/User.js';
import AuditLog from '../../models/AuditLog.js';
import '../../models/associations.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';
import { derivedContractStatus, getContractTypeDisplay, validateContractDocumentMetadata, validateContractInput } from '../../services/contracts/contractValidationService.js';
import { removeContractDocumentFile, resolveContractDocumentPath, storeContractDocument, validateContractUpload } from '../../services/contracts/contractDocumentStorageService.js';
import { buildContractPdf } from '../../services/contracts/contractPdfService.js';
import { sendEmail } from '../../services/email/emailService.js';
import { assertContractActivation, assertContractTransition, contractEmailContent } from '../../services/contracts/contractWorkflowService.js';
import CompanyProfile from '../../models/CompanyProfile.js';
import EntitlementService from '../../services/saas/entitlementService.js';

const projectInclude = { model: Project, as: 'project', include: [{ model: Client, as: 'client', attributes: ['id', 'clientName', 'company', 'email'], required: false }, { model: Student, as: 'student', attributes: ['id', 'name', 'course', 'email'], required: false }] };
const clientInclude = { model: Client, as: 'client', attributes: ['id', 'clientName', 'company', 'email'], required: false };
const documentInclude = { model: ContractDocument, as: 'documents', include: [{ model: User, as: 'uploader', attributes: ['id', 'username', 'email'], required: false }] };
const milestoneInclude = { model: ContractMilestone, as: 'milestones', required: false };
const versionInclude = { model: ContractVersion, as: 'versions', required: false, separate: true, order: [['versionNumber', 'DESC']] };
const invoiceInclude = { model: Invoice, as: 'invoices', attributes: ['id', 'invoiceNumber', 'amount', 'paymentStatus', 'invoiceStatus', 'issueDate', 'dueDate', 'contractId', 'milestoneId'], required: false };
const sendHistoryInclude = { model: ContractSendHistory, as: 'sendHistory', include: [{ model: ContractDocument, as: 'document', attributes: ['id', 'originalFilename', 'versionNumber'], required: false }, { model: User, as: 'sender', attributes: ['id', 'username'], required: false }], required: false, separate: true, order: [['createdAt', 'DESC']] };
const templateSectionInclude = { model: ContractSection, as: 'sections', required: false, order: [['sortOrder', 'ASC']] };
const money = (value) => Math.round((Number(value || 0) + Number.EPSILON) * 100) / 100;
const toNumber = (value) => value === null || value === undefined ? null : Number(value);
const contractResponse = (record) => {
  const value = record.toJSON ? record.toJSON() : record;
  const milestones = [...(value.milestones || [])].sort((a, b) => Number(a.sortOrder || 0) - Number(b.sortOrder || 0) || Number(a.id || 0) - Number(b.id || 0));
  const invoices = value.invoices || [];
  const invoicedAmount = money(invoices.reduce((sum, invoice) => sum + Number(invoice.amount || 0), 0));
  const paidAmount = money(invoices.filter((invoice) => String(invoice.paymentStatus).toLowerCase() === 'paid').reduce((sum, invoice) => sum + Number(invoice.amount || 0), 0));
  return {
    ...value,
    contractValue: toNumber(value.contractValue),
    baseValue: toNumber(value.baseValue),
    taxAmount: toNumber(value.taxAmount),
    totalValue: toNumber(value.totalValue),
    milestones,
    financialSummary: { contractValue: toNumber(value.totalValue ?? value.contractValue) || 0, invoicedAmount, paidAmount, outstandingAmount: money(Math.max(0, invoicedAmount - paidAmount)) },
    contractTypeDisplay: getContractTypeDisplay(value),
    derivedStatus: derivedContractStatus(value),
    documentCount: value.documents?.length ?? value.documentCount ?? 0,
    generatedPdfStale: Boolean(value.documents?.filter((item) => item.documentType === 'Generated Contract').sort((a, b) => Number(b.versionNumber || 0) - Number(a.versionNumber || 0))[0]?.contractVersionNumber < Number(value.currentVersion || 1)),
  };
};
const getProject = async (projectId, tenantId) => { const project = await tenantFind(Project, projectId, tenantId); if (!project) throw Object.assign(new Error('Project not found.'), { statusCode: 404 }); return project; };
const getClient = async (clientId, tenantId) => { const client = await tenantFind(Client, clientId, tenantId); if (!client) throw Object.assign(new Error('Client not found.'), { statusCode: 404 }); return client; };
const getContract = async (id, tenantId) => { const contract = await tenantFind(Contract, id, tenantId, { include: [projectInclude, clientInclude, documentInclude, milestoneInclude, versionInclude, invoiceInclude, sendHistoryInclude] }); if (!contract) throw Object.assign(new Error('Contract not found.'), { statusCode: 404 }); return contract; };
const safeFilename = (header) => { try { return decodeURIComponent(String(header || '')); } catch { return String(header || ''); } };
export const nextContractNumber = async (tenantId, transaction) => {
  const prefix = `CON-${new Date().getFullYear()}-`;
  const rows = await Contract.findAll({
    attributes: ['contractNumber'],
    where: {
      tenantId,
      contractNumber: { [Op.like]: `${prefix}%` },
    },
    transaction,
    lock: transaction ? true : undefined,
  });
  const next = rows.reduce((max, row) => Math.max(max, Number(String(row.contractNumber || '').replace(prefix, '')) || 0), 0) + 1;
  return `${prefix}${String(next).padStart(4, '0')}`;
};
export const getNextContractNumberPreview = asyncHandler(async (req, res) => {
  res.status(200).json({ contractNumber: await nextContractNumber(req.user.tenantId) });
});
const createVersion = async (contract, changeSummary, userId, transaction) => {
  const versionNumber = Number(contract.currentVersion || 1);
  await ContractVersion.create({ contractId: contract.id, versionNumber, changeSummary, snapshot: contract.toJSON(), createdBy: userId || null }, { transaction });
};
const sanitizeMilestones = (items = []) => items.filter((item) => String(item.title || '').trim()).map((item, index) => ({
  title: String(item.title).trim().slice(0, 255),
  description: String(item.description || '').trim().slice(0, 5000) || null,
  dueDate: item.dueDate || null,
  amount: money(item.amount),
  status: ['Pending', 'Ready To Invoice', 'Invoiced', 'Paid', 'Waived'].includes(item.status) ? item.status : 'Pending',
  sortOrder: Number.isFinite(Number(item.sortOrder)) ? Number(item.sortOrder) : index,
}));

export const listProjectContracts = asyncHandler(async (req, res) => {
  await getProject(req.params.projectId, req.user.tenantId);
  const contracts = await Contract.findAll({ where: { projectId: req.params.projectId, tenantId: req.user.tenantId }, include: [documentInclude], order: [['createdAt', 'DESC']] });
  res.json({ contracts: contracts.map(contractResponse) });
});

export const createProjectContract = asyncHandler(async (req, res) => {
  const project = await getProject(req.params.projectId, req.user.tenantId);
  const input = validateContractInput({ ...req.body, contractNumber: null, status: 'Draft' });
  if (input.contractNumber && await Contract.findOne({ where: { contractNumber: input.contractNumber, tenantId: req.user.tenantId } })) throw Object.assign(new Error('A contract with this contract number already exists.'), { statusCode: 409 });
  const contract = await sequelize.transaction(async (transaction) => {
    const created = await Contract.create({ ...input, contractNumber: input.contractNumber || await nextContractNumber(req.user.tenantId, transaction), projectId: project.id, clientId: project.clientId || null, tenantId: req.user.tenantId, createdBy: req.user.id }, { transaction });
    await createVersion(created, 'Initial contract version.', req.user?.id, transaction);
    
    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('contracts');
    await EntitlementService.incrementUsage(req.user.tenantId, 'contracts', 1, periodStart, periodEnd, transaction);

    await recordAuditEvent({ action: 'CONTRACT_CREATED', entityType: 'Contract', entityId: created.id, description: 'Contract created under an existing project.', afterData: created, metadata: { projectId: project.id }, context: auditContextFromRequest(req), transaction });
    return created;
  });
  
  const responseContract = contractResponse(await getContract(contract.id, req.user.tenantId));
  if (req.entitlementWarning) responseContract.warning = req.entitlementWarning;

  res.status(201).json({ contract: responseContract });
});

export const listContracts = asyncHandler(async (req, res) => {
  // Ensure client exists if clientId is provided in params or query
  const clientId = req.params.clientId || req.query.clientId;
  if (clientId) {
    // getClient throws 404 if not found
    await getClient(clientId, req.user.tenantId);
  }

  const where = {};
  if (clientId) where.clientId = clientId;
  if (req.query.status) where.status = req.query.status;
  const contracts = await Contract.findAll({ where: { ...where, tenantId: req.user.tenantId }, include: [clientInclude, projectInclude, documentInclude, milestoneInclude, invoiceInclude], order: [['updatedAt', 'DESC']] });
  res.json({ contracts: contracts.map(contractResponse) });
});

export const createClientContract = asyncHandler(async (req, res) => {
  const clientId = req.body.clientId || req.params.clientId;
  if (!clientId) throw Object.assign(new Error('Client is required.'), { statusCode: 400 });
  const client = await getClient(clientId, req.user.tenantId);
  if (!req.body.projectId) throw Object.assign(new Error('Project is required.'), { statusCode: 400 });
  const project = await getProject(req.body.projectId, req.user.tenantId);
  if (project && Number(project.clientId) !== Number(client.id)) throw Object.assign(new Error('Selected project does not belong to the selected client.'), { statusCode: 400 });
  const input = validateContractInput({ ...req.body, contractNumber: null, status: 'Draft' });
  if (input.contractNumber && await Contract.findOne({ where: { contractNumber: input.contractNumber, tenantId: req.user.tenantId } })) throw Object.assign(new Error('A contract with this contract number already exists.'), { statusCode: 409 });
  const milestones = sanitizeMilestones(req.body.milestones || []);
  const contract = await sequelize.transaction(async (transaction) => {
    const created = await Contract.create({ ...input, contractNumber: input.contractNumber || await nextContractNumber(req.user.tenantId, transaction), clientId: client.id, projectId: project?.id || null, tenantId: req.user?.tenantId, createdBy: req.user?.id || null }, { transaction });
    if (milestones.length) await ContractMilestone.bulkCreate(milestones.map((item) => ({ ...item, contractId: created.id })), { transaction });
    await createVersion(created, 'Initial contract version.', req.user?.id, transaction);
    
    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('contracts');
    await EntitlementService.incrementUsage(req.user.tenantId, 'contracts', 1, periodStart, periodEnd, transaction);

    await recordAuditEvent({ action: 'CONTRACT_CREATED', entityType: 'Contract', entityId: created.id, description: 'Client-owned contract created.', afterData: created, metadata: { clientId: client.id }, context: auditContextFromRequest(req), transaction });
    return created;
  });
  
  const responseContract = contractResponse(await getContract(contract.id, req.user.tenantId));
  if (req.entitlementWarning) responseContract.warning = req.entitlementWarning;

  res.status(201).json({ contract: responseContract });
});

export const getContractById = asyncHandler(async (req, res) => {
  const contractRecord = await tenantFind(Contract, req.params.id, req.user.tenantId, { include: [projectInclude, clientInclude, documentInclude, milestoneInclude, versionInclude, invoiceInclude, sendHistoryInclude] });
  if (!contractRecord) {
    throw Object.assign(new Error('Contract not found.'), { statusCode: 404 });
  }
  const contract = contractResponse(contractRecord);
  contract.workflowHistory = await AuditLog.findAll({ where: { entityType: 'Contract', entityId: String(contract.id) }, attributes: ['id', 'action', 'description', 'createdAt', 'actorUsername'], order: [['createdAt', 'ASC']] });
  res.json({ contract });
});

export const deleteContract = asyncHandler(async (req, res) => {
  const deletionReason = String(req.body?.reason || '').trim();
  if (!deletionReason) {
    throw Object.assign(new Error('Deletion reason is required.'), { statusCode: 400 });
  }
  const contract = await tenantFind(Contract, req.params.id, req.user.tenantId);
  if (!contract) throw Object.assign(new Error('Contract not found.'), { statusCode: 404 });
  if (!['Draft', 'Under Review', 'Ready to Send', 'Cancelled'].includes(contract.status)) {
    throw Object.assign(new Error('Sent, signed, active, or terminated contracts cannot be deleted. Cancel or terminate the contract to preserve its audit history.'), { statusCode: 409 });
  }
  if (await ContractSendHistory.count({ where: { contractId: contract.id } })) {
    throw Object.assign(new Error('A contract with email send history cannot be deleted. Cancel it to preserve the communication record.'), { statusCode: 409 });
  }
  if (await Invoice.count({ where: { contractId: contract.id } })) {
    throw Object.assign(new Error('A contract linked to invoices cannot be deleted. Retain it for financial audit history.'), { statusCode: 409 });
  }
  const documents = await ContractDocument.findAll({ where: { contractId: contract.id } });
  if (documents.some((document) => document.documentType === 'Signed Contract')) {
    throw Object.assign(new Error('A contract with a signed document cannot be deleted. Cancel or terminate it instead.'), { statusCode: 409 });
  }
  const before = contract.toJSON();
  await sequelize.transaction(async (transaction) => {
    await ContractDocument.destroy({ where: { contractId: contract.id }, transaction });
    await contract.destroy({ transaction });
    await recordAuditEvent({ action: 'CONTRACT_DELETED', entityType: 'Contract', entityId: contract.id, description: 'Unsent contract deleted.', beforeData: before, metadata: { removedDocumentCount: documents.length, deletionReason }, context: auditContextFromRequest(req), transaction });
  });
  await Promise.allSettled(documents.map((document) => removeContractDocumentFile(resolveContractDocumentPath(document.storagePath))));
  res.json({ message: 'Contract deleted successfully.' });
});

export const updateContract = asyncHandler(async (req, res) => {
  const contract = await tenantFind(Contract, req.params.id, req.user.tenantId);
  if (!contract) throw Object.assign(new Error('Contract not found.'), { statusCode: 404 });
  if (!req.body.projectId) throw Object.assign(new Error('Project is required.'), { statusCode: 400 });
  const project = await getProject(req.body.projectId, req.user.tenantId);
  const input = validateContractInput({ ...req.body, status: contract.status }, contract);
  if (input.contractNumber && input.contractNumber !== contract.contractNumber && await Contract.findOne({ where: { contractNumber: input.contractNumber, tenantId: req.user.tenantId } })) throw Object.assign(new Error('A contract with this contract number already exists.'), { statusCode: 409 });
  const before = contract.toJSON();
  await sequelize.transaction(async (transaction) => {
    await contract.update({ ...input, projectId: project.id, clientId: project.clientId || null, currentVersion: Number(contract.currentVersion || 1) + 1 }, { transaction });
    if (Array.isArray(req.body.milestones)) {
      await ContractMilestone.destroy({ where: { contractId: contract.id }, transaction });
      const milestones = sanitizeMilestones(req.body.milestones);
      if (milestones.length) await ContractMilestone.bulkCreate(milestones.map((item) => ({ ...item, contractId: contract.id })), { transaction });
    }
    await createVersion(contract, req.body.changeSummary || 'Contract amended.', req.user?.id, transaction);
    await recordAuditEvent({ action: before.status === contract.status ? 'CONTRACT_UPDATED' : 'CONTRACT_STATUS_CHANGED', entityType: 'Contract', entityId: contract.id, description: before.status === contract.status ? 'Contract updated.' : `Contract status changed from ${before.status} to ${contract.status}.`, beforeData: before, afterData: contract, context: auditContextFromRequest(req), transaction });
  });
  res.json({ contract: contractResponse(await getContract(contract.id, req.user.tenantId)) });
});

export const transitionContract = asyncHandler(async (req, res) => {
  const contract = await tenantFind(Contract, req.params.id, req.user.tenantId);
  if (!contract) throw Object.assign(new Error('Contract not found.'), { statusCode: 404 });
  const nextStatus = String(req.body.status || '').trim();
  assertContractTransition(contract.status, nextStatus);
  if (nextStatus === 'Ready to Send') {
    const generated = await ContractDocument.findOne({ where: { contractId: contract.id, documentType: 'Generated Contract' }, order: [['versionNumber', 'DESC']] });
    if (!generated) throw Object.assign(new Error('Generate the contract PDF before marking it ready to send.'), { statusCode: 409 });
    if (Number(generated.contractVersionNumber || 0) !== Number(contract.currentVersion || 1)) throw Object.assign(new Error('Contract details changed after PDF generation. Generate a new version before marking it ready to send.'), { statusCode: 409 });
  }
  const before = contract.toJSON();
  const extras = {};
  await sequelize.transaction(async (transaction) => {
    await contract.update({ status: nextStatus, ...extras }, { transaction });
    await recordAuditEvent({ action: 'CONTRACT_STATUS_CHANGED', entityType: 'Contract', entityId: contract.id, description: `Contract status changed from ${before.status} to ${nextStatus}.`, beforeData: before, afterData: contract, context: auditContextFromRequest(req), transaction });
  });
  res.json({ contract: contractResponse(await getContract(contract.id, req.user.tenantId)) });
});

const latestGeneratedPdf = (contractId) => ContractDocument.findOne({ where: { contractId, documentType: 'Generated Contract' }, order: [['versionNumber', 'DESC'], ['createdAt', 'DESC']] });
const safeMailValue = (value) => String(value || '').replace(/[\r\n]+/g, ' ').trim();

export const generateContractPdf = asyncHandler(async (req, res) => {
  const contract = await getContract(req.params.id, req.user.tenantId);
  if (!['Draft', 'Under Review', 'Ready to Send'].includes(contract.status)) throw Object.assign(new Error('A contract PDF can only be generated during drafting and review.'), { statusCode: 409 });
  const versionNumber = Number((await ContractDocument.max('versionNumber', { where: { contractId: contract.id, documentType: 'Generated Contract' } })) || 0) + 1;
  const buffer = await buildContractPdf(contract);
  const stored = await storeContractDocument(buffer, '.pdf');
  let document;
  try {
    const base = safeMailValue(contract.contractNumber).replace(/[^a-zA-Z0-9_-]+/g, '-') || `Contract-${contract.id}`;
    document = await ContractDocument.create({ contractId: contract.id, uploadedBy: req.user?.id || null, documentType: 'Generated Contract', originalFilename: `${base}-v${versionNumber}.pdf`, storedFilename: stored.storedFilename, mimeType: 'application/pdf', fileSize: buffer.length, sha256Hash: crypto.createHash('sha256').update(buffer).digest('hex'), storagePath: stored.storagePath, description: `Generated from saved contract version ${contract.currentVersion}.`, versionNumber, contractVersionNumber: contract.currentVersion });
    await recordAuditEvent({ action: 'CONTRACT_PDF_GENERATED', entityType: 'Contract', entityId: contract.id, description: `Contract PDF version ${versionNumber} generated.`, metadata: { contractDocumentId: document.id, versionNumber, contractVersionNumber: contract.currentVersion }, context: auditContextFromRequest(req) });
  } catch (error) { await removeContractDocumentFile(stored.absolutePath); throw error; }
  res.status(201).json({ document });
});

export const sendContractToClient = asyncHandler(async (req, res) => {
  const contract = await getContract(req.params.id, req.user.tenantId);
  if (contract.status !== 'Ready to Send') throw Object.assign(new Error('Contract must be Ready to Send before emailing it.'), { statusCode: 409 });
  const project = contract.project; const client = project?.client;
  const companyProfile = await CompanyProfile.findOne({ where: { tenantId: req.user.tenantId } });
  const email = contractEmailContent(contract, companyProfile);
  const document = await ContractDocument.findOne({ where: { id: req.body.contractDocumentId, contractId: contract.id, documentType: 'Generated Contract' } });
  if (!document) throw Object.assign(new Error('Select a generated PDF belonging to this contract.'), { statusCode: 400 });
  const latest = await latestGeneratedPdf(contract.id);
  if (Number(document.id) !== Number(latest?.id) || Number(document.contractVersionNumber || 0) !== Number(contract.currentVersion || 1)) throw Object.assign(new Error('The selected PDF is outdated. Generate and select the latest contract PDF.'), { statusCode: 409 });
  const absolutePath = resolveContractDocumentPath(document.storagePath);
  const content = await fs.readFile(absolutePath).catch(() => { throw Object.assign(new Error('The generated contract PDF is unavailable. Generate a new version.'), { statusCode: 404 }); });
  if (await ContractSendHistory.findOne({ where: { contractId: contract.id, status: 'Pending' } })) throw Object.assign(new Error('A send attempt is already in progress for this contract.'), { statusCode: 409 });
  const pending = await ContractSendHistory.create({ contractId: contract.id, contractDocumentId: document.id, recipientEmail: client.email, sentBy: req.user?.id || null, status: 'Pending' });
  try {
    const result = await sendEmail({ ...email, attachments: [{ filename: document.originalFilename, content, contentType: 'application/pdf' }], companyProfile });
    await sequelize.transaction(async (transaction) => {
      await pending.update({ status: 'Sent', sentAt: new Date(), messageId: safeMailValue(result?.messageId).slice(0, 255) || null }, { transaction });
      await contract.update({ status: 'Pending Signature' }, { transaction });
      await recordAuditEvent({ action: 'CONTRACT_SENT_TO_CLIENT', entityType: 'Contract', entityId: contract.id, description: `Contract sent to ${client.email}.`, metadata: { contractDocumentId: document.id, sendHistoryId: pending.id, recipientEmail: client.email }, context: auditContextFromRequest(req), transaction });
    });
  } catch (error) {
    await pending.update({ status: 'Failed', errorMessage: 'Email delivery failed. Retry when SMTP is available.' });
    throw Object.assign(new Error('Contract email could not be sent. The PDF was preserved and you can retry.'), { statusCode: 502 });
  }
  res.json({ contract: contractResponse(await getContract(contract.id, req.user.tenantId)), sendHistory: pending });
});

export const activateContract = asyncHandler(async (req, res) => {
  const contract = await tenantFind(Contract, req.params.id, req.user.tenantId);
  if (!contract) throw Object.assign(new Error('Contract not found.'), { statusCode: 404 });
  const signed = await ContractDocument.findOne({ where: { contractId: contract.id, documentType: 'Signed Contract' }, order: [['createdAt', 'DESC']] });
  assertContractActivation({ status: contract.status, hasSignedDocument: Boolean(signed) });
  await sequelize.transaction(async (transaction) => {
    await contract.update({ status: 'Active', acceptedAt: new Date(), acceptanceMethod: 'Signed Contract Uploaded' }, { transaction });
    await recordAuditEvent({ action: 'CONTRACT_ACTIVATED', entityType: 'Contract', entityId: contract.id, description: 'Contract activated after signed document verification.', metadata: { contractDocumentId: signed.id }, context: auditContextFromRequest(req), transaction });
  });
  res.json({ contract: contractResponse(await getContract(contract.id, req.user.tenantId)) });
});

export const listContractTemplates = asyncHandler(async (req, res) => {
  const templates = await ContractTemplate.findAll({ where: { tenantId: req.user.tenantId }, include: [templateSectionInclude], order: [['name', 'ASC']] });
  res.json({ templates });
});

export const createContractTemplate = asyncHandler(async (req, res) => {
  const name = String(req.body.name || '').trim();
  const contractType = String(req.body.contractType || '').trim();
  if (!name || !contractType) throw Object.assign(new Error('Template name and contract type are required.'), { statusCode: 400 });
  const template = await sequelize.transaction(async (transaction) => {
    const created = await ContractTemplate.create({ tenantId: req.user.tenantId, name, contractType, defaultCurrency: String(req.body.defaultCurrency || 'INR').toUpperCase(), description: req.body.description || null, terms: req.body.terms || null, isActive: req.body.isActive !== false }, { transaction });
    const sections = (req.body.sections || []).filter((section) => section.title && section.body).map((section, index) => ({ templateId: created.id, title: String(section.title).trim(), body: String(section.body).trim(), isLegalProtection: Boolean(section.isLegalProtection), sortOrder: Number(section.sortOrder ?? index) }));
    if (sections.length) await ContractSection.bulkCreate(sections, { transaction });
    return created;
  });
  res.status(201).json({ template: await ContractTemplate.findByPk(template.id, { include: [templateSectionInclude] }) });
});

export const listContractDocuments = asyncHandler(async (req, res) => {
  await getContract(req.params.id, req.user.tenantId);
  const documents = await ContractDocument.findAll({ where: { contractId: req.params.id }, include: [{ model: User, as: 'uploader', attributes: ['id', 'username', 'email'], required: false }], order: [['createdAt', 'DESC']] });
  res.json({ documents });
});

export const uploadContractDocument = asyncHandler(async (req, res) => {
  const contract = await tenantFind(Contract, req.params.id, req.user.tenantId);
  if (!contract) throw Object.assign(new Error('Contract not found.'), { statusCode: 404 });
  const metadata = validateContractDocumentMetadata(req.query);
  if (metadata.documentType === 'Generated Contract') throw Object.assign(new Error('Generated Contract documents can only be created by the PDF generation workflow.'), { statusCode: 400 });
  const validated = validateContractUpload({ buffer: req.body, originalFilename: safeFilename(req.get('x-file-name')), declaredMimeType: req.get('content-type')?.split(';')[0] });
  let stored;
  try {
    stored = await storeContractDocument(req.body, validated.extension);
    const document = await ContractDocument.create({ contractId: contract.id, uploadedBy: req.user.id, ...metadata, originalFilename: validated.safeOriginalFilename, storedFilename: stored.storedFilename, mimeType: validated.mimeType, fileSize: req.body.length, sha256Hash: validated.sha256Hash, storagePath: stored.storagePath });
    await recordAuditEvent({ action: 'CONTRACT_DOCUMENT_UPLOADED', entityType: 'ContractDocument', entityId: document.id, description: 'Contract document uploaded to protected storage.', metadata: { contractId: contract.id, mimeType: document.mimeType, fileSize: document.fileSize }, context: auditContextFromRequest(req) });
    res.status(201).json({ document });
  } catch (error) {
    if (stored?.absolutePath) await removeContractDocumentFile(stored.absolutePath);
    throw error;
  }
});

export const getContractDocumentFile = asyncHandler(async (req, res) => {
  const document = await ContractDocument.findByPk(req.params.id, { include: [{ model: Contract, as: 'contract' }] });
  if (!document?.contract || document.contract.tenantId !== req.user.tenantId) throw Object.assign(new Error('Contract document not found.'), { statusCode: 404 });
  const absolutePath = resolveContractDocumentPath(document.storagePath);
  try { await fs.access(absolutePath); } catch { throw Object.assign(new Error('Stored contract document is unavailable.'), { statusCode: 404 }); }
  const extension = document.mimeType === 'application/pdf' ? '.pdf' : document.mimeType === 'image/png' ? '.png' : '.jpg';
  res.set({ 'Content-Type': document.mimeType, 'Content-Disposition': `inline; filename="contract-document-${document.id}${extension}"`, 'Cache-Control': 'private, no-store' });
  res.sendFile(absolutePath);
});
