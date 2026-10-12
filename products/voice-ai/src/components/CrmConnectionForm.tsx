import { FormEvent, useState } from "react";
import toast from "react-hot-toast";
import { getErrorMessage } from "../api/client";
import { useConnectCrm, useCrmConnection, useDisconnectCrm } from "../api/integrations";
import { Badge } from "./ui/Badge";
import { Button } from "./ui/Button";

/** One-time manual link to a DigiDARA CRM workspace. Linking never sends
 *  leads by itself -- they move only when "Sync Voice AI" is clicked in CRM. */
export function CrmConnectionForm() {
  const connection = useCrmConnection();
  const connect = useConnectCrm();
  const disconnect = useDisconnectCrm();
  const [code, setCode] = useState("");
  const status = connection.data;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      const result = await connect.mutateAsync(code.trim());
      setCode("");
      toast.success(`Connected to ${result.crm_workspace_name || "CRM"}.`);
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  async function handleDisconnect() {
    if (!window.confirm("Disconnect from CRM? Your Voice AI leads stay here until you connect again.")) return;
    try {
      await disconnect.mutateAsync();
      toast.success("Disconnected from CRM.");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  if (connection.isLoading) return <p className="text-sm text-slate-500">Checking connection…</p>;
  if (connection.isError) return <p className="text-sm text-red-600">{getErrorMessage(connection.error)}</p>;

  if (status?.connected) {
    return (
      <div className="space-y-3">
        <Badge tone="green">Connected</Badge>
        <p className="text-sm text-slate-500">
          Linked to <strong>{status.crm_workspace_name || "your CRM workspace"}</strong>. Leads are sent only when
          someone clicks <strong>Sync Voice AI</strong> on the CRM Leads page.
        </p>
        <Button type="button" variant="secondary" onClick={handleDisconnect} disabled={disconnect.isPending}>
          {disconnect.isPending ? "Disconnecting…" : "Disconnect"}
        </Button>
      </div>
    );
  }

  return (
    <form className="space-y-3" onSubmit={handleSubmit}>
      <Badge tone="gray">Not connected</Badge>
      <p className="text-sm text-slate-500">
        In DigiDARA CRM, open Settings → Connected Products and generate a connect code. Paste it here to link
        this workspace once.
      </p>
      <label>
        <span className="label">Connect code</span>
        <input
          className="field"
          value={code}
          onChange={(event) => setCode(event.target.value.toUpperCase())}
          placeholder="ABCD-EFGH-JKLM"
          autoComplete="off"
        />
      </label>
      <Button disabled={connect.isPending || !code.trim()}>{connect.isPending ? "Connecting…" : "Connect"}</Button>
    </form>
  );
}
