import { useState } from "react";
import { useAuth } from "@/hooks/use-auth-hook";
import { Redirect, Link, useLocation } from "wouter";
import {
  ArrowLeft,
  ArrowRight,
  Building2,
  Eye,
  EyeOff,
  Loader2,
  ShieldCheck,
  UserRound,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";

type Portal = "admin" | "employee";

const portalConfig = {
  admin: {
    title: "Admin Login",
    description: "Secure access for administrators and HR management.",
    identifierLabel: "Administrator Email",
    identifierPlaceholder: "admin@company.com",
    Icon: ShieldCheck,
    accent: "text-blue-600",
    iconBackground: "bg-blue-50 border-blue-100",
    button: "from-blue-600 to-indigo-700 shadow-blue-600/25 hover:shadow-blue-600/30",
    alternateHref: "/employee/login",
    alternateLabel: "Go to Employee Login",
  },
  employee: {
    title: "Employee Login",
    description: "Access your attendance, payroll, leave, and profile.",
    identifierLabel: "Employee ID / Email",
    identifierPlaceholder: "Employee ID or name@company.com",
    Icon: UserRound,
    accent: "text-emerald-600",
    iconBackground: "bg-emerald-50 border-emerald-100",
    button: "from-emerald-600 to-teal-700 shadow-emerald-600/25 hover:shadow-emerald-600/30",
    alternateHref: "/admin/login",
    alternateLabel: "Go to Admin Login",
  },
} as const;

function AuthenticatedRedirect({ role }: { role?: string }) {
  const isAdmin = role === "Administrator" || role === "Admin";
  return <Redirect to={isAdmin ? "/dashboard" : "/employee/dashboard"} />;
}

function PortalSelection() {
  const { user } = useAuth();

  if (user) {
    return <AuthenticatedRedirect role={user.role} />;
  }

  return (
    <main className="portal-selection-page relative flex min-h-screen min-h-[100svh] items-center justify-center overflow-hidden bg-slate-50 px-4 py-10 sm:px-6">
      <div className="pointer-events-none absolute -right-40 -top-40 h-[34rem] w-[34rem] rounded-full bg-blue-300/20 blur-[110px]" />
      <div className="pointer-events-none absolute -bottom-48 -left-40 h-[34rem] w-[34rem] rounded-full bg-emerald-300/20 blur-[110px]" />

      <section className="relative z-10 w-full max-w-4xl">
        <div className="mb-8 text-center">
          <Link
            href="/"
            className="mb-6 inline-flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-bold text-slate-500 transition-colors hover:bg-white hover:text-blue-600"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Home
          </Link>
          <img src="/DD logo.jpg" alt="DigiDARA" className="mx-auto mb-5 h-20 w-auto object-contain" />
          <h1 className="text-3xl font-black tracking-tight text-slate-900 sm:text-4xl">
            Choose Your Login
          </h1>
          <p className="mx-auto mt-3 max-w-xl text-sm font-medium text-slate-500 sm:text-base">
            Select the portal that matches your account and responsibilities.
          </p>
        </div>

        <div className="grid gap-5 md:grid-cols-2">
          <PortalCard
            href="/admin/login"
            title="Admin Login"
            description="For administrators and HR teams managing people, payroll, attendance, approvals, and reports."
            Icon={ShieldCheck}
            tone="blue"
          />
          <PortalCard
            href="/employee/login"
            title="Employee Login"
            description="For employees accessing attendance, assigned activities, leave, salary details, and personal profile."
            Icon={UserRound}
            tone="emerald"
          />
        </div>
      </section>
    </main>
  );
}

function PortalCard({
  href,
  title,
  description,
  Icon,
  tone,
}: {
  href: string;
  title: string;
  description: string;
  Icon: typeof ShieldCheck;
  tone: "blue" | "emerald";
}) {
  const isBlue = tone === "blue";

  return (
    <Link
      href={href}
      className={`group relative min-w-0 overflow-hidden rounded-3xl border-2 bg-white p-6 shadow-lg transition-all duration-300 hover:-translate-y-1 hover:shadow-2xl sm:p-8 ${
        isBlue
          ? "border-blue-200 hover:border-blue-500 hover:shadow-blue-900/10"
          : "border-emerald-200 hover:border-emerald-500 hover:shadow-emerald-900/10"
      }`}
    >
      <div
        className={`mb-6 flex h-14 w-14 items-center justify-center rounded-2xl border ${
          isBlue
            ? "border-blue-200 bg-blue-50 text-blue-600"
            : "border-emerald-200 bg-emerald-50 text-emerald-600"
        }`}
      >
        <Icon className="h-7 w-7" />
      </div>
      <h2 className="text-2xl font-black text-slate-900">{title}</h2>
      <p className="mt-3 min-h-16 text-sm font-medium leading-relaxed text-slate-500">{description}</p>
      <span
        className={`mt-6 inline-flex items-center gap-2 text-sm font-black ${
          isBlue ? "text-blue-600" : "text-emerald-600"
        }`}
      >
        Open Portal
        <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
      </span>
    </Link>
  );
}

function PortalLogin({ portal }: { portal: Portal }) {
  const { user, login, isLoggingIn } = useAuth();
  const [, setLocation] = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const { toast } = useToast();
  const config = portalConfig[portal];
  const PortalIcon = config.Icon;

  if (user) {
    return <AuthenticatedRedirect role={user.role} />;
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const loggedInUser = await login({ email, password, portal });
      toast({
        title: "Welcome back",
        description: `Successfully signed in to the ${config.title.replace(" Login", "")} Portal.`,
      });

      const role = loggedInUser?.role;
      const isAdmin = role === "Administrator" || role === "Admin";
      window.location.href = isAdmin ? "/dashboard" : "/employee/dashboard";
    } catch (error: any) {
      toast({
        title: "Sign in failed",
        description: error.message || "Please check your credentials.",
        variant: "destructive",
      });
    }
  };

  return (
    <main className="portal-login-page relative flex min-h-screen min-h-[100svh] items-center justify-center overflow-x-hidden overflow-y-auto bg-[var(--bg-main)] px-4 py-8 font-sans sm:px-6 sm:py-12">
      <div className="pointer-events-none absolute right-0 top-0 h-[700px] w-[700px] rounded-full bg-[var(--primary)]/10 blur-[130px]" />
      <div className="pointer-events-none absolute bottom-0 left-0 h-[500px] w-[500px] rounded-full bg-[var(--primary)]/5 blur-[110px]" />

      <div className="relative z-10 w-full max-w-[460px]">
        <div className="relative overflow-hidden rounded-[1.75rem] border border-[var(--border)] bg-[var(--bg-card)] p-6 shadow-[0_20px_60px_rgba(15, 30, 77,0.1)] backdrop-blur-2xl sm:rounded-[2.5rem] sm:p-10 md:p-12">
          <div className="absolute left-0 top-0 h-1 w-full rounded-t-[2.5rem] bg-gradient-to-r from-transparent via-[var(--primary)]/60 to-transparent" />

          <div className="relative mb-8 sm:mb-10">
            <Link
              href="/login"
              className="absolute -left-2 -top-2 rounded-xl border border-transparent p-2.5 text-[var(--primary)] transition-all hover:border-[var(--primary)]/20 hover:bg-[var(--primary)]/10"
              aria-label="Choose another login"
            >
              <ArrowLeft size={20} className="text-[var(--primary)]" />
            </Link>

            <div className="flex flex-col items-center justify-center pt-4">
              <img src="/DD logo.jpg" alt="DigiDARA Logo" className="mb-5 h-16 w-auto object-contain sm:h-20" />
              <div className={`mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border ${config.iconBackground}`}>
                <PortalIcon className={`h-6 w-6 ${config.accent}`} />
              </div>
              <div className="text-center">
                <h1 className="text-3xl font-black leading-none tracking-tight text-[var(--heading)] sm:text-4xl">
                  {config.title}
                </h1>
                <p className="mt-3 text-sm font-semibold leading-relaxed text-[var(--text-secondary)]">
                  {config.description}
                </p>
              </div>
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-6">
            <div className="space-y-2">
              <label htmlFor={`${portal}-email`} className="ml-1 block text-sm font-bold text-[var(--text-secondary)]">
                {config.identifierLabel}
              </label>
              <Input
                id={`${portal}-email`}
                type="text"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="h-12 w-full rounded-xl border border-[var(--border)] bg-white px-4 text-sm font-medium text-[var(--heading)] transition-all placeholder:text-[var(--text-secondary)]/50 focus:border-[var(--primary)] focus:ring-2 focus:ring-[var(--primary)]/20"
                placeholder={config.identifierPlaceholder}
                autoComplete="username"
                required
              />
            </div>

            <div className="space-y-2">
              <div className="ml-1 flex items-center justify-between gap-3">
                <label htmlFor={`${portal}-password`} className="text-sm font-bold text-[var(--text-secondary)]">
                  Password
                </label>
                <button
                  type="button"
                  onClick={() => setLocation("/forgot-password")}
                  className="shrink-0 !rounded-none !p-0 !text-sm !leading-5 font-semibold text-[var(--primary)] transition-colors hover:text-[var(--primary-hover)]"
                >
                  Forgot Password?
                </button>
              </div>
              <div className="relative">
                <Input
                  id={`${portal}-password`}
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="h-12 w-full rounded-xl border border-[var(--border)] bg-white px-4 pr-12 text-sm font-medium text-[var(--heading)] transition-all placeholder:text-[var(--text-secondary)]/50 focus:border-[var(--primary)] focus:ring-2 focus:ring-[var(--primary)]/20"
                  placeholder="Enter your password"
                  autoComplete="current-password"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-0 top-0 flex h-12 w-12 items-center justify-center !rounded-xl !p-0 text-[var(--primary)] transition-colors hover:text-[var(--primary-hover)]"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            <Button
              type="submit"
              disabled={isLoggingIn}
              className={`mt-2 h-12 w-full rounded-xl border-none bg-gradient-to-r ${config.button} text-base font-bold text-white shadow-lg transition-all duration-300 active:scale-[0.98]`}
            >
              {isLoggingIn ? (
                <>
                  <Loader2 className="mr-2 h-5 w-5 animate-spin text-white" />
                  Signing In...
                </>
              ) : (
                <>
                  <PortalIcon className="mr-2 h-5 w-5 text-white" />
                  Sign In to {portal === "admin" ? "Admin" : "Employee"} Portal
                </>
              )}
            </Button>
          </form>

          <div className="mt-7 border-t border-[var(--border)] pt-6 text-center">
            <Link href={config.alternateHref} className={`inline-flex items-center gap-2 text-sm font-bold ${config.accent}`}>
              <Building2 className="h-4 w-4" />
              {config.alternateLabel}
            </Link>
            <p className="mt-4 text-xs font-semibold text-[var(--text-secondary)]">
              Secure Platform by DigiDARA Technologies
            </p>
          </div>
        </div>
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
