import type { Metadata } from "next";
import Link from "next/link";
import { AUTOMATIONS } from "../../../lib/marketing";
import { InfoPage, GRADIENT_TEXT } from "../../../components/marketing/InfoPage";
import { ChatMockup, Icon, PRIMARY_BTN, SECONDARY_BTN } from "../../../components/marketing/parts";

export const metadata: Metadata = { title: "How it works | BizDARA Automation", description: "From sign-up to your first AI reply in minutes: create an agent, teach it your business, connect your channels and go live." };

const STEPS = [
  { title: "Start your free trial", text: "Sign up in a minute. No credit card, and all four automations are included while you try it." },
  { title: "Create your agent", text: "Give your assistant a name, pick a tone that sounds like your brand and add your ground rules, such as what it should never promise." },
  { title: "Teach it your business", text: "Paste your FAQ or upload a PDF with your prices, timings and policies. The AI answers only from what you give it." },
  { title: "Connect your channels", text: "Paste one line of code on your website, or click Connect to link WhatsApp, Instagram and Messenger in a secure Meta window." },
  { title: "Go live", text: "A checklist on each agent shows exactly what is left. When it is all ticked, your assistant is answering customers." },
  { title: "Follow up and improve", text: "Leads and conversations land in your dashboard. Jump into any chat, and add to your knowledge whenever you spot a gap." },
];

const MOMENTS = [
  { title: "A message arrives", text: "A customer writes on your website, WhatsApp, Instagram or Messenger, at any hour.", icon: "chat" as const },
  { title: "The AI answers", text: "It replies in seconds from your own knowledge, in your tone.", icon: "bolt" as const },
  { title: "The lead is captured", text: "Name, phone and email are collected and checked, then scored Hot, Warm or Cold.", icon: "users" as const },
  { title: "You step in", text: "You get alerted when someone is ready or asks for a person. The AI pauses while you reply.", icon: "hand" as const },
];

export default function HowItWorksPage() {
  return (
    <InfoPage eyebrow="How it works" title={<>From sign-up to your first reply <span className={GRADIENT_TEXT}>in minutes</span></>} subtitle="No engineers and no complicated integrations. Six simple steps, and you stay in control the whole way.">
      <section className="relative z-10 mx-auto max-w-4xl px-5 py-12 sm:px-8">
        <ol className="space-y-5">
          {STEPS.map((s, i) => (
            <li key={s.title} className="flex gap-5 rounded-3xl border border-line bg-surface p-6 shadow-card sm:p-8">
              <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-fuchsia-600 text-2xl font-black text-white shadow-lg shadow-indigo-500/25">{i + 1}</span>
              <div>
                <h2 className="text-xl font-bold text-fg">{s.title}</h2>
                <p className="mt-1.5 text-[15px] leading-7 text-fg-2">{s.text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="relative z-10 border-y border-line bg-white/60 py-20">
        <div className="mx-auto max-w-6xl px-5 sm:px-8">
          <h2 className="text-center text-3xl font-extrabold tracking-tight text-fg sm:text-4xl">What happens when a customer messages you</h2>
          <div className="mt-12 grid items-center gap-12 lg:grid-cols-[1fr_0.9fr]">
            <ul className="space-y-4">
              {MOMENTS.map((m, i) => (
                <li key={m.title} className="flex items-start gap-4 rounded-2xl border border-line bg-surface p-5 shadow-card">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-600"><Icon name={m.icon} className="h-5 w-5" /></span>
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wider text-fg-3">Step {i + 1}</p>
                    <h3 className="text-lg font-bold text-fg">{m.title}</h3>
                    <p className="mt-1 text-sm leading-6 text-fg-2">{m.text}</p>
                  </div>
                </li>
              ))}
            </ul>
            <ChatMockup automation={AUTOMATIONS[1]} />
          </div>
        </div>
      </section>

      <section className="relative z-10 mx-auto max-w-3xl px-5 py-20 text-center sm:px-8">
        <h2 className="text-3xl font-extrabold tracking-tight text-fg">Want to see where it all lives?</h2>
        <p className="mt-3 text-lg text-fg-2">Take a look around the dashboard, or see which channels you can connect.</p>
        <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
          <Link href="/platform/dashboard" className={PRIMARY_BTN}>Tour the dashboard<Icon name="arrow" className="h-4 w-4" /></Link>
          <Link href="/platform/channels" className={SECONDARY_BTN}>See all channels</Link>
        </div>
      </section>
    </InfoPage>
  );
}
