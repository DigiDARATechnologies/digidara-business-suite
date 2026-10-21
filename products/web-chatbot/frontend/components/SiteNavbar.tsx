"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { AUTOMATIONS } from "../lib/marketing";
import { BrandLogo } from "./BrandLogo";
import { ThemeToggle } from "./ThemeToggle";
import { ChannelIcon } from "./ui";

// The anchors live on "/", so they are absolute and work from every page.
const NAV = [
  { label: "How it works", href: "/#how" },
  { label: "Pricing", href: "/#pricing" },
  { label: "FAQ", href: "/#faq" },
  { label: "Help", href: "/help" },
];

/** Navbar shared by the home page, the automation pages, login / sign-up and the policy pages. The logo is large at
 *  the top of the page and shrinks once you scroll, so a sticky bar never takes over the screen. */
export function SiteNavbar() {
  const [menu, setMenu] = useState(false);
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const dropdown = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 40);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!dropdown.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", esc); };
  }, [open]);

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-white/85 backdrop-blur-xl dark:bg-[#070716]/85">
      <div className={`mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 transition-[padding] duration-300 sm:px-8 ${scrolled ? "py-2" : "py-3 sm:py-4"}`}>
        <Link href="/" aria-label="DigiDARA Automation home" className="shrink-0">
          <BrandLogo className={`transition-all duration-300 ${scrolled ? "h-11 sm:h-12" : "h-12 sm:h-16 lg:h-20"}`} />
        </Link>

        <nav className="hidden items-center gap-7 lg:flex" aria-label="Main">
          <div className="relative" ref={dropdown}>
            <button
              type="button"
              onClick={() => setOpen((v) => !v)}
              aria-expanded={open}
              aria-haspopup="true"
              className="flex items-center gap-1.5 text-sm font-medium text-fg-2 transition hover:text-fg"
            >
              Automations
              <svg className={`h-4 w-4 transition ${open ? "rotate-180" : ""}`} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}><path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" /></svg>
            </button>
            {open && (
              <div className="absolute left-1/2 top-full z-50 mt-4 w-[22rem] -translate-x-1/2 rounded-2xl border border-line bg-white p-2 shadow-2xl dark:bg-[#0f0f2a]">
                {AUTOMATIONS.map((a) => (
                  <Link key={a.slug} href={`/${a.slug}`} onClick={() => setOpen(false)} className="flex items-start gap-3 rounded-xl p-3 transition hover:bg-hover">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-line bg-white dark:bg-white/5"><ChannelIcon channel={a.channel} className="h-6 w-6" /></span>
                    <span>
                      <span className="block text-sm font-bold text-fg">{a.name}</span>
                      <span className="mt-0.5 block text-xs leading-5 text-fg-3">{a.short}</span>
                    </span>
                  </Link>
                ))}
              </div>
            )}
          </div>
          {NAV.map((l) => (
            <Link key={l.href} href={l.href} className="text-sm font-medium text-fg-2 transition hover:text-fg">{l.label}</Link>
          ))}
        </nav>

        <div className="flex items-center gap-2.5">
          <ThemeToggle />
          <Link href="/login" className="hidden px-2 text-sm font-semibold text-fg-2 transition hover:text-fg sm:inline">Log in</Link>
          <Link href="/signup" className="hidden rounded-xl bg-gradient-to-r from-indigo-600 to-fuchsia-600 px-5 py-2.5 text-sm font-bold text-white shadow-md shadow-indigo-500/25 transition hover:-translate-y-px sm:inline-flex">
            Start free trial
          </Link>
          <button
            type="button"
            onClick={() => setMenu((v) => !v)}
            aria-label="Toggle menu"
            aria-expanded={menu}
            className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-line bg-surface text-fg-2 lg:hidden"
          >
            <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d={menu ? "M6 18L18 6M6 6l12 12" : "M4 6h16M4 12h16M4 18h16"} />
            </svg>
          </button>
        </div>
      </div>

      {menu && (
        <div className="max-h-[75vh] overflow-y-auto border-t border-line bg-white px-5 py-4 dark:bg-[#0b0b22] lg:hidden">
          <nav className="flex flex-col gap-1" aria-label="Mobile">
            <p className="px-3 pb-1 pt-1 text-xs font-bold uppercase tracking-wider text-fg-3">Automations</p>
            {AUTOMATIONS.map((a) => (
              <Link key={a.slug} href={`/${a.slug}`} onClick={() => setMenu(false)} className="flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-semibold text-fg hover:bg-hover">
                <ChannelIcon channel={a.channel} className="h-6 w-6" />{a.name}
              </Link>
            ))}
            <div className="my-2 h-px bg-line" />
            {NAV.map((l) => (
              <Link key={l.href} href={l.href} onClick={() => setMenu(false)} className="rounded-lg px-3 py-2.5 text-sm font-medium text-fg-2 hover:bg-hover hover:text-fg">{l.label}</Link>
            ))}
            <div className="mt-2 flex gap-3">
              <Link href="/login" className="flex-1 rounded-xl border border-line px-4 py-2.5 text-center text-sm font-semibold text-fg">Log in</Link>
              <Link href="/signup" className="flex-1 rounded-xl bg-gradient-to-r from-indigo-600 to-fuchsia-600 px-4 py-2.5 text-center text-sm font-bold text-white">Start free</Link>
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}
