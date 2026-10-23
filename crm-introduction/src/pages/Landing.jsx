import { useEffect, useRef, useState } from "react";
const CRM_APP_URL = "https://crm.digidaraaibusiness.com";
function Link({ to, children, ...props }) {
  return <a href={to.startsWith("/") ? `${CRM_APP_URL}${to}` : to} {...props}>{children}</a>;
}
import {
  IconArrowRight,
  IconBrandWhatsapp,
  IconBell,
  IconCalendarCheck,
  IconChartBar,
  IconCheck,
  IconChevronDown,
  IconChevronRight,
  IconCircleCheckFilled,
  IconLayoutDashboard,
  IconMenu2,
  IconMessageCircle,
  IconPlayerPlayFilled,
  IconSearch,
  IconSend,
  IconSparkles,
  IconTrendingUp,
  IconUsers,
  IconX,
} from "@tabler/icons-react";
import { RAZORPAY_PAYMENT_PAGE_URL } from "../paymentPage.js";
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
      <span><strong>DigiDARA</strong><small>AI Powered CRM</small></span>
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
    <div className="hero-product" aria-label="DigiDARA AI Powered CRM pipeline, AI chatbot and WhatsApp campaign preview" ref={previewRef} onPointerMove={movePreview} onPointerLeave={resetPreview}>
      <span className="hero-gold-orbit orbit-one" /><span className="hero-gold-orbit orbit-two" />
      <div className="product-window pipeline-window">
        <div className="mock-browser"><i /><i /><i /></div>
        <div className="window-topbar"><Brand /><div className="mock-search"><IconSearch size={11} /> Search leads, contacts or companies...</div><IconBell size={15} /><span className="mock-avatar">JD</span></div>
        <div className="pipeline-shell">
          <aside>{[[IconLayoutDashboard,"Dashboard"],[IconUsers,"Leads"],[IconSend,"Campaigns"],[IconMessageCircle,"Chat"],[IconUsers,"Contacts"],[IconChartBar,"Reports"]].map(([Icon,label]) => <span className={label === "Leads" ? "active" : ""} key={label}><Icon size={12} />{label}</span>)}</aside>
          <main><header><div><strong>Lead Pipeline</strong><small>Drag and drop leads to move them through your sales process.</small></div><button>All Leads <IconChevronDown size={11} /></button></header><div className="hero-pipeline">
            {columns.slice(0, 4).map((column, index) => <section className={`hero-pipeline-column ${column.tone}`} key={column.title}><header><span>{column.title}</span><b>{[24,18,11,8][index]}</b></header>{column.cards.slice(0, 2).map((card) => <LeadCard card={card} compact key={card.name} />)}</section>)}
          </div></main>
        </div>
      </div>
      <div className="hero-chat-window">
        <div className="mock-browser"><i /><i /><i /></div>
        <header><span><IconMessageCircle size={18} /></span><strong>AI Chatbot</strong><i />Online</header>
        <div className="hero-chat-body"><p className="visitor">Hi, I'm interested in your product.<br />Can you share the pricing and next steps?</p><p className="bot">Sure! Here's our pricing and a quick overview of the next steps.</p><div><button>Share pricing</button><button>Book a demo</button><button>Send brochure</button></div><footer><span>Type a message...</span><IconSend size={14} /></footer></div>
      </div>
      <div className="hero-whatsapp-window">
        <div className="mock-browser"><i /><i /><i /></div>
        <header><span><IconBrandWhatsapp size={19} /></span><strong>WhatsApp Campaigns</strong><button>Create Campaign</button></header>
        <div className="whatsapp-body"><aside><b>Overview</b><span>Campaigns</span><span>Templates</span><span>Contacts</span><span>Analytics</span></aside><main><div className="campaign-stats"><article><small>Messages</small><strong>2,480</strong></article><article><small>Delivered</small><strong>2,312</strong></article><article><small>Replied</small><strong>356</strong></article></div><article className="campaign-row"><span>🚀</span><div><strong>Product Launch Campaign</strong><small>Great response! 356 replies so far.</small></div><b>Active</b></article></main></div>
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

function WhatsAppCampaignPreview() {
  const nav = [[IconLayoutDashboard, "Dashboard"], [IconUsers, "Leads"], [IconSend, "Campaigns"], [IconMessageCircle, "Chat"], [IconChartBar, "Reports"]];
  return <div className="wa-preview" aria-label="WhatsApp campaigns and automated follow-up preview">
    <div className="wa-main-window"><div className="mock-browser"><i /><i /><i /></div><div className="window-topbar"><Brand /><div className="mock-search"><IconSearch size={11} /> Search leads, contacts or companies...</div><IconBell size={15} /><span className="mock-avatar">JD</span></div>
      <div className="wa-app"><aside>{nav.map(([Icon, label]) => <span className={label === "Campaigns" ? "active" : ""} key={label}><Icon size={12} />{label}</span>)}</aside><main><header><span><IconBrandWhatsapp size={19} /></span><strong>WhatsApp Campaigns</strong><button>Create Campaign</button></header><div className="wa-builder"><ol><li className="active">Select template</li><li>Choose recipients</li><li>Personalize message</li><li>Schedule & send</li></ol><section><strong>Select an approved template</strong><small>Choose a template approved in your WhatsApp Business account.</small><article><span>💻</span><div><b>Product Launch</b><p>Hi {"{{1}}"},<br />Our new product is here! 🎉<br />Discover how it can help your business grow.</p></div></article><button>Use this template</button><footer><b>Campaign recipients</b><span>Qualified leads · 254 contacts</span></footer></section></div></main></div>
    </div>
    <div className="wa-followup-card"><header><IconCalendarCheck size={16} /><strong>Follow-up for this lead</strong><b>⋮</b></header><div className="wa-contact"><span>PS</span><div><strong>Priya Sharma</strong><small>Sharma Tech</small></div><i><IconBrandWhatsapp size={18} /></i></div><ol><li className="done"><b>Day 1 – Send campaign</b><small>Initial message with product info</small></li><li><b>Day 3 – Follow up</b><small>Check if they have any questions</small></li><li><b>Day 7 – Final follow up</b><small>Share demo link and close</small></li></ol><button>Add follow-up</button></div>
  </div>;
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
          <a href="#top" aria-label="DigiDARA AI Powered CRM home" onClick={closeMenu}><Brand /></a>
          <nav className={menuOpen ? "open" : ""} aria-label="Main navigation" id="landing-navigation">
            <a href="#pipeline" onClick={closeMenu}>Product <IconChevronDown size={14} /></a>
            <a href="#features" onClick={closeMenu}>Features <IconChevronDown size={14} /></a>
            <a href="#how-it-works" onClick={closeMenu}>Solutions <IconChevronDown size={14} /></a>
            <a href="#pricing" onClick={closeMenu}>Pricing</a>
            <div className="mobile-nav-actions"><Link to="/login">Login</Link><Link className="nav-signup" to="/signup">Free Sign Up</Link></div>
          </nav>
          {menuOpen && <button className="nav-backdrop" type="button" aria-label="Close menu" onClick={closeMenu} />}
          <div className="desktop-nav-actions"><Link className="nav-login" to="/login">Log in</Link><Link className="nav-signup" to="/signup">Free Sign Up <IconArrowRight size={16} /></Link></div>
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
              <span className="hero-accent" />
              <h1>Every lead. Every<br />conversation.<br />One <span>smarter CRM.</span></h1>
              <p>AI-powered conversations, a visual lead pipeline and WhatsApp campaigns — all in one place to help you grow your business.</p>
              <div className="hero-actions"><Link className="primary-cta" to="/signup">Start free <IconArrowRight size={18} /></Link><a className="secondary-cta" href="#how-it-works"><i><IconPlayerPlayFilled size={14} /></i>See how it works</a></div>
              <div className="hero-trust"><span><i className="purple"><IconMessageCircle size={18} /></i><b>AI Chatbot<small>Turn conversations<br />into opportunities.</small></b></span><span><i className="gold"><IconChartBar size={19} /></i><b>Kanban Pipeline<small>Track and move<br />leads to win faster.</small></b></span><span><i className="green"><IconBrandWhatsapp size={19} /></i><b>WhatsApp Campaigns<small>Reach more customers<br />at scale.</small></b></span></div>
            </div>
            <HeroProduct />
          </div>
        </section>

        <section className="story-strip" aria-label="Product summary" data-reveal>
          <div className="landing-container">
            <p>Everything you need to<br />turn <strong>conversations into customers</strong></p>
            <div><span><i className="purple"><IconMessageCircle size={18} /></i><b>Capture<small>Engage leads with AI and<br />never miss an inquiry.</small></b></span><span><i className="gold"><IconChartBar size={19} /></i><b>Nurture<small>Manage your pipeline<br />and follow-ups with ease.</small></b></span><span><i className="green"><IconTrendingUp size={19} /></i><b>Grow<small>Run WhatsApp campaigns<br />and close more deals.</small></b></span></div>
          </div>
        </section>

        <section className="feature-section pipeline-section" id="pipeline" data-reveal>
          <div className="landing-container">
            <div className="feature-intro split-intro"><div><span className="section-kicker">VISUAL LEAD PIPELINE</span><h2>See every opportunity.<br /><em>Move every lead.</em></h2><p>A clear, visual pipeline keeps your team focused, so no opportunity slips through the cracks.</p><ul><li><i className="blue">◉</i><span><b>Complete visibility</b><small>See New, Contacted, Qualified, Won, Lost and Closed leads at a glance.</small></span></li><li><i className="gold">↔</i><span><b>Drag and drop</b><small>Move leads between stages to update progress in real time.</small></span></li><li><i className="purple"><IconUsers size={20} /></i><span><b>Stay focused</b><small>Spot high-priority leads and take the right next action.</small></span></li></ul><a className="primary-cta" href="#pipeline">Explore the pipeline <IconArrowRight size={18} /></a></div></div>
            <PipelinePreview />
          </div>
        </section>

        <section className="feature-section ai-section" id="ai" data-reveal>
          <GoldenFlowLines className="ai-gold-lines" />
          <div className="landing-container ai-feature-layout">
            <div className="ai-copy">
              <span className="section-kicker light">CONVERSATIONAL CRM AI</span>
              <h2>Ask your CRM.<br /><em>Act with clarity.</em></h2>
              <p>Turn a plain-language question into a focused view of your authorized leads, customers and tasks. Get instant answers from your CRM data and take the next step — without leaving your workspace.</p>
              <div className="question-examples"><p><i className="purple"><IconMessageCircle size={18} /></i>Who needs a follow-up today?<IconArrowRight size={18} /></p><p><i className="gold"><IconChartBar size={18} /></i>Summarize my pipeline.<IconArrowRight size={18} /></p><p><i className="green"><IconCircleCheckFilled size={18} /></i>Show overdue tasks.<IconArrowRight size={18} /></p></div>
              <small><IconCheck size={15} /> Answers stay within CRM permissions and authorized records.</small>
            </div>
            <AIChatPreview />
          </div>
        </section>

        <section className="support-section" id="features" data-reveal><div className="landing-container wa-layout"><div className="wa-copy"><span className="section-kicker">WHATSAPP CAMPAIGNS</span><h2>Stay close to every<br /><em>conversation.</em></h2><p>Create and send WhatsApp campaigns, follow up automatically, and keep every customer conversation in one place — from first message to closed deal.</p><div className="hero-actions"><Link className="primary-cta" to="/signup">Start free <IconArrowRight size={18} /></Link><a className="secondary-cta" href="#how-it-works"><i><IconPlayerPlayFilled size={14} /></i>See how it works</a></div></div><WhatsAppCampaignPreview /><div className="wa-benefits">{[[IconSearch,"Templates","Use approved WhatsApp business templates."],[IconUsers,"Personalization","Add custom fields like name, company and more."],[IconMessageCircle,"Replies","View and respond to customer replies in the CRM."],[IconCalendarCheck,"Follow-ups","Set automatic follow-ups and never miss a conversation."]].map(([Icon,title,text]) => <article key={title}><i><Icon size={22} /></i><span><b>{title}</b><small>{text}</small></span></article>)}</div></div></section>

        <section className="how-section" id="how-it-works" data-reveal>
          <div className="landing-container how-layout">
            <div className="how-heading"><span className="section-kicker">HOW IT WORKS</span><h2>From workspace<br />to real results<br /><em>in three steps.</em></h2><p>Get your team set up, bring in your leads, and let AI help you move conversations forward — all in one place.</p></div>
            <ol>
              <li><span>01</span><div className="step-visual workspace"><Brand /><strong>Create Workspace</strong><label>Company name<i>Sharma Tech</i></label><label>Industry<i>Technology</i></label><button>Create Workspace</button></div><div><h3>Create your workspace</h3><p>Sign up with Google and set up your company workspace in minutes. Invite your team and get everyone on the same page.</p></div></li>
              <li><span>02</span><div className="step-visual leads"><Brand /><strong>Lead Pipeline</strong><div><i>Priya Sharma</i><i>Amit Verma</i><i>Neha Kapoor</i><i>Kavita Desai</i></div></div><div><h3>Capture and organize leads</h3><p>Bring in leads from your website, WhatsApp campaigns or add them manually. Keep all your leads, contacts and conversations organized in one place.</p></div></li>
              <li><span>03</span><div className="step-visual chat"><b><IconMessageCircle size={16} /> AI Chatbot</b><p>Hi, I'm interested in your product. Can you share the next steps?</p><p>Sure! Here’s a quick overview and I can also schedule a demo for you.</p></div><div><h3>Act with AI and follow-ups</h3><p>Use the AI assistant to answer questions, share information and move leads forward. Track follow-ups and never miss an opportunity.</p></div></li>
            </ol>
          </div>
        </section>

        <section className="final-cta-section" id="pricing" data-reveal>
          <div className="landing-container final-cta">
            <GoldenFlowLines className="cta-gold-lines" />
            <div className="cta-grid-lines" />
            <div className="cta-product-preview" aria-hidden="true"><div className="mock-browser"><i /><i /><i /></div><div className="window-topbar"><Brand /><div className="mock-search"><IconSearch size={10} /> Search leads, contacts or companies...</div><span className="mock-avatar">JD</span></div><div className="cta-preview-shell"><aside><span><IconLayoutDashboard size={11} />Dashboard</span><span className="active"><IconUsers size={11} />Leads</span><span><IconSend size={11} />Campaigns</span><span><IconMessageCircle size={11} />Chat</span><span><IconChartBar size={11} />Reports</span></aside><main><header><strong>Lead Pipeline</strong><small>All Leads</small></header><div>{["New","Contacted","Qualified","Won"].map((stage, index) => <section key={stage}><b>{stage}</b><span>{["Priya Sharma","Amit Verma","Sunil Patil","Anjali Gupta"][index]}</span><span>{["Rohan Sen","Kavita Desai","Vikram Mehta","Meera Joshi"][index]}</span></section>)}</div></main></div></div>
            <h2>Ready to make<br /><em>every lead count?</em></h2>
            <p>Set up your workspace, capture leads and let AI help you turn conversations into customers.</p>
            <div><Link className="primary-cta light-button" to="/signup">Sign Up Free <IconArrowRight size={18} /></Link><a className="cta-login" href={RAZORPAY_PAYMENT_PAGE_URL} target="_blank" rel="noopener noreferrer">Pay securely <IconChevronRight size={17} /></a><Link className="cta-login" to="/login">Login <IconChevronRight size={17} /></Link></div>
          </div>
        </section>
      </main>

      <footer className="landing-footer">
        <div className="landing-container footer-grid">
          <div className="footer-intro"><Brand footer /><p>One intelligent workspace for every lead, conversation, campaign and follow-up.</p><span><i />All systems operational</span></div>
          <div className="footer-column"><strong>Product</strong><a href="#pipeline">Visual pipeline</a><a href="#ai">AI assistant</a><a href="#features">WhatsApp campaigns</a></div>
          <div className="footer-column"><strong>Explore</strong><a href="#how-it-works">How it works</a><a href="#pricing">Get started</a><Link to="/support">Support</Link></div>
          <div className="footer-column"><strong>Account</strong><Link to="/login">Log in</Link><Link to="/signup">Create workspace</Link><Link to="/account/verify">Verify email</Link></div>
          <div className="footer-bottom"><small>© {new Date().getFullYear()} DigiDARA Technologies. All rights reserved.</small><nav aria-label="Legal navigation"><Link to="/privacy">Privacy</Link><Link to="/terms">Terms</Link><a href="#top">Back to top ↑</a></nav></div>
        </div>
      </footer>
    </div>
  );
}
