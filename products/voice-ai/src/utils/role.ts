// BUG-003: the backend supports two roles, `admin` and `agent`, but every
// admin page (dashboard, analytics, billing, settings, calling number,
// playground, knowledge bases) calls admin-only endpoints and answers an agent
// with 403. The client now knows the role, sends agents to a page they can use,
// and hides what they cannot. Server-side enforcement is unchanged.
//
// Only an explicit "agent" is restricted: a missing/unknown role keeps today's
// behaviour so nobody is locked out of pages the server would still allow.

export const AGENT_HOME = "/customers";

export function currentRoleCode(): string {
  try {
    const user = JSON.parse(localStorage.getItem("digidara-user") || "{}") as { role_code?: string };
    return String(user.role_code || "").toLowerCase();
  } catch {
    return "";
  }
}

export function isAgent(): boolean {
  return currentRoleCode() === "agent";
}

/** The platform super-admin account: it can open only the Platform admin pages. */
export const PLATFORM_HOME = "/platform";

export function isPlatformOnly(): boolean {
  return currentRoleCode() === "platform_admin";
}

/** Where a signed-in user lands after login. */
export function homeFor(roleCode?: string): string {
  const role = (roleCode ?? currentRoleCode()).toLowerCase();
  if (role === "platform_admin") return PLATFORM_HOME;
  if (role === "agent") return AGENT_HOME;
  return "/dashboard";
}
