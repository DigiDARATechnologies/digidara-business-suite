import { useEffect, useState } from "react";
import {
  ArrowRight, BarChart3, CheckCircle2, ChevronDown, Clock, Globe, Headphones, Heart,
  Languages, MessageSquare, PhoneCall, ShieldCheck, Sparkles, Target, TrendingUp, Upload,
} from "lucide-react";
import SuiteNav from "../../shared/SuiteNav.jsx";
import "./LandingPage.css";

const APP_URL = import.meta.env.VITE_VOICE_APP_URL || "https://voiceai.bizdara.com";
const go = (path: string) => window.location.assign(`${APP_URL}${path}`);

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

const faqs = [
  { q: "Does it make real phone calls, or is it just a chatbot?", a: "It makes real phone calls to actual mobile and landline numbers. The AI speaks, listens and has a full two-way conversation — just like a human agent would." },
  { q: "Which languages does it support?", a: "English and Tamil are fully supported. Both sound natural — we have put careful effort into making Tamil feel local and warm, not translated or robotic." },
  { q: "How do I make sure it doesn't bother people on do-not-call lists?", a: "Before every single call, the system automatically checks whether that number is on your no-call list. If it is, the number is skipped — no manual work needed." },
  { q: "Can I give it a script or tell it about my product?", a: "Yes. Write the campaign goal and upload product information, FAQs or pricing documents. The AI reads those and uses them naturally during calls." },
  { q: "How quickly can I get started?", a: "Create a workspace, upload your lead list and launch your first campaign within a day. No complex technical setup required." },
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

export function LandingPage() {
  const [faq, setFaq] = useState<number | null>(0);
  const [lang, setLang] = useState<"en" | "ta">("en");

  useEffect(() => {
    document.documentElement.dataset.theme = "light";
    localStorage.removeItem("digidara-voice-intro-theme");
  }, []);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const els = Array.from(document.querySelectorAll(".vx-reveal"));
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } });
    }, { threshold: 0.12 });
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);

  return (
    <div className="vx">
      <SuiteNav
        logo="/voiceai/bizdara-logo-light.png"
        product={{
          name: "Voice AI",
          icon: <PhoneCall size={20} />,
          links: [["How it works", "#how"], ["Features", "#features"], ["Languages", "#languages"], ["FAQ", "#faq"]],
          signIn: ["Sign in", `${APP_URL}/login`],
          cta: ["Get started", `${APP_URL}/login`],
        }}
      />

      <main id="top">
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
                <a className="vx-btn vx-btn-outline vx-btn-lg" href="#how">See how it works</a>
              </div>
              <ul className="vx-ticks">
                <li><CheckCircle2 size={16} /> No credit card needed</li>
                <li><CheckCircle2 size={16} /> Live in under a day</li>
                <li><CheckCircle2 size={16} /> English &amp; Tamil</li>
              </ul>
            </div>

            <div className="vx-hero-visual" aria-label="Sample AI sales call">
              <div className="vx-call">
                <div className="vx-call-top">
                  <span className="vx-live"><i /> Live call</span>
                  <span>Sample · English</span>
                </div>
                <div className="vx-agent">
                  <div className="vx-avatar"><PhoneCall size={22} /></div>
                  <div>
                    <b>AI Sales Agent</b>
                    <small>Outbound follow-up</small>
                  </div>
                  <div className="vx-wave" aria-hidden="true">
                    {Array.from({ length: 9 }).map((_, i) => <span key={i} style={{ animationDelay: `${i * 0.12}s` }} />)}
                  </div>
                </div>
                <div className="vx-chat">
                  {convo.en.map((m, i) => <div key={i} className={`vx-bub ${m.s}`}>{m.t}</div>)}
                </div>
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

        {/* PAIN */}
        <section className="vx-sec vx-soft">
          <div className="vx-wrap">
            <div className="vx-head vx-reveal">
              <span className="vx-kicker">Sound familiar?</span>
              <h2>Behind every unreturned call is a <em>real person</em> waiting.</h2>
              <p>We built Voice AI after watching good businesses lose good customers to nothing more than time.</p>
            </div>
            <div className="vx-grid3">
              {pains.map((p, i) => (
                <article key={p.title} className="vx-card vx-reveal" style={{ transitionDelay: `${i * 80}ms` }}>
                  <span className="vx-ico vx-ico-warm">{p.icon}</span>
                  <h3>{p.title}</h3>
                  <p>{p.body}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* HOW */}
        <section className="vx-sec" id="how">
          <div className="vx-wrap">
            <div className="vx-head vx-reveal">
              <span className="vx-kicker">How it works</span>
              <h2>From a list of numbers to <em>real conversations</em> — tonight.</h2>
              <p>Four simple steps. No technical setup, no new habits for your team.</p>
            </div>
            <ol className="vx-steps">
              {steps.map((s, i) => (
                <li key={s.title} className="vx-step vx-reveal" style={{ transitionDelay: `${i * 80}ms` }}>
                  <span className="vx-num">{i + 1}</span>
                  <span className="vx-ico">{s.icon}</span>
                  <h3>{s.title}</h3>
                  <p>{s.body}</p>
                </li>
              ))}
            </ol>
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

        {/* FEATURES */}
        <section className="vx-sec" id="features">
          <div className="vx-wrap">
            <div className="vx-head vx-reveal">
              <span className="vx-kicker">Features</span>
              <h2>Everything a great caller does — <em>without the burnout.</em></h2>
            </div>
            <div className="vx-grid3">
              {features.map((f, i) => (
                <article key={f.title} className="vx-card vx-reveal" style={{ transitionDelay: `${(i % 3) * 80}ms` }}>
                  <span className={`vx-ico vx-tone-${f.tone}`}>{f.icon}</span>
                  <h3>{f.title}</h3>
                  <p>{f.body}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* LANGUAGES */}
        <section className="vx-sec vx-soft" id="languages">
          <div className="vx-wrap vx-lang">
            <div className="vx-lang-copy vx-reveal">
              <span className="vx-kicker">English &amp; Tamil</span>
              <h2>Speak to every customer in the language they <em>feel at home in.</em></h2>
              <p>
                People trust voices that sound like theirs. Switch between English and Tamil and hear how the AI
                opens a call — warm, local and never robotic.
              </p>
              <div className="vx-tabs" role="tablist">
                <button role="tab" aria-selected={lang === "en"} className={lang === "en" ? "on" : ""} onClick={() => setLang("en")}>English</button>
                <button role="tab" aria-selected={lang === "ta"} className={lang === "ta" ? "on" : ""} onClick={() => setLang("ta")}>தமிழ்</button>
              </div>
            </div>
            <div className="vx-lang-card vx-reveal">
              <div className="vx-call-top"><span className="vx-live"><i /> Sample call</span><span>{lang === "en" ? "English" : "தமிழ்"}</span></div>
              <div className="vx-chat" key={lang}>
                {convo[lang].map((m, i) => <div key={i} className={`vx-bub ${m.s}`} style={{ animationDelay: `${i * 0.15}s` }}>{m.t}</div>)}
              </div>
            </div>
          </div>
        </section>

        {/* FAQ */}
        <section className="vx-sec" id="faq">
          <div className="vx-wrap vx-faq-wrap">
            <div className="vx-head vx-reveal">
              <span className="vx-kicker">FAQ</span>
              <h2>Questions people ask <em>before they start.</em></h2>
            </div>
            <div className="vx-faq">
              {faqs.map((f, i) => (
                <div key={f.q} className={`vx-faq-item ${faq === i ? "open" : ""}`}>
                  <button onClick={() => setFaq(faq === i ? null : i)} aria-expanded={faq === i}>
                    <span>{f.q}</span><ChevronDown size={18} />
                  </button>
                  <div className="vx-faq-a"><p>{f.a}</p></div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* FINAL CTA */}
        <section className="vx-sec vx-final-sec">
          <div className="vx-wrap">
            <div className="vx-final vx-reveal">
              <h2>Your next customer is waiting for a call.</h2>
              <p>Set up in a day. Let your AI agent make the first move while you focus on the people who matter.</p>
              <div className="vx-cta-row vx-center">
                <button className="vx-btn vx-btn-white vx-btn-lg" onClick={() => go("/login")}>Start for free <ArrowRight size={18} /></button>
                <button className="vx-btn vx-btn-line vx-btn-lg" onClick={() => go("/login")}>Sign in to Console</button>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="vx-foot">
        <div className="vx-wrap vx-foot-in">
          <a href="#top" className="vx-logo"><img src="/voiceai/bizdara-logo-light.png" alt="BizDARA" /><span>Voice AI</span></a>
          <nav aria-label="Footer">
            <a href="#how">How it works</a>
            <a href="#features">Features</a>
            <a href="#faq">FAQ</a>
            <a href={`${APP_URL}/login`}>Sign in</a>
          </nav>
          <small>© {new Date().getFullYear()} BizDARA. All rights reserved.</small>
        </div>
      </footer>
    </div>
  );
}
