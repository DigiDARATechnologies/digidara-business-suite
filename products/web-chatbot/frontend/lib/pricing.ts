// Mirrors backend/billing_plans.py (Oct 2026). Prices are in rupees, per month (plans) or one-time (token packs),
// and exclude 18% GST. If the backend prices change, change them here too.

export const GST_NOTE = "Prices exclude 18% GST";
export const TRIAL = { days: 14, tokens: "600K" };
export const EXTRA_CHANNEL = { price: "₹199", unit: "/month per channel" };

export type PlanInfo = {
  code: "starter" | "pro" | "premium";
  name: string;
  tagline: string;
  price: string;
  tokens: string;
  channels: number;
  documents: string;
  popular: boolean;
  /** "Everything in X +" line shown above the extras */
  inherits: string;
  extras: string[];
};

export const PLANS: PlanInfo[] = [
  {
    code: "starter", name: "Starter", tagline: "Beginner-friendly", price: "₹499", tokens: "3M", channels: 1, documents: "20", popular: false,
    inherits: "All the essentials:",
    extras: ["3M AI tokens every month", "Website chat + 1 social channel", "20 knowledge documents", "Lead capture, scoring & summaries", "Human takeover in one click", "Conversation inbox & usage per agent"],
  },
  {
    code: "pro", name: "Pro", tagline: "Most businesses start here", price: "₹1,499", tokens: "12M", channels: 2, documents: "100", popular: true,
    inherits: "Everything in Starter +",
    extras: ["12M AI tokens every month", "Website chat + 2 social channels", "100 knowledge documents"],
  },
  {
    code: "premium", name: "Premium", tagline: "High-volume businesses", price: "₹2,999", tokens: "40M", channels: 3, documents: "Unlimited", popular: false,
    inherits: "Everything in Pro +",
    extras: ["40M AI tokens every month", "Website chat + all 3 social channels", "Unlimited knowledge documents"],
  },
];

export const TOKEN_PACKS = [
  { tokens: "2M", price: "₹399", popular: false },
  { tokens: "10M", price: "₹1,799", popular: true },
  { tokens: "40M", price: "₹5,999", popular: false },
];

export type CompareRow = { label: string; hint?: string; trial: string | boolean; starter: string | boolean; pro: string | boolean; premium: string | boolean };
export const COMPARE: { group: string; rows: CompareRow[] }[] = [
  {
    group: "Usage",
    rows: [
      { label: "AI tokens", hint: "One AI reply typically uses a few thousand tokens.", trial: "600K (14 days)", starter: "3M / month", pro: "12M / month", premium: "40M / month" },
      { label: "Token packs", hint: "One-time top-ups that never expire.", trial: false, starter: true, pro: true, premium: true },
    ],
  },
  {
    group: "Channels",
    rows: [
      { label: "Website chat widget", trial: true, starter: true, pro: true, premium: true },
      { label: "WhatsApp, Instagram, Messenger", hint: "Pick which social channels to connect.", trial: "2 channels", starter: "1 channel", pro: "2 channels", premium: "All 3" },
      { label: "Extra channel add-on", hint: "₹199 per channel per month.", trial: false, starter: true, pro: true, premium: false },
    ],
  },
  {
    group: "Knowledge & AI",
    rows: [
      { label: "Knowledge documents", trial: "100", starter: "20", pro: "100", premium: "Unlimited" },
      { label: "Answers only from your content", trial: true, starter: true, pro: true, premium: true },
    ],
  },
  {
    group: "Leads & control",
    rows: [
      { label: "Lead capture, scoring (Hot / Warm / Cold) & summaries", trial: true, starter: true, pro: true, premium: true },
      { label: "Human takeover — AI pauses when you reply", trial: true, starter: true, pro: true, premium: true },
      { label: "Conversation inbox & dashboard analytics", trial: true, starter: true, pro: true, premium: true },
      { label: "Usage shown per agent", trial: true, starter: true, pro: true, premium: true },
    ],
  },
];

export const PRICING_FAQS = [
  { q: "Is there a free trial?", a: "Yes. Every new account gets a 14-day free trial with 600K AI tokens and Pro-plan limits. No credit card is needed." },
  { q: "What is an AI token, and how many will I use?", a: "Tokens are what your AI replies use. One reply typically uses a few thousand tokens, depending on how much knowledge you add. Your own replies, and the time an agent is paused, cost nothing." },
  { q: "What happens if I run out of tokens in a month?", a: "You are warned as tokens run low. If they run out, the AI stops answering until you buy a token pack or your plan tokens reset on the 1st. Leads are still captured." },
  { q: "Do token packs expire?", a: "No. Packs are one-time top-ups held on your account. They are used only after your plan's monthly tokens run out." },
  { q: "Can I add a channel without upgrading?", a: "Yes. Add WhatsApp, Instagram or Messenger as an extra channel for ₹199 per month, on any plan." },
  { q: "How does billing work?", a: "Plans renew monthly and you can cancel any time; a cancelled plan stays active until the end of the billing period. Prices are in Indian rupees, exclude 18% GST, and are paid online." },
  { q: "Can I get a refund?", a: "See our Refund Policy for the details. Trial credits have no cash value and cannot be refunded." },
];
