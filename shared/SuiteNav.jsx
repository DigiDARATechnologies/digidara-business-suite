import { useEffect, useRef, useState } from "react";
import { ChevronDown, ChevronRight, Menu, X, ArrowRight } from "lucide-react";
import { PRODUCTS, UPCOMING, SOLUTIONS } from "../src/data.js";
import "./suite-nav.css";

// In local dev the suite site runs on :5173; in production the links are relative to bizdara.com.
const SITE = typeof window !== "undefined" && window.location.hostname === "localhost" ? "http://localhost:5173" : "";
const abs = (u) => (u.startsWith("/") ? `${SITE}${u}` : u);

const MEGA_CATS = [
  { id: "all", label: "All products", ids: ["chatbot", "whatsapp", "instagram", "messenger", "voice", "ivr", "crm", "people", "finance"] },
  { id: "chat", label: "Chat & social automation", ids: ["chatbot", "whatsapp", "instagram", "messenger"] },
  { id: "voice", label: "Voice & calls", ids: ["voice", "ivr"] },
  { id: "crm", label: "CRM & sales", ids: ["crm"] },
  { id: "soon", label: "Coming soon", ids: ["people", "finance"] },
];
const RESOURCES = [["Help centre", "/help"], ["FAQ", "/#faq"], ["Privacy Policy", "/privacy"], ["Terms of Service", "/terms"]];
const PLAIN = [["How it works", "/#how"], ["Pricing", "/pricing"]];
const PLAIN_AFTER = [["About", "/about"], ["Our Story", "/story"], ["Contact", "/contact"]];


/** Line-art product marks, same construction as the BizDARA Automation mark: navy outline, blue glyph, orange dot. */
const NAVY = "#0b2058", BLUE = "#006bfe", ORANGE = "#ff8a00";
function ProductMark({ kind }) {
  return (
    <svg className="sn-prod-mark" viewBox="0 0 48 48" fill="none" aria-hidden>
      {kind === "ivr" ? (
        <>
          <path d="M10 8h28a6 6 0 016 6v16a6 6 0 01-6 6H25l-9 7v-7h-6a6 6 0 01-6-6V14a6 6 0 016-6z" stroke={NAVY} strokeWidth="3.2" strokeLinejoin="round" />
          {[15, 22, 29].flatMap((x) => [14, 21, 28].map((y) => <circle key={`${x}-${y}`} cx={x} cy={y} r="2.3" fill={BLUE} />))}
        </>
      ) : kind === "voice" ? (
        <>
          <path d="M10 8h28a6 6 0 016 6v16a6 6 0 01-6 6H25l-9 7v-7h-6a6 6 0 01-6-6V14a6 6 0 016-6z" stroke={NAVY} strokeWidth="3.2" strokeLinejoin="round" />
          <path d="M16 15.5c0-.8.6-1.5 1.4-1.5h2.2c.7 0 1.2.4 1.4 1l.9 2.7c.2.6 0 1.2-.5 1.6l-1.2.9a9.5 9.5 0 004.3 4.3l.9-1.2c.4-.5 1-.7 1.6-.5l2.7.9c.6.2 1 .7 1 1.4v2.2c0 .8-.7 1.4-1.5 1.4C21.7 29.8 16 24.1 16 15.5z" fill={BLUE} stroke={BLUE} strokeWidth="1.2" strokeLinejoin="round" />
          <path d="M29 14.5a6.5 6.5 0 014.5 4.5M29 10.5a10.5 10.5 0 017.5 7.5" stroke={BLUE} strokeWidth="2.2" strokeLinecap="round" />
        </>
      ) : (
        <>
          <path d="M10 8h28a6 6 0 016 6v16a6 6 0 01-6 6H25l-9 7v-7h-6a6 6 0 01-6-6V14a6 6 0 016-6z" stroke={NAVY} strokeWidth="3.2" strokeLinejoin="round" />
          <circle cx="24" cy="17.5" r="4.2" fill={BLUE} stroke={BLUE} strokeWidth="1.4" />
          <path d="M15.5 30c.6-4.6 3.8-7 8.5-7s7.9 2.4 8.5 7z" fill={BLUE} stroke={BLUE} strokeWidth="1.4" strokeLinejoin="round" />
          <circle cx="14" cy="21" r="2.6" fill={BLUE} opacity=".55" />
          <circle cx="34" cy="21" r="2.6" fill={BLUE} opacity=".55" />
        </>
      )}
      <circle cx="41" cy="9" r="4" fill={ORANGE} />
    </svg>
  );
}

/** One dropdown item (tinted icon tile + title + optional description), like the Automation product bar. */
function NavItem({ item, compact = false, onNavigate }) {
  const cls = `nd-item ${compact ? "nd-compact" : ""} ${item.icon ? "" : "nd-plain"}`;
  return (
    <a className={cls} href={item.href} onClick={onNavigate}>
      {item.icon && <span className="nd-tile" style={item.tint ? { "--t": item.tint } : undefined} data-tinted={item.tint ? "true" : undefined}>{item.icon}</span>}
      <span className="nd-text"><b>{item.title}</b>{item.desc && <small>{item.desc}</small>}</span>
    </a>
  );
}

/**
 * product.menu = [ { label, href }                                   plain link
 *                | { label, wide?, align?, cols?: [{ heading, items }], grid?: { heading, items }, items?, foot?: { label, href } } ]
 */
function ProductMenu({ menu, open, setOpen, close, current }) {
  return menu.map((m) => {
    if (!m.cols && !m.grid && !m.items) {
      const on = current === m.href.replace(/\/+$/, "");
      return <a key={m.label} href={m.href} className={on ? "on" : ""} aria-current={on ? "page" : undefined} onMouseEnter={() => setOpen(null)}>{m.label}</a>;
    }
    const isOpen = open === m.label;
    return (
      <div key={m.label} className="nd" data-open={isOpen} onMouseEnter={() => setOpen(m.label)} onMouseLeave={() => setOpen(null)}>
        <button type="button" className="sn-link nd-btn" aria-haspopup="true" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : m.label)}>
          {m.label} <ChevronDown size={14} style={{ transform: isOpen ? "rotate(180deg)" : "none", transition: "transform .2s" }} />
        </button>
        {isOpen && (
          <div className={`nd-panel ${m.align === "right" ? "nd-right" : ""} ${m.wide ? "nd-wide" : ""}`}>
            <div className="nd-card">
              {m.cols && (
                <div className="nd-cols">
                  {m.cols.map((c) => (
                    <div key={c.heading}>
                      <p className="nd-h">{c.heading}</p>
                      {c.items.map((i) => <NavItem key={i.title} item={i} onNavigate={close} />)}
                    </div>
                  ))}
                </div>
              )}
              {m.grid && (
                <>
                  <p className="nd-h">{m.grid.heading}</p>
                  <div className="nd-grid">{m.grid.items.map((i) => <NavItem key={i.title} item={i} compact onNavigate={close} />)}</div>
                </>
              )}
              {m.items && m.items.map((i) => <NavItem key={i.title} item={i} onNavigate={close} />)}
              {m.foot && <a className="nd-foot" href={m.foot.href} onClick={close}>{m.foot.label} <ArrowRight size={15} /></a>}
            </div>
          </div>
        )}
      </div>
    );
  });
}

/**
 * Two-level header, like Zoho:
 *  1) the BizDARA suite bar (same links as the main site)
 *  2) the product bar (product name + its own links + sign in / get started)
 * product = { name, links: [[label, href]], signIn: [label, href], cta: [label, href] }
 */
export default function SuiteNav({ product, logo }) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState("");
  const [mega, setMega] = useState(false);
  const [menuOpen, setMenuOpen] = useState(null);
  const [cat, setCat] = useState("all");
  const headerRef = useRef(null);
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  // highlight the product link of the section currently in view
  useEffect(() => {
    const ids = product.links.map(([, h]) => h).filter((h) => h.startsWith("#")).map((h) => h.slice(1));
    const els = ids.map((id) => document.getElementById(id)).filter(Boolean);
    if (!els.length) return undefined;
    const onScroll = () => {
      const y = window.scrollY + 140;
      let cur = "";
      els.forEach((el) => { if (el.offsetTop <= y) cur = el.id; });
      setActive(cur);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [product.links]);
  useEffect(() => {
    const onKey = (e) => { if (e.key === "Escape") { setMega(false); setMenuOpen(null); } };
    const onDown = (e) => { if (headerRef.current && !headerRef.current.contains(e.target)) { setMega(false); setMenuOpen(null); } };
    window.addEventListener("keydown", onKey); window.addEventListener("mousedown", onDown);
    return () => { window.removeEventListener("keydown", onKey); window.removeEventListener("mousedown", onDown); };
  }, []);
  const close = () => setOpen(false);
  const megaItems = MEGA_CATS.find((c) => c.id === cat).ids.map((id) => [...PRODUCTS, ...UPCOMING].find((p) => p.id === id));
  const all = [
    ...PRODUCTS.map((p) => [p.name, p.url, false]),
    ...UPCOMING.map((p) => [p.name, p.url, true]),
  ];

  return (
    <header className="sn" ref={headerRef}>
      {/* 1 — suite bar with Products mega menu (same as the main site) */}
      <div className="bz">
        <div className="bz-wrap">
          <div className="bz-inner">
            <a className="bz-logo" href={abs("/")} aria-label="BizDARA home"><img src={logo} alt="BizDARA" /></a>
            <nav className="bz-links" aria-label="BizDARA suite">
              <div className="bz-dd">
                <button type="button" className={`bz-dd-btn ${mega ? "is-open" : ""}`} aria-expanded={mega} onClick={() => { if (!mega) setCat("all"); setMega((m) => !m); }}>
                  Products <ChevronDown size={14} style={{ transform: mega ? "rotate(180deg)" : "none", transition: "transform .2s" }} />
                </button>
              </div>
              <div className="bz-dd" onMouseEnter={() => setMega(false)}>
                <button type="button" className="bz-dd-btn">Solutions <ChevronDown size={14} /></button>
                <div className="bz-dd-menu">
                  {SOLUTIONS.map((s) => <a key={s.id} href={abs(`/solutions#${s.id}`)}>{s.name}</a>)}
                  <a className="bz-dd-all" href={abs("/solutions")}>View all solutions →</a>
                </div>
              </div>
              {PLAIN.map(([l, h]) => <a key={l} href={abs(h)} onMouseEnter={() => setMega(false)}>{l}</a>)}
              <div className="bz-dd" onMouseEnter={() => setMega(false)}>
                <button type="button" className="bz-dd-btn">Resources <ChevronDown size={14} /></button>
                <div className="bz-dd-menu" style={{ minWidth: 220 }}>{RESOURCES.map(([l, h]) => <a key={l} href={abs(h)}>{l}</a>)}</div>
              </div>
              {PLAIN_AFTER.map(([l, h]) => <a key={l} href={abs(h)} onMouseEnter={() => setMega(false)}>{l}</a>)}
            </nav>
            <div className="bz-actions"><a href={abs("/pricing")} className="bz-btn">Start free trial</a></div>
          </div>
        </div>

        {mega && (
          <div className="bz-mega">
            <div className="bz-mega-top">
              <b>BizDARA AI Business Suite</b>
              <a href={abs("/#products")} onClick={() => setMega(false)}>Explore all products <ArrowRight size={15} /></a>
              <button type="button" className="bz-mega-x" onClick={() => setMega(false)} aria-label="Close menu"><X size={20} /></button>
            </div>
            <div className="bz-mega-body">
              <div className="bz-mega-side">
                {MEGA_CATS.map((c) => (
                  <button key={c.id} type="button" className={cat === c.id ? "on" : ""} onClick={() => setCat(c.id)}>
                    {c.label}<ChevronRight size={16} />
                  </button>
                ))}
                <a href={abs("/#products")} className="bz-mega-all" onClick={() => setMega(false)}>Explore all products <ArrowRight size={16} /></a>
              </div>
              <div className="bz-mega-main">
                <h3>{MEGA_CATS.find((c) => c.id === cat).label}</h3>
                <div className="bz-mega-grid">
                  {megaItems.map((p) => {
                    const Icon = p.icon;
                    return (
                      <a key={p.id} className="bz-card" style={{ "--c": p.color }} href={abs(p.url)} onClick={() => setMega(false)}>
                        <div className="bz-card-head">
                          <span style={{ color: p.color, background: `${p.color}1f` }}><Icon size={26} /></span>
                          <b>{p.name}</b>
                          {p.soon && <em className="bz-soon">Soon</em>}
                        </div>
                        <p>{p.short}</p>
                        <span className="bz-card-link">{p.soon ? "Get early access" : "Try now"} <ChevronRight size={15} /></span>
                      </a>
                    );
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
          <a className="sn-prod" href={product.home || "#top"} onClick={close}>
            <ProductMark kind={product.mark} />
            <span className="sn-prod-name"><small><i>BIZ</i><i>DARA</i></small><b>{product.name}</b></span>
          </a>
          <nav className="sn-prod-links" aria-label={`${product.name} sections`}>
            {product.menu
              ? <ProductMenu menu={product.menu} open={menuOpen} setOpen={(v) => { setMenuOpen(v); if (v) setMega(false); }} close={() => { close(); setMenuOpen(null); }} current={typeof window !== "undefined" ? window.location.pathname.replace(/\/+$/, "") : ""} />
              : product.links.map(([l, h]) => <a key={l} href={h} className={active === h.slice(1) ? "on" : ""} aria-current={active === h.slice(1) ? "true" : undefined}>{l}</a>)}
          </nav>
          <div className="sn-prod-cta">
            {product.signIn && <a className="sn-signin" href={product.signIn[1]}>{product.signIn[0]}</a>}
            <a className="sn-get" href={product.cta[1]}>{product.cta[0]} <ArrowRight size={15} /></a>
            <button type="button" className="sn-burger" aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
              {open ? <X size={22} /> : <Menu size={22} />}
            </button>
          </div>
        </div>

        {/* mobile drawer (inside the sticky bar so it opens from wherever you are) */}
        <div className={`sn-drawer ${open ? "open" : ""}`}>
          <div className="sn-wrap">
            <p>BizDARA {product.name}</p>
            {product.links.map(([l, h]) => <a key={l} href={h} onClick={close}>{l}</a>)}
            <p>BizDARA suite</p>
            {all.map(([n, u, s]) => <a key={n} href={abs(u)}>{n}{s ? " (soon)" : ""}</a>)}
            {[...PLAIN, ...PLAIN_AFTER].map(([l, h]) => <a key={l} href={abs(h)}>{l}</a>)}
            <a className="sn-trial sn-trial-m" href={abs("/pricing")}>Start free trial</a>
          </div>
        </div>
      </div>

    </header>
  );
}
