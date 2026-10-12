import { useEffect, useRef, useState } from "react";
const CRM_APP_URL = "https://crm.digidaraaibusiness.com";
function Link({ to, children, ...props }) {
  return <a href={to.startsWith("/") ? `${CRM_APP_URL}${to}` : to} {...props}>{children}</a>;
}
import {
  IconArrowRight,
  IconBrandWhatsapp,
  IconCalendarCheck,
  IconChartBar,
  IconCheck,
  IconChevronRight,
  IconCircleCheckFilled,
  IconMenu2,
  IconMessageCircle,
  IconSparkles,
  IconUsers,
  IconX,
} from "@tabler/icons-react";
import "../styles/landing.css";

const columns = [
  {
    title: "New",
    tone: "blue",
    cards: [
      { name: "Ananya Rao", interest: "GenAI Course", source: "Website", owner: "Priya", tag: "Hot" },
      { name: "Rohan Mehta", interest: "AI Internship", source: "Chatbot", owner: "Unassigned", tag: "New" },
    ],
  },
  {
    title: "Contacted",
    tone: "cyan",
    cards: [
      { name: "Kavya Nair", interest: "AI Consulting", source: "WhatsApp", owner: "Arjun", tag: "Warm" },
      { name: "Vikram Shah", interest: "Python Full Stack", source: "Website", owner: "Priya", tag: "Hot" },
    ],
  },
  {
    title: "Qualified",
    tone: "indigo",
    cards: [
      { name: "Maya Studios", interest: "AI Product Development", source: "Email", owner: "Arjun", tag: "Hot" },
    ],
  },
  {
    title: "Won",
    tone: "green",
    cards: [
      { name: "Nisha Kapoor", interest: "ML / Data Science", source: "In Person", owner: "Priya", tag: "Warm" },
    ],
  },
  { title: "Lost", tone: "red", cards: [] },
  { title: "Closed", tone: "slate", cards: [] },
];

const supportFeatures = [
  {
    icon: IconUsers,
    title: "Customer records",
    text: "Keep customer details, notes, files, activity and health context together in one view.",
  },
  {
    icon: IconCalendarCheck,
    title: "Tasks & follow-ups",
    text: "Assign work, set due dates, track completion and see the same commitments on your calendar.",
  },
  {
    icon: IconBrandWhatsapp,
    title: "Communication",
    text: "Send personal or bulk WhatsApp messages and review recent delivery history from the CRM.",
  },
  {
    icon: IconChartBar,
    title: "Operating reports",
    text: "Review conversion, lead sources, loss reasons, aging and follow-up accountability.",
  },
];

function GoldenFlowLines({ className = "" }) {
  return (
    <svg className={`gold-flow-lines ${className}`} viewBox="0 0 1200 420" fill="none" aria-hidden="true" preserveAspectRatio="none">
      <path className="gold-path path-one" pathLength="1" d="M-40 310C172 310 168 74 382 74H586C711 74 700 220 833 220H1240" />
      <path className="gold-path path-two" pathLength="1" d="M-70 370H168C290 370 286 168 410 168H705C824 168 817 48 934 48H1240" />
      <path className="gold-path path-three" pathLength="1" d="M82-20V96C82 184 187 184 187 270V440" />
      <circle className="gold-node node-one" cx="382" cy="74" r="5" />
      <circle className="gold-node node-two" cx="833" cy="220" r="5" />
      <circle className="gold-node node-three" cx="410" cy="168" r="5" />
    </svg>
  );
}

function Brand({ footer = false }) {
  return (
    <span className={`landing-brand${footer ? " footer-brand" : ""}`}>
      <img src={`${import.meta.env.BASE_URL}assets/digidara-company-logo.png`} alt="" />
      <span><strong>DigiDARA</strong><small>CRM</small></span>
    </span>
  );
}

function LeadCard({ card, compact = false }) {
  return (
    <article className={`lp-lead-card${compact ? " compact" : ""}`}>
      <div className="lp-lead-top"><strong>{card.name}</strong><span className={`lp-priority ${card.tag.toLowerCase()}`}>{card.tag}</span></div>
      <p>{card.interest}</p>
      <div className="lp-lead-meta"><span>{card.source}</span><span>{card.owner}</span></div>
    </article>
  );
}

function HeroProduct() {
  const previewRef = useRef(null);

  const movePreview = (event) => {
    const bounds = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - bounds.left) / bounds.width;
    const y = (event.clientY - bounds.top) / bounds.height;
    event.currentTarget.style.setProperty("--tilt-x", `${(0.5 - y) * 4}deg`);
    event.currentTarget.style.setProperty("--tilt-y", `${(x - 0.5) * 6}deg`);
    event.currentTarget.style.setProperty("--shine-x", `${x * 100}%`);
    event.currentTarget.style.setProperty("--shine-y", `${y * 100}%`);
  };

  const resetPreview = () => {
    previewRef.current?.style.setProperty("--tilt-x", "1deg");
    previewRef.current?.style.setProperty("--tilt-y", "-2deg");
  };

  return (
    <div className="hero-product" aria-label="DigiDARA CRM pipeline and AI chat preview" ref={previewRef} onPointerMove={movePreview} onPointerLeave={resetPreview}>
      <span className="hero-gold-orbit orbit-one" /><span className="hero-gold-orbit orbit-two" />
      <div className="product-window">
        <div className="window-topbar">
          <span className="window-logo">D</span>
          <div><strong>Lead pipeline</strong><small>24 active leads</small></div>
          <span className="window-view">Pipeline view</span>
        </div>
        <div className="hero-pipeline">
          {columns.slice(0, 4).map((column, index) => (
            <section className="hero-pipeline-column" key={column.title}>
              <header><span><i className={column.tone} />{column.title}</span><b>{[6, 8, 5, 5][index]}</b></header>
              {column.cards.slice(0, index === 0 ? 2 : 1).map((card) => <LeadCard card={card} compact key={card.name} />)}
            </section>
          ))}
        </div>
      </div>
      <div className="hero-ai-card">
        <header><span><IconSparkles size={17} /></span><div><strong>CRM AI</strong><small>Live company data</small></div></header>
        <div className="hero-question">What needs my attention today?</div>
        <div className="hero-answer"><span><IconSparkles size={14} /></span><p><strong>3 qualified leads</strong> have follow-ups due today. Maya Studios has the highest priority.</p></div>
        <footer><span />Leads & tasks checked</footer>
      </div>
    </div>
  );
}

function PipelinePreview() {
  return (
    <div className="pipeline-preview" aria-label="Six stage lead pipeline preview" onPointerMove={(event) => {
      const bounds = event.currentTarget.getBoundingClientRect();
      event.currentTarget.style.setProperty("--board-x", `${event.clientX - bounds.left}px`);
      event.currentTarget.style.setProperty("--board-y", `${event.clientY - bounds.top}px`);
    }}>
      <span className="pipeline-gold-sheen" />
      <div className="preview-toolbar">
        <div><span>LEADS</span><strong>Your pipeline</strong></div>
        <div className="preview-view-toggle"><span>Table</span><b>Pipeline</b></div>
      </div>
      <div className="preview-board">
        {columns.map((column) => (
          <section className="preview-column" key={column.title}>
            <header><span><i className={column.tone} />{column.title}</span><b>{column.cards.length}</b></header>
            {column.cards.map((card) => <LeadCard card={card} key={card.name} />)}
            {!column.cards.length && <div className="empty-stage">No leads in this stage</div>}
          </section>
        ))}
      </div>
      <div className="preview-hint"><span className="drag-icon">↔</span> Drag cards between stages to keep progress current</div>
    </div>
  );
}

function AIChatPreview() {
  return (
    <div className="ai-preview" aria-label="DigiDARA conversational AI preview">
      <aside>
        <div className="ai-mini-brand"><IconSparkles size={17} /><strong>AI Chat</strong></div>
        <button type="button"><span>+</span> New chat</button>
        <small>RECENT CHATS</small>
        <div className="recent-chat active"><IconMessageCircle size={15} /><span>Follow-ups for today</span></div>
        <div className="recent-chat"><IconMessageCircle size={15} /><span>Lead pipeline summary</span></div>
        <footer><i />3 connected CRM areas</footer>
      </aside>
      <main>
        <header><div><strong>Follow-ups for today</strong><span><i />Live company data</span></div><b>+</b></header>
        <div className="ai-chat-body">
          <div className="ai-user-row"><span>You</span><p>Which leads need follow-up today?</p></div>
          <div className="ai-response-row">
            <span><IconSparkles size={17} /></span>
            <div>
              <header><strong>Today’s lead follow-ups</strong><small>Live CRM data</small></header>
              <p>Three open leads have tasks due today. Start with the qualified opportunities.</p>
              <div className="ai-insight-list">
                <article><span className="insight-rank">01</span><div><strong>Maya Studios</strong><small>Qualified · AI Product Development</small></div><b>High</b></article>
                <article><span className="insight-rank">02</span><div><strong>Vikram Shah</strong><small>Contacted · Python Full Stack</small></div><b>Due 2 PM</b></article>
                <article><span className="insight-rank">03</span><div><strong>Ananya Rao</strong><small>New · GenAI Course</small></div><b>Due 4 PM</b></article>
              </div>
              <footer><span>CRM database</span><span>Authorized records</span></footer>
            </div>
          </div>
        </div>
        <div className="ai-composer-fake"><span>Ask about your CRM…</span><b>↑</b></div>
      </main>
    </div>
  );
}

export default function Landing() {
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const closeOnEscape = (event) => event.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, []);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return undefined;
    const elements = [...document.querySelectorAll("[data-reveal]")];
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.14 });
    elements.forEach((element) => observer.observe(element));
    return () => observer.disconnect();
  }, []);

  const closeMenu = () => setMenuOpen(false);

  return (
    <div className="landing-page" onPointerMove={(event) => {
      const page = event.currentTarget;
      page.style.setProperty("--cursor-x", `${event.clientX}px`);
      page.style.setProperty("--cursor-y", `${event.clientY}px`);
    }}>
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <header className="landing-header">
        <div className="landing-container nav-inner">
          <a href="#top" aria-label="DigiDARA CRM home" onClick={closeMenu}><Brand /></a>
          <nav className={menuOpen ? "open" : ""} aria-label="Main navigation" id="landing-navigation">
            <a href="#pipeline" onClick={closeMenu}>Pipeline</a>
            <a href="#ai" onClick={closeMenu}>AI assistant</a>
            <a href="#features" onClick={closeMenu}>Features</a>
            <a href="#how-it-works" onClick={closeMenu}>How it works</a>
            <div className="mobile-nav-actions"><Link to="/login">Login</Link><Link className="nav-signup" to="/signup">Sign Up Free</Link></div>
          </nav>
          {menuOpen && <button className="nav-backdrop" type="button" aria-label="Close menu" onClick={closeMenu} />}
          <div className="desktop-nav-actions"><Link className="nav-login" to="/login">Login</Link><Link className="nav-signup" to="/signup">Sign Up Free <IconArrowRight size={16} /></Link></div>
          <button className="mobile-menu" type="button" aria-label={menuOpen ? "Close menu" : "Open menu"} aria-expanded={menuOpen} aria-controls="landing-navigation" onClick={() => setMenuOpen((open) => !open)}>
            {menuOpen ? <IconX size={23} /> : <IconMenu2 size={23} />}
          </button>
        </div>
      </header>

      <main id="main-content">
        <section className="hero-section" id="top">
          <GoldenFlowLines className="hero-gold-lines" />
          <div className="hero-glow one" /><div className="hero-glow two" />
          <div className="landing-container hero-layout">
            <div className="hero-copy">
              <span className="eyebrow"><i /><strong>One workspace.</strong> Every lead in focus.</span>
              <h1>Organize every lead.<br /><span>Act faster with AI.</span></h1>
              <p>Give your team a clear pipeline for every opportunity—and a conversational AI assistant for quick answers from your CRM data.</p>
              <div className="hero-actions"><Link className="primary-cta" to="/signup">Sign Up Free <IconArrowRight size={18} /></Link><Link className="secondary-cta" to="/login">Login <IconChevronRight size={17} /></Link></div>
              <div className="hero-trust"><span><IconCheck size={15} />Private company workspace</span><span><IconCheck size={15} />Google-secured signup</span></div>
            </div>
            <HeroProduct />
          </div>
        </section>

        <section className="story-strip" aria-label="Product summary" data-reveal>
          <div className="landing-container">
            <span>BUILT FOR FOCUSED TEAMS</span>
            <p>From first enquiry to the next follow-up, DigiDARA keeps the work visible.</p>
            <div><b>Lead pipeline</b><i /><b>Customer context</b><i /><b>Team tasks</b><i /><b>CRM intelligence</b></div>
          </div>
        </section>

        <section className="feature-section pipeline-section" id="pipeline" data-reveal>
          <div className="landing-container">
            <div className="feature-intro split-intro">
              <div><span className="section-kicker">VISUAL LEAD PIPELINE</span><h2>Know where every opportunity stands.</h2></div>
              <div><p>Move leads through a clear six-stage pipeline, open any card for the full record, and spot the conversations that need attention before momentum slips.</p><ul><li><IconCircleCheckFilled size={19} />See New, Contacted, Qualified, Won, Lost and Closed leads</li><li><IconCircleCheckFilled size={19} />Drag cards between stages to update progress</li><li><IconCircleCheckFilled size={19} />Scan priority, source, interest and owner at a glance</li></ul></div>
            </div>
            <PipelinePreview />
          </div>
        </section>

        <section className="feature-section ai-section" id="ai" data-reveal>
          <GoldenFlowLines className="ai-gold-lines" />
          <div className="landing-container ai-feature-layout">
            <div className="ai-copy">
              <span className="section-kicker light">CONVERSATIONAL CRM AI</span>
              <h2>Ask your CRM.<br />Get a clear answer.</h2>
              <p>Turn a plain-language question into a focused view of the records you’re authorized to see. DigiDARA AI brings useful lead, customer and task context into one readable response.</p>
              <div className="question-examples"><span>Try asking</span><p>“Which leads need follow-up today?”</p><p>“Summarize my open pipeline.”</p><p>“Show overdue tasks.”</p></div>
              <small><IconCheck size={15} /> Answers stay within CRM permissions and authorized records.</small>
            </div>
            <AIChatPreview />
          </div>
        </section>

        <section className="support-section" id="features" data-reveal>
          <div className="landing-container">
            <div className="center-heading"><span className="section-kicker">MORE OF THE WORK, TOGETHER</span><h2>A CRM your whole team can act from.</h2><p>Keep the daily details connected instead of spreading them across tabs, chats and separate trackers.</p></div>
            <div className="support-grid">
              {supportFeatures.map(({ icon: Icon, title, text }, index) => <article key={title}><div className={`support-icon tone-${index + 1}`}><Icon size={23} /></div><h3>{title}</h3><p>{text}</p><span>Connected workspace <IconArrowRight size={15} /></span></article>)}
            </div>
          </div>
        </section>

        <section className="how-section" id="how-it-works" data-reveal>
          <div className="landing-container how-layout">
            <div className="how-heading"><span className="section-kicker">HOW IT WORKS</span><h2>From workspace to follow-through in three steps.</h2><p>Start with the real DigiDARA signup flow, bring your team into one operating view, then use the pipeline and AI chat to stay ahead.</p><Link to="/signup">Create your workspace <IconArrowRight size={17} /></Link></div>
            <ol>
              <li><span>01</span><div><h3>Create your company workspace</h3><p>Sign up with Google to create a private workspace with you as the first administrator.</p></div></li>
              <li><span>02</span><div><h3>Organize leads and team activity</h3><p>Keep leads, customers, assignments, tasks, due dates and communication connected.</p></div></li>
              <li><span>03</span><div><h3>Work the pipeline. Ask the AI.</h3><p>Move opportunities forward and ask focused questions when you need a faster read on the CRM.</p></div></li>
            </ol>
          </div>
        </section>

        <section className="final-cta-section" data-reveal>
          <div className="landing-container final-cta">
            <GoldenFlowLines className="cta-gold-lines" />
            <div className="cta-grid-lines" />
            <span className="cta-orb"><IconSparkles size={27} /></span>
            <h2>Put every lead—and the next move—within reach.</h2>
            <p>Create your DigiDARA workspace and give your team a clearer way to follow up, collaborate and act on CRM insight.</p>
            <div><Link className="primary-cta light-button" to="/signup">Sign Up Free <IconArrowRight size={18} /></Link><Link className="cta-login" to="/login">Login <IconChevronRight size={17} /></Link></div>
          </div>
        </section>
      </main>

      <footer className="landing-footer">
        <div className="landing-container"><div><Brand footer /><p>Clear pipelines. Connected work. Useful answers.</p></div><nav aria-label="Footer navigation"><a href="#pipeline">Pipeline</a><a href="#ai">AI assistant</a><a href="#features">Features</a><Link to="/login">Login</Link><Link to="/signup">Sign Up Free</Link></nav><small>© {new Date().getFullYear()} DigiDARA Technologies</small></div>
      </footer>
    </div>
  );
}
