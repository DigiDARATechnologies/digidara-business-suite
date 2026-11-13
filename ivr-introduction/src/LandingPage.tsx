import {
  ArrowRight, BarChart3, BellRing, Brain, CheckCircle2, Clock, FileAudio, Handshake, Languages, LayoutDashboard, ListTree,
  Landmark, Megaphone, MessageSquareText, Mic, Phone, PhoneCall, PhoneMissed, Route, Search, ShieldCheck, Sparkles, Trophy, Users,
} from "lucide-react";
import { CtaBand, INDUSTRIES, Layout, SectionHead, href } from "./site";
import { Faq } from "./pages";
import { FAQS, PRICING_POINTS } from "./content";

const pains = [
  { icon: <PhoneMissed size={22} />, title: "Missed calls, missed sales", body: "A customer calls, nobody picks up, and they call your competitor." },
  { icon: <Users size={22} />, title: "Two people, one customer", body: "Two staff members call the same customer and confuse them." },
  { icon: <Search size={22} />, title: "No idea what is said", body: "You don't know what your team actually says on calls." },
  { icon: <Clock size={22} />, title: "Hot leads go cold", body: "Follow-ups are forgotten and interested customers drift away." },
];

const steps = [
  { icon: <Phone size={20} />, title: "Customer calls your number", body: "They hear your welcome message and choose what they need." },
  { icon: <Route size={20} />, title: "The right person picks up", body: "New customers go to whoever on your team is free. Returning customers go straight to the person who looked after them last time." },
  { icon: <Brain size={20} />, title: "Every call is recorded and reviewed", body: "You get a short summary, how interested the customer is, and what to do next." },
  { icon: <LayoutDashboard size={20} />, title: "You see everything live", body: "Who is on a call, who is free, and how your team is doing today." },
];

const strip = [
  { icon: <Phone size={20} />, b: "One number", s: "For your whole team" },
  { icon: <Mic size={20} />, b: "Every call recorded", s: "Listen any time" },
  { icon: <Brain size={20} />, b: "AI call review", s: "After every call" },
  { icon: <Languages size={20} />, b: "Indian languages", s: "Tamil, Hindi, English" },
];

const features = [
  { icon: <Phone size={20} />, title: "One business number for your whole team", body: "Customers call one number. Calls reach your staff on their own mobile phones, wherever they are.", tone: "blue" },
  { icon: <Handshake size={20} />, title: "One customer, one owner", body: "Each customer is looked after by one staff member, so they always talk to someone who knows them. No mix-ups and no repeated questions.", tone: "green" },
  { icon: <Mic size={20} />, title: "Every call recorded", body: "Listen to any call at any time. Settle disputes and train new staff using real conversations.", tone: "violet" },
  {
    icon: <Brain size={20} />, title: "AI call review", body: "After every call you get:", tone: "rose", wide: true,
    list: ["A short summary of the conversation", "Whether the customer is hot, warm or cold", "A score for how well your staff handled the call", "The next step and when to follow up"],
  },
  { icon: <MessageSquareText size={20} />, title: "Live help during calls", body: "While your staff member is talking, BizDARA suggests what to say next to close the sale.", tone: "amber" },
  { icon: <Languages size={20} />, title: "Understands Indian languages", body: "Works with Tamil, Hindi, English and other Indian languages.", tone: "teal" },
  { icon: <ListTree size={20} />, title: "Your welcome menu, your way", body: "“Press 1 for Sales, 2 for Support.” Build your own call menu in minutes, set your business hours and take voicemails after hours.", tone: "blue" },
  { icon: <Megaphone size={20} />, title: "Call lists in one click", body: "Upload your customer list and BizDARA calls them through your team, retrying anyone who doesn't pick up. Calls only go out at allowed hours.", tone: "green" },
  { icon: <BarChart3 size={20} />, title: "Live dashboard", body: "See calls happening right now, missed calls, and follow-ups due today. You can also listen in on a call or quietly guide your staff member during it.", tone: "violet" },
  { icon: <Trophy size={20} />, title: "Team performance", body: "See who answers the most calls, who converts best, and who needs help. Every staff member gets personal tips to improve.", tone: "rose" },
  { icon: <BellRing size={20} />, title: "Missed call tracking", body: "Every missed call is listed so your team can call the customer back quickly.", tone: "amber" },
];

const benefits = [
  { b: "More calls answered", t: "calls go to whoever is free." },
  { b: "More sales", t: "AI tells your team who is ready to buy and what to say." },
  { b: "Better staff", t: "every call becomes a coaching moment." },
  { b: "Full control", t: "you see everything, even when you're away from the office." },
  { b: "Happy customers", t: "they always speak to someone who knows them." },
];

const sample = [
  { n: "Priya R.", o: "Returning · Karthik", s: "Hot", tone: "hot" },
  { n: "Suresh K.", o: "New · Meena", s: "Warm", tone: "warm" },
  { n: "Divya M.", o: "Returning · Arun", s: "Hot", tone: "hot" },
  { n: "Unknown", o: "Missed · call back due", s: "Missed", tone: "cold" },
];

export function LandingPage() {
  return (
    <Layout>
      {/* HERO */}
      <section className="vx-hero">
        <div className="vx-wrap vx-hero-grid">
          <div className="vx-hero-copy">
            <span className="vx-pill"><i /> Cloud calling for your whole team</span>
            <h1>Never lose a customer call <em>again.</em></h1>
            <p className="vx-lead">
              BizDARA answers every call, sends it to the right person on your team, records it,
              and tells you how to turn more callers into customers.
            </p>
            <div className="vx-cta-row">
              <a className="vx-btn vx-btn-primary vx-btn-lg" href={href("contact")}>Book a Free Demo <ArrowRight size={18} /></a>
              <a className="vx-btn vx-btn-outline vx-btn-lg" href="#how">See How It Works</a>
            </div>
            <ul className="vx-ticks">
              <li><CheckCircle2 size={16} /> No hardware</li>
              <li><CheckCircle2 size={16} /> No setup headaches</li>
              <li><CheckCircle2 size={16} /> Pay only for what you use</li>
            </ul>
          </div>

          <div className="vx-hero-visual vx-collage" aria-label="BizDARA IVR team taking customer calls">
            <span className="vx-shape vx-shape-blue" aria-hidden="true" />
            <span className="vx-shape vx-shape-yellow" aria-hidden="true" />
            <span className="vx-shape vx-shape-dot" aria-hidden="true" />
            <img className="vx-ph vx-ph-man" src="/ivr/ivr-man.webp" width={640} height={706} alt="Sales executive on a call with a headset" fetchPriority="high" />
            <img className="vx-ph vx-ph-woman" src="/ivr/ivr-woman.webp" width={457} height={520} alt="Support executive smiling while taking a call" />
            <img className="vx-ph vx-ph-col" src="/ivr/ivr-colleague.webp" width={440} height={440} alt="Colleague answering a customer call" />
            <div className="vx-eq" aria-hidden="true">{Array.from({ length: 21 }).map((_, i) => <span key={i} style={{ animationDelay: `${(i % 7) * 0.13}s` }} />)}</div>
            <div className="vx-call vx-mini-call" aria-label="Sample incoming call">
              <div className="vx-call-top"><span className="vx-live"><i /> Live call</span><span>Sales line</span></div>
              <div className="vx-agent">
                <div className="vx-avatar"><PhoneCall size={20} /></div>
                <div><b>Karthik · Sales</b><small>Returning: Priya R.</small></div>
              </div>
              <div className="vx-score">
                <div><small>AI review</small><b>Hot<span> lead</span></b></div>
                <div className="vx-bar"><i style={{ width: "90%" }} /></div>
              </div>
            </div>
            <div className="vx-float vx-float-a"><CheckCircle2 size={16} /> Call recorded</div>
            <div className="vx-float vx-float-b"><Sparkles size={16} /> Follow-up set · Thu 4 PM</div>
          </div>
        </div>
      </section>

      {/* STRIP */}
      <section className="vx-strip-sec">
        <div className="vx-wrap vx-strip">
          {strip.map((x) => <div key={x.b}><span className="vx-ico">{x.icon}</span><div><b>{x.b}</b><small>{x.s}</small></div></div>)}
        </div>
      </section>

      {/* PROBLEM */}
      <section className="vx-sec vx-soft">
        <div className="vx-wrap">
          <SectionHead kicker="The problem" title={<>Every missed call is a <em>missed sale.</em></>} />
          <div className="vx-grid4">
            {pains.map((p, i) => (
              <article key={p.title} className="vx-card vx-reveal" style={{ transitionDelay: `${i * 80}ms` }}>
                <span className="vx-ico vx-ico-warm">{p.icon}</span><h3>{p.title}</h3><p>{p.body}</p>
              </article>
            ))}
          </div>
          <p className="vx-fix vx-reveal"><CheckCircle2 size={20} /> BizDARA fixes all of this from one simple dashboard.</p>
        </div>
      </section>

      {/* HOW */}
      <section className="vx-sec" id="how">
        <div className="vx-wrap">
          <SectionHead kicker="How it works" title={<>Simple from the <em>first call.</em></>} />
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

      {/* TEAM BAND */}
      <section className="vx-sec vx-story vx-team">
        <div className="vx-wrap vx-team-grid">
          <div className="vx-team-copy vx-reveal">
            <span className="vx-kicker vx-kicker-w">Your team, wherever they are</span>
            <h2>Every call lands with <em>someone who knows the customer.</em></h2>
            <p>Customers call one number. Calls reach your staff on their own mobile phones, and returning customers go straight to the person who looked after them last time.</p>
            <ul className="vx-team-points">
              <li><CheckCircle2 size={20} /> No hardware to buy</li>
              <li><CheckCircle2 size={20} /> One customer, one owner</li>
              <li><CheckCircle2 size={20} /> Every call recorded and reviewed</li>
            </ul>
            <a className="vx-btn vx-btn-white vx-btn-lg" href={href("contact")}>Book a Free Demo <ArrowRight size={18} /></a>
          </div>
          <figure className="vx-team-photo vx-reveal">
            <img src="/ivr/ivr-team.webp" width={1200} height={675} loading="lazy" alt="Three BizDARA IVR team members taking customer calls at their desks" />
          </figure>
        </div>
      </section>

      {/* FEATURES */}
      <section className="vx-sec vx-soft" id="features">
        <div className="vx-wrap">
          <SectionHead kicker="Main features" title={<>Everything your team needs to <em>sell over the phone.</em></>} />
          <div className="vx-grid3">
            {features.map((f, i) => (
              <article key={f.title} className={`vx-card vx-reveal ${f.wide ? "vx-span2" : ""}`} style={{ transitionDelay: `${(i % 3) * 80}ms` }}>
                <span className={`vx-ico vx-tone-${f.tone}`}>{f.icon}</span><h3>{f.title}</h3><p>{f.body}</p>
                {f.list && <ul className="vx-mini">{f.list.map((l) => <li key={l}><CheckCircle2 size={16} />{l}</li>)}</ul>}
              </article>
            ))}
          </div>
          <p className="vx-more-row"><a className="vx-more" href={href("features")}>See every feature <ArrowRight size={16} /></a></p>
        </div>
      </section>

      {/* BENEFITS + DASHBOARD */}
      <section className="vx-sec" id="benefits">
        <div className="vx-wrap vx-lang">
          <div className="vx-lang-copy vx-reveal">
            <span className="vx-kicker">Benefits</span>
            <h2>What changes for <em>your business.</em></h2>
            <ul className="vx-bullets">
              {benefits.map((b) => <li key={b.b}><CheckCircle2 size={20} /><span><b>{b.b}:</b> {b.t}</span></li>)}
            </ul>
          </div>
          <div className="vx-dash vx-reveal" aria-label="Sample live dashboard">
            <div className="vx-dash-top"><b>Today</b><span className="vx-live"><i /> Live</span></div>
            <div className="vx-dash-stats">
              <div><small>Answered</small><b>86</b></div><div><small>On a call</small><b>4</b></div><div><small>Follow-ups</small><b>12</b></div>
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

      {/* WHO */}
      <section className="vx-sec vx-soft" id="who">
        <div className="vx-wrap">
          <SectionHead kicker="Who it's for" title={<>Made for businesses that <em>sell over the phone.</em></>} />
          <div className="vx-chips vx-reveal">
            {INDUSTRIES.map((c) => <span key={c.name} className="vx-chip-tag">{c.icon}{c.name}</span>)}
          </div>
        </div>
      </section>

      {/* PRICING */}
      <section className="vx-sec" id="pricing">
        <div className="vx-wrap">
          <SectionHead kicker="Pricing" title={<>Simple, <em>pay-as-you-go</em> pricing.</>} />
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

      {/* TRUST */}
      <section className="vx-sec vx-soft">
        <div className="vx-wrap">
          <SectionHead kicker="Trust and safety" title={<>Your calls are <em>safe with us.</em></>} />
          <div className="vx-grid3">
            {[
              { icon: <ShieldCheck size={22} />, t: "Private to your business", d: "Your data is kept private and is only visible to your business." },
              { icon: <Users size={22} />, t: "Only what each person needs", d: "Each staff member sees only what they need." },
              { icon: <Landmark size={22} />, t: "Built for Indian calling rules", d: "Built to follow Indian calling rules." },
            ].map((x, i) => <article key={x.t} className="vx-card vx-reveal" style={{ transitionDelay: `${i * 80}ms` }}><span className="vx-ico">{x.icon}</span><h3>{x.t}</h3><p>{x.d}</p></article>)}
          </div>
          <p className="vx-more-row"><a className="vx-more" href={href("security")}>Security &amp; data <ArrowRight size={16} /></a></p>
        </div>
      </section>

      {/* FAQ */}
      <section className="vx-sec" id="faq">
        <div className="vx-wrap vx-faq-wrap">
          <SectionHead kicker="FAQ" title={<>Frequently asked <em>questions.</em></>} />
          <Faq items={FAQS} />
          <p className="vx-more-row"><a className="vx-more" href={href("help")}>Visit the help centre <ArrowRight size={16} /></a></p>
        </div>
      </section>

      <CtaBand />
    </Layout>
  );
}
