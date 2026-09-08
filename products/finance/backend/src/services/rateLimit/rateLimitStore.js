class MemoryRateLimitStore {
  constructor() { this.buckets = new Map(); }
  increment(key, windowMs, now = Date.now()) {
    const current = this.buckets.get(key);
    if (!current || current.resetAt <= now) { const fresh = { count: 1, resetAt: now + windowMs }; this.buckets.set(key, fresh); return fresh; }
    current.count += 1; return current;
  }
}

export const createRateLimitStore = () => {
  const type = String(process.env.RATE_LIMIT_STORE || 'memory').toLowerCase();
  if (type !== 'memory') throw new Error(`RATE_LIMIT_STORE=${type} is not configured. Install a shared-store adapter before production use.`);
  return new MemoryRateLimitStore();
};

export const rateLimitStore = createRateLimitStore();
