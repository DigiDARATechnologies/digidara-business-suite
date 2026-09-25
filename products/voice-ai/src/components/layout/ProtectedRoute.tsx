import { Navigate, Outlet } from "react-router-dom";
import { AGENT_HOME, isAgent } from "../../utils/role";

export function ProtectedRoute() {
  const token=localStorage.getItem("digidara-token")||"";
  // Reject the retired mock `local-session` value; authenticated API routes
  // require a signed three-part server token.
  return token.split(".").length===3 ? <Outlet /> : <Navigate to="/login" replace />;
}

/** Pages whose API is admin-only: an agent is sent to their home page instead of an error screen. */
export function AdminRoute() {
  return isAgent() ? <Navigate to={AGENT_HOME} replace /> : <Outlet />;
}
