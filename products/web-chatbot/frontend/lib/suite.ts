// The BizDARA suite catalogue shared by the navbar and the footer (mirrors src/data.js on product/business-landing).
// The four automations open inside this app; every other product lives on the main site.

export const SITE = "https://bizdara.com";
export const ACADEMY_URL = "https://digidaraaiacademy.com/";
export const PHONE = { label: "+91 95004 06945", tel: "tel:+919500406945" };
export const SUPPORT_EMAIL = "support@digidaratechnologies.com";
export const TAGLINE = "One AI suite for every customer conversation";

export type SuiteProduct = { id: string; name: string; short: string; url: string; color: string; soon?: boolean };

export const SUITE_PRODUCTS: SuiteProduct[] = [
  { id: "chatbot", name: "Website AI Chatbot", short: "No-code AI chatbots trained on your website, docs and FAQs.", url: "/websiteai", color: "#7c5cff" },
  { id: "whatsapp", name: "WhatsApp AI Automation", short: "Official WhatsApp Business API with AI replies, broadcasts and catalogs.", url: "/whatsappai", color: "#25d366" },
  { id: "instagram", name: "Instagram AI Automation", short: "Auto-reply to DMs, comments and story mentions — turn followers into buyers.", url: "/instagramai", color: "#e1306c" },
  { id: "messenger", name: "Messenger AI Automation", short: "Smart Messenger bots for ads, pages and lead generation.", url: "/facebookai", color: "#0084ff" },
  { id: "voice", name: "AI Voice Agent Calling", short: "Human-like AI agents that make and answer calls in multiple languages.", url: `${SITE}/voiceai`, color: "#ff8a00" },
  { id: "ivr", name: "IVR Call Management", short: "Answer every call, route it to the right person, record it and review it with AI.", url: `${SITE}/ivr`, color: "#14b8a6" },
  { id: "crm", name: "AI CRM", short: "Every lead from every channel in one AI-powered pipeline.", url: `${SITE}/crm`, color: "#00d4ff" },
  { id: "people", name: "AI People Management", short: "AI-powered HR for growing teams — hiring, attendance, payroll and employee support in one place.", url: `${SITE}/ai-people-management`, color: "#14b8a6", soon: true },
  { id: "finance", name: "AI Finance", short: "Simple AI finance tools for MSMEs — invoicing, payment follow-ups and clear money insights.", url: `${SITE}/ai-finance`, color: "#eab308", soon: true },
];

/** [full name, id] */
export const SOLUTIONS: [string, string][] = [
  ["DigiDARA for E-commerce & Retail", "ecommerce"], ["DigiDARA for Real Estate", "real-estate"], ["DigiDARA for Healthcare & Clinics", "healthcare"],
  ["DigiDARA for Education & Training", "education"], ["DigiDARA for Startups & SaaS", "startups"], ["DigiDARA for Agencies & Consultants", "agencies"],
  ["DigiDARA for Restaurants & Hospitality", "hospitality"], ["DigiDARA for Finance & Insurance", "finance"],
];

export const isExternal = (href: string) => href.startsWith("http");
