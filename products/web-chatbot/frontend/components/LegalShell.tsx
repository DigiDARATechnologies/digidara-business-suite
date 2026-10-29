import { ReactNode } from "react";
import { SiteNavbar } from "./SiteNavbar";
import { MarketingFooter } from "./marketing/parts";

export const SUPPORT_EMAIL = "support@digidaratechnologies.com";

/** Shared page for the policy / support pages: site navbar, readable column, cross-linked footer. */
export function LegalShell({ title, updated, intro, children, wide = false }: { title: string; updated?: string; intro?: string; children: ReactNode; wide?: boolean }) {
  return (
    <div className="zl min-h-screen bg-canvas text-fg">
      <SiteNavbar />
      <main className={`mx-auto px-5 py-14 sm:px-8 ${wide ? "max-w-5xl" : "max-w-3xl"}`}>
        <h1 className="text-4xl leading-[1.1] sm:text-5xl">{title}</h1>
        {updated && <p className="mt-2 text-sm text-fg-3">Last updated: {updated}</p>}
        {intro && <p className="mt-5 text-base leading-7 text-fg-2">{intro}</p>}
        <div className="mt-10 flex flex-col gap-9 text-[15px] leading-7 text-fg-2">{children}</div>
      </main>
      <MarketingFooter />
    </div>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="mb-2 text-xl font-bold text-fg">{title}</h2>
      <div className="flex flex-col gap-3">{children}</div>
    </section>
  );
}

export function Bullets({ items }: { items: ReactNode[] }) {
  return (
    <ul className="list-disc space-y-1.5 pl-5 marker:text-indigo-500">
      {items.map((it, i) => <li key={i}>{it}</li>)}
    </ul>
  );
}

export function MailLink() {
  return <a href={`mailto:${SUPPORT_EMAIL}`} className="font-semibold text-indigo-600 underline hover:text-indigo-500 dark:text-indigo-300">{SUPPORT_EMAIL}</a>;
}
