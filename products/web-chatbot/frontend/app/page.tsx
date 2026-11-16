"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { fetchCurrentUser, readSessionCookie } from "../lib/auth";
import { AUTOMATIONS } from "../lib/marketing";
import { FAQS, USE_CASES } from "../lib/content";
import { UseCaseIcon } from "../components/marketing/icons";
import { SiteNavbar } from "../components/SiteNavbar";
import { SuiteSection } from "../components/marketing/SuitePromo";
import { CommentAutomationSection } from "../components/marketing/CommentAutomationSection";
import {
  AutomationCards, ChatMockup, FaqList, FinalCta, GRADIENT_TEXT, HeroGlow, Icon, MarketingFooter, PRIMARY_BTN, SECONDARY_BTN, SectionHeading,
} from "../components/marketing/parts";

const PLATFORM_POINTS = [
  { icon: "bolt" as const, title: "Instant replies, day and night", text: "Answers from your own prices and policies in seconds, on every channel." },
  { icon: "users" as const, title: "Every chat becomes a lead", text: "Names and numbers are captured, checked and scored Hot, Warm or Cold." },
  { icon: "hand" as const, title: "You stay in control", text: "Jump into any conversation in one click. The AI steps aside." },
];

const OUTCOMES = [
  { title: "Your evenings back", text: "Your assistant handles the repeat questions while you spend time with the people who matter." },
  { title: "Peace of mind", text: "Every customer gets an answer and every lead is saved, even while you sleep." },
  { title: "Room to grow", text: "More conversations without more hiring. Spend your energy on customers ready to say yes." },
];

const STEPS = [
  { n: "01", title: "Create your agent", text: "Name it, pick a tone and add your rules." },
  { n: "02", title: "Teach it your business", text: "Paste your FAQ or upload a PDF." },
  { n: "03", title: "Connect and go live", text: "One line on your site, or one click for WhatsApp, Instagram and Messenger." },
];

const USE_CASE_TINTS = ["zl-card-blue", "zl-card-mint", "zl-card-peach", "zl-card-violet"];

export default function HomePage() {
  const router = useRouter();

  // Signed-in users go straight to their dashboard; everyone else sees the page immediately.
  useEffect(() => {
    const token = readSessionCookie();
    if (!token) return;
    fetchCurrentUser(token).then((u) => { if (u) router.replace("/dashboard"); });
  }, [router]);

  return (
    <div className="zl relative min-h-screen overflow-x-clip bg-white text-fg">
      <HeroGlow />
      <SiteNavbar />

      {/* ── Hero ── */}
      <section className="relative z-10 mx-auto max-w-7xl px-5 pb-24 pt-14 sm:px-8 sm:pt-20">
        <div className="grid items-center gap-14 lg:grid-cols-[1fr_1fr]">
          <div className="text-center lg:text-left">
            <h1 className="text-balance text-5xl leading-[1.06] sm:text-6xl xl:text-[4.4rem]">
              Stop losing customers to <span className={GRADIENT_TEXT}>slow replies.</span>
            </h1>
            <span className="mx-auto mt-7 block h-[3px] w-12 rounded bg-blue-600 lg:mx-0" />
            <p className="mx-auto mt-7 max-w-xl text-balance text-xl leading-9 text-fg-2 lg:mx-0">
              Right now, someone is ready to buy from you. Your AI assistant answers every message in seconds, 24/7, and turns each chat into a lead you can close.
            </p>
            <div className="mt-9 flex flex-col items-center gap-4 sm:flex-row lg:justify-start">
              <Link href="/signup" className={PRIMARY_BTN}>
                Start free trial
                <Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" />
              </Link>
              <a href="#automations" className={SECONDARY_BTN}>Explore the automations</a>
            </div>
            <ul className="mt-8 flex flex-wrap justify-center gap-x-8 gap-y-2 text-base text-fg-2 lg:justify-start">
              {["14-day free trial", "No credit card", "Live in minutes"].map((t) => (
                <li key={t} className="flex items-center gap-2"><span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-600"><Icon name="tick" className="h-3 w-3" /></span>{t}</li>
              ))}
            </ul>
          </div>

          <div className="relative">
            <div aria-hidden className="absolute inset-x-6 top-10 bottom-0 rounded-full bg-gradient-to-br from-blue-400/30 via-indigo-400/20 to-cyan-300/30 blur-3xl" />
            <img src="/hero_team.webp" alt="A happy team looking at a laptop, with WhatsApp, Instagram, Messenger and website icons flowing into an AI assistant" width={1536} height={965} fetchPriority="high" decoding="async" className="hero-cutout relative h-auto w-full" />
            <div className="lp-float absolute -bottom-12 right-4 z-10 hidden items-center gap-3 rounded-2xl border border-line bg-white/95 px-4 py-3 shadow-xl backdrop-blur md:flex">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-red-500/15 text-lg">🔥</span>
              <div><p className="text-sm font-semibold text-fg">New hot lead</p><p className="text-xs text-fg-3">Priya · Goa package</p></div>
            </div>
            <div className="lp-float-slow absolute -bottom-6 -left-8 z-10 hidden items-center gap-3 rounded-2xl border border-line bg-white/95 px-4 py-3 shadow-xl backdrop-blur md:flex">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/15 text-lg">🙋</span>
              <div><p className="text-sm font-semibold text-fg">Customer asked for a person</p><p className="text-xs text-fg-3">You&apos;re notified · AI steps aside</p></div>
            </div>
          </div>
        </div>
      </section>

      {/* ── Story ── */}
      <section id="story" className="zl-white relative z-10 scroll-mt-32 py-24">
        <div className="mx-auto grid max-w-7xl items-center gap-14 px-5 sm:px-8 lg:grid-cols-2 lg:gap-20">
          <div className="relative order-2 mx-auto w-full max-w-md lg:order-1"><ChatMockup automation={AUTOMATIONS[1]} /></div>
          <div className="order-1 lg:order-2">
            <p className="mb-4 text-sm font-bold uppercase tracking-[0.18em] text-blue-700">Why we built this</p>
            <h2 className="text-balance text-4xl leading-[1.12] sm:text-[3.25rem]">You started your business to serve people, <span className={GRADIENT_TEXT}>not to answer the same question fifty times a day.</span></h2>
            <span className="mt-6 block h-[3px] w-12 rounded bg-blue-600" />
            <div className="mt-7 space-y-5 text-xl leading-9 text-fg-2">
              <p>It is 11:42 PM and a customer is ready to book. If nobody replies, they open the next chat, and another business wins the sale.</p>
              <p className="text-fg">You cannot be awake at midnight, on a holiday and in a meeting at once. Your AI assistant can.</p>
            </div>
            <Link href="/signup" className={`${PRIMARY_BTN} mt-9`}>Start free trial<Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" /></Link>
          </div>
        </div>
      </section>

      {/* ── Automations ── */}
      <section id="automations" className="zl-tint relative z-10 scroll-mt-32 py-24">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <SectionHeading eyebrow="Choose your automation" title={<>One AI. <span className={GRADIENT_TEXT}>Every place your customers message you.</span></>} subtitle="Start with one channel or run all four from the same dashboard." />
          <AutomationCards />
          <p className="mt-10 text-center"><Link href="/platform/channels" className="inline-flex items-center gap-2 text-sm font-bold uppercase tracking-wide text-blue-700">See all channels<Icon name="arrow" className="h-4 w-4" /></Link></p>
        </div>
      </section>

      {/* ── Platform ── */}
      <section id="platform" className="zl-white relative z-10 scroll-mt-32 py-24">
        <div className="mx-auto grid max-w-7xl items-center gap-14 px-5 sm:px-8 lg:grid-cols-[0.8fr_1.2fr] lg:gap-16">
          <div>
            <p className="mb-4 text-sm font-bold uppercase tracking-[0.18em] text-blue-700">The platform</p>
            <h2 className="text-balance text-4xl leading-[1.12] sm:text-[3.25rem]">Everything in <span className={GRADIENT_TEXT}>one calm place</span></h2>
            <span className="mt-6 block h-[3px] w-12 rounded bg-blue-600" />
            <ul className="mt-9 space-y-7">
              {PLATFORM_POINTS.map((p) => (
                <li key={p.title} className="flex gap-4">
                  <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-blue-600/10 text-blue-700"><Icon name={p.icon} className="h-6 w-6" /></span>
                  <div>
                    <h3 className="text-xl text-fg">{p.title}</h3>
                    <p className="mt-1 text-base leading-7 text-fg-2">{p.text}</p>
                  </div>
                </li>
              ))}
            </ul>
            <div className="mt-9 flex flex-wrap gap-x-8 gap-y-3">
              <Link href="/platform/dashboard" className="inline-flex items-center gap-2 text-sm font-bold uppercase tracking-wide text-blue-700">Tour the dashboard<Icon name="arrow" className="h-4 w-4" /></Link>
              <Link href="/features" className="inline-flex items-center gap-2 text-sm font-bold uppercase tracking-wide text-blue-700">All features<Icon name="arrow" className="h-4 w-4" /></Link>
            </div>
          </div>
          <div className="relative">
            <div aria-hidden className="absolute -inset-4 rounded-[2.5rem] bg-gradient-to-br from-blue-500/20 via-indigo-500/10 to-cyan-500/20 blur-3xl" />
            <div className="relative overflow-hidden rounded-2xl border border-line bg-white shadow-2xl shadow-blue-900/10">
              <img src="/landing/overview-light.webp" alt="BizDARA Automation dashboard showing conversations, leads and activity charts" width={1440} height={900} loading="lazy" decoding="async" className="h-auto w-full" />
            </div>
          </div>
        </div>
      </section>

      {/* ── Instagram comment automation (coming soon) ── */}
      <CommentAutomationSection />

      {/* ── What you get back (bold band) ── */}
      <section id="outcomes" className="zl-band zl-dark relative z-10 py-24">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <SectionHeading light eyebrow="What you get back" title={<>Run your business. Not your inbox.</>} />
          <div className="grid gap-px overflow-hidden rounded-3xl bg-white/20 md:grid-cols-3">
            {OUTCOMES.map((o) => (
              <div key={o.title} className="bg-white/[0.07] p-10 backdrop-blur">
                <h3 className="text-3xl leading-tight">{o.title}</h3>
                <p className="mt-4 text-lg leading-8 text-blue-50">{o.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── How it works ── */}
      <section id="how" className="zl-white relative z-10 scroll-mt-32 py-24">
        <div className="mx-auto grid max-w-7xl items-center gap-14 px-5 sm:px-8 lg:grid-cols-2 lg:gap-20">
          <figure className="relative">
            <div aria-hidden className="absolute -inset-3 rounded-[2rem] bg-gradient-to-br from-blue-500/20 via-indigo-500/10 to-cyan-500/20 blur-2xl" />
            <img src="/ad1.webp" alt="One AI assistant connecting WhatsApp, Instagram, Messenger and your website chatbot" width={1536} height={1024} loading="lazy" decoding="async" className="relative h-auto w-full rounded-3xl border border-white/70 shadow-2xl shadow-blue-900/10" />
          </figure>
          <div>
            <p className="mb-4 text-sm font-bold uppercase tracking-[0.18em] text-blue-700">Simple setup</p>
            <h2 className="text-balance text-4xl leading-[1.12] sm:text-[3.25rem]">Live in minutes, <span className={GRADIENT_TEXT}>not weeks</span></h2>
            <span className="mt-6 block h-[3px] w-12 rounded bg-blue-600" />
            <p className="mt-6 text-xl leading-9 text-fg-2">No engineers. No complicated integrations.</p>
            <ol className="mt-9 space-y-7">
              {STEPS.map((s) => (
                <li key={s.n} className="flex gap-5">
                  <span className={`w-14 shrink-0 text-5xl font-light leading-none ${GRADIENT_TEXT}`}>{s.n}</span>
                  <div>
                    <h3 className="text-2xl text-fg">{s.title}</h3>
                    <p className="mt-1 text-lg leading-8 text-fg-2">{s.text}</p>
                  </div>
                </li>
              ))}
            </ol>
            <div className="mt-10 flex flex-col gap-4 sm:flex-row">
              <Link href="/signup" className={PRIMARY_BTN}>Start free trial<Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" /></Link>
              <Link href="/platform/how-it-works" className={SECONDARY_BTN}>See the full walkthrough</Link>
            </div>
          </div>
        </div>
      </section>

      {/* ── Use cases ── */}
      <section id="use-cases" className="zl-tint relative z-10 scroll-mt-32 py-24">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <SectionHeading eyebrow="Customers" title={<>Built for <span className={GRADIENT_TEXT}>every kind of business</span></>} />
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {USE_CASES.slice(0, 4).map((u, i) => (
              <Link key={u.id} href={`/use-cases/${u.id}`} className={`group rounded-3xl p-8 transition duration-300 hover:-translate-y-1 hover:shadow-xl ${USE_CASE_TINTS[i]}`}>
                <span className="mb-6 flex h-14 w-14 items-center justify-center rounded-2xl bg-white shadow-sm" style={{ color: u.color }}><UseCaseIcon name={u.icon} size={26} /></span>
                <h3 className="text-2xl leading-snug text-fg">{u.name}</h3>
                <p className="mt-3 text-base leading-7 text-fg-2">{u.text}</p>
              </Link>
            ))}
          </div>
          <p className="mt-10 text-center"><Link href="/use-cases" className="inline-flex items-center gap-2 text-sm font-bold uppercase tracking-wide text-blue-700">See all industries<Icon name="arrow" className="h-4 w-4" /></Link></p>
        </div>
      </section>

      {/* ── Trust strip ── */}
      <section id="security" className="zl-white relative z-10 scroll-mt-32 border-b border-line py-14">
        <div className="mx-auto flex max-w-7xl flex-col items-center gap-6 px-5 sm:px-8 lg:flex-row lg:justify-between">
          <p className="shrink-0 text-xl text-fg">Your customers&apos; data is safe with you.</p>
          <ul className="flex flex-wrap justify-center gap-x-9 gap-y-3 text-base text-fg-2">
            {["Your data stays yours", "Encrypted channel access", "Domain-locked website chat", "Delete on request"].map((t) => (
              <li key={t} className="flex items-center gap-2"><span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-600"><Icon name="tick" className="h-3 w-3" /></span>{t}</li>
            ))}
          </ul>
          <Link href="/platform/security" className="inline-flex shrink-0 items-center gap-2 whitespace-nowrap text-sm font-bold uppercase tracking-wide text-blue-700">Security & data<Icon name="arrow" className="h-4 w-4" /></Link>
        </div>
      </section>

      {/* ── FAQ ── */}
      <section id="faq" className="zl-white relative z-10 mx-auto max-w-3xl scroll-mt-32 px-5 py-24 sm:px-8">
        <SectionHeading eyebrow="FAQ" title="Questions, answered" />
        <FaqList items={FAQS.slice(0, 5)} />
        <p className="mt-8 text-center"><Link href="/faq" className="inline-flex items-center gap-2 text-sm font-bold uppercase tracking-wide text-blue-700">More questions<Icon name="arrow" className="h-4 w-4" /></Link></p>
      </section>

      <SuiteSection />

      <FinalCta title="Be there for every customer, even when you can't be." text="Start your free trial today and let your AI assistant take care of the rest, so you can get back to what you love about your business." />
      <MarketingFooter />
    </div>
  );
}
