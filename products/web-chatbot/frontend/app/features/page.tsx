import type { Metadata } from "next";
import Link from "next/link";
import { InfoPage, GRADIENT_TEXT } from "../../components/marketing/InfoPage";
import { Icon } from "../../components/marketing/parts";
import { FEATURES } from "../../lib/content";

export const metadata: Metadata = { title: "Features | BizDARA Automation", description: "Instant AI replies, lead scoring, human takeover, team alerts, one inbox and analytics for your website, WhatsApp, Instagram and Messenger." };

export default function FeaturesPage() {
  return (
    <InfoPage eyebrow="Features" title={<>Everything you need to <span className={GRADIENT_TEXT}>answer, capture and close</span></>} subtitle="One platform that replies to your customers, collects the lead and hands the hot ones to you.">
      <section className="relative z-10 mx-auto max-w-5xl space-y-5 px-5 py-12 sm:px-8">
        {FEATURES.map((f) => (
          <article key={f.id} id={f.id} className="flex scroll-mt-40 flex-col gap-5 rounded-3xl border border-line bg-surface p-7 shadow-card sm:flex-row sm:items-start sm:p-9">
            <span className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl ${f.tint}`}><Icon name={f.icon} className="h-7 w-7" /></span>
            <div>
              <h2 className="text-2xl text-fg"><Link href={`/features/${f.id}`} className="hover:text-blue-700">{f.title}</Link></h2>
              <p className="mt-2 text-[16px] leading-8 text-fg-2">{f.detail}</p>
            </div>
          </article>
        ))}
      </section>
    </InfoPage>
  );
}
