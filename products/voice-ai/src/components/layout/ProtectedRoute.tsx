import { Navigate, Outlet } from "react-router-dom";
import { AGENT_HOME, PLATFORM_HOME, isAgent, isPlatformOnly } from "../../utils/role";

export function ProtectedRoute() {
  const token=localStorage.getItem("digidara-token")||"";
  // Reject the retired mock `local-session` value; authenticated API routes
  // require a signed three-part server token.
  return token.split(".").length===3 ? <Outlet /> : <Navigate to="/login" replace />;
}

/** Workspace screens: the platform super-admin has no workspace, so it is sent to Platform admin. */
export function WorkspaceRoute() {
  return isPlatformOnly() ? <Navigate to={PLATFORM_HOME} replace /> : <Outlet />;
}

/** Pages whose API is admin-only: an agent is sent to their home page instead of an error screen. */
export function AdminRoute() {
  return isAgent() ? <Navigate to={AGENT_HOME} replace /> : <Outlet />;
}
