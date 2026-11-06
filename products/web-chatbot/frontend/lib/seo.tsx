import { PLANS } from "./pricing";

// Public origin of this app (root layout metadataBase, sitemap, robots and JSON-LD all use it).
// A localhost value is the Docker/dev default, never a real public address, so it falls back to production.
const FROM_ENV = process.env.PUBLIC_APP_BASE_URL || "";
export const SITE_URL = (/localhost|127\.0\.0\.1/.test(FROM_ENV) || !FROM_ENV ? "https://automation.bizdara.com" : FROM_ENV).replace(/\/$/, "");
export const MAIN_SITE = "https://bizdara.com";

export const CONTACT = { email: "support@digidaratechnologies.com", phone: "+91 95004 06945" };

/** Renders schema.org JSON-LD. Escapes "<" so the payload can never close the script tag. */
export function JsonLd({ data }: { data: unknown }) {
  return <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(data).replace(/</g, "\u003c") }} />;
}

const priceNumber = (p: string) => p.replace(/[^\d]/g, "");

/** Site-wide structured data: Organization, WebSite and the BizDARA Automation product with its plans. */
export const SITE_GRAPH = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization", "@id": `${MAIN_SITE}/#organization`, name: "BizDARA", legalName: "DigiDARA Technologies", url: `${MAIN_SITE}/`,
      logo: { "@type": "ImageObject", url: `${MAIN_SITE}/og-bizdara.png` }, areaServed: "India",
      contactPoint: { "@type": "ContactPoint", contactType: "customer support", email: CONTACT.email, telephone: CONTACT.phone, areaServed: "IN", availableLanguage: ["English", "Tamil"] },
    },
    { "@type": "WebSite", "@id": `${SITE_URL}/#website`, url: `${SITE_URL}/`, name: "BizDARA Automation", inLanguage: "en-IN", publisher: { "@id": `${MAIN_SITE}/#organization` } },
    {
      "@type": "SoftwareApplication", "@id": `${SITE_URL}/#software`, name: "BizDARA Automation", url: `${SITE_URL}/`,
      applicationCategory: "BusinessApplication", operatingSystem: "Web",
      description: "AI chatbot and automation for your website, WhatsApp, Instagram and Messenger, with a lead inbox where you can step in any time.",
      publisher: { "@id": `${MAIN_SITE}/#organization` },
      offers: PLANS.map((p) => ({ "@type": "Offer", name: p.name, price: priceNumber(p.price), priceCurrency: "INR", url: `${SITE_URL}/pricing`, description: "Per month, excluding 18% GST. 14-day free trial." })),
    },
  ],
};

export function faqSchema(items: { q: string; a: string }[]) {
  return {
    "@context": "https://schema.org", "@type": "FAQPage",
    mainEntity: items.map((i) => ({ "@type": "Question", name: i.q, acceptedAnswer: { "@type": "Answer", text: i.a } })),
  };
}
