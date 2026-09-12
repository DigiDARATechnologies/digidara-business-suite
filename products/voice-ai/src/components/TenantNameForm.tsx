import { FormEvent, useState } from "react";
import toast from "react-hot-toast";
import { updateTenantName } from "../api/auth";
import { getErrorMessage } from "../api/client";
import { Button } from "./ui/Button";

function currentTenantName(): string {
  try {
    const user = JSON.parse(localStorage.getItem("digidara-user") || "{}") as { tenant_name?: string };
    return user.tenant_name || "";
  } catch {
    return "";
  }
}

export function TenantNameForm() {
  const [name, setName] = useState(currentTenantName());
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed.length < 2) {
      toast.error("Enter a name with at least 2 characters.");
      return;
    }
    setSaving(true);
    try {
      const result = await updateTenantName(trimmed);
      const user = JSON.parse(localStorage.getItem("digidara-user") || "{}");
      localStorage.setItem(
        "digidara-user",
        JSON.stringify({ ...user, tenant_name: result.tenant_name }),
      );
      toast.success("Organization name updated — your AI will use it on the next call.");
      window.location.reload();
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="space-y-3" onSubmit={handleSubmit}>
      <p className="text-sm text-slate-500">
        This is your business name as customers hear it — your AI agent introduces itself with this name at
        the start of every call.
      </p>
      <label>
        <span className="label">Organization name</span>
        <input className="field" value={name} onChange={(event) => setName(event.target.value)} maxLength={180} />
      </label>
      <Button disabled={saving}>{saving ? "Saving…" : "Save name"}</Button>
    </form>
  );
}
