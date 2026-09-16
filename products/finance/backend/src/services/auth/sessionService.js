import { createHash } from 'node:crypto';
import Session from '../../models/Session.js';
import { Op } from 'sequelize';

export const hashToken = (token) => createHash('sha256').update(token).digest('hex');
export const sessionExpiry = () => new Date(Date.now() + 7 * 24 * 60 * 60 * 1000);
export const createSession = (userId, context = {}, transaction = null) => Session.create({ userId, expiresAt: sessionExpiry(), lastSeenAt: new Date(), ipAddress: context.ipAddress || null, userAgent: context.userAgent || null }, { transaction });
export const revokeUserSessions = (userId, { exceptSessionId = null, transaction = null } = {}) => Session.update({ revokedAt: new Date() }, { where: { userId, revokedAt: null, ...(exceptSessionId ? { id: { [Op.ne]: exceptSessionId } } : {}) }, transaction });
