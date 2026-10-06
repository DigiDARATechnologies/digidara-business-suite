import { useState } from "react";
import toast from "react-hot-toast";
import { getErrorMessage } from "../api/client";
import { useCancelSubscription, useCheckout, usePlans, useSubscription } from "../api/billing";
import { Button } from "./ui/Button";

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => { open: () => void };
  }
}

function formatPrice(paise: number): string {
  return `₹${(paise / 100).toLocaleString("en-IN")}/mo`;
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
  const [checkingOutPlan, setCheckingOutPlan] = useState<string | null>(null);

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
      <div className="plan-grid">
        {(plans.data || []).map((plan) => {
          const isCurrent = plan.code === activePlanCode && status === "active";
          return (
            <article className="plan-card" key={plan.code}>
              <h3>{plan.name}</h3>
              <p className="plan-price">{formatPrice(plan.price_inr_paise)}</p>
              <ul>
                <li>{plan.monthly_call_limit.toLocaleString()} calls/mo</li>
                <li>{plan.seat_limit} seats</li>
              </ul>
              {isCurrent ? (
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
