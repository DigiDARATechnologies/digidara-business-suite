// Mirrors backend/billing_plans.py (Oct 2026). Prices are in rupees, per month (plans) or one-time (token packs),
// and exclude 18% GST. If the backend prices change, change them here too.

export const GST_NOTE = "Prices exclude 18% GST";
export const TRIAL = { days: 14, tokens: "600K" };
export const EXTRA_CHANNEL = { price: "₹199", unit: "/month per channel" };

export type PlanInfo = {
  code: "starter" | "pro" | "social" | "flex" | "premium";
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
  {code:"starter",name:"Starter",tagline:"Getting started",price:"₹499",tokens:"3M",channels:1,documents:"5",popular:false,inherits:"Plan includes:",extras:["3M AI tokens every month","Choose any 1 platform","5 knowledge documents","Lead capture and conversation inbox","Human handoff and replies"]},
  {code:"pro",name:"Pro",tagline:"Growing teams",price:"₹1,499",tokens:"12M",channels:2,documents:"10",popular:true,inherits:"Plan includes:",extras:["12M AI tokens every month","Choose any 2 platforms","10 knowledge documents","Lead capture and conversation inbox","Human handoff and replies"]},
  {code:"social",name:"Social",tagline:"All social channels",price:"₹1,999",tokens:"20M",channels:3,documents:"25",popular:false,inherits:"Plan includes:",extras:["20M AI tokens every month","All 3 social platforms","25 knowledge documents","Lead capture and conversation inbox","Human handoff and replies"]},
  {code:"flex",name:"Flex",tagline:"Choose your platforms",price:"₹1,999",tokens:"20M",channels:3,documents:"25",popular:false,inherits:"Plan includes:",extras:["20M AI tokens every month","Choose any 3 platforms","25 knowledge documents","Lead capture and conversation inbox","Human handoff and replies"]},
  {code:"premium",name:"Premium",tagline:"Higher-volume automation",price:"₹2,999",tokens:"40M",channels:4,documents:"Unlimited",popular:false,inherits:"Plan includes:",extras:["40M AI tokens every month","All 4 platforms","Unlimited knowledge documents","Lead capture and conversation inbox","Human handoff and replies"]},
];

export const TOKEN_PACKS = [
  { tokens: "2M", price: "₹399", popular: false },
  { tokens: "10M", price: "₹1,799", popular: true },
  { tokens: "40M", price: "₹5,999", popular: false },
];

export type CompareRow = { label: string; hint?: string; highlight?: boolean; trial: string | boolean; starter: string | boolean; pro: string | boolean; social: string | boolean; flex: string | boolean; premium: string | boolean };
export const COMPARE: {group: string; rows: CompareRow[]}[] = [
 {group:"Usage",rows:[
  {label:"AI tokens per month",trial:"600K / 14 days",starter:"3M",pro:"12M",social:"20M",flex:"20M",premium:"40M"},
  {label:"Knowledge documents",trial:"10",starter:"5",pro:"10",social:"25",flex:"25",premium:"Unlimited"},
 ]},
 {group:"Platforms",rows:[
  {label:"Included platforms",trial:"Choose any 2",starter:"Choose any 1",pro:"Choose any 2",social:"All 3 social",flex:"Choose any 3",premium:"All 4"},
  {label:"Website chat",trial:"If selected",starter:"If selected",pro:"If selected",social:false,flex:"If selected",premium:true},
  {label:"Extra platform add-on",trial:false,starter:true,pro:true,social:false,flex:true,premium:false},
  {label:"Instagram & Facebook comment automation",highlight:true,hint:"Coming soon. Included with Instagram and Facebook Messenger automation at no extra charge.",trial:"Coming soon",starter:"Coming soon",pro:"Coming soon",social:"Coming soon",flex:"Coming soon",premium:"Coming soon"},
 ]},
 {group:"Leads and control",rows:[
  {label:"Lead capture and summaries",trial:true,starter:true,pro:true,social:true,flex:true,premium:true},
  {label:"Human handoff and conversation inbox",trial:true,starter:true,pro:true,social:true,flex:true,premium:true},
  {label:"Optional token top-ups",trial:true,starter:true,pro:true,social:true,flex:true,premium:true},
 ]},
];

export const PRICING_FAQS = [
  { q: "Is there a free trial?", a: "Yes. Every new account gets a 14-day free trial with 600K AI tokens and Pro-plan limits. No credit card is needed." },
  { q: "What is an AI token, and how many will I use?", a: "Tokens are what your AI replies use. One reply typically uses a few thousand tokens, depending on how much knowledge you add. Your own replies, and the time an agent is paused, cost nothing." },
  { q: "What happens if I run out of tokens in a month?", a: "You are warned as tokens run low. If they run out, the AI stops answering until you buy a token pack or your plan tokens reset on the 1st. Leads are still captured." },
  { q: "Do token packs expire?", a: "No. Packs are one-time top-ups held on your account. They are used only after your plan's monthly tokens run out." },
  { q: "Does comment automation cost extra?", a: "No. Replying to comments on Instagram reels and Facebook Page posts is coming soon and will be included with Instagram AI Automation and Facebook Messenger AI Automation on every plan. You only use your normal AI tokens, and fixed-text replies to comments use none." },
  { q: "Can I add a channel without upgrading?", a: "Yes. Add WhatsApp, Instagram or Messenger as an extra channel for ₹199 per month, on any plan." },
  { q: "How does billing work?", a: "Plans renew monthly and you can cancel any time; a cancelled plan stays active until the end of the billing period. Prices are in Indian rupees, exclude 18% GST, and are paid online." },
  { q: "Can I get a refund?", a: "See our Refund Policy for the details. Trial credits have no cash value and cannot be refunded." },
];
