"use client";

import { useCallback, useEffect, useState } from "react";
import BillingPlatformDialog from "../../components/BillingPlatformDialog";
import { PlansCompare } from "../../components/marketing/PlansCompare";
import { ChannelIcon, Spinner } from "../../components/ui";
import { EmptyNote, Glass, Panel, RangeSelect, Ring } from "../../components/dashboard/charts";
import {
  BillingInfo,
  buyPack,
  cancelPlan,
  fetchBilling,
  fetchTransactions,
  formatCompact,
  formatInr,
  Pack,
  Plan,
  subscribePlan,
  Transaction,
} from "../../lib/billing";


function planPerks(plan: Plan): string[] {
  return [
    `${formatCompact(plan.tokens)} AI tokens every month`,
    plan.code === "social" ? "All 3 social platforms" : plan.channel_limit === 4 ? "All 4 platforms" : `Choose any ${plan.channel_limit} platform${plan.channel_limit === 1 ? "" : "s"}`,
    plan.documents == null ? "Unlimited knowledge documents" : `${plan.documents} knowledge documents`,
    "Lead capture + Sync to BizDARA CRM",
    "Human handoff & replies",
  ];
}
import { fetchOverview, Overview } from "../../lib/overview";

function perMillion(pack: Pack): string {
  return formatInr(Math.round((pack.amount_paise / pack.tokens) * 1_000_000));
}

const PACK_PERKS = ["Never expires", "Used after your plan's monthly tokens", "Instant top-up"];

export default function BillingView({
  token,
  email,
  onBalanceChange,
}: {
  token: string | null;
  email: string | undefined;
  onBalanceChange: () => void;
}) {
  const [billing, setBilling] = useState<BillingInfo | null>(null);
  const [txs, setTxs] = useState<Transaction[]>([]);
  const [usage, setUsage] = useState<Overview | null>(null);
  const [days, setDays] = useState(30);
  const [platformPlan, setPlatformPlan] = useState<Plan | null>(null);
  const [buying, setBuying] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const reload = useCallback(() => {
    if (!token) return;
    Promise.all([fetchBilling(token), fetchTransactions(token)])
      .then(([b, t]) => {
        setBilling(b);
        setTxs(t);
      })
      .catch((e) => setLoadError(e instanceof Error ? e.message : "Failed to load billing"));
  }, [token]);

  useEffect(reload, [reload]);
  useEffect(() => {
    if (!token) return;
    fetchOverview(token, days).then(setUsage).catch(() => {});
  }, [token, days]);

  function handleSubscribe(plan: Plan) {
    if (["starter", "pro", "flex"].includes(plan.code)) {
      setPlatformPlan(plan);
      return;
    }
    void startCheckout(plan);
  }

  async function startCheckout(plan: Plan, channels?: string[]) {
    if (!token) return;
    setBuying(`plan:${plan.code}`);
    setNotice(null);
    try {
      const paid = await subscribePlan(token, plan, email, channels);
      if (paid) {
        setNotice({ ok: true, text: `Authorisation submitted — ${plan.label} activates after Razorpay confirms payment. Monthly renewal requires your authorisation.` });
        setTimeout(() => { reload(); onBalanceChange(); }, 4000);
      }
    } catch (e) {
      setNotice({ ok: false, text: e instanceof Error ? e.message : "Payment failed" });
    } finally {
      setBuying(null);
    }
  }

  async function handleCancel() {
    if (!token || !window.confirm("Cancel your plan? It stays active until the end of the current billing period.")) return;
    try {
      const res = await cancelPlan(token);
      setNotice({ ok: true, text: res.message });
      reload();
    } catch (e) {
      setNotice({ ok: false, text: e instanceof Error ? e.message : "Cancel failed" });
    }
  }

  async function handleBuy(pack: Pack) {
    if (!token) return;
    setBuying(pack.id);
    setNotice(null);
    try {
      const paid = await buyPack(token, pack, email);
      if (paid) {
        setNotice({ ok: true, text: `Payment received — ${formatCompact(pack.tokens)} tokens added.` });
        reload();
        onBalanceChange();
      }
    } catch (e) {
      setNotice({ ok: false, text: e instanceof Error ? e.message : "Payment failed" });
    } finally {
      setBuying(null);
    }
  }

  if (loadError) return <p className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-700 dark:text-rose-300">{loadError}</p>;
  if (!billing) {
    return (
      <div className="flex flex-1 items-center justify-center py-24 text-indigo-500 dark:text-indigo-300">

        <Spinner className="h-6 w-6" />
      </div>
    );
  }

  const balance = billing.balance_tokens; // tokens left this month (plan + packs)
  const unlimited = billing.unlimited;
  const out = !unlimited && balance <= 0;
  const totalUsed = usage?.tokens_used ?? 0;
  const allowance = billing.token_allowance ?? 0;
  const planLeft = Math.max(0, allowance - billing.tokens_used);
  const pct = unlimited ? 100 : allowance + billing.pack_tokens > 0 ? (balance / (allowance + billing.pack_tokens)) * 100 : 0;
  // Rough "what does this buy" figure, from the account's own average (or a
  // typical ~2,200-token reply when there's no history yet).
  const perReply = usage && usage.avg_tokens_per_reply > 0 ? usage.avg_tokens_per_reply : 2200;
  const slots = billing.channel_slots;
  const extraChannel = formatInr(billing.extra_channel_price_paise);

  return (
    <div className="flex flex-col gap-5">
      {platformPlan && (
        <BillingPlatformDialog
          key={platformPlan.code}
          plan={platformPlan}
          initial={billing.selected_channels}
          onClose={() => setPlatformPlan(null)}
          onContinue={(channels) => {
            const plan = platformPlan;
            setPlatformPlan(null);
            void startCheckout(plan, channels);
          }}
        />
      )}
      {notice && (
        <div
          role="status"
          className={`rounded-xl border px-4 py-3 text-sm font-medium ${
            notice.ok ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300" : "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300"
          }`}
        >
          {notice.ok ? "✓ " : "✕ "}
          {notice.text}
        </div>
      )}

      {/* ── Balance hero ── */}
      <Glass className={`p-6 sm:p-8 ${out ? "border-rose-500/30 bg-rose-500/10" : "hero-surface"}`}>
        <div aria-hidden className="pointer-events-none absolute -right-16 -top-20 h-64 w-64 rounded-full bg-fuchsia-500/20 blur-[90px] dark:bg-fuchsia-500/25" />
        <div className="relative flex flex-col items-start gap-6 sm:flex-row sm:items-center">
          <Ring percent={pct} size={132}>
            <span className="text-2xl font-black tabular-nums text-fg">{Math.round(pct)}%</span>
            <span className="text-[10px] text-fg-3">remaining</span>
          </Ring>
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-fg-3">AI tokens left this month</p>
            <p className={`mt-1 text-4xl font-black tabular-nums tracking-tight sm:text-5xl ${out ? "text-rose-600 dark:text-rose-300" : "text-fg"}`}>
              {unlimited ? "Unlimited" : Math.max(0, balance).toLocaleString("en-IN")}
              {!unlimited && <span className="ml-2 text-base font-semibold text-fg-3">tokens</span>}
            </p>
            <p className="mt-2 max-w-xl text-sm text-fg-2">
              {unlimited
                ? "This workspace has no reply limit."
                : out
                  ? "You've used all your AI tokens, so your agents aren't replying. Leads are still captured. Buy a token pack or upgrade your plan to resume."
                  : `${formatCompact(planLeft)} of ${formatCompact(allowance)} plan tokens left this month` +
                    (billing.pack_tokens ? ` + ${formatCompact(billing.pack_tokens)} pack tokens` : "") +
                    ` — roughly ${Math.floor(balance / perReply).toLocaleString("en-IN")} AI replies` +
                    (billing.trial_ends_at ? ` · free trial ends ${new Date(billing.trial_ends_at + "Z").toLocaleDateString()}` : "") +
                    ". Plan tokens reset on the 1st of each month."}
            </p>
            {slots != null && (
              <p className="mt-1 text-xs text-fg-3">
                Platforms: {billing.channels_used} of {slots} in use.
              </p>
            )}
          </div>
        </div>
      </Glass>

      {/* ── Monthly plans ── */}
      <div>
        <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
          <div>
            <h3 className="text-base font-bold text-fg">Monthly plans</h3>
            <p className="text-xs text-fg-3">
              {billing.subscription_status === "active"
                ? `You're on ${billing.plans.find((p) => p.code === billing.plan)?.label ?? billing.plan}${billing.current_period_end ? ` · renews ${new Date(billing.current_period_end + "Z").toLocaleDateString()}` : ""}.`
                : "Monthly auto-renewal. AI tokens reset every month. Prices exclude 18% GST."}
            </p>
          </div>
          {["active", "created", "authenticated", "past_due", "paused"].includes(billing.subscription_status) && (
            <button type="button" onClick={handleCancel} className="text-xs font-semibold text-fg-3 underline">Cancel auto-renewal</button>
          )}
        </div>
        <div className="grid gap-5 pt-3 sm:grid-cols-2 xl:grid-cols-3">
          {billing.plans.map((plan) => {
            const current = billing.subscription_status === "active" && billing.plan === plan.code;
            const locked = billing.subscription_status === "active" || ["past_due", "paused"].includes(billing.subscription_status);
            return (
              <div key={plan.code} className={`relative flex flex-col rounded-2xl border p-6 ${plan.popular ? "border-indigo-500" : "border-line"}`}>
                {plan.popular && (
                  <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-gradient-to-r from-indigo-500 to-fuchsia-500 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-white shadow-lg">Recommended</span>
                )}
                <p className="text-sm font-semibold text-indigo-600 dark:text-indigo-300">{plan.label}</p>
                <p className="mt-3 text-4xl font-black tracking-tight text-fg">{formatInr(plan.amount_paise)}<span className="ml-1 text-sm font-semibold text-fg-3">/month</span></p>
                <ul className="my-5 flex flex-col gap-2 text-xs text-fg-2">
                  {planPerks(plan).map((perk) => <li key={perk}>✓ {perk}</li>)}
                </ul>
                <button
                  type="button"
                  disabled={current || locked || !billing.razorpay_configured || buying !== null}
                  onClick={() => handleSubscribe(plan)}
                  className="mt-auto rounded-xl bg-indigo-600 px-4 py-3 text-sm font-bold text-white transition disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {current ? "Current plan" : buying === `plan:${plan.code}` ? "Opening checkout…" : !billing.razorpay_configured ? "Contact DigiDARA to subscribe" : locked ? "Cancel current plan to switch" : `Subscribe to ${plan.label}`}
                </button>
              </div>
            );
          })}
        </div>
      </div>

      {/* ── Compare plans ── */}
      <div>
        <div className="mb-4">
          <h3 className="text-base font-bold text-fg">Compare plans</h3>
          <p className="text-xs text-fg-3">Plans differ by AI tokens, platforms and knowledge documents.{billing.subscription_status === "active" ? " Your current plan is highlighted." : ""}</p>
        </div>
        <PlansCompare currentPlan={billing.subscription_status === "active" ? billing.plan : null} />
      </div>

      {/* ── Extra channel add-on ── */}
      <div className="rounded-2xl border border-line p-6">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h3 className="text-base font-bold text-fg">
            Extra channel <span className="ml-1 rounded-full bg-indigo-500/15 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-indigo-700 dark:text-indigo-300">Add-on</span>
          </h3>
          <p className="text-2xl font-black text-fg">{extraChannel}<span className="ml-1 text-sm font-semibold text-fg-3">/month per channel</span></p>
        </div>
        <ul className="mt-3 flex flex-col gap-1.5 text-xs text-fg-2">
          <li>✓ Add another supported platform without upgrading your plan</li>
          <li>✓ Available on Starter, Pro and Flex</li>
        </ul>
        <p className="mt-3 text-xs text-fg-3">To add a channel, contact DigiDARA.</p>
      </div>

      {/* ── Packs ── */}
      <div>
        <div className="mb-4">
          <h3 className="text-base font-bold text-fg">Top up tokens</h3>
          <p className="text-xs text-fg-3">One-time packs, on any plan. Used after your plan&apos;s monthly tokens run out. Never expire.</p>
        </div>
        {!billing.razorpay_configured && (
          <p className="mb-4 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-800 dark:text-amber-200">
            Online payment is opening soon. To choose a plan or buy tokens, contact DigiDARA.
          </p>
        )}
        <div className="grid gap-5 pt-3 sm:grid-cols-3">
          {billing.packs.map((p) => (
            <div
              key={p.id}
              className={`relative flex flex-col rounded-2xl p-[1px] ${
                p.popular ? "bg-gradient-to-b from-indigo-400 via-fuchsia-500 to-indigo-500 shadow-[0_0_40px_-8px_rgba(168,85,247,0.55)]" : "bg-line"
              }`}
            >
              {p.popular && (
                <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-gradient-to-r from-indigo-500 to-fuchsia-500 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-white shadow-lg">
                  Most popular
                </span>
              )}
              <div className="flex flex-1 flex-col rounded-[15px] bg-pack p-6">
                <p className="text-sm font-semibold text-indigo-600 dark:text-indigo-300">{p.label}</p>
                <p className="mt-3 text-4xl font-black tracking-tight text-fg">{formatInr(p.amount_paise)}</p>
                <p className="mt-1 text-sm font-semibold text-fg-2">{p.tokens.toLocaleString("en-IN")} tokens</p>
                <p className="text-xs text-fg-3">
                  ≈ {Math.floor(p.tokens / perReply).toLocaleString("en-IN")} AI replies · {perMillion(p)} / 1M
                </p>
                <ul className="my-5 flex flex-col gap-2 text-xs text-fg-2">
                  {PACK_PERKS.map((perk) => (
                    <li key={perk} className="flex items-center gap-2">
                      <svg className="h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" viewBox="0 0 20 20" fill="currentColor">
                        <path fillRule="evenodd" d="M16.7 5.3a1 1 0 010 1.4l-7.5 7.5a1 1 0 01-1.4 0L3.3 9.7a1 1 0 111.4-1.4l3.8 3.8 6.8-6.8a1 1 0 011.4 0z" clipRule="evenodd" />
                      </svg>
                      {perk}
                    </li>
                  ))}
                </ul>
                <button
                  type="button"
                  disabled={!billing.razorpay_configured || buying !== null}
                  onClick={() => handleBuy(p)}
                  className={`mt-auto inline-flex items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-bold transition disabled:cursor-not-allowed disabled:opacity-40 ${
                    p.popular
                      ? "bg-gradient-to-r from-indigo-500 to-fuchsia-600 text-white shadow-lg shadow-indigo-500/30 hover:-translate-y-px hover:shadow-indigo-500/50"
                      : "bg-fg text-canvas hover:opacity-90"
                  }`}
                >
                  {buying === p.id && <Spinner />}
                  {buying === p.id ? "Opening payment…" : !billing.razorpay_configured ? "Contact DigiDARA" : "Buy tokens"}
                </button>
              </div>
            </div>
          ))}
        </div>
        <p className="mt-4 flex items-center justify-center gap-2 text-[11px] text-fg-3">
          <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4" />
          </svg>
          Secure payments by Razorpay — UPI, cards, netbanking and wallets
        </p>
      </div>

      {/* ── Per-agent usage ── */}
      <Panel
        title="Token usage by agent"
        subtitle="Input = instructions, knowledge and history sent to the AI. Output = what it writes back."
        action={<RangeSelect value={days} onChange={setDays} />}
      >
        {!usage || usage.agents.length === 0 ? (
          <EmptyNote>No agents yet</EmptyNote>
        ) : (
          <>
            <div className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                ["Total tokens", usage.tokens_used.toLocaleString()],
                ["AI replies", usage.ai_replies.toLocaleString()],
                ["Avg per reply", usage.avg_tokens_per_reply.toLocaleString()],
                ["Input / output", `${formatCompact(usage.input_tokens)} / ${formatCompact(usage.output_tokens)}`],
              ].map(([label, value]) => (
                <div key={label} className="rounded-xl border border-line bg-hover px-4 py-3">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-fg-3">{label}</p>
                  <p className="mt-1 text-lg font-black tabular-nums text-fg">{value}</p>
                </div>
              ))}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead className="text-[10px] uppercase tracking-wider text-fg-3">
                  <tr>
                    <th className="pb-3 font-semibold">Agent</th>
                    <th className="pb-3 text-right font-semibold">Replies</th>
                    <th className="pb-3 text-right font-semibold">Input</th>
                    <th className="pb-3 text-right font-semibold">Output</th>
                    <th className="pb-3 text-right font-semibold">Avg / reply</th>
                    <th className="w-44 pb-3 pl-5 font-semibold">Share of usage</th>
                    <th className="pb-3 text-right font-semibold">Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {usage.agents.map((a) => {
                    const share = totalUsed ? (a.total_tokens / totalUsed) * 100 : 0;
                    return (
                      <tr key={a.agent_id} className="transition hover:bg-hover">
                        <td className="py-3">
                          <span className="flex items-center gap-3 font-semibold text-fg">
                            <ChannelIcon channel={a.channel} className="h-5 w-5 shrink-0" />
                            <span>
                              {a.agent_name}
                              <span className="block text-[11px] font-normal capitalize text-fg-3">{a.channel}</span>
                            </span>
                          </span>
                        </td>
                        <td className="py-3 text-right tabular-nums text-fg-2">{a.ai_replies.toLocaleString()}</td>
                        <td className="py-3 text-right tabular-nums text-fg-2">{a.input_tokens.toLocaleString()}</td>
                        <td className="py-3 text-right tabular-nums text-fg-2">{a.output_tokens.toLocaleString()}</td>
                        <td className="py-3 text-right tabular-nums text-fg-2">
                          {a.ai_replies ? Math.round(a.total_tokens / a.ai_replies).toLocaleString() : "—"}
                        </td>
                        <td className="py-3 pl-5">
                          <span className="flex items-center gap-2">
                            <span className="h-2 flex-1 overflow-hidden rounded-full bg-track">
                              <span
                                className="block h-full rounded-full bg-gradient-to-r from-indigo-500 to-fuchsia-500"
                                style={{ width: `${share}%` }}
                              />
                            </span>
                            <span className="w-9 text-right text-xs tabular-nums text-fg-3">{Math.round(share)}%</span>
                          </span>
                        </td>
                        <td className="py-3 text-right font-bold tabular-nums text-fg">{a.total_tokens.toLocaleString()}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Panel>

      {/* ── History ── */}
      <Panel title="Purchase history">
        {txs.length === 0 ? (
          <EmptyNote>No purchases yet</EmptyNote>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[480px] text-left text-sm">
              <thead className="text-[10px] uppercase tracking-wider text-fg-3">
                <tr>
                  <th className="pb-3 font-semibold">Date</th>
                  <th className="pb-3 font-semibold">Pack</th>
                  <th className="pb-3 text-right font-semibold">Tokens</th>
                  <th className="pb-3 text-right font-semibold">Amount</th>
                  <th className="pb-3 text-right font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {txs.map((t) => (
                  <tr key={t.id} className="transition hover:bg-hover">
                    <td className="py-3 text-fg-3">{new Date(t.created_at + "Z").toLocaleString()}</td>
                    <td className="py-3 font-semibold capitalize text-fg">{t.pack_id}</td>
                    <td className="py-3 text-right tabular-nums text-fg-2">{t.tokens.toLocaleString()}</td>
                    <td className="py-3 text-right tabular-nums text-fg-2">{formatInr(t.amount_paise)}</td>
                    <td className="py-3 text-right">
                      <span
                        className={`rounded-full px-2.5 py-1 text-[10px] font-bold ring-1 ring-inset ${
                          t.status === "paid"
                            ? "bg-emerald-500/15 text-emerald-800 ring-emerald-500/30 dark:text-emerald-300 dark:ring-emerald-400/30"
                            : t.status === "failed"
                              ? "bg-rose-500/15 text-rose-700 ring-rose-500/30 dark:text-rose-300 dark:ring-rose-400/30"
                              : "bg-track text-fg-3 ring-line"
                        }`}
                      >
                        {t.status === "created" ? "not completed" : t.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
