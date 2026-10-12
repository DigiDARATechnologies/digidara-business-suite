import { Save } from "lucide-react";
import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { API_BASE_STORAGE_KEY, api, getApiBaseUrl, getErrorMessage } from "../api/client";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import "./Settings.css";

export function Settings() {
  const [apiBase, setApiBase] = useState(getApiBaseUrl());

  function save() {
    localStorage.setItem(API_BASE_STORAGE_KEY, apiBase.replace(/\/$/, ""));
    toast.success("API base URL saved.");
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="text-2xl font-extrabold">Settings</h1>
          <p className="text-sm text-slate-500">Configure local dashboard preferences.</p>
        </div>
      </div>
      <section className="settings-grid">
        <Card>
          <h2 className="text-lg font-bold">API connection</h2>
          <label className="mt-4 block">
            <span className="label">Base URL</span>
            <input className="field" value={apiBase} onChange={(event) => setApiBase(event.target.value)} />
          </label>
          <Button className="mt-4" onClick={save}>
            <Save size={16} />
            Save
          </Button>
        </Card>
        <AssistantAccessCard />
        <Card>
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold">Billing</h2>
            <span className="coming-soon">Coming soon</span>
          </div>
          <p className="mt-3 text-sm text-slate-500">Plan usage, invoices, and calling credits will appear here.</p>
        </Card>
        <Card>
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold">Team</h2>
            <span className="coming-soon">Coming soon</span>
          </div>
          <p className="mt-3 text-sm text-slate-500">Invite agents, set roles, and manage workspace access.</p>
        </Card>
      </section>
    </>
  );
}

/** Admins choose which other roles see customer details in the Ask DigiDara assistant. */
export function AssistantAccessCard() {
  const [roles, setRoles] = useState<string[]>([]);
  const [configurable, setConfigurable] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.get("/assistant/settings")
      .then(({ data }) => { setRoles(data.personal_data_roles || []); setConfigurable(data.configurable_roles || []); })
      .catch(() => {});
  }, []);

  async function toggle(role: string, allowed: boolean) {
    const next = allowed ? [...roles, role] : roles.filter((r) => r !== role);
    setSaving(true);
    try {
      const { data } = await api.put("/assistant/settings", { personal_data_roles: next });
      setRoles(data.personal_data_roles || []);
      toast.success("Assistant access updated");
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <h2 className="text-lg font-bold">Ask DigiDara assistant</h2>
      <p className="mt-2 text-sm text-slate-500">
        The assistant is read-only. Admins always see customer names, phone numbers, call summaries and transcripts in its answers;
        choose whether other roles can too. Without access they get counts and stats only.
      </p>
      <AssistantAccessOptions roles={roles} configurable={configurable} saving={saving} toggle={toggle} />
    </Card>
  );
}

/** Settings > AI assistant: the same controls without the card chrome. */
export function AssistantAccessSettings() {
  const [roles, setRoles] = useState<string[]>([]);
  const [configurable, setConfigurable] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.get("/assistant/settings")
      .then(({ data }) => { setRoles(data.personal_data_roles || []); setConfigurable(data.configurable_roles || []); })
      .catch(() => {});
  }, []);

  async function toggle(role: string, allowed: boolean) {
    const next = allowed ? [...roles, role] : roles.filter((r) => r !== role);
    setSaving(true);
    try {
      const { data } = await api.put("/assistant/settings", { personal_data_roles: next });
      setRoles(data.personal_data_roles || []);
      toast.success("Assistant access updated");
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return <AssistantAccessOptions roles={roles} configurable={configurable} saving={saving} toggle={toggle} />;
}

function AssistantAccessOptions({ roles, configurable, saving, toggle }: {
  roles: string[]; configurable: string[]; saving: boolean; toggle: (role: string, allowed: boolean) => void;
}) {
  return (
      <div className="mt-3 space-y-2">
        {configurable.map((role) => (
          <label key={role} className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={roles.includes(role)} disabled={saving} onChange={(e) => toggle(role, e.target.checked)} />
            <span>Allow <b>{role}</b> users to see customer details</span>
          </label>
        ))}
        {!configurable.length && <p className="text-sm text-slate-500">No other roles to configure.</p>}
      </div>
  );
}
