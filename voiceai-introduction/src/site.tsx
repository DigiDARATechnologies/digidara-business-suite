import { useEffect, type ReactNode } from "react";
import {
  ArrowRight, BarChart3, BookOpen, Building2, FileAudio, FileText, GraduationCap, Globe, HelpCircle, Landmark,
  LayoutDashboard, Lock, Mail, MessageSquare, PlayCircle, Rocket, ShieldCheck, ShoppingBag, Sparkles, Stethoscope,
  Target, TrendingUp, Upload, Users,
} from "lucide-react";
import SuiteNav from "../../shared/SuiteNav.jsx";
import SuiteFooter from "../../shared/SuiteFooter.jsx";
import "./LandingPage.css";
import "./site.css";

export const APP_URL = import.meta.env.VITE_VOICE_APP_URL || "https://voiceai.bizdara.com";
export const go = (path: string) => window.location.assign(`${APP_URL}${path}`);
export const ACADEMY_URL = "https://digidaraaiacademy.com/";

/** Site-relative link, honouring the /voiceai/ base path. */
export const href = (path = "") => `${import.meta.env.BASE_URL}${path.replace(/^\//, "")}`;

/* ── Industries (Customers menu + /use-cases pages) ───────────────── */
export const INDUSTRIES = [
  {
    id: "education", name: "Education & Training", short: "Qualify every course enquiry", icon: <GraduationCap size={20} />, tint: "#7c3aed",
    headline: "Call every admission enquiry while the interest is fresh.",
    intro: "Institutes get a burst of enquiries after every campaign. Voice AI makes the first call to each one, answers common course questions and tells your counsellors who is genuinely interested.",
    points: ["First call to every new enquiry, in English or Tamil", "Answers fees, duration and batch questions from your approved details", "Flags callback requests and interested leads for counsellors", "Respects do-not-call requests automatically"],
    flow: ["Enquiry arrives from a form or sheet", "AI calls and introduces the course", "Interest scored 0–100, summary saved", "Counsellor calls only the warm leads"],
  },
  {
    id: "real-estate", name: "Real Estate", short: "Follow up every site enquiry", icon: <Building2 size={20} />, tint: "#0284c7",
    headline: "Never let a property enquiry wait until tomorrow.",
    intro: "Portal and ad leads go cold within hours. Voice AI calls each one, confirms budget and location preference, and passes on only the buyers who are ready for a site visit.",
    points: ["Instant first call to portal and ad leads", "Confirms budget, location and timeline", "Captures site-visit interest and preferred slots", "Full transcript and summary for the sales team"],
    flow: ["Lead lands from an ad or portal", "AI calls and checks requirements", "Site-visit interest noted", "Agent follows up with a ready buyer"],
  },
  {
    id: "healthcare", name: "Healthcare & Clinics", short: "Reminders and follow-ups", icon: <Stethoscope size={20} />, tint: "#059669",
    headline: "Gentle follow-up calls that your front desk never has time for.",
    intro: "Clinics lose time to repeat calls about checkups, follow-ups and reminders. Voice AI makes those calls politely and logs who needs a person to call back.",
    points: ["Follow-up and reminder calls in the patient's language", "Callback requests flagged for the front desk", "No clinical advice — hands over to your team", "Every call recorded and summarised for review"],
    flow: ["Contact list uploaded", "AI calls with a short, polite script", "Callback requests flagged", "Front desk handles only the exceptions"],
  },
  {
    id: "insurance", name: "Insurance & Finance", short: "Renewals and lead calls", icon: <Landmark size={20} />, tint: "#4f46e5",
    headline: "Reach every renewal and lead before a competitor does.",
    intro: "Agencies depend on timely calls. Voice AI contacts every lead or renewal, explains your approved information and routes interested customers to your agents.",
    points: ["Renewal and lead-qualification calls at scale", "Answers from your approved product information", "Interest score and intent saved after each call", "Do-not-call numbers are skipped before dialling"],
    flow: ["Renewal or lead list added", "AI calls and shares approved details", "Interest scored and tagged", "Agent calls back interested customers"],
  },
  {
    id: "ecommerce", name: "E-commerce & Retail", short: "Order and feedback calls", icon: <ShoppingBag size={20} />, tint: "#c026d3",
    headline: "Confirm orders and collect feedback by voice.",
    intro: "Many customers ignore messages but answer a call. Voice AI confirms details, collects feedback and flags unhappy customers so your team can step in.",
    points: ["Order-confirmation and feedback calls", "Unhappy customers flagged for a human callback", "Works with a simple sheet of numbers", "Cost and outcome visible per campaign"],
    flow: ["Order list uploaded", "AI calls to confirm or ask for feedback", "Issues flagged", "Support follows up on exceptions"],
  },
  {
    id: "startups", name: "Startups & SaaS", short: "Demo-booking calls", icon: <Rocket size={20} />, tint: "#ea580c",
    headline: "Turn sign-ups and demo requests into real conversations.",
    intro: "Small teams cannot call every sign-up. Voice AI calls each trial user or demo request, asks about their needs and surfaces the ones worth a founder's time.",
    points: ["Calls new sign-ups and demo requests", "Asks qualifying questions in your own words", "Scores interest so you talk to the best fits", "Live in under a day, no engineers needed"],
    flow: ["Sign-up or demo request received", "AI calls and qualifies", "Summary and score saved", "You talk to the best fits"],
  },
];

/* ── Navigation config for the product bar ────────────────────────── */
const tile = (icon: ReactNode, tint: string, title: string, desc: string, to: string) => ({ icon, tint, title, desc, href: href(to) });

const MENU = [
  {
    label: "Features", wide: true, foot: { label: "See all features", href: href("features") },
    cols: [
      {
        heading: "Calling", items: [
          tile(<Upload size={20} />, "#2563eb", "Bulk calling campaigns", "Upload numbers and launch calls", "features#campaigns"),
          tile(<Globe size={20} />, "#0d9488", "English & Tamil voice", "Warm, local, never robotic", "languages"),
          tile(<FileAudio size={20} />, "#7c3aed", "Recordings & transcripts", "Review every conversation", "features#recordings"),
          tile(<MessageSquare size={20} />, "#e11d6a", "Scripts & knowledge", "Speaks from your own details", "features#knowledge"),
        ],
      },
      {
        heading: "Capabilities", items: [
          tile(<TrendingUp size={20} />, "#d98a00", "Interest scoring", "Rated 0–100 after each call", "features#scoring"),
          tile(<ShieldCheck size={20} />, "#16a34a", "Do-not-call protection", "Numbers checked before dialling", "features#dnc"),
          tile(<BarChart3 size={20} />, "#6a5cff", "Live dashboard", "Outcomes and cost per campaign", "features#dashboard"),
          tile(<Target size={20} />, "#0284c7", "Lead hand-off", "Only warm leads reach your team", "features#handoff"),
        ],
      },
    ],
  },
  { label: "Pricing", href: href("pricing") },
  {
    label: "Platform", items: [
      tile(<PlayCircle size={20} />, "#4f46e5", "How it works", "From a list of numbers to calls", "how-it-works"),
      tile(<LayoutDashboard size={20} />, "#7c3aed", "Campaign dashboard", "Results, scores and costs", "features#dashboard"),
      tile(<Globe size={20} />, "#0284c7", "Languages", "English and Tamil conversations", "languages"),
      tile(<ShieldCheck size={20} />, "#059669", "Security & data", "How your data is protected", "security"),
    ],
  },
  {
    label: "Customers", wide: true, foot: { label: "Explore all use cases", href: href("use-cases") },
    grid: { heading: "Use cases by industry", items: INDUSTRIES.map((i) => ({ icon: i.icon, tint: i.tint, title: i.name, href: href(`use-cases/${i.id}`) })) },
  },
  {
    label: "Resources", wide: true, align: "right",
    cols: [
      {
        heading: "Learn", items: [
          tile(<BookOpen size={20} />, "#4f46e5", "Help centre", "Guides and answers", "help"),
          tile(<HelpCircle size={20} />, "#7c3aed", "FAQ", "Common questions, answered", "help#faq"),
          tile(<PlayCircle size={20} />, "#0284c7", "Getting started", "Go live in a day", "how-it-works"),
          { icon: <Sparkles size={20} />, tint: "#ea580c", title: "DigiDARA AI Academy ↗", desc: "Learn AI for business", href: ACADEMY_URL },
        ],
      },
      {
        heading: "Company & legal", items: [
          { title: "Contact us", href: href("contact") },
          { title: "Privacy Policy", href: href("privacy") },
          { title: "Terms of Service", href: href("terms") },
        ],
      },
    ],
  },
];

const FLAT_LINKS: [string, string][] = [
  ["Features", href("features")], ["Pricing", href("pricing")], ["How it works", href("how-it-works")], ["Languages", href("languages")],
  ["Use cases", href("use-cases")], ["Security & data", href("security")], ["Help centre", href("help")], ["Contact us", href("contact")],
  ["Privacy Policy", href("privacy")], ["Terms of Service", href("terms")],
];

/** Header + footer + scroll-reveal shared by every Voice AI page. */
export function Layout({ children, title }: { children: ReactNode; title?: string }) {
  useEffect(() => {
    document.documentElement.dataset.theme = "light";
    if (!document.documentElement.dataset.seo) document.title = title ? `${title} | BizDARA Voice AI` : "BizDARA Voice AI | English and Tamil calling";
    window.scrollTo(0, window.location.hash ? 0 : 0);
    if (window.location.hash) document.getElementById(window.location.hash.slice(1))?.scrollIntoView();
  }, [title]);

  useEffect(() => {
    const els = Array.from(document.querySelectorAll(".vx-reveal"));
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { els.forEach((e) => e.classList.add("in")); return; }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } });
    }, { threshold: 0.12 });
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  });

  return (
    <div className="vx">
      <SuiteNav
        logo="/voiceai/bizdara-logo-light.png"
        product={{
          name: "Voice AI",
          mark: "voice",
          home: href(""),
          menu: MENU,
          links: FLAT_LINKS,
          signIn: ["Log in", `${APP_URL}/login`],
          cta: ["Get started", `${APP_URL}/login`],
        }}
      />
      <main id="top">{children}</main>
      <SuiteFooter logo="/voiceai/bizdara-logo-light.png" />
    </div>
  );
}

/** Page banner used by every inner page. */
export function PageHero({ eyebrow, title, lead, children, crumb }: { eyebrow: string; title: ReactNode; lead?: string; children?: ReactNode; crumb?: [string, string][] }) {
  return (
    <section className="vx-phero">
      <div className="vx-wrap">
        <nav className="vx-crumb" aria-label="Breadcrumb">
          <a href={href("")}>Voice AI</a>
          {(crumb || []).map(([l, h]) => <span key={l}>/ <a href={h}>{l}</a></span>)}
          <span>/ {eyebrow}</span>
        </nav>
        <span className="vx-kicker">{eyebrow}</span>
        <h1>{title}</h1>
        {lead && <p className="vx-lead">{lead}</p>}
        {children}
      </div>
    </section>
  );
}

export function SectionHead({ kicker, title, sub }: { kicker: string; title: ReactNode; sub?: string }) {
  return (
    <div className="vx-head vx-reveal">
      <span className="vx-kicker">{kicker}</span>
      <h2>{title}</h2>
      {sub && <p>{sub}</p>}
    </div>
  );
}

export function CtaBand({ title = "Your next customer is waiting for a call.", text = "Set up in a day. Let your AI agent make the first move while you focus on the people who matter." }: { title?: string; text?: string }) {
  return (
    <section className="vx-sec vx-final-sec">
      <div className="vx-wrap">
        <div className="vx-final vx-reveal">
          <h2>{title}</h2>
          <p>{text}</p>
          <div className="vx-cta-row vx-center">
            <button className="vx-btn vx-btn-white vx-btn-lg" onClick={() => go("/login")}>Start for free <ArrowRight size={18} /></button>
            <a className="vx-btn vx-btn-line vx-btn-lg" href={href("contact")}>Book a demo</a>
          </div>
        </div>
      </div>
    </section>
  );
}

export { Mail, Lock, FileText, Users };
