import { useEffect, useState } from "react";
import { useAuth } from "@/hooks/use-auth-hook";
import { Redirect, Link, useLocation } from "wouter";
import { motion } from "framer-motion";
import { BizBrand } from "@/components/BizBrand";
import {
  ArrowLeft,
  ArrowRight,
  Eye,
  EyeOff,
  Loader2,
  ShieldCheck,
  UserRound,
  Lock,
  CheckCircle2,
  Sparkles,
  Clock,
  BarChart3
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";

type Portal = "admin" | "employee";

const portalConfig = {
  admin: {
    title: "Administrator Sign In",
    badge: "Admin Access",
    description: "Manage workforce records, timesheets, payroll, and company settings.",
    identifierLabel: "Admin Email Address",
    identifierPlaceholder: "admin@company.com",
    Icon: ShieldCheck,
    accent: "text-teal-600",
    buttonBg: "bg-gradient-to-r from-teal-600 to-teal-700 hover:from-teal-700 hover:to-teal-800 text-white",
    alternateHref: "/employee/login",
    alternateLabel: "Switch to Employee Portal",
  },
  employee: {
    title: "Employee Sign In",
    badge: "Employee Portal",
    description: "Access your daily check-ins, leave requests, attendance history, and payslips.",
    identifierLabel: "Employee ID / Work Email",
    identifierPlaceholder: "e.g. 1001 or name@company.com",
    Icon: UserRound,
    accent: "text-teal-600",
    buttonBg: "bg-gradient-to-r from-teal-600 to-emerald-600 hover:from-teal-700 hover:to-emerald-700 text-white",
    alternateHref: "/admin/login",
    alternateLabel: "Switch to Admin Portal",
  },
} as const;

const GOOGLE_ERRORS: Record<string, string> = {
  google_account_not_invited: "This Google account has no People access. Ask your administrator to add your work email first.",
  google_identity_conflict: "This People account is already linked to a different Google account.",
  tenant_required: "Your email is used in more than one workspace. Sign in with your password instead.",
  account_inactive: "This account is not active. Contact your administrator.",
  wrong_portal: "This account belongs to the other portal. Use the other login.",
  google_cancelled: "Google sign-in was cancelled.",
  google_unavailable: "Google sign-in is not available right now.",
  tenant_unavailable: "That workspace is not available.",
  google_auth_failed: "Google sign-in failed. Please try again.",
};

function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" className="h-4 w-4" aria-hidden="true">
      <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
      <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
      <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z" />
      <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
    </svg>
  );
}

function AuthenticatedRedirect({ role }: { role?: string }) {
  const isAdmin = role === "Administrator" || role === "Admin";
  return <Redirect to={isAdmin ? "/dashboard" : "/employee/dashboard"} />;
}

export function PortalSelection() {
  const { user } = useAuth();

  if (user) {
    return <AuthenticatedRedirect role={user.role} />;
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#F4F7FB] px-4 py-12">
      {/* Ambient Background Glows */}
      <div className="pointer-events-none absolute -top-32 left-1/4 h-96 w-96 rounded-full bg-teal-400/15 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-32 right-1/4 h-96 w-96 rounded-full bg-blue-400/15 blur-3xl" />

      <div className="relative z-10 w-full max-w-4xl">
        {/* Top Header */}
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
          className="mb-10 text-center"
        >
          <Link
            href="/"
            className="mb-6 inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-semibold text-slate-600 hover:text-slate-900 hover:bg-white/80 border border-transparent hover:border-slate-200 transition-all"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Home
          </Link>
          <div className="flex justify-center mb-5">
            <BizBrand />
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl font-display">
            Select Your Workspace Portal
          </h1>
          <p className="mx-auto mt-2.5 max-w-lg text-sm text-slate-500">
            Choose the portal tailored to your role and access privileges.
          </p>
        </motion.div>

        {/* Portals Grid */}
        <div className="grid gap-6 md:grid-cols-2">
          {/* Admin Card */}
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.42, delay: 0.08, ease: [0.16, 1, 0.3, 1] }}
            whileHover={{ y: -4 }}
          >
            <Link
              href="/admin/login"
              className="group relative flex h-full flex-col justify-between rounded-2xl border border-slate-200/90 bg-white/95 backdrop-blur-md p-7 shadow-sm hover:border-teal-500 hover:shadow-lg transition-all duration-200"
            >
              <div>
                <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-xl bg-teal-50 text-teal-600 border border-teal-100 group-hover:bg-teal-600 group-hover:text-white group-hover:shadow-glow transition-all duration-200">
                  <ShieldCheck className="h-6 w-6" />
                </div>
                <div className="flex items-center gap-2 mb-2">
                  <h2 className="text-xl font-bold text-slate-900 tracking-tight">Admin & HR Portal</h2>
                  <span className="text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-teal-50 text-teal-700 border border-teal-200">
                    Full Access
                  </span>
                </div>
                <p className="text-xs text-slate-500 leading-relaxed">
                  For HR managers, payroll officers, and administrators overseeing workforce management, approvals, company compliance, and analytics.
                </p>
              </div>
              <div className="mt-8 flex items-center justify-between border-t border-slate-100 pt-4">
                <span className="text-xs font-semibold text-teal-600 group-hover:text-teal-700 flex items-center gap-1.5">
                  Sign In as Administrator
                  <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" />
                </span>
              </div>
            </Link>
          </motion.div>

          {/* Employee Card */}
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.42, delay: 0.16, ease: [0.16, 1, 0.3, 1] }}
            whileHover={{ y: -4 }}
          >
            <Link
              href="/employee/login"
              className="group relative flex h-full flex-col justify-between rounded-2xl border border-slate-200/90 bg-white/95 backdrop-blur-md p-7 shadow-sm hover:border-emerald-500 hover:shadow-lg transition-all duration-200"
            >
              <div>
                <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 border border-emerald-100 group-hover:bg-emerald-600 group-hover:text-white group-hover:shadow-md transition-all duration-200">
                  <UserRound className="h-6 w-6" />
                </div>
                <div className="flex items-center gap-2 mb-2">
                  <h2 className="text-xl font-bold text-slate-900 tracking-tight">Employee Portal</h2>
                  <span className="text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                    Self Service
                  </span>
                </div>
                <p className="text-xs text-slate-500 leading-relaxed">
                  For employees to mark daily attendance, check punch times, apply for leave, view assigned activities, and download monthly payslips.
                </p>
              </div>
              <div className="mt-8 flex items-center justify-between border-t border-slate-100 pt-4">
                <span className="text-xs font-semibold text-emerald-600 group-hover:text-emerald-700 flex items-center gap-1.5">
                  Sign In as Employee
                  <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-1" />
                </span>
              </div>
            </Link>
          </motion.div>
        </div>

        {/* Trust & Help Footer */}
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4, delay: 0.25 }}
          className="mt-10 flex flex-col sm:flex-row items-center justify-between text-xs text-slate-500 border-t border-slate-200/80 pt-6"
        >
          <div className="flex items-center gap-2 mb-3 sm:mb-0">
            <Lock className="h-3.5 w-3.5 text-teal-600" />
            <span>Enterprise 256-bit SSL encrypted connection</span>
          </div>
          <div className="flex items-center gap-4">
            <Link href="/help-support" className="hover:text-slate-900 transition-colors">Need Help?</Link>
            <span>•</span>
            <Link href="/privacy" className="hover:text-slate-900 transition-colors">Privacy Policy</Link>
          </div>
        </motion.div>
      </div>
    </main>
  );
}

export function PortalLogin({ portal }: { portal: Portal }) {
  const { user, login, isLoggingIn } = useAuth();
  const [, setLocation] = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const { toast } = useToast();
  const config = portalConfig[portal];
  const [googleEnabled, setGoogleEnabled] = useState(false);

  useEffect(() => {
    let active = true;
    fetch("/api/auth/google/status")
      .then((res) => (res.ok ? res.json() : { enabled: false }))
      .then((data) => active && setGoogleEnabled(Boolean(data?.enabled)))
      .catch(() => undefined);

    const params = new URLSearchParams(window.location.search);
    const code = params.get("auth_error");
    let timer: ReturnType<typeof setTimeout> | undefined;
    if (code) {
      const description = params.get("auth_message") || GOOGLE_ERRORS[code] || GOOGLE_ERRORS.google_auth_failed;
      timer = setTimeout(() => {
        toast({ title: "Google sign-in", description, variant: "destructive" });
        window.history.replaceState(null, "", window.location.pathname);
      }, 0);
    }
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [toast]);

  if (user) {
    return <AuthenticatedRedirect role={user.role} />;
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const loggedInUser = await login({ email, password, portal });
      toast({
        title: "Signed In Successfully",
        description: `Welcome to the ${config.badge}.`,
      });

      const role = loggedInUser?.role;
      const isAdmin = role === "Administrator" || role === "Admin";
      window.location.href = isAdmin ? "/dashboard" : "/employee/dashboard";
    } catch (error: any) {
      toast({
        title: "Authentication Failed",
        description: error.message || "Please check your credentials and try again.",
        variant: "destructive",
      });
    }
  };

  return (
    <main className="relative flex min-h-screen bg-[#F4F7FB]">
      {/* Left Brand Showcase Panel (Desktop) */}
      <div className="hidden lg:flex lg:w-[46%] xl:w-[48%] relative overflow-hidden bg-gradient-to-br from-slate-900 via-teal-950 to-slate-900 p-12 flex-col justify-between text-white">
        {/* Decorative Glows */}
        <div className="pointer-events-none absolute -top-24 -left-24 h-96 w-96 rounded-full bg-teal-500/20 blur-3xl animate-pulse" />
        <div className="pointer-events-none absolute bottom-0 right-0 h-96 w-96 rounded-full bg-blue-500/20 blur-3xl" />

        <div className="relative z-10">
          <Link href="/" className="inline-block">
            <BizBrand onDark={true} />
          </Link>
        </div>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
          className="relative z-10 space-y-6 max-w-md"
        >
          <div className="inline-flex items-center gap-2 rounded-full border border-teal-400/30 bg-teal-500/15 px-3 py-1 text-xs font-semibold text-teal-200 backdrop-blur-md">
            <Sparkles className="h-3.5 w-3.5 text-teal-300" />
            Enterprise Workforce Platform
          </div>
          <h2 className="text-3xl xl:text-4xl font-bold font-display tracking-tight leading-tight text-white">
            Modern HR, Attendance & Payroll in One Unified Hub.
          </h2>
          <p className="text-sm text-slate-300 leading-relaxed">
            Built for high-velocity teams with real-time biometric sync, automated payroll runs, and AI-powered workforce insights.
          </p>

          <div className="grid gap-3 pt-2">
            {[
              { icon: Clock, text: "Real-time geofenced & biometric attendance" },
              { icon: BarChart3, text: "Executive retention & payroll analytics" },
              { icon: CheckCircle2, text: "Multi-tenant enterprise security & audit logs" },
            ].map((item, idx) => (
              <motion.div
                key={item.text}
                initial={{ opacity: 0, x: -12 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ duration: 0.35, delay: 0.15 + idx * 0.08 }}
                className="flex items-center gap-3 rounded-xl border border-white/10 bg-white/5 px-4 py-3 backdrop-blur-sm"
              >
                <item.icon className="h-4 w-4 text-teal-300 shrink-0" />
                <span className="text-xs font-medium text-slate-200">{item.text}</span>
              </motion.div>
            ))}
          </div>
        </motion.div>

        <div className="relative z-10 flex items-center justify-between text-xs text-slate-400 border-t border-white/10 pt-6">
          <span>© {new Date().getFullYear()} DigiDARA Technologies</span>
          <span className="flex items-center gap-1.5 text-teal-300 font-medium">
            <Lock className="h-3.5 w-3.5" /> SOC2 & AES-256 Ready
          </span>
        </div>
      </div>

      {/* Right Sign-In Panel */}
      <div className="relative flex flex-1 items-center justify-center px-4 py-10 sm:px-8">
        <div className="pointer-events-none absolute top-10 right-10 h-72 w-72 rounded-full bg-teal-400/10 blur-3xl lg:hidden" />

        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, ease: [0.16, 1, 0.3, 1] }}
          className="relative z-10 w-full max-w-[430px]"
        >
          {/* Mobile Brand Header */}
          <div className="text-center mb-6 lg:hidden">
            <div className="flex justify-center">
              <BizBrand className="scale-110" />
            </div>
          </div>

          {/* Main Card */}
          <div className="rounded-2xl border border-slate-200/90 bg-white/95 backdrop-blur-md p-7 sm:p-8 shadow-md">
            {/* Segmented Switcher */}
            <div className="mb-6 flex rounded-xl bg-slate-100 p-1 border border-slate-200/80">
              <Link
                href="/admin/login"
                className={`flex-1 rounded-lg py-2 text-center text-xs font-semibold transition-all duration-200 ${
                  portal === "admin"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-500 hover:text-slate-900"
                }`}
              >
                Administrator
              </Link>
              <Link
                href="/employee/login"
                className={`flex-1 rounded-lg py-2 text-center text-xs font-semibold transition-all duration-200 ${
                  portal === "employee"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-500 hover:text-slate-900"
                }`}
              >
                Employee
              </Link>
            </div>

            <div className="mb-6">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-teal-700 border border-teal-200 mb-2">
                {config.badge}
              </span>
              <h1 className="text-xl font-bold font-display text-slate-900 tracking-tight">
                {config.title}
              </h1>
              <p className="mt-1 text-xs text-slate-500 leading-relaxed">
                {config.description}
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-1.5">
                <label htmlFor={`${portal}-email`} className="block text-xs font-semibold text-slate-700">
                  {config.identifierLabel}
                </label>
                <Input
                  id={`${portal}-email`}
                  type="text"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="h-10.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:ring-4 focus:ring-teal-600/15"
                  placeholder={config.identifierPlaceholder}
                  autoComplete="username"
                  required
                />
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <label htmlFor={`${portal}-password`} className="text-xs font-semibold text-slate-700">
                    Password
                  </label>
                  <button
                    type="button"
                    onClick={() => setLocation("/forgot-password")}
                    className="text-xs font-semibold text-teal-600 hover:text-teal-700 transition-colors"
                  >
                    Forgot password?
                  </button>
                </div>
                <div className="relative">
                  <Input
                    id={`${portal}-password`}
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-10.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 pr-10 text-xs text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:ring-4 focus:ring-teal-600/15"
                    placeholder="Enter your password"
                    autoComplete="current-password"
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-0 top-0 flex h-10.5 w-10 items-center justify-center text-slate-400 hover:text-slate-600 transition-colors"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>

              <Button
                type="submit"
                disabled={isLoggingIn}
                className={`w-full h-10.5 text-xs font-semibold rounded-xl ${config.buttonBg} shadow-sm hover:shadow-glow transition-all mt-1`}
              >
                {isLoggingIn ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin text-white" />
                    Authenticating...
                  </>
                ) : (
                  "Sign In"
                )}
              </Button>
            </form>

            {googleEnabled && (
              <>
                <div className="my-5 flex items-center gap-3 text-[11px] font-medium uppercase tracking-wider text-slate-400">
                  <span className="h-px flex-1 bg-slate-200" />
                  or continue with
                  <span className="h-px flex-1 bg-slate-200" />
                </div>
                <a
                  href={`/api/auth/google/start?portal=${portal}`}
                  className="flex h-10.5 w-full items-center justify-center gap-2.5 rounded-xl border border-slate-300 bg-white text-xs font-semibold text-slate-700 shadow-xs hover:bg-slate-50 hover:border-slate-400 transition-all"
                >
                  <GoogleMark />
                  Sign in with Google Workspace
                </a>
              </>
            )}

            {/* Security badge */}
            <div className="mt-6 pt-5 border-t border-slate-100 flex items-center justify-center gap-1.5 text-[11px] text-slate-400">
              <Lock className="h-3 w-3 text-teal-600" />
              <span>Protected by enterprise 256-bit encryption</span>
            </div>
          </div>

          {/* Back Link */}
          <div className="mt-6 text-center">
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-900 transition-colors"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Return to Homepage
            </Link>
          </div>
        </motion.div>
      </div>
    </main>
  );
}

export function AdminLogin() {
  return <PortalLogin portal="admin" />;
}

export function EmployeeLogin() {
  return <PortalLogin portal="employee" />;
}

export default PortalSelection;
