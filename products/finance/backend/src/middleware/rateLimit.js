import { rateLimitStore } from '../services/rateLimit/rateLimitStore.js';
const positiveLimit = (value, fallback) => {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback;
};

export const createRateLimit = ({ windowMs, max, keyPrefix, message }) => (req, res, next) => {
  const now = Date.now();
  const forwardedFor = req.headers['x-forwarded-for'];
  const realIp = forwardedFor ? forwardedFor.split(',')[0].trim() : (req.ip || req.socket?.remoteAddress);
  const email = (req.body && req.body.email) ? `:${String(req.body.email).toLowerCase()}` : '';
  const identity = req.user?.id || (realIp ? `${realIp}${email}` : 'unknown');
  const key = `${keyPrefix}:${identity}`;
  const current = rateLimitStore.increment(key, windowMs, now);

  if (current.count > max) {
    res.set('Retry-After', String(Math.ceil((current.resetAt - now) / 1000)));
    return res.status(429).json({ message });
  }
  return next();
};

export const authRateLimit = createRateLimit({
  windowMs: 15 * 60 * 1000,
  max: positiveLimit(process.env.AUTH_REQUESTS_PER_15_MINUTES, 20),
  keyPrefix: 'auth',
  message: 'Too many authentication attempts. Please try again later.',
});

export const aiReportRateLimit = createRateLimit({
  windowMs: 60 * 1000,
  max: positiveLimit(process.env.AI_REPORT_REQUESTS_PER_MINUTE, 5),
  keyPrefix: 'ai-report',
  message: 'Too many AI report requests. Please try again shortly.',
});
