import Link from "next/link";
import { Automation } from "../../lib/marketing";
import { SiteNavbar } from "../SiteNavbar";
import { SuiteSection } from "./SuitePromo";
import { ChannelIcon } from "../ui";
import {
  AutomationCards, ChatMockup, FaqList, FinalCta, GRADIENT_TEXT, HeroGlow, Icon, MarketingFooter, PRIMARY_BTN, SECONDARY_BTN, SectionHeading, Tick,
} from "./parts";

/** Landing page for one automation. All copy comes from lib/marketing.ts. */
export function ChannelLanding({ a }: { a: Automation }) {
  return (
    <div className="zl relative min-h-screen overflow-x-clip bg-canvas text-fg">
      <HeroGlow glow={a.glow} />
      <SiteNavbar />

      {/* ── Hero ── */}
      <section className="relative z-10 mx-auto max-w-7xl px-5 pb-20 pt-12 sm:px-8 sm:pt-16">
        <div className="grid items-center gap-14 lg:grid-cols-[1.1fr_0.9fr]">
          <div className="text-center lg:text-left">
            <span className="mb-6 inline-flex items-center gap-2 rounded-full border border-line bg-surface px-4 py-1.5 text-xs font-bold text-fg shadow-card">
              <ChannelIcon channel={a.channel} className="h-4 w-4" />
              {a.badge}
            </span>
            <h1 className="text-balance text-4xl font-black leading-[1.08] tracking-tight sm:text-5xl xl:text-6xl">
              {a.headline[0]}
              <br className="hidden sm:block" />{" "}
              <span className={GRADIENT_TEXT}>{a.headline[1]}</span>
            </h1>
            <p className="mx-auto mt-6 max-w-xl text-balance text-lg leading-8 text-fg-2 sm:text-xl lg:mx-0">{a.sub}</p>
            <div className="mt-8 flex flex-col items-center gap-3.5 sm:flex-row lg:justify-start">
              <Link href="/signup" className={`${PRIMARY_BTN} lp-pulse`}>
                Start free trial
                <Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" />
              </Link>
              <a href="#how-it-works" className={SECONDARY_BTN}>See how it works</a>
            </div>
            <ul className="mt-6 flex flex-wrap justify-center gap-x-7 gap-y-2 text-sm font-medium text-fg-2 lg:justify-start">
              {["14-day free trial", "No credit card", "Live in minutes"].map((t) => (
                <li key={t} className="flex items-center gap-2"><span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-400"><Icon name="tick" className="h-3 w-3" /></span>{t}</li>
              ))}
            </ul>
          </div>
          <ChatMockup automation={a} />
        </div>
      </section>

      {/* ── Pains ── */}
      <section className="relative z-10 border-y border-line bg-white/60 py-20 backdrop-blur dark:bg-white/[0.03]">
        <div className="mx-auto max-w-7xl px-5 sm:px-8">
          <SectionHeading eyebrow="Sound familiar?" title={<>You are losing customers <span className={GRADIENT_TEXT}>you already earned</span></>} />
          <div className="grid gap-5 md:grid-cols-3">
            {a.pains.map((p) => (
              <div key={p.title} className="rounded-3xl border border-line bg-surface p-7 shadow-card">
                <span className="mb-5 flex h-12 w-12 items-center justify-center rounded-2xl bg-red-500/10 text-red-600 dark:text-red-300"><Icon name="clock" className="h-6 w-6" /></span>
                <h3 className="text-lg font-bold text-fg">{p.title}</h3>
                <p className="mt-2 text-sm leading-7 text-fg-2">{p.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Features ── */}
      <section className="relative z-10 mx-auto max-w-7xl px-5 py-24 sm:px-8">
        <SectionHeading eyebrow={a.name} title={<>Everything you need to <span className={GRADIENT_TEXT}>win more customers</span></>} subtitle="Every feature below is already in your dashboard from day one." />
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {a.features.map((f) => (
            <div key={f.title} className="group relative overflow-hidden rounded-3xl border border-line bg-surface p-7 shadow-card transition duration-300 hover:-translate-y-1 hover:shadow-xl">
              <div aria-hidden className={`absolute -right-10 -top-10 h-28 w-28 rounded-full bg-gradient-to-br ${a.tone} opacity-10 blur-2xl transition group-hover:opacity-30`} />
              <span className={`relative mb-5 flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br text-white shadow-md ${a.tone}`}><Icon name="tick" className="h-5 w-5" /></span>
              <h3 className="relative text-lg font-bold text-fg">{f.title}</h3>
              <p className="relative mt-2 text-sm leading-7 text-fg-2">{f.text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── How it works ── */}
      <section id="how-it-works" className="relative z-10 scroll-mt-24 bg-white/50 py-24 dark:bg-white/[0.02]">
        <div className="mx-auto max-w-5xl px-5 sm:px-8">
          <SectionHeading eyebrow="Simple setup" title={<>Go live in <span className={GRADIENT_TEXT}>three steps</span></>} />
          <div className="grid gap-6 md:grid-cols-3">
            {a.steps.map((s, i) => (
              <div key={s.title} className="relative flex flex-col items-center rounded-3xl border border-line bg-surface p-8 text-center shadow-card">
                <span className={`mb-5 flex h-16 w-16 items-center justify-center rounded-3xl bg-gradient-to-br text-2xl font-black text-white shadow-lg ${a.tone}`}>{i + 1}</span>
                <h3 className="text-lg font-bold text-fg">{s.title}</h3>
                <p className="mt-2 text-sm leading-7 text-fg-2">{s.text}</p>
              </div>
            ))}
          </div>
          <div className="mx-auto mt-10 max-w-2xl rounded-2xl border border-line bg-surface p-5 text-center shadow-card">
            <p className="text-sm font-bold uppercase tracking-wider text-fg-3">What you need</p>
            <p className="mt-1 text-[15px] leading-7 text-fg-2">{a.needs}</p>
          </div>
          <div className="mt-10 text-center">
            <Link href="/signup" className={PRIMARY_BTN}>Start free trial<Icon name="arrow" className="h-4 w-4 transition group-hover:translate-x-0.5" /></Link>
            <ul className="mx-auto mt-5 flex max-w-md flex-col gap-2 text-sm sm:max-w-none sm:flex-row sm:justify-center sm:gap-7"><Tick>14-day free trial</Tick><Tick>No credit card</Tick></ul>
          </div>
        </div>
      </section>

      {/* ── Same AI, more channels ── */}
      <section className="relative z-10 mx-auto max-w-7xl px-5 py-24 sm:px-8">
        <SectionHeading eyebrow="One dashboard" title={<>Add more channels <span className={GRADIENT_TEXT}>whenever you grow</span></>} subtitle="The same knowledge, tone and lead inbox work across every automation." />
        <AutomationCards exclude={a.slug} />
      </section>


      {/* ── FAQ ── */}
      <section id="faq" className="relative z-10 mx-auto max-w-3xl scroll-mt-24 px-5 py-24 sm:px-8">
        <SectionHeading eyebrow="FAQ" title="Questions, answered" />
        <FaqList items={a.faqs} />
      </section>

      <SuiteSection />
      <FinalCta title={`Ready to put ${a.name} to work?`} />
      <MarketingFooter />
    </div>
  );
}
