import { FormEvent, useState } from "react";
import toast from "react-hot-toast";
import { getErrorMessage } from "../api/client";
import {
  WebhookTier,
  useRemoveWebhook,
  useRotateWebhookSecret,
  useSaveWebhook,
  useSendWebhookNow,
  useTestWebhook,
  useWebhook,
} from "../api/integrations";
import { Badge } from "./ui/Badge";
import { Button } from "./ui/Button";

const TIERS: { key: WebhookTier; label: string }[] = [
  { key: "hot", label: "Hot" },
  { key: "warm", label: "Warm" },
  { key: "cold", label: "Cold" },
  { key: "unrated", label: "Unrated" },
  { key: "not_called", label: "Not called yet" },
];

/** Outgoing lead webhook: send Voice AI leads to any other CRM, Zapier, Make or n8n. */
export function WebhookForm() {
  const webhook = useWebhook();
  const save = useSaveWebhook();
  const rotate = useRotateWebhookSecret();
  const remove = useRemoveWebhook();
  const test = useTestWebhook();
  const sendNow = useSendWebhookNow();
  const [url, setUrl] = useState("");
  const [autoSend, setAutoSend] = useState(true);
  const [editing, setEditing] = useState(false);
  const [newSecret, setNewSecret] = useState<string | null>(null);
  const [tiers, setTiers] = useState<Record<WebhookTier, boolean>>({ hot: true, warm: true, cold: true, unrated: true, not_called: false });
  const data = webhook.data;

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      const result = await save.mutateAsync({ url: url.trim(), auto_send: autoSend });
      if (result.secret) setNewSecret(result.secret);
      setEditing(false);
      toast.success("Webhook saved.");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  async function run<T>(action: () => Promise<T>, done: (result: T) => void) {
    try {
      done(await action());
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  if (webhook.isLoading) return <p className="text-sm text-slate-500">Loading webhook…</p>;
  if (webhook.isError) return <p className="text-sm text-red-600">{getErrorMessage(webhook.error)}</p>;

  if (!data?.configured || editing) {
    return (
      <form className="space-y-3" onSubmit={handleSave}>
        <p className="text-sm text-slate-500">
          Send your Voice AI leads to another CRM (Zoho, HubSpot…) or to Zapier, Make or n8n. Paste the HTTPS
          webhook URL they give you.
        </p>
        <label>
          <span className="label">Webhook URL</span>
          <input className="field" type="url" value={url || (editing ? data?.url || "" : "")} onChange={(e) => setUrl(e.target.value)} placeholder="https://hooks.zapier.com/hooks/catch/…" required />
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={autoSend} onChange={(e) => setAutoSend(e.target.checked)} />
          Send each lead automatically when its call finishes
        </label>
        <div className="flex gap-2">
          <Button disabled={save.isPending}>{save.isPending ? "Saving…" : "Save webhook"}</Button>
          {editing && <Button type="button" variant="secondary" onClick={() => setEditing(false)}>Cancel</Button>}
        </div>
      </form>
    );
  }

  const waiting = data.waiting;
  const chosen = TIERS.filter((tier) => tiers[tier.key]).map((tier) => tier.key);
  const selected = chosen.reduce((sum, key) => sum + (waiting?.[key] || 0), 0);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="green">Active</Badge>
        <Badge tone={data.auto_send ? "blue" : "gray"}>{data.auto_send ? "Automatic" : "Manual only"}</Badge>
      </div>
      <p className="break-all text-sm text-slate-500">
        Sending to <strong>{data.url}</strong> · signing secret {data.secret_hint}
      </p>

      {newSecret && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          <p><strong>Copy your signing secret now</strong> — it won't be shown again.</p>
          <code className="mt-2 block break-all">{newSecret}</code>
          <div className="mt-2 flex gap-2">
            <Button type="button" variant="secondary" onClick={() => navigator.clipboard.writeText(newSecret).then(() => toast.success("Secret copied."))}>Copy</Button>
            <Button type="button" variant="ghost" onClick={() => setNewSecret(null)}>Done</Button>
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="secondary" disabled={test.isPending} onClick={() => run(() => test.mutateAsync(), (r) => (r.ok ? toast.success(`Test delivered (HTTP ${r.status_code}).`) : toast.error(`Test failed: ${r.error}`)))}>
          {test.isPending ? "Sending test…" : "Send test"}
        </Button>
        <Button type="button" variant="secondary" disabled={save.isPending} onClick={() => run(() => save.mutateAsync({ url: data.url || "", auto_send: !data.auto_send }), () => toast.success(data.auto_send ? "Automatic sending turned off." : "Automatic sending turned on."))}>
          {data.auto_send ? "Turn off automatic" : "Turn on automatic"}
        </Button>
        <Button type="button" variant="ghost" onClick={() => { setUrl(data.url || ""); setAutoSend(Boolean(data.auto_send)); setEditing(true); }}>Change URL</Button>
        <Button type="button" variant="ghost" disabled={rotate.isPending} onClick={() => window.confirm("Generate a new signing secret? The old one stops working immediately.") && run(() => rotate.mutateAsync(), (r) => { setNewSecret(r.secret || null); toast.success("New secret generated."); })}>New secret</Button>
        <Button type="button" variant="ghost" disabled={remove.isPending} onClick={() => window.confirm("Remove this webhook? Leads stop being sent to it.") && run(() => remove.mutateAsync(), () => toast.success("Webhook removed."))}>Remove</Button>
      </div>

      <div className="space-y-2 border-t border-slate-200 pt-3">
        <h3 className="text-sm font-bold">Send now</h3>
        <p className="text-xs text-slate-500">Leads not yet sent to this webhook. Leads you leave out stay waiting.</p>
        <div className="grid grid-cols-2 gap-2 text-sm">
          {TIERS.map((tier) => (
            <label key={tier.key} className="flex items-center gap-2">
              <input type="checkbox" checked={tiers[tier.key]} onChange={(e) => setTiers((old) => ({ ...old, [tier.key]: e.target.checked }))} />
              {tier.label} <strong>({waiting?.[tier.key] || 0})</strong>
            </label>
          ))}
        </div>
        <Button type="button" disabled={!selected || sendNow.isPending} onClick={() => run(() => sendNow.mutateAsync(chosen), (r) => toast.success(`Sent ${r.delivered} lead${r.delivered === 1 ? "" : "s"}${r.remaining ? ` · ${r.remaining} still waiting (or failed — see log)` : ""}.`))}>
          {sendNow.isPending ? "Sending…" : selected ? `Send ${selected} lead${selected === 1 ? "" : "s"}` : "Nothing selected to send"}
        </Button>
      </div>

      <div className="space-y-2 border-t border-slate-200 pt-3">
        <h3 className="text-sm font-bold">Recent deliveries</h3>
        {!data.deliveries?.length && <p className="text-xs text-slate-500">Nothing sent yet. Use “Send test” to check your setup.</p>}
        <ul className="space-y-1 text-xs">
          {data.deliveries?.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center gap-2">
              <Badge tone={item.status === "delivered" ? "green" : item.status === "failed" ? "amber" : "red"}>
                {item.status === "gave_up" ? "Gave up" : item.status === "failed" ? "Retrying" : "Delivered"}
              </Badge>
              <span>{item.lead_name || item.event}</span>
              <span className="text-slate-500">{item.at ? new Date(item.at).toLocaleString() : ""}</span>
              {item.response_code && <span className="text-slate-500">HTTP {item.response_code}</span>}
              {item.error && <span className="text-red-600">{item.error}</span>}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
