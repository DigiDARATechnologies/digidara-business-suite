import jwt from 'jsonwebtoken';
import User, { SUPPORTED_USER_ROLES, USER_STATUSES } from '../models/User.js';
import Tenant, { TENANT_STATUSES } from '../models/Tenant.js';
import Session from '../models/Session.js';
import { hashToken } from '../services/auth/sessionService.js';

// Inactivity timeout (15 minutes) – reject tokens if no activity within this period
const INACTIVITY_LIMIT_MS = 15 * 60 * 1000;

const unauthorized = (res, message = 'Authentication required. Please sign in.') => res.status(401).json({ message });

export const protect = async (req, res, next) => {
// Prefer Authorization header, fall back to httpOnly cookie
  const authHeader = req.headers.authorization;
  let token;
  if (authHeader && authHeader.startsWith('Bearer ')) {
    token = authHeader.slice(7).trim();
  } else if (req.cookies && req.cookies.token) {
    token = req.cookies.token;
  }
  if (!token) return unauthorized(res);

  try {
    const decoded = jwt.verify(token, process.env.JWT_SECRET);
    if (!decoded.sid) return unauthorized(res, 'Your session is no longer valid. Please sign in again.');
    const user = await User.findByPk(decoded.id, { attributes: { exclude: ['password'] } });
    if (!user) return unauthorized(res, 'Your session is no longer valid. Please sign in again.');
    if (user.status === USER_STATUSES.DISABLED) return res.status(403).json({ message: 'This account is disabled. Contact an administrator.' });
    // ---- Tenant validation ----
    const tenant = await Tenant.findByPk(user.tenantId);
    if (!tenant) return unauthorized(res, 'Your tenant could not be found.');
    if (tenant.status === TENANT_STATUSES.SUSPENDED) return res.status(403).json({ message: 'Your tenant is suspended.' });
    // Attach tenant to request for downstream use
    req.tenant = tenant;
    const session = await Session.findByPk(decoded.sid);
    if (!session || Number(session.userId) !== Number(user.id) || session.revokedAt || new Date(session.expiresAt) <= new Date() || session.sessionTokenHash !== hashToken(token)) return unauthorized(res, 'Your session has been revoked or expired. Please sign in again.');
    // Idle timeout: reject if lastSeenAt exceeds inactivity limit
    if (session.lastSeenAt && Date.now() - new Date(session.lastSeenAt).getTime() > INACTIVITY_LIMIT_MS) return unauthorized(res, 'Session idle timeout. Please sign in again.');
    req.user = user;
    req.session = session;
    if (!session.lastSeenAt || Date.now() - new Date(session.lastSeenAt).getTime() > 5 * 60 * 1000) await session.update({ lastSeenAt: new Date() });
    return next();
  } catch (error) {
    if (error.name === 'TokenExpiredError') return unauthorized(res, 'Your session has expired. Please sign in again.');
    return unauthorized(res, 'Your session is invalid. Please sign in again.');
  }
};

export const authorizeRoles = (...roles) => {
  const invalidRoles = roles.filter((role) => !SUPPORTED_USER_ROLES.includes(role));
  if (invalidRoles.length) throw new Error(`Unsupported authorization role: ${invalidRoles.join(', ')}`);

  return (req, res, next) => {
    if (!req.user) return unauthorized(res);
    if (!roles.includes(req.user.role)) return res.status(403).json({ message: 'You do not have permission to perform this action.' });
    return next();
  };
};
