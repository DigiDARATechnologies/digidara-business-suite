import { useEffect, useState } from "react";
import {
  ArrowRight, BarChart3, CheckCircle2, Clock, FileAudio, Globe, Headphones, Heart, Languages, MessageSquare, PhoneCall,
  ShieldCheck, Sparkles, Target, TrendingUp, Upload,
} from "lucide-react";
import { CtaBand, INDUSTRIES, Layout, SectionHead, go, href } from "./site";
import { Faq, PricingCards } from "./pages";
import { FAQS } from "./content";

const pains = [
  { icon: <Clock size={22} />, title: "The lead that went cold", body: "Someone asked about your service at 9 PM. By the time you called back, they had already spoken to someone else." },
  { icon: <Heart size={22} />, title: "Evenings lost to dialling", body: "Your best people became full-time callers. They joined to build relationships, not to repeat the same opening line fifty times." },
  { icon: <Languages size={22} />, title: "Customers who want their own language", body: "A warm “வணக்கம்” builds trust in seconds. Most tools only speak to your customers in a language that is not theirs." },
];

const steps = [
  { icon: <Upload size={20} />, title: "Bring your leads", body: "Paste phone numbers or upload a sheet. That is the whole setup." },
  { icon: <Target size={20} />, title: "Tell it your goal", body: "Book a demo, collect feedback or follow up on a quote — in your own words." },
  { icon: <PhoneCall size={20} />, title: "It makes the calls", body: "Your AI agent dials each number and holds a natural two-way conversation." },
  { icon: <TrendingUp size={20} />, title: "You talk to the warm ones", body: "Every call is scored and summarised, so your team only speaks to people who are interested." },
];

const features = [
  { icon: <Headphones size={20} />, title: "Calls real phone numbers", body: "Not a chatbot. It dials real mobile and landline numbers through a professional phone network, just like a human agent.", tone: "blue" },
  { icon: <ShieldCheck size={20} />, title: "Never calls the wrong person", body: "Every number is checked against your do-not-call list before dialling, so campaigns stay respectful and compliant.", tone: "green" },
  { icon: <TrendingUp size={20} />, title: "Scores every conversation", body: "After each call the AI rates interest from 0–100, tags intent and saves a full summary ready for your team.", tone: "amber" },
  { icon: <BarChart3 size={20} />, title: "Live campaign dashboard", body: "See who was called, what was said, conversion rates and estimated costs — updated as calls happen.", tone: "violet" },
  { icon: <MessageSquare size={20} />, title: "Your script, your knowledge", body: "Upload product details, FAQs or pricing. The AI uses them on every call so it always speaks accurately.", tone: "rose" },
  { icon: <Globe size={20} />, title: "English and Tamil, naturally", body: "Both sound warm and local — not translated, not robotic. Customers feel heard in the language they think in.", tone: "teal" },
];

const strip = [
  { icon: <Globe size={20} />, b: "English & Tamil", s: "Natural conversations" },
  { icon: <TrendingUp size={20} />, b: "0–100 score", s: "After every call" },
  { icon: <ShieldCheck size={20} />, b: "Do-not-call checks", s: "Before every dial" },
  { icon: <Clock size={20} />, b: "Live in a day", s: "No technical set-up" },
];

const convo = {
  en: [
    { s: "ai", t: "Hi, this is Anita from BizDARA. Is this a good time to talk?" },
    { s: "user", t: "Yes, go ahead." },
    { s: "ai", t: "Thanks! You asked about our service yesterday — I'll keep this brief." },
  ],
  ta: [
    { s: "ai", t: "வணக்கம்! நான் BizDARA-விலிருந்து பேசுகிறேன். இப்போது பேச முடியுமா?" },
    { s: "user", t: "சொல்லுங்கள்." },
    { s: "ai", t: "நன்றி! நீங்கள் நேற்று கேட்ட சேவை பற்றி சுருக்கமாகச் சொல்கிறேன்." },
  ],
} as const;

const sample = [
  { n: "Priya R.", o: "Interested", s: 92, tone: "hot" },
  { n: "Karthik S.", o: "Callback requested", s: 74, tone: "warm" },
  { n: "Meena L.", o: "Interested", s: 88, tone: "hot" },
  { n: "Arun V.", o: "Not interested", s: 21, tone: "cold" },
  { n: "Divya M.", o: "Asked to call later", s: 58, tone: "warm" },
];

export function LandingPage() {
  const [lang, setLang] = useState<"en" | "ta">("en");
  useEffect(() => { localStorage.removeItem("digidara-voice-intro-theme"); }, []);

  return (
    <Layout>
      {/* HERO */}
      <section className="vx-hero">
        <div className="vx-wrap vx-hero-grid">
          <div className="vx-hero-copy">
            <span className="vx-pill"><i /> Now live in English &amp; Tamil</span>
            <h1>Every lead deserves a call back. <em>Tonight, they’ll get one.</em></h1>
            <p className="vx-lead">
              You started your business to serve people, not to chase phone numbers until midnight.
              BizDARA Voice AI calls your leads, talks to them like a person, and hands you only
              the ones who are ready to say yes.
            </p>
            <div className="vx-cta-row">
              <button className="vx-btn vx-btn-primary vx-btn-lg" onClick={() => go("/login")}>Start for free <ArrowRight size={18} /></button>
              <a className="vx-btn vx-btn-outline vx-btn-lg" href={href("how-it-works")}>See how it works</a>
            </div>
            <ul className="vx-ticks">
              <li><CheckCircle2 size={16} /> No credit card needed</li>
              <li><CheckCircle2 size={16} /> Live in under a day</li>
              <li><CheckCircle2 size={16} /> English &amp; Tamil</li>
            </ul>
          </div>

          <div className="vx-hero-visual" aria-label="Sample AI sales call">
            <div className="vx-call">
              <div className="vx-call-top"><span className="vx-live"><i /> Live call</span><span>Sample · English</span></div>
              <div className="vx-agent">
                <div className="vx-avatar"><PhoneCall size={22} /></div>
                <div><b>AI Sales Agent</b><small>Outbound follow-up</small></div>
                <div className="vx-wave" aria-hidden="true">{Array.from({ length: 9 }).map((_, i) => <span key={i} style={{ animationDelay: `${i * 0.12}s` }} />)}</div>
              </div>
              <div className="vx-chat">{convo.en.map((m, i) => <div key={i} className={`vx-bub ${m.s}`}>{m.t}</div>)}</div>
              <div className="vx-score">
                <div><small>Interest score</small><b>92<span>/100</span></b></div>
                <div className="vx-bar"><i style={{ width: "92%" }} /></div>
              </div>
            </div>
            <div className="vx-float vx-float-a"><CheckCircle2 size={16} /> Summary saved</div>
            <div className="vx-float vx-float-b"><Sparkles size={16} /> Demo booked · Thu 4 PM</div>
          </div>
        </div>
      </section>

      {/* STRIP */}
      <section className="vx-strip-sec">
        <div className="vx-wrap vx-strip">
          {strip.map((x) => <div key={x.b}><span className="vx-ico">{x.icon}</span><div><b>{x.b}</b><small>{x.s}</small></div></div>)}
        </div>
      </section>

      {/* PAIN */}
      <section className="vx-sec vx-soft">
        <div className="vx-wrap">
          <SectionHead kicker="Sound familiar?" title={<>Behind every unreturned call is a <em>real person</em> waiting.</>} sub="We built Voice AI after watching good businesses lose good customers to nothing more than time." />
          <div className="vx-grid3">
            {pains.map((p, i) => (
              <article key={p.title} className="vx-card vx-reveal" style={{ transitionDelay: `${i * 80}ms` }}>
                <span className="vx-ico vx-ico-warm">{p.icon}</span><h3>{p.title}</h3><p>{p.body}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* HOW */}
      <section className="vx-sec" id="how">
        <div className="vx-wrap">
          <SectionHead kicker="How it works" title={<>From a list of numbers to <em>real conversations</em> — tonight.</>} sub="Four simple steps. No technical setup, no new habits for your team." />
          <ol className="vx-steps">
            {steps.map((s, i) => (
              <li key={s.title} className="vx-step vx-reveal" style={{ transitionDelay: `${i * 80}ms` }}>
                <span className="vx-num">{i + 1}</span><span className="vx-ico">{s.icon}</span><h3>{s.title}</h3><p>{s.body}</p>
              </li>
            ))}
          </ol>
          <p className="vx-more-row"><a className="vx-more" href={href("how-it-works")}>See the full walkthrough <ArrowRight size={16} /></a></p>
        </div>
      </section>

      {/* MORNING STORY */}
      <section className="vx-sec vx-story">
        <div className="vx-wrap vx-story-in vx-reveal">
          <span className="vx-kicker vx-kicker-w">Picture tomorrow morning</span>
          <h2>You sleep. Your leads get a <em>warm, human call.</em></h2>
          <p>
            You open your dashboard with your first coffee. Every conversation is already summarised and scored.
            The curious ones, the ready ones, the “call me next week” ones — all sorted. Your team skips the cold
            dialling and starts the day talking only to people who want to talk.
          </p>
          <button className="vx-btn vx-btn-white vx-btn-lg" onClick={() => go("/login")}>Launch my first campaign <ArrowRight size={18} /></button>
        </div>
      </section>

      {/* DASHBOARD PREVIEW */}
      <section className="vx-sec" id="dashboard">
        <div className="vx-wrap vx-lang">
          <div className="vx-lang-copy vx-reveal">
            <span className="vx-kicker">Campaign dashboard</span>
            <h2>Know who to call first — <em>before your coffee cools.</em></h2>
            <p>Every call is scored, summarised and recorded. Sort by interest, read the summary, listen to the call and pick up where the AI left off.</p>
            <ul className="vx-bullets">
              <li><CheckCircle2 size={20} />Interest score from 0 to 100 on every call</li>
              <li><CheckCircle2 size={20} />Recording, transcript and short summary</li>
              <li><CheckCircle2 size={20} />Callback requests flagged for your team</li>
            </ul>
            <a className="vx-more" href={href("features")}>Explore all features <ArrowRight size={16} /></a>
          </div>
          <div className="vx-dash vx-reveal" aria-label="Sample campaign dashboard">
            <div className="vx-dash-top"><b>Admissions follow-up</b><span className="vx-live"><i /> Running</span></div>
            <div className="vx-dash-stats">
              <div><small>Called</small><b>248</b></div><div><small>Interested</small><b>61</b></div><div><small>Callbacks</small><b>29</b></div>
            </div>
            <div className="vx-dash-rows">
              {sample.map((r) => (
                <div key={r.n} className="vx-dash-row">
                  <span className="vx-av">{r.n[0]}</span>
                  <div><b>{r.n}</b><small>{r.o}</small></div>
                  <span className={`vx-chip vx-chip-${r.tone}`}>{r.s}</span>
                  <FileAudio size={16} />
                </div>
              ))}
            </div>
            <small className="vx-dash-note">Sample data for illustration</small>
          </div>
        </div>
      </section>

      {/* FEATURES */}
      <section className="vx-sec vx-soft" id="features">
        <div className="vx-wrap">
          <SectionHead kicker="Features" title={<>Everything a great caller does — <em>without the burnout.</em></>} />
          <div className="vx-grid3">
            {features.map((f, i) => (
              <article key={f.title} className="vx-card vx-reveal" style={{ transitionDelay: `${(i % 3) * 80}ms` }}>
                <span className={`vx-ico vx-tone-${f.tone}`}>{f.icon}</span><h3>{f.title}</h3><p>{f.body}</p>
              </article>
            ))}
          </div>
          <p className="vx-more-row"><a className="vx-more" href={href("features")}>See every feature <ArrowRight size={16} /></a></p>
        </div>
      </section>

      {/* LANGUAGES */}
      <section className="vx-sec" id="languages">
        <div className="vx-wrap vx-lang">
          <div className="vx-lang-copy vx-reveal">
            <span className="vx-kicker">English &amp; Tamil</span>
            <h2>Speak to every customer in the language they <em>feel at home in.</em></h2>
            <p>People trust voices that sound like theirs. Switch between English and Tamil and hear how the AI opens a call — warm, local and never robotic.</p>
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

      {/* USE CASES */}
      <section className="vx-sec vx-soft" id="use-cases">
        <div className="vx-wrap">
          <SectionHead kicker="Customers" title={<>Built for <em>every kind of business</em> that makes calls.</>} />
          <div className="vx-grid3">
            {INDUSTRIES.map((c, i) => (
              <a key={c.id} href={href(`use-cases/${c.id}`)} className="vx-card vx-uc vx-reveal" style={{ transitionDelay: `${(i % 3) * 80}ms`, "--t": c.tint } as React.CSSProperties}>
                <span className="vx-ico vx-ico-t">{c.icon}</span><h3>{c.name}</h3><p>{c.short}.</p>
                <span className="vx-more">Learn more <ArrowRight size={16} /></span>
              </a>
            ))}
          </div>
        </div>
      </section>

      {/* PRICING */}
      <section className="vx-sec" id="pricing">
        <div className="vx-wrap">
          <SectionHead kicker="Pricing" title={<>Start free. <em>Pay as your calls grow.</em></>} sub="No set-up fees. Add minutes or a dedicated number whenever you need." />
          <PricingCards compact />
          <p className="vx-more-row"><a className="vx-more" href={href("pricing")}>Compare plans in detail <ArrowRight size={16} /></a></p>
        </div>
      </section>

      {/* TRUST */}
      <section className="vx-sec vx-soft">
        <div className="vx-wrap">
          <SectionHead kicker="Trust" title={<>Built for controlled, <em>reviewable</em> customer outreach.</>} />
          <div className="vx-grid3">
            {[
              { icon: <Sparkles size={22} />, t: "It says it is an AI", d: "The assistant identifies itself as an AI voice assistant in its greeting." },
              { icon: <FileAudio size={22} />, t: "Every call can be reviewed", d: "Recordings, transcripts and summaries let your team check what was said." },
              { icon: <ShieldCheck size={22} />, t: "Opt-outs are respected", d: "Do-not-call numbers are skipped before dialling and requests are recorded." },
            ].map((x, i) => <article key={x.t} className="vx-card vx-reveal" style={{ transitionDelay: `${i * 80}ms` }}><span className="vx-ico">{x.icon}</span><h3>{x.t}</h3><p>{x.d}</p></article>)}
          </div>
          <p className="vx-more-row"><a className="vx-more" href={href("security")}>Security &amp; data <ArrowRight size={16} /></a></p>
        </div>
      </section>

      {/* FAQ */}
      <section className="vx-sec" id="faq">
        <div className="vx-wrap vx-faq-wrap">
          <SectionHead kicker="FAQ" title={<>Questions people ask <em>before they start.</em></>} />
          <Faq items={FAQS.slice(0, 5)} />
          <p className="vx-more-row"><a className="vx-more" href={href("help")}>Visit the help centre <ArrowRight size={16} /></a></p>
        </div>
      </section>

      <CtaBand />
    </Layout>
  );
}
