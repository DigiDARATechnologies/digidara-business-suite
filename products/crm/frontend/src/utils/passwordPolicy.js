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

// Same word list and rules as COMMON_BASE_WORDS / password_policy_error on the
// server, so the checklist never blocks a password the server would accept.
const COMMON_BASE_WORDS = new Set([
  "password", "passw", "pass", "admin", "administrator", "welcome", "qwerty",
  "qwertyuiop", "asdfgh", "letmein", "iloveyou", "changeme", "default",
  "login", "user", "test", "digidara", "crm", "abc", "abcdef", "secret",
]);

function personalTokens({ email, loginId, name } = {}) {
  const tokens = [];
  const mail = String(email || "");
  if (mail.includes("@")) tokens.push(mail.split("@")[0].toLowerCase());
  if (loginId) tokens.push(String(loginId).toLowerCase());
  String(name || "").split(/\s+/).forEach((part) => tokens.push(part.toLowerCase()));
  return tokens.filter((token) => token.length >= 4);
}

/** Every rule as a checklist row: { key, label, ok }. */
export function passwordChecks(password, person = {}) {
  const value = String(password || "");
  const lowered = value.toLowerCase();
  return [
    { key: "length", label: `${PASSWORD_MIN_LENGTH} to ${PASSWORD_MAX_LENGTH} characters`, ok: value.length >= PASSWORD_MIN_LENGTH && value.length <= PASSWORD_MAX_LENGTH },
    { key: "upper", label: "An upper-case letter (A–Z)", ok: /[A-Z]/.test(value) },
    { key: "lower", label: "A lower-case letter (a–z)", ok: /[a-z]/.test(value) },
    { key: "number", label: "A number (0–9)", ok: /\d/.test(value) },
    { key: "symbol", label: "A symbol, such as ! @ # $ % & *", ok: /[^A-Za-z0-9]/.test(value) },
    { key: "repeat", label: "No character repeated 4 or more times in a row", ok: value.length > 0 && !/(.)\1{3,}/.test(value) },
    { key: "common", label: "Not just a common word like “password” or “admin”", ok: value.length > 0 && !COMMON_BASE_WORDS.has(lowered.replace(/[^a-z]/g, "")) },
    { key: "personal", label: "Does not contain the employee’s name, email or login ID", ok: value.length > 0 && !personalTokens(person).some((token) => lowered.includes(token)) },
  ];
}

/** First unmet rule as a sentence, or "" when every checklist rule passes. */
export function passwordGuidanceError(password, person = {}) {
  const failed = passwordChecks(password, person).find((check) => !check.ok);
  return failed ? `Password needs: ${failed.label.charAt(0).toLowerCase()}${failed.label.slice(1)}.` : "";
}

/** A random password that satisfies every rule (for the "Suggest" button). */
export function generateStrongPassword(length = 16) {
  const sets = ["ABCDEFGHJKLMNPQRSTUVWXYZ", "abcdefghijkmnopqrstuvwxyz", "23456789", "!@#$%&*?-_+="];
  const all = sets.join("");
  const random = (max) => {
    const buffer = new Uint32Array(1);
    window.crypto.getRandomValues(buffer);
    return buffer[0] % max;
  };
  for (;;) {
    const chars = sets.map((set) => set[random(set.length)]);
    while (chars.length < length) chars.push(all[random(all.length)]);
    for (let i = chars.length - 1; i > 0; i -= 1) {
      const j = random(i + 1);
      [chars[i], chars[j]] = [chars[j], chars[i]];
    }
    const candidate = chars.join("");
    if (passwordChecks(candidate).every((check) => check.ok)) return candidate;
  }
}
