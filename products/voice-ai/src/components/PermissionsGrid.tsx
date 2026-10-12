import { useEffect, useMemo, useState } from "react";
import toast from "react-hot-toast";
import { getErrorMessage } from "../api/client";
import {
  PermissionGrid,
  useResetAgentPermissions,
  usePermissionConfiguration,
  useSaveAgentPermissions,
} from "../api/permissions";
import { Badge } from "./ui/Badge";
import { Button } from "./ui/Button";

/** Settings > Permissions: what the Agent role can see and do (Admin always has everything). */
export function PermissionsGrid() {
  const config = usePermissionConfiguration();
  const save = useSaveAgentPermissions();
  const reset = useResetAgentPermissions();
  const [role, setRole] = useState("agent");
  const [draft, setDraft] = useState<PermissionGrid>({});

  useEffect(() => {
    if (config.data) setDraft(config.data.permissions.agent);
  }, [config.data]);

  const saved = config.data?.permissions.agent;
  const dirty = useMemo(() => JSON.stringify(saved) !== JSON.stringify(draft), [saved, draft]);

  if (config.isLoading) return <p className="text-sm text-slate-500">Loading permissions…</p>;
  if (config.isError || !config.data) return <p className="text-sm text-red-600">{getErrorMessage(config.error)}</p>;

  const { pages, action_labels: labels, roles } = config.data;
  const isAdmin = role === "admin";
  const grid = isAdmin ? config.data.permissions.admin : draft;
  const visiblePages = pages.filter((page) => grid[page.key]?.[page.actions[0]]).length;

  function toggle(page: string, action: string, checked: boolean) {
    setDraft((old) => {
      const actions = { ...old[page] };
      if (action === "view") {
        Object.keys(actions).forEach((key) => { actions[key] = checked ? actions[key] : false; });
        actions.view = checked;
      } else {
        actions[action] = checked;
        if (checked && "view" in actions) actions.view = true;
      }
      return { ...old, [page]: actions };
    });
  }

  async function handleSave() {
    try {
      await save.mutateAsync(draft);
      toast.success("Agent permissions saved.");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  async function handleReset() {
    if (!window.confirm("Reset Agent permissions to the defaults?")) return;
    try {
      await reset.mutateAsync();
      toast.success("Agent permissions reset to defaults.");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  return (
    <div className="space-y-4">
      <div className="permissions-toolbar">
        <div className="permissions-roles" role="tablist" aria-label="Role">
          {roles.map((item) => (
            <button key={item.key} type="button" role="tab" aria-selected={role === item.key} className={role === item.key ? "active" : ""} onClick={() => setRole(item.key)}>
              {item.label}
            </button>
          ))}
        </div>
        <span className="text-sm text-slate-500">{visiblePages} of {pages.length} pages visible</span>
      </div>

      {isAdmin ? (
        <p className="text-sm text-slate-500">Admins always have full access, including Team, Billing, Calling Number, Integrations and Settings. This can't be changed.</p>
      ) : (
        <p className="text-sm text-slate-500">Choose what Agents can see and do. Turning off <strong>View</strong> hides the page and its actions. Team, Billing, Calling Number, Integrations and Settings are always admin-only.</p>
      )}

      <div className="permissions-table-wrap">
        <table className="permissions-table">
          <thead>
            <tr><th>Page</th><th>Access</th></tr>
          </thead>
          <tbody>
            {pages.map((page) => (
              <tr key={page.key} className={grid[page.key]?.[page.actions[0]] ? "" : "is-off"}>
                <td>
                  <strong>{page.label}</strong>
                  <small>{page.description}</small>
                </td>
                <td>
                  <div className="permissions-actions">
                    {page.actions.map((action) => (
                      <label key={action} className={grid[page.key]?.[action] ? "on" : ""}>
                        <input
                          type="checkbox"
                          checked={Boolean(grid[page.key]?.[action])}
                          disabled={isAdmin || save.isPending}
                          onChange={(e) => toggle(page.key, action, e.target.checked)}
                        />
                        {labels[action] || action}
                      </label>
                    ))}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {!isAdmin && (
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" disabled={!dirty || save.isPending} onClick={handleSave}>{save.isPending ? "Saving…" : "Save permissions"}</Button>
          <Button type="button" variant="secondary" disabled={!dirty} onClick={() => saved && setDraft(saved)}>Discard changes</Button>
          <Button type="button" variant="ghost" disabled={reset.isPending} onClick={handleReset}>Reset to defaults</Button>
          {dirty && <Badge tone="amber">Unsaved changes</Badge>}
        </div>
      )}
    </div>
  );
}
