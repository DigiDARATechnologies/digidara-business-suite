import { ReactNode } from "react";
import { SiteNavbar } from "../SiteNavbar";
import { FinalCta, GRADIENT_TEXT, HeroGlow, MarketingFooter } from "./parts";

/** Shell for the dedicated marketing pages (how it works, dashboard, channels, security, features, use cases, FAQ). */
export function InfoPage({ eyebrow, title, subtitle, children, ctaTitle, ctaText }: {
  eyebrow: string; title: ReactNode; subtitle: string; children: ReactNode; ctaTitle?: string; ctaText?: string;
}) {
  return (
    <div className="zl relative min-h-screen overflow-x-clip bg-canvas text-fg">
      <HeroGlow />
      <SiteNavbar />
      <section className="relative z-10 mx-auto max-w-4xl px-5 pb-12 pt-16 text-center sm:px-8 sm:pt-24">
        <p className="mb-5 text-sm font-bold uppercase tracking-[0.18em] text-blue-700">{eyebrow}</p>
        <h1 className="text-balance text-5xl leading-[1.08] text-fg sm:text-[4rem]">{title}</h1>
        <p className="mx-auto mt-5 max-w-2xl text-balance text-lg leading-8 text-fg-2 sm:text-xl">{subtitle}</p>
      </section>
      {children}
      <FinalCta title={ctaTitle} text={ctaText} />
      <MarketingFooter />
    </div>
  );
}

export { GRADIENT_TEXT };
