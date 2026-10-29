import { useState, type FormEvent } from "react";
import {
  ArrowRight, BarChart3, Check, CheckCircle2, ChevronDown, Clock, Database, FileAudio, Globe, Headphones, Languages, Lock,
  Mail, MessageSquare, Minus, Phone, ShieldCheck, Sparkles, Target, TrendingUp, Upload, Users,
} from "lucide-react";
import { CtaBand, INDUSTRIES, Layout, PageHero, SectionHead, go, href } from "./site";
import { COMPARE, FAQS, PLANS } from "./content";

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

export function PricingCards({ compact = false }: { compact?: boolean }) {
  return (
    <div className={`vx-plans ${compact ? "compact" : ""}`}>
      {PLANS.map((p, i) => (
        <article key={p.name} className={`vx-plan vx-reveal ${p.popular ? "popular" : ""}`} style={{ transitionDelay: `${i * 80}ms` }}>
          {p.popular && <span className="vx-plan-badge"><Sparkles size={13} /> Most popular</span>}
          <h3>{p.name}</h3>
          <p className="vx-plan-desc">{p.desc}</p>
          <div className="vx-price"><b>{p.price}</b><span>{p.unit}</span></div>
          {p.name === "Enterprise"
            ? <a className="vx-btn vx-btn-outline vx-btn-lg" href={href("contact")}>{p.cta}</a>
            : <button className={`vx-btn ${p.popular ? "vx-btn-primary" : "vx-btn-outline"} vx-btn-lg`} onClick={() => go("/login")}>{p.cta} <ArrowRight size={17} /></button>}
          <ul>{p.features.slice(0, compact ? 4 : 99).map((f) => <li key={f}><Check size={16} />{f}</li>)}</ul>
        </article>
      ))}
    </div>
  );
}

/* ── Pricing ──────────────────────────────────────────────────────── */
export function PricingPage() {
  const cell = (v: boolean | string) => (v === true ? <Check size={18} className="yes" /> : v === false ? <Minus size={18} className="no" /> : <span>{v}</span>);
  return (
    <Layout title="Pricing">
      <PageHero eyebrow="Pricing" title={<>Simple pricing that grows <em>with your calls.</em></>} lead="Start free with your own leads. Move to a monthly plan when you are ready — no hidden set-up fees, and you can add minutes whenever you need them." />
      <section className="vx-sec vx-tight"><div className="vx-wrap"><PricingCards /><p className="vx-note">Prices are in Indian rupees. The final amount is always shown at checkout, and the minutes included in your plan are visible in your Voice AI console.</p></div></section>

      <section className="vx-sec vx-soft">
        <div className="vx-wrap">
          <SectionHead kicker="Add-ons" title={<>Pay only for <em>what you add.</em></>} sub="Need more minutes or your own number? Add them without changing plan." />
          <div className="vx-grid3">
            {[
              { icon: <Clock size={22} />, tone: "blue", title: "Extra minute packs", body: "One-time packs that are added to this month’s minutes. Bigger packs cost less per minute.", tag: "One-time" },
              { icon: <Phone size={22} />, tone: "violet", title: "Dedicated calling number", body: "Call from your own number so customers recognise you. Renews monthly and can be cancelled.", tag: "₹299 / month" },
              { icon: <Users size={22} />, tone: "green", title: "More team users", body: "Add counsellors, callers or managers to the same workspace with role-based permissions.", tag: "On request" },
            ].map((a, i) => (
              <article key={a.title} className="vx-card vx-reveal" style={{ transitionDelay: `${i * 80}ms` }}>
                <span className={`vx-ico vx-tone-${a.tone}`}>{a.icon}</span>
                <h3>{a.title}</h3><p>{a.body}</p>
                <span className="vx-tag">{a.tag}</span>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="vx-sec">
        <div className="vx-wrap">
          <SectionHead kicker="Compare plans" title={<>Everything, <em>side by side.</em></>} />
          <div className="vx-table-wrap vx-reveal">
            <table className="vx-table">
              <thead><tr><th>Feature</th><th>Free trial</th><th className="hl">Pro</th><th>Enterprise</th></tr></thead>
              <tbody>{COMPARE.map(([f, a, b, c]) => <tr key={f}><td>{f}</td><td>{cell(a)}</td><td className="hl">{cell(b)}</td><td>{cell(c)}</td></tr>)}</tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="vx-sec vx-soft" id="faq">
        <div className="vx-wrap vx-faq-wrap">
          <SectionHead kicker="Pricing FAQ" title={<>Questions about <em>billing.</em></>} />
          <Faq items={[FAQS[7], FAQS[4], FAQS[2], FAQS[5]]} />
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── Features ─────────────────────────────────────────────────────── */
const FEATURE_BLOCKS = [
  { id: "campaigns", icon: <Upload size={22} />, tone: "blue", title: "Bulk calling campaigns", body: "Paste numbers or upload a lead sheet, write the goal in your own words and launch. Voice AI works through the list one call at a time and tracks progress as it goes.", bullets: ["Upload a sheet of leads in minutes", "Set the goal and the opening line", "Pause, resume and review any campaign"] },
  { id: "recordings", icon: <FileAudio size={22} />, tone: "violet", title: "Recordings, transcripts and summaries", body: "Every call is saved so nothing is lost between the AI and your team. Listen back, read the transcript or skim the short summary.", bullets: ["Full call recording", "Word-for-word transcript", "One-paragraph summary ready for follow-up"] },
  { id: "scoring", icon: <TrendingUp size={22} />, tone: "amber", title: "Interest scoring", body: "After each call the AI rates how interested the person was from 0 to 100, tags their intent and notes any callback request — so you know who to call first.", bullets: ["0–100 interest score", "Intent tags: interested, callback, not interested", "Sort your list by who is warmest"] },
  { id: "dnc", icon: <ShieldCheck size={22} />, tone: "green", title: "Do-not-call protection", body: "Every number is checked against your do-not-call list before dialling. If someone asks not to be called again, that request is recorded.", bullets: ["Automatic check before every call", "No manual list-cleaning", "Opt-outs recorded from the call"] },
  { id: "knowledge", icon: <MessageSquare size={22} />, tone: "rose", title: "Scripts and knowledge", body: "Upload product details, FAQs or pricing. The AI answers from your approved information instead of guessing, and the assistant introduces itself as an AI.", bullets: ["Upload documents and FAQs", "Answers grounded in your details", "Clear AI introduction on every call"] },
  { id: "dashboard", icon: <BarChart3 size={22} />, tone: "violet", title: "Live campaign dashboard", body: "See who was called, what happened and what it cost — updated while calls are still running.", bullets: ["Outcome per call and per campaign", "Estimated cost visible", "Spot problems early"] },
  { id: "handoff", icon: <Target size={22} />, tone: "teal", title: "Lead hand-off", body: "Voice AI qualifies; your people close. Interested leads and callback requests are surfaced so your team spends its day on real conversations.", bullets: ["Warm leads surfaced first", "Callback requests flagged", "Summary ready before you dial"] },
  { id: "languages", icon: <Globe size={22} />, tone: "teal", title: "English and Tamil, naturally", body: "Both languages sound warm and local. The person you call can choose English or Tamil at the start of the call.", bullets: ["Language choice at the start of the call", "Natural Tamil, not translated", "Same scoring and summaries in both"] },
];

export function FeaturesPage() {
  return (
    <Layout title="Features">
      <PageHero eyebrow="Features" title={<>Everything a great caller does — <em>without the burnout.</em></>} lead="Calling, qualifying, scoring and reporting in one place, built for teams that talk to a lot of people." />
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
                <div className="vx-skel"><i style={{ width: "62%" }} /><i style={{ width: "88%" }} /><i style={{ width: "74%" }} /><span className="vx-skel-pill">{f.title}</span></div>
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
    { icon: <Upload size={22} />, title: "Bring your leads", body: "Paste phone numbers or upload a sheet. Names and notes are optional.", detail: "A lead list is all you need to start." },
    { icon: <Target size={22} />, title: "Tell it your goal", body: "Describe the call in your own words — book a demo, follow up on an enquiry, collect feedback.", detail: "Add product details, FAQs or pricing so answers stay accurate." },
    { icon: <Phone size={22} />, title: "It makes the calls", body: "Your AI agent dials each number, introduces itself and holds a natural two-way conversation in English or Tamil.", detail: "Do-not-call numbers are skipped before dialling." },
    { icon: <TrendingUp size={22} />, title: "You talk to the warm ones", body: "Each call is scored, summarised and recorded, so your team only speaks to people who are interested.", detail: "Callback requests are flagged for you." },
  ];
  return (
    <Layout title="How it works">
      <PageHero eyebrow="How it works" title={<>From a list of numbers to <em>real conversations</em> — tonight.</>} lead="Four simple steps. No technical set-up, no new habits for your team.">
        <div className="vx-cta-row"><button className="vx-btn vx-btn-primary vx-btn-lg" onClick={() => go("/login")}>Start for free <ArrowRight size={18} /></button><a className="vx-btn vx-btn-outline vx-btn-lg" href={href("pricing")}>See pricing</a></div>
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
          <SectionHead kicker="A day with Voice AI" title={<>You sleep. Your leads get a <em>warm, human call.</em></>} sub="Open your dashboard with your first coffee: every conversation is already summarised and scored." />
          <div className="vx-grid3">
            {[
              { t: "Evening", d: "Upload the day’s enquiries and launch a campaign.", i: <Upload size={22} /> },
              { t: "Overnight", d: "Calls are made, recorded and scored in English and Tamil.", i: <Headphones size={22} /> },
              { t: "Morning", d: "Your team starts with the interested leads and callback requests.", i: <Sparkles size={22} /> },
            ].map((x, k) => <article key={x.t} className="vx-card vx-reveal" style={{ transitionDelay: `${k * 80}ms` }}><span className="vx-ico">{x.i}</span><h3>{x.t}</h3><p>{x.d}</p></article>)}
          </div>
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── Languages ────────────────────────────────────────────────────── */
export function LanguagesPage() {
  const [lang, setLang] = useState<"en" | "ta">("en");
  const convo = {
    en: [{ s: "ai", t: "Hi, this is Anita from BizDARA. Is this a good time to talk?" }, { s: "user", t: "Yes, go ahead." }, { s: "ai", t: "Thanks! You asked about our service yesterday — I’ll keep this brief." }],
    ta: [{ s: "ai", t: "வணக்கம்! நான் BizDARA-விலிருந்து பேசுகிறேன். இப்போது பேச முடியுமா?" }, { s: "user", t: "சொல்லுங்கள்." }, { s: "ai", t: "நன்றி! நீங்கள் நேற்று கேட்ட சேவை பற்றி சுருக்கமாகச் சொல்கிறேன்." }],
  } as const;
  return (
    <Layout title="Languages">
      <PageHero eyebrow="English & Tamil" title={<>Speak to every customer in the language they <em>feel at home in.</em></>} lead="People trust voices that sound like theirs. Voice AI holds natural conversations in English and Tamil." />
      <section className="vx-sec vx-tight">
        <div className="vx-wrap vx-lang">
          <div className="vx-lang-copy vx-reveal">
            <h2>Hear how a call opens.</h2>
            <p>Switch between English and Tamil. The person you call can pick their language at the very start, and the rest of the conversation follows.</p>
            <div className="vx-tabs" role="tablist">
              <button role="tab" aria-selected={lang === "en"} className={lang === "en" ? "on" : ""} onClick={() => setLang("en")}>English</button>
              <button role="tab" aria-selected={lang === "ta"} className={lang === "ta" ? "on" : ""} onClick={() => setLang("ta")}>தமிழ்</button>
            </div>
          </div>
          <div className="vx-lang-card vx-reveal">
            <div className="vx-call-top"><span className="vx-live"><i /> Sample call</span><span>{lang === "en" ? "English" : "தமிழ்"}</span></div>
            <div className="vx-chat" key={lang}>{convo[lang].map((m, i) => <div key={i} className={`vx-bub ${m.s}`} style={{ animationDelay: `${i * 0.15}s` }}>{m.t}</div>)}</div>
          </div>
        </div>
      </section>
      <section className="vx-sec vx-soft">
        <div className="vx-wrap">
          <SectionHead kicker="Why it matters" title={<>A warm “வணக்கம்” builds trust <em>in seconds.</em></>} />
          <div className="vx-grid3">
            {[
              { i: <Languages size={22} />, t: "Language choice up front", d: "Callers choose English or Tamil at the start of the call." },
              { i: <Globe size={22} />, t: "Local, not translated", d: "Tamil is tuned to sound warm and natural rather than robotic." },
              { i: <TrendingUp size={22} />, t: "Same insight in both", d: "Scores, summaries and transcripts work the same in either language." },
            ].map((x, k) => <article key={x.t} className="vx-card vx-reveal" style={{ transitionDelay: `${k * 80}ms` }}><span className="vx-ico">{x.i}</span><h3>{x.t}</h3><p>{x.d}</p></article>)}
          </div>
          <p className="vx-note">Voice AI currently supports English and Tamil.</p>
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── Security ─────────────────────────────────────────────────────── */
export function SecurityPage() {
  const items = [
    { i: <Lock size={22} />, t: "Secure access", d: "Password hashing, HTTPS and authenticated sessions protect every workspace." },
    { i: <Users size={22} />, t: "Role-based permissions", d: "Administrators decide who can see recordings, campaigns and settings." },
    { i: <Database size={22} />, t: "Workspace separation", d: "Each organisation’s leads, calls and knowledge stay in its own workspace." },
    { i: <ShieldCheck size={22} />, t: "Do-not-call controls", d: "Numbers are checked before dialling and opt-out requests are recorded." },
    { i: <FileAudio size={22} />, t: "Reviewable by design", d: "Recordings, transcripts, summaries and activity records let your team audit what happened." },
    { i: <Sparkles size={22} />, t: "Clear AI disclosure", d: "The assistant identifies itself as an AI voice assistant in its greeting." },
  ];
  return (
    <Layout title="Security & data">
      <PageHero eyebrow="Security & data" title={<>Built for controlled, <em>reviewable</em> customer outreach.</>} lead="You stay in charge of who is called, what is said and who can see it.">
        <div className="vx-cta-row"><a className="vx-btn vx-btn-outline vx-btn-lg" href={href("privacy")}>Read the Privacy Policy</a><a className="vx-btn vx-btn-outline vx-btn-lg" href={href("terms")}>Terms of Service</a></div>
      </PageHero>
      <section className="vx-sec vx-tight">
        <div className="vx-wrap vx-grid3">
          {items.map((x, k) => <article key={x.t} className="vx-card vx-reveal" style={{ transitionDelay: `${(k % 3) * 80}ms` }}><span className="vx-ico">{x.i}</span><h3>{x.t}</h3><p>{x.d}</p></article>)}
        </div>
        <div className="vx-wrap"><p className="vx-note">No online service can promise absolute security. Please see our Privacy Policy for how data is handled, retained and deleted.</p></div>
      </section>
      <CtaBand title="Questions about your data?" text="Talk to us and we will walk you through how Voice AI handles your leads, recordings and workspace." />
    </Layout>
  );
}

/* ── Use cases ────────────────────────────────────────────────────── */
export function UseCasesPage() {
  return (
    <Layout title="Use cases">
      <PageHero eyebrow="Use cases" title={<>Built for <em>every business</em> that talks to customers.</>} lead="Pick your industry to see how Voice AI fits into the way you already work." />
      <section className="vx-sec vx-tight">
        <div className="vx-wrap vx-grid3">
          {INDUSTRIES.map((c, i) => (
            <a key={c.id} href={href(`use-cases/${c.id}`)} className="vx-card vx-uc vx-reveal" style={{ transitionDelay: `${(i % 3) * 80}ms`, "--t": c.tint } as React.CSSProperties}>
              <span className="vx-ico vx-ico-t">{c.icon}</span>
              <h3>{c.name}</h3><p>{c.short}. {c.intro.split(". ")[0]}.</p>
              <span className="vx-more">Learn more <ArrowRight size={16} /></span>
            </a>
          ))}
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

export function UseCasePage({ id }: { id: string }) {
  const c = INDUSTRIES.find((x) => x.id === id);
  if (!c) return <NotFound />;
  return (
    <Layout title={c.name}>
      <PageHero eyebrow={c.name} crumb={[["Use cases", href("use-cases")]]} title={c.headline} lead={c.intro}>
        <div className="vx-cta-row"><button className="vx-btn vx-btn-primary vx-btn-lg" onClick={() => go("/login")}>Start for free <ArrowRight size={18} /></button><a className="vx-btn vx-btn-outline vx-btn-lg" href={href("contact")}>Book a demo</a></div>
      </PageHero>
      <section className="vx-sec vx-tight">
        <div className="vx-wrap">
          <SectionHead kicker="How teams use it" title={<>A typical flow for <em>{c.name.toLowerCase()}.</em></>} />
          <ol className="vx-steps">
            {c.flow.map((s, i) => <li key={s} className="vx-step vx-reveal" style={{ transitionDelay: `${i * 80}ms` }}><span className="vx-num">{i + 1}</span><h3>{s}</h3></li>)}
          </ol>
        </div>
      </section>
      <section className="vx-sec vx-soft">
        <div className="vx-wrap vx-lang">
          <div className="vx-lang-copy vx-reveal"><span className="vx-kicker">What you get</span><h2>Less dialling. <em>More conversations that matter.</em></h2></div>
          <ul className="vx-bullets vx-reveal">{c.points.map((p) => <li key={p}><CheckCircle2 size={20} />{p}</li>)}</ul>
        </div>
      </section>
      <section className="vx-sec">
        <div className="vx-wrap">
          <SectionHead kicker="Other industries" title="Explore more use cases" />
          <div className="vx-chips">{INDUSTRIES.filter((x) => x.id !== id).map((x) => <a key={x.id} href={href(`use-cases/${x.id}`)}>{x.icon}{x.name}</a>)}</div>
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── Help centre ──────────────────────────────────────────────────── */
export function HelpPage() {
  const topics = [
    { i: <Upload size={22} />, t: "Getting started", d: "Create a workspace, upload leads and launch your first campaign.", to: href("how-it-works") },
    { i: <BarChart3 size={22} />, t: "Campaigns and results", d: "Understand scores, summaries and outcomes.", to: href("features#dashboard") },
    { i: <ShieldCheck size={22} />, t: "Do-not-call and consent", d: "How opt-outs and suppression work.", to: href("features#dnc") },
    { i: <Globe size={22} />, t: "English and Tamil", d: "How language choice works on a call.", to: href("languages") },
    { i: <Lock size={22} />, t: "Privacy and security", d: "How your data is handled and protected.", to: href("privacy") },
    { i: <Mail size={22} />, t: "Talk to a person", d: "Questions we have not answered here.", to: href("contact") },
  ];
  return (
    <Layout title="Help centre">
      <PageHero eyebrow="Help centre" title={<>How can we <em>help?</em></>} lead="Guides, answers and a way to reach the team." />
      <section className="vx-sec vx-tight"><div className="vx-wrap vx-grid3">
        {topics.map((x, k) => <a key={x.t} href={x.to} className="vx-card vx-uc vx-reveal" style={{ transitionDelay: `${(k % 3) * 80}ms` }}><span className="vx-ico">{x.i}</span><h3>{x.t}</h3><p>{x.d}</p><span className="vx-more">Open <ArrowRight size={16} /></span></a>)}
      </div></section>
      <section className="vx-sec vx-soft" id="faq"><div className="vx-wrap vx-faq-wrap"><SectionHead kicker="FAQ" title={<>Questions people ask <em>before they start.</em></>} /><Faq /></div></section>
      <CtaBand title="Still have a question?" text="Send us a note and a real person will reply." />
    </Layout>
  );
}

/* ── Contact / demo ───────────────────────────────────────────────── */
export function ContactPage() {
  const [sent, setSent] = useState(false);
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(e.currentTarget).entries()) as Record<string, string>;
    const body = `Name: ${d.name}\nWork email: ${d.email}\nPhone: ${d.phone || "-"}\nOrganisation: ${d.org}\nCalls per month: ${d.volume || "-"}\n\n${d.message || ""}`;
    window.location.href = `mailto:support@digidaratechnologies.com?subject=${encodeURIComponent("Voice AI demo request")}&body=${encodeURIComponent(body)}`;
    setSent(true);
  };
  return (
    <Layout title="Contact us">
      <PageHero eyebrow="Contact us" title={<>See Voice AI on <em>your own leads.</em></>} lead="Tell us a little about your team and we will show you how the first stage of your calling could run on its own." />
      <section className="vx-sec vx-tight">
        <div className="vx-wrap vx-contact">
          <form className="vx-form vx-reveal" onSubmit={submit}>
            <div className="vx-row">
              <label>Full name *<input name="name" required autoComplete="name" /></label>
              <label>Work email *<input name="email" type="email" required autoComplete="email" /></label>
            </div>
            <div className="vx-row">
              <label>Phone<input name="phone" type="tel" autoComplete="tel" /></label>
              <label>Organisation *<input name="org" required autoComplete="organization" /></label>
            </div>
            <label>Calls or leads per month
              <select name="volume" defaultValue=""><option value="">Select</option><option>Under 500</option><option>500 – 2,000</option><option>2,000 – 10,000</option><option>10,000+</option></select>
            </label>
            <label>How would you use Voice AI?<textarea name="message" rows={4} /></label>
            <p className="vx-form-note">By sending this you agree that we may contact you about Voice AI. See our <a href={href("privacy")}>Privacy Policy</a>.</p>
            <button className="vx-btn vx-btn-primary vx-btn-lg" type="submit">Request a demo <ArrowRight size={18} /></button>
            {sent && <p className="vx-sent" role="status"><CheckCircle2 size={18} /> Thanks! Your email app should open with your request ready to send.</p>}
          </form>
          <aside className="vx-contact-side vx-reveal">
            <div className="vx-card"><span className="vx-ico"><Mail size={22} /></span><h3>Email</h3><p><a href="mailto:support@digidaratechnologies.com">support@digidaratechnologies.com</a></p></div>
            <div className="vx-card"><span className="vx-ico"><Phone size={22} /></span><h3>Phone</h3><p><a href="tel:+919500406945">+91 95004 06945</a></p></div>
            <div className="vx-card"><span className="vx-ico"><Clock size={22} /></span><h3>Reply time</h3><p>We usually reply within one working day.</p></div>
          </aside>
        </div>
      </section>
    </Layout>
  );
}

export function NotFound() {
  return (
    <Layout title="Page not found">
      <PageHero eyebrow="404" title={<>We couldn’t find <em>that page.</em></>} lead="The link may be old or mistyped.">
        <div className="vx-cta-row"><a className="vx-btn vx-btn-primary vx-btn-lg" href={href("")}>Back to Voice AI</a></div>
      </PageHero>
    </Layout>
  );
}
