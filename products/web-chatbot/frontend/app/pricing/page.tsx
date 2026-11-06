import type { Metadata } from "next";
import { PricingView } from "../../components/marketing/PricingView";
import { PRICING_FAQS } from "../../lib/pricing";
import { JsonLd, faqSchema } from "../../lib/seo";

export const metadata: Metadata = {
  title: "Pricing | BizDARA Automation",
  description: "Start with a 14-day free trial, then pick a monthly plan from ₹499. AI chatbot for your website, WhatsApp, Instagram and Messenger.",
};

export default function PricingPage() {
  return (
    <>
      <JsonLd data={faqSchema(PRICING_FAQS)} />
      <PricingView />
    </>
  );
}
