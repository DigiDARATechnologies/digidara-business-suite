// Mirrors backend/services/password_policy.py for instant feedback. The server
// remains authoritative (it also checks breached and personal passwords).
export const PASSWORD_MIN_LENGTH = 12;
export const PASSWORD_MAX_LENGTH = 128;
export const PASSWORD_HINT = "12+ characters with upper- and lower-case letters, a number and a symbol.";

export function passwordPolicyError(password) {
  const value = String(password || "");
  if (
    value.length < PASSWORD_MIN_LENGTH
    || value.length > PASSWORD_MAX_LENGTH
    || !/[a-z]/.test(value)
    || !/[A-Z]/.test(value)
    || !/\d/.test(value)
    || !/[^A-Za-z0-9]/.test(value)
  ) {
    return `Password must be ${PASSWORD_HINT}`;
  }
  return "";
}
