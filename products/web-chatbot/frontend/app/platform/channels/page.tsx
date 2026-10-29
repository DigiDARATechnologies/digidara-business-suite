import type { Metadata } from "next";
import Link from "next/link";
import { InfoPage, GRADIENT_TEXT } from "../../../components/marketing/InfoPage";
import { Icon, Tick } from "../../../components/marketing/parts";
import { ChannelIcon } from "../../../components/ui";
import { AUTOMATIONS } from "../../../lib/marketing";

export const metadata: Metadata = { title: "All channels | BizDARA Automation", description: "One AI for your website, WhatsApp, Instagram and Facebook Messenger. Same knowledge, same tone, same dashboard." };

const POINTS: Record<string, string[]> = {
  website: ["One script tag, live in minutes", "Details form before the chat (optional)", "Your colours, avatar and starter questions", "Works only on the sites you allow"],
  whatsapp: ["Connect your number in a secure Meta window", "Instant replies, day and night", "Reply yourself any time", "Respects customers who opt out (STOP)"],
  instagram: ["Turn DMs into qualified leads", "Replies from your own knowledge", "No Facebook Page needed", "Hand over to a person in one click"],
  messenger: ["Answer your Page's messages 24/7", "Choose which Page to connect", "Same AI, same dashboard", "Human handoff built in"],
};

export default function ChannelsPage() {
  return (
    <InfoPage eyebrow="All channels" title={<>One AI. <span className={GRADIENT_TEXT}>Every place your customers message you.</span></>} subtitle="Start with one channel or run all four. They share the same knowledge, tone and dashboard, so you set things up once.">
      <section className="relative z-10 mx-auto max-w-5xl px-5 sm:px-8">
        <div className="relative">
          <div aria-hidden className="absolute -inset-4 rounded-[2.5rem] bg-gradient-to-br from-indigo-500/25 via-fuchsia-500/15 to-cyan-500/25 blur-3xl" />
          <img src="/ad_image.webp" alt="A team looking at a laptop, with WhatsApp, Instagram, Messenger and website icons flowing into an AI assistant" width={1536} height={1024} decoding="async" className="relative h-auto w-full rounded-3xl border border-line object-cover shadow-2xl shadow-indigo-900/15" />
        </div>
      </section>
      <section className="relative z-10 mx-auto max-w-6xl px-5 py-12 sm:px-8">
        <div className="grid gap-6 md:grid-cols-2">
          {AUTOMATIONS.map((a) => (
            <article key={a.slug} className="flex flex-col rounded-3xl border border-line bg-surface p-8 shadow-card transition duration-300 hover:-translate-y-1 hover:shadow-xl">
              <span className="flex h-16 w-16 items-center justify-center rounded-2xl border border-line bg-white shadow-card"><ChannelIcon channel={a.channel} className="h-9 w-9" /></span>
              <h2 className="mt-5 text-2xl font-bold text-fg">{a.name}</h2>
              <p className="mt-2 text-[15px] leading-7 text-fg-2">{a.short}</p>
              <ul className="mt-5 flex-1 space-y-3 text-[15px] text-fg">{POINTS[a.channel].map((p) => <Tick key={p}>{p}</Tick>)}</ul>
              <Link href={`/${a.slug}`} className="mt-7 inline-flex items-center gap-1.5 text-sm font-bold text-indigo-700">See how it works <Icon name="arrow" className="h-4 w-4" /></Link>
            </article>
          ))}
        </div>
      </section>
    </InfoPage>
  );
}
