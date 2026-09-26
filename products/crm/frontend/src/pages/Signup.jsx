import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import api from "../api/client.js";
import Button from "../components/UI/Button.jsx";
import Toast from "../components/UI/Toast.jsx";
import { useAuth } from "../context/AuthContext.jsx";

const ERRORS = {
  google_cancelled: "Google sign-up was cancelled.",
  google_auth_failed: "Google could not verify this sign-up. Please try again.",
  google_unavailable: "Google sign-up is not configured yet.",
  google_account_exists: "This Google account already belongs to a CRM workspace. Use its sign-in link instead.",
};

export default function Signup() {
  const [companyName, setCompanyName] = useState("");
  const [enabled, setEnabled] = useState(false);
  const [availabilityMessage, setAvailabilityMessage] = useState("Checking Google workspace sign-up...");
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState(null);
  const [params, setParams] = useSearchParams();
  const { user, loading: authLoading } = useAuth();
  const navigate = useNavigate();

  useEffect(() => { if (!authLoading && user) navigate("/dashboard", { replace: true }); }, [authLoading, user, navigate]);
  useEffect(() => {
    api.get("/auth/google/signup/status")
      .then(({ data }) => {
        setEnabled(Boolean(data.enabled));
        setAvailabilityMessage(data.enabled ? "" : "Google workspace sign-up is not enabled. Check the backend Google settings and restart it.");
      })
      .catch((error) => {
        setEnabled(false);
        setAvailabilityMessage(error.response?.status === 404
          ? "This backend does not have Google workspace sign-up. Start the backend from the crm_latest worktree."
          : "Cannot check Google workspace sign-up. Check that the matching backend is running.");
      });
  }, []);
  useEffect(() => {
    const error = params.get("auth_error");
    if (!error) return;
    setToast({ type: "error", message: ERRORS[error] || ERRORS.google_auth_failed });
    const clean = new URLSearchParams(params);
    clean.delete("auth_error");
    setParams(clean, { replace: true });
  }, [params, setParams]);

  async function submit(event) {
    event.preventDefault();
    if (loading || !enabled) return;
    setLoading(true);
    try {
      const { data } = await api.post("/auth/google/signup/start", { company_name: companyName.trim() });
      window.location.assign(data.authorization_url);
    } catch (error) {
      setToast({ type: "error", message: error.response?.data?.message || "Could not start Google sign-up." });
      setLoading(false);
    }
  }

  return <div className="login-page">
    <section>
      <div className="login-mark company-logo"><img src={`${import.meta.env.BASE_URL}assets/digidara-company-logo.png`} alt="Digidara Technologies" /></div>
      <h1>Create your CRM workspace</h1>
      <p>Your company gets its own clean, isolated workspace in DigiDARA CRM.</p>
      <span>Lead and customer management</span>
      <span>Tasks, campaigns and reporting</span>
      <span>Invite your staff after sign-up</span>
    </section>
    <form className="login-card" onSubmit={submit}>
      <small>NEW WORKSPACE</small>
      <h2>Sign up with Google</h2>
      <p>The Google account you choose becomes the first administrator of this company workspace.</p>
      <label>Company name<input value={companyName} onChange={(event) => setCompanyName(event.target.value)} minLength={2} maxLength={120} required autoComplete="organization" placeholder="Your company name" /></label>
      <Button disabled={!enabled || loading}>{loading ? "Opening Google..." : "Create workspace with Google"}</Button>
      {!enabled && <p role="status">{availabilityMessage}</p>}
      <p className="auth-switch">Already invited? <Link to="/login">Sign in to your workspace</Link></p>
    </form>
    <Toast toast={toast} />
  </div>;
}
