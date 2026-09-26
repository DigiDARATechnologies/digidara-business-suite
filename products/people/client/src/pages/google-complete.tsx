import { useEffect, useRef } from "react";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/hooks/use-auth-hook";

/**
 * Landing page after Google sign-in. The server put a one-time code in the URL
 * fragment (never sent to any server); swap it for the normal People session
 * through the same login path the password form uses.
 */
export default function GoogleComplete() {
  const { login } = useAuth();
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const params = new URLSearchParams(window.location.hash.replace(/^#/, ""));
    const code = params.get("code") || "";
    const portal = params.get("portal") === "employee" ? "employee" : "admin";
    // Drop the code from the address bar and history straight away.
    window.history.replaceState(null, "", window.location.pathname);
    if (!code) {
      window.location.replace(`/${portal}/login?auth_error=google_auth_failed`);
      return;
    }
    login({ code, portal }, "/api/auth/google/exchange")
      .then((user) => {
        const role = (user as { role?: string } | void)?.role;
        window.location.replace(role === "Administrator" || role === "Admin" ? "/dashboard" : "/employee/dashboard");
      })
      .catch((error: Error) => {
        const message = encodeURIComponent(error?.message || "Google sign-in failed.");
        window.location.replace(`/${portal}/login?auth_error=google_auth_failed&auth_message=${message}`);
      });
  }, [login]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50">
      <div className="flex items-center gap-3 text-sm font-semibold text-slate-600">
        <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
        Signing you in with Google…
      </div>
    </main>
  );
}
