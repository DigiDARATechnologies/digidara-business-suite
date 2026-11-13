import { useEffect, type ReactNode } from "react";
import {
  ArrowRight, BookOpen, Brain, Briefcase, Building2, Car, GraduationCap, Handshake, HelpCircle, Landmark,
  LayoutDashboard, ListTree, MessageSquareText, Mic, Phone, PhoneCall, PlayCircle, Plane, Sparkles, Stethoscope, Trophy,
} from "lucide-react";
import SuiteNav from "../../shared/SuiteNav.jsx";
import SuiteFooter from "../../shared/SuiteFooter.jsx";
import "./LandingPage.css";
import "./site.css";
import "./ivr.css";

export const ACADEMY_URL = "https://digidaraaiacademy.com/";
export const PHONE_TEL = "tel:+919500406945";
export const PHONE_TEXT = "+91 95004 06945";

/** Site-relative link, honouring the /ivr/ base path. */
export const href = (path = "") => `${import.meta.env.BASE_URL}${path.replace(/^\//, "")}`;

/* ── Who it is for ────────────────────────────────────────────────── */
export const INDUSTRIES = [
  { name: "Real estate", icon: <Building2 size={20} /> },
  { name: "Clinics and hospitals", icon: <Stethoscope size={20} /> },
  { name: "Education and coaching centres", icon: <GraduationCap size={20} /> },
  { name: "Showrooms and dealerships", icon: <Car size={20} /> },
  { name: "Travel agencies", icon: <Plane size={20} /> },
  { name: "Insurance and finance", icon: <Landmark size={20} /> },
  { name: "Service businesses of any size", icon: <Briefcase size={20} /> },
];

/* ── Navigation config for the product bar ────────────────────────── */
const tile = (icon: ReactNode, tint: string, title: string, desc: string, to: string) => ({ icon, tint, title, desc, href: href(to) });

const MENU = [
  {
    label: "Features", wide: true, foot: { label: "See all features", href: href("features") },
    cols: [
      {
        heading: "Calls", items: [
          tile(<Phone size={20} />, "#2563eb", "One business number", "Your whole team, one number", "features#calls"),
          tile(<Handshake size={20} />, "#0d9488", "One customer, one owner", "Always someone who knows them", "features#calls"),
          tile(<Mic size={20} />, "#7c3aed", "Every call recorded", "Listen any time", "features#review"),
          tile(<ListTree size={20} />, "#d98a00", "Your welcome menu", "Press 1 for Sales, 2 for Support", "features#menu"),
        ],
      },
      {
        heading: "Insight", items: [
          tile(<Brain size={20} />, "#e11d6a", "AI call review", "Summary, hot or cold, next step", "features#review"),
          tile(<MessageSquareText size={20} />, "#16a34a", "Live help during calls", "What to say next", "features#review"),
          tile(<LayoutDashboard size={20} />, "#6a5cff", "Live dashboard", "Who is on a call right now", "features#dashboard"),
          tile(<Trophy size={20} />, "#0284c7", "Team performance", "Who converts best", "features#dashboard"),
        ],
      },
    ],
  },
  { label: "How it works", href: href("how-it-works") },
  { label: "Who it's for", href: href("#who") },
  { label: "Pricing", href: href("pricing") },
  {
    label: "Resources", wide: true, align: "right",
    cols: [
      {
        heading: "Learn", items: [
          tile(<BookOpen size={20} />, "#4f46e5", "Help centre", "Guides and answers", "help"),
          tile(<HelpCircle size={20} />, "#7c3aed", "FAQ", "Common questions, answered", "help#faq"),
          tile(<PlayCircle size={20} />, "#0284c7", "How it works", "Simple from the first call", "how-it-works"),
          { icon: <Sparkles size={20} />, tint: "#ea580c", title: "DigiDARA AI Academy ↗", desc: "Learn AI for business", href: ACADEMY_URL },
        ],
      },
      {
        heading: "Company & legal", items: [
          { title: "Contact us", href: href("contact") },
          { title: "Security & data", href: href("security") },
          { title: "Privacy Policy", href: href("privacy") },
          { title: "Terms of Service", href: href("terms") },
        ],
      },
    ],
  },
];

const FLAT_LINKS: [string, string][] = [
  ["Features", href("features")], ["How it works", href("how-it-works")], ["Who it's for", href("#who")], ["Pricing", href("pricing")],
  ["Security & data", href("security")], ["Help centre", href("help")], ["Contact us", href("contact")],
  ["Privacy Policy", href("privacy")], ["Terms of Service", href("terms")],
];

/** Header + footer + scroll-reveal shared by every IVR page. */
export function Layout({ children, title }: { children: ReactNode; title?: string }) {
  useEffect(() => {
    document.documentElement.dataset.theme = "light";
    if (!document.documentElement.dataset.seo) document.title = title ? `${title} | BizDARA IVR` : "BizDARA IVR | Never lose a customer call again";
    window.scrollTo(0, 0);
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
        logo="/ivr/bizdara-logo-light.png"
        product={{
          name: "IVR",
          mark: "ivr",
          home: href(""),
          menu: MENU,
          links: FLAT_LINKS,
          cta: ["Book a free demo", href("contact")],
        }}
      />
      <main id="top">{children}</main>
      <SuiteFooter logo="/ivr/bizdara-logo-light.png" />
    </div>
  );
}

/** Page banner used by every inner page. */
export function PageHero({ eyebrow, title, lead, children }: { eyebrow: string; title: ReactNode; lead?: string; children?: ReactNode }) {
  return (
    <section className="vx-phero">
      <div className="vx-wrap">
        <nav className="vx-crumb" aria-label="Breadcrumb">
          <a href={href("")}>IVR</a>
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

export function CtaBand({ title = "Ready to turn every call into a customer?", text = "See how BizDARA handles your calls. Book a free demo and we will show you with your own business." }: { title?: string; text?: string }) {
  return (
    <section className="vx-sec vx-final-sec">
      <div className="vx-wrap">
        <div className="vx-final vx-reveal">
          <h2>{title}</h2>
          <p>{text}</p>
          <div className="vx-cta-row vx-center">
            <a className="vx-btn vx-btn-white vx-btn-lg" href={href("contact")}>Book a Free Demo <ArrowRight size={18} /></a>
            <a className="vx-btn vx-btn-line vx-btn-lg" href={PHONE_TEL}><PhoneCall size={18} /> Call Us Now</a>
          </div>
        </div>
      </div>
    </section>
  );
}
