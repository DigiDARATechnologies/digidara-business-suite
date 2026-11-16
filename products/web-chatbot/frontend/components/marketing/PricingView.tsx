"use client";

import Link from "next/link";
import { useState } from "react";
import { COMPARE, EXTRA_CHANNEL, GST_NOTE, PLANS, PRICING_FAQS, TOKEN_PACKS, TRIAL } from "../../lib/pricing";
import { FaqList, FinalCta, GRADIENT_TEXT, HeroGlow, Icon, MarketingFooter } from "./parts";
import { SiteNavbar } from "../SiteNavbar";

const HERO_POINTS = ["14-day free trial", "No credit card", "Cancel any time", "Prices in ₹ + 18% GST"];

function Check({ className = "text-emerald-600" }: { className?: string }) {
  return (
    <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-500/15 ${className}`}>
      <Icon name="tick" className="h-3 w-3" />
    </span>
  );
}

function Cell({ v }: { v: string | boolean }) {
  if (v === true) return <span className="mx-auto flex h-6 w-6 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-600" aria-label="Included"><Icon name="tick" className="h-3.5 w-3.5" /></span>;
  if (v === false) return <span className="text-fg-3" aria-label="Not included">—</span>;
  return <span className="font-semibold text-fg">{v}</span>;
}

export function PricingView() {
  const [tab, setTab] = useState<"plans" | "addons">("plans");

  return (
    <div className="zl relative min-h-screen overflow-x-clip bg-canvas text-fg">
      <HeroGlow />
      <SiteNavbar />

      {/* ── Hero ── */}
      <section className="relative z-10 px-5 pb-10 pt-16 text-center sm:px-8 sm:pt-20">
        <h1 className="mx-auto max-w-4xl text-balance text-5xl leading-[1.08] text-fg sm:text-[4rem]">
          Simple pricing. <span className={GRADIENT_TEXT}>Serious value.</span>
        </h1>
        <p className="mx-auto mt-5 max-w-2xl text-balance text-lg leading-8 text-fg-2 sm:text-xl">
          Start free for 14 days, then pick a monthly plan. Tokens reset every month, and replies you write yourself cost nothing.
        </p>
        <ul className="mx-auto mt-8 flex max-w-4xl flex-wrap justify-center gap-x-8 gap-y-3 text-base font-semibold text-fg sm:text-lg">
          {HERO_POINTS.map((t) => (
            <li key={t} className="flex items-center gap-2.5">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-600 text-white"><Icon name="tick" className="h-4 w-4" /></span>
              {t}
            </li>
          ))}
        </ul>

        <div role="tablist" aria-label="Pricing sections" className="mx-auto mt-10 inline-flex rounded-2xl border border-line bg-white p-1.5 shadow-card">
          {([["plans", "Monthly plans"], ["addons", "Add-ons & token packs"]] as const).map(([id, label]) => (
            <button
              key={id}
              role="tab"
              type="button"
              aria-selected={tab === id}
              onClick={() => setTab(id)}
              className={`rounded-xl px-5 py-2.5 text-sm font-bold transition sm:px-7 sm:text-base ${tab === id ? "bg-indigo-600 text-white shadow" : "text-fg-2 hover:text-fg"}`}
            >
              {label}
            </button>
          ))}
        </div>
      </section>

      {/* ── Plans ── */}
      {tab === "plans" && (
        <section className="relative z-10 mx-auto max-w-7xl px-5 pb-6 sm:px-8" aria-label="Monthly plans">
          <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
            {/* Trial */}
            <article className="flex flex-col rounded-3xl border border-line bg-white p-8 text-center shadow-card">
              <h2 className="text-2xl font-bold text-fg">Free trial</h2>
              <p className="mt-1 text-sm text-fg-2">Try everything first</p>
              <p className="mt-8 text-6xl font-extrabold tracking-tight text-fg"><span className="mr-0.5 align-top text-2xl font-semibold text-fg-2">₹</span>0</p>
              <p className="mt-2 text-sm text-fg-2">for {TRIAL.days} days</p>
              <Link href="/signup" className="mt-7 block rounded-lg border-2 border-indigo-600 px-5 py-3 text-sm font-extrabold uppercase tracking-wide text-indigo-700 transition hover:bg-indigo-50">Start free trial</Link>
              <p className="mt-8 text-left text-sm font-semibold text-indigo-900">Includes:</p>
              <ul className="mt-4 flex-1 space-y-3.5 text-left text-[15px] text-fg">
                <li className="flex gap-3"><Check />{TRIAL.tokens} AI tokens</li>
                <li className="flex gap-3"><Check />Pro plan limits</li>
                <li className="flex gap-3"><Check />Choose any 2 platforms</li>
                <li className="flex gap-3"><Check />No credit card</li>
              </ul>
            </article>

            {PLANS.map((p) => (
              <article key={p.code} className={`relative flex flex-col rounded-3xl p-8 text-center ${p.popular ? "border-2 border-indigo-600 bg-white shadow-2xl shadow-indigo-500/15" : "border border-line bg-white shadow-card"}`}>
                {p.popular && <span className="absolute right-0 top-0 rounded-bl-xl rounded-tr-[1.35rem] bg-amber-300 px-4 py-1.5 text-xs font-extrabold text-amber-950">Most Popular</span>}
                <h2 className="text-2xl font-bold text-fg">{p.name}</h2>
                <p className="mt-1 text-sm text-fg-2">{p.tagline}</p>
                <p className="mt-8 text-6xl font-extrabold tracking-tight text-fg"><span className="mr-0.5 align-top text-2xl font-semibold text-fg-2">₹</span>{p.price.replace("₹", "")}</p>
                <p className="mt-2 text-sm text-fg-2">/month · + 18% GST</p>
                <Link href="/signup" className={`mt-7 block rounded-lg px-5 py-3 text-sm font-extrabold uppercase tracking-wide transition ${p.popular ? "bg-gradient-to-r from-indigo-600 to-fuchsia-600 text-white shadow-lg shadow-indigo-500/30 hover:-translate-y-0.5" : "border-2 border-indigo-600 text-indigo-700 hover:bg-indigo-50"}`}>
                  Start free trial
                </Link>
                <p className="mt-8 text-left text-sm font-semibold text-indigo-900">{p.inherits}</p>
                <ul className="mt-4 flex-1 space-y-3.5 text-left text-[15px] text-fg">
                  {p.extras.map((e) => <li key={e} className="flex gap-3"><Check />{e}</li>)}
                </ul>
              </article>
            ))}
          </div>
          <p className="mt-6 text-center text-sm text-fg-3">{GST_NOTE}. One AI reply typically uses a few thousand tokens. Need more? See add-ons & token packs.</p>
        </section>
      )}

      {/* ── Add-ons ── */}
      {tab === "addons" && (
        <section className="relative z-10 mx-auto max-w-5xl px-5 pb-6 sm:px-8" aria-label="Add-ons and token packs">
          <div className="grid gap-5 lg:grid-cols-[1fr_1.4fr]">
            <article className="rounded-3xl border border-line bg-white p-8 shadow-card">
              <span className="rounded-full bg-indigo-500/10 px-3 py-1 text-xs font-bold uppercase tracking-wider text-indigo-700">Add-on</span>
              <h2 className="mt-4 text-2xl font-bold text-fg">Extra channel</h2>
              <p className="mt-5 text-5xl font-extrabold tracking-tight text-fg">{EXTRA_CHANNEL.price}<span className="ml-1 text-base font-semibold text-fg-2">{EXTRA_CHANNEL.unit}</span></p>
              <p className="mt-4 text-[15px] leading-7 text-fg-2">Add WhatsApp, Instagram or Messenger without upgrading your plan.</p>
            </article>
            <article className="rounded-3xl border border-line bg-white p-8 shadow-card">
              <span className="rounded-full bg-indigo-500/10 px-3 py-1 text-xs font-bold uppercase tracking-wider text-indigo-700">One-time top-up</span>
              <h2 className="mt-4 text-2xl font-bold text-fg">Token packs</h2>
              <div className="mt-5 grid grid-cols-3 gap-3">
                {TOKEN_PACKS.map((k) => (
                  <div key={k.tokens} className={`rounded-2xl border px-3 py-5 text-center ${k.popular ? "border-2 border-indigo-600 bg-indigo-500/5" : "border-line"}`}>
                    {k.popular && <p className="mb-1 text-[10px] font-extrabold uppercase tracking-wider text-indigo-700">Best value</p>}
                    <p className="text-3xl font-extrabold text-fg">{k.tokens}</p>
                    <p className="text-xs text-fg-3">tokens</p>
                    <p className="mt-2 text-lg font-bold text-fg">{k.price}</p>
                  </div>
                ))}
              </div>
              <ul className="mt-6 space-y-3 text-[15px] text-fg">
                <li className="flex gap-3"><Check />Work on any plan</li>
                <li className="flex gap-3"><Check />Used after your plan&apos;s monthly tokens run out</li>
                <li className="flex gap-3"><Check />Never expire</li>
              </ul>
            </article>
          </div>
          <p className="mt-6 text-center text-sm text-fg-3">{GST_NOTE}. Add-ons and packs are bought from your dashboard after signing up.</p>
        </section>
      )}

      {/* ── Compare ── */}
      <section className="relative z-10 mx-auto max-w-6xl px-5 py-20 sm:px-8" aria-labelledby="compare-h">
        <h2 id="compare-h" className="text-center text-3xl font-extrabold tracking-tight text-fg sm:text-4xl">Compare plans</h2>
        <p className="mx-auto mt-3 max-w-xl text-center text-fg-2">Plans differ by AI tokens, selected platforms and knowledge documents. Website chat uses a platform slot when selected.</p>
        <div className="mt-10 overflow-x-auto rounded-3xl border border-line bg-white shadow-card">
          <table className="w-full min-w-[720px] border-collapse text-left text-[15px]">
            <thead>
              <tr className="border-b border-line bg-slate-50 text-center">
                <th scope="col" className="px-6 py-5 text-left text-sm font-semibold text-fg-3"><span className="sr-only">Feature</span></th>
                {["Free trial", "Starter", "Pro", "Social", "Flex", "Premium"].map((h) => (
                  <th key={h} scope="col" className={`px-4 py-5 text-base font-bold ${h === "Pro" ? "text-indigo-700" : "text-fg"}`}>{h}</th>
                ))}
              </tr>
            </thead>
            {COMPARE.map((g) => (
              <tbody key={g.group}>
                <tr><th colSpan={7} scope="colgroup" className="bg-indigo-500/5 px-6 py-2.5 text-xs font-extrabold uppercase tracking-wider text-indigo-800">{g.group}</th></tr>
                {g.rows.map((r) => (
                  <tr key={r.label} className={`border-t border-line ${r.highlight ? "bg-gradient-to-r from-pink-500/[0.07] via-fuchsia-500/[0.05] to-indigo-500/[0.07]" : ""}`}>
                    <th scope="row" className={`px-6 py-4 ${r.highlight ? "text-lg font-extrabold text-fg" : "font-medium text-fg"}`}>
                      {r.label}
                      {r.hint && (r.highlight
                        ? <span className="mt-1.5 block text-base font-extrabold leading-snug text-fuchsia-700">{r.hint}</span>
                        : <span className="mt-0.5 block text-xs font-normal text-fg-3">{r.hint}</span>)}
                    </th>
                    {([r.trial, r.starter, r.pro, r.social, r.flex, r.premium] as (string | boolean)[]).map((v, i) => (
                      <td key={i} className="px-4 py-4 text-center"><Cell v={v} /></td>
                    ))}
                  </tr>
                ))}
              </tbody>
            ))}
          </table>
        </div>
      </section>

      {/* ── FAQ ── */}
      <section id="faq" className="relative z-10 mx-auto max-w-3xl scroll-mt-24 px-5 pb-24 sm:px-8">
        <h2 className="mb-10 text-center text-3xl font-extrabold tracking-tight text-fg sm:text-4xl">Frequently asked questions</h2>
        <FaqList items={PRICING_FAQS} />
        <p className="mt-8 text-center text-fg-2">Still have questions? <Link href="/contact" className="font-bold text-indigo-700 underline underline-offset-4">Talk to us</Link> or visit the <Link href="/help" className="font-bold text-indigo-700 underline underline-offset-4">Help centre</Link>.</p>
      </section>

      <FinalCta />
      <MarketingFooter />
    </div>
  );
}
