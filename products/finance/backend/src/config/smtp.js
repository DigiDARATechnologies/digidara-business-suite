const read = (env, key) => String(env[key] || '').trim();

export const getSmtpConfig = (env = process.env) => {
  const host = read(env, 'SMTP_HOST');
  const port = Number(read(env, 'SMTP_PORT') || 587);
  const user = read(env, 'SMTP_USER');
  const pass = read(env, 'SMTP_PASS');
  const fromEmail = read(env, 'SMTP_FROM_EMAIL');
  const missing = [
    ['SMTP_HOST', host],
    ['SMTP_USER', user],
    ['SMTP_PASS', pass],
    ['SMTP_FROM_EMAIL', fromEmail],
  ].filter(([, value]) => !value).map(([key]) => key);

  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error('SMTP_PORT must be a valid TCP port.');
  }

  return { host, port, user, pass, fromEmail, missing };
};

export const requireProductionSmtp = (env = process.env) => {
  const config = getSmtpConfig(env);
  if (String(env.NODE_ENV || '').toLowerCase() === 'production' && config.missing.length) {
    throw new Error(`Email delivery is not configured. Missing: ${config.missing.join(', ')}.`);
  }
  return config;
};
