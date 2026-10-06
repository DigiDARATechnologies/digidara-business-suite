import { Eye, EyeOff } from "lucide-react";
import { FormEvent, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { requestPasswordReset, resetPassword } from "../api/auth";
import { getErrorMessage } from "../api/client";
import { Button } from "../components/ui/Button";
import digidaraLogoIcon from "../assets/digidara-logo-icon.png";
import "./Login.css";

function AuthCard({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <main className="login-page">
      <section className="login-panel">
        <aside className="login-hero">
          <div className="login-brand">
            <span><img src={digidaraLogoIcon} alt="DigiDARA Technologies" /></span>
            <div><b>DigiDara AI</b><small>Voice Assistant</small></div>
          </div>
        </aside>
        <div className="login-form">
          <div className="login-form-head">
            <span className="login-mobile-logo"><img src={digidaraLogoIcon} alt="DigiDARA Technologies" /></span>
            <h2>{title}</h2>
            <p>{subtitle}</p>
          </div>
          {children}
        </div>
      </section>
    </main>
  );
}

/** "Forgot password?" — email a one-time reset link. */
export function ForgotPassword() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) return setError("Enter a valid email address.");
    setSubmitting(true);
    try {
      setSent((await requestPasswordReset(email.trim().toLowerCase())).message);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCard title="Forgot password" subtitle="Enter your account email and we'll send you a link to set a new password.">
      {sent ? (
        <div className="login-fields">
          <p className="login-success" role="status">{sent}</p>
          <Button className="login-submit" type="button" onClick={() => navigate("/login")}>Back to sign in</Button>
        </div>
      ) : (
        <form className="login-fields" onSubmit={submit}>
          <label>
            <span>Email</span>
            <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" />
          </label>
          {error && <p className="login-error" role="alert">{error}</p>}
          <Button className="login-submit" disabled={submitting}>{submitting ? "Sending…" : "Send reset link"}</Button>
          <button className="onboarding-link" type="button" onClick={() => navigate("/login")}>Back to sign in</button>
        </form>
      )}
    </AuthCard>
  );
}

/** Opened from the emailed link: /reset-password?token=… */
export function ResetPassword() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [show, setShow] = useState(false);
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    if (password.length < 10) return setError("Password must be at least 10 characters.");
    if (password !== confirm) return setError("The two passwords don't match.");
    setSubmitting(true);
    try {
      const result = await resetPassword(token, password);
      setDone(`${result.message} Workspace ID: ${result.workspace_slug}`);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (!token)
    return (
      <AuthCard title="Reset password" subtitle="This reset link is incomplete.">
        <div className="login-fields">
          <p className="login-error" role="alert">Open the link from your email again, or request a new one.</p>
          <Button className="login-submit" type="button" onClick={() => navigate("/forgot-password")}>Request a new link</Button>
        </div>
      </AuthCard>
    );

  return (
    <AuthCard title="Set a new password" subtitle="Choose a password of at least 10 characters.">
      {done ? (
        <div className="login-fields">
          <p className="login-success" role="status">{done}</p>
          <Button className="login-submit" type="button" onClick={() => navigate("/login")}>Sign in</Button>
        </div>
      ) : (
        <form className="login-fields" onSubmit={submit}>
          <label>
            <span>New password</span>
            <div className="password-field">
              <input type={show ? "text" : "password"} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 10 characters" />
              <button type="button" onClick={() => setShow((v) => !v)} aria-label={show ? "Hide password" : "Show password"}>{show ? <EyeOff /> : <Eye />}</button>
            </div>
          </label>
          <label>
            <span>Confirm new password</span>
            <input type={show ? "text" : "password"} autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} placeholder="Type it again" />
          </label>
          {error && <p className="login-error" role="alert">{error}</p>}
          <Button className="login-submit" disabled={submitting}>{submitting ? "Saving…" : "Set new password"}</Button>
          <button className="onboarding-link" type="button" onClick={() => navigate("/forgot-password")}>Request a new link</button>
        </form>
      )}
    </AuthCard>
  );
}
