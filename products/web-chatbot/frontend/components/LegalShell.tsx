import Link from "next/link";
import { ReactNode } from "react";
import { SiteNavbar } from "./SiteNavbar";

export const SUPPORT_EMAIL = "support@digidaratechnologies.com";

const FOOTER_LINKS = [
  { label: "Help centre", href: "/help" },
  { label: "Terms", href: "/terms" },
  { label: "Privacy", href: "/privacy" },
  { label: "Refunds", href: "/refund" },
  { label: "Cookies", href: "/cookies" },
  { label: "Data deletion", href: "/data-deletion" },
  { label: "Contact", href: "/contact" },
];

/** Shared page for the policy / support pages: site navbar, readable column, cross-linked footer. */
export function LegalShell({ title, updated, intro, children, wide = false }: { title: string; updated?: string; intro?: string; children: ReactNode; wide?: boolean }) {
  return (
    <div className="min-h-screen bg-canvas text-fg">
      <SiteNavbar />
      <main className={`mx-auto px-5 py-14 sm:px-8 ${wide ? "max-w-5xl" : "max-w-3xl"}`}>
        <h1 className="text-3xl font-black tracking-tight sm:text-4xl">{title}</h1>
        {updated && <p className="mt-2 text-sm text-fg-3">Last updated: {updated}</p>}
        {intro && <p className="mt-5 text-base leading-7 text-fg-2">{intro}</p>}
        <div className="mt-10 flex flex-col gap-9 text-[15px] leading-7 text-fg-2">{children}</div>
      </main>
      <footer className="border-t border-line py-8">
        <nav className="mx-auto flex max-w-3xl flex-wrap justify-center gap-x-6 gap-y-2 px-5" aria-label="Legal">
          {FOOTER_LINKS.map((l) => (
            <Link key={l.href} href={l.href} className="text-sm text-fg-2 transition hover:text-fg">{l.label}</Link>
          ))}
        </nav>
        <p className="mt-4 text-center text-xs text-fg-3">© {new Date().getFullYear()} DigiDARA Automation, a product of Digidara Technologies.</p>
      </footer>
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
