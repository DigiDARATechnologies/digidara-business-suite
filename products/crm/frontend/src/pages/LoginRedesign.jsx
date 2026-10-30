import { useEffect, useRef, useState } from "react";
import {
  IconArrowLeft, IconArrowRight, IconChartBar, IconClock,
  IconDashboard, IconEye, IconEyeOff, IconLock, IconMail, IconMessageChatbot, IconMoon, IconSend,
  IconReportAnalytics, IconShieldCheck, IconSparkles, IconSun, IconUser, IconUsers,
} from "@tabler/icons-react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import Button from "../components/UI/Button.jsx";
import Toast from "../components/UI/Toast.jsx";
import { CRM_TENANT_SLUG_KEY, useAuth } from "../context/AuthContext.jsx";
import api, { API_BASE_URL } from "../api/client.js";

const GOOGLE_ERRORS = {
  google_cancelled: "You cancelled Google sign-in. No account changes were made, and you can try again.",
  google_account_not_invited: "This Google email is not registered in this CRM workspace. Ask your administrator to invite it, or choose the registered Google account.",
  account_inactive: "This CRM account is inactive. Contact your administrator.",
  tenant_unavailable: "The CRM workspace for this account is inactive or no longer available. Contact your administrator.",
  google_identity_conflict: "This Google account is already linked differently and cannot be signed in safely. Contact your administrator.",
  google_account_ambiguous: "This Google email belongs to more than one CRM workspace. Open your company's specific login link, or contact your administrator.",
  google_unavailable: "Google sign-in is not configured or is temporarily unavailable for this CRM workspace.",
  too_many_attempts: "Too many Google sign-in attempts were made. Wait a few minutes, then try again.",
  google_auth_failed: "Google could not verify this sign-in. The request may have expired or been interrupted. Please try again.",
};

function GoogleIcon() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" width="19" height="19"><path fill="#4285F4" d="M21.6 12.2c0-.7-.1-1.5-.2-2.2H12v4.3h5.4a4.7 4.7 0 0 1-2 3v2.8h3.5c2-1.9 3.2-4.6 3.2-7.9Z" /><path fill="#34A853" d="M12 22c2.9 0 5.3-.9 7-2.6l-3.5-2.8c-1 .7-2.2 1-3.5 1-2.7 0-5-1.8-5.9-4.3H2.5v2.8A10.6 10.6 0 0 0 12 22Z" /><path fill="#FBBC05" d="M6.1 13.3a6.4 6.4 0 0 1 0-4.1V6.4H2.5a10.4 10.4 0 0 0 0 9.7l3.6-2.8Z" /><path fill="#EA4335" d="M12 4.9c1.6 0 3 .5 4.1 1.6l3.1-3A10.3 10.3 0 0 0 2.5 6.3l3.6 2.8c.9-2.5 3.2-4.2 5.9-4.2Z" /></svg>;
}

function Brand({ compact = false }) {
  return <div className={`login-brand${compact ? " compact" : ""}`}><img src={`${import.meta.env.BASE_URL}assets/digidara-company-logo.png`} alt="" /><strong>DigiDARA <span>AI Powered CRM</span></strong></div>;
}

function OrbitArtwork() {
  return <div className="login-orbits" aria-hidden="true"><i className="orbit orbit-one" /><i className="orbit orbit-two" /><i className="orbit orbit-three" /><i className="orbit-light light-one" /><i className="orbit-light light-two" /><i className="orbit-light light-three" /><i className="orbit-light light-four" /></div>;
}

function ChatPreview() {
  const navigation = [
    [<IconDashboard size={12} />, "Dashboard"],
    [<IconUsers size={12} />, "Leads"],
    [<IconSend size={12} />, "Campaigns"],
    [<IconMessageChatbot size={12} />, "Chat"],
    [<IconUser size={12} />, "Contacts"],
    [<IconReportAnalytics size={12} />, "Reports"],
  ];
  return <div className="product-preview chat-preview" aria-hidden="true">
    <div className="preview-browser"><i /><i /><i /><span><IconSparkles size={11} /> AI Assistant</span></div>
    <div className="chat-product-head"><Brand compact /></div>
    <div className="chat-product-body"><div className="preview-sidebar">{navigation.map(([icon, label]) => <b className={label === "Chat" ? "active" : ""} key={label}>{icon}<span>{label}</span></b>)}</div><div className="preview-chat">
      <div className="mini-message customer"><IconUser size={12} /><span>Hi, I'm interested in your product.<br />Can you share the pricing and next steps?</span></div>
      <div className="mini-message assistant"><IconMessageChatbot size={12} /><span>Sure! Here's our pricing and a quick overview of the next steps.</span></div>
      <div className="preview-chips"><b>Share pricing</b><b>Book a demo</b><b>Send brochure</b></div><div className="preview-composer"><span>Type a message...</span><IconSend size={11} /></div>
    </div></div>
  </div>;
}

function FollowupPreview() {
  const rows = [
    [<IconMail size={16} />, "Send proposal", "Lead is interested in pricing", "Today", "10:00 AM"],
    [<IconClock size={16} />, "Follow up call", "No response after 3 days", "Tomorrow", "11:00 AM"],
    [<IconChartBar size={16} />, "Send product brochure", "Lead viewed pricing page", "In 3 days", "Jan 18, 2025"],
  ];
  return <div className="product-preview followup-preview" aria-hidden="true"><div className="preview-browser"><i /><i /><i /></div><div className="followup-head"><strong><IconChartBar size={17} /> Follow-up Suggestions</strong><span><IconSparkles size={11} /> AI Powered</span></div><div className="followup-list">{rows.map(([icon, title, description, day, time]) => <div className="followup-row" key={title}><i>{icon}</i><span><strong>{title}</strong><small>{description}</small></span><em><b>{day}</b><small>{time}</small></em><b aria-hidden="true">⋮</b></div>)}</div></div>;
}

function FeatureTag({ className, icon, title, children }) {
  return <div className={`preview-feature ${className}`} aria-hidden="true"><i>{icon}</i><span><strong>{title}</strong><small>{children}</small></span></div>;
}

export default function LoginRedesign() {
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
  const [googleError, setGoogleError] = useState("");
  const [googleStatus, setGoogleStatus] = useState({ enabled: false, tenant: null });
  const requestInFlight = useRef(false);
  const { login, verifyOtp, resendOtp, user, loading: authLoading } = useAuth();
  const navigate = useNavigate();
  const { tenantSlug: routeTenantSlug } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedTenantSlug = routeTenantSlug || searchParams.get("tenant") || "";
  const [tenantSlug, setTenantSlug] = useState(() => requestedTenantSlug);

  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("crm_theme", theme); }, [theme]);
  useEffect(() => { if (requestedTenantSlug) setTenantSlug(requestedTenantSlug); }, [requestedTenantSlug]);
  useEffect(() => { if (!authLoading && user) navigate("/dashboard", { replace: true }); }, [authLoading, user, navigate]);
  useEffect(() => {
    const errorCode = searchParams.get("auth_error");
    if (!errorCode) return;
    setGoogleError(GOOGLE_ERRORS[errorCode] || GOOGLE_ERRORS.google_auth_failed);
    const clean = new URLSearchParams(searchParams); clean.delete("auth_error"); setSearchParams(clean, { replace: true });
  }, [searchParams, setSearchParams]);
  useEffect(() => {
    let active = true;
    const params = tenantSlug.trim() ? { tenant_slug: tenantSlug.trim().toLowerCase() } : {};
    api.get("/auth/google/status", { params }).then(({ data }) => {
      if (!active) return; setGoogleStatus(data);
      if (!data.enabled) setGoogleError((current) => current || GOOGLE_ERRORS.google_unavailable);
      if (data.tenant?.slug) localStorage.setItem(CRM_TENANT_SLUG_KEY, data.tenant.slug);
    }).catch(() => {
      if (!active) return;
      setGoogleStatus({ enabled: false, tenant: null });
      setGoogleError((current) => current || "The CRM server could not check Google sign-in availability. Check your connection and try again.");
    });
    return () => { active = false; };
  }, [tenantSlug]);
  useEffect(() => {
    if (resendIn <= 0) return undefined;
    const timer = window.setInterval(() => setResendIn((seconds) => Math.max(0, seconds - 1)), 1000);
    return () => window.clearInterval(timer);
  }, [resendIn]);
  useEffect(() => {
    // Browser back can restore the pre-Google page from the back-forward
    // cache, while mobile OAuth may return from an external tab. Clear the
    // preserved loading state whenever this login page becomes active again.
    const makeGoogleAvailable = () => setGoogleLoading(false);
    const makeGoogleAvailableWhenVisible = () => {
      if (document.visibilityState === "visible") makeGoogleAvailable();
    };
    window.addEventListener("pageshow", makeGoogleAvailable);
    window.addEventListener("focus", makeGoogleAvailable);
    document.addEventListener("visibilitychange", makeGoogleAvailableWhenVisible);
    return () => {
      window.removeEventListener("pageshow", makeGoogleAvailable);
      window.removeEventListener("focus", makeGoogleAvailable);
      document.removeEventListener("visibilitychange", makeGoogleAvailableWhenVisible);
    };
  }, []);

  function startGoogleLogin() {
    if (!googleStatus.enabled || googleLoading) return;
    setGoogleError("");
    setGoogleLoading(true);
    const params = new URLSearchParams({ return_to: "/dashboard" });
    if (googleStatus.tenant?.slug) params.set("tenant_slug", googleStatus.tenant.slug);
    try {
      window.location.assign(`${API_BASE_URL}/auth/google/start?${params}`);
    } catch {
      setGoogleLoading(false);
      setGoogleError("Your browser could not open Google sign-in. Check pop-up or navigation restrictions, then try again.");
    }
  }

  async function submit(e) {
    e.preventDefault();
    if (requestInFlight.current) return;
    requestInFlight.current = true; setLoading(true);
    try {
      if (challenge) { await verifyOtp(challenge.challenge_id, otp); navigate("/dashboard"); }
      else {
        const result = await login(form.email, form.password, loginType, googleStatus.tenant?.slug || tenantSlug.trim().toLowerCase());
        if (result.otp_required) { setChallenge(result); setResendIn(result.resend_in || 0); setToast({ type: "success", message: `OTP sent to ${result.destination_hint || result.phone_hint}` }); }
        else navigate("/dashboard");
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
    requestInFlight.current = true; setLoading(true);
    try {
      const result = await resendOtp(challenge.challenge_id);
      setChallenge(result); setResendIn(result.resend_in || 0); setOtp(""); setToast({ type: "success", message: "A new OTP was sent." });
    } catch (error) {
      const data = error.response?.data;
      if (data?.challenge_id) { setChallenge(data); setResendIn(data.resend_in || 0); }
      const message = error.code === "ECONNABORTED" ? "The backend did not respond in time. Confirm it is running on port 5002, then try again." : data?.message || "Unable to resend OTP.";
      setToast({ type: "error", message });
    } finally { requestInFlight.current = false; setLoading(false); }
  }

  function backToLogin() { setChallenge(null); setOtp(""); setResendIn(0); setToast(null); setForm((current) => ({ ...current, password: "" })); setShowPassword(false); }
  function chooseLoginType(type) { setLoginType(type); setForm({ email: "", password: "" }); setShowPassword(false); setCredentialsEditable(false); }

  return <div className="login-page login-redesign">
    <header className="login-topbar"><Link to="/" aria-label="DigiDARA AI Powered CRM home"><Brand /></Link><nav><Link className="login-home-link" to="/"><IconArrowLeft size={17} /> Back to home</Link><span className="login-topbar-rule" /><button className="login-theme" type="button" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}><span><IconSun size={15} /></span><span><IconMoon size={15} /></span><i className={theme === "dark" ? "dark" : "light"} /></button></nav></header>
    <main className="login-stage">
      <section className="login-showcase" aria-label="DigiDARA AI Powered CRM overview"><OrbitArtwork /><div className="showcase-copy"><i /><h1>Your CRM is ready<br /><em>when you are.</em></h1><p>AI-powered conversations and follow-ups working together to move your business forward.</p></div><div className="preview-stage"><ChatPreview /><FollowupPreview /><FeatureTag className="chat-label" icon={<IconMessageChatbot size={20} />} title="AI Chatbot">Get instant answers<br />for your customers.</FeatureTag><FeatureTag className="followup-label" icon={<IconChartBar size={21} />} title="AI Follow-ups">Get suggested next actions<br />and the best time to reach out.</FeatureTag></div><div className="showcase-features"><FeatureTag className="purple" icon={<IconMessageChatbot size={18} />} title="AI-Powered Chat">Turn conversations<br />into opportunities.</FeatureTag><FeatureTag className="gold" icon={<IconChartBar size={19} />} title="Smart Follow-ups">Never miss<br />your next step.</FeatureTag><FeatureTag className="green" icon={<IconUsers size={20} />} title="All in One CRM">Leads, campaigns<br />and conversations together.</FeatureTag></div></section>
      <section className="login-form-panel"><form onSubmit={submit} className={`login-card${challenge ? " otp-card" : ""}`} autoComplete="off"><Brand /><div className="login-card-heading"><h2>{challenge ? "Verify your login" : "Welcome back"}</h2><p>{challenge ? `Enter the 6-digit OTP sent to your ${challenge.delivery_channel === "email" ? "email address" : "WhatsApp number"} ${challenge.destination_hint || challenge.phone_hint}.` : "Log in to your workspace and continue where you left off."}</p></div>
        {challenge ? <><label>One-time password<div className="login-input-wrap"><IconShieldCheck size={19} /><input className="otp-input" inputMode="numeric" autoComplete="one-time-code" maxLength={6} pattern="[0-9]{6}" value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))} required autoFocus /></div></label><Button disabled={loading || otp.length !== 6}>{loading ? "Verifying..." : <><span>Verify and sign in</span><IconArrowRight size={18} /></>}</Button><div className="otp-actions"><button type="button" onClick={backToLogin}>Back to login</button><button type="button" onClick={resend} disabled={loading || resendIn > 0}>{resendIn > 0 ? `Resend in ${resendIn}s` : "Resend OTP"}</button></div></> : <>
          <button className="google-signin" type="button" onClick={startGoogleLogin} disabled={!googleStatus.enabled || googleLoading} aria-describedby={googleError ? "google-login-error" : undefined}><GoogleIcon />{googleLoading ? "Opening Google..." : googleStatus.enabled ? "Continue with Google" : "Google sign-in unavailable"}</button>{googleError && <p id="google-login-error" className="google-auth-error" role="alert">{googleError}</p>}<div className="login-separator"><span>or use your CRM credentials</span></div>
          <div className="seg" aria-label="Login type"><button type="button" aria-pressed={loginType === "admin"} onClick={() => chooseLoginType("admin")}><IconShieldCheck size={17} /> Admin Login</button><button type="button" aria-pressed={loginType === "staff"} onClick={() => chooseLoginType("staff")}><IconUser size={17} /> Staff Login</button></div>
          <label>Email or login ID<div className="login-input-wrap"><IconMail size={19} /><input autoComplete="off" readOnly={!credentialsEditable} value={form.email} onFocus={() => setCredentialsEditable(true)} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="you@company.com or your-login-id" required /></div></label>
          <label className="login-password-field">Password<div className="password-input login-input-wrap"><IconLock size={19} /><input type={showPassword ? "text" : "password"} autoComplete="new-password" readOnly={!credentialsEditable} value={form.password} onFocus={() => setCredentialsEditable(true)} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="Enter your password" required /><button type="button" onClick={() => setShowPassword((visible) => !visible)} aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword} title={showPassword ? "Hide password" : "Show password"}>{showPassword ? <IconEyeOff size={20} /> : <IconEye size={20} />}</button></div></label>
          <Button disabled={loading}>{loading ? "Sending OTP..." : <><span>Continue securely</span><IconArrowRight size={18} /></>}</Button><div className="signup-prompt">New company? <Link to="/signup">Create a workspace</Link></div>
        </>}
      </form></section>
    </main><Toast toast={toast} />
  </div>;
}
