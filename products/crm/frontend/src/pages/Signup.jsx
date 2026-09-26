import { useEffect, useState } from "react";
import { IconMoon, IconSun } from "@tabler/icons-react";
import { Link, useSearchParams } from "react-router-dom";
import api from "../api/client.js";
import Toast from "../components/UI/Toast.jsx";

const ERRORS = {
  google_cancelled: "Google signup was cancelled.",
  google_unavailable: "Google workspace signup is currently unavailable.",
  google_auth_failed: "Google could not verify this signup. Please try again.",
  google_signup_conflict: "This signup could not be completed. Please try again.",
};

function GoogleIcon() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" width="19" height="19"><path fill="#4285F4" d="M21.6 12.2c0-.7-.1-1.5-.2-2.2H12v4.3h5.4a4.7 4.7 0 0 1-2 3v2.8h3.5c2-1.9 3.2-4.6 3.2-7.9Z" /><path fill="#34A853" d="M12 22c2.9 0 5.3-.9 7-2.6l-3.5-2.8c-1 .7-2.2 1-3.5 1-2.7 0-5-1.8-5.9-4.3H2.5v2.8A10.6 10.6 0 0 0 12 22Z" /><path fill="#FBBC05" d="M6.1 13.3a6.4 6.4 0 0 1 0-4.1V6.4H2.5a10.4 10.4 0 0 0 0 9.7l3.6-2.8Z" /><path fill="#EA4335" d="M12 4.9c1.6 0 3 .5 4.1 1.6l3.1-3A10.3 10.3 0 0 0 2.5 6.3l3.6 2.8c.9-2.5 3.2-4.2 5.9-4.2Z" /></svg>;
}

export default function Signup() {
  const [theme, setTheme] = useState(() => localStorage.getItem("crm_theme") || "light");
  const [organizationName, setOrganizationName] = useState("");
  const [enabled, setEnabled] = useState(false);
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState(null);
  const [searchParams, setSearchParams] = useSearchParams();

  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("crm_theme", theme); }, [theme]);
  useEffect(() => {
    api.get("/auth/google/signup/status")
      .then(({ data }) => setEnabled(Boolean(data.enabled)))
      .catch(() => setEnabled(false));
  }, []);
  useEffect(() => {
    const error = searchParams.get("auth_error");
    if (!error) return;
    setToast({ type: "error", message: ERRORS[error] || ERRORS.google_auth_failed });
    const clean = new URLSearchParams(searchParams);
    clean.delete("auth_error");
    setSearchParams(clean, { replace: true });
  }, [searchParams, setSearchParams]);

  async function submit(event) {
    event.preventDefault();
    if (!enabled || loading) return;
    setLoading(true);
    try {
      const { data } = await api.post("/auth/google/signup/start", { organization_name: organizationName });
      window.location.assign(data.authorization_url);
    } catch (error) {
      setToast({ type: "error", message: error.response?.data?.message || "Unable to start Google signup." });
      setLoading(false);
    }
  }

  return <div className="login-page">
    <button className="login-theme" type="button" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>{theme === "dark" ? <IconSun size={18} /> : <IconMoon size={18} />}{theme === "dark" ? "Light" : "Dark"}</button>
    <section><div className="login-mark company-logo"><img src={`${import.meta.env.BASE_URL}assets/digidara-company-logo.png`} alt="Digidara Technologies" /></div><h1>Create your CRM workspace</h1><p>Start with a private company dashboard and invite your staff when you are ready.</p>{["Isolated company data", "Google-secured administrator", "Fresh dashboard for your team", "Tenant-specific staff access"].map((item) => <span key={item}>{item}</span>)}</section>
    <form onSubmit={submit} className="login-card" autoComplete="off">
      <small>NEW WORKSPACE</small><h2>Sign up with Google</h2>
      <p>Your Google account becomes the first administrator of this company workspace.</p>
      <label>Company name<input autoComplete="organization" value={organizationName} onChange={(event) => setOrganizationName(event.target.value)} minLength={2} maxLength={150} placeholder="Viyan Technologies" required autoFocus /></label>
      <button className="google-signin" type="submit" disabled={!enabled || loading}><GoogleIcon />{loading ? "Opening Google..." : enabled ? "Create workspace with Google" : "Google signup unavailable"}</button>
      <span className="workspace-help">Only you can access the new workspace initially. Add staff later using their exact Google email addresses.</span>
      <div className="signup-prompt">Already have a workspace? <Link to="/login">Sign in</Link></div>
    </form><Toast toast={toast} />
  </div>;
}
