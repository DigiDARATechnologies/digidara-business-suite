// controllers/clientController.js
// PURPOSE: Full CRUD for Client records with validation and centralized error handling.

import Client from '../../models/Client.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import { getClientPaymentSummary, getClientPaymentSummaries } from '../../services/payments/paymentService.js';
import Invoice from '../../models/Invoice.js';
import Payment from '../../models/Payment.js';
import Project from '../../models/Project.js';
import Contract from '../../models/Contract.js';
import sequelize from '../../config/db.js';
import { tenantFind, tenantFindAll, tenantCreate, tenantUpdate, tenantDestroy } from '../../utils/tenantHelpers.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';
import EntitlementService from '../../services/saas/entitlementService.js';

const isValidEmail = (email) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);

// @desc  Create a new client
// @route POST /api/clients
export const createClient = asyncHandler(async (req, res) => {
  const { clientName, email, amount, phone, address } = req.body;

  if (!clientName || !email) {
    res.status(400);
    throw new Error('Client name and email are required fields.');
  }
  if (!isValidEmail(email)) {
    res.status(400);
    throw new Error('Please provide a valid email address.');
  }
  if (clientName.length > 255) {
    res.status(400);
    throw new Error('Client name cannot exceed 255 characters.');
  }
  if (/<[^>]*>/.test(clientName)) {
    res.status(400);
    throw new Error('HTML markup is not allowed in client names.');
  }
  if (email.length > 255) {
    res.status(400);
    throw new Error('Email cannot exceed 255 characters.');
  }
  if (phone && phone.length > 50) {
    res.status(400);
    throw new Error('Phone cannot exceed 50 characters.');
  }
  if (amount !== undefined && amount !== null && amount !== '') {
    const numAmount = Number(amount);
    if (!Number.isFinite(numAmount) || numAmount < 0 || numAmount > 99999999.99) {
      res.status(400);
      throw new Error('Amount must be a positive number up to 99,999,999.99.');
    }
  }

  const existing = await Client.findOne({ where: { email, tenantId: req.user.tenantId } });
  if (existing) {
    res.status(409);
    throw new Error('A client with this email already exists.');
  }

  const client = await sequelize.transaction(async (transaction) => {
    const createdClient = await tenantCreate(Client, req.body, req.user.tenantId, { transaction });
    
    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('clients');
    await EntitlementService.incrementUsage(req.user.tenantId, 'clients', 1, periodStart, periodEnd, transaction);

    await recordAuditEvent({ action: 'CLIENT_CREATED', entityType: 'Client', entityId: createdClient.id, description: 'Client created.', afterData: createdClient, context: auditContextFromRequest(req), transaction });
    return createdClient;
  });

  const responseClient = client.toJSON ? client.toJSON() : client;
  if (req.entitlementWarning) responseClient.warning = req.entitlementWarning;

  res.status(201).json(responseClient);
});

// @desc  Get all clients
// @route GET /api/clients
export const getClients = asyncHandler(async (req, res) => {
  const clients = await tenantFindAll(Client, req.user.tenantId);
  const summaries = await getClientPaymentSummaries(clients, req.user.tenantId);
  const deletionChecks = await Promise.all(clients.map(async (client) => ({
    invoiceCount: await Invoice.count({ where: { clientId: client.id, tenantId: req.user.tenantId } }),
    paymentCount: await Payment.count({ where: { clientId: client.id, tenantId: req.user.tenantId } }),
    projectCount: await Project.count({ where: { clientId: client.id, tenantId: req.user.tenantId } }),
    contractCount: await Contract.count({ where: { clientId: client.id, tenantId: req.user.tenantId } }),
  })));
  res.status(200).json(clients.map((client, index) => ({ ...client.toJSON(), finance: summaries[index], deletionCheck: deletionChecks[index] })));
});

// @desc  Get single client by ID
// @route GET /api/clients/:id
export const getClientById = asyncHandler(async (req, res) => {
  const client = await tenantFind(Client, req.params.id, req.user.tenantId);
  if (!client) {
    res.status(404);
    throw new Error('Client not found.');
  }
  res.status(200).json({ ...client.toJSON(), finance: await getClientPaymentSummary(client.id, req.user.tenantId) });
});

// @desc  Update a client
// @route PUT /api/clients/:id
export const updateClient = asyncHandler(async (req, res) => {
  const { email, amount, phone, address } = req.body;

  const client = await tenantFind(Client, req.params.id, req.user.tenantId);
  if (!client) {
    res.status(404);
    throw new Error('Client not found.');
  }

  if (email && !isValidEmail(email)) {
    res.status(400);
    throw new Error('Please provide a valid email address.');
  }
  if (req.body.clientName && req.body.clientName.length > 255) {
    res.status(400);
    throw new Error('Client name cannot exceed 255 characters.');
  }
  if (req.body.clientName && /<[^>]*>/.test(req.body.clientName)) {
    res.status(400);
    throw new Error('HTML markup is not allowed in client names.');
  }
  if (email && email.length > 255) {
    res.status(400);
    throw new Error('Email cannot exceed 255 characters.');
  }
  if (phone && phone.length > 50) {
    res.status(400);
    throw new Error('Phone cannot exceed 50 characters.');
  }
  if (amount !== undefined && amount !== null && amount !== '') {
    const numAmount = Number(amount);
    if (!Number.isFinite(numAmount) || numAmount < 0 || numAmount > 99999999.99) {
      res.status(400);
      throw new Error('Amount must be a positive number up to 99,999,999.99.');
    }
  }

  if (email && email !== client.email) {
    const existing = await Client.findOne({ where: { email, tenantId: req.user.tenantId } });
    if (existing) {
      res.status(409);
      throw new Error('A client with this email already exists.');
    }
  }

  const editableFields = {
    clientName: req.body.clientName !== undefined ? req.body.clientName : client.clientName,
    company: req.body.company !== undefined ? req.body.company : client.company,
    email: req.body.email !== undefined ? req.body.email : client.email,
    amount: req.body.amount !== undefined ? req.body.amount : client.amount,
    status: req.body.status !== undefined ? req.body.status : client.status,
    phone: req.body.phone !== undefined ? req.body.phone : client.phone,
    address: req.body.address !== undefined ? req.body.address : client.address,
  };

  const before = client.toJSON();
  
  // SECURITY: Prevent mass assignment of tenantId
  delete editableFields.tenantId;

  await sequelize.transaction(async (transaction) => {
    await tenantUpdate(client, editableFields);
    await recordAuditEvent({ action: 'CLIENT_UPDATED', entityType: 'Client', entityId: client.id, description: 'Client updated.', beforeData: before, afterData: client, context: auditContextFromRequest(req), transaction });
  });
  res.status(200).json({ message: 'Client updated successfully', client });
});

// @desc  Delete a client
// @route DELETE /api/clients/:id
export const deleteClient = asyncHandler(async (req, res) => {
  const deletionReason = String(req.body?.reason || '').trim();
  if (!deletionReason) {
    res.status(400);
    throw new Error('Deletion reason is required.');
  }
  const client = await tenantFind(Client, req.params.id, req.user.tenantId);
  if (!client) {
    res.status(404);
    throw new Error('Client not found.');
  }
  const [invoiceCount, paymentCount, projectCount, contractCount] = await Promise.all([
    Invoice.count({ where: { clientId: client.id, tenantId: req.user.tenantId } }),
    Payment.count({ where: { clientId: client.id, tenantId: req.user.tenantId } }),
    Project.count({ where: { clientId: client.id, tenantId: req.user.tenantId } }),
    Contract.count({ where: { clientId: client.id, tenantId: req.user.tenantId } }),
  ]);
  if (invoiceCount || paymentCount || projectCount || contractCount) {
    res.status(409);
    throw new Error('Clients with invoice, payment, project, or contract history cannot be deleted. Retain the record for financial audit history.');
  }
  await sequelize.transaction(async (transaction) => {
    await tenantDestroy(client);
    await recordAuditEvent({ action: 'CLIENT_DELETED', entityType: 'Client', entityId: client.id, description: 'Client without finance history deleted.', beforeData: client, metadata: { deletionReason }, context: auditContextFromRequest(req), transaction });
  });
  res.status(200).json({ message: 'Client deleted successfully' });
});
