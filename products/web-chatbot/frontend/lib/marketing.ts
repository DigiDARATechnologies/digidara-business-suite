/** Marketing copy for the four automations: used by the home page cards, the navbar menu and each landing page. */

export type Automation = {
  slug: string;
  channel: "website" | "whatsapp" | "instagram" | "messenger";
  name: string;
  short: string;
  tone: string;
  glow: string;
  headline: [string, string];
  sub: string;
  badge: string;
  pains: { title: string; text: string }[];
  features: { title: string; text: string }[];
  steps: { title: string; text: string }[];
  needs: string;
  chat: { from: "customer" | "ai"; text: string }[];
  faqs: { q: string; a: string }[];
};

export const AUTOMATIONS: Automation[] = [
  {
    slug: "websiteai",
    channel: "website",
    name: "Website AI Chatbot",
    short: "Turn website visitors into leads while they are still on the page.",
    tone: "from-indigo-500 to-violet-600",
    glow: "bg-indigo-400/30 dark:bg-indigo-600/25",
    headline: ["Every visitor gets an answer.", "Every answer can become a lead."],
    sub: "Add one line of code and an AI assistant greets every visitor, answers from your own content in seconds, and collects their details before they leave.",
    badge: "Website AI Chatbot",
    pains: [
      { title: "Visitors leave without asking", text: "Most people will not fill in a contact form or wait for an email reply. They close the tab and buy elsewhere." },
      { title: "Nobody is there at night", text: "Your site gets visitors at midnight and on holidays. A chatbot is awake when your team is not." },
      { title: "The same questions, all day", text: "Prices, timings, policies. Your team repeats them while real buyers wait." },
    ],
    features: [
      { title: "Live in minutes", text: "Paste one script tag on your site. No developer, no plugin." },
      { title: "Looks like your brand", text: "Your colours, avatar, welcome message and one-tap starter questions." },
      { title: "Answers from your content", text: "Paste FAQs or upload a PDF. It answers from your real prices and policies, and says so when it does not know." },
      { title: "Details before the chat", text: "Optionally ask for name, email and phone first, checked as they are typed." },
      { title: "Hot, Warm or Cold", text: "Every lead is scored with a short summary, so you know who to call first." },
      { title: "Locked to your sites", text: "The chat only runs on the websites you allow." },
    ],
    steps: [
      { title: "Create your agent", text: "Name it, pick a tone and add your rules." },
      { title: "Teach it your business", text: "Paste your FAQ or upload a PDF." },
      { title: "Paste one line on your site", text: "Copy the script from the Go live step. You are live." },
    ],
    needs: "A website where you can paste one line of code. Most site builders allow it.",
    chat: [
      { from: "customer", text: "Do you have rooms for this weekend?" },
      { from: "ai", text: "Yes! We have two rooms free on Saturday. Want me to share rates and book a call back?" },
      { from: "customer", text: "Yes please, 9876543210" },
      { from: "ai", text: "Thanks! The team will call you shortly. Anything else I can help with?" },
    ],
    faqs: [
      { q: "Do I need a developer to add it?", a: "No. You copy one line of code from your dashboard and paste it into your website. If you can add a tracking script, you can add this." },
      { q: "Can I choose where it appears?", a: "Yes. The chat only runs on the websites you allow, and you can change your colours, avatar and starter questions at any time." },
      { q: "Can I reply to a visitor myself?", a: "Yes. Open the conversation in your dashboard and reply. The AI steps aside and your reply reaches the visitor live." },
      { q: "What if it does not know the answer?", a: "It is told to answer only from your content and to say so when it is not sure. You can read every conversation and improve its knowledge." },
    ],
  },
  {
    slug: "whatsappai",
    channel: "whatsapp",
    name: "WhatsApp AI Automation",
    short: "Reply to every WhatsApp message instantly, day and night.",
    tone: "from-emerald-500 to-teal-600",
    glow: "bg-emerald-400/30 dark:bg-emerald-600/20",
    headline: ["Your customers are on WhatsApp.", "Be the first to reply."],
    sub: "Connect your WhatsApp number and let an AI assistant answer questions, capture details and qualify leads in seconds, any time of day. You can step in whenever you like.",
    badge: "WhatsApp AI Automation",
    pains: [
      { title: "Slow replies lose sales", text: "A customer who messages three businesses buys from the one that answers first." },
      { title: "Your phone never stops", text: "You or your team answer the same questions in the evening and on weekends." },
      { title: "Leads get lost in chats", text: "Numbers and requirements sit in a chat thread instead of a list you can follow up." },
    ],
    features: [
      { title: "Connect in one window", text: "Log in with Facebook in Meta's secure window and choose your WhatsApp number. We never see your password." },
      { title: "Instant, always-on replies", text: "Your AI assistant answers from your own knowledge, day and night." },
      { title: "Leads captured in chat", text: "Name, phone and email are asked naturally and checked before they are saved." },
      { title: "You can step in anytime", text: "Reply from the dashboard. The AI pauses so customers only hear from you." },
      { title: "Smart handoff", text: "When someone asks for a person or is ready to pay, you get an email with the reason." },
      { title: "Respects opt-outs", text: "Customers who send STOP are not messaged again." },
    ],
    steps: [
      { title: "Create your agent", text: "Name it, pick a tone and add your rules." },
      { title: "Teach it your business", text: "Paste your FAQ or upload a PDF." },
      { title: "Click Connect WhatsApp", text: "Sign in through Meta, pick your number, approve. Done." },
    ],
    needs: "A WhatsApp Business number and a Facebook (Meta) business login. Meta guides you through the rest.",
    chat: [
      { from: "customer", text: "Hi, what are your Goa package prices?" },
      { from: "ai", text: "Hi! Our 3-night Goa package starts at ₹14,999 per person. Shall I share the inclusions?" },
      { from: "customer", text: "Yes, and are there dates in December?" },
      { from: "ai", text: "Yes, dates are open from 5 December. Share your name and I will have our team confirm." },
    ],
    faqs: [
      { q: "What do I need to connect WhatsApp?", a: "A WhatsApp Business number and a Facebook (Meta) business login. You connect through Meta's own secure window, so we never see your Facebook password." },
      { q: "Can I use a number that is already on WhatsApp?", a: "Yes. Meta guides you through moving it during the connection. A number can be used in one place for the WhatsApp Business API at a time." },
      { q: "Can I reply myself?", a: "Yes. Reply from the Conversations page and the AI pauses in that chat until you resume it. WhatsApp allows replies within 24 hours of the customer's last message, and the dashboard tells you when that window is closed." },
      { q: "Does Meta charge extra?", a: "Meta may charge for WhatsApp conversations under its own pricing. Those charges are separate from DigiDARA Automation credits." },
    ],
  },
  {
    slug: "instagramai",
    channel: "instagram",
    name: "Instagram AI Automation",
    short: "Turn Instagram DMs into qualified leads automatically.",
    tone: "from-pink-500 to-orange-500",
    glow: "bg-pink-400/30 dark:bg-pink-600/20",
    headline: ["Your Instagram DMs are full of buyers.", "Stop leaving them on seen."],
    sub: "Connect your Instagram account and an AI assistant answers every direct message in seconds, collects contact details and hands hot leads to you.",
    badge: "Instagram AI Automation",
    pains: [
      { title: "DMs pile up unanswered", text: "Every unread message after a post or reel is a customer who may not come back." },
      { title: "Replies take hours", text: "By the time you answer, they have moved on to another page." },
      { title: "No way to track leads", text: "Phone numbers and questions are buried in conversations with no list to follow up." },
    ],
    features: [
      { title: "Replies in seconds", text: "Your AI assistant answers DMs from your own knowledge, all day." },
      { title: "No Facebook Page needed", text: "Connect your Professional Instagram account directly." },
      { title: "Reel comments to DMs (coming soon)", text: "Reply to comments on your reels and send the details privately, with an optional follow-first step." },
      { title: "DMs become leads", text: "Name, phone and email are collected in the chat and checked before saving." },
      { title: "Hot, Warm or Cold", text: "Leads are scored with a short summary so you call the right people first." },
      { title: "Hand over in one click", text: "Take over any chat from the dashboard and the AI steps aside." },
      { title: "One dashboard", text: "See Instagram next to WhatsApp, Messenger and your website." },
    ],
    steps: [
      { title: "Create your agent", text: "Name it, pick a tone and add your rules." },
      { title: "Teach it your business", text: "Paste your FAQ or upload a PDF." },
      { title: "Connect Instagram", text: "Log in, allow access to your messages, and you are live." },
    ],
    needs: "An Instagram Professional account (Business or Creator).",
    chat: [
      { from: "customer", text: "Hi! Is this bag available in black? 😍" },
      { from: "ai", text: "Hi! Yes, the black one is in stock at ₹1,799. Want me to share delivery details?" },
      { from: "customer", text: "Yes, I'm in Pune" },
      { from: "ai", text: "We deliver to Pune in 3-4 days. Share your number and our team will help you order." },
    ],
    faqs: [
      { q: "What do I need to connect Instagram?", a: "A Professional (Business or Creator) Instagram account. You log in and allow access to read and reply to your messages." },
      { q: "Do I need a Facebook Page?", a: "No. You connect your Instagram account directly." },
      { q: "Can the AI reply to comments on my reels?", a: "This is coming soon. You will pick a reel, add trigger words and write the details to send. Matching comments get a public reply and a private message, and you can ask people to follow you first. It is included with Instagram AI Automation, with no extra charge beyond your normal AI tokens." },
      { q: "Can I take over a conversation?", a: "Yes. Open it in your dashboard, reply yourself, and the AI stays quiet until you hand it back." },
      { q: "Is there a time limit for replies?", a: "Instagram allows replies within 24 hours of the customer's last message, and the dashboard tells you when that window has closed." },
    ],
  },
  {
    slug: "facebookai",
    channel: "messenger",
    name: "Facebook Messenger AI Automation",
    short: "Answer your Facebook Page messages 24/7 and capture every lead.",
    tone: "from-blue-500 to-cyan-500",
    glow: "bg-blue-400/30 dark:bg-cyan-600/20",
    headline: ["Your Facebook Page never sleeps.", "Neither should your replies."],
    sub: "Connect your Facebook Page and an AI assistant answers every Messenger chat in seconds, captures details, and flags the customers who need a person.",
    badge: "Facebook Messenger AI Automation",
    pains: [
      { title: "Page messages go cold", text: "People message your Page after seeing an ad or post, then buy from whoever replies first." },
      { title: "Ads bring chats you cannot keep up with", text: "More clicks mean more messages, and your team cannot answer all of them at once." },
      { title: "No record of who asked", text: "Without capture, contact details disappear when the chat scrolls away." },
    ],
    features: [
      { title: "24/7 Page replies", text: "Your AI assistant answers Messenger chats from your own knowledge, day and night." },
      { title: "Choose your Page", text: "Connect the Facebook Page you manage and pick which one to automate." },
      { title: "Post comments to messages (coming soon)", text: "Reply to comments on your Page posts and send the details in a private message." },
      { title: "Leads captured", text: "Contact details are collected in the chat and checked before saving." },
      { title: "Hot, Warm or Cold", text: "Every lead is scored with a short summary of what they want." },
      { title: "Human handoff built in", text: "When someone needs a person, you get an email with the reason and the AI steps aside." },
      { title: "Same AI, same dashboard", text: "Manage Messenger with WhatsApp, Instagram and your website in one place." },
    ],
    steps: [
      { title: "Create your agent", text: "Name it, pick a tone and add your rules." },
      { title: "Teach it your business", text: "Paste your FAQ or upload a PDF." },
      { title: "Connect your Page", text: "Log in with Facebook, choose your Page and approve. You are live." },
    ],
    needs: "A Facebook Page that you manage.",
    chat: [
      { from: "customer", text: "Hello, do you offer free delivery?" },
      { from: "ai", text: "Hello! Yes, delivery is free on orders above ₹999. Would you like the menu?" },
      { from: "customer", text: "Sure, I'm ordering for 6 people" },
      { from: "ai", text: "Great! Share your name and number and our team will confirm the order." },
    ],
    faqs: [
      { q: "What do I need to connect Messenger?", a: "A Facebook Page that you manage. You log in with Facebook, choose the Page and allow access to its messages." },
      { q: "Can I choose which Page?", a: "Yes. If you manage several Pages, you pick the one to connect." },
      { q: "Can the AI reply to comments on my Page posts?", a: "This is coming soon. You will pick a post, add trigger words and write the details to send. Matching comments get a public reply and a private message. It is included with Facebook Messenger AI Automation, with no extra charge beyond your normal AI tokens." },
      { q: "Can I reply to customers myself?", a: "Yes. Reply from the dashboard and the AI pauses in that chat until you hand it back." },
      { q: "What happens when a customer wants a person?", a: "The AI flags the chat, emails you the reason and steps aside so you can take over." },
    ],
  },
];

export function getAutomation(slug: string): Automation {
  const found = AUTOMATIONS.find((a) => a.slug === slug);
  if (!found) throw new Error(`Unknown automation: ${slug}`);
  return found;
}
