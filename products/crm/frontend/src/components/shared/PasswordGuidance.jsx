import { IconCheck, IconCircle, IconX } from "@tabler/icons-react";
import { generateStrongPassword, passwordChecks } from "../../utils/passwordPolicy.js";

/**
 * Live password checklist shown while a password is being typed.
 * The server stays authoritative (it also rejects passwords found in known
 * data breaches), so this only guides; it never replaces server validation.
 */
export default function PasswordGuidance({ password, confirm, person, onSuggest, optional = false, id }) {
  const value = String(password || "");
  if (optional && !value && !confirm) {
    return <div className="password-guidance compact" id={id}>
      <span>New password must be at least 12 characters with upper- and lower-case letters, a number and a symbol.</span>
      {onSuggest && <button type="button" className="password-suggest" onClick={() => onSuggest(generateStrongPassword())}>Suggest a strong password</button>}
    </div>;
  }
  const checks = passwordChecks(value, person);
  const started = value.length > 0;
  const matches = Boolean(confirm) && confirm === value;
  const metCount = checks.filter((check) => check.ok).length;
  const allMet = metCount === checks.length;
  return <div className="password-guidance" id={id} aria-live="polite">
    <div className="password-guidance-head">
      <strong>{allMet ? "Strong password" : "Password requirements"}</strong>
      <span>{metCount} of {checks.length} met</span>
      {onSuggest && <button type="button" className="password-suggest" onClick={() => onSuggest(generateStrongPassword())}>Suggest a strong password</button>}
    </div>
    <div className="password-meter" aria-hidden="true"><span style={{ width: `${(metCount / checks.length) * 100}%` }} className={allMet ? "done" : ""} /></div>
    <ul>
      {checks.map((check) => <li key={check.key} className={check.ok ? "ok" : started ? "missing" : ""}>
        {check.ok ? <IconCheck size={14} /> : started ? <IconX size={14} /> : <IconCircle size={14} />}
        <span>{check.label}</span>
        <span className="visually-hidden">{check.ok ? "(met)" : "(not met)"}</span>
      </li>)}
      <li className={matches ? "ok" : confirm ? "missing" : ""}>
        {matches ? <IconCheck size={14} /> : confirm ? <IconX size={14} /> : <IconCircle size={14} />}
        <span>Both password fields match</span>
      </li>
    </ul>
    <small>Passwords found in known data leaks are also rejected when you save. Share the password with the employee privately.</small>
  </div>;
}
