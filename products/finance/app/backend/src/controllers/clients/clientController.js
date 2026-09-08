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
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';

const isValidEmail = (email) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);

// @desc  Create a new client
// @route POST /api/clients
export const createClient = asyncHandler(async (req, res) => {
  const { clientName, email, amount } = req.body;

  if (!clientName || !email) {
    res.status(400);
    throw new Error('Client name and email are required fields.');
  }
  if (!isValidEmail(email)) {
    res.status(400);
    throw new Error('Please provide a valid email address.');
  }
  if (amount !== undefined && amount !== '' && Number(amount) < 0) {
    res.status(400);
    throw new Error('Amount must be a positive number.');
  }

  const existing = await Client.findOne({ where: { email } });
  if (existing) {
    res.status(409);
    throw new Error('A client with this email already exists.');
  }

  const client = await Client.create(req.body);
  await recordAuditEvent({ action: 'CLIENT_CREATED', entityType: 'Client', entityId: client.id, description: 'Client created.', afterData: client, context: auditContextFromRequest(req) });
  res.status(201).json(client);
});

// @desc  Get all clients
// @route GET /api/clients
export const getClients = asyncHandler(async (req, res) => {
  const clients = await Client.findAll();
  const summaries = await getClientPaymentSummaries(clients);
  const deletionChecks = await Promise.all(clients.map(async (client) => ({
    invoiceCount: await Invoice.count({ where: { clientId: client.id } }),
    paymentCount: await Payment.count({ where: { clientId: client.id } }),
    projectCount: await Project.count({ where: { clientId: client.id } }),
    contractCount: await Contract.count({ where: { clientId: client.id } }),
  })));
  res.status(200).json(clients.map((client, index) => ({ ...client.toJSON(), finance: summaries[index], deletionCheck: deletionChecks[index] })));
});

// @desc  Get single client by ID
// @route GET /api/clients/:id
export const getClientById = asyncHandler(async (req, res) => {
  const client = await Client.findByPk(req.params.id);
  if (!client) {
    res.status(404);
    throw new Error('Client not found.');
  }
  res.status(200).json({ ...client.toJSON(), finance: await getClientPaymentSummary(client.id) });
});

// @desc  Update a client
// @route PUT /api/clients/:id
export const updateClient = asyncHandler(async (req, res) => {
  const { email, amount } = req.body;

  const client = await Client.findByPk(req.params.id);
  if (!client) {
    res.status(404);
    throw new Error('Client not found.');
  }

  if (email && !isValidEmail(email)) {
    res.status(400);
    throw new Error('Please provide a valid email address.');
  }
  if (amount !== undefined && amount !== '' && Number(amount) < 0) {
    res.status(400);
    throw new Error('Amount must be a positive number.');
  }

  if (email && email !== client.email) {
    const existing = await Client.findOne({ where: { email } });
    if (existing) {
      res.status(409);
      throw new Error('A client with this email already exists.');
    }
  }

  const before = client.toJSON();
  await sequelize.transaction(async (transaction) => {
    await client.update(req.body, { transaction });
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
  const client = await Client.findByPk(req.params.id);
  if (!client) {
    res.status(404);
    throw new Error('Client not found.');
  }
  const [invoiceCount, paymentCount, projectCount, contractCount] = await Promise.all([
    Invoice.count({ where: { clientId: client.id } }),
    Payment.count({ where: { clientId: client.id } }),
    Project.count({ where: { clientId: client.id } }),
    Contract.count({ where: { clientId: client.id } }),
  ]);
  if (invoiceCount || paymentCount || projectCount || contractCount) {
    res.status(409);
    throw new Error('Clients with invoice, payment, project, or contract history cannot be deleted. Retain the record for financial audit history.');
  }
  await sequelize.transaction(async (transaction) => {
    await client.destroy({ transaction });
    await recordAuditEvent({ action: 'CLIENT_DELETED', entityType: 'Client', entityId: client.id, description: 'Client without finance history deleted.', beforeData: client, metadata: { deletionReason }, context: auditContextFromRequest(req), transaction });
  });
  res.status(200).json({ message: 'Client deleted successfully' });
});
