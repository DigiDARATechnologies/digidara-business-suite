import { useEffect } from "react";
import {
  IconArrowRight, IconBook2, IconBrandWhatsapp, IconBriefcase, IconBuildingBank, IconBuildingSkyscraper, IconCalendarCheck,
  IconChartBar, IconHelpCircle, IconLayoutDashboard, IconMessageCircle, IconNotebook, IconPlayerPlay, IconPlug, IconRobot,
  IconSchool, IconShieldCheck, IconShoppingBag, IconSparkles, IconStethoscope, IconTargetArrow, IconTrendingUp, IconUsers,
  IconBolt, IconMail, IconLock,
} from "@tabler/icons-react";
import SuiteNav from "../../shared/SuiteNav.jsx";
import SuiteFooter from "../../shared/SuiteFooter.jsx";
import "./styles/landing.css";
import "./site.css";

export const CRM_APP_URL = "https://crm.bizdara.com";
export const appLink = (path) => `${CRM_APP_URL}${path}`;
export const ACADEMY_URL = "https://digidaraaiacademy.com/";
/** Site-relative link, honouring the /crm/ base path. */
export const href = (path = "") => `${import.meta.env.BASE_URL}${path.replace(/^\//, "")}`;

/* ── Industries (Customers menu + /use-cases pages) ───────────────── */
export const INDUSTRIES = [
  {
    id: "education", name: "Education & Training", short: "Track every admission enquiry", icon: <IconSchool size={20} />, tint: "#7c3aed",
    headline: "Never lose an admission enquiry to a missed follow-up.",
    intro: "Enquiries arrive from forms, WhatsApp and walk-ins. The CRM keeps every one in a pipeline, reminds counsellors when to call back and shows which campaigns bring real admissions.",
    points: ["Every enquiry from every source in one pipeline", "Follow-up reminders for each counsellor", "WhatsApp updates sent from the same record", "Reports on lead sources and conversion"],
    flow: ["Enquiry captured", "Counsellor assigned and reminded", "Follow-up and WhatsApp updates", "Admission marked as Won"],
  },
  {
    id: "real-estate", name: "Real Estate", short: "Move buyers from enquiry to visit", icon: <IconBuildingSkyscraper size={20} />, tint: "#0284c7",
    headline: "Keep every buyer moving from enquiry to site visit.",
    intro: "Property leads come from portals, ads and referrals. See each buyer’s stage, schedule site visits and follow up on time before someone else does.",
    points: ["Pipeline from New to Won for every property lead", "Site-visit tasks on a shared calendar", "Notes and files on each buyer record", "Know which sources actually close deals"],
    flow: ["Lead from portal or ad", "AI replies and qualifies", "Site visit scheduled", "Deal won"],
  },
  {
    id: "healthcare", name: "Healthcare & Clinics", short: "Stay close to every patient enquiry", icon: <IconStethoscope size={20} />, tint: "#059669",
    headline: "Respond to every enquiry like the caring clinic you are.",
    intro: "Clinics juggle bookings, follow-ups and questions. The CRM keeps enquiries, appointments and reminders together so no one waits for a reply.",
    points: ["Enquiries and appointment follow-ups in one place", "Reminders so callbacks are never missed", "Team notes without sharing screenshots", "Role-based access to sensitive records"],
    flow: ["Enquiry received", "Reply sent and appointment tasked", "Reminder and follow-up", "Patient visit recorded"],
  },
  {
    id: "agencies", name: "Agencies & Consultants", short: "Run every client pipeline", icon: <IconBriefcase size={20} />, tint: "#4f46e5",
    headline: "Keep proposals, clients and follow-ups from slipping.",
    intro: "Agencies win work by responding fast and following up well. Track each prospect from first call to signed proposal and see what is stuck.",
    points: ["Prospect pipeline with ageing and loss reasons", "Tasks and reminders for each proposal", "Shared notes and files per client", "Reports on conversion and follow-up discipline"],
    flow: ["Prospect captured", "Discovery call logged", "Proposal follow-ups", "Client won"],
  },
  {
    id: "ecommerce", name: "E-commerce & Retail", short: "Turn chats into repeat customers", icon: <IconShoppingBag size={20} />, tint: "#c026d3",
    headline: "Turn one-time buyers into customers who come back.",
    intro: "Keep customer conversations, bulk orders and follow-ups together, and reach customers on WhatsApp without leaving the CRM.",
    points: ["Customer records with full conversation history", "Personal and bulk WhatsApp messages", "Campaigns with delivery history", "Know which lead sources bring buyers"],
    flow: ["Customer enquiry", "WhatsApp reply from the CRM", "Follow-up campaign", "Repeat order recorded"],
  },
  {
    id: "insurance", name: "Insurance & Finance", short: "Never miss a renewal call", icon: <IconBuildingBank size={20} />, tint: "#ea580c",
    headline: "Be the advisor who always follows through.",
    intro: "Renewals, leads and referrals all need timely follow-up. Keep clients organised and see exactly who needs a call today.",
    points: ["Renewal and lead tasks with due dates", "Pipeline by stage and by advisor", "AI follow-ups for leads that go quiet", "Activity records for accountability"],
    flow: ["Lead or renewal added", "Task and reminder set", "AI follow-up if no reply", "Policy won"],
  },
];

/* ── Navigation config ────────────────────────────────────────────── */
const tile = (icon, tint, title, desc, to) => ({ icon, tint, title, desc, href: href(to) });

const MENU = [
  {
    label: "Features", wide: true, foot: { label: "See all features", href: href("features") },
    cols: [
      {
        heading: "Sales", items: [
          tile(<IconTrendingUp size={20} />, "#2563eb", "Lead pipeline", "See every opportunity by stage", "features#pipeline"),
          tile(<IconCalendarCheck size={20} />, "#d98a00", "Tasks & follow-ups", "Never miss a promise", "features#tasks"),
          tile(<IconUsers size={20} />, "#e11d6a", "Customer records", "One story per customer", "features#records"),
          tile(<IconChartBar size={20} />, "#0d9488", "Reports & insights", "Know what is working", "features#reports"),
        ],
      },
      {
        heading: "AI & channels", items: [
          tile(<IconRobot size={20} />, "#6a5cff", "AI assistant", "Ask your CRM in plain language", "features#ai"),
          tile(<IconBrandWhatsapp size={20} />, "#16a34a", "WhatsApp & email", "Personal and bulk campaigns", "features#campaigns"),
          tile(<IconSparkles size={20} />, "#c026d3", "AI follow-ups", "Gentle nudges that never forget", "features#followups"),
          tile(<IconPlug size={20} />, "#0284c7", "Voice AI & webhooks", "Connect your other tools", "integrations"),
        ],
      },
    ],
  },
  { label: "Pricing", href: href("pricing") },
  {
    label: "Platform", items: [
      tile(<IconPlayerPlay size={20} />, "#4f46e5", "How it works", "From sign-up to your first follow-up", "how-it-works"),
      tile(<IconLayoutDashboard size={20} />, "#7c3aed", "Pipeline view", "Drag leads from stage to stage", "features#pipeline"),
      tile(<IconPlug size={20} />, "#0284c7", "Integrations", "WhatsApp, Gmail, Voice AI, webhooks", "integrations"),
      tile(<IconShieldCheck size={20} />, "#059669", "Security & data", "How your data is protected", "security"),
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
          tile(<IconBook2 size={20} />, "#4f46e5", "Help centre", "Guides and answers", "help"),
          tile(<IconHelpCircle size={20} />, "#7c3aed", "FAQ", "Common questions, answered", "help#faq"),
          tile(<IconPlayerPlay size={20} />, "#0284c7", "Getting started", "Set up in minutes", "how-it-works"),
          { icon: <IconSparkles size={20} />, tint: "#ea580c", title: "DigiDARA AI Academy ↗", desc: "Learn AI for business", href: ACADEMY_URL },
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

const FLAT_LINKS = [
  ["Features", href("features")], ["Pricing", href("pricing")], ["How it works", href("how-it-works")], ["Integrations", href("integrations")],
  ["Use cases", href("use-cases")], ["Security & data", href("security")], ["Help centre", href("help")], ["Contact us", href("contact")],
  ["Privacy Policy", href("privacy")], ["Terms of Service", href("terms")],
];

/** Header + footer + scroll-reveal shared by every CRM page. */
export function Layout({ children, title }) {
  useEffect(() => {
    if (!document.documentElement.dataset.seo) document.title = title ? `${title} | BizDARA AI CRM` : "BizDARA CRM";
    if (window.location.hash) document.getElementById(window.location.hash.slice(1))?.scrollIntoView();
    else window.scrollTo(0, 0);
  }, [title]);

  useEffect(() => {
    const els = [...document.querySelectorAll("[data-reveal]")];
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { els.forEach((e) => e.classList.add("is-visible")); return undefined; }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("is-visible"); io.unobserve(e.target); } });
    }, { threshold: 0.12 });
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  });

  const logo = `${import.meta.env.BASE_URL}assets/bizdara-logo-light.png`;
  return (
    <div className="cx">
      <SuiteNav
        logo={logo}
        product={{
          name: "AI CRM",
          mark: "crm",
          home: href(""),
          menu: MENU,
          links: FLAT_LINKS,
          signIn: ["Log in", appLink("/login")],
          cta: ["Free Sign Up", appLink("/signup")],
        }}
      />
      <main id="top">{children}</main>
      <SuiteFooter logo={logo} />
    </div>
  );
}

export function PageHero({ eyebrow, title, lead, children, crumb = [] }) {
  return (
    <section className="cx-phero">
      <div className="cx-wrap">
        <nav className="cx-crumb" aria-label="Breadcrumb">
          <a href={href("")}>AI CRM</a>
          {crumb.map(([l, h]) => <span key={l}>/ <a href={h}>{l}</a></span>)}
          <span>/ {eyebrow}</span>
        </nav>
        <span className="cx-kicker">{eyebrow}</span>
        <h1>{title}</h1>
        {lead && <p className="cx-lead">{lead}</p>}
        {children}
      </div>
    </section>
  );
}

export function SectionHead({ kicker, title, sub }) {
  return (
    <div className="cx-head" data-reveal>
      <span className="cx-kicker">{kicker}</span>
      <h2>{title}</h2>
      {sub && <p>{sub}</p>}
    </div>
  );
}

export function CtaBand({ title = "Ready to make every lead count?", text = "Set up your workspace, capture leads and let AI help you turn conversations into customers." }) {
  return (
    <section className="cx-sec cx-cta-sec">
      <div className="cx-wrap">
        <div className="cx-cta" data-reveal>
          <h2>{title}</h2>
          <p>{text}</p>
          <div className="cx-cta-row cx-center">
            <a className="cx-btn cx-btn-white cx-btn-lg" href={appLink("/signup")}>Sign up free <IconArrowRight size={18} /></a>
            <a className="cx-btn cx-btn-line cx-btn-lg" href={href("contact")}>Book a demo</a>
          </div>
        </div>
      </div>
    </section>
  );
}

export { IconBolt, IconMail, IconLock, IconMessageCircle, IconNotebook, IconTargetArrow };
