const requestsByUser = new Map();
const WINDOW_MS = 60 * 1000;

const getLimit = () => {
  const configured = Number(process.env.GROQ_CHATBOT_REQUESTS_PER_MINUTE || 20);
  return Number.isFinite(configured) ? Math.min(Math.max(configured, 1), 100) : 20;
};

export const chatbotRateLimit = (req, res, next) => {
  const key = String(req.user?.id || req.ip);
  const now = Date.now();
  const current = requestsByUser.get(key);

  if (!current || current.resetAt <= now) {
    requestsByUser.set(key, { count: 1, resetAt: now + WINDOW_MS });
    return next();
  }

  if (current.count >= getLimit()) {
    res.set('Retry-After', String(Math.ceil((current.resetAt - now) / 1000)));
    return res.status(429).json({ message: 'Too many chatbot requests. Please try again shortly.' });
  }

  current.count += 1;
  return next();
};
