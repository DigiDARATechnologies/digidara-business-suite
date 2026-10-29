"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, BarChart3, BookOpen, Bot, ChevronDown, ChevronRight, Facebook, Hand, Instagram, LayoutDashboard, MessageCircle, Network, PhoneCall, PlayCircle, ShieldCheck, Sparkles, UserCog, Users, Wallet, X, type LucideIcon } from "lucide-react";
import { ACADEMY_URL, SITE, SOLUTIONS, SUITE_PRODUCTS, isExternal, type SuiteProduct } from "../lib/suite";
import { USE_CASES } from "../lib/content";
import { UseCaseIcon } from "./marketing/icons";
import { ChannelIcon } from "./ui";
import "./suite-nav.css";
import "./biz-nav.css";

const ICONS: Record<string, LucideIcon> = {
  chatbot: Bot, whatsapp: MessageCircle, instagram: Instagram, messenger: Facebook, voice: PhoneCall, crm: Users, people: UserCog, finance: Wallet,
};

const MEGA_CATS = [
  { id: "all", label: "All products", ids: ["chatbot", "whatsapp", "instagram", "messenger", "voice", "crm", "people", "finance"] },
  { id: "chat", label: "Chat & social automation", ids: ["chatbot", "whatsapp", "instagram", "messenger"] },
  { id: "voice", label: "Voice AI", ids: ["voice"] },
  { id: "crm", label: "CRM & sales", ids: ["crm"] },
  { id: "soon", label: "Coming soon", ids: ["people", "finance"] },
];
const RESOURCES: [string, string][] = [
  ["Help centre", `${SITE}/help`], ["FAQ", `${SITE}/#faq`], ["Privacy Policy", `${SITE}/privacy`], ["Terms of Service", `${SITE}/terms`],
];
const SUITE_PLAIN: [string, string][] = [["How it works", `${SITE}/#how`], ["Pricing", `${SITE}/#pricing`]];
const SUITE_AFTER: [string, string][] = [["About", `${SITE}/about`], ["Our Story", `${SITE}/story`], ["Contact", `${SITE}/contact`]];

type MenuItem = { title: string; desc?: string; href: string; icon?: React.ReactNode; tint?: string };

const channelTile = (channel: string) => <ChannelIcon channel={channel} className="h-6 w-6" />;
const lucideTile = (I: LucideIcon) => <I size={20} />;

const CHANNEL_ITEMS: MenuItem[] = [
  { title: "Website AI Chatbot", desc: "Turn visitors into leads", href: "/website-ai-chatbot", icon: channelTile("website") },
  { title: "WhatsApp AI Automation", desc: "Reply to every WhatsApp message", href: "/whatsapp-ai-automation", icon: channelTile("whatsapp") },
  { title: "Instagram AI Automation", desc: "Turn DMs into qualified leads", href: "/instagram-ai-automation", icon: channelTile("instagram") },
  { title: "Messenger AI Automation", desc: "Answer your Page's messages", href: "/facebook-messenger-ai-automation", icon: channelTile("messenger") },
];
const CAPABILITY_ITEMS: MenuItem[] = [
  { title: "Lead capture & scoring", desc: "Hot, Warm or Cold with a summary", href: "/features/lead-scoring", icon: lucideTile(Users), tint: "#c026d3" },
  { title: "Human takeover", desc: "Step in with one click", href: "/features/human-takeover", icon: lucideTile(Hand), tint: "#059669" },
  { title: "Knowledge base", desc: "Learns from your text and PDFs", href: "/features/knowledge-base", icon: lucideTile(BookOpen), tint: "#7c3aed" },
  { title: "Analytics", desc: "See what your AI is delivering", href: "/features/analytics", icon: lucideTile(BarChart3), tint: "#0d9488" },
];
const PLATFORM_ITEMS: MenuItem[] = [
  { title: "How it works", desc: "From sign-up to your first reply", href: "/platform/how-it-works", icon: lucideTile(PlayCircle), tint: "#4f46e5" },
  { title: "Dashboard", desc: "Conversations, leads and agents", href: "/platform/dashboard", icon: lucideTile(LayoutDashboard), tint: "#7c3aed" },
  { title: "All channels", desc: "Website, WhatsApp, Instagram, Messenger", href: "/platform/channels", icon: lucideTile(Network), tint: "#0284c7" },
  { title: "Security & data", desc: "How your data is protected", href: "/platform/security", icon: lucideTile(ShieldCheck), tint: "#059669" },
];
const CUSTOMER_ITEMS: MenuItem[] = USE_CASES.map((u) => ({
  title: u.name, href: `/use-cases/${u.id}`, icon: <UseCaseIcon name={u.icon} size={20} />, tint: u.color,
}));
const LEARN_ITEMS: MenuItem[] = [
  { title: "Help centre", desc: "Guides and answers", href: "/help", icon: lucideTile(BookOpen), tint: "#4f46e5" },
  { title: "FAQ", desc: "Common questions, answered", href: "/faq", icon: lucideTile(Sparkles), tint: "#7c3aed" },
  { title: "Getting started", desc: "Go live in minutes", href: "/platform/how-it-works", icon: lucideTile(PlayCircle), tint: "#0284c7" },
  { title: "DigiDARA AI Academy ↗", desc: "Learn AI for business", href: ACADEMY_URL, icon: lucideTile(Sparkles), tint: "#ea580c" },
];
const COMPANY_ITEMS: MenuItem[] = [
  { title: "Contact us", href: "/contact" }, { title: "Privacy Policy", href: "/privacy" }, { title: "Terms of Service", href: "/terms" },
  { title: "Refund Policy", href: "/refund" }, { title: "Cookies", href: "/cookies" }, { title: "Data deletion", href: "/data-deletion" },
];

const Chevron = ({ open = false }: { open?: boolean }) => (
  <svg width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.4} aria-hidden style={{ transform: open ? "rotate(180deg)" : "none", transition: "transform .2s" }}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
);

function NavItem({ item, compact = false, onNavigate }: { item: MenuItem; compact?: boolean; onNavigate: () => void }) {
  const tile = (
    <span className="nd-tile" style={item.tint ? ({ "--t": item.tint } as React.CSSProperties) : undefined} data-tinted={item.tint ? "true" : undefined}>{item.icon}</span>
  );
  const text = (
    <span className="nd-text">
      <b>{item.title}</b>
      {item.desc && <small>{item.desc}</small>}
    </span>
  );
  const cls = `nd-item ${compact ? "nd-compact" : ""} ${item.icon ? "" : "nd-plain"}`;
  return isExternal(item.href)
    ? <a className={cls} href={item.href} target="_blank" rel="noopener noreferrer" onClick={onNavigate}>{item.icon && tile}{text}</a>
    : <Link className={cls} href={item.href} onClick={onNavigate}>{item.icon && tile}{text}</Link>;
}

/** Hover / click dropdown. Open state is owned by the header so only one menu is open at a time and every
 *  navigation (or Esc, or a click outside) closes it. */
function NavDropdown({ id, label, open, setOpen, align = "left", wide = false, children }: {
  id: string; label: string; open: string | null; setOpen: (v: string | null) => void; align?: "left" | "right"; wide?: boolean; children: React.ReactNode;
}) {
  const isOpen = open === id;
  return (
    <div className="nd" data-open={isOpen} onMouseEnter={() => setOpen(id)} onMouseLeave={() => setOpen(null)}>
      <button type="button" className="sn-link nd-btn" aria-haspopup="true" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : id)}>
        {label} <Chevron open={isOpen} />
      </button>
      {isOpen && (
        <div className={`nd-panel ${align === "right" ? "nd-right" : ""} ${wide ? "nd-wide" : ""}`}>
          <div className="nd-card">{children}</div>
        </div>
      )}
    </div>
  );
}

/** Two-level header shared with the other BizDARA products: the suite bar (same links as bizdara.com) on top, and
 *  this product's own bar below it, which sticks to the top while the page scrolls. Used by the home page, the
 *  automation pages, login / sign-up and the policy pages. */
export function SiteNavbar() {
  const [menu, setMenu] = useState(false);
  const [mega, setMega] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const [cat, setCat] = useState("all");
  const headerRef = useRef<HTMLElement>(null);
  const pathname = usePathname();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { setMenu(false); setMega(false); setOpen(null); } };
    // the menus stay open until: ✕, Esc, a click outside the header, a navigation, or hovering another menu item
    const onDown = (e: MouseEvent) => { if (headerRef.current && !headerRef.current.contains(e.target as Node)) { setMega(false); setOpen(null); } };
    const onHash = () => { setOpen(null); setMenu(false); };
    window.addEventListener("hashchange", onHash);
    window.addEventListener("keydown", onKey);
    window.addEventListener("mousedown", onDown);
    return () => { window.removeEventListener("keydown", onKey); window.removeEventListener("mousedown", onDown); window.removeEventListener("hashchange", onHash); };
  }, []);

  // close every menu whenever the page changes
  useEffect(() => { setOpen(null); setMega(false); setMenu(false); }, [pathname]);

  const close = () => { setMenu(false); setOpen(null); };
  const ext = isExternal;
  const megaItems = MEGA_CATS.find((c) => c.id === cat)!.ids.map((id) => SUITE_PRODUCTS.find((p) => p.id === id)!);
  const cardLink = (p: SuiteProduct, children: React.ReactNode) => {
    const style = { "--c": p.color } as React.CSSProperties;
    return ext(p.url)
      ? <a key={p.id} className="bz-card" style={style} href={p.url} onClick={() => setMega(false)}>{children}</a>
      : <Link key={p.id} className="bz-card" style={style} href={p.url} onClick={() => setMega(false)}>{children}</Link>;
  };

  return (
    <header className="sn" ref={headerRef}>
      {/* 1 — BizDARA main-site navbar (identical to bizdara.com) */}
      <div className="bz">
        <div className="bz-wrap">
          <div className="bz-inner">
            <a className="bz-logo" href={SITE} aria-label="BizDARA home"><img src="/brand/bizdara-logo-light.png" alt="BizDARA" /></a>
            <nav className="bz-links" aria-label="BizDARA suite">
              <div className="bz-dd">
                <button type="button" className={`bz-dd-btn ${mega ? "is-open" : ""}`} aria-expanded={mega} onClick={() => { if (!mega) setCat("all"); setMega((m) => !m); }}>
                  Products <ChevronDown size={14} style={{ transform: mega ? "rotate(180deg)" : "none", transition: "transform .2s" }} />
                </button>
              </div>
              <div className="bz-dd" onMouseEnter={() => setMega(false)}>
                <button type="button" className="bz-dd-btn">Solutions <ChevronDown size={14} /></button>
                <div className="bz-dd-menu">
                  {SOLUTIONS.map(([n, id]) => <a key={id} href={`${SITE}/solutions#${id}`}>{n}</a>)}
                  <a href={`${SITE}/solutions`} className="bz-dd-all">View all solutions →</a>
                </div>
              </div>
              {SUITE_PLAIN.map(([l, h]) => <a key={l} href={h} onMouseEnter={() => setMega(false)}>{l}</a>)}
              <div className="bz-dd" onMouseEnter={() => setMega(false)}>
                <button type="button" className="bz-dd-btn">Resources <ChevronDown size={14} /></button>
                <div className="bz-dd-menu" style={{ minWidth: 220 }}>{RESOURCES.map(([l, h]) => <a key={l} href={h}>{l}</a>)}</div>
              </div>
              {SUITE_AFTER.map(([l, h]) => <a key={l} href={h} onMouseEnter={() => setMega(false)}>{l}</a>)}
            </nav>
            <div className="bz-actions">
              <a href={`${SITE}/#pricing`} className="bz-btn">Start free trial</a>
            </div>
          </div>
        </div>

        {mega && (
          <div className="bz-mega">
            <div className="bz-mega-top">
              <b>BizDARA AI Business Suite</b>
              <a href={`${SITE}/#products`} onClick={() => setMega(false)}>Explore all products <ArrowRight size={15} /></a>
              <button type="button" className="bz-mega-x" onClick={() => setMega(false)} aria-label="Close menu"><X size={20} /></button>
            </div>
            <div className="bz-mega-body">
              <div className="bz-mega-side">
                {MEGA_CATS.map((c) => (
                  <button key={c.id} type="button" className={cat === c.id ? "on" : ""} onClick={() => setCat(c.id)}>
                    {c.label}
                    <ChevronRight size={16} />
                  </button>
                ))}
                <a href={`${SITE}/#products`} className="bz-mega-all" onClick={() => setMega(false)}>Explore all products <ArrowRight size={16} /></a>
              </div>
              <div className="bz-mega-main">
                <h3>{MEGA_CATS.find((c) => c.id === cat)!.label}</h3>
                <div className="bz-mega-grid">
                  {megaItems.map((p) => {
                    const Icon = ICONS[p.id];
                    return cardLink(p, (
                      <>
                        <div className="bz-card-head">
                          <span style={{ color: p.color, background: `${p.color}1f` }}><Icon size={26} /></span>
                          <b>{p.name}</b>
                          {p.soon && <em className="bz-soon">Soon</em>}
                        </div>
                        <p>{p.short}</p>
                        <span className="bz-card-link">{p.soon ? "Get early access" : "Try now"} <ChevronRight size={15} /></span>
                      </>
                    ));
                  })}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* 2 — product bar */}
      <div className="sn-sub">
        <div className="sn-wrap sn-sub-in">
          <Link className="sn-prod" href="/" onClick={close} aria-label="BizDARA Automation home">
            <svg className="sn-prod-mark" viewBox="0 0 48 48" fill="none" aria-hidden>
              <path d="M10 8h28a6 6 0 016 6v16a6 6 0 01-6 6H25l-9 7v-7h-6a6 6 0 01-6-6V14a6 6 0 016-6z" stroke="#0b2058" strokeWidth="3.2" strokeLinejoin="round" />
              <path d="M26 14l-8 11h6l-2 8 9-12h-6l1-7z" fill="#006bfe" stroke="#006bfe" strokeWidth="1.6" strokeLinejoin="round" />
              <circle cx="41" cy="9" r="4" fill="#ff8a00" />
            </svg>
            <span className="sn-prod-name"><small><i>BIZ</i><i>DARA</i></small><b>Automation</b></span>
          </Link>

          <nav className="sn-prod-links" aria-label="Automation sections">
            <NavDropdown id="features" label="Features" open={open} setOpen={setOpen} wide>
              <div className="nd-cols">
                <div>
                  <p className="nd-h">Automations</p>
                  {CHANNEL_ITEMS.map((i) => <NavItem key={i.title} item={i} onNavigate={close} />)}
                </div>
                <div>
                  <p className="nd-h">Capabilities</p>
                  {CAPABILITY_ITEMS.map((i) => <NavItem key={i.title} item={i} onNavigate={close} />)}
                </div>
              </div>
              <Link className="nd-foot" href="/features" onClick={close}>See all features <ArrowRight size={15} /></Link>
            </NavDropdown>
            <Link href="/pricing" className={pathname === "/pricing" ? "on" : ""} aria-current={pathname === "/pricing" ? "page" : undefined} onMouseEnter={() => setOpen(null)}>Pricing</Link>
            <NavDropdown id="platform" label="Platform" open={open} setOpen={setOpen}>
              {PLATFORM_ITEMS.map((i) => <NavItem key={i.title} item={i} onNavigate={close} />)}
            </NavDropdown>
            <NavDropdown id="customers" label="Customers" open={open} setOpen={setOpen} wide>
              <p className="nd-h">Use cases by industry</p>
              <div className="nd-grid">
                {CUSTOMER_ITEMS.map((i) => <NavItem key={i.title} item={i} compact onNavigate={close} />)}
              </div>
              <Link className="nd-foot" href="/use-cases" onClick={close}>Explore all use cases <ArrowRight size={15} /></Link>
            </NavDropdown>
            <NavDropdown id="resources" label="Resources" open={open} setOpen={setOpen} align="right" wide>
              <div className="nd-cols">
                <div>
                  <p className="nd-h">Learn</p>
                  {LEARN_ITEMS.map((i) => <NavItem key={i.title} item={i} onNavigate={close} />)}
                </div>
                <div>
                  <p className="nd-h">Company & legal</p>
                  {COMPANY_ITEMS.map((i) => <NavItem key={i.title} item={i} onNavigate={close} />)}
                </div>
              </div>
            </NavDropdown>
          </nav>

          <div className="sn-prod-cta">
            <Link className="sn-signin" href="/login">Log in</Link>
            <Link className="sn-get" href="/signup">Get started
              <svg width="15" height="15" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.4} aria-hidden><path strokeLinecap="round" strokeLinejoin="round" d="M5 12h14m-6-6l6 6-6 6" /></svg>
            </Link>
            <button type="button" className="sn-burger" aria-label={menu ? "Close menu" : "Open menu"} aria-expanded={menu} onClick={() => setMenu((o) => !o)}>
              <svg width="22" height="22" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2} aria-hidden>
                <path strokeLinecap="round" strokeLinejoin="round" d={menu ? "M6 18L18 6M6 6l12 12" : "M4 6h16M4 12h16M4 18h16"} />
              </svg>
            </button>
          </div>
        </div>

        {/* mobile drawer (inside the sticky bar so it opens from wherever you are) */}
        <div className={`sn-drawer ${menu ? "open" : ""}`}>
          <div className="sn-wrap">
            <p>Automations</p>
            {CHANNEL_ITEMS.map((i) => <Link key={i.title} href={i.href} onClick={close}>{i.title}</Link>)}
            <p>Explore</p>
            <Link href="/features" onClick={close}>Features</Link>
            <Link href="/pricing" onClick={close}>Pricing</Link>
            {PLATFORM_ITEMS.map((i) => <Link key={i.title} href={i.href} onClick={close}>{i.title}</Link>)}
            <Link href="/use-cases" onClick={close}>Use cases by industry</Link>
            <p>Resources</p>
            {[...LEARN_ITEMS, ...COMPANY_ITEMS].map((i) => isExternal(i.href) ? <a key={i.title} href={i.href} target="_blank" rel="noopener noreferrer">{i.title}</a> : <Link key={i.title} href={i.href} onClick={close}>{i.title}</Link>)}
            <Link href="/login" onClick={close}>Log in</Link>
            <p>BizDARA suite</p>
            {SUITE_PRODUCTS.filter((p) => ext(p.url)).map((p) => <a key={p.id} href={p.url}>{p.name}{p.soon ? " (soon)" : ""}</a>)}
            {[...SUITE_PLAIN, ...SUITE_AFTER].map(([l, h]) => <a key={l} href={h}>{l}</a>)}
            <a className="sn-trial sn-trial-m" href={`${SITE}/#pricing`}>Start free trial</a>
          </div>
        </div>
      </div>
    </header>
  );
}
