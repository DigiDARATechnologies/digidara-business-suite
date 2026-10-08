"use client";

import { ReactNode } from "react";
import { Button, FieldError, Spinner } from "./ui";

type Tone = "messenger" | "instagram";

// Full class names (not built dynamically) so Tailwind keeps them.
const TONES: Record<Tone, { banner: string; sub: string; step: string; line: string; box: string; heading: string; check: string }> = {
  messenger: {
    banner: "from-blue-500 via-blue-600 to-indigo-700",
    sub: "text-blue-50/90",
    step: "bg-blue-500 shadow-blue-500/30",
    line: "from-blue-300 to-blue-100",
    box: "border-blue-100 bg-blue-50/50",
    heading: "text-blue-700",
    check: "text-blue-500",
  },
  instagram: {
    banner: "from-fuchsia-600 via-pink-600 to-orange-500",
    sub: "text-pink-50/90",
    step: "bg-pink-500 shadow-pink-500/30",
    line: "from-pink-300 to-pink-100",
    box: "border-pink-100 bg-pink-50/50",
    heading: "text-pink-700",
    check: "text-pink-500",
  },
};

export type ConnectStatus = "loading" | "finishing" | "connected" | "idle";

/** Shared "Connect <channel>" screen: brand banner, how-it-works guide, checklist and one big action.
 *  Used by Messenger and Instagram so every connect page looks and behaves the same. */
export function ConnectCard({
  tone,
  icon,
  title,
  subtitle,
  status,
  finishingText = "Finishing your connection...",
  connectedTitle,
  connectedBody,
  onBack,
  onDisconnect,
  steps,
  requirements,
  action,
  focus,
  extra,
  error,
  errorHint,
}: {
  tone: Tone;
  icon: ReactNode;
  title: string;
  subtitle: string;
  status: ConnectStatus;
  finishingText?: string;
  connectedTitle: string;
  connectedBody: ReactNode;
  onBack?: () => void;
  onDisconnect: () => void;
  steps: { title: string; body: string }[];
  requirements: string[];
  /** The big call-to-action area (button + small print). */
  action: ReactNode;
  /** When set, replaces the guide (e.g. the Facebook Page picker). */
  focus?: ReactNode;
  /** Full-width area under the guide (advanced / test-mode forms). */
  extra?: ReactNode;
  error?: string | null;
  errorHint?: string;
}) {
  const t = TONES[tone];

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className={`relative overflow-hidden bg-gradient-to-br ${t.banner} px-6 py-7 text-white`}>
        <div aria-hidden className="pointer-events-none absolute -right-10 -top-10 h-44 w-44 rounded-full bg-white/10 blur-2xl" />
        <div className="relative flex items-center gap-4">
          <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white shadow-lg shadow-black/10">{icon}</span>
          <div>
            <h3 className="text-xl font-bold">{title}</h3>
            <p className={`mt-0.5 text-sm ${t.sub}`}>{subtitle}</p>
          </div>
        </div>
      </div>

      <div className="p-6">
        {status === "loading" ? (
          <div className="flex items-center gap-2 py-6 text-sm text-slate-400">
            <Spinner className="h-4 w-4" /> Checking connection status...
          </div>
        ) : status === "finishing" ? (
          <div className="flex flex-col items-center gap-3 py-10 text-center">
            <Spinner className="h-9 w-9 text-indigo-600" />
            <p className="text-base font-semibold text-slate-800">{finishingText}</p>
            <p className="text-xs text-slate-500">Hang on a moment, please don&apos;t close this page.</p>
          </div>
        ) : status === "connected" ? (
          <div className="flex flex-col items-center gap-4 py-4 text-center">
            <span className="flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-emerald-600">
              <svg className="h-8 w-8" viewBox="0 0 20 20" fill="currentColor">
                <path fillRule="evenodd" d="M16.704 5.29a1 1 0 010 1.42l-7.25 7.25a1 1 0 01-1.42 0L3.296 9.22a1 1 0 011.42-1.42l4.03 4.03 6.54-6.54a1 1 0 011.418 0z" clipRule="evenodd" />
              </svg>
            </span>
            <div>
              <p className="text-lg font-bold text-slate-900">{connectedTitle}</p>
              <p className="mt-1 text-sm text-slate-500">{connectedBody}</p>
            </div>
            <div className="flex flex-wrap items-center justify-center gap-3">
              {onBack && <Button onClick={onBack}>← Back to agents</Button>}
              <Button variant="secondary" onClick={onDisconnect}>Disconnect</Button>
            </div>
          </div>
        ) : focus ? (
          focus
        ) : (
          <div className="grid gap-8 lg:grid-cols-5">
            <div className="lg:col-span-3">
              <p className="mb-4 text-xs font-bold uppercase tracking-wider text-slate-400">How the connection works</p>
              <ol className="relative flex flex-col gap-5">
                <span aria-hidden className={`absolute bottom-3 left-[15px] top-3 w-px bg-gradient-to-b ${t.line}`} />
                {steps.map((step, i) => (
                  <li key={step.title} className="relative flex gap-4">
                    <span className={`relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-bold text-white shadow-md ${t.step}`}>
                      {i + 1}
                    </span>
                    <div className="pt-0.5">
                      <p className="text-sm font-semibold text-slate-900">{step.title}</p>
                      <p className="mt-0.5 text-sm leading-6 text-slate-500">{step.body}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </div>

            <div className="flex flex-col gap-4 lg:col-span-2">
              <div className={`rounded-2xl border p-5 ${t.box}`}>
                <p className={`text-xs font-bold uppercase tracking-wider ${t.heading}`}>Before you start</p>
                <ul className="mt-3 flex flex-col gap-2.5 text-sm text-slate-600">
                  {requirements.map((item) => (
                    <li key={item} className="flex gap-2.5">
                      <svg className={`mt-0.5 h-4 w-4 shrink-0 ${t.check}`} viewBox="0 0 20 20" fill="currentColor">
                        <path fillRule="evenodd" d="M16.704 4.153a.75.75 0 01.143 1.052l-8 10.5a.75.75 0 01-1.127.075l-4.5-4.5a.75.75 0 011.06-1.06l3.894 3.893 7.48-9.817a.75.75 0 011.05-.143z" clipRule="evenodd" />
                      </svg>
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
              {action}
            </div>

            {extra && <div className="lg:col-span-5">{extra}</div>}
          </div>
        )}

        {error && (
          <div className="mt-5 rounded-xl border border-red-100 bg-red-50 px-4 py-3">
            <FieldError>{error}</FieldError>
            {errorHint && <p className="mt-1 text-xs text-red-500/80">{errorHint}</p>}
          </div>
        )}
      </div>
    </div>
  );
}

/** The big gradient call-to-action button. */
export function ConnectButton({
  tone, loading, children, onClick,
}: { tone: Tone; loading?: boolean; children: ReactNode; onClick: () => void }) {
  const cls = tone === "messenger"
    ? "from-blue-500 to-indigo-600 shadow-blue-500/30 hover:shadow-blue-500/50"
    : "from-pink-500 to-rose-600 shadow-pink-500/30 hover:shadow-pink-500/50";
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={loading}
      className={`flex w-full items-center justify-center gap-2.5 rounded-xl bg-gradient-to-r px-5 py-3.5 text-sm font-bold text-white shadow-lg transition hover:-translate-y-px disabled:cursor-not-allowed disabled:opacity-70 ${cls}`}
    >
      {loading && <Spinner className="h-4 w-4" />}
      {children}
    </button>
  );
}
