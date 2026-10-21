"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { fetchCurrentUser, readSessionCookie } from "../lib/auth";
import { AUTOMATIONS } from "../lib/marketing";
import { SiteNavbar } from "../components/SiteNavbar";
import { ChannelIcon } from "../components/ui";
import {
  AutomationCards, ChatMockup, FaqList, FinalCta, GRADIENT_TEXT, HeroGlow, Icon, MarketingFooter, Pricing, PRIMARY_BTN, SECONDARY_BTN, SectionHeading, Tick,
} from "../components/marketing/parts";

const PAINS = [
  { icon: "clock" as const, title: "Slow replies lose the sale", text: "Customers message three businesses and buy from the one that answers first." },
  { icon: "moon" as const, title: "Nobody answers at night", text: "Enquiries arrive at 11 PM and on holidays, while your team is offline." },
  { icon: "users" as const, title: "Leads get lost in chats", text: "Phone numbers and requirements vanish in a thread nobody follows up." },
];

const BENEFITS = [
  { icon: "bolt" as const, title: "Reply in seconds, 24/7", text: "Your AI assistant answers from your own prices, policies and FAQs, day and night, and says so honestly when it does not know.", tint: "text-indigo-600 bg-indigo-500/10 dark:text-indigo-300" },
  { icon: "users" as const, title: "Every chat becomes a lead", text: "Names, phones and emails are collected and checked as customers chat, then scored Hot, Warm or Cold with a short summary.", tint: "text-fuchsia-600 bg-fuchsia-500/10 dark:text-fuchsia-300" },
  { icon: "hand" as const, title: "You stay in control", text: "Read every conversation, jump in with one click, and get an email when a customer asks for a person. The AI steps aside.", tint: "text-emerald-600 bg-emerald-500/10 dark:text-emerald-300" },
];

const STEPS = [
  { n: "1", title: "Create your agent", text: "Name it, pick a tone and add your rules. Two minutes." },
  { n: "2", title: "Teach it your business", text: "Paste your FAQ or upload a PDF. It learns your prices and policies." },
  { n: "3", title: "Connect and go live", text: "Paste one line on your site, or click Connect for WhatsApp, Instagram or Messenger." },
];

const FAQS = [
  { q: "Do I need technical skills?", a: "No. You create an agent, add your knowledge and either paste one line of code on your site or click Connect for WhatsApp, Instagram or Messenger. A checklist shows what is left." },
  { q: "Can the AI make things up?", a: "It is instructed to answer only from your knowledge and to say so when it is not sure. You can read every conversation, and take over with a click." },
  { q: "Can I reply to customers myself?", a: "Yes. Reply from the Conversations page on any channel. The AI pauses in that chat until you click Resume AI." },
  { q: "What happens when I run out of credits?", a: "You are warned as credits run low. If they run out, the agents stop answering with the AI and visitors see a polite message until you top up." },
  { q: "Is my customers' data safe?", a: "Each business's data is kept separate, channel access tokens are encrypted, and your website chat only runs on the domains you allow. You can also request data deletion at any time." },
  { q: "How much does it cost?", a: "You start with free trial credits and no card. After that you buy prepaid credit packs from ₹149 and pay only for what your agents use." },
];

export default function HomePage() {
  const router = useRouter();

  // Signed-in users go straight to their dashboard; everyone else sees the page immediately.
  useEffect(() => {
    const token = readSessionCookie();
    if (!token) return;
    fetchCurrentUser(token).then((u) => { if (u) router.replace("/dashboard"); });
  }, [router]);

  return (
    <div className="relative min-h-screen overflow-x-clip bg-canvas text-fg">
      <HeroGlow />
      <SiteNavbar />

      {/* ── Hero ── */}
      <section className="relative z-10 mx-auto max-w-7xl px-5 pb-20 pt-12 sm:px-8 sm:pt-16">
        <div className="grid items-center gap-14 lg:grid-cols-[1.15fr_0.85fr]">
          <div className="text-center lg:text-left">
            <span className="mb-6 inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-4 py-1.5 text-xs font-bold text-indigo-700 dark:text-indigo-300">
              <span className="relative flex h-2 w-2"><span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-indigo-500 opacity-60" /><span className="relative inline-flex h-2 w-2 rounded-full bg-indigo-500" /></span>
              AI automation for WhatsApp, Instagram, Messenger &amp; your website
            </span>
            <h1 className="text-balance text-5xl font-black leading-[1.05] tracking-tight sm:text-6xl xl:text-7xl">
              Stop losing customers to <span className={GRADIENT_TEXT}>slow replies.</span>
            </h1>
            <p className="mx-auto mt-6 max-w-xl text-balance text-lg leading-8 text-fg-2 sm:text-xl lg:mx-0">
              Your AI assistant answers every message in seconds, 24/7, and turns each chat into a lead you can close.
            </p>
            <div className="mt-8 flex flex-col items-center gap-3.5 sm:flex-row lg:justify-start">
              <Link href="/signup" className={`${PRIMARY_BTN} lp-pulse`}>
                Start free trial
                <Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" />
              </Link>
              <a href="#automations" className={SECONDARY_BTN}>Explore the automations</a>
            </div>
            <ul className="mt-6 flex flex-wrap justify-center gap-x-7 gap-y-2 text-sm font-medium text-fg-2 lg:justify-start">
              {["Free trial credits", "No credit card", "Live in minutes"].map((t) => (
                <li key={t} className="flex items-center gap-2"><span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"><Icon name="tick" className="h-3 w-3" /></span>{t}</li>
              ))}
            </ul>
            <div className="mt-6 flex items-center justify-center gap-3 lg:justify-start">
              <span className="text-xs font-semibold uppercase tracking-wider text-fg-3">Works on</span>
              {AUTOMATIONS.map((a) => (
                <Link key={a.slug} href={`/${a.slug}`} aria-label={a.name} title={a.name} className="flex h-10 w-10 items-center justify-center rounded-xl border border-line bg-surface shadow-card transition hover:-translate-y-0.5"><ChannelIcon channel={a.channel} className="h-6 w-6" /></Link>
              ))}
            </div>
          </div>

          <div className="relative">
            <ChatMockup automation={AUTOMATIONS[1]} />
            <div className="lp-float absolute -right-8 -top-8 z-10 hidden items-center gap-3 rounded-2xl border border-line bg-white/95 px-4 py-3 shadow-xl backdrop-blur dark:bg-[#12122e]/95 md:flex">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-red-500/15 text-lg">🔥</span>
              <div><p className="text-sm font-bold text-fg">New hot lead</p><p className="text-xs text-fg-3">Priya · Goa package</p></div>
            </div>
            <div className="lp-float-slow absolute -bottom-6 -left-12 z-10 hidden items-center gap-3 rounded-2xl border border-line bg-white/95 px-4 py-3 shadow-xl backdrop-blur dark:bg-[#12122e]/95 md:flex">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/15 text-lg">🙋</span>
              <div><p className="text-sm font-bold text-fg">Customer asked for a person</p><p className="text-xs text-fg-3">You&apos;re notified · AI steps aside</p></div>
            </div>
          </div>
        </div>
      </section>

      {/* ── The problem ── */}
      <section className="relative z-10 border-y border-line bg-white/60 py-20 backdrop-blur dark:bg-white/[0.03]">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <SectionHeading eyebrow="The cost of waiting" title={<>Every missed message is <span className={GRADIENT_TEXT}>a missed sale</span></>} subtitle="Your customers are already messaging you. The question is who answers first." />
          <div className="grid gap-5 md:grid-cols-3">
            {PAINS.map((p) => (
              <div key={p.title} className="rounded-3xl border border-line bg-surface p-7 shadow-card">
                <span className="mb-5 flex h-12 w-12 items-center justify-center rounded-2xl bg-red-500/10 text-red-600 dark:text-red-300"><Icon name={p.icon} className="h-6 w-6" /></span>
                <h3 className="text-lg font-bold text-fg">{p.title}</h3>
                <p className="mt-2 text-sm leading-7 text-fg-2">{p.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── The four automations ── */}
      <section id="automations" className="relative z-10 mx-auto max-w-7xl scroll-mt-24 px-5 py-24 sm:px-8">
        <SectionHeading eyebrow="Choose your automation" title={<>One AI. <span className={GRADIENT_TEXT}>Every place your customers message you.</span></>} subtitle="Start with one channel or run all four from the same dashboard. Pick the one your customers use most." />
        <AutomationCards />
      </section>

      {/* ── Why it converts ── */}
      <section className="relative z-10 bg-white/50 py-24 dark:bg-white/[0.02]">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <SectionHeading eyebrow="Why businesses switch" title={<>Faster answers. <span className={GRADIENT_TEXT}>More customers.</span></>} />
          <div className="grid gap-5 md:grid-cols-3">
            {BENEFITS.map((b) => (
              <div key={b.title} className="rounded-3xl border border-line bg-surface p-8 shadow-card transition duration-300 hover:-translate-y-1 hover:shadow-xl">
                <span className={`mb-5 flex h-14 w-14 items-center justify-center rounded-2xl ${b.tint}`}><Icon name={b.icon} className="h-7 w-7" /></span>
                <h3 className="text-xl font-bold text-fg">{b.title}</h3>
                <p className="mt-2 text-[15px] leading-7 text-fg-2">{b.text}</p>
              </div>
            ))}
          </div>
          <div className="relative mx-auto mt-16 max-w-6xl">
            <div aria-hidden className="absolute -inset-4 rounded-[2.5rem] bg-gradient-to-br from-indigo-500/25 via-fuchsia-500/15 to-cyan-500/25 blur-3xl" />
            <div className="relative overflow-hidden rounded-2xl border border-line bg-white shadow-2xl shadow-indigo-900/10 dark:bg-[#0b0b22] dark:shadow-black/50">
              <div className="flex items-center gap-2 border-b border-line bg-slate-50 px-4 py-2.5 dark:bg-white/[0.04]">
                <span className="h-2.5 w-2.5 rounded-full bg-red-400/80" /><span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" /><span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
                <span className="ml-3 flex-1 truncate rounded-md bg-white px-3 py-1 text-center text-[11px] text-fg-3 ring-1 ring-line dark:bg-white/5">DigiDARA Automation · dashboard</span>
              </div>
              <img src="/landing/overview-light.webp" alt="DigiDARA Automation dashboard showing conversations, leads, credits and activity charts" width={1440} height={900} loading="lazy" decoding="async" className="block h-auto w-full dark:hidden" />
              <img src="/landing/overview-dark.webp" alt="" aria-hidden="true" width={1440} height={900} loading="lazy" decoding="async" className="hidden h-auto w-full dark:block" />
            </div>
          </div>
        </div>
      </section>

      {/* ── How it works ── */}
      <section id="how" className="relative z-10 mx-auto max-w-7xl scroll-mt-24 px-5 py-24 sm:px-8">
        <SectionHeading eyebrow="Simple setup" title={<>Live in minutes, <span className={GRADIENT_TEXT}>not weeks</span></>} subtitle="No engineers. No complicated integrations." />
        <div className="relative grid gap-6 md:grid-cols-3">
          <div aria-hidden className="absolute left-[16%] right-[16%] top-9 hidden h-px bg-gradient-to-r from-transparent via-indigo-500/40 to-transparent md:block" />
          {STEPS.map((s) => (
            <div key={s.n} className="relative flex flex-col items-center rounded-3xl border border-line bg-surface p-8 text-center shadow-card">
              <span className="mb-5 flex h-[4.5rem] w-[4.5rem] items-center justify-center rounded-3xl bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-3xl font-black text-white shadow-lg shadow-indigo-500/30">{s.n}</span>
              <h3 className="text-lg font-bold text-fg">{s.title}</h3>
              <p className="mt-2 text-sm leading-7 text-fg-2">{s.text}</p>
            </div>
          ))}
        </div>
        <div className="mt-10 text-center">
          <Link href="/signup" className={PRIMARY_BTN}>Start free trial<Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" /></Link>
          <ul className="mx-auto mt-5 flex max-w-md flex-col gap-2 text-sm sm:max-w-none sm:flex-row sm:justify-center sm:gap-7"><Tick>Free trial credits</Tick><Tick>No credit card</Tick></ul>
        </div>
      </section>

      <Pricing />

      {/* ── FAQ ── */}
      <section id="faq" className="relative z-10 mx-auto max-w-3xl scroll-mt-24 px-5 py-24 sm:px-8">
        <SectionHeading eyebrow="FAQ" title="Questions, answered" />
        <FaqList items={FAQS} />
      </section>

      <FinalCta />
      <MarketingFooter />
    </div>
  );
}
