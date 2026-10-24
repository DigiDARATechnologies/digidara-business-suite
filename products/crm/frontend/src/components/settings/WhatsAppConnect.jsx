import { useEffect, useRef, useState } from "react";
import { IconBrandWhatsapp } from "@tabler/icons-react";
import api from "../../api/client";
import Button from "../UI/Button.jsx";
import { launchWhatsAppSignup, loadMetaSdk } from "../../lib/whatsappSignup.js";
import "./WhatsAppConnect.css";

export default function WhatsAppConnect({ state, canConnect, onConnected }) {
  const [session, setSession] = useState(null);
  const [busy, setBusy] = useState(false);
  const [preparing, setPreparing] = useState(true);
  const [error, setError] = useState("");
  const mounted = useRef(false);
  const controller = useRef(null);
  const prepare = async () => {
    setPreparing(true);
    try {
      const {data} = await api.post("/settings/whatsapp/signup-session");
      await loadMetaSdk(data.app_id, data.version);
      if (mounted.current) setSession({...data, expiresAt:Date.now()+data.expires_in*1000});
    } catch {
      if (mounted.current) { setSession(null); setError("Guided WhatsApp setup is not available right now. Please try again or use Advanced setup."); }
    } finally { if (mounted.current) setPreparing(false); }
  };
  useEffect(() => {
    mounted.current = true;
    if (canConnect) prepare(); else setPreparing(false);
    return () => { mounted.current = false; controller.current?.abort(); };
  }, [canConnect]); // eslint-disable-line react-hooks/exhaustive-deps

  const connect = async () => {
    setError("");
    if (!session || session.expiresAt <= Date.now()) { await prepare(); return; }
    setBusy(true);
    controller.current = new AbortController();
    try {
      // SDK is prepared before the click; FB.login runs synchronously in the
      // user gesture, so browsers can open its popup.
      const result = await launchWhatsAppSignup(session.config_id, controller.current.signal);
      const {data} = await api.post("/settings/whatsapp/connect", {...result, session:session.session});
      if (mounted.current) onConnected(data);
    } catch (error) {
      if (mounted.current) setError(error.response?.data?.message || error.message || "Could not connect WhatsApp. Please try again.");
    } finally {
      if (mounted.current) { setBusy(false); setSession(null); await prepare(); }
    }
  };
  return <div className="whatsapp-guided-connect">
    <p>Connect your business number securely with Meta. No access tokens or account IDs to copy.</p>
    {state?.display_phone_number && <div className="whatsapp-connected-number"><strong>{state.business_name || "Your business number"}</strong><span>{state.display_phone_number}</span></div>}
    {canConnect ? <Button type="button" disabled={busy || preparing} onClick={connect}><IconBrandWhatsapp size={18} />{busy ? "Finishing WhatsApp setup..." : preparing ? "Preparing connection..." : session ? state?.configured ? "Reconnect WhatsApp" : "Connect WhatsApp" : "Prepare WhatsApp connection"}</Button> : <small>Ask a workspace administrator to connect WhatsApp.</small>}
    {error && <p role="alert">{error}</p>}
    <small>Select your business and number in Meta, approve access, then return here. New numbers may require verification.</small>
  </div>;
}
