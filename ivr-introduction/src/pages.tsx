import { useState } from "react";
import {
  ArrowRight, BarChart3, Brain, CheckCircle2, ChevronDown, Database, FileAudio, Handshake, Headphones, ListTree,
  Lock, Mail, MapPin, Megaphone, MessageSquareText, Mic, Phone, PhoneCall, Route, ShieldCheck, Sparkles, Trophy, Users,
  LayoutDashboard, Instagram, Linkedin, Twitter, Youtube,
} from "lucide-react";
import { CtaBand, Layout, PHONE_TEL, PHONE_TEXT, PageHero, SectionHead, href } from "./site";
import { FAQS, PRICING_POINTS } from "./content";

/* ── shared bits ──────────────────────────────────────────────────── */
export function Faq({ items = FAQS, first = 0 }: { items?: { q: string; a: string }[]; first?: number | null }) {
  const [open, setOpen] = useState<number | null>(first);
  return (
    <div className="vx-faq">
      {items.map((f, i) => (
        <div key={f.q} className={`vx-faq-item ${open === i ? "open" : ""}`}>
          <button onClick={() => setOpen(open === i ? null : i)} aria-expanded={open === i}><span>{f.q}</span><ChevronDown size={18} /></button>
          <div className="vx-faq-a"><p>{f.a}</p></div>
        </div>
      ))}
    </div>
  );
}

/* ── Features ─────────────────────────────────────────────────────── */
const FEATURE_BLOCKS = [
  { id: "calls", icon: <Phone size={22} />, tone: "blue", title: "One number, one owner, no missed calls", body: "Customers call one business number. Calls reach your staff on their own mobile phones, wherever they are, and each customer is looked after by one staff member.", bullets: ["One business number for your whole team", "Returning customers go straight to the person who looked after them last time", "Every missed call is listed so your team can call back quickly"] },
  { id: "review", icon: <Brain size={22} />, tone: "rose", title: "Every call recorded and reviewed by AI", body: "Listen to any call at any time. Settle disputes and train new staff using real conversations. After every call, BizDARA reviews it for you.", bullets: ["A short summary of the conversation", "Whether the customer is hot, warm or cold", "A score for how well your staff handled the call", "The next step and when to follow up"] },
  { id: "live-help", icon: <MessageSquareText size={22} />, tone: "amber", title: "Live help during calls", body: "While your staff member is talking, BizDARA suggests what to say next to close the sale.", bullets: ["Suggestions appear while the call is happening", "Helps newer staff sound like your best seller"] },
  { id: "menu", icon: <ListTree size={22} />, tone: "green", title: "Your welcome menu, in your languages", body: "“Press 1 for Sales, 2 for Support.” Build your own call menu in minutes, set your business hours and take voicemails after hours. Works with Tamil, Hindi, English and other Indian languages.", bullets: ["Build your own call menu in minutes", "Set your business hours", "Take voicemails after hours", "Tamil, Hindi, English and other Indian languages"] },
  { id: "call-lists", icon: <Megaphone size={22} />, tone: "teal", title: "Call lists in one click", body: "Upload your customer list and BizDARA calls them through your team, retrying anyone who doesn't pick up.", bullets: ["Upload a list of customers", "Retries anyone who doesn't pick up", "Calls only go out at allowed hours"] },
  { id: "dashboard", icon: <LayoutDashboard size={22} />, tone: "violet", title: "Live dashboard and team performance", body: "See calls happening right now, missed calls, and follow-ups due today. See who answers the most calls, who converts best, and who needs help.", bullets: ["Listen in on a call or quietly guide your staff member during it", "Personal tips for every staff member to improve", "Missed calls and follow-ups due today in one place"] },
];

export function FeaturesPage() {
  return (
    <Layout title="Features">
      <PageHero eyebrow="Features" title={<>Everything your team needs to <em>sell over the phone.</em></>} lead="Call routing, recording, AI review, call lists and a live dashboard, all from one simple dashboard." />
      <section className="vx-sec vx-tight">
        <div className="vx-wrap vx-feat-list">
          {FEATURE_BLOCKS.map((f, i) => (
            <article key={f.id} id={f.id} className={`vx-feat vx-reveal ${i % 2 ? "rev" : ""}`}>
              <div className="vx-feat-copy">
                <span className={`vx-ico vx-tone-${f.tone}`}>{f.icon}</span>
                <h2>{f.title}</h2>
                <p>{f.body}</p>
                <ul>{f.bullets.map((b) => <li key={b}><CheckCircle2 size={17} />{b}</li>)}</ul>
              </div>
              <div className={`vx-feat-art vx-art-${f.tone}`} aria-hidden="true">
                <div className="vx-skel"><i style={{ width: "62%" }} /><i style={{ width: "88%" }} /><i style={{ width: "74%" }} /><span className="vx-skel-pill">{f.title.split(",")[0]}</span></div>
              </div>
            </article>
          ))}
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── How it works ─────────────────────────────────────────────────── */
export function HowItWorksPage() {
  const steps = [
    { icon: <Phone size={22} />, title: "Customer calls your business number", body: "They hear your welcome message and choose what they need.", detail: "Your own menu, your business hours, voicemail after hours." },
    { icon: <Route size={22} />, title: "The right person picks up", body: "New customers go to whoever on your team is free. Returning customers go straight to the person who looked after them last time.", detail: "Staff answer on their own mobile phones, wherever they are." },
    { icon: <Brain size={22} />, title: "Every call is recorded and reviewed", body: "You get a short summary, how interested the customer is, and what to do next.", detail: "Hot, warm or cold, with the next step and when to follow up." },
    { icon: <LayoutDashboard size={22} />, title: "You see everything live", body: "Who is on a call, who is free, and how your team is doing today.", detail: "Listen in on a call or quietly guide your staff member during it." },
  ];
  return (
    <Layout title="How it works">
      <PageHero eyebrow="How it works" title={<>Simple from the <em>first call.</em></>} lead="No hardware and no setup headaches. We set up your number and your team starts taking calls.">
        <div className="vx-cta-row"><a className="vx-btn vx-btn-primary vx-btn-lg" href={href("contact")}>Book a Free Demo <ArrowRight size={18} /></a><a className="vx-btn vx-btn-outline vx-btn-lg" href={href("pricing")}>See pricing</a></div>
      </PageHero>
      <section className="vx-sec vx-tight">
        <div className="vx-wrap vx-timeline">
          {steps.map((s, i) => (
            <div key={s.title} className="vx-tl vx-reveal">
              <span className="vx-tl-n">{i + 1}</span>
              <div className="vx-card"><span className="vx-ico">{s.icon}</span><h3>{s.title}</h3><p>{s.body}</p><p className="vx-tl-d"><CheckCircle2 size={16} />{s.detail}</p></div>
            </div>
          ))}
        </div>
      </section>
      <section className="vx-sec vx-soft">
        <div className="vx-wrap">
          <SectionHead kicker="What changes" title={<>More calls answered, <em>more sales.</em></>} />
          <div className="vx-grid3">
            {[
              { t: "More calls answered", d: "Calls go to whoever is free.", i: <Headphones size={22} /> },
              { t: "More sales", d: "AI tells your team who is ready to buy and what to say.", i: <Sparkles size={22} /> },
              { t: "Full control", d: "You see everything, even when you're away from the office.", i: <BarChart3 size={22} /> },
            ].map((x, k) => <article key={x.t} className="vx-card vx-reveal" style={{ transitionDelay: `${k * 80}ms` }}><span className="vx-ico">{x.i}</span><h3>{x.t}</h3><p>{x.d}</p></article>)}
          </div>
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── Pricing ──────────────────────────────────────────────────────── */
export function PricingPage() {
  return (
    <Layout title="Pricing">
      <PageHero eyebrow="Pricing" title={<>Simple, <em>pay-as-you-go</em> pricing.</>} lead="No long contracts. Top up your wallet online and pay only for the minutes you use." />
      <section className="vx-sec vx-tight">
        <div className="vx-wrap">
          <div className="vx-plans single">
            <article className="vx-plan popular vx-reveal">
              <span className="vx-plan-badge"><Sparkles size={13} /> Pay as you go</span>
              <h3>Pay only for the minutes you use</h3>
              <p className="vx-plan-desc">One simple wallet for your whole team.</p>
              <div className="vx-price"><b>Talk to us</b></div>
              <a className="vx-btn vx-btn-primary vx-btn-lg" href={href("contact")}>Talk to Us for Pricing <ArrowRight size={17} /></a>
              <ul>{PRICING_POINTS.map((f) => <li key={f}><CheckCircle2 size={16} />{f}</li>)}</ul>
            </article>
          </div>
        </div>
      </section>
      <section className="vx-sec vx-soft">
        <div className="vx-wrap">
          <SectionHead kicker="Included" title={<>Everything you need, <em>in one price.</em></>} />
          <div className="vx-grid3">
            {[
              { i: <Mic size={22} />, t: "Call recording", d: "Every call is recorded. Listen to any past call or a live call." },
              { i: <Brain size={22} />, t: "AI call review", d: "Summary, hot, warm or cold, a staff score and the next step after every call." },
              { i: <LayoutDashboard size={22} />, t: "Live dashboard", d: "Calls happening now, missed calls, follow-ups due and team performance." },
            ].map((x, k) => <article key={x.t} className="vx-card vx-reveal" style={{ transitionDelay: `${k * 80}ms` }}><span className="vx-ico">{x.i}</span><h3>{x.t}</h3><p>{x.d}</p></article>)}
          </div>
        </div>
      </section>
      <section className="vx-sec" id="faq">
        <div className="vx-wrap vx-faq-wrap">
          <SectionHead kicker="Questions" title={<>Before you <em>start.</em></>} />
          <Faq items={[FAQS[0], FAQS[5], FAQS[3]]} />
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── Security ─────────────────────────────────────────────────────── */
export function SecurityPage() {
  const items = [
    { i: <Lock size={22} />, t: "Private to your business", d: "Your data is kept private and is only visible to your business." },
    { i: <Users size={22} />, t: "Only what each person needs", d: "Each staff member sees only what they need." },
    { i: <ShieldCheck size={22} />, t: "Built for Indian calling rules", d: "Built to follow Indian calling rules." },
    { i: <FileAudio size={22} />, t: "Reviewable by design", d: "Every call is recorded, so you can listen back at any time." },
    { i: <Database size={22} />, t: "Calls at allowed hours", d: "Call lists only go out at allowed hours." },
    { i: <Handshake size={22} />, t: "One owner per customer", d: "Each customer is handled by one staff member, so access follows the relationship." },
  ];
  return (
    <Layout title="Security & data">
      <PageHero eyebrow="Security & data" title={<>Your calls are <em>safe with us.</em></>} lead="You stay in charge of who sees what and who can listen to calls.">
        <div className="vx-cta-row"><a className="vx-btn vx-btn-outline vx-btn-lg" href={href("privacy")}>Read the Privacy Policy</a><a className="vx-btn vx-btn-outline vx-btn-lg" href={href("terms")}>Terms of Service</a></div>
      </PageHero>
      <section className="vx-sec vx-tight">
        <div className="vx-wrap vx-grid3">
          {items.map((x, k) => <article key={x.t} className="vx-card vx-reveal" style={{ transitionDelay: `${(k % 3) * 80}ms` }}><span className="vx-ico">{x.i}</span><h3>{x.t}</h3><p>{x.d}</p></article>)}
        </div>
        <div className="vx-wrap"><p className="vx-note">No online service can promise absolute security. Please see our Privacy Policy for how data is handled, retained and deleted.</p></div>
      </section>
      <CtaBand title="Questions about your data?" text="Talk to us and we will walk you through how BizDARA IVR handles your calls and recordings." />
    </Layout>
  );
}

/* ── Help centre ──────────────────────────────────────────────────── */
export function HelpPage() {
  const topics = [
    { i: <Phone size={22} />, t: "Getting started", d: "How we set up your number and get your team taking calls.", to: href("how-it-works") },
    { i: <ListTree size={22} />, t: "Call menu and hours", d: "Build your welcome menu, set business hours and voicemail.", to: href("features#menu") },
    { i: <Megaphone size={22} />, t: "Call lists", d: "Upload customers and let BizDARA call them through your team.", to: href("features#call-lists") },
    { i: <Trophy size={22} />, t: "Dashboard and team", d: "Live calls, missed calls and team performance.", to: href("features#dashboard") },
    { i: <Lock size={22} />, t: "Privacy and security", d: "How your data is handled and protected.", to: href("security") },
    { i: <Mail size={22} />, t: "Talk to a person", d: "Questions we have not answered here.", to: href("contact") },
  ];
  return (
    <Layout title="Help centre">
      <PageHero eyebrow="Help centre" title={<>How can we <em>help?</em></>} lead="Guides, answers and a way to reach the team." />
      <section className="vx-sec vx-tight"><div className="vx-wrap vx-grid3">
        {topics.map((x, k) => <a key={x.t} href={x.to} className="vx-card vx-uc vx-reveal" style={{ transitionDelay: `${(k % 3) * 80}ms` }}><span className="vx-ico">{x.i}</span><h3>{x.t}</h3><p>{x.d}</p><span className="vx-more">Open <ArrowRight size={16} /></span></a>)}
      </div></section>
      <section className="vx-sec vx-soft" id="faq"><div className="vx-wrap vx-faq-wrap"><SectionHead kicker="FAQ" title={<>Frequently asked <em>questions.</em></>} /><Faq /></div></section>
      <CtaBand title="Still have a question?" text="Send us a note and a real person will reply." />
    </Layout>
  );
}

/* ── Contact / demo ───────────────────────────────────────────────── */
const SOCIALS = [
  { Icon: Linkedin, label: "LinkedIn", href: "https://www.linkedin.com/in/senthilrajamarthandan/" },
  { Icon: Twitter, label: "X (Twitter)", href: "https://x.com/SenthilRaj16078" },
  { Icon: Instagram, label: "Instagram", href: "https://www.instagram.com/digidara.ai/" },
  { Icon: Youtube, label: "YouTube", href: "https://www.youtube.com/@SenthilRajamarthandan" },
];

export function ContactPage() {
  return (
    <Layout title="Contact us">
      <PageHero eyebrow="Contact us" title={<>Book a free demo, <em>or just say hello.</em></>} lead="Questions about BizDARA IVR, pricing or setting up your number: write or call and a real person will get back to you." />
      <section className="vx-sec vx-tight">
        <div className="vx-wrap vx-contact-simple">
          <a href="mailto:support@digidaratechnologies.com" className="vx-card vx-ct vx-ct-wide vx-reveal">
            <span className="vx-ico"><Mail size={22} /></span>
            <div><small>Email us</small><b>support@digidaratechnologies.com</b></div>
          </a>
          <a href={PHONE_TEL} className="vx-card vx-ct vx-reveal">
            <span className="vx-ico"><PhoneCall size={22} /></span>
            <div><small>Call us</small><b>{PHONE_TEXT}</b></div>
          </a>
          <div className="vx-card vx-ct vx-reveal">
            <span className="vx-ico"><MapPin size={22} /></span>
            <div><small>Based in</small><b>Trichy, Tamil Nadu, India</b></div>
          </div>
          <div className="vx-card vx-ct vx-ct-col vx-reveal">
            <small>Follow our journey</small>
            <div className="vx-socials">
              {SOCIALS.map(({ Icon, label, href: to }) => (
                <a key={label} href={to} aria-label={label} target="_blank" rel="noopener noreferrer"><Icon size={18} /></a>
              ))}
            </div>
          </div>
        </div>
      </section>
    </Layout>
  );
}

export function NotFound() {
  return (
    <Layout title="Page not found">
      <PageHero eyebrow="404" title={<>We couldn’t find <em>that page.</em></>} lead="The link may be old or mistyped.">
        <div className="vx-cta-row"><a className="vx-btn vx-btn-primary vx-btn-lg" href={href("")}>Back to BizDARA IVR</a></div>
      </PageHero>
    </Layout>
  );
}
