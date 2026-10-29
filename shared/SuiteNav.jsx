import { useEffect, useState } from "react";
import { ChevronDown, Menu, X, ArrowRight } from "lucide-react";
import { PRODUCTS, UPCOMING, SOLUTIONS } from "../src/data.js";
import "./suite-nav.css";

// In local dev the suite site runs on :5173; in production the links are relative to bizdara.com.
const SITE = typeof window !== "undefined" && window.location.hostname === "localhost" ? "http://localhost:5173" : "";
const abs = (u) => (u.startsWith("/") ? `${SITE}${u}` : u);

const RESOURCES = [["Help centre", "/help"], ["FAQ", "/#faq"], ["Privacy Policy", "/privacy"], ["Terms of Service", "/terms"]];
const PLAIN = [["How it works", "/#how"], ["Pricing", "/#pricing"]];
const PLAIN_AFTER = [["About", "/about"], ["Our Story", "/story"], ["Contact", "/contact"]];

/**
 * Two-level header, like Zoho:
 *  1) the BizDARA suite bar (same links as the main site)
 *  2) the product bar (product name + its own links + sign in / get started)
 * product = { name, links: [[label, href]], signIn: [label, href], cta: [label, href] }
 */
export default function SuiteNav({ product, logo }) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState("");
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
  const close = () => setOpen(false);
  const all = [
    ...PRODUCTS.map((p) => [p.name, p.url, false]),
    ...UPCOMING.map((p) => [p.name, p.url, true]),
  ];

  return (
    <header className="sn">
      {/* 1 — suite bar */}
      <div className="sn-top">
        <div className="sn-wrap sn-top-in">
          <a className="sn-logo" href={abs("/")} aria-label="BizDARA home"><img src={logo} alt="BizDARA" /></a>

          <nav className="sn-main" aria-label="BizDARA suite">
            <div className="sn-dd">
              <button type="button" className="sn-link">Products <ChevronDown size={14} /></button>
              <div className="sn-menu sn-menu-wide">
                {all.map(([n, u, s]) => (
                  <a key={n} href={abs(u)}>{n}{s && <em>Soon</em>}</a>
                ))}
              </div>
            </div>
            <div className="sn-dd">
              <button type="button" className="sn-link">Solutions <ChevronDown size={14} /></button>
              <div className="sn-menu">
                {SOLUTIONS.map((s) => <a key={s.id} href={abs(`/solutions#${s.id}`)}>{s.name.replace("DigiDARA for ", "")}</a>)}
                <a className="sn-all" href={abs("/solutions")}>View all solutions →</a>
              </div>
            </div>
            {PLAIN.map(([l, h]) => <a key={l} className="sn-link" href={abs(h)}>{l}</a>)}
            <div className="sn-dd">
              <button type="button" className="sn-link">Resources <ChevronDown size={14} /></button>
              <div className="sn-menu">{RESOURCES.map(([l, h]) => <a key={l} href={abs(h)}>{l}</a>)}</div>
            </div>
            {PLAIN_AFTER.map(([l, h]) => <a key={l} className="sn-link" href={abs(h)}>{l}</a>)}
          </nav>

          <a className="sn-trial" href={abs("/#pricing")}>Start free trial</a>
        </div>
      </div>

      {/* 2 — product bar */}
      <div className="sn-sub">
        <div className="sn-wrap sn-sub-in">
          <a className="sn-prod" href="#top" onClick={close}>
            <span className="sn-prod-tile">{product.icon}</span>
            <span className="sn-prod-name"><small>BizDARA</small><b>{product.name}</b></span>
          </a>
          <nav className="sn-prod-links" aria-label={`${product.name} sections`}>
            {product.links.map(([l, h]) => <a key={l} href={h} className={active === h.slice(1) ? "on" : ""} aria-current={active === h.slice(1) ? "true" : undefined}>{l}</a>)}
          </nav>
          <div className="sn-prod-cta">
            <a className="sn-signin" href={product.signIn[1]}>{product.signIn[0]}</a>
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
            <a className="sn-trial sn-trial-m" href={abs("/#pricing")}>Start free trial</a>
          </div>
        </div>
      </div>

    </header>
  );
}
