"use client";

import { useEffect, useState } from "react";
import { PhoneCall, Users, ArrowUpRight, X } from "lucide-react";
import { SITE } from "../../lib/suite";

// Sister BizDARA products. No prices on purpose: the cards only point to each product's own site.
export const SUITE_PROMOS = [
  {
    id: "voice",
    name: "BizDARA Voice AI",
    tag: "AI voice agents",
    text: "AI agents that call your leads, talk to them like a person, and hand you only the ones ready to buy.",
    url: `${SITE}/voiceai`,
    Icon: PhoneCall,
    tint: "zl-card-peach",
    color: "#ea580c",
  },
  {
    id: "crm",
    name: "BizDARA AI CRM",
    tag: "AI-powered CRM",
    text: "Every lead from every channel in one pipeline, scored by AI, with follow-ups that never get missed.",
    url: `${SITE}/crm`,
    Icon: Users,
    tint: "zl-card-blue",
    color: "#0a6cff",
  },
] as const;

/** Landing-page section: "Grow with the BizDARA suite". */
export function SuiteSection() {
  return (
    <section id="suite" className="zl-white relative z-10 scroll-mt-32 py-24">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="mx-auto mb-14 max-w-3xl text-center">
          <p className="mb-4 text-sm font-bold uppercase tracking-[0.18em] text-blue-700">More from BizDARA</p>
          <h2 className="text-balance text-4xl leading-[1.12] sm:text-[3.25rem]">Grow with the <span className="bg-gradient-to-r from-blue-600 via-indigo-600 to-violet-600 bg-clip-text text-transparent">BizDARA suite</span></h2>
          <span className="mx-auto mt-6 block h-[3px] w-12 rounded bg-blue-600" />
          <p className="mt-6 text-balance text-lg leading-8 text-fg-2 sm:text-xl">Your chatbot captures the lead. These two products help you call it back and close it.</p>
        </div>
        <div className="mx-auto grid max-w-5xl gap-6 md:grid-cols-2">
          {SUITE_PROMOS.map(({ id, name, tag, text, url, Icon, tint, color }) => (
            <a key={id} href={url} target="_blank" rel="noopener noreferrer" className={`group flex flex-col rounded-3xl p-9 transition duration-300 hover:-translate-y-1 hover:shadow-xl ${tint}`}>
              <span className="mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-white shadow-sm" style={{ color }}><Icon size={30} /></span>
              <p className="text-xs font-bold uppercase tracking-[0.16em]" style={{ color }}>{tag}</p>
              <h3 className="mt-2 text-3xl leading-tight text-fg">{name}</h3>
              <p className="mt-3 flex-1 text-lg leading-8 text-fg-2">{text}</p>
              <span className="mt-7 inline-flex items-center gap-2 text-sm font-bold uppercase tracking-wide text-blue-700">
                Visit {id === "voice" ? "Voice AI" : "AI CRM"} <ArrowUpRight size={18} className="transition group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
              </span>
            </a>
          ))}
        </div>
      </div>
    </section>
  );
}

const DISMISS_KEY = "suite-promo-dismissed";

/** Dashboard card, shown on Overview. Dismissible; remembers the choice in this browser. */
export function SuiteDashboardCard() {
  const [hidden, setHidden] = useState(true);
  useEffect(() => { try { setHidden(localStorage.getItem(DISMISS_KEY) === "1"); } catch { setHidden(false); } }, []);
  if (hidden) return null;
  return (
    <section aria-label="More from BizDARA" className="relative rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
      <button
        type="button"
        onClick={() => { setHidden(true); try { localStorage.setItem(DISMISS_KEY, "1"); } catch { /* ignore */ } }}
        className="absolute right-4 top-4 flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
        aria-label="Hide this suggestion"
        title="Hide"
      >
        <X size={16} />
      </button>
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-indigo-600">More from BizDARA</p>
      <h2 className="mt-1 text-xl font-bold text-slate-900">Turn your leads into customers faster</h2>
      <div className="mt-5 grid gap-4 md:grid-cols-2">
        {SUITE_PROMOS.map(({ id, name, text, url, Icon, color }) => (
          <a key={id} href={url} target="_blank" rel="noopener noreferrer" className="group flex items-start gap-4 rounded-2xl border border-slate-200 bg-slate-50/60 p-4 transition hover:border-slate-300 hover:bg-white hover:shadow-md">
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-white shadow-sm" style={{ color }}><Icon size={22} /></span>
            <span className="min-w-0 flex-1">
              <span className="flex items-center gap-1.5 text-[15px] font-bold text-slate-900">{name}<ArrowUpRight size={15} className="text-slate-400 transition group-hover:text-slate-700" /></span>
              <span className="mt-1 block text-sm leading-6 text-slate-500">{text}</span>
            </span>
          </a>
        ))}
      </div>
    </section>
  );
}
