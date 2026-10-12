import { Navigate, Outlet } from "react-router-dom";
import { allows, useMyPermissions } from "../../api/permissions";
import { isAgent } from "../../utils/role";

/** Agents reach a page only when Settings > Permissions allows it; admins always do. */
export function PermissionRoute({ page, action = "view" }: { page: string; action?: string }) {
  const me = useMyPermissions();
  if (!isAgent()) return <Outlet />;
  if (me.isLoading) return null;
  if (allows(me.data?.permissions, page, action)) return <Outlet />;
  const home = [
    ["customers", "/customers"], ["calls", "/calls"], ["leads", "/leads"], ["campaigns", "/campaigns"],
    ["bulk_calling", "/bulk-calling"], ["dashboard", "/dashboard"], ["analytics", "/analytics"],
  ].find(([key]) => allows(me.data?.permissions, key));
  return home ? <Navigate to={home[1]} replace /> : (
    <div className="panel empty-state"><p>You don't have access to any pages yet.</p><small>Ask an admin to grant access in Settings &gt; Permissions.</small></div>
  );
}
