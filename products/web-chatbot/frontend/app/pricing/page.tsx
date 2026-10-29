import type { Metadata } from "next";
import { PricingView } from "../../components/marketing/PricingView";

export const metadata: Metadata = {
  title: "Pricing | BizDARA Automation",
  description: "Start with a 14-day free trial, then pick a monthly plan from ₹499. AI chatbot for your website, WhatsApp, Instagram and Messenger.",
};

export default function PricingPage() {
  return <PricingView />;
}
