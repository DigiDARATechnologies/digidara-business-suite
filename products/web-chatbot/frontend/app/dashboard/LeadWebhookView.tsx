"use client";
import { useEffect, useState } from "react";
import { Button, Card, Input, Label } from "../../components/ui";

type Delivery = { id: string; event: string; status: string; attempts: number; http_status?: number; error?: string };
type Settings = { configured: boolean; url: string; auto_send: boolean; signing_secret?: string; deliveries?: Delivery[] };
const groups = ["hot", "warm", "cold", "unrated", "not_chatted"];

export default function LeadWebhookView({ token, role }: { token: string | null; role?: string }) {
  const [value, setValue] = useState<Settings>({ configured: false, url: "", auto_send: true });
  const [secret, setSecret] = useState("");
  const [tiers, setTiers] = useState(groups);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const allowed = role === "owner" || role === "admin";
  async function request(path = "", method = "GET", body?: unknown, signal?: AbortSignal): Promise<Settings & { queued?: number; delivered?: number }> {
    const base = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
    const response = await fetch(`${base}/api/lead-webhook${path}`, { method, signal,
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body) });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Could not update lead webhook.");
    return data;
  }
  useEffect(() => {
    if (!allowed || !token) return;
    const controller = new AbortController();
    request("", "GET", undefined, controller.signal).then(setValue).catch(e => {
      if (!controller.signal.aborted) setNotice(e.message);
    });
    return () => controller.abort();
    // The request uses the current session and this effect reloads when it changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [allowed, token]);
  async function act(path: string, method: string, body?: unknown) {
    if (busy) return;
    if ((method === "DELETE" || path === "/rotate-secret") && !window.confirm(
      method === "DELETE" ? "Remove the webhook and cancel pending deliveries?" : "Rotate the secret? Update your receiver before sending more events.")) return;
    setBusy(true); setNotice("");
    try {
      const result = await request(path, method, body);
      if (result.signing_secret) setSecret(result.signing_secret);
      if (method === "DELETE") setSecret("");
      setValue(await request());
      setNotice(path === "/send" ? `${result.queued ?? 0} new events queued; ${result.delivered ?? 0} delivered now. Remaining events retry in the background.` :
        path === "/test" ? "Test processed. Check delivery history below." : "Webhook settings updated.");
    } catch (e) { setNotice(e instanceof Error ? e.message : "Request failed."); }
    finally { setBusy(false); }
  }
  if (!allowed) return null;
  return <Card className="mt-6 p-6">
    <h2 className="text-xl font-semibold">Lead webhook</h2>
    <p className="mt-2 text-sm text-slate-600">Send leads to another CRM or to Zapier, Make or n8n using its HTTPS webhook URL. This works independently of your BizDARA CRM connection.</p>
    <form className="mt-4 space-y-3" onSubmit={e => { e.preventDefault(); void act("", "PUT", { url: value.url, auto_send: value.auto_send }); }}>
      <Label htmlFor="lead-webhook-url">Webhook URL</Label>
      <Input id="lead-webhook-url" type="url" required maxLength={2048} placeholder="https://hooks.zapier.com/hooks/catch/..." value={value.url} onChange={e => setValue({ ...value, url: e.target.value })} />
      <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={value.auto_send} onChange={e => setValue({ ...value, auto_send: e.target.checked })} />Automatically send new leads and conversation-summary updates after setup.</label>
      <Button type="submit" disabled={busy || !value.url.trim()}>Save webhook</Button>
    </form>
    {secret && <div className="mt-4 rounded border p-3" role="status"><b>Signing secret — shown only now</b><code className="my-2 block break-all select-all">{secret}</code><p className="text-sm">Save it securely in your receiver. Verify X-DigiDARA-Signature using HMAC-SHA256 of timestamp + "." + raw request body.</p><Button variant="ghost" type="button" onClick={() => setSecret("")}>Hide secret</Button></div>}
    {value.configured && <>
      <div className="mt-4 flex flex-wrap gap-3">
        <Button disabled={busy} variant="secondary" onClick={() => act("/test", "POST")}>Send test</Button>
        <Button disabled={busy} variant="ghost" onClick={() => act("/rotate-secret", "POST")}>Rotate secret</Button>
        <Button disabled={busy} variant="ghost" onClick={() => act("", "DELETE")}>Remove webhook</Button>
      </div>
      <fieldset className="mt-5"><legend className="font-semibold">Send existing leads</legend><p className="text-sm text-slate-600">Choose lead groups. Each request queues up to 100 unsent leads.</p><div className="my-3 flex flex-wrap gap-4">{groups.map(t => <label key={t} className="flex gap-2 text-sm"><input type="checkbox" checked={tiers.includes(t)} onChange={e => setTiers(e.target.checked ? [...tiers, t] : tiers.filter(v => v !== t))} />{t.replace("_", " ")}</label>)}</div><Button disabled={busy || !tiers.length} onClick={() => act("/send", "POST", { tiers })}>Send now</Button></fieldset>
      <div className="mt-5 flex items-center justify-between"><h3 className="font-semibold">Recent deliveries</h3><Button disabled={busy} variant="ghost" onClick={() => act("", "GET")}>Refresh</Button></div>
      <div className="mt-2 space-y-2">{value.deliveries?.length ? value.deliveries.map(d => <div className="rounded border p-3 text-sm" key={d.id}><b>{d.event.split(":")[0]}</b> — {d.status} · {d.attempts} attempt(s){d.http_status ? ` · HTTP ${d.http_status}` : ""}{d.error && <p>{d.error}</p>}</div>) : <p className="text-sm text-slate-600">No deliveries yet.</p>}</div>
    </>}
    {notice && <p className="mt-4 text-sm" role="status">{notice}</p>}
  </Card>;
}
