"use client";
import { useEffect, useState } from "react";
import LeadWebhookView from "./LeadWebhookView";
import { Button, Card, Input, Label } from "../../components/ui";
type Connection = { connected: boolean; crm_workspace_name?: string | null };
async function requestConnection(token: string, method = "GET", code?: string, signal?: AbortSignal): Promise<Connection> {
  const base = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
  const response = await fetch(`${base}/api/crm-connection`, { method, signal,
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: code !== undefined ? JSON.stringify({ code }) : undefined,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Could not reach CRM.");
  if (typeof data.connected !== "boolean") throw new Error("Invalid CRM connection response.");
  return data;
}
export default function CrmConnectionView({ token, role }: { token: string | null; role?: string }) {
  const [connection, setConnection] = useState<Connection | null>(null);
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const owner = role === "owner" || role === "admin";
  useEffect(() => {
    if (!token || !owner) return;
    const controller = new AbortController();
    requestConnection(token, "GET", undefined, controller.signal).then(setConnection).catch((e: Error) => {
      if (!controller.signal.aborted) setError(e.message);
    });
    return () => controller.abort();
  }, [token, owner]);
  async function act(method: "POST" | "DELETE" | "GET") {
    if (!token || !owner) return;
    if (method === "DELETE" && !window.confirm("Disconnect CRM? Leads will stop syncing until you reconnect.")) return;
    setBusy(true); setError("");
    try { setConnection(await requestConnection(token, method, method === "POST" ? code.trim() : undefined)); setCode(""); }
    catch (e) { setError(e instanceof Error ? e.message : "Connection failed."); }
    finally { setBusy(false); }
  }
  return <><Card className="p-6">
    <h2 className="text-xl font-semibold">DigiDARA CRM connection</h2>
    <p className="mt-2 text-sm text-slate-600">Connect once using the code from CRM Settings - Connected Products - Automation. Leads move only when you click Sync Automation in CRM.</p>
    {!owner ? <p className="mt-4">Only the workspace owner can manage this connection.</p> : <>
      {error && <p className="mt-4 text-red-600" role="alert">{error}</p>}
      {connection?.connected ? <>
        <p className="my-4" role="status">Connected to {connection.crm_workspace_name || "your CRM workspace"}.</p>
        <Button type="button" variant="secondary" disabled={busy} onClick={() => act("DELETE")}>Disconnect</Button>
      </> : <div className="mt-4 space-y-3">
        <Label htmlFor="crm-connect-code">One-time connect code</Label>
        <Input id="crm-connect-code" value={code} maxLength={64} autoComplete="off" spellCheck={false} onChange={(e) => setCode(e.target.value)} placeholder="Paste the code from CRM" />
        <Button type="button" disabled={busy || !code.trim()} onClick={() => act("POST")}>{busy ? "Connecting..." : "Connect CRM"}</Button>
      </div>}
      <Button type="button" className="ml-3 mt-3" variant="ghost" disabled={busy} onClick={() => act("GET")}>Refresh status</Button>
    </>}
  </Card><LeadWebhookView token={token} role={role} /></>;
}
