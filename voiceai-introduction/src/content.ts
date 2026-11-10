export const FAQS = [
  { q: "Does it make real phone calls, or is it just a chatbot?", a: "It makes real phone calls to actual mobile and landline numbers. The AI speaks, listens and has a full two-way conversation — just like a human agent would." },
  { q: "Which languages does it support?", a: "English and Tamil are fully supported. Both sound natural — we have put careful effort into making Tamil feel local and warm, not translated or robotic. The person you call can choose their language at the start of the call." },
  { q: "How do I make sure it doesn't bother people on do-not-call lists?", a: "Before every single call, the system automatically checks whether that number is on your no-call list. If it is, the number is skipped — no manual work needed. If someone asks not to be called again, that request is recorded." },
  { q: "Can I give it a script or tell it about my product?", a: "Yes. Write the campaign goal and upload product information, FAQs or pricing documents. The AI reads those and uses them naturally during calls, so it answers from approved details rather than guessing." },
  { q: "Is there a free trial?", a: "Yes. A new workspace starts with a 14-day free trial that includes 30 AI call minutes, so you can run a real campaign with your own leads before choosing a plan." },
  { q: "How quickly can I get started?", a: "Create a workspace, upload your lead list and launch your first campaign within a day. No complex technical setup required." },
  { q: "Will it replace my sales or counselling team?", a: "No. Voice AI handles the first conversation — contacting leads, answering common questions and capturing the outcome. Your people then spend their time on the leads who are interested." },
  { q: "Can I listen back to calls?", a: "Yes. Every call can be reviewed with its recording, transcript, summary, interest score and cost, so you always know what was said." },
  { q: "How does pricing work?", a: "Plans are monthly and based on AI call minutes: Starter ₹1,499 (200 minutes), Pro ₹4,999 (700), Growth ₹7,999 (1,150) and Premium ₹12,999 (1,900). Extra minutes cost ₹7.50 to ₹9 each depending on your plan, or you can buy a one-time pack. A dedicated calling number is ₹299 a month. Prices exclude GST." },
  { q: "Does the AI say it is an AI?", a: "Yes. The assistant identifies itself as an AI voice assistant in its greeting, so people always know who they are talking to." },
];

/* Plans mirror products/voice-ai (app/services/plan_service.py PLAN_CATALOG, approved launch pricing).
   Prices are per month in INR and exclude GST. New workspaces start with a 14-day free trial that includes 30 AI call minutes. */
export const TRIAL = { days: 14, minutes: 30 };

export const PLANS = [
  {
    name: "Starter",
    price: "₹1,499",
    unit: "/ month",
    desc: "For businesses starting with AI calling.",
    cta: "Get started",
    features: ["200 AI call minutes / month (₹7.5 per minute)", "Extra minutes at ₹9 per minute", "1 team user", "2 campaigns", "Calls one at a time (bulk calling starts on Pro)", "English and Tamil conversations"],
  },
  {
    name: "Pro",
    price: "₹4,999",
    unit: "/ month",
    desc: "For teams that call every day and want results, not busywork.",
    popular: true,
    cta: "Choose Pro",
    features: ["700 AI call minutes / month (₹7.1 per minute)", "Extra minutes at ₹8 per minute", "2 team users", "10 campaigns", "Bulk calling included", "English and Tamil conversations"],
  },
  {
    name: "Growth",
    price: "₹7,999",
    unit: "/ month",
    desc: "For growing teams running many campaigns at once.",
    cta: "Choose Growth",
    features: ["1,150 AI call minutes / month (₹7.0 per minute)", "Extra minutes at ₹8 per minute", "3 team users", "Unlimited campaigns", "Bulk calling included", "English and Tamil conversations"],
  },
  {
    name: "Premium",
    price: "₹12,999",
    unit: "/ month",
    desc: "For call-heavy sales, admissions and support teams.",
    cta: "Choose Premium",
    features: ["1,900 AI call minutes / month (₹6.8 per minute)", "Extra minutes at ₹7.50 per minute", "3 team users", "Unlimited campaigns", "Bulk calling included", "English and Tamil conversations"],
  },
];

export const COMPARE: [string, boolean | string, boolean | string, boolean | string, boolean | string][] = [
  ["AI call minutes per month", "200", "700", "1,150", "1,900"],
  ["Effective price per minute", "₹7.5", "₹7.1", "₹7.0", "₹6.8"],
  ["Extra minutes (per minute)", "₹9", "₹8", "₹8", "₹7.50"],
  ["Team users", "1", "2", "3", "3"],
  ["Campaigns", "2", "10", "Unlimited", "Unlimited"],
  ["Bulk calling from a lead list", false, true, true, true],
  ["English and Tamil conversations", true, true, true, true],
  ["Recordings, transcripts and summaries", true, true, true, true],
  ["Interest score (0–100) after every call", true, true, true, true],
  ["Do-not-call protection", true, true, true, true],
  ["Knowledge base and custom scripts", true, true, true, true],
  ["Extra minute packs (100 / 500 / 1,000 minutes)", true, true, true, true],
  ["Dedicated calling number (₹299 / month)", true, true, true, true],
];

export const POLICY_DATE = "26 October 2026";
