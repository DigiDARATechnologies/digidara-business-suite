import type { Metadata } from "next";
import Link from "next/link";
import { InfoPage, GRADIENT_TEXT } from "../../../components/marketing/InfoPage";
import { Icon } from "../../../components/marketing/parts";
import { SECURITY } from "../../../lib/content";

export const metadata: Metadata = { title: "Security & data | BizDARA Automation", description: "How BizDARA Automation protects your business and your customers' data." };

export default function SecurityPage() {
  return (
    <InfoPage eyebrow="Security & data" title={<>Your customers&apos; data is <span className={GRADIENT_TEXT}>safe with you</span></>} subtitle="Built so each business's conversations and channel access stay private, and you stay in control of your data." ctaTitle="Build on a foundation you can trust" ctaText="Try it free for 14 days and see how it protects your business.">
      <section className="relative z-10 mx-auto max-w-5xl px-5 py-12 sm:px-8">
        <div className="grid gap-6 md:grid-cols-2">
          {SECURITY.map((x) => (
            <article key={x.title} className="rounded-3xl border border-line bg-surface p-8 shadow-card">
              <span className="mb-5 flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500/10 text-emerald-600"><Icon name="tick" className="h-6 w-6" /></span>
              <h2 className="text-xl font-bold text-fg">{x.title}</h2>
              <p className="mt-2 text-[15px] leading-7 text-fg-2">{x.detail}</p>
            </article>
          ))}
        </div>
        <div className="mt-10 rounded-3xl border border-line bg-white p-8 text-center shadow-card">
          <h2 className="text-xl font-bold text-fg">Read the details</h2>
          <p className="mt-2 text-fg-2">Our policies explain exactly what we collect, how we use it and your rights.</p>
          <div className="mt-5 flex flex-wrap justify-center gap-x-8 gap-y-3 text-sm font-bold text-indigo-700">
            <Link href="/privacy" className="underline underline-offset-4">Privacy Policy</Link>
            <Link href="/terms" className="underline underline-offset-4">Terms of Service</Link>
            <Link href="/cookies" className="underline underline-offset-4">Cookies</Link>
            <Link href="/data-deletion" className="underline underline-offset-4">Request data deletion</Link>
          </div>
        </div>
      </section>
    </InfoPage>
  );
}
