import AuditLog from '../../models/AuditLog.js';

const blocked = /password|passwordhash|token|jwt|authorization|apikey|secret|cookie|dbpassword|groq/i;
export const sanitizeAuditPayload = (value, seen = new WeakSet()) => {
  if (value === null || value === undefined || typeof value !== 'object') return value;
  if (seen.has(value)) return '[Circular]';
  seen.add(value);
  if (Array.isArray(value)) return value.map((item) => sanitizeAuditPayload(item, seen));
  const source = value.toJSON ? value.toJSON() : value;
  return Object.fromEntries(Object.entries(source).map(([key, item]) => [key, blocked.test(key) ? '[REDACTED]' : sanitizeAuditPayload(item, seen)]));
};

export const auditContextFromRequest = (req) => ({
  tenantId: req.user?.tenantId || null, actorUserId: req.user?.id || null, actorUsername: req.user?.username || null, actorRole: req.user?.role || null,
  ipAddress: req.ip || req.socket?.remoteAddress || null, userAgent: String(req.get?.('user-agent') || '').slice(0, 500) || null, requestId: req.id || null,
});

export const recordAuditEvent = async ({ action, entityType, entityId = null, description, beforeData = null, afterData = null, metadata = null, context = {}, transaction = null }) => AuditLog.create({
  ...context, action, entityType, entityId: entityId === null ? null : String(entityId), description: String(description).slice(0, 500),
  beforeData: sanitizeAuditPayload(beforeData), afterData: sanitizeAuditPayload(afterData), metadata: sanitizeAuditPayload(metadata),
}, { transaction });

export const recordEntityChange = (options) => recordAuditEvent(options);
export const recordSecurityEvent = (options) => recordAuditEvent({ entityType: 'Security', ...options });
