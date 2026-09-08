const requiredVariables = [
  'DB_HOST',
  'DB_PORT',
  'DB_NAME',
  'DB_USER',
  'DB_PASSWORD',
  'JWT_SECRET',
];

const placeholderValues = [
  'replace_with_a_long_random_secret',
  'replace_with_a_random_secret_at_least_32_characters_long',
  'replace_with_a_strong_database_password',
  'your_database_password',
  'your_database_user',
];

export const validateEnvironment = () => {
  const missing = requiredVariables.filter((name) => !String(process.env[name] || '').trim());
  if (missing.length) {
    throw new Error(`Missing required environment variables: ${missing.join(', ')}`);
  }

  if (String(process.env.JWT_SECRET).length < 32 || placeholderValues.includes(process.env.JWT_SECRET)) {
    throw new Error('JWT_SECRET must be a non-placeholder secret of at least 32 characters.');
  }

  if (process.env.JWT_EXPIRES_IN && !/^\d+[smhd]$/.test(process.env.JWT_EXPIRES_IN)) {
    throw new Error('JWT_EXPIRES_IN must use a duration such as 30m, 12h, or 7d.');
  }

  if (process.env.NODE_ENV === 'production' && !String(process.env.CORS_ORIGINS || '').trim()) {
    throw new Error('CORS_ORIGINS is required in production.');
  }

  if (placeholderValues.includes(process.env.DB_USER) || placeholderValues.includes(process.env.DB_PASSWORD)) {
    throw new Error('Database credentials still contain placeholder values.');
  }
};
