import { useState } from "react";
import { IconEye, IconEyeOff, IconLock, IconShieldLock } from "@tabler/icons-react";
import api from "../../api/client";
import Button from "../UI/Button.jsx";
import Card from "../UI/Card.jsx";
import { saveUnlock } from "../../utils/superAdminSession.js";

/** Second login that opens the Super Admin console for 30 minutes. */
export default function SuperAdminLock({ configured, minutes, onUnlocked, notice }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (event) => {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/super-admin/unlock", { username, password });
      saveUnlock(data.token, data.expires_in);
      setPassword("");
      onUnlocked();
    } catch (err) {
      setError(err.response?.data?.message || "Could not check the Super Admin login. Try again.");
    } finally {
      setBusy(false);
    }
  };

  return <div className="super-admin-lock">
    <Card className="super-admin-lock-card">
      <div className="super-admin-lock-icon"><IconShieldLock size={30} /></div>
      <span className="super-admin-lock-eyebrow">DIGIDARA INTERNAL</span>
      <h2>Super Admin login</h2>
      <p>Tenant details and payments are protected by a separate Super Admin username and password, in addition to the company login.</p>
      {notice && <p className="super-admin-lock-notice" role="status">{notice}</p>}
      {configured ? <form onSubmit={submit}>
        <label className="field"><span>Super Admin username</span>
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="off" autoCapitalize="off" spellCheck={false} required autoFocus />
        </label>
        <label className="field password-field"><span>Super Admin password</span>
          <input type={show ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="off" required />
          <button type="button" onClick={() => setShow((value) => !value)} aria-label={show ? "Hide password" : "Show password"}>{show ? <IconEyeOff size={18} /> : <IconEye size={18} />}</button>
        </label>
        {error && <p className="error-text" role="alert">{error}</p>}
        <Button disabled={busy}><IconLock size={17} /> {busy ? "Checking..." : "Unlock Super Admin"}</Button>
        <small>Stays open for {minutes} minutes, until you click Lock, or until this tab is closed. Every attempt is logged.</small>
      </form> : <p className="super-admin-lock-notice" role="alert">The Super Admin login is not set up on the server yet. Ask the server administrator to run <code>scripts/set_super_admin_password.py</code> and add the result to the backend <code>.env</code> file.</p>}
    </Card>
  </div>;
}
