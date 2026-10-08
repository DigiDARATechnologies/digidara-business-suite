"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { fetchCurrentUser, readSessionCookie } from "../lib/auth";
import { buttonClasses, Logo, ChannelIcon } from "../components/ui";
import { ThemeToggle } from "../components/ThemeToggle";

/* ─── Data ─────────────────────────────────────────────────────── */

const CHANNELS = [
  {
    channel: "website",
    label: "Website",
    gradient: "from-indigo-500 via-violet-500 to-purple-600",
    glow: "shadow-indigo-500/30",
    bg: "bg-indigo-950/60",
    border: "border-indigo-500/30",
    desc: "Embed a smart chat widget on any site in under 60 seconds. Capture leads 24/7 — no developer needed.",
    live: true,
  },
  {
    channel: "whatsapp",
    label: "WhatsApp",
    gradient: "from-emerald-500 via-green-500 to-teal-600",
    glow: "shadow-emerald-500/30",
    bg: "bg-emerald-950/60",
    border: "border-emerald-500/30",
    desc: "Reply to WhatsApp messages instantly with an AI that knows your products and policies inside out.",
    live: false,
  },
  {
    channel: "instagram",
    label: "Instagram",
    gradient: "from-pink-500 via-rose-500 to-red-500",
    glow: "shadow-pink-500/30",
    bg: "bg-pink-950/60",
    border: "border-pink-500/30",
    desc: "Turn DM conversations into qualified leads automatically while you focus on creating great content.",
    live: false,
  },
  {
    channel: "messenger",
    label: "Messenger",
    gradient: "from-blue-500 via-cyan-500 to-sky-500",
    glow: "shadow-blue-500/30",
    bg: "bg-blue-950/60",
    border: "border-blue-500/30",
    desc: "Handle Facebook Messenger chats at scale without hiring extra support staff.",
    live: false,
  },
];

const FEATURES = [
  { icon: "✦", title: "AI that sounds like you", desc: "Set tone — Friendly, Professional, Formal. Customers never feel like they're talking to a robot.", accent: "text-violet-400" },
  { icon: "◈", title: "Teach it your business", desc: "Paste a FAQ or upload a PDF. Your agent answers from your real content, not generic guesses.", accent: "text-indigo-400" },
  { icon: "⬡", title: "Leads land automatically", desc: "Every conversation creates a lead in your pipeline. Nothing falls through the cracks, even at 3 AM.", accent: "text-fuchsia-400" },
  { icon: "⚡", title: "Live in under 5 minutes", desc: "No engineers, no integrations. One script tag on your site and you're capturing leads.", accent: "text-amber-400" },
  { icon: "◎", title: "Unified dashboard", desc: "All leads across every channel in one place — stage, contact details, and conversation history.", accent: "text-cyan-400" },
  { icon: "⬟", title: "Enterprise-grade isolation", desc: "Every tenant's data is strictly isolated. Your leads and conversations are never shared.", accent: "text-emerald-400" },
];

const STEPS = [
  { n: "01", title: "Create your agent", desc: "Pick a name, set the tone, and add ground rules. Takes two minutes.", icon: "🤖" },
  { n: "02", title: "Add your knowledge", desc: "Paste your FAQ or upload a PDF. The agent learns your business instantly.", icon: "📚" },
  { n: "03", title: "Go live & capture leads", desc: "Copy one script tag to your site. Every chat becomes a lead in your dashboard.", icon: "🚀" },
];

const TESTIMONIALS = [
  {
    quote: "We were losing leads overnight. Digidara's agent now handles 80% of enquiries automatically — we wake up to qualified leads every morning.",
    name: "Priya Sharma",
    role: "Founder, StyleCraft Boutique",
    avatar: "P",
    gradient: "from-fuchsia-500 to-indigo-600",
  },
  {
    quote: "Setting up took less time than writing our last email. The WhatsApp automation is a game-changer for our restaurant bookings.",
    name: "Rahul Mehta",
    role: "Owner, Spice Route Restaurant",
    avatar: "R",
    gradient: "from-emerald-500 to-cyan-600",
  },
  {
    quote: "Our support load dropped 60% in the first week. The AI handles FAQs perfectly and only escalates complex issues to our team.",
    name: "Anjali Patel",
    role: "Head of Customer Success, TechFlow",
    avatar: "A",
    gradient: "from-orange-500 to-rose-600",
  },
];

const STATS = [
  { value: "500+", label: "Businesses live" },
  { value: "2M+", label: "Conversations handled" },
  { value: "60%", label: "Support load reduced" },
  { value: "< 5 min", label: "Average setup time" },
];

/* ─── Component ─────────────────────────────────────────────────── */

export default function HomePage() {
  const router = useRouter();
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    const token = readSessionCookie();
    if (!token) { setChecked(true); return; }
    fetchCurrentUser(token).then((u) => {
      if (u) router.replace("/dashboard");
      else setChecked(true);
    });
  }, [router]);

  if (!checked) return null;

  return (
    <div className="tn-dark relative flex min-h-screen flex-col overflow-hidden bg-[#080818]">

      {/* ── Ambient background ────────────────────── */}
      <div aria-hidden className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -top-40 left-1/2 h-[700px] w-[900px] -translate-x-1/2 rounded-full bg-indigo-700/20 blur-[120px]" />
        <div className="absolute left-[-10%] top-[30%] h-[400px] w-[500px] rounded-full bg-fuchsia-700/15 blur-[100px]" />
        <div className="absolute right-[-5%] top-[50%] h-[350px] w-[450px] rounded-full bg-violet-700/10 blur-[100px]" />
        <div className="absolute bottom-0 left-1/2 h-[300px] w-[600px] -translate-x-1/2 rounded-full bg-indigo-600/10 blur-[80px]" />
        {/* Grid overlay */}
        <div
          className="absolute inset-0 opacity-[0.03]"
          style={{
            backgroundImage: `linear-gradient(rgba(255,255,255,0.6) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.6) 1px, transparent 1px)`,
            backgroundSize: "60px 60px",
          }}
        />
      </div>

      {/* ── Nav ──────────────────────────────────── */}
      <header className="relative z-30 border-b border-white/5 bg-black/20 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <img src="/dilogo.png" alt="Digidara" className="h-9 w-9 rounded-full object-contain drop-shadow-md" />
            <span className="text-base font-bold tracking-tight text-white">Digidara</span>
          </div>
          <nav className="hidden items-center gap-8 sm:flex">
            <a href="#features" className="text-sm text-slate-400 transition hover:text-white">Features</a>
            <a href="#channels" className="text-sm text-slate-400 transition hover:text-white">Channels</a>
            <a href="#how" className="text-sm text-slate-400 transition hover:text-white">How it works</a>
          </nav>
          <div className="flex items-center gap-3">
            <ThemeToggle />
            <Link href="/login" className="text-sm font-medium text-slate-300 transition hover:text-white">
              Log in
            </Link>
            <Link
              href="/signup"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 to-fuchsia-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-indigo-500/25 transition hover:-translate-y-px hover:shadow-indigo-500/40"
            >
              Get started free
            </Link>
          </div>
        </div>
      </header>

      {/* ── Hero ─────────────────────────────────── */}
      <section className="relative z-10 mx-auto flex w-full max-w-5xl flex-col items-center px-6 pb-20 pt-20 text-center sm:pt-28">
        {/* Badge */}
        <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-4 py-1.5 backdrop-blur-sm">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-indigo-400" />
          <span className="text-xs font-semibold text-indigo-300">AI-powered sales automation · Now live</span>
        </div>

        {/* Headline */}
        <h1 className="text-5xl font-black tracking-tight text-white sm:text-7xl lg:text-8xl">
          Turn every chat into
          <br />
          <span className="bg-gradient-to-r from-indigo-400 via-violet-400 to-fuchsia-400 bg-clip-text text-transparent">
            a qualified lead
          </span>
        </h1>

        <p className="mx-auto mt-6 max-w-2xl text-balance text-lg text-slate-400 sm:text-xl">
          Deploy an AI agent for your business in minutes. It handles conversations on your website, WhatsApp, Instagram and Messenger — while every lead lands in your CRM automatically.
        </p>

        {/* CTAs */}
        <div className="mt-10 flex flex-col items-center gap-4 sm:flex-row">
          <Link
            href="/signup"
            className="group relative inline-flex items-center gap-2 overflow-hidden rounded-2xl bg-gradient-to-r from-indigo-500 via-violet-500 to-fuchsia-500 px-8 py-4 text-base font-bold text-white shadow-2xl shadow-indigo-500/30 transition hover:-translate-y-0.5 hover:shadow-indigo-500/50"
          >
            <span className="relative z-10">Start for free</span>
            <svg className="relative z-10 h-4 w-4 transition group-hover:translate-x-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M13.5 4.5L21 12m0 0l-7.5 7.5M21 12H3" />
            </svg>
            <span className="absolute inset-0 bg-white opacity-0 transition group-hover:opacity-10" />
          </Link>
          <Link
            href="/login"
            className="inline-flex items-center gap-2 rounded-2xl border border-white/10 bg-white/5 px-8 py-4 text-base font-semibold text-white backdrop-blur-sm transition hover:border-white/20 hover:bg-white/10"
          >
            Log in to dashboard
          </Link>
        </div>

        <p className="mt-4 text-xs text-slate-500">No credit card required · Set up in under 5 minutes · Cancel anytime</p>

        {/* Social proof */}
        <div className="mt-8 flex items-center gap-4">
          <div className="flex -space-x-2.5">
            {[
              "from-fuchsia-500 to-indigo-600",
              "from-emerald-500 to-cyan-600",
              "from-amber-500 to-orange-600",
              "from-violet-500 to-purple-600",
              "from-rose-500 to-pink-600",
            ].map((g, i) => (
              <span key={i} className={`flex h-9 w-9 items-center justify-center rounded-full border-2 border-[#080818] bg-gradient-to-br ${g} text-xs font-bold text-white shadow-md`}>
                {["P","R","A","S","M"][i]}
              </span>
            ))}
          </div>
          <p className="text-sm text-slate-400">
            <span className="font-semibold text-white">500+</span> businesses already growing with Digidara
          </p>
        </div>

        {/* Fake product preview card */}
        <div className="relative mt-16 w-full max-w-4xl">
          {/* Glow behind card */}
          <div className="absolute -inset-4 rounded-3xl bg-gradient-to-r from-indigo-600/20 via-violet-600/20 to-fuchsia-600/20 blur-2xl" />
          <div className="relative overflow-hidden rounded-3xl border border-white/10 bg-white/5 p-1 shadow-2xl backdrop-blur-md">
            {/* Mock dashboard UI */}
            <div className="keep-dark overflow-hidden rounded-2xl bg-[#0f1023]">
              {/* Top bar */}
              <div className="flex items-center gap-3 border-b border-white/5 px-5 py-3">
                <div className="flex gap-1.5">
                  <span className="h-3 w-3 rounded-full bg-red-400/70" />
                  <span className="h-3 w-3 rounded-full bg-amber-400/70" />
                  <span className="h-3 w-3 rounded-full bg-emerald-400/70" />
                </div>
                <div className="mx-auto flex items-center gap-2 rounded-lg border border-white/10 bg-white/5 px-4 py-1">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                  <span className="text-xs text-slate-400">app.digidara.com/dashboard</span>
                </div>
                <div className="w-14" />
              </div>
              {/* Content preview */}
              <div className="flex h-56 sm:h-72">
                {/* Sidebar mock */}
                <div className="w-48 shrink-0 border-r border-white/5 bg-gradient-to-b from-[#111a3d] to-[#1d1450] p-3">
                  <div className="mb-3 flex items-center gap-2 rounded-xl bg-white/10 p-2">
                    <img src="/dilogo.png" alt="Digidara" className="h-7 w-7 rounded-full object-contain" />
                    <div>
                      <div className="h-2 w-16 rounded-full bg-white/40" />
                      <div className="mt-1 h-1.5 w-10 rounded-full bg-white/20" />
                    </div>
                  </div>
                  <div className="mb-1 px-2 py-1">
                    <div className="h-1.5 w-20 rounded-full bg-indigo-300/30" />
                  </div>
                  {[true, false, false, false].map((active, i) => (
                    <div key={i} className={`mb-1 flex items-center gap-2 rounded-lg px-2 py-2 ${active ? "bg-white text-indigo-700" : "opacity-40"}`}>
                      <div className={`h-6 w-6 shrink-0 rounded-md ${active ? "bg-indigo-600" : "bg-white/10"}`} />
                      <div className="h-1.5 w-20 rounded-full bg-current opacity-40" />
                    </div>
                  ))}
                </div>
                {/* Main content mock */}
                <div className="flex-1 p-4">
                  {/* Hero strip */}
                  <div className="mb-3 flex items-center justify-between rounded-2xl bg-gradient-to-r from-indigo-600 to-fuchsia-600 px-5 py-4">
                    <div>
                      <div className="mb-1.5 h-2 w-24 rounded-full bg-white/30" />
                      <div className="h-3 w-16 rounded-full bg-white/70" />
                    </div>
                    <div className="h-8 w-24 rounded-xl bg-white/20" />
                  </div>
                  {/* Stats row */}
                  <div className="mb-3 grid grid-cols-4 gap-2">
                    {[...Array(4)].map((_, i) => (
                      <div key={i} className="rounded-xl bg-white/5 px-3 py-2">
                        <div className="mb-1 h-2 w-12 rounded-full bg-white/20" />
                        <div className="h-1.5 w-8 rounded-full bg-white/10" />
                      </div>
                    ))}
                  </div>
                  {/* Cards */}
                  <div className="grid grid-cols-3 gap-2">
                    {[...Array(3)].map((_, i) => (
                      <div key={i} className="rounded-xl border border-white/5 bg-white/5 p-3">
                        <div className="mb-2 h-7 w-7 rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-500 opacity-60" />
                        <div className="mb-1 h-2 w-16 rounded-full bg-white/30" />
                        <div className="h-1.5 w-10 rounded-full bg-white/15" />
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── Stats ────────────────────────────────── */}
      <section className="relative z-10 mx-auto w-full max-w-5xl px-6 pb-24">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {STATS.map((s) => (
            <div key={s.label} className="flex flex-col items-center gap-1.5 rounded-2xl border border-white/8 bg-white/4 p-6 text-center backdrop-blur-sm">
              <span className="bg-gradient-to-r from-indigo-400 to-fuchsia-400 bg-clip-text text-4xl font-black text-transparent">{s.value}</span>
              <span className="text-xs text-slate-400">{s.label}</span>
            </div>
          ))}
        </div>
      </section>

      {/* ── Channels ─────────────────────────────── */}
      <section id="channels" className="relative z-10 mx-auto w-full max-w-7xl px-6 pb-28">
        <div className="mb-14 text-center">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-fuchsia-500/30 bg-fuchsia-500/10 px-4 py-1.5">
            <span className="text-xs font-semibold text-fuchsia-400">Multi-channel automation</span>
          </div>
          <h2 className="text-4xl font-black text-white sm:text-5xl">One agent. Every channel.</h2>
          <p className="mt-3 text-slate-400">Meet your customers where they already are.</p>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {CHANNELS.map((ch) => (
            <div
              key={ch.label}
              className={`group relative overflow-hidden rounded-3xl border ${ch.border} ${ch.bg} p-6 backdrop-blur-sm transition duration-300 hover:-translate-y-1 hover:shadow-2xl ${ch.glow}`}
            >
              {/* Gradient shimmer on hover */}
              <div className={`absolute inset-0 bg-gradient-to-br ${ch.gradient} opacity-0 transition-opacity duration-300 group-hover:opacity-5`} />
              {/* Coming soon badge */}
              {!ch.live && (
                <span className="absolute right-4 top-4 rounded-full border border-white/10 bg-white/5 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-widest text-white/60">
                  Soon
                </span>
              )}
              {ch.live && (
                <span className="absolute right-4 top-4 flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[10px] font-bold text-emerald-400">
                  <span className="h-1 w-1 rounded-full bg-emerald-400" />Live
                </span>
              )}
              <div className="mb-5 flex h-14 w-14 items-center justify-center transition-transform group-hover:scale-105">
                <ChannelIcon channel={ch.channel} className="h-12 w-12 drop-shadow-xl" />
              </div>
              <p className="mb-2 text-base font-bold text-white">{ch.label}</p>
              <p className="text-sm leading-7 text-slate-400">{ch.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── Features ─────────────────────────────── */}
      <section id="features" className="relative z-10 mx-auto w-full max-w-7xl px-6 pb-28">
        <div className="mb-14 text-center">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-4 py-1.5">
            <span className="text-xs font-semibold text-indigo-400">Everything you need</span>
          </div>
          <h2 className="text-4xl font-black text-white sm:text-5xl">Built for business,<br />not engineers.</h2>
          <p className="mt-3 text-slate-400">Everything you need to automate conversations and fill your pipeline.</p>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => (
            <div
              key={f.title}
              className="group relative overflow-hidden rounded-3xl border border-white/8 bg-white/3 p-7 backdrop-blur-sm transition duration-300 hover:border-white/15 hover:bg-white/6"
            >
              <div className="absolute inset-0 bg-gradient-to-br from-indigo-500/0 to-fuchsia-500/0 transition-all duration-300 group-hover:from-indigo-500/5 group-hover:to-fuchsia-500/3" />
              <span className={`relative mb-4 block text-3xl font-black ${f.accent}`}>{f.icon}</span>
              <p className="relative mb-2 text-base font-bold text-white">{f.title}</p>
              <p className="relative text-sm leading-7 text-slate-400">{f.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── How it works ─────────────────────────── */}
      <section id="how" className="relative z-10 mx-auto w-full max-w-5xl px-6 pb-28">
        <div className="mb-14 text-center">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-4 py-1.5">
            <span className="text-xs font-semibold text-emerald-400">Simple setup</span>
          </div>
          <h2 className="text-4xl font-black text-white sm:text-5xl">Live in three steps</h2>
          <p className="mt-3 text-slate-400">No engineering time required. No credit card needed to start.</p>
        </div>
        <div className="relative grid grid-cols-1 gap-6 sm:grid-cols-3">
          {/* Connecting line */}
          <div className="absolute left-1/2 top-10 hidden h-px w-2/3 -translate-x-1/2 bg-gradient-to-r from-transparent via-indigo-500/30 to-transparent sm:block" />
          {STEPS.map((s, i) => (
            <div key={s.n} className="group relative flex flex-col items-center gap-5 text-center">
              <div className="relative">
                <div className="flex h-20 w-20 items-center justify-center rounded-3xl border border-white/10 bg-white/5 text-4xl backdrop-blur-sm transition group-hover:border-indigo-500/40 group-hover:bg-indigo-500/10">
                  {s.icon}
                </div>
                <span className="absolute -right-2 -top-2 flex h-7 w-7 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-500 text-xs font-black text-white shadow-lg">
                  {i + 1}
                </span>
              </div>
              <div>
                <p className="mb-1 text-base font-bold text-white">{s.title}</p>
                <p className="text-sm leading-7 text-slate-400">{s.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ── Testimonials ─────────────────────────── */}
      <section className="relative z-10 mx-auto w-full max-w-7xl px-6 pb-28">
        <div className="mb-14 text-center">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-amber-500/30 bg-amber-500/10 px-4 py-1.5">
            <span className="text-xs font-semibold text-amber-400">Trusted by businesses</span>
          </div>
          <h2 className="text-4xl font-black text-white sm:text-5xl">Real results, real businesses</h2>
        </div>
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-3">
          {TESTIMONIALS.map((t) => (
            <div
              key={t.name}
              className="flex flex-col gap-5 rounded-3xl border border-white/8 bg-white/3 p-7 backdrop-blur-sm transition hover:border-white/15"
            >
              <div className="flex gap-0.5">
                {[...Array(5)].map((_, i) => (
                  <svg key={i} className="h-4 w-4 text-amber-400" viewBox="0 0 20 20" fill="currentColor">
                    <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
                  </svg>
                ))}
              </div>
              <p className="flex-1 text-sm leading-8 text-slate-300">&ldquo;{t.quote}&rdquo;</p>
              <div className="flex items-center gap-3 border-t border-white/5 pt-5">
                <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br ${t.gradient} text-sm font-bold text-white shadow-lg`}>
                  {t.avatar}
                </span>
                <div>
                  <p className="text-sm font-semibold text-white">{t.name}</p>
                  <p className="text-xs text-slate-500">{t.role}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ── Final CTA ────────────────────────────── */}
      <section className="relative z-10 mx-auto w-full max-w-5xl px-6 pb-24">
        <div className="relative overflow-hidden rounded-3xl border border-white/10 bg-gradient-to-br from-indigo-600/20 via-violet-600/20 to-fuchsia-600/20 p-1 backdrop-blur-sm">
          <div className="keep-dark relative overflow-hidden rounded-[22px] bg-gradient-to-br from-indigo-950 to-[#1a0a35] px-10 py-16 text-center">
            <div aria-hidden className="absolute left-1/2 top-0 h-64 w-64 -translate-x-1/2 -translate-y-1/2 rounded-full bg-indigo-500/20 blur-3xl" />
            <div aria-hidden className="absolute bottom-0 right-0 h-48 w-48 translate-x-1/4 translate-y-1/4 rounded-full bg-fuchsia-500/20 blur-3xl" />
            <span className="relative mb-4 inline-flex items-center gap-2 rounded-full border border-indigo-400/30 bg-indigo-400/10 px-4 py-1.5 text-xs font-semibold text-indigo-300">
              🎉 Free to start — no credit card needed
            </span>
            <h2 className="relative text-4xl font-black text-white sm:text-5xl">
              Ready to automate<br />your business?
            </h2>
            <p className="relative mt-4 text-lg text-slate-400">
              Join 500+ businesses capturing leads 24/7 across every channel.
            </p>
            <div className="relative mt-8 flex flex-col items-center gap-4 sm:flex-row sm:justify-center">
              <Link
                href="/signup"
                className="group inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-indigo-500 via-violet-500 to-fuchsia-500 px-10 py-4 text-base font-bold text-white shadow-2xl shadow-indigo-500/30 transition hover:-translate-y-0.5 hover:shadow-indigo-500/50"
              >
                Get started free
                <svg className="h-4 w-4 transition group-hover:translate-x-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M13.5 4.5L21 12m0 0l-7.5 7.5M21 12H3" />
                </svg>
              </Link>
              <Link
                href="/login"
                className="inline-flex items-center gap-2 rounded-2xl border border-white/15 bg-white/5 px-10 py-4 text-base font-semibold text-white backdrop-blur-sm transition hover:border-white/25 hover:bg-white/10"
              >
                Log in
              </Link>
            </div>
            <p className="relative mt-4 text-xs text-slate-500">Free plan · No engineers needed · Cancel anytime</p>
          </div>
        </div>
      </section>

      {/* ── Footer ───────────────────────────────── */}
      <footer className="relative z-10 border-t border-white/5 px-6 py-10">
        <div className="mx-auto flex max-w-7xl flex-col items-center gap-6 sm:flex-row sm:justify-between">
          <div className="flex items-center gap-3">
            <img src="/dilogo.png" alt="Digidara" className="h-8 w-8 rounded-full object-contain drop-shadow" />
            <span className="font-bold text-white">Digidara</span>
          </div>
          <nav className="flex flex-wrap items-center justify-center gap-x-8 gap-y-2">
            {[
              { label: "Sign up", href: "/signup" },
              { label: "Log in", href: "/login" },
              { label: "Privacy", href: "/privacy" },
              { label: "Terms", href: "/terms" },
              { label: "Data Deletion", href: "/data-deletion" },
            ].map((l) => (
              <Link key={l.href} href={l.href} className="text-sm text-slate-500 transition hover:text-white">{l.label}</Link>
            ))}
          </nav>
          <p className="text-xs text-slate-600">© 2026 Digidara. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}
