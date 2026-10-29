import { useEffect, useState } from "react";
import {
  IconArrowRight, IconBell, IconBrandWhatsapp, IconCalendarCheck, IconChartBar, IconCheck,
  IconChevronRight, IconClock, IconHeart, IconMenu2, IconMessageCircle, IconNotebook,
  IconSparkles, IconTargetArrow, IconTrendingUp, IconTrophy, IconUsers, IconX,
} from "@tabler/icons-react";
import { RAZORPAY_PAYMENT_PAGE_URL } from "../paymentPage.js";
import SuiteNav from "../../../shared/SuiteNav.jsx";
import "../styles/landing.css";

const CRM_APP_URL = "https://crm.bizdara.com";
function Link({ to, children, ...props }) {
  return <a href={to.startsWith("/") ? `${CRM_APP_URL}${to}` : to} {...props}>{children}</a>;
}

function Brand({ footer = false }) {
  return (
    <span className={`cx-brand${footer ? " cx-brand-foot" : ""}`}>
      <img src={`${import.meta.env.BASE_URL}assets/bizdara-logo-${footer ? "dark" : "light"}.png`} alt="BizDARA" />
      <small>AI Powered CRM</small>
    </span>
  );
}

const pains = [
  { icon: IconNotebook, title: "Leads scattered everywhere", text: "A number in WhatsApp, a name in a notebook, an enquiry in your inbox. Somewhere in there is your next big customer." },
  { icon: IconClock, title: "The follow-up that never happened", text: "You meant to call back on Friday. Life happened. By Monday, they had already chosen someone who replied sooner." },
  { icon: IconHeart, title: "Customers who feel like numbers", text: "People remember how you made them feel. A forgotten promise or a repeated question quietly costs you their trust." },
];

const features = [
  { id: "ai", icon: IconMessageCircle, tone: "violet", title: "An assistant that never sleeps", text: "Your AI chatbot answers enquiries the moment they arrive, shares the right information and keeps the conversation warm — even at 2 AM." },
  { id: "pipeline", icon: IconChartBar, tone: "blue", title: "See every opportunity", text: "A visual pipeline across New, Contacted, Qualified, Won, Lost and Closed. Drag a lead forward and your whole team stays in sync." },
  { id: "wa", icon: IconBrandWhatsapp, tone: "green", title: "Stay close on WhatsApp", text: "Send personal or bulk WhatsApp messages and review delivery history — without leaving your CRM." },
  { id: "tasks", icon: IconCalendarCheck, tone: "amber", title: "Never miss a follow-up", text: "Assign tasks, set due dates and see every commitment on your calendar, so promises become habits." },
  { id: "records", icon: IconUsers, tone: "rose", title: "Every customer, one story", text: "Notes, files, activity and context together in one view, so anyone on your team can pick up the conversation warmly." },
  { id: "reports", icon: IconTrendingUp, tone: "teal", title: "Know what is working", text: "Conversion, lead sources, loss reasons, ageing and follow-up accountability — clear answers, not spreadsheets." },
];

const steps = [
  { title: "Create your workspace", text: "Sign up with Google and set up your company workspace in minutes. Invite your team and get everyone on the same page." },
  { title: "Bring in your leads", text: "Capture leads from your website, WhatsApp campaigns or add them manually. Keep every contact and conversation in one place." },
  { title: "Let AI help you follow through", text: "Use the AI assistant to answer questions, share information and move leads forward — and never miss an opportunity." },
];

const asks = ["Who needs a follow-up today?", "Summarize my pipeline.", "Show overdue tasks."];

export default function Landing() {
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return undefined;
    const els = [...document.querySelectorAll("[data-reveal]")];
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("is-visible"); io.unobserve(e.target); } });
    }, { threshold: 0.12 });
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);

  const close = () => setMenuOpen(false);

  return (
    <div className="cx">
      <SuiteNav
        logo={`${import.meta.env.BASE_URL}assets/bizdara-logo-light.png`}
        product={{
          name: "AI CRM",
          icon: <IconUsers size={20} />,
          links: [["Features", "#features"], ["AI assistant", "#ai"], ["How it works", "#how-it-works"], ["Get started", "#pricing"]],
          signIn: ["Log in", `${CRM_APP_URL}/login`],
          cta: ["Free Sign Up", `${CRM_APP_URL}/signup`],
        }}
      />

      <main id="top">
        {/* HERO */}
        <section className="cx-hero">
          <div className="cx-wrap cx-hero-grid">
            <div className="cx-hero-copy">
              <span className="cx-pill"><IconSparkles size={15} /> AI Powered CRM for growing teams</span>
              <h1>Every lead is a person. <em>Don’t let them slip away.</em></h1>
              <p className="cx-lead">
                Behind every enquiry is someone hoping you’ll reply. BizDARA CRM gathers your leads, conversations and
                follow-ups in one calm place — so you can be the business that always shows up.
              </p>
              <div className="cx-cta-row">
                <Link className="cx-btn cx-btn-primary cx-btn-lg" to="/signup">Start free <IconArrowRight size={18} /></Link>
                <a className="cx-btn cx-btn-outline cx-btn-lg" href="#how-it-works">See how it works</a>
              </div>
              <ul className="cx-ticks">
                <li><IconCheck size={16} /> Set up in minutes</li>
                <li><IconCheck size={16} /> AI chatbot &amp; WhatsApp built in</li>
                <li><IconCheck size={16} /> Made for small teams</li>
              </ul>
            </div>

            <div className="cx-moments" aria-label="Moments your CRM takes care of">
              <div className="cx-moment cx-m1">
                <span className="cx-mi cx-t-violet"><IconBell size={20} /></span>
                <div><b>New enquiry from Priya</b><small>AI replied in seconds · she’s interested</small></div>
              </div>
              <div className="cx-moment cx-m2">
                <span className="cx-mi cx-t-amber"><IconCalendarCheck size={20} /></span>
                <div><b>Follow-up with Arun</b><small>Today, 4:00 PM · reminder set</small></div>
              </div>
              <div className="cx-moment cx-m3">
                <span className="cx-mi cx-t-green"><IconTrophy size={20} /></span>
                <div><b>Deal won — Maya Studios</b><small>Moved from Qualified to Won 🎉</small></div>
              </div>
            </div>
          </div>
        </section>

        {/* PAIN */}
        <section className="cx-sec cx-soft" data-reveal>
          <div className="cx-wrap">
            <div className="cx-head">
              <span className="cx-kicker">Sound familiar?</span>
              <h2>Great businesses don’t lose customers to competitors. <em>They lose them to silence.</em></h2>
            </div>
            <div className="cx-grid3">
              {pains.map((p) => (
                <article className="cx-card" key={p.title}>
                  <span className="cx-ico cx-t-rose"><p.icon size={24} /></span>
                  <h3>{p.title}</h3>
                  <p>{p.text}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* FEATURES */}
        <section className="cx-sec" id="features" data-reveal>
          <div className="cx-wrap">
            <div className="cx-head">
              <span className="cx-kicker">Everything in one place</span>
              <h2>Turn conversations into customers — <em>with care.</em></h2>
              <p>Capture every enquiry, nurture every relationship and grow with a CRM that feels like a helpful teammate.</p>
            </div>
            <div className="cx-grid3">
              {features.map((f) => (
                <article className="cx-card" key={f.id} id={f.id === "pipeline" ? "pipeline" : undefined}>
                  <span className={`cx-ico cx-t-${f.tone}`}><f.icon size={24} /></span>
                  <h3>{f.title}</h3>
                  <p>{f.text}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* AI */}
        <section className="cx-sec cx-ai" id="ai" data-reveal>
          <div className="cx-wrap cx-ai-grid">
            <div>
              <span className="cx-kicker cx-kicker-w">Conversational CRM AI</span>
              <h2>Ask your CRM. <em>Act with clarity.</em></h2>
              <p>
                Turn a plain-language question into a focused view of your authorized leads, customers and tasks.
                Get instant answers and take the next step — without leaving your workspace.
              </p>
              <small className="cx-secure"><IconCheck size={15} /> Answers stay within CRM permissions and authorized records.</small>
            </div>
            <div className="cx-asks">
              {asks.map((a) => (
                <div className="cx-ask" key={a}><IconMessageCircle size={20} /><span>{a}</span><IconChevronRight size={18} /></div>
              ))}
            </div>
          </div>
        </section>

        {/* HOW */}
        <section className="cx-sec" id="how-it-works" data-reveal>
          <div className="cx-wrap">
            <div className="cx-head">
              <span className="cx-kicker">How it works</span>
              <h2>From workspace to real results <em>in three steps.</em></h2>
              <p>Get your team set up, bring in your leads and let AI help you move conversations forward.</p>
            </div>
            <ol className="cx-steps">
              {steps.map((s, i) => (
                <li key={s.title}>
                  <span className="cx-num">{i + 1}</span>
                  <h3>{s.title}</h3>
                  <p>{s.text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* EMOTION BAND */}
        <section className="cx-sec cx-story" data-reveal>
          <div className="cx-wrap cx-story-in">
            <IconTargetArrow size={40} />
            <h2>Behind every lead is a hope that someone will care.</h2>
            <p>Be that someone. Reply faster, remember more and follow through every time — and watch trust turn into growth.</p>
          </div>
        </section>

        {/* CTA */}
        <section className="cx-sec cx-cta-sec" id="pricing" data-reveal>
          <div className="cx-wrap">
            <div className="cx-cta">
              <h2>Ready to make <em>every lead count?</em></h2>
              <p>Set up your workspace, capture leads and let AI help you turn conversations into customers.</p>
              <div className="cx-cta-row cx-center">
                <Link className="cx-btn cx-btn-white cx-btn-lg" to="/signup">Sign Up Free <IconArrowRight size={18} /></Link>
                <a className="cx-btn cx-btn-line cx-btn-lg" href={RAZORPAY_PAYMENT_PAGE_URL} target="_blank" rel="noopener noreferrer">Pay securely <IconChevronRight size={17} /></a>
                <Link className="cx-btn cx-btn-line cx-btn-lg" to="/login">Login</Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="cx-footer">
        <div className="cx-wrap cx-foot-grid">
          <div className="cx-foot-intro">
            <Brand footer />
            <p>One intelligent workspace for every lead, conversation, campaign and follow-up.</p>
          </div>
          <div className="cx-foot-col"><strong>Product</strong><a href="#features">Features</a><a href="#ai">AI assistant</a><a href="#how-it-works">How it works</a></div>
          <div className="cx-foot-col"><strong>Account</strong><Link to="/login">Log in</Link><Link to="/signup">Create workspace</Link><Link to="/support">Support</Link></div>
          <div className="cx-foot-bottom">
            <small>© {new Date().getFullYear()} DigiDARA Technologies. All rights reserved.</small>
            <nav aria-label="Legal navigation"><Link to="/privacy">Privacy</Link><Link to="/terms">Terms</Link><a href="#top">Back to top ↑</a></nav>
          </div>
        </div>
      </footer>
    </div>
  );
}
