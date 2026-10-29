import {
  IconArrowRight, IconBell, IconBrandWhatsapp, IconCalendarCheck, IconChartBar, IconCheck, IconChevronRight, IconClock,
  IconHeart, IconMessageCircle, IconNotebook, IconRobot, IconShieldCheck, IconSparkles, IconTargetArrow, IconTrendingUp,
  IconTrophy, IconUsers, IconBolt,
} from "@tabler/icons-react";
import { RAZORPAY_PAYMENT_PAGE_URL } from "../paymentPage.js";
import { CtaBand, INDUSTRIES, Layout, SectionHead, appLink, href } from "../site.jsx";
import { Faq, PricingCards } from "../pages.jsx";
import { FAQS } from "../content.js";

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

const strip = [
  { icon: <IconBolt size={22} />, b: "7-day free trial", s: "Every Platinum feature" },
  { icon: <IconBrandWhatsapp size={22} />, b: "WhatsApp built in", s: "Personal and bulk messages" },
  { icon: <IconRobot size={22} />, b: "AI assistant", s: "Ask your CRM anything" },
  { icon: <IconShieldCheck size={22} />, b: "Your data, your rules", s: "Role-based access" },
];

const asks = ["Who needs a follow-up today?", "Summarize my pipeline.", "Show overdue tasks."];

const board = [
  { stage: "New", tone: "blue", cards: [["Priya S.", "Website enquiry"], ["Ravi K.", "WhatsApp"]] },
  { stage: "Qualified", tone: "violet", cards: [["Anita M.", "Demo on Thu"], ["Dev Studio", "Proposal sent"]] },
  { stage: "Won", tone: "green", cards: [["Maya Studios", "Signed 🎉"]] },
];

export default function Landing() {
  return (
    <Layout>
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
              <a className="cx-btn cx-btn-primary cx-btn-lg" href={appLink("/signup")}>Start free <IconArrowRight size={18} /></a>
              <a className="cx-btn cx-btn-outline cx-btn-lg" href={href("how-it-works")}>See how it works</a>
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

      {/* STRIP */}
      <section className="cx-strip-sec">
        <div className="cx-wrap cx-strip">
          {strip.map((x) => <div key={x.b}><span className="cx-ico cx-t-blue">{x.icon}</span><div><b>{x.b}</b><small>{x.s}</small></div></div>)}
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
          <p className="cx-more-row"><a className="cx-more" href={href("features")}>See every feature <IconArrowRight size={16} /></a></p>
        </div>
      </section>

      {/* PIPELINE PREVIEW */}
      <section className="cx-sec cx-soft" id="pipeline-preview">
        <div className="cx-wrap cx-lang">
          <div data-reveal>
            <span className="cx-kicker">Your pipeline</span>
            <h2>See every opportunity — <em>and what to do next.</em></h2>
            <p className="cx-side-p">Drag a lead from one stage to the next and your whole team stays in sync. Reminders make sure the next step never gets forgotten.</p>
            <ul className="cx-bullets">
              <li><IconCheck size={20} />Stages from New to Won, Lost and Closed</li>
              <li><IconCheck size={20} />Follow-up tasks with due dates</li>
              <li><IconCheck size={20} />Reports on sources, conversion and loss reasons</li>
            </ul>
          </div>
          <div className="cx-board" data-reveal aria-label="Sample pipeline board">
            {board.map((col) => (
              <div key={col.stage} className="cx-col">
                <div className="cx-col-h"><span className={`cx-dot cx-t-${col.tone}`} /><b>{col.stage}</b><small>{col.cards.length}</small></div>
                {col.cards.map(([n, s]) => <div key={n} className="cx-lead-card"><b>{n}</b><small>{s}</small></div>)}
              </div>
            ))}
            <small className="cx-board-note">Sample data for illustration</small>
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
          <p className="cx-more-row"><a className="cx-more" href={href("how-it-works")}>See the full walkthrough <IconArrowRight size={16} /></a></p>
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

      {/* USE CASES */}
      <section className="cx-sec" id="use-cases">
        <div className="cx-wrap">
          <SectionHead kicker="Customers" title={<>Built for <em>every kind of business.</em></>} />
          <div className="cx-grid3">
            {INDUSTRIES.map((c, i) => (
              <a key={c.id} href={href(`use-cases/${c.id}`)} className="cx-card cx-uc" data-reveal style={{ transitionDelay: `${(i % 3) * 80}ms`, "--t": c.tint }}>
                <span className="cx-ico cx-ico-t">{c.icon}</span><h3>{c.name}</h3><p>{c.short}.</p>
                <span className="cx-more">Learn more <IconArrowRight size={16} /></span>
              </a>
            ))}
          </div>
        </div>
      </section>

      {/* PRICING */}
      <section className="cx-sec cx-soft" id="pricing">
        <div className="cx-wrap">
          <SectionHead kicker="Pricing" title={<>Start free for 7 days. <em>Pay per user.</em></>} sub="Every trial includes all Platinum features. Prices exclude 18% GST." />
          <PricingCards compact />
          <p className="cx-more-row">
            <a className="cx-more" href={href("pricing")}>Compare plans in detail <IconArrowRight size={16} /></a>
            <a className="cx-more cx-more-alt" href={RAZORPAY_PAYMENT_PAGE_URL} target="_blank" rel="noopener noreferrer">Pay securely <IconChevronRight size={16} /></a>
          </p>
        </div>
      </section>

      {/* FAQ */}
      <section className="cx-sec" id="faq">
        <div className="cx-wrap cx-faq-wrap">
          <SectionHead kicker="FAQ" title={<>Questions people ask <em>before they start.</em></>} />
          <Faq items={FAQS.slice(0, 5)} />
          <p className="cx-more-row"><a className="cx-more" href={href("help")}>Visit the help centre <IconArrowRight size={16} /></a></p>
        </div>
      </section>

      <CtaBand />
    </Layout>
  );
}
