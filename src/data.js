import {
  Bot, MessageCircle, Instagram, Facebook, PhoneCall, Users,
  ShoppingBag, Building2, Stethoscope, GraduationCap, Rocket, Briefcase, UtensilsCrossed, Landmark, UserCog, Wallet,
} from 'lucide-react'

// Industry solutions — what we do for each type of business (navbar dropdown and /solutions)
export const SOLUTIONS = [
  {
    id: 'ecommerce', name: 'DigiDARA for E-commerce & Retail', icon: ShoppingBag, color: '#7c5cff',
    text: 'Answer product, stock and delivery questions instantly, recover abandoned carts on WhatsApp and turn Instagram comments into orders.',
    products: ['chatbot', 'whatsapp', 'instagram'],
  },
  {
    id: 'real-estate', name: 'DigiDARA for Real Estate', icon: Building2, color: '#0084ff',
    text: 'Qualify every enquiry from ads and portals, book site visits automatically and keep every lead in one pipeline until the deal closes.',
    products: ['messenger', 'voice', 'crm'],
  },
  {
    id: 'healthcare', name: 'DigiDARA for Healthcare & Clinics', icon: Stethoscope, color: '#25d366',
    text: 'Book, confirm and reschedule appointments by chat or voice call, and send reminders so fewer patients miss their slot.',
    products: ['voice', 'whatsapp', 'crm'],
  },
  {
    id: 'education', name: 'DigiDARA for Education & Training', icon: GraduationCap, color: '#ff8a00',
    text: 'Handle admissions questions around the clock, follow up with every student enquiry and keep parents informed on the apps they already use.',
    products: ['chatbot', 'whatsapp', 'crm'],
  },
  {
    id: 'startups', name: 'DigiDARA for Startups & SaaS', icon: Rocket, color: '#00d4ff',
    text: 'Give every visitor an instant answer, capture leads from day one and scale support without growing the team at the same speed.',
    products: ['chatbot', 'messenger', 'crm'],
  },
  {
    id: 'agencies', name: 'DigiDARA for Agencies & Consultants', icon: Briefcase, color: '#e1306c',
    text: 'Run campaign flows and lead capture for your clients from one suite, with clean reporting on what each campaign delivers.',
    products: ['instagram', 'messenger', 'crm'],
  },
  {
    id: 'hospitality', name: 'DigiDARA for Restaurants & Hospitality', icon: UtensilsCrossed, color: '#ff8a00',
    text: 'Take reservations and orders, share menus and offers, and answer guest questions on WhatsApp and the phone — even at peak hours.',
    products: ['whatsapp', 'voice', 'chatbot'],
  },
  {
    id: 'finance', name: 'DigiDARA for Finance & Insurance', icon: Landmark, color: '#7c5cff',
    text: 'Pre-qualify leads, answer policy and product questions and send timely renewal and follow-up reminders — consistently and on time.',
    products: ['chatbot', 'voice', 'crm'],
  },
]

// ✏️ Edit brand details here
export const BRAND = {
  name: 'DigiDARA',
  suffix: 'Business',
  tagline: 'One AI suite for every customer conversation',
  email: 'support@digidaratechnologies.com',
}

export const PRODUCTS = [
  {
    id: 'chatbot',
    url: 'https://automation.digidaraaibusiness.com/website-ai-chatbot',
    cta: 'Build a chatbot',
    icon: Bot,
    name: 'Website AI Chatbot',
    short: 'No-code AI chatbots trained on your website, docs and FAQs.',
    color: '#7c5cff',
    features: ['Drag & drop flow builder', 'Train on URLs, PDFs & FAQs', 'Lead capture forms', 'Multi-language replies'],
    demo: [
      { from: 'user', text: 'Do you ship to Bangalore?' },
      { from: 'bot', text: 'Yes! 🚚 Delivery to Bangalore takes 2–3 days and is free above ₹999.' },
      { from: 'user', text: 'Great, can I get a discount?' },
      { from: 'bot', text: 'Use code WELCOME10 for 10% off. Want me to add it to your cart?' },
    ],
  },
  {
    id: 'whatsapp',
    url: 'https://automation.digidaraaibusiness.com/whatsapp-ai-automation',
    cta: 'Automate WhatsApp',
    icon: MessageCircle,
    name: 'WhatsApp AI Automation',
    short: 'Official WhatsApp Business API with AI replies, broadcasts and catalogs.',
    color: '#25d366',
    features: ['Official Cloud API', 'Bulk broadcasts & templates', 'In-chat catalog & payments', 'AI auto-replies 24/7'],
    demo: [
      { from: 'user', text: 'Hi, is the blue sneaker available in size 9?' },
      { from: 'bot', text: 'Hi Priya 👋 Yes, size 9 is in stock! Here is the product card 👟' },
      { from: 'user', text: 'Order it please' },
      { from: 'bot', text: 'Done ✅ Payment link sent. Your order #4821 will ship today.' },
    ],
  },
  {
    id: 'instagram',
    url: 'https://automation.digidaraaibusiness.com/instagram-ai-automation',
    cta: 'Automate Instagram',
    icon: Instagram,
    name: 'Instagram AI Automation',
    short: 'Auto-reply to DMs, comments and story mentions — turn followers into buyers.',
    color: '#e1306c',
    features: ['Comment-to-DM triggers', 'Story mention replies', 'Keyword automations', 'Influencer campaign flows'],
    demo: [
      { from: 'user', text: 'Commented "PRICE" on your reel' },
      { from: 'bot', text: 'Hey! 💜 Thanks for the love. The kit is ₹1,499 — here is your exclusive link.' },
      { from: 'user', text: 'Does it come in black?' },
      { from: 'bot', text: 'It sure does 🖤 Want me to reserve one for you?' },
    ],
  },
  {
    id: 'messenger',
    url: 'https://automation.digidaraaibusiness.com/facebook-messenger-ai-automation',
    cta: 'Automate Messenger',
    icon: Facebook,
    name: 'Messenger AI Automation',
    short: 'Smart Messenger bots for ads, pages and lead generation.',
    color: '#0084ff',
    features: ['Click-to-Messenger ads', 'Lead qualification flows', 'Page inbox automation', 'Sequences & re-engagement'],
    demo: [
      { from: 'user', text: 'I saw your ad about the free consultation' },
      { from: 'bot', text: 'Awesome! What is your business type? 🏢' },
      { from: 'user', text: 'Real estate agency' },
      { from: 'bot', text: 'Perfect. I have booked you for Thursday 4 PM. Calendar invite sent 📅' },
    ],
  },
  {
    id: 'voice',
    url: '/voiceai',
    cta: 'Hear a voice agent',
    icon: PhoneCall,
    name: 'AI Voice Agent Calling',
    short: 'Human-like AI agents that make and answer calls in multiple languages.',
    color: '#ff8a00',
    features: ['Inbound & outbound calls', 'Hindi, English & regional languages', 'Appointment booking', 'Call recording & summaries'],
    demo: [
      { from: 'bot', text: '📞 "Hello Rahul, this is Aria from Sunrise Clinic. Calling to confirm tomorrow’s appointment."' },
      { from: 'user', text: '"Can we move it to evening?"' },
      { from: 'bot', text: '"Sure! 6:30 PM is available. Shall I book it?"' },
      { from: 'user', text: '"Yes please." — ✅ Rescheduled & synced to CRM' },
    ],
  },
  {
    id: 'crm',
    url: 'https://crm.digidaraaibusiness.com/',
    cta: 'Explore the CRM',
    icon: Users,
    name: 'AI CRM',
    short: 'Every lead from every channel in one AI-powered pipeline.',
    color: '#00d4ff',
    features: ['Unified omnichannel inbox', 'AI lead scoring', 'Visual deal pipeline', 'Auto follow-ups & reports'],
    demo: [
      { from: 'bot', text: '🔥 New hot lead: Priya S. (WhatsApp) — Score 92/100' },
      { from: 'bot', text: '📈 Pipeline value up 18% this week' },
      { from: 'user', text: 'Assign Priya to Arjun and send follow-up' },
      { from: 'bot', text: '✅ Assigned. Follow-up scheduled for 10 AM tomorrow.' },
    ],
  },
]

// Products still in development — shown with a "Coming soon" badge and an early-access contact link
export const UPCOMING = [
  {
    id: 'people',
    soon: true,
    url: '/ai-people-management',
    cta: 'Learn more & get early access',
    icon: UserCog,
    name: 'AI People Management',
    short: 'AI-powered HR for growing teams — hiring, attendance, payroll and employee support in one place.',
    color: '#14b8a6',
    features: ['Smart hiring & onboarding', 'Attendance & leave tracking', 'Payroll support', 'AI HR assistant for employees'],
  },
  {
    id: 'finance',
    soon: true,
    url: '/ai-finance',
    cta: 'Learn more & get early access',
    icon: Wallet,
    name: 'AI Finance',
    short: 'Simple AI finance tools for MSMEs — invoicing, payment follow-ups and clear money insights.',
    color: '#eab308',
    features: ['Easy invoicing', 'Automatic payment reminders', 'Expense tracking', 'AI cash-flow insights'],
  },
]

export const STEPS = [
  { title: 'Connect your channels', text: 'Link your website, WhatsApp, Instagram, Facebook and phone numbers in a few clicks.' },
  { title: 'Train your AI', text: 'Upload docs, add your website URL or FAQs. Your AI learns your business in minutes.' },
  { title: 'Build automations', text: 'Use the visual builder or ready-made templates to design flows for sales and support.' },
  { title: 'Grow on autopilot', text: 'Every lead lands in the AI CRM, scored and followed up automatically.' },
]

export const STATS = [
  { value: 24, suffix: '/7', label: 'Always-on AI support' },
  { value: 6, suffix: '', label: 'Channels in one suite' },
  { value: 27, suffix: '+', label: 'Years of founder experience' },
  { value: 10, suffix: ' min', label: 'To launch your first bot' },
]

export const PLANS = [
  {
    name: 'Starter',
    monthly: 1999,
    desc: 'For solo founders & small shops.',
    features: ['1 Website Chatbot', 'WhatsApp automation', '1,000 AI conversations/mo', 'Basic CRM', 'Email support'],
  },
  {
    name: 'Growth',
    monthly: 4999,
    popular: true,
    desc: 'For growing teams selling on social.',
    features: ['5 Chatbots', 'WhatsApp + Instagram + Messenger', '10,000 AI conversations/mo', 'AI CRM with lead scoring', '500 voice minutes', 'Priority support'],
  },
  {
    name: 'Enterprise',
    monthly: null,
    desc: 'For brands that need scale & control.',
    features: ['Unlimited bots & channels', 'Custom voice agents', 'Dedicated account manager', 'SSO & advanced roles', 'Custom integrations & SLA'],
  },
]

export const INTEGRATIONS = [
  'Shopify', 'WooCommerce', 'Google Sheets', 'Zapier', 'HubSpot', 'Razorpay',
  'Stripe', 'Calendly', 'Slack', 'Zoho', 'Gmail', 'Webhooks',
]

export const FAQS = [
  { q: 'Do I need coding skills?', a: 'Not at all. Everything is built with a visual drag-and-drop builder and ready-made templates. Developers can still use our API and webhooks.' },
  { q: 'Is the WhatsApp integration official?', a: 'Yes. We use the official WhatsApp Business Cloud API, so your number stays safe and verified.' },
  { q: 'Which languages does the Voice Agent speak?', a: 'English, Hindi and regional Indian languages with natural, human-like voices.' },
  { q: 'Can I connect my existing CRM?', a: 'Yes. Use our built-in AI CRM or sync contacts and deals with HubSpot, Zoho, Google Sheets and more.' },
  { q: 'Is there a free trial?', a: 'Every plan comes with a 14-day free trial. No credit card required.' },
]
