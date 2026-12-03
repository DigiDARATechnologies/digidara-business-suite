import { useEffect, useRef, useState } from "react";
import api from "../../api/client";
import Button from "../UI/Button.jsx";
import "./lead-call.css";

const labels = { preparing: "Preparing call", ringing_staff: "Ringing Assigned Staff", ringing_lead: "Ringing Lead", connected: "Connected", ending: "Ending call", completed: "Completed", busy: "Busy", no_answer: "No answer", failed: "Failed", canceled: "Canceled" };

export function useLeadCall(leadId, userId) {
  const [call, setCall] = useState(null);
  const [checking, setChecking] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [failures, setFailures] = useState(0);
  const [leave, setLeave] = useState(false);
  const current = useRef(null);
  const storageKey = `crm-active-call-${userId}`;
  useEffect(() => {
    if (!leadId) return undefined;
    let stopped = false;
    let timer;
    const abort = new AbortController();
    current.current = null;
    setCall(null); setChecking(true); setFailures(0); setLeave(false); setError("");
    const poll = async () => {
      try {
        const polledId = current.current;
        const { data } = await api.get(polledId ? `/leads/${leadId}/calls/${polledId}` : `/leads/${leadId}/calls/active`, { signal: abort.signal });
        if (stopped) return;
        if (current.current !== polledId) { timer = setTimeout(poll, 100); return; }
        const next = polledId ? data : data.call;
        current.current = next?.id || null;
        setCall(next); setFailures(0); setChecking(false); setError("");
        if (next?.active) sessionStorage.setItem(storageKey, String(leadId));
        else if (sessionStorage.getItem(storageKey) === String(leadId)) sessionStorage.removeItem(storageKey);
      } catch {
        if (stopped) return;
        setChecking(false); setFailures((n) => n + 1);
        setError("Call status cannot be confirmed. Recheck with Plivo; closing this view does not end the call.");
      }
      if (!stopped) timer = setTimeout(poll, 3000);
    };
    poll();
    return () => { stopped = true; abort.abort(); clearTimeout(timer); };
  }, [leadId, storageKey]);

  const start = async () => {
    if (sending || checking || call?.active) return;
    setSending(true); setLeave(false); setError("");
    sessionStorage.setItem(storageKey, String(leadId));
    try {
      const { data } = await api.post(`/leads/${leadId}/calls`, null, { headers: { "Idempotency-Key": crypto.randomUUID() } });
      current.current = data.id; setCall(data);
    } catch (e) {
      setError(e.response?.data?.message || "Request status is unknown. Recheck status before trying again.");
      if (!e.response) setFailures(1);
    } finally { setSending(false); }
  };
  const action = async (name) => {
    if (!call) return;
    setSending(true);
    try {
      const { data } = await api.post(`/leads/${leadId}/calls/${call.id}/${name}`);
      setCall(data); setError("");
    } catch (e) { setError(e.response?.data?.message || "Could not confirm the action. Recheck status."); }
    finally { setSending(false); }
  };
  return { call, checking, sending, error, failures, start, action, storageKey,
    locked: !leave && (checking || sending || call?.active || failures > 0),
    allowLeave: () => setLeave(true) };
}

export function LeadCallPanel({ control, canCall, showStart = true }) {
  const { call, checking, sending, error, failures, start, action, allowLeave } = control;
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (!call?.active || !call.connected_at) return undefined;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [call?.active, call?.connected_at]);
  const duration = call?.active && call.connected_at ? Math.max(0, Math.floor((now - Date.parse(call.connected_at)) / 1000)) : call?.duration_seconds;
  return <section className="call-panel" aria-label="Lead call" aria-live="polite">
    {showStart && canCall && !call?.active && <Button onClick={start} disabled={sending || checking || failures > 0}>Call Lead</Button>}
    {checking && <p>Checking for an active call…</p>}
    {call && <><strong>{labels[call.status] || "Status unconfirmed"}</strong><p>{call.staff_name} → {call.lead_name}</p>
      {call.connected_at && <p>Connected duration: {duration || 0}s</p>}
      {call.message && <p>{call.message}</p>}
      {call.active && canCall && <><Button disabled={sending} onClick={() => action("end")}>End Call</Button> <Button disabled={sending} onClick={() => action("reconcile")}>Recheck status</Button></>}
    </>}
    {error && <p role="alert">{error}</p>}
    {(failures >= 7 || (call?.active && call.message)) && <Button onClick={allowLeave}>Allow closing this view — call may still be active</Button>}
  </section>;
}

export function LeadCallCard({ call, canCall, onRefresh }) {
  const [audio, setAudio] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  useEffect(() => () => { if (audio) URL.revokeObjectURL(audio); }, [audio]);
  const listen = async () => {
    setLoading(true); setError("");
    try {
      const { data } = await api.get(`/leads/${call.lead_id}/calls/${call.id}/recording`, { responseType: "blob" });
      setAudio(URL.createObjectURL(data));
    } catch { setError("Recording could not be loaded. Check your access and retry."); }
    finally { setLoading(false); }
  };
  const retry = async () => {
    try { await api.post(`/leads/${call.lead_id}/calls/${call.id}/retry-analysis`); onRefresh(); }
    catch { setError("Analysis could not be retried."); }
  };
  const analysis = call.analysis;
  return <article className="call-timeline-card">
    <strong>{call.connected_at ? `Called by ${call.staff_name}` : `Call attempted by ${call.staff_name}`}{call.provider === "tely" ? " via Tely" : ""} — {labels[call.status] || call.status}</strong>
    <p>{new Date(call.created_at).toLocaleString()} · {call.duration_seconds || 0}s</p>
    {call.initiator_id !== call.staff_id && <p>Initiated by {call.initiator_name}</p>}
    <p>Recording: {call.recording_status}. AI analysis: {call.processing_status.replaceAll("_", " ")}.</p>
    {analysis && <><p>{analysis.summary}</p>{Object.entries(analysis).filter(([key]) => key !== "summary").map(([key, value]) => <p key={key}><strong>{key.replaceAll("_", " ")}: </strong>{Array.isArray(value) ? value.join("; ") || "Not established" : value || "Not established"}</p>)}</>}
    {call.transcript && <details><summary>{call.provider === "tely" ? "Call transcript (from Tely)" : "Original-language transcript (speaker mapping unverified)"}</summary><p style={{ whiteSpace: "pre-wrap" }}>{call.transcript}</p></details>}
    {call.recording_status === "ready" && !audio && <Button onClick={listen} disabled={loading}>{loading ? "Loading recording…" : "Listen to Recording"}</Button>}
    {audio && <audio controls preload="metadata" src={audio} aria-label="Call recording" />}
    {canCall && call.processing_status === "failed" && <Button onClick={retry}>Retry AI analysis</Button>}
    {error && <p role="alert">{error}</p>}
  </article>;
}
