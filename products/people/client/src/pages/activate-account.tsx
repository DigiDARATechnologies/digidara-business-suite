import { logoutSession } from "@/lib/session-client";
import { FormEvent, useState } from "react";
import { CheckCircle, KeyRound, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function ActivateAccount() {
  const token = new URLSearchParams(window.location.search).get("token") || "";
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [complete, setComplete] = useState(false);

  const continueToEmployeeLogin = async () => {
    // Activation links are often opened while an administrator is still signed in.
    // Clear that session so the employee login page is not redirected to admin.
    await logoutSession();
    window.location.assign("/employee/login");
  };

  const activate = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    if (!token) return setError("This activation link is missing its security token.");
    if (password.length < 8) return setError("Password must contain at least 8 characters.");
    if (password !== confirmPassword) return setError("Passwords do not match.");

    setSaving(true);
    try {
      const response = await fetch("/api/activate-account", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, password }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.message || "Account activation failed.");
      setComplete(true);
    } catch (err: any) {
      setError(err.message || "Account activation failed. Please request a new link.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <main className="min-h-screen bg-slate-50 flex items-center justify-center px-4 py-10">
      <section className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-8 shadow-xl">
        <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
          {complete ? <CheckCircle className="h-7 w-7" /> : <KeyRound className="h-7 w-7" />}
        </div>
        <h1 className="text-center text-2xl font-black text-slate-900">
          {complete ? "Account activated" : "Set your password"}
        </h1>
        <p className="mt-2 text-center text-sm text-slate-500">
          {complete ? "Your DigiDARA People account is ready." : "Create a password to activate your employee account."}
        </p>

        {complete ? (
          <Button type="button" onClick={continueToEmployeeLogin} className="mt-7 h-11 w-full rounded-xl">
            Continue to employee login
          </Button>
        ) : (
          <form onSubmit={activate} className="mt-7 space-y-5">
            <div className="space-y-2">
              <Label htmlFor="password">New password</Label>
              <Input id="password" type="password" autoComplete="new-password" value={password}
                onChange={(event) => setPassword(event.target.value)} placeholder="At least 8 characters" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="confirm-password">Confirm password</Label>
              <Input id="confirm-password" type="password" autoComplete="new-password" value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)} />
            </div>
            {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
            <Button type="submit" disabled={saving || !token} className="h-11 w-full rounded-xl">
              {saving && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              Activate account
            </Button>
          </form>
        )}
      </section>
    </main>
  );
}
