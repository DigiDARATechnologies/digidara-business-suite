import { useState } from "react";
import {
  IconArrowRight, IconBook2, IconBrandWhatsapp, IconCalendarCheck, IconChartBar, IconCheck, IconChevronDown, IconClock, IconDatabase,
  IconLock, IconMail, IconMessageCircle, IconMinus, IconPhone, IconPlug, IconRobot, IconShieldCheck, IconSparkles, IconTrendingUp,
  IconUserPlus, IconUsers, IconSettings, IconBolt, IconCircleCheck, IconBrandGoogle, IconWebhook, IconMicrophone,
} from "@tabler/icons-react";
import { CtaBand, INDUSTRIES, Layout, PageHero, SectionHead, appLink, href } from "./site.jsx";
import { COMPARE, FAQS, MAIL, PLANS, POLICY_DATE, PRIVACY, TERMS } from "./content.js";

/* ── shared bits ──────────────────────────────────────────────────── */
export function Faq({ items = FAQS, first = 0 }) {
  const [open, setOpen] = useState(first);
  return (
    <div className="cx-faq">
      {items.map((f, i) => (
        <div key={f.q} className={`cx-faq-item ${open === i ? "open" : ""}`}>
          <button onClick={() => setOpen(open === i ? null : i)} aria-expanded={open === i}><span>{f.q}</span><IconChevronDown size={18} /></button>
          <div className="cx-faq-a"><p>{f.a}</p></div>
        </div>
      ))}
    </div>
  );
}

export function PricingCards({ compact = false }) {
  return (
    <div className={`cx-plans ${compact ? "compact" : ""}`}>
      {PLANS.map((p, i) => (
        <article key={p.name} data-reveal className={`cx-plan ${p.popular ? "popular" : ""}`} style={{ transitionDelay: `${i * 80}ms` }}>
          {p.popular && <span className="cx-plan-badge"><IconSparkles size={13} /> Most popular</span>}
          <h3>{p.name}</h3>
          <p className="cx-plan-desc">{p.desc}</p>
          <div className="cx-price"><b>{p.price}</b><span>{p.unit}</span></div>
          <a className={`cx-btn ${p.popular ? "cx-btn-primary" : "cx-btn-outline"} cx-btn-lg`} href={appLink("/signup")}>{p.cta} <IconArrowRight size={17} /></a>
          <ul>{p.features.slice(0, compact ? 5 : 99).map((f) => <li key={f}><IconCheck size={16} />{f}</li>)}</ul>
        </article>
      ))}
    </div>
  );
}

const Tone = ({ tone, children }) => <span className={`cx-ico cx-t-${tone}`}>{children}</span>;

/* ── Pricing ──────────────────────────────────────────────────────── */
export function PricingPage() {
  const cell = (v) => (v === true ? <IconCheck size={18} className="yes" /> : v === false ? <IconMinus size={18} className="no" /> : <span>{v}</span>);
  return (
    <Layout title="Pricing">
      <PageHero eyebrow="Pricing" title={<>Simple per-user pricing, <em>7 days free.</em></>} lead="Every new workspace starts with a 7-day trial that includes all Platinum features. Choose a plan when you are ready — pay only for the people who use the CRM." />
      <section className="cx-sec cx-tight">
        <div className="cx-wrap">
          <PricingCards />
          <p className="cx-note">Each price is for one active CRM user license, including the administrator, per month. Prices exclude 18% GST. Annual billing — 12 months for the price of 10 — is available on request.</p>
        </div>
      </section>

      <section className="cx-sec cx-soft">
        <div className="cx-wrap">
          <SectionHead kicker="The trial" title={<>Try everything <em>before you pay.</em></>} sub="Your 7-day trial includes every Platinum feature, with no limits to work around." />
          <div className="cx-grid3">
            {[
              { icon: <IconBolt size={24} />, tone: "amber", title: "Day 1: set up in minutes", text: "Create your workspace, invite your team and bring in your first leads." },
              { icon: <IconRobot size={24} />, tone: "violet", title: "Days 2–6: use every feature", text: "Try AI Chat, AI follow-ups, WhatsApp campaigns and workflows on your own data." },
              { icon: <IconCircleCheck size={24} />, tone: "green", title: "Day 7: choose your plan", text: "Pick Basic, Pro or Platinum. If you pause, your data stays safe in read-only mode." },
            ].map((s, i) => (
              <article key={s.title} className="cx-card" data-reveal style={{ transitionDelay: `${i * 80}ms` }}><Tone tone={s.tone}>{s.icon}</Tone><h3>{s.title}</h3><p>{s.text}</p></article>
            ))}
          </div>
        </div>
      </section>

      <section className="cx-sec">
        <div className="cx-wrap">
          <SectionHead kicker="Compare plans" title={<>Everything, <em>side by side.</em></>} />
          <div className="cx-table-wrap" data-reveal>
            <table className="cx-table">
              <thead><tr><th>Feature</th><th>Basic</th><th className="hl">Pro</th><th>Platinum</th></tr></thead>
              <tbody>{COMPARE.map(([f, a, b, c]) => <tr key={f}><td>{f}</td><td>{cell(a)}</td><td className="hl">{cell(b)}</td><td>{cell(c)}</td></tr>)}</tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="cx-sec cx-soft" id="faq">
        <div className="cx-wrap cx-faq-wrap">
          <SectionHead kicker="Pricing FAQ" title={<>Questions about <em>billing.</em></>} />
          <Faq items={[FAQS[0], FAQS[1], FAQS[2], FAQS[3]]} />
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── Features ─────────────────────────────────────────────────────── */
const FEATURE_BLOCKS = [
  { id: "pipeline", icon: <IconTrendingUp size={24} />, tone: "blue", title: "A pipeline you can see", body: "A visual board across New, Contacted, Qualified, Won, Lost and Closed. Drag a lead forward and your whole team stays in sync.", bullets: ["Every opportunity by stage", "Lead sources and loss reasons tracked", "Drag-and-drop between stages"] },
  { id: "tasks", icon: <IconCalendarCheck size={24} />, tone: "amber", title: "Tasks and follow-ups", body: "Assign tasks, set due dates and see every commitment on your calendar, so promises become habits.", bullets: ["Due dates and reminders", "Shared team calendar", "See who owes a follow-up"] },
  { id: "records", icon: <IconUsers size={24} />, tone: "rose", title: "Every customer, one story", body: "Notes, files, activity and context together in one view, so anyone on your team can pick up the conversation warmly.", bullets: ["Complete conversation history", "Notes and files per customer", "Custom fields and forms"] },
  { id: "ai", icon: <IconRobot size={24} />, tone: "violet", title: "An assistant that answers", body: "Your AI chatbot answers enquiries the moment they arrive, and AI Chat lets you ask your CRM questions in plain language — within the records you are allowed to see.", bullets: ["“Who needs a follow-up today?”", "Instant answers from your own records", "Respects permissions and access"] },
  { id: "campaigns", icon: <IconBrandWhatsapp size={24} />, tone: "green", title: "WhatsApp and email campaigns", body: "Send personal or bulk WhatsApp messages and review delivery history without leaving your CRM.", bullets: ["Personal and bulk messages", "Delivery history per campaign", "Connect your own WhatsApp Business account"] },
  { id: "followups", icon: <IconSparkles size={24} />, tone: "violet", title: "AI follow-ups", body: "Set safe timing and message limits, and let AI nudge leads that go quiet — with Hot, Warm and Cold leads handled differently.", bullets: ["Your own timing and working hours", "Gentle, limited outreach", "Pause any time"] },
  { id: "reports", icon: <IconChartBar size={24} />, tone: "teal", title: "Reports that answer questions", body: "Conversion, lead sources, loss reasons, ageing and follow-up accountability — clear answers, not spreadsheets.", bullets: ["Conversion and source reports", "Ageing and loss reasons", "Follow-up accountability"] },
  { id: "workflows", icon: <IconSettings size={24} />, tone: "blue", title: "Workflows and roles", body: "Automate routine steps with workflow rules, and give each team member the right access with roles and permissions.", bullets: ["Workflow rules for the routine", "Roles and permissions", "Custom roles on Platinum"] },
];

export function FeaturesPage() {
  return (
    <Layout title="Features">
      <PageHero eyebrow="Features" title={<>Turn conversations into customers — <em>with care.</em></>} lead="Capture every enquiry, nurture every relationship and grow with a CRM that feels like a helpful teammate." />
      <section className="cx-sec cx-tight">
        <div className="cx-wrap cx-feat-list">
          {FEATURE_BLOCKS.map((f, i) => (
            <article key={f.id} id={f.id} data-reveal className={`cx-feat ${i % 2 ? "rev" : ""}`}>
              <div className="cx-feat-copy">
                <Tone tone={f.tone}>{f.icon}</Tone>
                <h2>{f.title}</h2>
                <p>{f.body}</p>
                <ul>{f.bullets.map((b) => <li key={b}><IconCircleCheck size={17} />{b}</li>)}</ul>
              </div>
              <div className={`cx-feat-art cx-art-${f.tone}`} aria-hidden="true">
                <div className="cx-skel"><i style={{ width: "62%" }} /><i style={{ width: "88%" }} /><i style={{ width: "74%" }} /><span className="cx-skel-pill">{f.title}</span></div>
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
    { icon: <IconUserPlus size={24} />, title: "Create your workspace", body: "Sign up with Google and set up your company workspace in minutes. Invite your team and get everyone on the same page.", detail: "7-day trial with every Platinum feature." },
    { icon: <IconUsers size={24} />, title: "Bring in your leads", body: "Capture leads from your website, WhatsApp campaigns or add them manually. Keep every contact and conversation in one place.", detail: "Custom fields and forms match your process." },
    { icon: <IconPlug size={24} />, title: "Connect your channels", body: "Link WhatsApp Business and your company Gmail so messages are sent from the CRM.", detail: "Your accounts, your rules." },
    { icon: <IconRobot size={24} />, title: "Let AI help you follow through", body: "Use the AI assistant to answer questions, share information and move leads forward — and never miss an opportunity.", detail: "Review AI output before it reaches customers." },
  ];
  return (
    <Layout title="How it works">
      <PageHero eyebrow="How it works" title={<>From workspace to real results <em>in four steps.</em></>} lead="Get your team set up, bring in your leads and let AI help you move conversations forward.">
        <div className="cx-cta-row cx-center"><a className="cx-btn cx-btn-primary cx-btn-lg" href={appLink("/signup")}>Start free <IconArrowRight size={18} /></a><a className="cx-btn cx-btn-outline cx-btn-lg" href={href("pricing")}>See pricing</a></div>
      </PageHero>
      <section className="cx-sec cx-tight">
        <div className="cx-wrap cx-timeline">
          {steps.map((s, i) => (
            <div key={s.title} className="cx-tl" data-reveal>
              <span className="cx-tl-n">{i + 1}</span>
              <div className="cx-card"><span className="cx-ico cx-t-blue">{s.icon}</span><h3>{s.title}</h3><p>{s.body}</p><p className="cx-tl-d"><IconCircleCheck size={16} />{s.detail}</p></div>
            </div>
          ))}
        </div>
      </section>
      <section className="cx-sec cx-soft">
        <div className="cx-wrap">
          <SectionHead kicker="A day with your CRM" title={<>Be the business that <em>always shows up.</em></>} />
          <div className="cx-grid3">
            {[
              { t: "Morning", d: "Open your dashboard: today’s follow-ups and new enquiries are waiting.", i: <IconCalendarCheck size={24} />, tone: "amber" },
              { t: "Through the day", d: "AI answers new enquiries while your team talks to the warm ones.", i: <IconMessageCircle size={24} />, tone: "violet" },
              { t: "Evening", d: "Move leads forward, set tomorrow’s reminders and check what is working.", i: <IconChartBar size={24} />, tone: "teal" },
            ].map((x, k) => <article key={x.t} className="cx-card" data-reveal style={{ transitionDelay: `${k * 80}ms` }}><Tone tone={x.tone}>{x.i}</Tone><h3>{x.t}</h3><p>{x.d}</p></article>)}
          </div>
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── Integrations ─────────────────────────────────────────────────── */
export function IntegrationsPage() {
  const items = [
    { i: <IconBrandWhatsapp size={24} />, tone: "green", t: "WhatsApp Business", d: "Send personal or bulk WhatsApp messages and review delivery history from the CRM." },
    { i: <IconBrandGoogle size={24} />, tone: "rose", t: "Gmail", d: "Connect your company mailbox for email campaigns, follow-ups and sign-in codes." },
    { i: <IconMicrophone size={24} />, tone: "violet", t: "Voice AI", d: "Call leads with BizDARA Voice AI and keep the outcome on the lead’s record.", note: "Pro and Platinum" },
    { i: <IconWebhook size={24} />, tone: "blue", t: "Webhooks", d: "Send and receive lead data from your website, forms and other tools.", note: "Pro and Platinum" },
    { i: <IconRobot size={24} />, tone: "amber", t: "AI providers", d: "AI chat, scoring and follow-ups run on the AI providers configured for your workspace." },
    { i: <IconSettings size={24} />, tone: "teal", t: "Your lead sources", d: "Bring leads from your website and campaigns — 1 source on Basic, 3 on Pro, 10 on Platinum." },
  ];
  return (
    <Layout title="Integrations">
      <PageHero eyebrow="Integrations" title={<>Works with the tools <em>you already use.</em></>} lead="Connect your own accounts so every message and lead lands in one place." />
      <section className="cx-sec cx-tight">
        <div className="cx-wrap cx-grid3">
          {items.map((x, k) => <article key={x.t} className="cx-card" data-reveal style={{ transitionDelay: `${(k % 3) * 80}ms` }}><Tone tone={x.tone}>{x.i}</Tone><h3>{x.t}</h3><p>{x.d}</p>{x.note && <span className="cx-tag">{x.note}</span>}</article>)}
        </div>
        <div className="cx-wrap"><p className="cx-note">Third-party services such as WhatsApp (Meta) and Gmail apply their own terms, approvals and fees.</p></div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── Security ─────────────────────────────────────────────────────── */
export function SecurityPage() {
  const items = [
    { i: <IconLock size={24} />, t: "Secure access", d: "Password hashing, HTTPS and authenticated sessions protect every workspace." },
    { i: <IconUsers size={24} />, t: "Role-based permissions", d: "Administrators decide who can see which records. Platinum adds custom roles." },
    { i: <IconDatabase size={24} />, t: "Workspace separation", d: "Each organisation’s leads and customers stay in its own workspace." },
    { i: <IconRobot size={24} />, t: "AI within permissions", d: "AI answers stay within the records a person is authorised to see." },
    { i: <IconClock size={24} />, t: "Activity records", d: "Audit and activity records help your team see what happened and when." },
    { i: <IconShieldCheck size={24} />, t: "Read-only, not deleted", d: "If a trial ends, your data stays safe and read-only until you choose a plan." },
  ];
  return (
    <Layout title="Security & data">
      <PageHero eyebrow="Security & data" title={<>Your customers’ trust, <em>handled with care.</em></>} lead="You decide who sees what, which messages go out and how your data is used.">
        <div className="cx-cta-row cx-center"><a className="cx-btn cx-btn-outline cx-btn-lg" href={href("privacy")}>Read the Privacy Policy</a><a className="cx-btn cx-btn-outline cx-btn-lg" href={href("terms")}>Terms of Service</a></div>
      </PageHero>
      <section className="cx-sec cx-tight">
        <div className="cx-wrap cx-grid3">
          {items.map((x, k) => <article key={x.t} className="cx-card" data-reveal style={{ transitionDelay: `${(k % 3) * 80}ms` }}><Tone tone="blue">{x.i}</Tone><h3>{x.t}</h3><p>{x.d}</p></article>)}
        </div>
        <div className="cx-wrap"><p className="cx-note">No online service can promise absolute security. See our Privacy Policy for how data is handled, retained and deleted.</p></div>
      </section>
      <CtaBand title="Questions about your data?" text="Talk to us and we will walk you through how the CRM handles your leads and customers." />
    </Layout>
  );
}

/* ── Use cases ────────────────────────────────────────────────────── */
export function UseCasesPage() {
  return (
    <Layout title="Use cases">
      <PageHero eyebrow="Use cases" title={<>Built for <em>every business</em> that serves customers.</>} lead="Pick your industry to see how the CRM fits into the way you already work." />
      <section className="cx-sec cx-tight">
        <div className="cx-wrap cx-grid3">
          {INDUSTRIES.map((c, i) => (
            <a key={c.id} href={href(`use-cases/${c.id}`)} className="cx-card cx-uc" data-reveal style={{ transitionDelay: `${(i % 3) * 80}ms`, "--t": c.tint }}>
              <span className="cx-ico cx-ico-t">{c.icon}</span>
              <h3>{c.name}</h3><p>{c.short}. {c.intro.split(". ")[0]}.</p>
              <span className="cx-more">Learn more <IconArrowRight size={16} /></span>
            </a>
          ))}
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

export function UseCasePage({ id }) {
  const c = INDUSTRIES.find((x) => x.id === id);
  if (!c) return <NotFound />;
  return (
    <Layout title={c.name}>
      <PageHero eyebrow={c.name} crumb={[["Use cases", href("use-cases")]]} title={c.headline} lead={c.intro}>
        <div className="cx-cta-row cx-center"><a className="cx-btn cx-btn-primary cx-btn-lg" href={appLink("/signup")}>Start free <IconArrowRight size={18} /></a><a className="cx-btn cx-btn-outline cx-btn-lg" href={href("contact")}>Book a demo</a></div>
      </PageHero>
      <section className="cx-sec cx-tight">
        <div className="cx-wrap">
          <SectionHead kicker="How teams use it" title={<>A typical flow for <em>{c.name.toLowerCase()}.</em></>} />
          <ol className="cx-steps cx-steps4">
            {c.flow.map((s, i) => <li key={s} data-reveal style={{ transitionDelay: `${i * 80}ms` }}><span className="cx-num">{i + 1}</span><h3>{s}</h3></li>)}
          </ol>
        </div>
      </section>
      <section className="cx-sec cx-soft">
        <div className="cx-wrap cx-lang">
          <div data-reveal><span className="cx-kicker">What you get</span><h2>Fewer dropped leads. <em>More conversations that matter.</em></h2></div>
          <ul className="cx-bullets" data-reveal>{c.points.map((p) => <li key={p}><IconCircleCheck size={20} />{p}</li>)}</ul>
        </div>
      </section>
      <section className="cx-sec">
        <div className="cx-wrap">
          <SectionHead kicker="Other industries" title="Explore more use cases" />
          <div className="cx-chips">{INDUSTRIES.filter((x) => x.id !== id).map((x) => <a key={x.id} href={href(`use-cases/${x.id}`)}>{x.icon}{x.name}</a>)}</div>
        </div>
      </section>
      <CtaBand />
    </Layout>
  );
}

/* ── Help centre ──────────────────────────────────────────────────── */
export function HelpPage() {
  const topics = [
    { i: <IconSettings size={24} />, t: "Settings and setup", d: "Company profile, WhatsApp, Gmail, branches, fields and forms.", to: href("how-it-works") },
    { i: <IconTrendingUp size={24} />, t: "Pipeline and leads", d: "Capture leads and move them through your stages.", to: href("features#pipeline") },
    { i: <IconBrandWhatsapp size={24} />, t: "WhatsApp and email", d: "Connect channels and send campaigns.", to: href("features#campaigns") },
    { i: <IconRobot size={24} />, t: "AI features", d: "AI Chat, scoring and follow-ups.", to: href("features#ai") },
    { i: <IconLock size={24} />, t: "Privacy and security", d: "How your data is handled and protected.", to: href("privacy") },
    { i: <IconMail size={24} />, t: "Talk to a person", d: "Questions we have not answered here.", to: href("contact") },
  ];
  return (
    <Layout title="Help centre">
      <PageHero eyebrow="Help centre" title={<>How can we <em>help?</em></>} lead="Guides, answers and a way to reach the team." />
      <section className="cx-sec cx-tight"><div className="cx-wrap cx-grid3">
        {topics.map((x, k) => <a key={x.t} href={x.to} className="cx-card cx-uc" data-reveal style={{ transitionDelay: `${(k % 3) * 80}ms` }}><Tone tone="blue">{x.i}</Tone><h3>{x.t}</h3><p>{x.d}</p><span className="cx-more">Open <IconArrowRight size={16} /></span></a>)}
      </div></section>
      <section className="cx-sec cx-soft" id="faq"><div className="cx-wrap cx-faq-wrap"><SectionHead kicker="FAQ" title={<>Questions people ask <em>before they start.</em></>} /><Faq /></div></section>
      <CtaBand title="Still have a question?" text="Send us a note and a real person will reply." />
    </Layout>
  );
}

/* ── Contact ──────────────────────────────────────────────────────── */
export function ContactPage() {
  const [sent, setSent] = useState(false);
  const submit = (e) => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(e.currentTarget).entries());
    const body = `Name: ${d.name}\nWork email: ${d.email}\nPhone: ${d.phone || "-"}\nOrganisation: ${d.org}\nTeam size: ${d.size || "-"}\n\n${d.message || ""}`;
    window.location.href = `mailto:support@digidaratechnologies.com?subject=${encodeURIComponent("CRM demo request")}&body=${encodeURIComponent(body)}`;
    setSent(true);
  };
  return (
    <Layout title="Contact us">
      <PageHero eyebrow="Contact us" title={<>See the CRM with <em>your own leads.</em></>} lead="Tell us a little about your team and we will show you how every lead and follow-up can live in one calm place." />
      <section className="cx-sec cx-tight">
        <div className="cx-wrap cx-contact">
          <form className="cx-form" data-reveal onSubmit={submit}>
            <div className="cx-row">
              <label>Full name *<input name="name" required autoComplete="name" /></label>
              <label>Work email *<input name="email" type="email" required autoComplete="email" /></label>
            </div>
            <div className="cx-row">
              <label>Phone<input name="phone" type="tel" autoComplete="tel" /></label>
              <label>Organisation *<input name="org" required autoComplete="organization" /></label>
            </div>
            <label>Team size
              <select name="size" defaultValue=""><option value="">Select</option><option>Just me</option><option>2 – 5</option><option>6 – 20</option><option>20+</option></select>
            </label>
            <label>What would you like to improve?<textarea name="message" rows={4} /></label>
            <p className="cx-form-note">By sending this you agree that we may contact you about the CRM. See our <a href={href("privacy")}>Privacy Policy</a>.</p>
            <button className="cx-btn cx-btn-primary cx-btn-lg" type="submit">Request a demo <IconArrowRight size={18} /></button>
            {sent && <p className="cx-sent" role="status"><IconCircleCheck size={18} /> Thanks! Your email app should open with your request ready to send.</p>}
          </form>
          <aside className="cx-contact-side" data-reveal>
            <div className="cx-card"><Tone tone="blue"><IconMail size={24} /></Tone><h3>Email</h3><p><a href="mailto:support@digidaratechnologies.com">support@digidaratechnologies.com</a></p></div>
            <div className="cx-card"><Tone tone="green"><IconPhone size={24} /></Tone><h3>Phone</h3><p><a href="tel:+919500406945">+91 95004 06945</a></p></div>
            <div className="cx-card"><Tone tone="amber"><IconClock size={24} /></Tone><h3>Reply time</h3><p>We usually reply within one working day.</p></div>
          </aside>
        </div>
      </section>
    </Layout>
  );
}

/* ── Legal ────────────────────────────────────────────────────────── */
function Legal({ kind }) {
  const isTerms = kind === "terms";
  const title = isTerms ? "Terms of Service" : "Privacy Policy";
  const sections = isTerms ? TERMS : PRIVACY;
  return (
    <Layout title={title}>
      <PageHero eyebrow={title} title={title} lead={isTerms ? "The rules for using BizDARA AI CRM, in plain language." : "What we collect, why we collect it and the choices you have."}>
        <p className="cx-legal-date">Effective date: {POLICY_DATE}</p>
        <div className="cx-legal-tabs">
          <a className={!isTerms ? "on" : ""} href={href("privacy")}>Privacy Policy</a>
          <a className={isTerms ? "on" : ""} href={href("terms")}>Terms of Service</a>
        </div>
      </PageHero>
      <section className="cx-sec cx-legal">
        <div className="cx-wrap cx-legal-grid">
          <aside className="cx-toc" aria-label="On this page"><b>On this page</b>{sections.map(([t], i) => <a key={t} href={`#s${i + 1}`}>{t}</a>)}</aside>
          <article className="cx-legal-doc">
            {sections.map(([t, blocks], i) => (
              <div key={t} id={`s${i + 1}`}>
                <section className="cx-legal-sec">
                  <h2>{i + 1}. {t}</h2>
                  {blocks.map(([type, v], k) => type === "ul"
                    ? <ul key={k}>{v.map((li) => { const [a, ...r] = li.split(": "); return <li key={li}>{r.length ? <><strong>{a}:</strong> {r.join(": ")}</> : li}</li>; })}</ul>
                    : type === "mail"
                      ? <p key={k}>{v}<a href={`mailto:${MAIL}`}>{MAIL}</a>. Please do not include passwords or unnecessary confidential customer information in the initial email.</p>
                      : <p key={k}>{v}</p>)}
                </section>
              </div>
            ))}
          </article>
        </div>
      </section>
    </Layout>
  );
}
export const TermsPage = () => <Legal kind="terms" />;
export const PrivacyPage = () => <Legal kind="privacy" />;

export function NotFound() {
  return (
    <Layout title="Page not found">
      <PageHero eyebrow="404" title={<>We couldn’t find <em>that page.</em></>} lead="The link may be old or mistyped.">
        <div className="cx-cta-row cx-center"><a className="cx-btn cx-btn-primary cx-btn-lg" href={href("")}>Back to the CRM</a></div>
      </PageHero>
    </Layout>
  );
}
