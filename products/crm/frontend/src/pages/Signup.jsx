import { useEffect, useState } from "react";
import { PASSWORD_HINT, PASSWORD_MIN_LENGTH, passwordPolicyError } from "../utils/passwordPolicy.js";
import {
  IconArrowRight, IconBell, IconChartBar, IconCheck, IconColumns3, IconEye,
  IconEyeOff, IconFileDescription, IconLayoutDashboard, IconMoon, IconSearch,
  IconShieldCheck, IconSparkles, IconSun, IconUsers,
} from "@tabler/icons-react";
import { Link, useSearchParams } from "react-router-dom";
import api from "../api/client.js";
import Toast from "../components/UI/Toast.jsx";
import PhoneInput from "../components/shared/PhoneInput.jsx";
import "../styles/signup.css";

const ERRORS = {
  google_cancelled: "You cancelled Google signup. No workspace was created, and you can try again.",
  google_unavailable: "Google workspace signup is not configured or is temporarily unavailable. You can still create the account with email.",
  google_auth_failed: "Google could not verify this signup. The request may have expired or been interrupted. Please try again.",
  google_signup_conflict: "A workspace or account already uses these Google details, so signup was stopped to prevent a duplicate. Sign in instead or contact support.",
  account_already_exists: "This Google email is already registered. Sign in instead, or ask your administrator if you need different access.",
};

const previewColumns = [
  { name: "New", count: 12, tone: "blue", leads: [["Ananya Rao", "GenAI Course"], ["Rohan Mehta", "AI Internship"]] },
  { name: "Contacted", count: 8, tone: "gold", leads: [["Kavya Nair", "AI Consulting"], ["Vikram Shah", "Python Full Stack"]] },
  { name: "Qualified", count: 6, tone: "violet", leads: [["Maya Studios", "AI Product"], ["Aarav Gupta", "Website Project"]] },
  { name: "Won", count: 4, tone: "green", leads: [["Nisha Kapoor", "ML Course"], ["Zenith Labs", "AI Training"]] },
];

function GoogleIcon() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20"><path fill="#4285F4" d="M21.6 12.2c0-.7-.1-1.5-.2-2.2H12v4.3h5.4a4.7 4.7 0 0 1-2 3v2.8h3.5c2-1.9 3.2-4.6 3.2-7.9Z" /><path fill="#34A853" d="M12 22c2.9 0 5.3-.9 7-2.6l-3.5-2.8c-1 .7-2.2 1-3.5 1-2.7 0-5-1.8-5.9-4.3H2.5v2.8A10.6 10.6 0 0 0 12 22Z" /><path fill="#FBBC05" d="M6.1 13.3a6.4 6.4 0 0 1 0-4.1V6.4H2.5a10.4 10.4 0 0 0 0 9.7l3.6-2.8Z" /><path fill="#EA4335" d="M12 4.9c1.6 0 3 .5 4.1 1.6l3.1-3A10.3 10.3 0 0 0 2.5 6.3l3.6 2.8c.9-2.5 3.2-4.2 5.9-4.2Z" /></svg>;
}

function SignupBrand() {
  return <Link className="signup-brand" to="/" aria-label="BizDARA CRM home"><img src={`${import.meta.env.BASE_URL}assets/bizdara-logo.png`} alt="BizDARA" /></Link>;
}

function PipelineArtwork() {
  return <div className="signup-product-window" aria-label="DigiDARA AI Powered CRM lead pipeline preview">
    <header><div className="signup-mini-brand"><img src={`${import.meta.env.BASE_URL}assets/bizdara-logo.png`} alt="BizDARA" /></div><div className="signup-preview-search"><IconSearch size={13} /><span>Search leads, contacts or companies...</span></div><IconBell size={16} /><b className="signup-avatar">PS</b></header>
    <div className="signup-preview-body">
      <aside><span><IconLayoutDashboard size={14} />Dashboard</span><span className="active"><IconColumns3 size={14} />Leads</span><span><IconUsers size={14} />Customers</span><span><IconChartBar size={14} />Reports</span></aside>
      <main><div className="signup-preview-title"><div><small>LEADS</small><strong>Your pipeline</strong></div><button type="button" tabIndex="-1">+ Add lead</button></div><div className="signup-preview-board">
        {previewColumns.map((column) => <section className={`signup-preview-column ${column.tone}`} key={column.name}><header><strong>{column.name}</strong><b>{column.count}</b></header>{column.leads.map(([name, interest], index) => <article key={name}><div><span>{name.charAt(0)}</span><strong>{name}</strong><b>•••</b></div><small>{interest}</small><footer><em>{index === 0 ? "Hot" : "Warm"}</em><time>{index + 1}d ago</time></footer></article>)}</section>)}
      </div></main>
    </div>
  </div>;
}

export default function Signup() {
  const [signupOpen, setSignupOpen] = useState(null);
  useEffect(() => { api.get("/public/support").then(({data}) => setSignupOpen(data.signup_open !== false)).catch(() => setSignupOpen(false)); }, []);
  const [theme, setTheme] = useState(() => localStorage.getItem("crm_theme") || "light");
  const [form, setForm] = useState({ organization_name: "", full_name: "", email: "", phone: "", password: "", password_confirmation: "", accepted_terms: false });
  const [googleEnabled, setGoogleEnabled] = useState(false);
  const [busy, setBusy] = useState("");
  const [googleError, setGoogleError] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmation, setShowConfirmation] = useState(false);
  const [toast, setToast] = useState(null);
  const [searchParams, setSearchParams] = useSearchParams();

  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("crm_theme", theme); }, [theme]);
  useEffect(() => {
    api.get("/auth/google/signup/status").then(({ data }) => {
      setGoogleEnabled(Boolean(data.enabled));
      if (!data.enabled) setGoogleError((current) => current || ERRORS.google_unavailable);
    }).catch(() => {
      setGoogleEnabled(false);
      setGoogleError((current) => current || "The CRM server could not check Google signup availability. Check your connection or continue with email.");
    });
  }, []);
  useEffect(() => {
    const error = searchParams.get("auth_error");
    if (!error) return;
    setGoogleError(ERRORS[error] || ERRORS.google_auth_failed);
    const clean = new URLSearchParams(searchParams);
    clean.delete("auth_error");
    setSearchParams(clean, { replace: true });
  }, [searchParams, setSearchParams]);
  useEffect(() => {
    const makeGoogleAvailable = () => setBusy((current) => current === "google" ? "" : current);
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

  const setField = (key, value) => setForm((current) => ({ ...current, [key]: value }));

  async function startGoogleSignup() {
    if (!googleEnabled || busy) return;
    setGoogleError("");
    if (form.organization_name.trim().length < 2) {
      setGoogleError("Enter your company name before continuing with Google.");
      return;
    }
    if (!form.accepted_terms) {
      setGoogleError("Accept the Terms of Service and Privacy Policy before continuing with Google.");
      return;
    }
    setBusy("google");
    try {
      const { data } = await api.post("/auth/google/signup/start", { organization_name: form.organization_name, accepted_terms: true });
      window.location.assign(data.authorization_url);
    } catch (error) {
      setGoogleError(error.response?.data?.message || "Google signup could not be started because the server did not respond. Please try again.");
      setBusy("");
    }
  }

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    const policyError = passwordPolicyError(form.password);
    if (policyError) {
      setToast({ type: "error", message: policyError });
      return;
    }
    if (form.password !== form.password_confirmation) {
      setToast({ type: "error", message: "Passwords do not match." });
      return;
    }
    setBusy("email");
    try {
      await api.post("/auth/signup", form);
      window.location.assign("/account/verify");
    } catch (error) {
      setToast({ type: "error", message: error.response?.data?.message || "Unable to create your workspace." });
      setBusy("");
    }
  }

  if (signupOpen === null) return <div className="boot">Loading signup...</div>;
  if (!signupOpen) return <main className="account-public"><h1>Workspace signup is not open yet</h1><p>Please contact support for workspace access.</p><Link to="/support">Contact support</Link> · <Link to="/login">Sign in</Link></main>;
  return <div className="signup-page-v2">
    <button className="signup-theme-toggle" type="button" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label={`Use ${theme === "dark" ? "light" : "dark"} theme`}>{theme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}</button>
    <section className="signup-showcase">
      <div className="signup-aurora aurora-one" /><div className="signup-aurora aurora-two" /><div className="signup-dot-field" /><span className="signup-gold-line line-one" /><span className="signup-gold-line line-two" />
      <SignupBrand />
      <div className="signup-message"><span className="signup-kicker"><IconSparkles size={15} /> BUILT FOR FOCUSED TEAMS</span><h1>Build a CRM that<br /><span>fits your business.</span></h1><p>Create your workspace, organize every lead and give your team a clear view of what needs attention next.</p></div>
      <div className="signup-benefits"><article><span><IconFileDescription size={23} /></span><div><strong>Complete lead context</strong><small>Keep the right details together.</small></div></article><article><span><IconColumns3 size={23} /></span><div><strong>Visual pipeline</strong><small>Move every opportunity forward.</small></div></article><article><span><IconChartBar size={23} /></span><div><strong>Live CRM insight</strong><small>See performance as it changes.</small></div></article></div>
      <div className="signup-artwork-wrap"><PipelineArtwork /><div className="signup-ai-float"><span><IconSparkles size={16} /></span><div><strong>CRM AI is ready</strong><small>Ask about leads, customers and tasks</small></div><i /></div></div>
    </section>

    <main className="signup-form-panel">
      <form onSubmit={submit} className="signup-workspace-card signup-account-card" autoComplete="off">
        <div className="signup-form-mark"><img src={`${import.meta.env.BASE_URL}assets/bizdara-logo.png`} alt="BizDARA" /></div>
        <span className="signup-step">YOUR PRIVATE CRM WORKSPACE</span><h2>Create your account</h2><p>Set up your DigiDARA AI Powered CRM account and company workspace.</p>
        <label className="signup-company-field"><span>Company name</span><div><input autoComplete="organization" value={form.organization_name} onChange={(event) => setField("organization_name", event.target.value)} minLength={2} maxLength={150} placeholder="e.g. Acme Technologies" required autoFocus /><IconCheck size={18} className={form.organization_name.trim().length >= 2 ? "valid" : ""} /></div></label>
        <button className="signup-google-alternative" type="button" onClick={startGoogleSignup} disabled={!googleEnabled || Boolean(busy)} aria-describedby={googleError ? "google-signup-error" : undefined}><GoogleIcon /><span>{busy === "google" ? "Opening Google..." : googleEnabled ? "Continue with Google" : "Google signup unavailable"}</span></button>
        {googleError && <p id="google-signup-error" className="google-auth-error" role="alert">{googleError}</p>}
        <div className="signup-separator"><span>or continue with email</span></div>
        <div className="signup-field-grid">
          <label className="signup-company-field"><span>Full name</span><div><input autoComplete="name" value={form.full_name} onChange={(event) => setField("full_name", event.target.value)} minLength={2} maxLength={150} placeholder="e.g. Priya Sharma" required /></div></label>
          <label className="signup-company-field"><span>Email address</span><div><input type="email" autoComplete="email" value={form.email} onChange={(event) => setField("email", event.target.value)} maxLength={190} placeholder="you@company.com" required /></div></label>
          <label className="signup-company-field"><span>Mobile number</span><PhoneInput value={form.phone} onChange={(value) => setField("phone", value)} placeholder="98765 43210" required /></label>
          <label className="signup-company-field"><span>Password</span><div><input type={showPassword ? "text" : "password"} autoComplete="new-password" value={form.password} onChange={(event) => setField("password", event.target.value)} minLength={PASSWORD_MIN_LENGTH} maxLength={128} placeholder="Create a strong password" title={PASSWORD_HINT} required /><button type="button" className="signup-password-toggle" onClick={() => setShowPassword((value) => !value)} aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? <IconEyeOff size={18} /> : <IconEye size={18} />}</button></div></label>
          <label className="signup-company-field"><span>Re-enter password</span><div><input type={showConfirmation ? "text" : "password"} autoComplete="new-password" value={form.password_confirmation} onChange={(event) => setField("password_confirmation", event.target.value)} minLength={PASSWORD_MIN_LENGTH} maxLength={128} placeholder="Re-enter your password" required /><button type="button" className="signup-password-toggle" onClick={() => setShowConfirmation((value) => !value)} aria-label={showConfirmation ? "Hide password confirmation" : "Show password confirmation"}>{showConfirmation ? <IconEyeOff size={18} /> : <IconEye size={18} />}</button></div></label>
        </div>
        <label className="signup-consent"><input type="checkbox" checked={form.accepted_terms} onChange={(event) => setField("accepted_terms", event.target.checked)} required /><span>I have read and agree to the DigiDARA AI Powered CRM <Link to="/terms" target="_blank" rel="noopener noreferrer">Terms of Service</Link> and <Link to="/privacy" target="_blank" rel="noopener noreferrer">Privacy Policy</Link>, and consent to the collection and use of my account data.</span></label>
        <button className="signup-google-button" type="submit" disabled={Boolean(busy) || !form.accepted_terms}><span>{busy === "email" ? "Creating workspace..." : "Create account"}</span><IconArrowRight size={19} /></button>
        <div className="signup-safe-note"><IconShieldCheck size={16} /><span>Your company data stays isolated in its own workspace. Invite staff only when you are ready.</span></div>
        <div className="signup-login-link"><span>Already have a workspace?</span><Link to="/login">Log in <IconArrowRight size={15} /></Link></div>
        <Link className="signup-back-home" to="/">← Back to DigiDARA AI Powered CRM</Link>
      </form>
      <footer>Your password is stored only as a secure one-way hash. Password confirmation is checked but never saved.</footer>
    </main>
    <Toast toast={toast} />
  </div>;
}
