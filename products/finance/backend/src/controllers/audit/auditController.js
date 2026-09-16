import { Op } from 'sequelize';
import AuditLog from '../../models/AuditLog.js';
import asyncHandler from '../../middleware/asyncHandler.js';

export const listAuditLogs = asyncHandler(async (req, res) => {
  const where = { tenantId: req.user.tenantId };
  if (req.query.action) where.action = req.query.action;
  if (req.query.entityType) where.entityType = req.query.entityType;
  if (req.query.actorUserId) where.actorUserId = req.query.actorUserId;
  if (req.query.from || req.query.to) where.createdAt = { ...(req.query.from ? { [Op.gte]: new Date(req.query.from) } : {}), ...(req.query.to ? { [Op.lte]: new Date(req.query.to) } : {}) };
  const limit = Math.min(Math.max(Number(req.query.limit) || 50, 1), 100);
  return res.status(200).json(await AuditLog.findAll({ where, order: [['createdAt', 'DESC']], limit }));
});

export const getAuditLog = asyncHandler(async (req, res) => {
  const audit = await AuditLog.findOne({ where: { id: req.params.id, tenantId: req.user.tenantId } });
  if (!audit) return res.status(404).json({ message: 'Audit event not found.' });
  return res.status(200).json(audit);
});
