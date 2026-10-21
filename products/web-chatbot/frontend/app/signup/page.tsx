"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import { fetchGoogleStatus, googleErrorMessage, googleSignupUrl, signup, storeSession } from "../../lib/auth";
import { AuthLayout } from "../../components/AuthLayout";
import { GoogleButton, OrDivider } from "../../components/GoogleButton";
import { PasswordInput } from "../../components/PasswordInput";
import { Button, FieldError, Input, Label } from "../../components/ui";

export default function SignupPage() {
  const router = useRouter();
  const [googleEnabled, setGoogleEnabled] = useState(false);
  const [businessName, setBusinessName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    fetchGoogleStatus().then((s) => setGoogleEnabled(s.signup_enabled));
    setError(googleErrorMessage(new URLSearchParams(window.location.search).get("google_error")));
  }, []);

  function handleGoogleSignup() {
    const name = businessName.trim();
    if (!name) {
      setError("Enter your business name first, then continue with Google.");
      document.getElementById("business-name")?.focus();
      return;
    }
    window.location.assign(googleSignupUrl(name));
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const auth = await signup(businessName, email, password);
      storeSession(auth.access_token);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Signup failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout title="Create your account" subtitle="Set up your business and start building an AI agent.">
      <form onSubmit={handleSubmit} className="flex flex-col gap-4">
        <div>
          <Label htmlFor="business-name">Business name</Label>
          <Input
            id="business-name"
            type="text"
            required
            placeholder="Acme Inc."
            value={businessName}
            onChange={(e) => setBusinessName(e.target.value)}
          />
        </div>
        {googleEnabled && (
          <>
            <GoogleButton label="Sign up with Google" onClick={handleGoogleSignup} />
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
            minLength={8}
            autoComplete="new-password"
            placeholder="At least 8 characters"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>
        <FieldError>{error}</FieldError>
        <Button type="submit" loading={submitting} className="mt-1 w-full">
          {submitting ? "Creating account..." : "Sign up"}
        </Button>
        <p className="text-center text-xs leading-5 text-slate-500">
          By signing up you agree to our{" "}
          <Link href="/terms" target="_blank" className="font-medium text-indigo-600 hover:text-indigo-700">Terms of Service</Link>{" "}and{" "}
          <Link href="/privacy" target="_blank" className="font-medium text-indigo-600 hover:text-indigo-700">Privacy Policy</Link>.
        </p>
        <p className="text-center text-sm text-slate-500">
          Already have an account?{" "}
          <Link href="/login" className="font-medium text-indigo-600 hover:text-indigo-700">
            Log in
          </Link>
        </p>
      </form>
    </AuthLayout>
  );
}
