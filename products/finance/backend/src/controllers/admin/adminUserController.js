import sequelize from '../../config/db.js';
import User, { SUPPORTED_USER_ROLES, USER_ROLES, USER_STATUSES } from '../../models/User.js';
import Session from '../../models/Session.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';
import { revokeUserSessions } from '../../services/auth/sessionService.js';
import { tenantFind, tenantFindAll } from '../../utils/tenantHelpers.js';

const error = (message, statusCode = 400) => Object.assign(new Error(message), { statusCode });
const safeUser = (user) => { const row = user.toJSON ? user.toJSON() : user; const { password, ...safe } = row; return safe; };

const protectLastAdmin = async (target, nextRole, nextStatus, tenantId, transaction) => {
  const losingAdmin = target.role === USER_ROLES.ADMIN && (nextRole !== USER_ROLES.ADMIN || nextStatus === USER_STATUSES.DISABLED);
  if (!losingAdmin) return;
  const activeAdmins = await User.count({ where: { tenantId, role: USER_ROLES.ADMIN, status: USER_STATUSES.ACTIVE }, transaction });
  if (activeAdmins <= 1) throw error('The last active Admin cannot be disabled or downgraded.', 409);
};

export const listUsers = asyncHandler(async (req, res) => {
  const users = await tenantFindAll(User, req.user.tenantId, {
    attributes: { exclude: ['password'] },
    order: [['createdAt', 'DESC']],
  });
  return res.status(200).json(users);
});

export const getUserById = asyncHandler(async (req, res) => {
  const user = await tenantFind(User, req.params.id, req.user.tenantId, {
    attributes: { exclude: ['password'] },
  });
  if (!user) throw error('User not found in your organization.', 404);
  return res.status(200).json(safeUser(user));
});

const updateLifecycle = (field) => asyncHandler(async (req, res) => {
  const value = String(req.body?.[field] || '');
  if (field === 'role' && !SUPPORTED_USER_ROLES.includes(value)) throw error('Unsupported user role.');
  if (field === 'status' && !Object.values(USER_STATUSES).includes(value)) throw error('Unsupported account status.');
  const tenantId = req.user.tenantId;

  const result = await sequelize.transaction(async (transaction) => {
    const target = await tenantFind(User, req.params.id, tenantId, { transaction, lock: transaction.LOCK.UPDATE });
    if (!target) throw error('User not found in your organization.', 404);

    const before = safeUser(target);
    await protectLastAdmin(target, field === 'role' ? value : target.role, field === 'status' ? value : target.status, tenantId, transaction);
    await target.update({ [field]: value }, { transaction });

    if (field === 'status' && value === USER_STATUSES.DISABLED) await revokeUserSessions(target.id, { transaction });

    await recordAuditEvent({
      action: field === 'role' ? 'USER_ROLE_CHANGED' : value === USER_STATUSES.DISABLED ? 'USER_DISABLED' : 'USER_ENABLED',
      entityType: 'User',
      entityId: target.id,
      description: `User ${field} changed to ${value}.`,
      beforeData: before,
      afterData: safeUser(target),
      context: auditContextFromRequest(req),
      transaction,
    });
    return target;
  });
  return res.status(200).json(safeUser(result));
});

export const updateUserStatus = updateLifecycle('status');
export const updateUserRole = updateLifecycle('role');

export const revokeAdminUserSessions = asyncHandler(async (req, res) => {
  const user = await tenantFind(User, req.params.id, req.user.tenantId);
  if (!user) throw error('User not found in your organization.', 404);
  await sequelize.transaction(async (transaction) => {
    await Session.update({ revokedAt: new Date() }, { where: { userId: user.id, revokedAt: null }, transaction });
    await recordAuditEvent({ action: 'AUTH_SESSION_REVOKED', entityType: 'User', entityId: user.id, description: 'Admin revoked user sessions.', context: auditContextFromRequest(req), transaction });
  });
  return res.status(200).json({ message: 'User sessions revoked.' });
});
