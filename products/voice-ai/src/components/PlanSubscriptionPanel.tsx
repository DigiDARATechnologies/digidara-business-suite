import { useState } from "react";
import toast from "react-hot-toast";
import { getErrorMessage } from "../api/client";
import {
  Plan, minutesLeft, useBuyMinutePack, useCancelSubscription, useCheckout, useMinutePacks, usePlans, useSubscription, useUsage,
} from "../api/billing";
import { Button } from "./ui/Button";

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => { open: () => void };
  }
}

function formatPrice(paise: number): string {
  return `₹${(paise / 100).toLocaleString("en-IN")}/mo`;
}

function planFeatures(plan: Plan): string[] {
  const minutes = plan.monthly_minute_limit;
  const rate = minutes ? (plan.price_inr_paise / 100 / minutes).toFixed(1) : null;
  return [
    minutes ? `${minutes.toLocaleString("en-IN")} AI call minutes/mo (₹${rate}/min)` : `${plan.monthly_call_limit.toLocaleString("en-IN")} calls/mo`,
    plan.overage_paise_per_min ? `Extra minutes ₹${plan.overage_paise_per_min / 100}/min` : "",
    `${plan.seat_limit} team users`,
    plan.campaign_limit == null ? "Unlimited campaigns & bulk calling" : `${plan.campaign_limit} campaign · no bulk calling`,
    "English + Tamil",
  ].filter(Boolean);
}

function currentUser(): { full_name?: string; email?: string } {
  try {
    return JSON.parse(localStorage.getItem("digidara-user") || "{}");
  } catch {
    return {};
  }
}

export function PlanSubscriptionPanel() {
  const plans = usePlans();
  const subscription = useSubscription();
  const checkout = useCheckout();
  const cancelSubscription = useCancelSubscription();
  // Every hook runs before the loading return below (React needs the same hooks each render).
  const usage = useUsage();
  const minutePacks = useMinutePacks();
  const buyPack = useBuyMinutePack();
  const [checkingOutPlan, setCheckingOutPlan] = useState<string | null>(null);
  const [buyingPack, setBuyingPack] = useState<number | null>(null);

  async function buyMinutes(minutes: number) {
    setBuyingPack(minutes);
    try {
      const data = await buyPack.mutateAsync(minutes);
      if (!window.Razorpay) {
        toast.error("Payment widget failed to load. Please refresh and try again.");
        return;
      }
      const user = currentUser();
      new window.Razorpay({
        key: data.razorpay_key_id,
        order_id: data.razorpay_order_id,
        amount: data.amount_paise,
        currency: "INR",
        name: "DigiDARA Technologies",
        description: `${data.minutes} extra AI call minutes`,
        prefill: { name: user.full_name, email: user.email },
        theme: { color: "#0057c2" },
        handler: () => {
          toast.success("Payment received — your extra minutes are added within a minute.");
          [3000, 10000, 30000, 60000].forEach((delay) => setTimeout(() => usage.refetch(), delay));
        },
        modal: { ondismiss: () => setBuyingPack(null) },
      }).open();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBuyingPack(null);
    }
  }

  async function subscribe(planCode: string) {
    setCheckingOutPlan(planCode);
    try {
      const data = await checkout.mutateAsync(planCode);
      if (!window.Razorpay) {
        toast.error("Payment widget failed to load. Please refresh and try again.");
        return;
      }
      const user = currentUser();
      const razorpay = new window.Razorpay({
        key: data.razorpay_key_id,
        subscription_id: data.razorpay_subscription_id,
        name: "DigiDARA Technologies",
        description: `${planCode} plan subscription`,
        prefill: { name: user.full_name, email: user.email },
        theme: { color: "#0057c2" },
        handler: () => {
          toast.success("Payment received — your plan updates within a minute.");
          // The plan is applied only when Razorpay confirms the payment (webhook),
          // so check again for a short while instead of once.
          subscription.refetch();
          [5000, 15000, 30000, 60000].forEach((delay) => setTimeout(() => subscription.refetch(), delay));
        },
        modal: {
          ondismiss: () => setCheckingOutPlan(null),
        },
      });
      razorpay.open();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setCheckingOutPlan(null);
    }
  }

  async function cancel() {
    try {
      await cancelSubscription.mutateAsync();
      toast.success("Subscription will cancel at the end of the current period.");
    } catch (err) {
      toast.error(getErrorMessage(err));
    }
  }

  if (plans.isLoading || subscription.isLoading) {
    return <div className="panel empty-state">Loading plans…</div>;
  }

  const activePlanCode = subscription.data?.plan_code;
  // Online payment is closed while Razorpay runs on test keys: show how to
  // subscribe instead of a button that can only fail.
  const onlinePayment = plans.data?.[0]?.checkout_enabled !== false;
  const numberPrice = plans.data?.find((plan) => plan.phone_number_price_paise)?.phone_number_price_paise ?? null;
  const status = subscription.data?.subscription_status;
  // One live subscription per workspace: other plans can be chosen after cancelling.
  const hasLivePlan = status === "active" || status === "past_due";

  return (
    <section className="panel">
      <h2>Plan &amp; subscription</h2>
      {subscription.data && (
        <p className="text-sm text-slate-500">
          Current status: <b>{status}</b>
          {subscription.data.current_period_end &&
            ` · renews ${new Date(subscription.data.current_period_end).toLocaleDateString()}`}
          {subscription.data.cancel_at_period_end && " · cancels at period end"}
        </p>
      )}
      {usage.data?.minute_limit ? (() => {
        const allowance = usage.data.minute_limit + (usage.data.topup_minutes ?? 0);
        const out = minutesLeft(usage.data) === 0;
        return (
          <div className={`usage-meter${out ? " usage-meter-out" : ""}`} aria-label="Minutes used this month">
            <div className="usage-meter-label">
              <span>
                AI call minutes this month
                {usage.data.topup_minutes ? ` (includes ${usage.data.topup_minutes.toLocaleString("en-IN")} extra)` : ""}
              </span>
              <b>{usage.data.minutes_used.toLocaleString("en-IN")} / {allowance.toLocaleString("en-IN")}</b>
            </div>
            <div className="usage-meter-track">
              <i style={{ width: `${Math.min(100, (usage.data.minutes_used / allowance) * 100)}%` }} />
            </div>
            {out && (
              <p className="usage-meter-note">
                All minutes used — calls are paused. Buy extra minutes below or upgrade your plan to keep calling.
              </p>
            )}
          </div>
        );
      })() : null}
      <p className="text-xs text-slate-500">Prices exclude 18% GST.</p>
      {!onlinePayment && (
        <p className="text-sm text-slate-500">
          Online payment is opening soon. To choose a plan or add a number, contact DigiDARA.
        </p>
      )}
      {numberPrice ? (
        <article className="plan-card addon-card" aria-label="Dedicated phone number add-on">
          <h3>Dedicated phone number<span className="plan-badge">Add-on</span></h3>
          <p className="plan-price">
            {formatPrice(numberPrice)}
            <span className="text-sm text-slate-500"> per number</span>
          </p>
          <ul>
            <li>Your own Indian calling number for your campaigns</li>
            <li>Available on every plan; add as many as you need</li>
          </ul>
          <p className="text-sm text-slate-500">To add a number, contact DigiDARA.</p>
        </article>
      ) : null}
      {minutePacks.data?.packs.length ? (
        <article className="plan-card addon-card" aria-label="Extra minutes">
          <h3>Extra minutes<span className="plan-badge">Top-up</span></h3>
          <p className="text-sm text-slate-500">
            One-time packs at ₹{minutePacks.data.packs[0].rate_paise / 100}/min for your plan. Added to this month's
            minutes; unused extra minutes end with the month.
          </p>
          <div className="minute-pack-row">
            {minutePacks.data.packs.map((pack) => (
              <Button
                key={pack.minutes}
                variant="secondary"
                disabled={!minutePacks.data?.checkout_enabled || buyingPack !== null}
                onClick={() => buyMinutes(pack.minutes)}
                title={minutePacks.data?.checkout_enabled ? undefined : "Online payment is opening soon"}
              >
                {buyingPack === pack.minutes
                  ? "Opening checkout…"
                  : `${pack.minutes.toLocaleString("en-IN")} min · ₹${(pack.price_paise / 100).toLocaleString("en-IN")}`}
              </Button>
            ))}
          </div>
          {!minutePacks.data.checkout_enabled && (
            <p className="text-sm text-slate-500">To buy extra minutes, contact DigiDARA.</p>
          )}
        </article>
      ) : null}
      <div className="plan-grid">
        {(plans.data || []).map((plan) => {
          const isCurrent = plan.code === activePlanCode && status === "active";
          return (
            <article className="plan-card" key={plan.code}>
              <h3>{plan.name}{plan.code === "pro" && <span className="plan-badge">Recommended</span>}</h3>
              <p className="plan-price">{formatPrice(plan.price_inr_paise)}</p>
              <ul>
                {planFeatures(plan).map((feature) => <li key={feature}>{feature}</li>)}
              </ul>
              {!onlinePayment && !isCurrent ? (
                <Button variant="secondary" disabled title="Online payment is opening soon">
                  Contact DigiDARA to subscribe
                </Button>
              ) : isCurrent ? (
                <Button variant="secondary" disabled>
                  Current plan
                </Button>
              ) : (
                <Button
                  onClick={() => subscribe(plan.code)}
                  disabled={checkingOutPlan === plan.code || hasLivePlan}
                  title={hasLivePlan ? "Cancel your current plan before choosing another" : undefined}
                >
                  {checkingOutPlan === plan.code ? "Opening checkout…" : hasLivePlan ? "Cancel current plan to switch" : "Subscribe"}
                </Button>
              )}
            </article>
          );
        })}
      </div>
      {status === "active" && !subscription.data?.cancel_at_period_end && (
        <Button variant="ghost" className="mt-4" onClick={cancel} disabled={cancelSubscription.isPending}>
          Cancel subscription
        </Button>
      )}
    </section>
  );
}
