const LOCAL_HOSTNAMES = new Set(['localhost', '127.0.0.1', '::1']);

const normalizeHttpUrl = (value) => {
  const candidate = String(value || '').trim();
  if (!candidate) return null;

  try {
    const url = new URL(candidate);
    if (!['http:', 'https:'].includes(url.protocol)) return null;
    url.pathname = url.pathname.replace(/\/$/, '');
    url.search = '';
    url.hash = '';
    return url;
  } catch {
    return null;
  }
};

const isLocalUrl = (url) => LOCAL_HOSTNAMES.has(url.hostname.toLowerCase());

export const resolveFrontendUrl = (env = process.env) => {
  const configured = normalizeHttpUrl(env.FRONTEND_URL);
  const production = String(env.NODE_ENV || '').toLowerCase() === 'production';

  if (configured && (!production || !isLocalUrl(configured))) {
    return configured.toString().replace(/\/$/, '');
  }

  const corsOrigins = String(env.CORS_ORIGINS || '')
    .split(',')
    .map(normalizeHttpUrl)
    .filter(Boolean);
  const inferred = production
    ? corsOrigins.find((url) => !isLocalUrl(url))
    : corsOrigins[0];

  if (inferred) return inferred.toString().replace(/\/$/, '');
  if (!production) return 'http://localhost:5173';

  throw new Error('FRONTEND_URL must be configured with the public Finance application URL in production.');
};

export const buildInvitationUrl = (token, env = process.env) => {
  const url = new URL('/accept-invitation', `${resolveFrontendUrl(env)}/`);
  url.searchParams.set('token', String(token));
  return url.toString();
};
