import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { InfoPage, GRADIENT_TEXT } from "../../../components/marketing/InfoPage";
import { Icon, PRIMARY_BTN, SECONDARY_BTN } from "../../../components/marketing/parts";
import { FEATURES } from "../../../lib/content";

export function generateStaticParams() {
  return FEATURES.map((f) => ({ id: f.id }));
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const f = FEATURES.find((x) => x.id === id);
  return f ? { title: `${f.title} | BizDARA Automation`, description: f.text } : { title: "Features | BizDARA Automation" };
}

export default async function FeatureDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const f = FEATURES.find((x) => x.id === id);
  if (!f) notFound();
  const others = FEATURES.filter((x) => x.id !== f.id);

  return (
    <InfoPage eyebrow="Feature" title={<span className={GRADIENT_TEXT}>{f.title}</span>} subtitle={f.text}>
      <section className="relative z-10 mx-auto max-w-4xl px-5 py-10 sm:px-8">
        <div className="rounded-3xl border border-line bg-surface p-8 shadow-card sm:p-12">
          <span className={`mb-6 flex h-16 w-16 items-center justify-center rounded-2xl ${f.tint}`}><Icon name={f.icon} className="h-8 w-8" /></span>
          <p className="text-xl leading-9 text-fg-2">{f.detail}</p>
        </div>
        <div className="mt-10 flex flex-col items-center justify-center gap-4 sm:flex-row">
          <Link href="/signup" className={PRIMARY_BTN}>Start free trial<Icon name="arrow" className="h-4 w-4" /></Link>
          <Link href="/platform/dashboard" className={SECONDARY_BTN}>Tour the dashboard</Link>
        </div>
      </section>

      <section className="zl-tint relative z-10 mt-12 py-20">
        <div className="mx-auto max-w-6xl px-5 sm:px-8">
          <h2 className="text-center text-3xl sm:text-4xl">More features</h2>
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {others.slice(0, 4).map((o) => (
              <Link key={o.id} href={`/features/${o.id}`} className="rounded-3xl border border-line bg-white p-6 shadow-card transition hover:-translate-y-1 hover:shadow-xl">
                <span className={`mb-4 flex h-11 w-11 items-center justify-center rounded-xl ${o.tint}`}><Icon name={o.icon} className="h-5 w-5" /></span>
                <h3 className="text-lg text-fg">{o.title}</h3>
                <p className="mt-2 text-sm leading-6 text-fg-2">{o.text}</p>
              </Link>
            ))}
          </div>
          <p className="mt-8 text-center"><Link href="/features" className="inline-flex items-center gap-2 text-sm font-bold uppercase tracking-wide text-blue-700">See all features<Icon name="arrow" className="h-4 w-4" /></Link></p>
        </div>
      </section>
    </InfoPage>
  );
}
