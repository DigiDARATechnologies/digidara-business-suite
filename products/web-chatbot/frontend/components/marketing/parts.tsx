import Link from "next/link";
import { ReactNode } from "react";
import { Automation, AUTOMATIONS } from "../../lib/marketing";
import { BrandLogo } from "../BrandLogo";
import { ChannelIcon } from "../ui";

export const GRADIENT_TEXT =
  "bg-gradient-to-r from-indigo-600 via-violet-600 to-fuchsia-600 bg-clip-text text-transparent dark:from-indigo-400 dark:via-violet-400 dark:to-fuchsia-400";
export const PRIMARY_BTN =
  "group inline-flex items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-indigo-600 via-violet-600 to-fuchsia-600 px-7 py-3.5 text-base font-bold text-white shadow-lg shadow-indigo-500/25 transition hover:-translate-y-0.5 hover:shadow-xl hover:shadow-indigo-500/35";
export const SECONDARY_BTN =
  "inline-flex items-center justify-center gap-2 rounded-2xl border border-line bg-white/70 px-7 py-3.5 text-base font-semibold text-fg backdrop-blur transition hover:-translate-y-0.5 hover:bg-white dark:bg-white/5 dark:hover:bg-white/10";

const PATHS: Record<string, string> = {
  arrow: "M13.5 4.5L21 12m0 0l-7.5 7.5M21 12H3",
  tick: "M5 13l4 4L19 7",
  bolt: "M13 2L4 14h7l-1 8 9-12h-7l1-8z",
  clock: "M12 6v6l4 2m6-2a10 10 0 11-20 0 10 10 0 0120 0z",
  moon: "M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z",
  users: "M17 20h5v-1a4 4 0 00-3-3.87M9 20H4v-1a4 4 0 013-3.87m5-5.13a4 4 0 100-8 4 4 0 000 8zm6 3a4 4 0 10-8 0h8z",
  book: "M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253",
  hand: "M7 11.5V14m0-2.5v-6a1.5 1.5 0 013 0m-3 6a1.5 1.5 0 00-3 0v2a7.5 7.5 0 0015 0v-5a1.5 1.5 0 00-3 0m-6-3V11m0-5.5v-1a1.5 1.5 0 013 0v1m0 0V11m0-5.5a1.5 1.5 0 013 0v3.75",
  chart: "M4 19V9m6 10V5m6 14v-7m4 7H2",
  card: "M3 10h18M5 6h14a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2zm3 8h3",
  chat: "M8 10h8M8 14h5m-9 6l2.5-3H19a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v14z",
  sparkles: "M5 3v4M3 5h4M6 17v4m-2-2h4m5-16l2.286 6.857L21 12l-5.714 2.143L13 21l-2.286-6.857L5 12l5.714-2.143L13 3z",
};

export function Icon({ name, className = "h-5 w-5" }: { name: keyof typeof PATHS; className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8} aria-hidden>
      <path strokeLinecap="round" strokeLinejoin="round" d={PATHS[name]} />
    </svg>
  );
}

export function SectionHeading({ eyebrow, title, subtitle }: { eyebrow: string; title: ReactNode; subtitle?: string }) {
  return (
    <div className="mx-auto mb-12 max-w-3xl text-center">
      <span className="mb-4 inline-flex rounded-full border border-indigo-500/30 bg-indigo-500/10 px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-indigo-700 dark:text-indigo-300">{eyebrow}</span>
      <h2 className="text-balance text-3xl font-black tracking-tight text-fg sm:text-5xl">{title}</h2>
      {subtitle && <p className="mt-4 text-balance text-lg leading-8 text-fg-2">{subtitle}</p>}
    </div>
  );
}

export function Tick({ children }: { children: ReactNode }) {
  return (
    <li className="flex items-start gap-3 text-fg-2">
      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
        <Icon name="tick" className="h-3 w-3" />
      </span>
      <span>{children}</span>
    </li>
  );
}

/** Soft coloured blobs behind the hero, tinted per automation. */
export function HeroGlow({ glow = "bg-indigo-300/40 dark:bg-indigo-600/25" }: { glow?: string }) {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-x-0 top-0 -z-0 h-[900px] overflow-hidden">
      <div className={`absolute -top-32 left-1/2 h-[520px] w-[860px] -translate-x-1/2 rounded-full blur-[120px] ${glow}`} />
      <div className="absolute -left-24 top-48 h-[360px] w-[440px] rounded-full bg-fuchsia-300/25 blur-[110px] dark:bg-fuchsia-700/15" />
      <div className="absolute -right-24 top-24 h-[400px] w-[460px] rounded-full bg-sky-300/25 blur-[110px] dark:bg-cyan-600/15" />
      <div
        className="absolute inset-0 opacity-[0.5] dark:opacity-[0.22]"
        style={{
          backgroundImage: "linear-gradient(rgba(99,102,241,0.07) 1px, transparent 1px), linear-gradient(90deg, rgba(99,102,241,0.07) 1px, transparent 1px)",
          backgroundSize: "56px 56px",
          maskImage: "linear-gradient(to bottom, black 30%, transparent 95%)",
          WebkitMaskImage: "linear-gradient(to bottom, black 30%, transparent 95%)",
        }}
      />
    </div>
  );
}

const CHAT_THEME: Record<Automation["channel"], { bar: string; title: string; sub: string; customer: string; ai: string; bg: string }> = {
  website: { bar: "from-indigo-600 to-violet-600", title: "Your business", sub: "Replies in seconds", customer: "bg-indigo-600 text-[#ffffff]", ai: "bg-[#ffffff] text-[#1e293b] ring-1 ring-[#e2e8f0]", bg: "bg-[#f8fafc]" },
  whatsapp: { bar: "from-emerald-600 to-teal-600", title: "Your business", sub: "online", customer: "bg-[#ffffff] text-[#1e293b] shadow-sm", ai: "bg-[#d9fdd3] text-[#1e293b] shadow-sm", bg: "bg-[#efeae2]" },
  instagram: { bar: "from-pink-600 to-orange-500", title: "your.brand", sub: "Active now", customer: "bg-[#e2e8f0] text-[#1e293b]", ai: "bg-gradient-to-r from-violet-600 to-pink-600 text-[#ffffff]", bg: "bg-[#ffffff]" },
  messenger: { bar: "from-blue-600 to-cyan-500", title: "Your Page", sub: "Typically replies instantly", customer: "bg-[#e2e8f0] text-[#1e293b]", ai: "bg-blue-600 text-[#ffffff]", bg: "bg-[#ffffff]" },
};

/** An example conversation in a phone frame, styled like the channel. Bubbles appear one after another. */
export function ChatMockup({ automation, className = "" }: { automation: Automation; className?: string }) {
  const t = CHAT_THEME[automation.channel];
  return (
    <div className={`relative mx-auto w-full max-w-[340px] ${className}`}>
      <div aria-hidden className={`absolute -inset-6 rounded-[3rem] bg-gradient-to-br ${automation.tone} opacity-25 blur-3xl`} />
      <div className="relative overflow-hidden rounded-[2.2rem] border-[6px] border-[#0f172a] bg-[#0f172a] shadow-2xl shadow-indigo-900/30 dark:border-[#334155]">
        <div className={`flex items-center gap-3 bg-gradient-to-r px-4 py-3 text-[#ffffff] ${t.bar}`}>
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#ffffff]"><ChannelIcon channel={automation.channel} className="h-6 w-6" /></span>
          <div className="leading-tight">
            <p className="text-sm font-bold">{t.title}</p>
            <p className="text-[11px] text-[#ffffff]/80">{t.sub}</p>
          </div>
        </div>
        <div className={`flex min-h-[380px] flex-col gap-2.5 px-3 py-4 ${t.bg}`}>
          {automation.chat.map((m, i) => (
            <div
              key={i}
              className={`lp-bubble max-w-[82%] rounded-2xl px-3.5 py-2 text-[13px] leading-5 ${m.from === "customer" ? `self-start ${t.customer}` : `self-end ${t.ai}`}`}
              style={{ animationDelay: `${0.5 + i * 1.1}s` }}
            >
              {m.text}
            </div>
          ))}
        </div>
      </div>
      <p className="mt-3 text-center text-[11px] text-fg-3">Example conversation</p>
    </div>
  );
}

/** The four automations as cards, each linking to its own page. `exclude` hides the current page's automation. */
export function AutomationCards({ exclude }: { exclude?: string }) {
  const list = AUTOMATIONS.filter((a) => a.slug !== exclude);
  return (
    <div className={`grid gap-5 sm:grid-cols-2 ${list.length === 4 ? "xl:grid-cols-4" : "lg:grid-cols-3"}`}>
      {list.map((a) => (
        <Link key={a.slug} href={`/${a.slug}`} className="group relative flex flex-col overflow-hidden rounded-3xl border border-line bg-surface p-6 shadow-card transition duration-300 hover:-translate-y-1.5 hover:shadow-xl">
          <div aria-hidden className={`absolute -right-10 -top-10 h-36 w-36 rounded-full bg-gradient-to-br ${a.tone} opacity-15 blur-2xl transition group-hover:opacity-35`} />
          <span className="relative mb-5 flex h-14 w-14 items-center justify-center rounded-2xl border border-line bg-white shadow-sm dark:bg-white/5"><ChannelIcon channel={a.channel} className="h-9 w-9" /></span>
          <h3 className="relative text-lg font-bold leading-snug text-fg">{a.name}</h3>
          <p className="relative mt-2 flex-1 text-sm leading-6 text-fg-2">{a.short}</p>
          <span className="relative mt-5 inline-flex items-center gap-1.5 text-sm font-bold text-indigo-600 dark:text-indigo-300">
            See how it works <Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-1" />
          </span>
        </Link>
      ))}
    </div>
  );
}

const PACKS = [
  { name: "Starter", price: "₹149", tokens: "500K", note: "To try it on real customers", popular: false },
  { name: "Growth", price: "₹499", tokens: "2M", note: "For a busy website and WhatsApp", popular: true },
  { name: "Scale", price: "₹1,999", tokens: "10M", note: "For high-volume businesses", popular: false },
];

export function Pricing() {
  return (
    <section id="pricing" className="relative z-10 scroll-mt-24 bg-white/50 py-24 dark:bg-white/[0.02]">
      <div className="mx-auto max-w-6xl px-5 sm:px-8">
        <SectionHeading eyebrow="Pricing" title={<>Start free. <span className={GRADIENT_TEXT}>Pay only for what you use.</span></>} subtitle="Credits are prepaid and used by your AI replies. Your own replies, and the time an agent is paused, cost nothing." />
        <div className="grid gap-6 lg:grid-cols-4">
          <div className="flex flex-col rounded-3xl border border-line bg-surface p-7 shadow-card">
            <p className="text-sm font-bold uppercase tracking-wider text-fg-3">Free trial</p>
            <p className="mt-3 text-4xl font-black text-fg">₹0</p>
            <p className="mt-1 text-sm text-fg-2">100K trial credits when you sign up</p>
            <ul className="mt-6 flex-1 space-y-3 text-sm"><Tick>All features included</Tick><Tick>No credit card</Tick><Tick>All four automations</Tick></ul>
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
          One AI reply typically uses a few thousand credits, depending on how much knowledge you add. Prices are in Indian rupees and paid online. See what each agent has used in your dashboard.
        </p>
      </div>
    </section>
  );
}

export function FaqList({ items }: { items: { q: string; a: string }[] }) {
  return (
    <div className="space-y-3">
      {items.map((f) => (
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
  );
}

export function FinalCta({ title = "Ready to never miss a customer again?", text = "Set up your first agent today and let it answer, qualify and follow up while you run your business." }: { title?: string; text?: string }) {
  return (
    <section className="relative z-10 mx-auto max-w-6xl px-5 pb-24 sm:px-8">
      <div className="relative overflow-hidden rounded-[2rem] bg-gradient-to-br from-indigo-600 via-violet-600 to-fuchsia-600 px-8 py-16 text-center shadow-2xl shadow-indigo-500/30 sm:px-16">
        <div aria-hidden className="absolute -left-16 -top-16 h-64 w-64 rounded-full bg-white/10 blur-2xl" />
        <div aria-hidden className="absolute -bottom-20 -right-10 h-72 w-72 rounded-full bg-cyan-300/20 blur-3xl" />
        <h2 className="relative text-balance text-3xl font-black text-white sm:text-5xl">{title}</h2>
        <p className="relative mx-auto mt-4 max-w-2xl text-lg text-indigo-100">{text}</p>
        <div className="relative mt-9 flex flex-col items-center justify-center gap-3.5 sm:flex-row">
          <Link href="/signup" className="group lp-pulse inline-flex items-center gap-2 rounded-2xl bg-white px-8 py-4 text-base font-bold text-indigo-700 shadow-xl transition hover:-translate-y-0.5">
            Start free trial<Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" />
          </Link>
          <Link href="/login" className="inline-flex items-center rounded-2xl border border-white/30 bg-white/10 px-8 py-4 text-base font-semibold text-white backdrop-blur transition hover:bg-white/20">Log in</Link>
        </div>
        <p className="relative mt-5 text-sm text-indigo-100/80">Free trial credits · No credit card · Live in minutes</p>
      </div>
    </section>
  );
}

export function MarketingFooter() {
  const legal = [
    { label: "Help centre", href: "/help" },
    { label: "Privacy", href: "/privacy" },
    { label: "Terms", href: "/terms" },
    { label: "Refunds", href: "/refund" },
    { label: "Cookies", href: "/cookies" },
    { label: "Data deletion", href: "/data-deletion" },
    { label: "Contact", href: "/contact" },
  ];
  return (
    <footer className="relative z-10 border-t border-line bg-white/70 py-12 dark:bg-[#070716]/70">
      <div className="mx-auto grid max-w-7xl gap-10 px-5 sm:px-8 md:grid-cols-[1.2fr_1fr_1fr]">
        <div>
          <BrandLogo className="h-14" />
          <p className="mt-4 max-w-xs text-sm leading-6 text-fg-2">AI assistants for your website, WhatsApp, Instagram and Facebook Messenger. Answer every customer and capture every lead.</p>
        </div>
        <nav aria-label="Automations">
          <p className="mb-3 text-xs font-bold uppercase tracking-wider text-fg-3">Automations</p>
          <ul className="space-y-2">
            {AUTOMATIONS.map((a) => <li key={a.slug}><Link href={`/${a.slug}`} className="text-sm text-fg-2 transition hover:text-fg">{a.name}</Link></li>)}
          </ul>
        </nav>
        <nav aria-label="Company">
          <p className="mb-3 text-xs font-bold uppercase tracking-wider text-fg-3">Company</p>
          <ul className="grid grid-cols-2 gap-x-6 gap-y-2">
            <li><Link href="/signup" className="text-sm text-fg-2 transition hover:text-fg">Sign up</Link></li>
            <li><Link href="/login" className="text-sm text-fg-2 transition hover:text-fg">Log in</Link></li>
            {legal.map((l) => <li key={l.href}><Link href={l.href} className="text-sm text-fg-2 transition hover:text-fg">{l.label}</Link></li>)}
          </ul>
        </nav>
      </div>
      <p className="mx-auto mt-10 max-w-7xl px-5 text-xs text-fg-3 sm:px-8">© {new Date().getFullYear()} DigiDARA Automation, a product of Digidara Technologies. All rights reserved.</p>
    </footer>
  );
}
