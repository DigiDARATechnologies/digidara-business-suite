"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";
import { fetchCurrentUser, readSessionCookie } from "../lib/auth";
import { BrandLogo } from "../components/BrandLogo";
import { ChannelIcon } from "../components/ui";
import { ThemeToggle } from "../components/ThemeToggle";

/* ─── Small building blocks ─────────────────────────────────────── */

const ICONS: Record<string, string> = {
  chat: "M8 10h8M8 14h5m-9 6l2.5-3H19a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v14z",
  users: "M17 20h5v-1a4 4 0 00-3-3.87M9 20H4v-1a4 4 0 013-3.87m5-5.13a4 4 0 100-8 4 4 0 000 8zm6 3a4 4 0 10-8 0h8z",
  bolt: "M13 2L4 14h7l-1 8 9-12h-7l1-8z",
  check: "M9 12l2 2 4-4m5.6-2A9 9 0 113 12a9 9 0 0118 0z",
  book: "M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253",
  chart: "M4 19V9m6 10V5m6 14v-7m4 7H2",
  card: "M3 10h18M5 6h14a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2zm3 8h3",
  globe: "M3.055 11H5a2 2 0 012 2v1a2 2 0 002 2 2 2 0 012 2v2.945M8 3.935V5.5A2.5 2.5 0 0010.5 8h.5a2 2 0 012 2 2 2 0 104 0 2 2 0 012-2h1.064M15 20.488V18a2 2 0 012-2h3.064M21 12a9 9 0 11-18 0 9 9 0 0118 0z",
  hand: "M7 11.5V14m0-2.5v-6a1.5 1.5 0 013 0m-3 6a1.5 1.5 0 00-3 0v2a7.5 7.5 0 0015 0v-5a1.5 1.5 0 00-3 0m-6-3V11m0-5.5v-1a1.5 1.5 0 013 0v1m0 0V11m0-5.5a1.5 1.5 0 013 0v3.75",
  sparkles: "M5 3v4M3 5h4M6 17v4m-2-2h4m5-16l2.286 6.857L21 12l-5.714 2.143L13 21l-2.286-6.857L5 12l5.714-2.143L13 3z",
  lock: "M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z",
  list: "M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4",
  arrow: "M13.5 4.5L21 12m0 0l-7.5 7.5M21 12H3",
  tick: "M5 13l4 4L19 7",
};

function Icon({ name, className = "h-5 w-5" }: { name: keyof typeof ICONS; className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8} aria-hidden>
      <path strokeLinecap="round" strokeLinejoin="round" d={ICONS[name]} />
    </svg>
  );
}

const GRADIENT_TEXT =
  "bg-gradient-to-r from-indigo-600 via-violet-600 to-fuchsia-600 bg-clip-text text-transparent dark:from-indigo-400 dark:via-violet-400 dark:to-fuchsia-400";
const PRIMARY_BTN =
  "group inline-flex items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-indigo-600 via-violet-600 to-fuchsia-600 px-7 py-3.5 text-base font-bold text-white shadow-lg shadow-indigo-500/25 transition hover:-translate-y-0.5 hover:shadow-xl hover:shadow-indigo-500/35";
const SECONDARY_BTN =
  "inline-flex items-center justify-center gap-2 rounded-2xl border border-line bg-white/70 px-7 py-3.5 text-base font-semibold text-fg backdrop-blur transition hover:-translate-y-0.5 hover:bg-white dark:bg-white/5 dark:hover:bg-white/10";

function SectionHeading({ eyebrow, title, subtitle, tone = "indigo" }: { eyebrow: string; title: ReactNode; subtitle?: string; tone?: "indigo" | "emerald" | "amber" | "fuchsia" }) {
  const tones = {
    indigo: "border-indigo-500/30 bg-indigo-500/10 text-indigo-700 dark:text-indigo-300",
    emerald: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
    amber: "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300",
    fuchsia: "border-fuchsia-500/30 bg-fuchsia-500/10 text-fuchsia-700 dark:text-fuchsia-300",
  };
  return (
    <div className="mx-auto mb-12 max-w-3xl text-center">
      <span className={`mb-4 inline-flex rounded-full border px-4 py-1.5 text-xs font-bold uppercase tracking-wider ${tones[tone]}`}>{eyebrow}</span>
      <h2 className="text-balance text-3xl font-black tracking-tight text-fg sm:text-5xl">{title}</h2>
      {subtitle && <p className="mt-4 text-balance text-lg leading-8 text-fg-2">{subtitle}</p>}
    </div>
  );
}

/** A product screenshot in a browser window. Light and dark captures are swapped with the app theme. */
function Shot({ name, alt, priority = false, single = false }: { name: string; alt: string; priority?: boolean; single?: boolean }) {
  const common = { width: 1440, height: 900, loading: priority ? ("eager" as const) : ("lazy" as const), decoding: "async" as const };
  return (
    <div className="overflow-hidden rounded-2xl border border-line bg-white shadow-2xl shadow-indigo-900/10 dark:bg-[#0b0b22] dark:shadow-black/50">
      <div className="flex items-center gap-2 border-b border-line bg-slate-50 px-4 py-2.5 dark:bg-white/[0.04]">
        <span className="h-2.5 w-2.5 rounded-full bg-red-400/80" />
        <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
        <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
        <span className="ml-3 flex-1 truncate rounded-md bg-white px-3 py-1 text-center text-[11px] text-fg-3 ring-1 ring-line dark:bg-white/5">
          DigiDARA Business · dashboard
        </span>
      </div>
      {single ? (
        <img src={`/landing/${name}.webp`} alt={alt} {...common} className="block h-auto w-full" />
      ) : (
        <>
          <img src={`/landing/${name}-light.webp`} alt={alt} {...common} className="block h-auto w-full dark:hidden" />
          <img src={`/landing/${name}-dark.webp`} alt="" aria-hidden="true" {...common} className="hidden h-auto w-full dark:block" />
        </>
      )}
    </div>
  );
}

function Tick({ children }: { children: ReactNode }) {
  return (
    <li className="flex items-start gap-3 text-fg-2">
      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
        <Icon name="tick" className="h-3 w-3" />
      </span>
      <span>{children}</span>
    </li>
  );
}

/* ─── Content ───────────────────────────────────────────────────── */

const NAV = [
  { label: "Features", href: "#features" },
  { label: "Channels", href: "#channels" },
  { label: "Demo", href: "#demo" },
  { label: "How it works", href: "#how" },
  { label: "Pricing", href: "#pricing" },
  { label: "FAQ", href: "#faq" },
];

const CHANNELS = [
  { channel: "website", label: "Website chat", tone: "from-indigo-500 to-violet-600", points: ["One script tag, live in minutes", "Details form before the chat (optional)", "Your colours, avatar and starter questions", "Works only on the sites you allow"] },
  { channel: "whatsapp", label: "WhatsApp", tone: "from-emerald-500 to-teal-600", points: ["Connect your number in a secure Meta window", "Instant replies, day and night", "Reply yourself any time", "Respects customers who opt out (STOP)"] },
  { channel: "instagram", label: "Instagram DMs", tone: "from-pink-500 to-orange-500", points: ["Turn DMs into qualified leads", "Replies from your own knowledge", "No Facebook Page needed", "Hand over to a person in one click"] },
  { channel: "messenger", label: "Facebook Messenger", tone: "from-blue-500 to-cyan-500", points: ["Answer your Page's messages 24/7", "Choose which Page to connect", "Same AI, same dashboard", "Human handoff built in"] },
];

const FEATURES = [
  { icon: "sparkles", title: "AI that sounds like your brand", desc: "Choose the tone, add your own instructions, a welcome message, brand colour, avatar and one-tap starter questions.", color: "text-violet-600 bg-violet-500/10 dark:text-violet-300" },
  { icon: "book", title: "Learns from your content", desc: "Paste text or upload a PDF. Answers come from your real prices, policies and FAQs, and it tells customers honestly when it doesn't know.", color: "text-indigo-600 bg-indigo-500/10 dark:text-indigo-300" },
  { icon: "chat", title: "One brain, four channels", desc: "Website, WhatsApp, Instagram and Messenger share the same knowledge, tone and dashboard. Set it up once.", color: "text-emerald-600 bg-emerald-500/10 dark:text-emerald-300" },
  { icon: "check", title: "Lead capture that validates", desc: "Show a details form before the chat, or let the AI ask naturally. Emails, names, numbers and phones are checked as they're typed. Indian mobiles by default, other countries supported.", color: "text-fuchsia-600 bg-fuchsia-500/10 dark:text-fuchsia-300" },
  { icon: "users", title: "Scored leads with an AI summary", desc: "Every lead is rated Hot, Warm or Cold, with a short summary of what they want, and pushed to your CRM with automatic retries.", color: "text-amber-600 bg-amber-500/10 dark:text-amber-300" },
  { icon: "chat", title: "A real conversations inbox", desc: "Read every chat across all channels. Search messages, names and phone numbers, and filter by who is waiting for a person.", color: "text-sky-600 bg-sky-500/10 dark:text-sky-300" },
  { icon: "hand", title: "Jump in any time", desc: "Reply from the dashboard on every channel. The AI pauses so customers only hear from you. Hand back with one click.", color: "text-rose-600 bg-rose-500/10 dark:text-rose-300" },
  { icon: "bolt", title: "Smart human handoff", desc: "When a customer asks for a person, wants to cancel or is ready to pay, the AI flags it, emails you the reason and steps aside. Pause an agent any time with your own away message.", color: "text-orange-600 bg-orange-500/10 dark:text-orange-300" },
  { icon: "chart", title: "Analytics at a glance", desc: "Conversations, leads, hot leads, conversion and usage by day and by channel, compared with the previous period.", color: "text-cyan-600 bg-cyan-500/10 dark:text-cyan-300" },
  { icon: "card", title: "Simple pay-as-you-go credits", desc: "Start with free trial credits, then top up online. See usage per agent and get warned before credits run out. No monthly lock-in.", color: "text-teal-600 bg-teal-500/10 dark:text-teal-300" },
  { icon: "lock", title: "Secure by design", desc: "Every business's data is isolated, channel access tokens are encrypted, your widget only runs on allowed websites, and rate limits protect your account.", color: "text-emerald-600 bg-emerald-500/10 dark:text-emerald-300" },
  { icon: "list", title: "Guided setup", desc: "Each agent shows a checklist of exactly what's left, and one click takes you to the step. Works on any device, in light or dark mode.", color: "text-indigo-600 bg-indigo-500/10 dark:text-indigo-300" },
];

const SHOWCASE = [
  {
    id: "overview", tab: "Dashboard", shot: "overview", single: false,
    title: "Your whole business at a glance",
    text: "See how many people wrote in, how many became leads and how your credits are being used, with every number compared to the previous period.",
    points: ["Conversations, leads, hot leads and tokens used", "Activity charts by day, plus your lead pipeline", "Credits left and how many days they should last", "A banner that tells you exactly what still needs setup"],
  },
  {
    id: "conversations", tab: "Conversations", shot: "conversations", single: false,
    title: "Read every chat. Jump in any time.",
    text: "Every conversation from every channel in one inbox. When a customer needs a person, reply right there and the AI steps aside until you hand it back.",
    points: ["Your replies are marked “You”, the AI's are marked “AI assistant”", "Take over and Resume AI with one click", "Customer contact details, lead score and AI summary beside the chat", "On the website, your reply reaches the visitor live"],
  },
  {
    id: "leads", tab: "Leads", shot: "leads", single: false,
    title: "Leads you can actually call",
    text: "Contacts are collected and checked as customers chat, scored by buying intent and summarised, so your team knows who to call first.",
    points: ["Hot, Warm and Cold scoring with the reason", "Phone, email and name validated before they're saved", "A short AI summary of every conversation", "Stages from New to Won, synced to your CRM"],
  },
  {
    id: "agents", tab: "Agents", shot: "agents", single: false,
    title: "Launch an agent in minutes",
    text: "Create one agent per channel, teach it your business and connect it. Every agent card shows whether it is running and what is left to do.",
    points: ["Live status: running, paused or not connected", "Pause and resume with a switch, with your own away message", "A one-click checklist for anything unfinished", "Connect WhatsApp, Instagram and Messenger from the dashboard"],
  },
  {
    id: "widget", tab: "Website chat", shot: "widget", single: true,
    title: "A chat widget that looks like yours",
    text: "Add one line of code to your site. Choose your colour and avatar, add starter questions and decide whether visitors share their details first.",
    points: ["Replies in seconds with bold text, lists and links", "Starter-question chips to get conversations going", "Optional details form with instant validation", "Locked to your own websites"],
  },
];

const STEPS = [
  { n: "1", title: "Create your agent", desc: "Name it, pick a tone and add your ground rules. Two minutes.", icon: "sparkles" as const },
  { n: "2", title: "Teach it your business", desc: "Paste your FAQ or upload a PDF. It learns your prices and policies.", icon: "book" as const },
  { n: "3", title: "Connect your channels", desc: "Paste one script on your site, or connect WhatsApp, Instagram and Messenger.", icon: "globe" as const },
  { n: "4", title: "Go live and follow up", desc: "Leads and chats land in your dashboard. Jump in whenever you want.", icon: "bolt" as const },
];

const INDUSTRIES = [
  { e: "✈️", t: "Travel & tourism" }, { e: "🍽️", t: "Restaurants & cafes" }, { e: "🏠", t: "Real estate" }, { e: "🩺", t: "Clinics & salons" },
  { e: "🎓", t: "Education & coaching" }, { e: "🛍️", t: "Online stores" }, { e: "💍", t: "Events & weddings" }, { e: "🏋️", t: "Gyms & studios" },
];

const PACKS = [
  { name: "Starter", price: "₹149", tokens: "500K", note: "To try it on real customers", popular: false },
  { name: "Growth", price: "₹499", tokens: "2M", note: "For a busy website and WhatsApp", popular: true },
  { name: "Scale", price: "₹1,999", tokens: "10M", note: "For high-volume businesses", popular: false },
];

const FAQS = [
  { q: "Which channels does it work on?", a: "Your website (a chat widget), WhatsApp, Instagram direct messages and Facebook Messenger. You get one agent per channel, all sharing the same dashboard." },
  { q: "Do I need technical skills?", a: "No. You create an agent, add your knowledge and either paste one line of code on your site or click Connect for WhatsApp, Instagram or Messenger. A checklist shows what is left." },
  { q: "What do I need to connect WhatsApp, Instagram and Messenger?", a: "A WhatsApp Business number and a Facebook (Meta) business login for WhatsApp, a Professional Instagram account for Instagram, and a Facebook Page for Messenger. You sign in through Meta's own secure window, so we never see your password." },
  { q: "Can the AI make things up?", a: "It is instructed to answer only from your knowledge and to say so when it isn't sure. You can read every conversation, and take over with a click." },
  { q: "Can I reply to customers myself?", a: "Yes. Reply from the Conversations page on any channel. The AI pauses in that chat until you click Resume AI. WhatsApp, Instagram and Messenger only allow replies within 24 hours of the customer's last message, and the dashboard tells you when that window is closed." },
  { q: "What happens when I run out of credits?", a: "You are warned as credits run low. If they run out, the agents stop answering with the AI and visitors see a polite message until you top up." },
  { q: "How are phone numbers checked?", a: "Indian mobile numbers by default. You can switch to another country, or accept any country when customers include their country code." },
  { q: "Is my customers' data safe?", a: "Each business's data is kept separate, channel access tokens are encrypted, and your website widget only runs on the domains you allow. You can also request data deletion at any time." },
  { q: "How much does it cost?", a: "You start with free trial credits and no card. After that you buy prepaid credit packs from ₹149 and pay only for what your agents use." },
];

/* ─── Page ──────────────────────────────────────────────────────── */

export default function HomePage() {
  const router = useRouter();
  const [menu, setMenu] = useState(false);
  // The logo is large at the top of the page (like the DigiDARA Business site) and shrinks once you scroll,
  // so a sticky navbar never takes over the screen.
  const [scrolled, setScrolled] = useState(false);
  const [tab, setTab] = useState(SHOWCASE[0].id);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Signed-in users go straight to their dashboard; everyone else sees the page immediately.
  useEffect(() => {
    const token = readSessionCookie();
    if (!token) return;
    fetchCurrentUser(token).then((u) => { if (u) router.replace("/dashboard"); });
  }, [router]);

  const active = SHOWCASE.find((s) => s.id === tab) ?? SHOWCASE[0];

  return (
    <div className="relative min-h-screen overflow-x-clip bg-canvas text-fg">
      {/* ── Ambient background ── */}
      <div aria-hidden className="pointer-events-none absolute inset-x-0 top-0 -z-0 h-[1100px] overflow-hidden">
        <div className="absolute -top-32 left-1/2 h-[560px] w-[900px] -translate-x-1/2 rounded-full bg-indigo-300/40 blur-[120px] dark:bg-indigo-600/25" />
        <div className="absolute -left-24 top-48 h-[380px] w-[460px] rounded-full bg-fuchsia-300/30 blur-[110px] dark:bg-fuchsia-700/20" />
        <div className="absolute -right-24 top-24 h-[420px] w-[480px] rounded-full bg-sky-300/30 blur-[110px] dark:bg-cyan-600/15" />
        <div
          className="absolute inset-0 opacity-[0.5] dark:opacity-[0.25]"
          style={{
            backgroundImage: "linear-gradient(rgba(99,102,241,0.07) 1px, transparent 1px), linear-gradient(90deg, rgba(99,102,241,0.07) 1px, transparent 1px)",
            backgroundSize: "56px 56px",
            maskImage: "linear-gradient(to bottom, black 30%, transparent 95%)",
            WebkitMaskImage: "linear-gradient(to bottom, black 30%, transparent 95%)",
          }}
        />
      </div>

      {/* ── Navbar: solid-ish background that follows the theme, so the transparent logo always sits on it cleanly ── */}
      <header className="sticky top-0 z-40 border-b border-line bg-white/85 backdrop-blur-xl dark:bg-[#070716]/85">
        <div className={`mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 transition-[padding] duration-300 sm:px-8 ${scrolled ? "py-2" : "py-3 sm:py-4"}`}>
          <Link href="/" aria-label="DigiDARA Business home" className="shrink-0">
            <BrandLogo className={`transition-all duration-300 ${scrolled ? "h-11 sm:h-12" : "h-12 sm:h-16 lg:h-20"}`} />
          </Link>
          <nav className="hidden items-center gap-7 lg:flex" aria-label="Main">
            {NAV.map((l) => (
              <a key={l.href} href={l.href} className="text-sm font-medium text-fg-2 transition hover:text-fg">{l.label}</a>
            ))}
          </nav>
          <div className="flex items-center gap-2.5">
            <ThemeToggle />
            <Link href="/login" className="hidden px-2 text-sm font-semibold text-fg-2 transition hover:text-fg sm:inline">Log in</Link>
            <Link href="/signup" className="hidden rounded-xl bg-gradient-to-r from-indigo-600 to-fuchsia-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-indigo-500/25 transition hover:-translate-y-px sm:inline-flex">
              Start free trial
            </Link>
            <button
              type="button"
              onClick={() => setMenu((v) => !v)}
              aria-label="Toggle menu"
              aria-expanded={menu}
              className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-line bg-surface text-fg-2 lg:hidden"
            >
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d={menu ? "M6 18L18 6M6 6l12 12" : "M4 6h16M4 12h16M4 18h16"} />
              </svg>
            </button>
          </div>
        </div>
        {menu && (
          <div className="border-t border-line bg-white px-5 py-4 dark:bg-[#0b0b22] lg:hidden">
            <nav className="flex flex-col gap-1" aria-label="Mobile">
              {NAV.map((l) => (
                <a key={l.href} href={l.href} onClick={() => setMenu(false)} className="rounded-lg px-3 py-2.5 text-sm font-medium text-fg-2 hover:bg-hover hover:text-fg">{l.label}</a>
              ))}
              <div className="mt-2 flex gap-3">
                <Link href="/login" className="flex-1 rounded-xl border border-line px-4 py-2.5 text-center text-sm font-semibold text-fg">Log in</Link>
                <Link href="/signup" className="flex-1 rounded-xl bg-gradient-to-r from-indigo-600 to-fuchsia-600 px-4 py-2.5 text-center text-sm font-bold text-white">Start free</Link>
              </div>
            </nav>
          </div>
        )}
      </header>

      {/* ── Hero ── */}
      <section className="relative z-10 mx-auto max-w-7xl px-5 pb-20 pt-10 sm:px-8 sm:pt-12">
        <div className="mx-auto max-w-4xl text-center">
          <span className="mb-6 inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-4 py-1.5 text-xs font-bold text-indigo-700 dark:text-indigo-300">
            <span className="relative flex h-2 w-2"><span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-indigo-500 opacity-60" /><span className="relative inline-flex h-2 w-2 rounded-full bg-indigo-500" /></span>
            AI chatbot for WhatsApp, Instagram, Messenger &amp; your website
          </span>
          <h1 className="text-balance text-5xl font-black leading-[1.05] tracking-tight sm:text-6xl lg:text-7xl">
            Answer every customer.
            <br className="hidden sm:block" />{" "}
            <span className={GRADIENT_TEXT}>Capture every lead.</span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-balance text-lg leading-8 text-fg-2 sm:text-xl">
            DigiDARA Business gives your company an AI assistant that replies in seconds, learns from your own content, collects verified lead details, and hands the chat to you the moment a customer needs a person.
          </p>
          <div className="mt-8 flex flex-col items-center justify-center gap-3.5 sm:flex-row">
            <Link href="/signup" className={PRIMARY_BTN}>
              Start free trial
              <Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" />
            </Link>
            <a href="#demo" className={SECONDARY_BTN}>
              <svg className="h-5 w-5 text-indigo-600 dark:text-indigo-300" fill="currentColor" viewBox="0 0 20 20"><path d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.5 7.2a.6.6 0 01.9-.5l4.2 2.8a.6.6 0 010 1l-4.2 2.8a.6.6 0 01-.9-.5V7.2z" /></svg>
              See it in action
            </a>
          </div>
          <ul className="mt-6 flex flex-wrap justify-center gap-x-7 gap-y-2 text-sm font-medium text-fg-2">
            {["Free trial credits", "No credit card", "Live in minutes"].map((t) => (
              <li key={t} className="flex items-center gap-2"><span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"><Icon name="tick" className="h-3 w-3" /></span>{t}</li>
            ))}
          </ul>
          <div className="mt-6 flex items-center justify-center gap-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-fg-3">Works on</span>
            {["website", "whatsapp", "instagram", "messenger"].map((c) => (
              <span key={c} className="flex h-10 w-10 items-center justify-center rounded-xl border border-line bg-surface shadow-card"><ChannelIcon channel={c} className="h-6 w-6" /></span>
            ))}
          </div>
        </div>

        {/* large product shot with floating highlights */}
        <div className="relative mx-auto mt-10 max-w-6xl">
          <div aria-hidden className="absolute -inset-4 rounded-[2.5rem] bg-gradient-to-br from-indigo-500/25 via-fuchsia-500/15 to-cyan-500/25 blur-3xl" />
          <div className="relative">
            <Shot name="overview" alt="DigiDARA Business dashboard showing conversations, leads, credits and activity charts" priority />
          </div>
          <div className="lp-float absolute -left-2 top-[14%] hidden items-center gap-3 rounded-2xl border border-line bg-white/95 px-4 py-3 shadow-xl backdrop-blur dark:bg-[#12122e]/95 md:flex lg:-left-10">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-red-500/15 text-lg">🔥</span>
            <div><p className="text-sm font-bold text-fg">New hot lead</p><p className="text-xs text-fg-3">Priya Nair · Goa package</p></div>
          </div>
          <div className="lp-float-slow absolute -right-2 top-[42%] hidden items-center gap-3 rounded-2xl border border-line bg-white/95 px-4 py-3 shadow-xl backdrop-blur dark:bg-[#12122e]/95 md:flex lg:-right-10">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/15"><ChannelIcon channel="whatsapp" className="h-6 w-6" /></span>
            <div><p className="text-sm font-bold text-fg">Replied in 2 seconds</p><p className="text-xs text-fg-3">WhatsApp · 11:42 PM</p></div>
          </div>
          <div className="lp-float absolute -bottom-6 left-[8%] hidden items-center gap-3 rounded-2xl border border-line bg-white/95 px-4 py-3 shadow-xl backdrop-blur dark:bg-[#12122e]/95 md:flex">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/15 text-lg">🙋</span>
            <div><p className="text-sm font-bold text-fg">Customer asked for a person</p><p className="text-xs text-fg-3">You&apos;re notified · AI steps aside</p></div>
          </div>
        </div>
      </section>

      {/* ── Highlights band ── */}
      <section className="relative z-10 border-y border-line bg-white/60 py-10 backdrop-blur dark:bg-white/[0.03]">
        <div className="mx-auto grid max-w-7xl grid-cols-2 gap-8 px-5 text-center sm:px-8 lg:grid-cols-4">
          {[
            { v: "4", l: "channels, one inbox" },
            { v: "24/7", l: "instant replies" },
            { v: "~5 min", l: "to go live" },
            { v: "₹0", l: "to start, free trial credits" },
          ].map((s) => (
            <div key={s.l}>
              <p className={`text-4xl font-black sm:text-5xl ${GRADIENT_TEXT}`}>{s.v}</p>
              <p className="mt-1 text-sm font-medium text-fg-2">{s.l}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── Channels ── */}
      <section id="channels" className="relative z-10 mx-auto max-w-7xl scroll-mt-24 px-5 py-24 sm:px-8">
        <SectionHeading eyebrow="Every channel" title={<>Meet your customers <span className={GRADIENT_TEXT}>wherever they are</span></>} subtitle="One AI agent per channel, all trained on the same knowledge and managed from one dashboard." />
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
          {CHANNELS.map((c) => (
            <div key={c.channel} className="group relative flex flex-col overflow-hidden rounded-3xl border border-line bg-surface p-6 shadow-card transition duration-300 hover:-translate-y-1 hover:shadow-xl">
              <div aria-hidden className={`absolute -right-10 -top-10 h-32 w-32 rounded-full bg-gradient-to-br ${c.tone} opacity-15 blur-2xl transition group-hover:opacity-30`} />
              <span className="relative mb-5 flex h-14 w-14 items-center justify-center rounded-2xl border border-line bg-white shadow-sm dark:bg-white/5"><ChannelIcon channel={c.channel} className="h-9 w-9" /></span>
              <h3 className="relative text-lg font-bold text-fg">{c.label}</h3>
              <ul className="relative mt-4 space-y-2.5 text-sm">
                {c.points.map((p) => <Tick key={p}>{p}</Tick>)}
              </ul>
            </div>
          ))}
        </div>
      </section>

      {/* ── Features ── */}
      <section id="features" className="relative z-10 scroll-mt-24 bg-white/50 py-24 dark:bg-white/[0.02]">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <SectionHeading eyebrow="Everything included" tone="fuchsia" title={<>Everything you need to <span className={GRADIENT_TEXT}>turn chats into customers</span></>} subtitle="No add-ons and no developers. Every feature below is already in your dashboard." />
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <div key={f.title} className="group rounded-3xl border border-line bg-surface p-7 shadow-card transition duration-300 hover:-translate-y-1 hover:shadow-xl">
                <span className={`mb-5 flex h-12 w-12 items-center justify-center rounded-2xl ${f.color}`}><Icon name={f.icon as keyof typeof ICONS} className="h-6 w-6" /></span>
                <h3 className="text-lg font-bold text-fg">{f.title}</h3>
                <p className="mt-2 text-sm leading-7 text-fg-2">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Product demo ── */}
      <section id="demo" className="relative z-10 mx-auto max-w-7xl scroll-mt-24 px-5 py-24 sm:px-8">
        <SectionHeading eyebrow="See it in action" tone="emerald" title={<>A look inside <span className={GRADIENT_TEXT}>your new dashboard</span></>} subtitle="Real screens from the product, shown with a fictional travel company." />
        <div className="mb-10 flex flex-wrap justify-center gap-2" role="tablist" aria-label="Product screens">
          {SHOWCASE.map((s) => (
            <button
              key={s.id}
              type="button"
              role="tab"
              aria-selected={tab === s.id}
              onClick={() => setTab(s.id)}
              className={`rounded-full border px-5 py-2 text-sm font-semibold transition ${
                tab === s.id
                  ? "border-transparent bg-gradient-to-r from-indigo-600 to-fuchsia-600 text-white shadow-md shadow-indigo-500/25"
                  : "border-line bg-surface text-fg-2 hover:text-fg"
              }`}
            >
              {s.tab}
            </button>
          ))}
        </div>
        <div key={active.id} className="grid animate-fade-in-up items-center gap-10 lg:grid-cols-[0.8fr_1.4fr]">
          <div>
            <h3 className="text-balance text-3xl font-black tracking-tight text-fg sm:text-4xl">{active.title}</h3>
            <p className="mt-4 text-lg leading-8 text-fg-2">{active.text}</p>
            <ul className="mt-6 space-y-3.5">
              {active.points.map((p) => <Tick key={p}>{p}</Tick>)}
            </ul>
            <Link href="/signup" className={`${PRIMARY_BTN} mt-8`}>Try it free<Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" /></Link>
          </div>
          <Shot name={active.shot} single={active.single} alt={`${active.tab}: ${active.title}`} />
        </div>
      </section>

      {/* ── How it works ── */}
      <section id="how" className="relative z-10 scroll-mt-24 bg-white/50 py-24 dark:bg-white/[0.02]">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <SectionHeading eyebrow="Simple setup" tone="amber" title={<>From sign-up to <span className={GRADIENT_TEXT}>first lead in minutes</span></>} subtitle="No engineers. No complicated integrations." />
          <div className="relative grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            <div aria-hidden className="absolute left-[12%] right-[12%] top-9 hidden h-px bg-gradient-to-r from-transparent via-indigo-500/40 to-transparent lg:block" />
            {STEPS.map((s) => (
              <div key={s.n} className="relative flex flex-col items-center rounded-3xl border border-line bg-surface p-7 text-center shadow-card">
                <span className="relative mb-5 flex h-[4.5rem] w-[4.5rem] items-center justify-center rounded-3xl bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-white shadow-lg shadow-indigo-500/30">
                  <Icon name={s.icon} className="h-8 w-8" />
                  <span className="absolute -right-2 -top-2 flex h-7 w-7 items-center justify-center rounded-full bg-white text-xs font-black text-indigo-600 shadow ring-2 ring-indigo-500/30 dark:bg-[#12122e] dark:text-indigo-300">{s.n}</span>
                </span>
                <h3 className="text-lg font-bold text-fg">{s.title}</h3>
                <p className="mt-2 text-sm leading-7 text-fg-2">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Industries ── */}
      <section className="relative z-10 mx-auto max-w-7xl px-5 py-24 sm:px-8">
        <SectionHeading eyebrow="Built for every business" tone="indigo" title={<>Any business that <span className={GRADIENT_TEXT}>talks to customers</span></>} subtitle="If people ask you questions on WhatsApp, Instagram, Messenger or your website, your assistant can answer them." />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {INDUSTRIES.map((i) => (
            <div key={i.t} className="flex items-center gap-3 rounded-2xl border border-line bg-surface px-5 py-4 shadow-card transition hover:-translate-y-0.5 hover:shadow-lg">
              <span className="text-2xl" aria-hidden>{i.e}</span>
              <span className="text-sm font-semibold text-fg">{i.t}</span>
            </div>
          ))}
        </div>
      </section>

      {/* ── Pricing ── */}
      <section id="pricing" className="relative z-10 scroll-mt-24 bg-white/50 py-24 dark:bg-white/[0.02]">
        <div className="mx-auto max-w-6xl px-5 sm:px-8">
          <SectionHeading eyebrow="Pricing" tone="emerald" title={<>Start free. <span className={GRADIENT_TEXT}>Pay only for what you use.</span></>} subtitle="Credits are prepaid and used by your AI replies. Your own replies, and the time an agent is paused, cost nothing." />
          <div className="grid gap-6 lg:grid-cols-4">
            <div className="flex flex-col rounded-3xl border border-line bg-surface p-7 shadow-card">
              <p className="text-sm font-bold uppercase tracking-wider text-fg-3">Free trial</p>
              <p className="mt-3 text-4xl font-black text-fg">₹0</p>
              <p className="mt-1 text-sm text-fg-2">100K trial credits when you sign up</p>
              <ul className="mt-6 flex-1 space-y-3 text-sm"><Tick>All features included</Tick><Tick>No credit card</Tick><Tick>All four channels</Tick></ul>
              <Link href="/signup" className={`${SECONDARY_BTN} mt-7 w-full`}>Start free</Link>
            </div>
            {PACKS.map((p) => (
              <div key={p.name} className={`relative flex flex-col rounded-3xl border p-7 shadow-card ${p.popular ? "border-indigo-500/50 bg-gradient-to-b from-indigo-500/10 to-fuchsia-500/10 shadow-xl shadow-indigo-500/10" : "border-line bg-surface"}`}>
                {p.popular && <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-gradient-to-r from-indigo-600 to-fuchsia-600 px-4 py-1 text-xs font-bold text-white shadow">Most popular</span>}
                <p className="text-sm font-bold uppercase tracking-wider text-fg-3">{p.name}</p>
                <p className="mt-3 text-4xl font-black text-fg">{p.price}</p>
                <p className="mt-1 text-sm text-fg-2">{p.tokens} credits (tokens)</p>
                <p className="mt-4 text-sm text-fg-3">{p.note}</p>
                <ul className="mt-6 flex-1 space-y-3 text-sm"><Tick>All features included</Tick><Tick>Top up whenever you like</Tick><Tick>Usage shown per agent</Tick></ul>
                <Link href="/signup" className={`${p.popular ? PRIMARY_BTN : SECONDARY_BTN} mt-7 w-full`}>Get started</Link>
              </div>
            ))}
          </div>
          <p className="mx-auto mt-8 max-w-2xl text-center text-sm leading-7 text-fg-3">
            One AI reply typically uses a few thousand credits, depending on how much knowledge you add. Prices are in Indian rupees and are paid online. You can see exactly what each agent has used in the dashboard.
          </p>
        </div>
      </section>

      {/* ── FAQ ── */}
      <section id="faq" className="relative z-10 mx-auto max-w-3xl scroll-mt-24 px-5 py-24 sm:px-8">
        <SectionHeading eyebrow="FAQ" tone="amber" title="Questions, answered" />
        <div className="space-y-3">
          {FAQS.map((f) => (
            <details key={f.q} className="group rounded-2xl border border-line bg-surface px-6 py-4 shadow-card open:shadow-lg">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-base font-semibold text-fg">
                {f.q}
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-indigo-500/10 text-indigo-600 transition group-open:rotate-45 dark:text-indigo-300" aria-hidden>
                  <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}><path strokeLinecap="round" d="M12 5v14M5 12h14" /></svg>
                </span>
              </summary>
              <p className="mt-3 text-sm leading-7 text-fg-2">{f.a}</p>
            </details>
          ))}
        </div>
      </section>

      {/* ── Final CTA ── */}
      <section className="relative z-10 mx-auto max-w-6xl px-5 pb-24 sm:px-8">
        <div className="relative overflow-hidden rounded-[2rem] bg-gradient-to-br from-indigo-600 via-violet-600 to-fuchsia-600 px-8 py-16 text-center shadow-2xl shadow-indigo-500/30 sm:px-16">
          <div aria-hidden className="absolute -left-16 -top-16 h-64 w-64 rounded-full bg-white/10 blur-2xl" />
          <div aria-hidden className="absolute -bottom-20 -right-10 h-72 w-72 rounded-full bg-cyan-300/20 blur-3xl" />
          <h2 className="relative text-balance text-3xl font-black text-white sm:text-5xl">Ready to never miss a customer again?</h2>
          <p className="relative mx-auto mt-4 max-w-2xl text-lg text-indigo-100">Set up your first agent today and let it answer, qualify and follow up while you run your business.</p>
          <div className="relative mt-9 flex flex-col items-center justify-center gap-3.5 sm:flex-row">
            <Link href="/signup" className="group inline-flex items-center gap-2 rounded-2xl bg-white px-8 py-4 text-base font-bold text-indigo-700 shadow-xl transition hover:-translate-y-0.5">
              Start free trial<Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" />
            </Link>
            <Link href="/login" className="inline-flex items-center rounded-2xl border border-white/30 bg-white/10 px-8 py-4 text-base font-semibold text-white backdrop-blur transition hover:bg-white/20">Log in</Link>
          </div>
          <p className="relative mt-5 text-sm text-indigo-100/80">Free trial credits · No credit card · Cancel anytime</p>
        </div>
      </section>

      {/* ── Footer ── */}
      <footer className="relative z-10 border-t border-line bg-white/70 py-10 dark:bg-[#070716]/70">
        <div className="mx-auto flex max-w-7xl flex-col items-center gap-6 px-5 sm:px-8 md:flex-row md:justify-between">
          <BrandLogo className="h-14" />
          <nav className="flex flex-wrap items-center justify-center gap-x-7 gap-y-2" aria-label="Footer">
            {[
              { label: "Sign up", href: "/signup" },
              { label: "Log in", href: "/login" },
              { label: "Privacy", href: "/privacy" },
              { label: "Terms", href: "/terms" },
              { label: "Data deletion", href: "/data-deletion" },
            ].map((l) => (
              <Link key={l.href} href={l.href} className="text-sm text-fg-2 transition hover:text-fg">{l.label}</Link>
            ))}
          </nav>
          <p className="text-xs text-fg-3">© 2026 DigiDARA Business. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}
