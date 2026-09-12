import React, { useState, useEffect, useRef, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import {
  Mic2, Sun, Moon, Phone, Shield, BarChart3, Globe,
  ArrowRight, CheckCircle2, ChevronDown, Headphones,
  TrendingUp, MessageSquare
} from "lucide-react";
import "./LandingPage.css";

const heroBubbles = [
  { s:"ai",   t:"Hi! Is this a good time to talk?" },
  { s:"user", t:"Yes! Go ahead." },
  { s:"ai",   t:"Great, I'll keep this brief…" },
];

const feats = [
  { icon:<Shield size={19}/>,       title:"Never calls the wrong person",   body:"Every number is automatically checked before dialling. Your campaigns stay compliant — always, without any manual work.", colorClass:"lp-feat-pink" },
  { icon:<TrendingUp size={19}/>,   title:"Scores every conversation",      body:"After each call the AI rates customer interest from 0–100, tags intent, and saves a full summary ready for your team.",   colorClass:"lp-feat-amber" },
  { icon:<Headphones size={19}/>,   title:"Calls real phone numbers",       body:"Not a chatbot. DigiDara dials real mobile and landline numbers through a professional phone network — just like any agent.", colorClass:"lp-feat-cyan" },
  { icon:<BarChart3 size={19}/>,    title:"Live campaign dashboard",        body:"Track every active campaign in real time — who was called, what was said, conversion rates, and estimated costs.",          colorClass:"lp-feat-purple" },
  { icon:<MessageSquare size={19}/>,title:"Custom scripts & knowledge",     body:"Upload your product details, FAQs, or pricing. The AI uses them during every call so it always speaks accurately.",         colorClass:"lp-feat-emerald" },
];

const testimonials = [
  { q:"We used to have 8 agents making follow-up calls. Now DigiDara handles it overnight and our team picks up only the warm leads in the morning.",  name:"Arun Krishnaswamy",  role:"Sales Head, Coimbatore FMCG",    emoji:"🧑‍💼", ringColor:"#ec4899", bg:"linear-gradient(135deg,rgba(236,72,153,.15),rgba(124,58,237,.08))" },
  { q:"The Tamil voice is genuinely impressive — our customers in Chennai don't realise they're talking to an AI until we tell them.",                 name:"Meena Subramaniam",  role:"Founder, Chennai Insurance Agency",emoji:"👩‍💼", ringColor:"#06b6d4", bg:"linear-gradient(135deg,rgba(6,182,212,.15),rgba(16,185,129,.08))" },
  { q:"Setup took less than a day. We plugged in our lead list and by morning had 300 conversations summarised and scored.",                            name:"Rajesh Iyer",        role:"Growth Lead, SaaS Startup",        emoji:"👨‍💻", ringColor:"#f59e0b", bg:"linear-gradient(135deg,rgba(245,158,11,.15),rgba(255,126,95,.08))" },
];

const faqs = [
  { q:"Does it make real phone calls, or is it just a chatbot?",             a:"It makes real phone calls to actual mobile and landline numbers. The AI speaks, listens, and has a full two-way conversation — just like a human agent would." },
  { q:"Which languages does it support?",                                    a:"English and Tamil are fully supported. Both sound natural — we've put careful effort into making Tamil especially feel local and warm, not translated or robotic." },
  { q:"How do I make sure it doesn't bother people on do-not-call lists?",  a:"Before every single call, the system automatically checks whether that number is on your no-call list. If it is, the number is skipped — no manual work needed." },
  { q:"Can I give it a script or tell it about my product?",                 a:"Yes. Write the campaign goal and upload product information, FAQs, or pricing documents. The AI reads those and uses them naturally during calls." },
  { q:"How quickly can I get started?",                                      a:"Create a workspace, upload your lead list, and launch your first campaign within a day. No complex technical setup required." },
];

/* ── Component ────────────────────────────────────────────────── */
export function LandingPage() {
  const navigate = useNavigate();
  const [dark, setDark]       = useState(() => localStorage.getItem("digidara-theme") === "dark");
  const [loggedIn, setLoggedIn] = useState(false);
  const [openFaq, setOpenFaq] = useState<number|null>(null);
  const [actLang, setActLang] = useState<"en"|"ta">("en");

  // Refs
  const phoneRef  = useRef<HTMLDivElement>(null);
  const visualRef = useRef<HTMLDivElement>(null);

  // Theme
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("digidara-theme", dark ? "dark" : "light");
  }, [dark]);

  // Auth
  useEffect(() => {
    const t = localStorage.getItem("digidara-token") || "";
    setLoggedIn(t.split(".").length === 3);
  }, []);

  // Bilingual tab cycle
  useEffect(() => {
    const id = setInterval(() => setActLang(l => l === "en" ? "ta" : "en"), 4000);
    return () => clearInterval(id);
  }, []);

  // 3D mouse tilt
  const onMouseMove = useCallback((e: MouseEvent) => {
    const wrap = phoneRef.current;
    const vis  = visualRef.current;
    if (!wrap || !vis) return;
    const r  = vis.getBoundingClientRect();
    const dx = (e.clientX - r.left  - r.width/2)  / (r.width/2);
    const dy = (e.clientY - r.top   - r.height/2) / (r.height/2);
    wrap.style.transform = `translate(-50%,-50%) rotateX(${-dy*15}deg) rotateY(${dx*15}deg) translateZ(0)`;
  }, []);

  const onMouseLeave = useCallback(() => {
    const wrap = phoneRef.current;
    if (!wrap) return;
    wrap.style.transition = "transform .7s cubic-bezier(.16,1,.3,1)";
    wrap.style.transform  = "translate(-50%,-50%) rotateX(0deg) rotateY(0deg) translateZ(0)";
    setTimeout(() => { if (wrap) wrap.style.transition = "transform .08s linear"; }, 750);
  }, []);

  useEffect(() => {
    const el = visualRef.current;
    if (!el) return;
    el.addEventListener("mousemove",  onMouseMove  as unknown as EventListener);
    el.addEventListener("mouseleave", onMouseLeave as unknown as EventListener);
    return () => {
      el.removeEventListener("mousemove",  onMouseMove  as unknown as EventListener);
      el.removeEventListener("mouseleave", onMouseLeave as unknown as EventListener);
    };
  }, [onMouseMove, onMouseLeave]);

  /* ── Render ─────────────────────────────────────────────────── */
  return (
    <div className="lp">

      {/* ══ NAV ══════════════════════════════════════════════════ */}
      <nav className="lp-nav" aria-label="Site navigation">
        <div className="lp-nav-inner">
          <div className="lp-logo">
            <img src="/Finalized Full - Logo.webp" alt="DigiDara AI" className="lp-nav-logo-img" />
          </div>
          <div className="lp-nav-links">
            <a href="#how"      className="lp-nl">How it works</a>
            <a href="#features" className="lp-nl">Features</a>
            <a href="#faq"      className="lp-nl">FAQ</a>
          </div>
          <div className="lp-nav-right">
            <button className="lp-icon-btn" onClick={() => setDark(!dark)} aria-label="Toggle theme">
              {dark ? <Sun size={14}/> : <Moon size={14}/>}
            </button>
            {loggedIn ? (
              <button className="lp-btn-sm-primary" onClick={() => navigate("/dashboard")}>
                Open Console <ArrowRight size={13}/>
              </button>
            ) : (
              <>
                <button className="lp-btn-sm-ghost" onClick={() => navigate("/login")}>Sign in</button>
                <button className="lp-btn-sm-primary" onClick={() => navigate("/login")}>
                  Get started <ArrowRight size={13}/>
                </button>
              </>
            )}
          </div>
        </div>
      </nav>

      {/* ══ HERO ═════════════════════════════════════════════════ */}
      <div className="lp-hero-stage">
        {/* Animated multi-color orbs */}
        <div className="lp-orb lp-orb-1"/>
        <div className="lp-orb lp-orb-2"/>
        <div className="lp-orb lp-orb-3"/>
        <div className="lp-orb lp-orb-4"/>
        <div className="lp-orb lp-orb-5"/>

        <div className="lp-hero-inner">
          {/* Left */}
          <div>
            <div className="lp-announce">
              <span className="lp-announce-txt">Now live in English &amp; Tamil</span>
              <span className="lp-announce-tag">New</span>
            </div>

            <h1 className="lp-h1">
              Your AI sales agent,<br/>
              <span className="lp-h1-grad">always calling.</span>
            </h1>

            <p className="lp-h1-sub">
              DigiDara calls your leads, holds real conversations in English or Tamil,
              scores their interest, and saves a full summary — so your team only
              speaks to people who are actually interested.
            </p>

            <div className="lp-hero-ctas">
              <button className="lp-cta-main" onClick={() => navigate("/login")}>
                Start for free <ArrowRight size={15}/>
              </button>
              <button className="lp-cta-sec" onClick={() => navigate("/login")}>
                Sign in to Console <ArrowRight size={13}/>
              </button>
            </div>

            <div className="lp-hero-proof">
              {["No credit card needed","Live in under a day","English & Tamil"].map(t => (
                <span className="lp-hproof-item" key={t}>
                  <CheckCircle2 size={13}/> {t}
                </span>
              ))}
            </div>
          </div>

          {/* Right — 3D visual */}
          <div className="lp-hero-visual" ref={visualRef} aria-hidden="true">
            {/* Orbital rings with multi-color glowing dots */}
            <div className="lp-ring lp-ring-1"><div className="lp-ring-dot lp-ring-dot-pink"/></div>
            <div className="lp-ring lp-ring-2"><div className="lp-ring-dot lp-ring-dot-cyan"/></div>
            <div className="lp-ring lp-ring-3"><div className="lp-ring-dot lp-ring-dot-amber"/></div>

            {/* Phone */}
            <div className="lp-phone-wrap" ref={phoneRef} style={{transformStyle:"preserve-3d"}}>
              <div className="lp-phone">
                <div className="lp-phone-screen">
                  <div className="lp-phone-sbar">
                    <span>DigiDara Agent</span>
                    <span className="lp-phone-live"><span className="lp-phone-livepulse"/>LIVE</span>
                  </div>
                  <div className="lp-phone-caller">
                    <div className="lp-caller-orb">🎙</div>
                    <div className="lp-caller-name">AI Sales Agent</div>
                    <div className="lp-caller-role">OUTBOUND · ENGLISH</div>
                  </div>
                  <div className="lp-phone-convo">
                    {heroBubbles.map((b,i) => (
                      <div key={i}
                        className={`lp-pb ${b.s==="ai"?"lp-pb-ai":"lp-pb-user"}`}
                        style={{animationDelay:`${i*.45}s`,opacity:0}}>
                        {b.t}
                      </div>
                    ))}
                  </div>
                  <div className="lp-phone-wave">
                    {Array.from({length:12}).map((_,i) => (
                      <div key={i} className="lp-wbar"
                        style={{height:`${6+Math.abs(Math.sin(i*.9))*12}px`, animationDelay:`${i*.1}s`}}/>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            {/* Floating stat cards */}
            <div className="lp-stat-card lp-stat-card-a">
              <div className="lp-sc-lbl">Calls made today</div>
              <div className="lp-sc-val">1,284</div>
              <div className="lp-sc-up">↑ 32% vs yesterday</div>
            </div>
            <div className="lp-stat-card lp-stat-card-b">
              <div className="lp-sc-lbl">Latest result</div>
              <div className="lp-sc-chips">
                <span className="lp-chip lp-chip-t">Interested</span>
                <span className="lp-chip lp-chip-v">Score 94</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ══ LOGOS BAND ═══════════════════════════════════════════ */}
      <div className="lp-band">
        <span className="lp-band-lbl">Powered by</span>
        <span className="lp-brand-pill lp-bp-purple">🟣 OpenAI Voice</span>
        <span className="lp-brand-pill lp-bp-cyan">📞 Plivo Telephony</span>
        <span className="lp-brand-pill lp-bp-pink">🛡 DNC Compliance</span>
        <span className="lp-brand-pill lp-bp-amber">🌐 English &amp; Tamil</span>
      </div>

      {/* ══ HOW IT WORKS ═════════════════════════════════════════ */}
      <div className="lp-section-alt" id="how">
        {/* Multi-color ambient background orbs */}
        <div className="lp-orb lp-orb-sec-1"/>
        <div className="lp-orb lp-orb-sec-2"/>

        <div className="lp-section">
          <div className="lp-sec-hd lp-center">
            <span className="lp-eyebrow lp-eyebrow-pink">How it works</span>
            <h2 className="lp-h2">From leads to conversations — <span className="lp-h2-grad-multi">on autopilot</span></h2>
            <p className="lp-lead">Four steps and your AI agent is making calls tonight.</p>
          </div>
          <div className="lp-steps">
            {[
              { n:"01", title:"Upload your leads",  desc:"Paste phone numbers or connect a spreadsheet. That's all the setup you need.", cubeClass:"lp-cube-pink" },
              { n:"02", title:"Set your goal",       desc:"Tell the AI what you want — book demos, collect feedback, or follow up on quotes.", cubeClass:"lp-cube-amber" },
              { n:"03", title:"AI makes the calls",  desc:"Your agent dials each number, holds a real conversation, and handles questions naturally.", cubeClass:"lp-cube-cyan" },
              { n:"04", title:"Review your results", desc:"Log in to see who's interested, read summaries, and pick up where the AI left off.", cubeClass:"lp-cube-indigo" },
            ].map(s => (
              <div className="lp-step" key={s.n}>
                <div className="lp-cube-wrap">
                  <div className={`lp-cube ${s.cubeClass}`}>
                    <div className="lp-cube-f">{s.n}</div>
                    <div className="lp-cube-r"/>
                    <div className="lp-cube-b2"/>
                  </div>
                </div>
                <div className="lp-step-title">{s.title}</div>
                <p className="lp-step-desc">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* ══ FEATURES ═════════════════════════════════════════════ */}
      <section id="features" className="lp-section lp-section-feats">
        <div className="lp-orb lp-orb-sec-3"/>
        <div className="lp-orb lp-orb-sec-4"/>

        <div className="lp-sec-hd lp-center">
          <span className="lp-eyebrow lp-eyebrow-cyan">Features</span>
          <h2 className="lp-h2">Everything you need to <span className="lp-h2-grad-spectrum">run calls at scale</span></h2>
          <p className="lp-lead">No technical know-how required. Plug in your leads and go.</p>
        </div>

        <div className="lp-feats">
          {/* Wide bilingual card */}
          <div className="lp-feat-wrap lp-feat-wide lp-feat-bilingual">
            <div className="lp-feat">
              <div className="lp-feat-wide-inner">
                <div>
                  <div className="lp-feat-icon-box lp-ibox-grad"><Globe size={19}/></div>
                  <h3 className="lp-feat-title">Speaks English &amp; Tamil — naturally</h3>
                  <p className="lp-feat-body">Your AI agent switches between English and Tamil without sounding translated or robotic. Customers in Chennai and customers in London both feel like they're talking to someone local.</p>
                </div>
                <div>
                  <div className="lp-lang-row">
                    <div className={`lp-lang-btn${actLang==="en"?" on":""}`}>English</div>
                    <div className={`lp-lang-btn${actLang==="ta"?" on":""}`}>தமிழ்</div>
                  </div>
                  <div className="lp-mini-chat">
                    {actLang==="en" ? (
                      <>
                        <div className="lp-mini-b ai">Hi! I'm calling from DigiDara — do you have 2 minutes?</div>
                        <div className="lp-mini-b user">Sure, go ahead!</div>
                        <div className="lp-mini-b ai">Wonderful! I just wanted to quickly check in about…</div>
                      </>
                    ) : (
                      <>
                        <div className="lp-mini-b ai">வணக்கம்! டிஜிதாரா-விலிருந்து பேசுகிறேன், கொஞ்சம் நேரமிருக்கா?</div>
                        <div className="lp-mini-b user">சரி, கேளுங்கள்!</div>
                        <div className="lp-mini-b ai">நன்றி! உங்களது அனுபவம் பற்றி கேட்க விரும்புகிறேன்…</div>
                      </>
                    )}
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Feature cards */}
          {feats.map((f,i) => (
            <div className={`lp-feat-wrap ${f.colorClass}`} key={i}>
              <div className="lp-feat">
                <div className="lp-feat-icon-box">{f.icon}</div>
                <h3 className="lp-feat-title">{f.title}</h3>
                <p className="lp-feat-body">{f.body}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ══ ORBIT SHOWCASE ═══════════════════════════════════════ */}
      <section className="lp-orbit-section">
        {/* Background orbs */}
        <div className="lp-orbit-bg-orb lp-orb-o1"/>
        <div className="lp-orbit-bg-orb lp-orb-o2"/>
        <div className="lp-orbit-bg-orb lp-orb-o3"/>

        <div className="lp-orbit-inner">
          {/* Text */}
          <div className="lp-orbit-text">
            <span className="lp-eyebrow lp-eyebrow-purple">Powered by AI</span>
            <h2 className="lp-h2">Your AI agent —<br/><span className="lp-h2-grad-spectrum">always in motion</span></h2>
            <p className="lp-lead" style={{maxWidth:440}}>
              DigiDara's AI core orchestrates real-time speech, CRM updates, compliance checks, and analytics — simultaneously, every call.
            </p>
            <div className="lp-orbit-stats">
              <div className="lp-orbit-stat"><span className="lp-orbit-stat-num lp-stat-pink">3x</span><span className="lp-orbit-stat-lab">Faster lead conversion</span></div>
              <div className="lp-orbit-stat"><span className="lp-orbit-stat-num lp-stat-cyan">99.9%</span><span className="lp-orbit-stat-lab">Uptime SLA</span></div>
              <div className="lp-orbit-stat"><span className="lp-orbit-stat-num lp-stat-amber">2s</span><span className="lp-orbit-stat-lab">Avg response time</span></div>
            </div>
          </div>

          {/* Orbit graphic */}
          <div className="lp-orbit-graphic">
            {/* Ring 1 — innermost */}
            <div className="lp-ring lp-ring-1">
              <div className="lp-sat lp-sat-top">
                <div className="lp-sat-icon lp-sat-purple"><Mic2 size={16}/></div>
              </div>
              <div className="lp-sat lp-sat-bot">
                <div className="lp-sat-icon lp-sat-pink"><Phone size={16}/></div>
              </div>
            </div>
            {/* Ring 2 */}
            <div className="lp-ring lp-ring-2">
              <div className="lp-sat lp-sat-top">
                <div className="lp-sat-icon lp-sat-cyan"><BarChart3 size={16}/></div>
              </div>
              <div className="lp-sat lp-sat-right">
                <div className="lp-sat-icon lp-sat-amber"><Shield size={16}/></div>
              </div>
              <div className="lp-sat lp-sat-bot">
                <div className="lp-sat-icon lp-sat-emerald"><TrendingUp size={16}/></div>
              </div>
            </div>
            {/* Ring 3 — outermost */}
            <div className="lp-ring lp-ring-3">
              <div className="lp-sat lp-sat-top">
                <div className="lp-sat-icon lp-sat-indigo"><Globe size={16}/></div>
              </div>
              <div className="lp-sat lp-sat-left">
                <div className="lp-sat-icon lp-sat-rose"><Headphones size={16}/></div>
              </div>
            </div>
            {/* Core */}
            <div className="lp-orbit-core">
              <div className="lp-orbit-core-pulse"/>
              <div className="lp-orbit-core-pulse lp-orbit-core-pulse-2"/>
              <div className="lp-orbit-core-inner">
                <img src="/Finalized Full - Logo.webp" alt="DigiDara" style={{width:96,height:96,objectFit:"contain"}}/>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ══ TESTIMONIALS ═════════════════════════════════════════ */}
      <section className="lp-section-alt lp-section-tms">
        <div className="lp-orb lp-orb-sec-5"/>

        <div className="lp-section" style={{paddingTop:80,paddingBottom:80}}>
          <div className="lp-sec-hd lp-center">
            <span className="lp-eyebrow lp-eyebrow-amber">What people say</span>
            <h2 className="lp-h2">Teams using DigiDara <span className="lp-h2-grad-multi">every day</span></h2>
          </div>
          <div className="lp-tgrid">
            {testimonials.map((t,i) => (
              <div className="lp-tcard" key={i}>
                <div className="lp-stars">★★★★★</div>
                <p className="lp-quote">"{t.q}"</p>
                <div className="lp-tauthor">
                  <div className="lp-tavatar" style={{background:t.bg, boxShadow:`0 0 15px ${t.ringColor}44`}}>
                    {t.emoji}
                  </div>
                  <div>
                    <div className="lp-tname">{t.name}</div>
                    <div className="lp-trole">{t.role}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ══ FAQ ══════════════════════════════════════════════════ */}
      <section id="faq" className="lp-section">
        <div className="lp-sec-hd lp-center">
          <span className="lp-eyebrow lp-eyebrow-purple">Questions</span>
          <h2 className="lp-h2">Answers to the <span className="lp-h2-grad-spectrum">common ones</span></h2>
        </div>
        <div className="lp-faq">
          {faqs.map((f,i) => (
            <div className={`lp-fi${openFaq===i?" open":""}`} key={i}>
              <button className="lp-fq" onClick={() => setOpenFaq(openFaq===i?null:i)}>
                {f.q}
                <ChevronDown size={15} className="lp-fchev"/>
              </button>
              {openFaq===i&&<div className="lp-fa">{f.a}</div>}
            </div>
          ))}
        </div>
      </section>

      {/* ══ CTA ══════════════════════════════════════════════════ */}
      <div className="lp-cta-zone">
        <div className="lp-cta-card">
          <div className="lp-cta-orb-a"/>
          <div className="lp-cta-orb-b"/>
          <div className="lp-cta-orb-c"/>
          <div className="lp-cta-orb-d"/>
          <h2>Ready to stop making calls manually?</h2>
          <p>Create your workspace today. Your AI agent can be making calls for you within 24 hours.</p>
          <div className="lp-cta-btns">
            <button className="lp-ctabtn-w" onClick={() => navigate("/login")}>
              Get started for free <ArrowRight size={14}/>
            </button>
            <button className="lp-ctabtn-o" onClick={() => navigate("/login")}>
              Sign in to Console <ArrowRight size={13}/>
            </button>
          </div>
        </div>
      </div>

      {/* ══ FOOTER ═══════════════════════════════════════════════ */}
      <footer className="lp-footer">
        {/* Animated gradient top bar */}
        <div className="lp-footer-beam"/>

        {/* Ambient glow orbs */}
        <div className="lp-footer-orb lp-footer-orb-a"/>
        <div className="lp-footer-orb lp-footer-orb-b"/>

        <div className="lp-footer-inner">

          {/* ── Brand column ─────────────────────────────── */}
          <div className="lp-footer-brand">
            <img src="/Finalized Full - Logo.webp" alt="DigiDara AI" className="lp-footer-logo-img"/>
            <p className="lp-footer-tagline">
              AI-powered outbound voice calling for modern sales teams — English &amp; Tamil, natively.
            </p>
            {/* Social row */}
            <div className="lp-footer-socials">
              <a href="#" className="lp-fsoc" aria-label="Twitter / X">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-4.714-6.231-5.401 6.231H2.74l7.73-8.835L1.254 2.25H8.08l4.258 5.622 5.906-5.622zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>
              </a>
              <a href="#" className="lp-fsoc" aria-label="LinkedIn">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z"/></svg>
              </a>
              <a href="#" className="lp-fsoc" aria-label="GitHub">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12"/></svg>
              </a>
              <a href="#" className="lp-fsoc" aria-label="YouTube">
                <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg>
              </a>
            </div>
          </div>

          {/* ── Product links ──────────────────────────── */}
          <div className="lp-footer-col">
            <div className="lp-footer-col-title">Product</div>
            <a href="#how"      className="lp-flink">How it works</a>
            <a href="#features" className="lp-flink">Features</a>
            <a href="#faq"      className="lp-flink">FAQ</a>
            <a href="/login"    className="lp-flink">Sign in</a>
            <a href="/login"    className="lp-flink lp-flink-cta">Get started →</a>
          </div>

          {/* ── Resources ──────────────────────────────── */}
          <div className="lp-footer-col">
            <div className="lp-footer-col-title">Resources</div>
            <a href="#" className="lp-flink">Documentation</a>
            <a href="#" className="lp-flink">API Reference</a>
            <a href="#" className="lp-flink">Changelog</a>
            <a href="#" className="lp-flink">Status</a>
            <a href="#" className="lp-flink">Blog</a>
          </div>

          {/* ── Company ───────────────────────────────── */}
          <div className="lp-footer-col">
            <div className="lp-footer-col-title">Company</div>
            <a href="#" className="lp-flink">About</a>
            <a href="#" className="lp-flink">Careers</a>
            <a href="#" className="lp-flink">Privacy Policy</a>
            <a href="#" className="lp-flink">Terms of Service</a>
            <a href="#" className="lp-flink">Contact</a>
          </div>

        </div>

        {/* ── Bottom bar ───────────────────────────────── */}
        <div className="lp-footer-bottom">
          <span className="lp-footer-copy">
            © {new Date().getFullYear()} DigiDara AI. All rights reserved.
          </span>
          <div className="lp-footer-badges">
            <span className="lp-fbadge lp-fbadge-purple">🔒 SOC 2 Type II</span>
            <span className="lp-fbadge lp-fbadge-cyan">🌐 English &amp; Tamil</span>
            <span className="lp-fbadge lp-fbadge-green">⚡ 99.9% Uptime</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
