"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useEffect, useState } from "react";
import { clearSession, fetchCurrentUser, fetchGoogleStatus, googleErrorMessage, googleLoginUrl, isAdminOtpChallenge, login, readSessionCookie, storeSession } from "../../lib/auth";
import { storeAdminSession, verifyAdminOtp } from "../../lib/admin";
import { AuthLayout } from "../../components/AuthLayout";
import { GoogleButton, OrDivider } from "../../components/GoogleButton";
import { PasswordInput } from "../../components/PasswordInput";
import { Button, FieldError, Input, Label } from "../../components/ui";

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(googleErrorMessage(searchParams.get("google_error")));
  const [submitting, setSubmitting] = useState(false);
  const [googleEnabled, setGoogleEnabled] = useState(false);
  // Set once the admin password was accepted and a code was emailed.
  const [challenge, setChallenge] = useState<{ id: string; sentTo: string } | null>(null);
  const [otp, setOtp] = useState("");

  useEffect(() => {
    fetchGoogleStatus().then((s) => setGoogleEnabled(s.enabled));
  }, []);

  // 10 Oct 2026: opening /login in a new or duplicated tab while still signed
  // in showed the form again. The session cookie is shared by every tab, so
  // check it with the backend and go straight in; a stale cookie is cleared
  // (never a redirect loop with the dashboard).
  useEffect(() => {
    const token = readSessionCookie();
    if (!token) return;
    fetchCurrentUser(token)
      .then((user) => {
        if (!user) { clearSession(); return; }
        const next = searchParams.get("redirect");
        router.replace(next && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard");
      })
      .catch(() => {});
  }, [router, searchParams]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const auth = await login(email, password);
      if (isAdminOtpChallenge(auth)) {
        setChallenge({ id: auth.challenge_id, sentTo: auth.sent_to });
        return;
      }
      storeSession(auth.access_token);
      const next = searchParams.get("redirect");
      router.push(next && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleVerify(e: FormEvent) {
    e.preventDefault();
    if (!challenge) return;
    setError(null);
    setSubmitting(true);
    try {
      const session = await verifyAdminOtp(challenge.id, otp);
      storeAdminSession(session.access_token);
      router.push("/admin");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setSubmitting(false);
    }
  }

  if (challenge) {
    return (
      <form onSubmit={handleVerify} className="flex flex-col gap-4">
        <p className="text-sm text-slate-600">
          We emailed a 6-digit verification code to <strong>{challenge.sentTo}</strong>. It expires in 10 minutes.
        </p>
        <div>
          <Label htmlFor="otp">Verification code</Label>
          <Input
            id="otp"
            inputMode="numeric"
            autoComplete="one-time-code"
            autoFocus
            required
            maxLength={6}
            pattern="\d{6}"
            placeholder="123456"
            value={otp}
            onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))}
            className="text-center text-lg tracking-[0.5em]"
          />
        </div>
        <FieldError>{error}</FieldError>
        <Button type="submit" loading={submitting} disabled={otp.length !== 6} className="w-full">
          {submitting ? "Verifying..." : "Verify and continue"}
        </Button>
        <button
          type="button"
          onClick={() => { setChallenge(null); setOtp(""); setPassword(""); setError(null); }}
          className="text-sm font-medium text-indigo-600 hover:text-indigo-700"
        >
          ← Back to login
        </button>
      </form>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      {googleEnabled && (
        <>
          <GoogleButton label="Continue with Google" onClick={() => window.location.assign(googleLoginUrl())} />
          <OrDivider />
        </>
      )}
      <div>
        <Label htmlFor="email">Email</Label>
        <Input
          id="email"
          type="email"
          required
          autoComplete="email"
          placeholder="you@company.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </div>
      <div>
        <Label htmlFor="password">Password</Label>
        <PasswordInput
          id="password"
          required
          autoComplete="current-password"
          placeholder="••••••••"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
      </div>
      <FieldError>{error}</FieldError>
      <Button type="submit" loading={submitting} className="mt-1 w-full">
        {submitting ? "Logging in..." : "Log in"}
      </Button>
      <div className="mt-1 flex items-center justify-between text-sm">
        <Link href="/forgot-password" className="font-medium text-indigo-600 hover:text-indigo-700">
          Forgot password?
        </Link>
        <Link href="/signup" className="font-medium text-indigo-600 hover:text-indigo-700">
          Create an account
        </Link>
      </div>
    </form>
  );
}

export default function LoginPage() {
  return (
    <AuthLayout title="Welcome back" subtitle="Log in to manage your AI agents.">
      <Suspense fallback={null}>
        <LoginForm />
      </Suspense>
    </AuthLayout>
  );
}
