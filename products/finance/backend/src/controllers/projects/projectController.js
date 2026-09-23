// controllers/projects/projectController.js
// PURPOSE: Full CRUD operations for client Project records with link validation and audit tracking.

import Project from '../../models/Project.js';
import Client from '../../models/Client.js';
import Student from '../../models/Student.js';
import Contract from '../../models/Contract.js';
import Invoice from '../../models/Invoice.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import { tenantFind, tenantFindAll, ensureTenantOwnership } from '../../utils/tenantHelpers.js';
import sequelize from '../../config/db.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';
import EntitlementService from '../../services/saas/entitlementService.js';

const VALID_STATUSES = Object.freeze(['Not Started', 'In Progress', 'Completed', 'Delayed']);

// @desc  Create a new project
// @route POST /api/projects
export const createProject = asyncHandler(async (req, res) => {
  const { projectName, clientId, studentId, startDate, endDate, status, budget } = req.body;

  if (!projectName || !projectName.trim()) {
    res.status(400);
    throw new Error('Project name is required.');
  }

  if (!startDate) {
    res.status(400);
    throw new Error('Start date is required.');
  }

  const hasClient = clientId !== undefined && clientId !== null && clientId !== '';
  const hasStudent = studentId !== undefined && studentId !== null && studentId !== '';

  if (hasStudent) {
    res.status(400);
    throw new Error('Projects can only be linked to clients.');
  }

  if (!hasClient) {
    res.status(400);
    throw new Error('A project must be linked to a client.');
  }

  const client = await tenantFind(Client, clientId, req.user.tenantId);
  if (!client) {
    res.status(404);
    throw new Error('Selected client not found.');
  }

  if (status && !VALID_STATUSES.includes(status)) {
    res.status(400);
    throw new Error(`Status must be one of: ${VALID_STATUSES.join(', ')}.`);
  }

  if (budget !== undefined && budget !== '' && budget !== null && Number(budget) < 0) {
    res.status(400);
    throw new Error('Budget amount cannot be negative.');
  }

  if (startDate && endDate && new Date(endDate) < new Date(startDate)) {
    res.status(400);
    throw new Error('End date must be on or after start date.');
  }

  const payload = {
    projectName: projectName.trim(),
    clientId: Number(clientId),
    studentId: null,
    startDate,
    endDate: endDate || null,
    status: status || 'Not Started',
    budget: budget !== undefined && budget !== '' && budget !== null ? Number(budget) : null,
  };

  const project = await sequelize.transaction(async (transaction) => {
    const createdProject = await Project.create({ ...payload, tenantId: req.user.tenantId, createdBy: req.user.id }, { transaction });
    
    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('projects');
    await EntitlementService.incrementUsage(req.user.tenantId, 'projects', 1, periodStart, periodEnd, transaction);

    await recordAuditEvent({
      action: 'PROJECT_CREATED',
      entityType: 'Project',
      entityId: createdProject.id,
      description: 'Project record created.',
      afterData: createdProject,
      context: auditContextFromRequest(req),
      transaction
    });
    return createdProject;
  });

  const fullProject = await tenantFind(Project, project.id, req.user.tenantId);
  if (!fullProject) {
    res.status(404);
    throw new Error('Project not found after creation.');
  }
  await fullProject.reload({ include: [
    { model: Client, as: 'client', attributes: ['id', 'clientName', 'company', 'email'] },
    { model: Student, as: 'student', attributes: ['id', 'name', 'course', 'email'] },
  ] });

  const responseProject = fullProject.toJSON ? fullProject.toJSON() : fullProject;
  if (req.entitlementWarning) responseProject.warning = req.entitlementWarning;

  res.status(201).json(responseProject);
});

// @desc  Get all projects
// @route GET /api/projects
export const getProjects = asyncHandler(async (req, res) => {
  const projects = await tenantFindAll(Project, req.user.tenantId, {
    include: [
      { model: Client, as: 'client', attributes: ['id', 'clientName', 'company', 'email'] },
      { model: Student, as: 'student', attributes: ['id', 'name', 'course', 'email'] },
    ],
    order: [['createdAt', 'DESC']],
  });
  const deletionChecks = await Promise.all(projects.map(async (project) => ({
    contractCount: await Contract.count({ where: { projectId: project.id } }),
    invoiceCount: await Contract.findAll({ attributes: ['id'], where: { projectId: project.id } })
      .then((contracts) => contracts.length ? Invoice.count({ where: { contractId: contracts.map((contract) => contract.id) } }) : 0),
  })));
  res.status(200).json(projects.map((project, index) => ({ ...project.toJSON(), deletionCheck: deletionChecks[index] })));
});

// @desc  Get single project by ID
// @route GET /api/projects/:id
export const getProjectById = asyncHandler(async (req, res) => {
  const project = await tenantFind(Project, req.params.id, req.user.tenantId, {
    include: [
      { model: Client, as: 'client', attributes: ['id', 'clientName', 'company', 'email'] },
      { model: Student, as: 'student', attributes: ['id', 'name', 'course', 'email'] },
    ]
  });
  if (!project) {
    res.status(404);
    throw new Error('Project not found.');
  }
  res.status(200).json(project);
});

// @desc  Update a project
// @route PUT /api/projects/:id
export const updateProject = asyncHandler(async (req, res) => {
  const project = await tenantFind(Project, req.params.id, req.user.tenantId);
  if (!project) {
    res.status(404);
    throw new Error('Project not found.');
  }

  const { projectName, clientId, studentId, startDate, endDate, status, budget } = req.body;

  if (projectName !== undefined && !projectName.trim()) {
    res.status(400);
    throw new Error('Project name cannot be empty.');
  }

  if (studentId) {
    res.status(400);
    throw new Error('Projects can only be linked to clients.');
  }

  const finalClientId = clientId !== undefined ? (clientId || null) : project.clientId;
  if (!finalClientId) {
    res.status(400);
    throw new Error('A project must be linked to a client.');
  }

  const client = await tenantFind(Client, finalClientId, req.user.tenantId);
  if (!client) {
    res.status(404);
    throw new Error('Selected client not found.');
  }
  if (!client) {
    res.status(404);
    throw new Error('Selected client not found.');
  }

  if (status && !VALID_STATUSES.includes(status)) {
    res.status(400);
    throw new Error(`Status must be one of: ${VALID_STATUSES.join(', ')}.`);
  }

  if (budget !== undefined && budget !== '' && budget !== null && Number(budget) < 0) {
    res.status(400);
    throw new Error('Budget amount cannot be negative.');
  }

  const finalStartDate = startDate || project.startDate;
  const finalEndDate = endDate !== undefined ? (endDate || null) : project.endDate;
  if (finalStartDate && finalEndDate && new Date(finalEndDate) < new Date(finalStartDate)) {
    res.status(400);
    throw new Error('End date must be on or after start date.');
  }

  const before = project.toJSON();
  const updatePayload = {
    projectName: projectName !== undefined ? projectName.trim() : project.projectName,
    clientId: Number(finalClientId),
    studentId: null,
    startDate: finalStartDate,
    endDate: finalEndDate,
    status: status || project.status,
    budget: budget !== undefined ? (budget !== '' && budget !== null ? Number(budget) : null) : project.budget,
  };

  await sequelize.transaction(async (transaction) => {
    await project.update(updatePayload, { transaction });
    await recordAuditEvent({
      action: 'PROJECT_UPDATED',
      entityType: 'Project',
      entityId: project.id,
      description: 'Project record updated.',
      beforeData: before,
      afterData: project,
      context: auditContextFromRequest(req),
      transaction
    });
  });

  const updatedProject = await tenantFind(Project, project.id, req.user.tenantId);
  if (!updatedProject) {
    res.status(404);
    throw new Error('Project not found after update.');
  }
  await updatedProject.reload({ include: [
    { model: Client, as: 'client', attributes: ['id', 'clientName', 'company', 'email'] },
    { model: Student, as: 'student', attributes: ['id', 'name', 'course', 'email'] },
  ] });

  res.status(200).json(updatedProject);
});

// @desc  Delete a project
// @route DELETE /api/projects/:id
export const deleteProject = asyncHandler(async (req, res) => {
  const deletionReason = String(req.body?.reason || '').trim();
  if (!deletionReason) {
    res.status(400);
    throw new Error('Deletion reason is required.');
  }
  const project = await tenantFind(Project, req.params.id, req.user.tenantId);
  if (!project) {
    res.status(404);
    throw new Error('Project not found.');
  }
  const projectContracts = await Contract.findAll({ attributes: ['id'], where: { projectId: project.id, tenantId: req.user.tenantId } });
  const contractCount = projectContracts.length;
  const invoiceCount = projectContracts.length ? await Invoice.count({ where: { contractId: projectContracts.map((contract) => contract.id), tenantId: req.user.tenantId } }) : 0;
  if (contractCount || invoiceCount) {
    res.status(409);
    throw new Error('Projects with contract or invoice history cannot be deleted. Retain the record for financial audit history.');
  }

  await sequelize.transaction(async (transaction) => {
    await project.destroy({ transaction });
    await recordAuditEvent({
      action: 'PROJECT_DELETED',
      entityType: 'Project',
      entityId: project.id,
      description: 'Project record deleted.',
      beforeData: project,
      metadata: { deletionReason },
      context: auditContextFromRequest(req),
      transaction
    });
  });

  res.status(200).json({ message: 'Project deleted successfully' });
});
