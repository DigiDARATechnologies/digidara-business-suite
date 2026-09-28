"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { exchangeGoogleCode, storeSession } from "../../../../lib/auth";
import { AuthLayout } from "../../../../components/AuthLayout";
import { Spinner } from "../../../../components/ui";

export default function GoogleCompletePage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return; // the code is single-use; don't exchange twice in dev strict mode
    started.current = true;
    const code = new URLSearchParams(window.location.hash.slice(1)).get("code");
    // Drop the code from the address bar and history right away.
    window.history.replaceState(null, "", window.location.pathname);
    if (!code) {
      setError("This sign-in link is incomplete. Please try again.");
      return;
    }
    exchangeGoogleCode(code)
      .then((auth) => {
        storeSession(auth.access_token);
        router.replace("/dashboard");
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Google sign-in failed."));
  }, [router]);

  return (
    <AuthLayout title="Signing you in" subtitle="Finishing Google sign-in...">
      {error ? (
        <div className="flex flex-col gap-3 text-sm">
          <p className="text-red-600">{error}</p>
          <Link href="/login" className="font-medium text-indigo-600 hover:text-indigo-700">
            Back to log in
          </Link>
        </div>
      ) : (
        <div className="flex items-center gap-2 text-sm text-slate-500">
          <Spinner /> Please wait...
        </div>
      )}
    </AuthLayout>
  );
}
