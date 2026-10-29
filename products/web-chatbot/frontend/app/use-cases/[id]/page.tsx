import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { InfoPage, GRADIENT_TEXT } from "../../../components/marketing/InfoPage";
import { Icon, PRIMARY_BTN, SECONDARY_BTN } from "../../../components/marketing/parts";
import { UseCaseIcon } from "../../../components/marketing/icons";
import { ChannelIcon } from "../../../components/ui";
import { USE_CASES } from "../../../lib/content";
import { AUTOMATIONS } from "../../../lib/marketing";

export function generateStaticParams() {
  return USE_CASES.map((u) => ({ id: u.id }));
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const u = USE_CASES.find((x) => x.id === id);
  return u ? { title: `${u.name} | BizDARA Automation`, description: u.text } : { title: "Use cases | BizDARA Automation" };
}

export default async function UseCaseDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const u = USE_CASES.find((x) => x.id === id);
  if (!u) notFound();
  const others = USE_CASES.filter((x) => x.id !== u.id);
  const channels = u.channels.map((c) => AUTOMATIONS.find((a) => a.channel === c)!);

  return (
    <InfoPage
      eyebrow="Use case"
      title={<>AI assistant for <span className={GRADIENT_TEXT}>{u.name}</span></>}
      subtitle={u.text}
      ctaTitle={`Ready to try it for ${u.name.toLowerCase()}?`}
      ctaText="Start your free trial and have your assistant answering customers in minutes."
    >
      <section className="relative z-10 mx-auto max-w-5xl px-5 py-10 sm:px-8">
        <div className="flex justify-center">
          <span className="flex h-20 w-20 items-center justify-center rounded-3xl bg-white shadow-card" style={{ color: u.color, background: `${u.color}1f` }}><UseCaseIcon name={u.icon} size={38} /></span>
        </div>
        <h2 className="mt-10 text-center text-3xl sm:text-4xl">How it helps</h2>
        <div className="mt-10 grid gap-5 md:grid-cols-3">
          {u.helps.map((h, i) => (
            <div key={h} className="rounded-3xl border border-line bg-surface p-8 shadow-card">
              <p className={`text-5xl font-light leading-none ${GRADIENT_TEXT}`}>{String(i + 1).padStart(2, "0")}</p>
              <p className="mt-5 text-lg leading-8 text-fg">{h}</p>
            </div>
          ))}
        </div>
        <div className="mt-10 flex flex-col items-center justify-center gap-4 sm:flex-row">
          <Link href="/signup" className={PRIMARY_BTN}>Start free trial<Icon name="arrow" className="h-4 w-4" /></Link>
          <Link href="/platform/how-it-works" className={SECONDARY_BTN}>See how it works</Link>
        </div>
      </section>

      <section className="zl-tint relative z-10 mt-16 py-20">
        <div className="mx-auto max-w-5xl px-5 sm:px-8">
          <h2 className="text-center text-3xl sm:text-4xl">Channels that fit</h2>
          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {channels.map((a) => (
              <Link key={a.slug} href={`/${a.slug}`} className="group rounded-3xl border border-line bg-white p-7 shadow-card transition hover:-translate-y-1 hover:shadow-xl">
                <span className="flex h-14 w-14 items-center justify-center rounded-2xl border border-line bg-white shadow-sm"><ChannelIcon channel={a.channel} className="h-9 w-9" /></span>
                <h3 className="mt-5 text-xl text-fg">{a.name}</h3>
                <p className="mt-2 text-[15px] leading-7 text-fg-2">{a.short}</p>
              </Link>
            ))}
          </div>
        </div>
      </section>

      <section className="relative z-10 mx-auto max-w-5xl px-5 py-20 sm:px-8">
        <h2 className="text-center text-3xl sm:text-4xl">Other industries</h2>
        <div className="mt-10 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {others.map((o) => (
            <Link key={o.id} href={`/use-cases/${o.id}`} className="flex items-center gap-3 rounded-2xl border border-line bg-white p-4 shadow-card transition hover:-translate-y-0.5 hover:shadow-lg">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl" style={{ color: o.color, background: `${o.color}1f` }}><UseCaseIcon name={o.icon} size={20} /></span>
              <span className="text-[15px] font-semibold text-fg">{o.name}</span>
            </Link>
          ))}
        </div>
        <p className="mt-8 text-center"><Link href="/use-cases" className="inline-flex items-center gap-2 text-sm font-bold uppercase tracking-wide text-blue-700">See all use cases<Icon name="arrow" className="h-4 w-4" /></Link></p>
      </section>
    </InfoPage>
  );
}
