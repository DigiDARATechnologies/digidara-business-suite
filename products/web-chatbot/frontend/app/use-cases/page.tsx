import type { Metadata } from "next";
import Link from "next/link";
import { InfoPage, GRADIENT_TEXT } from "../../components/marketing/InfoPage";
import { Tick } from "../../components/marketing/parts";
import { UseCaseIcon } from "../../components/marketing/icons";
import { ChannelIcon } from "../../components/ui";
import { USE_CASES } from "../../lib/content";
import { AUTOMATIONS } from "../../lib/marketing";

export const metadata: Metadata = { title: "Use cases by industry | BizDARA Automation", description: "See how e-commerce, real estate, clinics, education, startups, agencies, restaurants and finance teams use an AI assistant." };

export default function UseCasesPage() {
  return (
    <InfoPage eyebrow="Customers" title={<>Built for <span className={GRADIENT_TEXT}>every kind of business</span></>} subtitle="Whatever you sell, your customers ask the same thing: “can you reply now?” Here is how teams like yours say yes, every time.">
      <section className="relative z-10 mx-auto max-w-6xl px-5 py-12 sm:px-8">
        <div className="grid gap-6 md:grid-cols-2">
          {USE_CASES.map((u) => (
            <article key={u.id} id={u.id} className="flex scroll-mt-40 flex-col rounded-3xl border border-line bg-surface p-8 shadow-card">
              <span className="flex h-14 w-14 items-center justify-center rounded-2xl" style={{ color: u.color, background: `${u.color}1f` }}><UseCaseIcon name={u.icon} size={28} /></span>
              <h2 className="mt-5 text-2xl text-fg"><Link href={`/use-cases/${u.id}`} className="hover:text-blue-700">{u.name}</Link></h2>
              <p className="mt-2 text-[15px] leading-7 text-fg-2">{u.text}</p>
              <ul className="mt-5 flex-1 space-y-3 text-[15px] text-fg">{u.helps.map((h) => <Tick key={h}>{h}</Tick>)}</ul>
              <div className="mt-6 flex flex-wrap gap-2">
                {u.channels.map((c) => {
                  const a = AUTOMATIONS.find((x) => x.channel === c)!;
                  return (
                    <Link key={c} href={`/${a.slug}`} className="inline-flex items-center gap-2 rounded-full border border-line bg-white px-3.5 py-1.5 text-sm font-semibold text-fg transition hover:border-indigo-400">
                      <ChannelIcon channel={c} className="h-4 w-4" />{a.name}
                    </Link>
                  );
                })}
              </div>
            </article>
          ))}
        </div>
      </section>
    </InfoPage>
  );
}
