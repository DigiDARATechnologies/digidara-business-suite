"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { fetchCurrentUser, readSessionCookie } from "../lib/auth";
import { buttonClasses, Logo } from "../components/ui";

const FEATURES = [
  {
    title: "Build an agent in minutes",
    desc: "Name it, set the tone and rules, and it's ready to chat — no code, no setup headaches.",
    icon: (
      <path fillRule="evenodd" d="M10 2a6 6 0 00-6 6v3.586l-.707.707A1 1 0 004 14h12a1 1 0 00.707-1.707L16 11.586V8a6 6 0 00-6-6zM10 18a3 3 0 01-3-3h6a3 3 0 01-3 3z" clipRule="evenodd" />
    ),
  },
  {
    title: "Teach it your business",
    desc: "Paste an FAQ or upload a PDF. Your agent answers from your own content, not generic guesses.",
    icon: (
      <path d="M2 4.5A2.5 2.5 0 014.5 2h6.879a2.5 2.5 0 011.767.732l1.122 1.121A2.5 2.5 0 0115.121 4.5H15.5A2.5 2.5 0 0118 7v6.5A2.5 2.5 0 0115.5 16h-11A2.5 2.5 0 012 13.5v-9z" />
    ),
  },
  {
    title: "Chat on every channel",
    desc: "Embed on your website today, with WhatsApp and Messenger coming next — one agent, everywhere.",
    icon: (
      <path fillRule="evenodd" d="M6.28 5.22a.75.75 0 010 1.06L2.56 10l3.72 3.72a.75.75 0 01-1.06 1.06L.97 10.53a.75.75 0 010-1.06l4.25-4.25a.75.75 0 011.06 0zm7.44 0a.75.75 0 011.06 0l4.25 4.25a.75.75 0 010 1.06l-4.25 4.25a.75.75 0 01-1.06-1.06L17.44 10l-3.72-3.72a.75.75 0 010-1.06zM11.377 2.011a.75.75 0 01.612.867l-2.5 14.5a.75.75 0 01-1.478-.255l2.5-14.5a.75.75 0 01.866-.612z" clipRule="evenodd" />
    ),
  },
  {
    title: "Leads land automatically",
    desc: "Every conversation creates or updates a lead in your pipeline — nothing falls through the cracks.",
    icon: (
      <path d="M10 9a3 3 0 100-6 3 3 0 000 6zM6 8a2 2 0 11-4 0 2 2 0 014 0zM1.49 15.326a.78.78 0 01-.358-.442 3 3 0 014.308-3.516 6.484 6.484 0 00-1.905 3.959c-.023.222-.014.442.025.654a4.97 4.97 0 01-2.07-.655zM16.44 15.98a4.97 4.97 0 002.07-.654.78.78 0 00.357-.442 3 3 0 00-4.308-3.517 6.484 6.484 0 011.907 3.96 2.32 2.32 0 01-.026.654zM18 8a2 2 0 11-4 0 2 2 0 014 0zM5.304 16.19a.844.844 0 01-.277-.71 5 5 0 019.947 0 .843.843 0 01-.277.71A6.975 6.975 0 0110 18a6.974 6.974 0 01-4.696-1.81z" />
    ),
  },
];

const STEPS = [
  { n: "1", title: "Create your agent", desc: "Pick a name, tone, and any rules it should follow." },
  { n: "2", title: "Add your knowledge", desc: "Paste text or upload a PDF so it can answer real questions." },
  { n: "3", title: "Embed & go live", desc: "Paste one script tag on your site and start capturing leads." },
];

export default function HomePage() {
  const router = useRouter();
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    const token = readSessionCookie();
    if (!token) {
      setChecked(true);
      return;
    }
    fetchCurrentUser(token).then((current) => {
      if (current) {
        router.replace("/dashboard");
      } else {
        setChecked(true);
      }
    });
  }, [router]);

  if (!checked) return null;

  return (
    <main className="relative flex min-h-screen flex-col overflow-hidden bg-slate-50">
      <div
        aria-hidden
        className="pointer-events-none absolute left-1/2 top-[-14rem] h-[36rem] w-[64rem] -translate-x-1/2 rounded-full bg-gradient-to-br from-indigo-300/40 via-fuchsia-200/30 to-transparent blur-3xl"
      />

      <header className="relative z-10 flex items-center justify-between px-6 py-6 sm:px-10">
        <Logo />
        <nav className="flex items-center gap-3">
          <Link href="/login" className="text-sm font-medium text-slate-600 hover:text-slate-900">
            Log in
          </Link>
          <Link href="/signup" className={buttonClasses("primary", "px-4 py-2")}>
            Sign up
          </Link>
        </nav>
      </header>

      <section className="relative z-10 mx-auto flex w-full max-w-3xl flex-col items-center gap-6 px-6 pb-20 pt-10 text-center sm:pt-16">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-xs font-medium text-indigo-700 shadow-sm ring-1 ring-inset ring-indigo-600/10">
          <span className="h-1.5 w-1.5 rounded-full bg-indigo-500" />
          AI agents for growing businesses
        </span>
        <h1 className="text-4xl font-bold tracking-tight text-slate-900 sm:text-6xl">
          Turn every conversation
          <br className="hidden sm:block" /> into a{" "}
          <span className="bg-gradient-to-r from-indigo-600 to-fuchsia-600 bg-clip-text text-transparent">lead</span>
        </h1>
        <p className="max-w-xl text-balance text-lg text-slate-600">
          Configure an AI agent for your business, teach it about your products, and let it handle chats on your
          website, WhatsApp, and more &mdash; while every conversation lands in your pipeline automatically.
        </p>
        <div className="mt-2 flex flex-col items-center gap-3 sm:flex-row">
          <Link href="/signup" className={buttonClasses("primary", "px-6 py-3 text-base")}>
            Get started free
          </Link>
          <Link href="/login" className={buttonClasses("secondary", "px-6 py-3 text-base")}>
            Log in
          </Link>
        </div>
        <p className="text-xs text-slate-400">No credit card required · Set up in minutes</p>
      </section>

      <section className="relative z-10 mx-auto grid w-full max-w-5xl grid-cols-1 gap-4 px-6 pb-20 sm:grid-cols-2 lg:grid-cols-4">
        {FEATURES.map((f) => (
          <div
            key={f.title}
            className="flex flex-col gap-3 rounded-2xl border border-slate-200/80 bg-white p-5 text-left shadow-sm shadow-slate-900/[0.03] transition hover:-translate-y-0.5 hover:shadow-md"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
                {f.icon}
              </svg>
            </span>
            <p className="font-semibold text-slate-900">{f.title}</p>
            <p className="text-sm text-slate-500">{f.desc}</p>
          </div>
        ))}
      </section>

      <section className="relative z-10 mx-auto w-full max-w-4xl px-6 pb-24">
        <div className="mb-10 text-center">
          <h2 className="text-2xl font-bold text-slate-900">Live in three steps</h2>
          <p className="mt-1 text-sm text-slate-500">No engineering time required.</p>
        </div>
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-3">
          {STEPS.map((s, i) => (
            <div key={s.n} className="relative flex flex-col items-center gap-3 text-center">
              <span className="flex h-11 w-11 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-500 text-base font-bold text-white shadow-md shadow-indigo-600/30">
                {s.n}
              </span>
              <p className="font-semibold text-slate-900">{s.title}</p>
              <p className="text-sm text-slate-500">{s.desc}</p>
              {i < STEPS.length - 1 && (
                <span className="absolute right-[-1.5rem] top-5 hidden text-slate-300 sm:block">
                  <svg className="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
                    <path fillRule="evenodd" d="M12.293 4.293a1 1 0 011.414 0l5 5a1 1 0 010 1.414l-5 5a1 1 0 01-1.414-1.414L15.586 11H3a1 1 0 110-2h12.586l-3.293-3.293a1 1 0 010-1.414z" clipRule="evenodd" />
                  </svg>
                </span>
              )}
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}
