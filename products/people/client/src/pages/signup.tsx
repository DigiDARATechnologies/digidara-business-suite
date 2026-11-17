import { useEffect, useState } from "react";
import { Link, Redirect } from "wouter";
import { BizBrand } from "@/components/BizBrand";
import { ArrowLeft, Building2, Loader2 } from "lucide-react";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";
import { useAuth } from "@/hooks/use-auth-hook";

const SIGNUP_ERRORS: Record<string, string> = {
  account_exists: "This Google account already has a People account. Sign in from Admin or Employee Login instead.",
  company_name_invalid: "Enter your company name (2–120 characters).",
  signup_unavailable: "New company sign-up is not open right now.",
  google_cancelled: "Google sign-in was cancelled.",
  google_unavailable: "Google sign-in is not available right now.",
  google_auth_failed: "Google sign-in failed. Please try again.",
};

function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" className="h-5 w-5" aria-hidden="true">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
    </svg>
  );
}

/** Self-service signup for a NEW company: the owner names the company and continues with Google. */
export default function Signup() {
  const { user } = useAuth();
  const { toast } = useToast();
  const [company, setCompany] = useState("");
  const [available, setAvailable] = useState<boolean | null>(null);
  const [redirecting, setRedirecting] = useState(false);

  useEffect(() => {
    let active = true;
    fetch("/api/auth/google/status")
      .then((res) => (res.ok ? res.json() : { signup_enabled: false }))
      .then((data) => active && setAvailable(Boolean(data?.signup_enabled)))
      .catch(() => active && setAvailable(false));
    const params = new URLSearchParams(window.location.search);
    const code = params.get("auth_error");
    let timer: ReturnType<typeof setTimeout> | undefined;
    if (code) {
      // Deferred: on first paint the <Toaster> has not subscribed yet and would miss it.
      timer = setTimeout(() => {
        toast({ title: "Create company account", description: SIGNUP_ERRORS[code] || SIGNUP_ERRORS.google_auth_failed, variant: "destructive" });
        window.history.replaceState(null, "", window.location.pathname);
      }, 0);
    }
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (user) {
    const isAdmin = user.role === "Administrator" || user.role === "Admin";
    return <Redirect to={isAdmin ? "/dashboard" : "/employee/dashboard"} />;
  }

  const name = company.replace(/\s+/g, " ").trim();
  const valid = name.length >= 2 && name.length <= 120;

  const start = (e: React.FormEvent) => {
    e.preventDefault();
    if (!valid) {
      toast({ title: "Create company account", description: SIGNUP_ERRORS.company_name_invalid, variant: "destructive" });
      return;
    }
    setRedirecting(true);
    window.location.href = `/api/auth/google/signup/start?${new URLSearchParams({ company: name })}`;
  };

  return (
    <main className="relative flex min-h-screen min-h-[100svh] items-center justify-center overflow-hidden bg-[var(--bg-main)] px-4 py-10">
      <div className="pointer-events-none absolute right-0 top-0 h-[600px] w-[600px] rounded-full bg-[var(--primary)]/10 blur-[120px]" />
      <div className="pointer-events-none absolute bottom-0 left-0 h-[500px] w-[500px] rounded-full bg-emerald-300/10 blur-[110px]" />

      <div className="relative z-10 w-full max-w-[460px]">
        <div className="relative overflow-hidden rounded-[1.75rem] border border-[var(--border)] bg-[var(--bg-card)] p-6 shadow-[0_20px_60px_rgba(30,58,138,0.1)] backdrop-blur-2xl sm:rounded-[2.5rem] sm:p-10">
          <Link
            href="/login"
            className="absolute left-4 top-4 rounded-xl p-2.5 text-[var(--primary)] transition-all hover:bg-[var(--primary)]/10"
            aria-label="Back to login"
          >
            <ArrowLeft size={20} />
          </Link>

          <div className="flex flex-col items-center pt-4 text-center">
            <a className="biz-brand-link mx-auto mb-5" href="https://people.bizdara.com/" aria-label="BizDARA People home"><BizBrand /></a>
            <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-blue-100 bg-blue-50">
              <Building2 className="h-6 w-6 text-blue-600" />
            </div>
            <h1 className="text-3xl font-black tracking-tight text-[var(--heading)]">Create your company account</h1>
            <p className="mt-3 text-sm font-semibold leading-relaxed text-[var(--text-secondary)]">
              Start a new BizDARA People workspace. You become its administrator and can invite your employees.
            </p>
          </div>

          {available === false ? (
            <p className="mt-8 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm font-semibold text-amber-800">
              New company sign-up is not open right now. If your company already uses People, sign in from the login page.
            </p>
          ) : (
            <form onSubmit={start} className="mt-8 space-y-5">
              <div className="space-y-2">
                <label htmlFor="company-name" className="ml-1 block text-sm font-bold text-[var(--text-secondary)]">
                  Company name
                </label>
                <Input
                  id="company-name"
                  value={company}
                  onChange={(e) => setCompany(e.target.value)}
                  maxLength={120}
                  placeholder="e.g. Acme Technologies Pvt Ltd"
                  className="h-12 w-full rounded-xl border border-[var(--border)] bg-white px-4 text-sm font-medium text-[var(--heading)]"
                  autoComplete="organization"
                  required
                />
              </div>
              <button
                type="submit"
                disabled={!valid || redirecting || available === null}
                className="flex h-12 w-full items-center justify-center gap-3 rounded-xl border border-[var(--border)] bg-white text-sm font-bold text-slate-700 shadow-sm transition-all hover:border-[var(--primary)]/40 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {redirecting ? <Loader2 className="h-5 w-5 animate-spin text-blue-600" /> : <GoogleMark />}
                Continue with Google
              </button>
              <p className="text-center text-xs font-medium text-[var(--text-secondary)]">
                Your company gets its own private workspace. No data is shared with other companies.
              </p>
            </form>
          )}

          <div className="mt-7 border-t border-[var(--border)] pt-6 text-center text-sm font-semibold text-[var(--text-secondary)]">
            Already have an account?{" "}
            <Link href="/login" className="font-bold text-[var(--primary)]">
              Sign in
            </Link>
          </div>
        </div>
      </div>
    </main>
  );
}
