const httpError = (message, statusCode = 400) => Object.assign(new Error(message), { statusCode });

const COMMON_PASSWORDS = [
  '123456', '12345678', '123456789', 'password', 'qwerty', 'abc123', '111111', '123123', 'password1', '12345',
];

const isCommonPassword = (password) => {
  const lower = password.trim().toLowerCase();
  if (COMMON_PASSWORDS.includes(lower)) return true;
  if (/^password\W*\d*$/.test(lower) || /^\d*\W*password$/.test(lower)) return true;
  if (/^qwerty\W*\d*$/.test(lower)) return true;
  if (/^admin\W*\d*$/.test(lower)) return true;
  return false;
};

const hasStrongPassword = (password) => (
  password.length >= 10
  && /[a-z]/.test(password)
  && /[A-Z]/.test(password)
  && /\d/.test(password)
  && /[^A-Za-z0-9]/.test(password)
);

export const validatePasswordPolicy = (password) => {
  const value = String(password || '');
  if (value.length > 72) throw httpError('Password must be at most 72 characters.');
  if (isCommonPassword(value)) throw httpError('Password is too common. Choose a more secure password.');
  if (!hasStrongPassword(value)) {
    throw httpError('Password must be at least 10 characters and include uppercase, lowercase, number, and symbol.');
  }
};
