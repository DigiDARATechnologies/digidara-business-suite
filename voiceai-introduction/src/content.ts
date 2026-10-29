export const FAQS = [
  { q: "Does it make real phone calls, or is it just a chatbot?", a: "It makes real phone calls to actual mobile and landline numbers. The AI speaks, listens and has a full two-way conversation — just like a human agent would." },
  { q: "Which languages does it support?", a: "English and Tamil are fully supported. Both sound natural — we have put careful effort into making Tamil feel local and warm, not translated or robotic. The person you call can choose their language at the start of the call." },
  { q: "How do I make sure it doesn't bother people on do-not-call lists?", a: "Before every single call, the system automatically checks whether that number is on your no-call list. If it is, the number is skipped — no manual work needed. If someone asks not to be called again, that request is recorded." },
  { q: "Can I give it a script or tell it about my product?", a: "Yes. Write the campaign goal and upload product information, FAQs or pricing documents. The AI reads those and uses them naturally during calls, so it answers from approved details rather than guessing." },
  { q: "How quickly can I get started?", a: "Create a workspace, upload your lead list and launch your first campaign within a day. No complex technical setup required." },
  { q: "Will it replace my sales or counselling team?", a: "No. Voice AI handles the first conversation — contacting leads, answering common questions and capturing the outcome. Your people then spend their time on the leads who are interested." },
  { q: "Can I listen back to calls?", a: "Yes. Every call can be reviewed with its recording, transcript, summary, interest score and cost, so you always know what was said." },
  { q: "How does pricing work?", a: "Plans are monthly, with AI call minutes included each month and the option to add minute packs or a dedicated calling number. See the pricing page for current plans." },
  { q: "Does the AI say it is an AI?", a: "Yes. The assistant identifies itself as an AI voice assistant in its greeting, so people always know who they are talking to." },
];

export const PLANS = [
  {
    name: "Free trial",
    price: "₹0",
    unit: "to start",
    desc: "Try Voice AI with your own leads before you pay.",
    cta: "Start for free",
    features: ["Create your workspace in minutes", "Upload a lead list and run your first campaign", "English and Tamil conversations", "Recordings, transcripts and summaries", "Interest scoring after every call"],
  },
  {
    name: "Pro",
    price: "₹4,999",
    unit: "/ month",
    desc: "For teams that call every day and want results, not busywork.",
    popular: true,
    cta: "Choose Pro",
    features: ["AI call minutes included every month", "Unlimited campaigns and bulk calling", "Multiple team users", "Do-not-call protection on every call", "Live campaign dashboard with cost per call", "Extra minute packs when you need them", "English and Tamil conversations"],
  },
  {
    name: "Enterprise",
    price: "Custom",
    unit: "",
    desc: "For larger teams with higher volumes and special needs.",
    cta: "Talk to us",
    features: ["Higher call volumes", "More team users and roles", "Custom campaign set-up with our team", "Priority support", "Plans built around your volumes"],
  },
];

export const COMPARE: [string, boolean | string, boolean | string, boolean | string][] = [
  ["English and Tamil conversations", true, true, true],
  ["Recordings, transcripts and summaries", true, true, true],
  ["Interest score (0–100) after every call", true, true, true],
  ["Do-not-call protection", true, true, true],
  ["Knowledge base and custom scripts", true, true, true],
  ["Bulk calling from a lead list", "First campaign", "Unlimited", "Unlimited"],
  ["Monthly AI call minutes", "Trial minutes", "Included", "Custom"],
  ["Extra minute packs", false, true, true],
  ["Team users", "1", "Multiple", "Custom"],
  ["Dedicated calling number (₹299 / month)", false, true, true],
  ["Priority support", false, false, true],
];

export const POLICY_DATE = "26 October 2026";
