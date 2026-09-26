import { useEffect, useRef, useState } from "react";
import { IconEye, IconEyeOff, IconMoon, IconSun } from "@tabler/icons-react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import Button from "../components/UI/Button.jsx";
import Toast from "../components/UI/Toast.jsx";
import { CRM_TENANT_SLUG_KEY, useAuth } from "../context/AuthContext.jsx";
import api, { API_BASE_URL } from "../api/client.js";

const GOOGLE_ERRORS = {
  google_cancelled: "Google sign-in was cancelled.",
  google_account_not_invited: "This Google account has not been invited to this workspace.",
  account_inactive: "This CRM account is inactive. Contact your administrator.",
  tenant_unavailable: "This workspace is unavailable or inactive.",
  google_identity_conflict: "This Google account cannot be linked. Contact your administrator.",
  google_unavailable: "Google sign-in is not configured for this workspace.",
  too_many_attempts: "Too many sign-in attempts. Please wait and try again.",
  google_auth_failed: "Google sign-in could not be completed. Please try again.",
};

function GoogleIcon() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" width="19" height="19"><path fill="#4285F4" d="M21.6 12.2c0-.7-.1-1.5-.2-2.2H12v4.3h5.4a4.7 4.7 0 0 1-2 3v2.8h3.5c2-1.9 3.2-4.6 3.2-7.9Z" /><path fill="#34A853" d="M12 22c2.9 0 5.3-.9 7-2.6l-3.5-2.8c-1 .7-2.2 1-3.5 1-2.7 0-5-1.8-5.9-4.3H2.5v2.8A10.6 10.6 0 0 0 12 22Z" /><path fill="#FBBC05" d="M6.1 13.3a6.4 6.4 0 0 1 0-4.1V6.4H2.5a10.4 10.4 0 0 0 0 9.7l3.6-2.8Z" /><path fill="#EA4335" d="M12 4.9c1.6 0 3 .5 4.1 1.6l3.1-3A10.3 10.3 0 0 0 2.5 6.3l3.6 2.8c.9-2.5 3.2-4.2 5.9-4.2Z" /></svg>;
}

export default function Login() {
  const [theme, setTheme] = useState(() => localStorage.getItem("crm_theme") || "light");
  const [form, setForm] = useState({ email: "", password: "" });
  const [loginType, setLoginType] = useState("admin");
  const [credentialsEditable, setCredentialsEditable] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [challenge, setChallenge] = useState(null);
  const [otp, setOtp] = useState("");
  const [resendIn, setResendIn] = useState(0);
  const [toast, setToast] = useState(null);
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [googleStatus, setGoogleStatus] = useState({ enabled: false, tenant: null });
  const requestInFlight = useRef(false);
  const { login, verifyOtp, resendOtp, user, loading: authLoading } = useAuth();
  const navigate = useNavigate();
  const { tenantSlug: routeTenantSlug } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedTenantSlug = routeTenantSlug || searchParams.get("tenant") || "";
  const [tenantSlug, setTenantSlug] = useState(() => requestedTenantSlug || localStorage.getItem(CRM_TENANT_SLUG_KEY) || "");

  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("crm_theme", theme); }, [theme]);
  useEffect(() => {
    if (requestedTenantSlug) setTenantSlug(requestedTenantSlug);
  }, [requestedTenantSlug]);
  useEffect(() => { if (!authLoading && user) navigate("/dashboard", { replace: true }); }, [authLoading, user, navigate]);
  useEffect(() => {
    const errorCode = searchParams.get("auth_error");
    if (!errorCode) return;
    setToast({ type: "error", message: GOOGLE_ERRORS[errorCode] || GOOGLE_ERRORS.google_auth_failed });
    const clean = new URLSearchParams(searchParams);
    clean.delete("auth_error");
    setSearchParams(clean, { replace: true });
  }, [searchParams, setSearchParams]);
  useEffect(() => {
    let active = true;
    const normalizedSlug = tenantSlug.trim().toLowerCase();
    if (!normalizedSlug) { setGoogleStatus({ enabled: false, tenant: null }); return undefined; }
    setGoogleStatus({ enabled: false, tenant: null });
    const timer = window.setTimeout(() => {
      api.get("/auth/google/status", { params: { tenant_slug: normalizedSlug } })
        .then(({ data }) => {
          if (!active) return;
          setGoogleStatus(data);
          if (data.tenant?.slug) localStorage.setItem(CRM_TENANT_SLUG_KEY, data.tenant.slug);
        })
        .catch(() => { if (active) setGoogleStatus({ enabled: false, tenant: null }); });
    }, 250);
    return () => { active = false; window.clearTimeout(timer); };
  }, [tenantSlug]);
  useEffect(() => {
    if (resendIn <= 0) return undefined;
    const timer = window.setInterval(() => setResendIn((seconds) => Math.max(0, seconds - 1)), 1000);
    return () => window.clearInterval(timer);
  }, [resendIn]);

  function startGoogleLogin() {
    if (!googleStatus.enabled || !googleStatus.tenant?.slug || googleLoading) return;
    setGoogleLoading(true);
    const params = new URLSearchParams({ tenant_slug: googleStatus.tenant.slug, return_to: "/dashboard" });
    window.location.assign(`${API_BASE_URL}/auth/google/start?${params}`);
  }

  async function submit(e) {
    e.preventDefault();
    if (requestInFlight.current) return;
    requestInFlight.current = true;
    setLoading(true);
    try {
      if (challenge) {
        await verifyOtp(challenge.challenge_id, otp);
        navigate("/dashboard");
      } else {
        if (!googleStatus.tenant) throw new Error("Select a valid company workspace.");
        const result = await login(form.email, form.password, loginType, googleStatus.tenant.slug);
        if (result.otp_required) {
          setChallenge(result);
          setResendIn(result.resend_in || 0);
          setToast({ type: "success", message: `OTP sent to ${result.phone_hint}` });
        } else navigate("/dashboard");
      }
    } catch (error) {
      const data = error.response?.data;
      if (data?.challenge_id) { setChallenge(data); setResendIn(data.resend_in || 0); }
      const message = error.code === "ECONNABORTED" ? "The backend did not respond in time. Confirm it is running on port 5002, then try again." : data?.message || error.message || "Unable to sign in. Please try again.";
      setToast({ type: "error", message });
    } finally { requestInFlight.current = false; setLoading(false); }
  }

  async function resend() {
    if (!challenge || resendIn > 0 || requestInFlight.current) return;
    requestInFlight.current = true;
    setLoading(true);
    try {
      const result = await resendOtp(challenge.challenge_id);
      setChallenge(result); setResendIn(result.resend_in || 0); setOtp("");
      setToast({ type: "success", message: "A new OTP was sent." });
    } catch (error) {
      const data = error.response?.data;
      if (data?.challenge_id) { setChallenge(data); setResendIn(data.resend_in || 0); }
      const message = error.code === "ECONNABORTED"
        ? "The backend did not respond in time. Confirm it is running on port 5002, then try again."
        : data?.message || "Unable to resend OTP.";
      setToast({ type: "error", message });
    } finally { requestInFlight.current = false; setLoading(false); }
  }

  function backToLogin() {
    setChallenge(null); setOtp(""); setResendIn(0); setToast(null);
    setForm((current) => ({ ...current, password: "" })); setShowPassword(false);
  }
  function chooseLoginType(type) {
    setLoginType(type); setForm({ email: "", password: "" }); setShowPassword(false); setCredentialsEditable(false);
  }

  return <div className="login-page">
    <button className="login-theme" type="button" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>{theme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}{theme === "dark" ? "Light" : "Dark"}</button>
    <section><div className="login-mark company-logo"><img src={`${import.meta.env.BASE_URL}assets/digidara-company-logo.png`} alt="Digidara Technologies" /></div><h1>DigiDARA CRM</h1><p>The operating system for course enquiries, internships, client projects and team execution.</p>{["Live business overview", "Lead and customer management", "Tasks, campaigns and communication", "Database-connected AI Chat"].map((item) => <span key={item}>{item}</span>)}</section>
    <form onSubmit={submit} className="login-card" autoComplete="off">
      <small>SECURE WORKSPACE</small><h2>{challenge ? "Verify your login" : "Welcome back"}</h2>
      <p>{challenge ? `Enter the 6-digit OTP sent to WhatsApp number ${challenge.phone_hint}.` : googleStatus.tenant ? `Sign in to ${googleStatus.tenant.name}.` : `Sign in to the ${loginType === "admin" ? "administrator" : "staff"} workspace.`}</p>
      {challenge ? <><label>One-time password<input className="otp-input" inputMode="numeric" autoComplete="one-time-code" maxLength={6} pattern="[0-9]{6}" value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))} required autoFocus /></label><Button disabled={loading || otp.length !== 6}>{loading ? "Verifying..." : "Verify and sign in"}</Button><div className="otp-actions"><button type="button" onClick={backToLogin}>Back to login</button><button type="button" onClick={resend} disabled={loading || resendIn > 0}>{resendIn > 0 ? `Resend in ${resendIn}s` : "Resend OTP"}</button></div></> : <>
        <label>Company workspace<input autoComplete="organization" value={tenantSlug} onChange={(event) => setTenantSlug(event.target.value.toLowerCase().replace(/[^a-z0-9-]/g, ""))} placeholder="your-company" required /></label>
        {tenantSlug && !googleStatus.tenant && <span className="workspace-help">Enter the workspace code provided by your company administrator.</span>}
        <button className="google-signin" type="button" onClick={startGoogleLogin} disabled={!googleStatus.enabled || googleLoading}><GoogleIcon />{googleLoading ? "Opening Google..." : googleStatus.enabled ? "Continue with Google" : "Enter workspace to use Google"}</button><div className="login-separator"><span>or use your CRM credentials</span></div>
        <div className="seg" aria-label="Login type"><button type="button" aria-pressed={loginType === "admin"} onClick={() => chooseLoginType("admin")}>Admin Login</button><button type="button" aria-pressed={loginType === "staff"} onClick={() => chooseLoginType("staff")}>Staff Login</button></div>
        <label>Email or login ID<input autoComplete="off" readOnly={!credentialsEditable} value={form.email} onFocus={() => setCredentialsEditable(true)} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></label>
        <label>Password<div className="password-input"><input type={showPassword ? "text" : "password"} autoComplete="new-password" readOnly={!credentialsEditable} value={form.password} onFocus={() => setCredentialsEditable(true)} onChange={(e) => setForm({ ...form, password: e.target.value })} required /><button type="button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword} title={showPassword ? "Hide password" : "Show password"}>{showPassword ? <IconEyeOff size={20} /> : <IconEye size={20} />}</button></div></label>
        <Button disabled={loading}>{loading ? "Sending OTP..." : "Continue securely"}</Button>
        <div className="signup-prompt">New company? <Link to="/signup">Create a workspace</Link></div>
      </>}
    </form><Toast toast={toast} />
  </div>;
}
