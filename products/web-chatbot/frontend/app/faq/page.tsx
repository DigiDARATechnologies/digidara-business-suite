import type { Metadata } from "next";
import Link from "next/link";
import { InfoPage, GRADIENT_TEXT } from "../../components/marketing/InfoPage";
import { FaqList } from "../../components/marketing/parts";
import { FAQS } from "../../lib/content";
import { JsonLd, faqSchema } from "../../lib/seo";

export const metadata: Metadata = { title: "FAQ | BizDARA Automation", description: "Answers to common questions about setup, channels, data safety and pricing." };

export default function FaqPage() {
  return (
    <>
    <JsonLd data={faqSchema(FAQS)} />
    <InfoPage eyebrow="FAQ" title={<>Questions, <span className={GRADIENT_TEXT}>answered</span></>} subtitle="Everything people ask before they start. Can't find yours? We're happy to help.">
      <section className="relative z-10 mx-auto max-w-3xl px-5 pb-12 sm:px-8">
        <FaqList items={FAQS} />
        <p className="mt-8 text-center text-fg-2">Still unsure? Visit the <Link href="/help" className="font-bold text-indigo-700 underline underline-offset-4">Help centre</Link> or <Link href="/contact" className="font-bold text-indigo-700 underline underline-offset-4">talk to us</Link>.</p>
      </section>
    </InfoPage>
    </>
  );
}
