import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import api, {
  clearSession,
  refreshFailureEndsSession,
  refreshSession,
  sessionIsIdle,
  SESSION_IDLE_TIMEOUT_MS,
  SESSION_EVENT_KEY,
  SESSION_LAST_ACTIVITY_KEY,
  SESSION_LAST_RENEWAL_KEY,
  SESSION_RENEW_INTERVAL_MS,
} from "../api/client";

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);
export const CRM_TENANT_SLUG_KEY = "crm_tenant_slug";
const PERMISSION_SYNC_INTERVAL_MS = 10_000;

function rememberTenant(user) {
  if (user?.tenant?.slug) localStorage.setItem(CRM_TENANT_SLUG_KEY, user.tenant.slug);
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [subscription, setSubscription] = useState(null);
  const [planLoading, setPlanLoading] = useState(true);
  const userSyncRef = useRef(null);
  const planSyncRef = useRef(null);

  const refreshCurrentUser = useCallback(() => {
    if (userSyncRef.current) return userSyncRef.current;
    userSyncRef.current = api.get("/auth/me").then(({ data }) => {
      setUser(data);
      rememberTenant(data);
      return data;
    }).finally(() => {
      userSyncRef.current = null;
    });
    return userSyncRef.current;
  }, []);

  const refreshSubscription = useCallback(() => {
    if (planSyncRef.current) return planSyncRef.current;
    planSyncRef.current = api.get("/billing/subscription").then(({ data }) => {
      setSubscription(data);
      return data;
    }).finally(() => {
      planSyncRef.current = null;
    });
    return planSyncRef.current;
  }, []);

  useEffect(() => {
    refreshCurrentUser().then(() => {
      const now = Date.now();
      if (!Number(localStorage.getItem(SESSION_LAST_ACTIVITY_KEY))) {
        localStorage.setItem(SESSION_LAST_ACTIVITY_KEY, String(now));
      }
      if (!Number(localStorage.getItem(SESSION_LAST_RENEWAL_KEY))) {
        localStorage.setItem(SESSION_LAST_RENEWAL_KEY, String(now));
      }
    }).catch(() => logout()).finally(() => setLoading(false));
  }, [refreshCurrentUser]);

  useEffect(() => {
    if (!user?.id) {
      setSubscription(null);
      setPlanLoading(false);
      return;
    }
    setPlanLoading(true);
    refreshSubscription().catch(() => setSubscription(null)).finally(() => setPlanLoading(false));
  }, [user?.id, user?.tenant?.id, refreshSubscription]);

  useEffect(() => {
    if (!user?.id) return undefined;
    const sync = () => {
      refreshCurrentUser().catch(() => {});
      refreshSubscription().catch(() => {});
    };
    const onVisible = () => { if (document.visibilityState === "visible") sync(); };
    window.addEventListener("focus", sync);
    window.addEventListener("crm:permissions-invalidated", sync);
    document.addEventListener("visibilitychange", onVisible);
    const timer = window.setInterval(sync, PERMISSION_SYNC_INTERVAL_MS);
    return () => {
      window.removeEventListener("focus", sync);
      window.removeEventListener("crm:permissions-invalidated", sync);
      document.removeEventListener("visibilitychange", onVisible);
      window.clearInterval(timer);
    };
  }, [user?.id, refreshCurrentUser, refreshSubscription]);

  useEffect(() => {
    if (!user) return undefined;

    let activityWriteAt = 0;
    let stopped = false;

    const expireSession = ({ notifyServer = true, broadcast = true } = {}) => {
      if (stopped) return;
      if (notifyServer) api.post("/auth/logout").catch(() => {});
      clearSession({ broadcast });
      setUser(null);
      setLoading(false);
    };

    const recordActivity = () => {
      const now = Date.now();
      // Check the old timestamp before recording the new event. Returning to
      // an idle tab after 30 minutes must log in again, not revive the session.
      if (sessionIsIdle(now)) {
        expireSession();
        return;
      }
      if (now - activityWriteAt >= 10_000) {
        localStorage.setItem(SESSION_LAST_ACTIVITY_KEY, String(now));
        activityWriteAt = now;
      }
      const lastRenewal = Number(localStorage.getItem(SESSION_LAST_RENEWAL_KEY)) || 0;
      if (now - lastRenewal >= SESSION_RENEW_INTERVAL_MS) {
        refreshSession().catch((error) => {
          if (refreshFailureEndsSession(error)) expireSession();
        });
      }
    };

    const checkIdle = () => {
      if (sessionIsIdle()) expireSession();
    };

    const renewActiveSession = () => {
      if (sessionIsIdle()) {
        expireSession();
        return;
      }
      const lastRenewal = Number(localStorage.getItem(SESSION_LAST_RENEWAL_KEY)) || 0;
      if (Date.now() - lastRenewal >= SESSION_RENEW_INTERVAL_MS) {
        refreshSession().catch((error) => {
          // Do not log out an active user because of a brief network/server
          // interruption. Confirmed invalid refresh sessions still sign out.
          if (refreshFailureEndsSession(error)) expireSession();
        });
      }
    };

    const onFocus = () => {
      checkIdle();
      renewActiveSession();
    };

    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") onFocus();
    };

    const onStorage = (event) => {
      if (event.key === SESSION_EVENT_KEY && event.newValue?.startsWith("logout:")) {
        expireSession({ notifyServer: false, broadcast: false });
      }
    };

    const activityEvents = ["pointerdown", "pointermove", "keydown", "scroll", "touchstart"];
    activityEvents.forEach((event) => window.addEventListener(event, recordActivity, { passive: true }));
    window.addEventListener("focus", onFocus);
    window.addEventListener("storage", onStorage);
    document.addEventListener("visibilitychange", onVisibilityChange);
    const idleTimer = window.setInterval(checkIdle, Math.min(30_000, SESSION_IDLE_TIMEOUT_MS));
    const renewalTimer = window.setInterval(renewActiveSession, 30_000);

    return () => {
      stopped = true;
      activityEvents.forEach((event) => window.removeEventListener(event, recordActivity));
      window.removeEventListener("focus", onFocus);
      window.removeEventListener("storage", onStorage);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      window.clearInterval(idleTimer);
      window.clearInterval(renewalTimer);
    };
  }, [user?.id]);

  function completeLogin(data) {
    const now = Date.now();
    localStorage.setItem(SESSION_LAST_ACTIVITY_KEY, String(now));
    localStorage.setItem(SESSION_LAST_RENEWAL_KEY, String(now));
    setUser(data.user);
    rememberTenant(data.user);
    return data;
  }

  async function login(email, password, loginType, tenantSlug) {
    const { data } = await api.post("/auth/login", { email, password, login_type: loginType, tenant_slug: tenantSlug });
    return data.otp_required ? data : completeLogin(data);
  }

  async function verifyOtp(challengeId, otp) {
    const { data } = await api.post("/auth/verify-otp", { challenge_id: challengeId, otp });
    return completeLogin(data);
  }

  async function resendOtp(challengeId) {
    const { data } = await api.post("/auth/resend-otp", { challenge_id: challengeId });
    return data;
  }

  function updateTenantBranding(branding) {
    setUser((current) => current ? {
      ...current,
      tenant: { ...current.tenant, ...branding },
    } : current);
  }

  function updateCurrentUser(changes) {
    setUser((current) => current ? { ...current, ...changes } : current);
  }

  async function logout() {
    try {
      await api.post("/auth/logout");
    } catch {
      // Client state still closes immediately; an unreachable server cannot
      // be asked to revoke until connectivity returns.
    } finally {
      clearSession();
      setUser(null);
      setSubscription(null);
      setLoading(false);
    }
  }

  const value = useMemo(() => ({ user, loading, subscription, planLoading, login, verifyOtp, resendOtp, refreshCurrentUser, refreshSubscription, updateTenantBranding, updateCurrentUser, logout, isAdmin: user?.role === "admin" }), [user, loading, subscription, planLoading, refreshCurrentUser, refreshSubscription]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
