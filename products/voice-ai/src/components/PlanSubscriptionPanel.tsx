import { useState } from "react";
import toast from "react-hot-toast";
import { getErrorMessage } from "../api/client";
import {
  useResumeAutoRenewal, useAutoRenewal, useStartAutoRenewal, useStopAutoRenewal, Plan, minutesLeft, useBuyMinutePack, useBuyNumberSlot, useCancelSubscription, useCheckout,
  useMinutePacks, useNumberSlots, usePaymentPage, usePlans, useSubscription, useUsage,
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
  const renewal = useAutoRenewal();
  const resumeRenewal = useResumeAutoRenewal();
  const startRenewal = useStartAutoRenewal();
  const stopRenewal = useStopAutoRenewal();
  const [renewing, setRenewing] = useState(false);
  const refreshBilling = () => { renewal.refetch(); subscription.refetch(); numberSlots.refetch(); };
  const displayDate = (value: string) => new Date(/Z$|[+]\d\d:\d\d$/.test(value) ? value : value.replace(" ","T")+"Z").toLocaleDateString();
  async function enableRenewal(product: string, basePaise: number, slotId?: number) {
    if (!window.Razorpay) { toast.error("Payment widget is not ready. Refresh and try again."); return; }
    const total = (Math.round(basePaise*1.18)/100).toLocaleString("en-IN",{minimumFractionDigits:2});
    if (!window.confirm(`Authorise monthly auto-renewal of Rs ${total} including GST? Existing paid time is preserved. Razorpay may require an initial authorisation payment and additional approval for charges above Rs 15,000.`)) return;
    setRenewing(true);
    try {
      const data = await startRenewal.mutateAsync({product,slot_id:slotId});
      refreshBilling();
      const user=currentUser();
      new window.Razorpay({key:data.razorpay_key_id,subscription_id:data.razorpay_subscription_id,
        name:"DigiDARA Technologies",description:`${product} monthly auto-renewal`,
        prefill:{name:user.full_name,email:user.email},theme:{color:"#0057c2"},
        handler:()=>{toast.success("Authorisation submitted. Billing updates after Razorpay confirms it.");refreshBilling();[5000,15000,30000].forEach(delay=>setTimeout(refreshBilling,delay));},
        modal:{ondismiss:()=>{setRenewing(false);refreshBilling();}},
      }).open();
    } catch(error) {toast.error(getErrorMessage(error));refreshBilling();}
    finally {setRenewing(false);}
  }
  async function continueRenewal(slotId?: number) {
    try {
      const {url}=await resumeRenewal.mutateAsync(slotId);
      window.location.assign(url);
    } catch(error) {toast.error(getErrorMessage(error));refreshBilling();}
  }
  async function disableRenewal(slotId?: number) {
    if (!window.confirm("Cancel auto-renewal? Already paid access stays until its expiry.")) return;
    try {const data=await stopRenewal.mutateAsync(slotId);toast.success(data.message);refreshBilling();}
    catch(error) {toast.error(getErrorMessage(error));}
  }

  const subscription = useSubscription();
  const checkout = useCheckout();
  const cancelSubscription = useCancelSubscription();
  // Every hook runs before the loading return below (React needs the same hooks each render).
  const usage = useUsage();
  const minutePacks = useMinutePacks();
  const buyPack = useBuyMinutePack();
  const [checkingOutPlan, setCheckingOutPlan] = useState<string | null>(null);
  const [buyingPack, setBuyingPack] = useState<number | null>(null);
  const numberSlots = useNumberSlots();
  const buyNumber = useBuyNumberSlot();
  const [buyingNumber, setBuyingNumber] = useState(false);
  const paymentPage = usePaymentPage();
  const [openingPage, setOpeningPage] = useState<string | null>(null);

  // Plans and the number add-on are paid on Razorpay Payment Pages; the
  // webhook applies one paid month to this workspace (matched by email).
  async function goToPaymentPage(product: string) {
    setOpeningPage(product);
    try {
      const { url } = await paymentPage.mutateAsync(product);
      window.location.assign(url);
    } catch (err) {
      toast.error(getErrorMessage(err));
      setOpeningPage(null);
    }
  }

  async function addNumber() {
    setBuyingNumber(true);
    try {
      const data = await buyNumber.mutateAsync();
      if (!window.Razorpay) {
        toast.error("Payment widget failed to load. Please refresh and try again.");
        return;
      }
      const user = currentUser();
      new window.Razorpay({
        key: data.razorpay_key_id,
        subscription_id: data.razorpay_subscription_id,
        name: "DigiDARA Technologies",
        description: "Dedicated calling number (monthly)",
        prefill: { name: user.full_name, email: user.email },
        theme: { color: "#0057c2" },
        handler: () => {
          toast.success("Payment received — your number slot is ready in a minute. Then pick a number on the Calling Number page.");
          [4000, 15000, 30000].forEach((delay) => setTimeout(() => numberSlots.refetch(), delay));
        },
        modal: { ondismiss: () => setBuyingNumber(false) },
      }).open();
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBuyingNumber(false);
    }
  }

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

  const limit = usage.data?.minute_limit ?? null;
  const extra = usage.data?.topup_minutes ?? 0;
  const used = usage.data?.minutes_used ?? 0;
  const allowance = limit ? limit + extra : null;
  const left = minutesLeft(usage.data);
  const out = left === 0;
  const pct = allowance ? Math.max(0, Math.min(100, ((allowance - used) / allowance) * 100)) : 100;
  const planName = plans.data?.find((plan) => plan.code === activePlanCode)?.name;
  const recurring = renewal.data?.subscription;
  const paidByPage = !!subscription.data?.paid_by_payment_page && !recurring;
  const anyPaymentPage = (plans.data || []).some((plan) => plan.payment_page);
  const statusLine =
    status === "active"
      ? `You're on ${planName ?? activePlanCode}${subscription.data?.current_period_end ? ` · ${paidByPage ? "paid until" : "renews"} ${new Date(subscription.data.current_period_end).toLocaleDateString()}` : ""}${subscription.data?.cancel_at_period_end ? " · cancels at period end" : ""}`
      : status === "trialing"
        ? "Free trial"
        : status === "pending_approval"
          ? "Awaiting approval from DigiDARA"
          : status
            ? `Status: ${status}`
            : "";

  return (
    <section className="billing-page">
      {/* ── Minutes hero ── */}
      <div className={`billing-hero${out ? " billing-hero-out" : ""}`}>
        <div className="billing-ring" style={{ ["--pct" as string]: `${pct}%` }} aria-hidden>
          <span>{allowance ? `${Math.round(pct)}%` : "∞"}</span>
          <small>{allowance ? "remaining" : "unlimited"}</small>
        </div>
        <div>
          <p className="billing-eyebrow">AI call minutes left this month</p>
          <p className="billing-big">
            {allowance ? (left ?? 0).toLocaleString("en-IN") : "Unlimited"}
            {allowance ? <span> of {allowance.toLocaleString("en-IN")} min</span> : null}
          </p>
          <p className="billing-sub">
            {out
              ? "All minutes used — calls are paused. Buy extra minutes or upgrade your plan to keep calling."
              : allowance
                ? `${used.toLocaleString("en-IN")} min used${extra ? ` · includes ${extra.toLocaleString("en-IN")} extra minutes` : ""}. Plan minutes reset on the 1st of each month.`
                : "This workspace has no minute limit."}
          </p>
          {statusLine && <p className="billing-status">{statusLine}</p>}
        </div>
      </div>

      {anyPaymentPage ? (
        <p className="billing-notice">
          Plans and numbers are paid securely on Razorpay. Use your login email ({currentUser().email || "your account email"}) on
          the payment page so the payment reaches this workspace. Pay once covers one month. Auto-renewal is a separate opt-in and requires Razorpay authorisation.
        </p>
      ) : !onlinePayment && (
        <p className="billing-notice">Online payment is opening soon. To choose a plan, buy minutes or add a number, contact DigiDARA.</p>
      )}

      {/* ── Monthly plans ── */}
      <div className="billing-section-head">
        <h3>Monthly plans</h3>
        <p>Prices exclude 18% GST.</p>
      </div>
      <div className="billing-grid">
        {(plans.data || []).map((plan) => {
          const isCurrent = plan.code === activePlanCode && status === "active";
          const popular = plan.code === "pro";
          return (
            <article className={`billing-card${popular ? " billing-card-popular" : ""}`} key={plan.code}>
              {popular && <span className="billing-ribbon">Recommended</span>}
              <p className="billing-card-name">{plan.name}</p>
              <p className="billing-card-price">
                ₹{(plan.price_inr_paise / 100).toLocaleString("en-IN")}<span>/month</span>
              </p>
              <ul>
                {planFeatures(plan).map((feature) => <li key={feature}>✓ {feature}</li>)}
              </ul>
              {plan.payment_page ? (
                <Button
                  variant={isCurrent ? "secondary" : "primary"}
                  onClick={() => goToPaymentPage(plan.code)}
                  disabled={openingPage !== null || !!recurring || (hasLivePlan && !paidByPage)}
                  title={hasLivePlan && !paidByPage ? "Your plan renews automatically; cancel it before paying here" : undefined}
                >
                  {openingPage === plan.code ? "Opening payment page…" : isCurrent ? "Pay once for next month" : "Pay once"}
                </Button>
              ) : !onlinePayment && !isCurrent ? (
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
              {renewal.data?.available && ["starter","pro","premium"].includes(plan.code) && <>
                <Button variant="secondary" className="mt-2" disabled={renewing || !!recurring || (hasLivePlan && plan.code !== activePlanCode)}
                  onClick={() => enableRenewal(plan.code,plan.price_inr_paise)}>
                  {renewing ? "Opening authorisation..." : "Enable auto-renewal"}
                </Button>
                <small>Rs {(Math.round(plan.price_inr_paise*1.18)/100).toLocaleString("en-IN")} / month including GST</small>
              </>}
            </article>
          );
        })}
      </div>
      {recurring && <div className="billing-notice" role="status">
        <strong>Auto-renewal: {recurring.status === "authenticated" ? "authorised" : recurring.status}</strong>
        <p>{recurring.plan_code}{recurring.next_charge_at ? ` - Next scheduled billing: ${displayDate(recurring.next_charge_at)}` : " - Complete authorisation in Razorpay"}.
          {recurring.cancel_at_period_end ? " Renewal cancellation requested." : " Payment confirmation controls access; authorisation alone does not activate a plan."}</p>
        {recurring.status === "created" && <Button onClick={()=>continueRenewal()} disabled={resumeRenewal.isPending}>
          {resumeRenewal.isPending ? "Opening Razorpay..." : "Continue authorisation"}
        </Button>}
        {!recurring.cancel_at_period_end && <Button variant="secondary" className="mt-2" onClick={()=>disableRenewal()} disabled={stopRenewal.isPending}>Cancel auto-renewal</Button>}
      </div>}
      {status === "active" && !paidByPage && !recurring && !subscription.data?.cancel_at_period_end && (
        <Button variant="ghost" className="mt-2" onClick={cancel} disabled={cancelSubscription.isPending}>
          Cancel subscription
        </Button>
      )}

      {/* ── Extra minutes (below the plans) ── */}
      {minutePacks.data?.packs.length ? (
        <>
          <div className="billing-section-head">
            <h3>Top up minutes</h3>
            <p>
              One-time packs — bigger packs cost less per minute. Added to this month&apos;s
              minutes; unused extra minutes end with the month.
            </p>
          </div>
          <div className="billing-grid">
            {minutePacks.data.packs.map((pack, i) => (
              <article className={`billing-card${i === 1 ? " billing-card-popular" : ""}`} key={pack.minutes}>
                {i === 1 && <span className="billing-ribbon">Most popular</span>}
                <p className="billing-card-name">{pack.minutes.toLocaleString("en-IN")} minutes</p>
                <p className="billing-card-price">₹{(pack.price_paise / 100).toLocaleString("en-IN")}</p>
                <ul>
                  <li>✓ ₹{pack.rate_paise / 100} per minute</li>
                  <li>✓ Calls resume instantly</li>
                  <li>✓ English + Tamil</li>
                </ul>
                <Button
                  variant={i === 1 ? "primary" : "secondary"}
                  disabled={!minutePacks.data?.checkout_enabled || buyingPack !== null}
                  onClick={() => buyMinutes(pack.minutes)}
                  title={minutePacks.data?.checkout_enabled ? undefined : "Online payment is opening soon"}
                >
                  {buyingPack === pack.minutes ? "Opening checkout…" : minutePacks.data?.checkout_enabled ? "Buy minutes" : "Contact DigiDARA"}
                </Button>
              </article>
            ))}
          </div>
        </>
      ) : null}

      {/* ── Add-ons ── */}
      {numberPrice ? (
        <>
          <div className="billing-section-head">
            <h3>Add-ons</h3>
          </div>
          <article className="billing-addon" aria-label="Dedicated phone number add-on">
            <div>
              <p className="billing-card-name">
                Dedicated phone number <span className="plan-badge">Add-on</span>
              </p>
              <ul>
                <li>✓ Your own Indian calling number for your campaigns</li>
                <li>✓ Available on every plan; add as many as you need</li>
                <li>✓ Billed monthly; if it is not renewed, the number is released</li>
              </ul>
              {numberSlots.data && (
                <div className="number-slot-list">
                  <p className="billing-sub">
                    {numberSlots.data.live_slots
                      ? `${numberSlots.data.numbers_used} of ${numberSlots.data.live_slots} paid number${numberSlots.data.live_slots === 1 ? "" : "s"} in use.`
                      : "No dedicated number yet."}
                  </p>
                  {numberSlots.data.slots.filter((slot) => slot.status === "active" || slot.status === "pending").map((slot) => (
                    <div className="number-slot" key={slot.id}>
                      <span>
                        Number slot #{slot.id} ·{" "}
                        {slot.status === "pending" ? "awaiting authorisation/payment" : slot.source === "legacy"
                          ? "included"
                          : slot.paid_until
                            ? `${slot.cancel_at_period_end ? "ends" : slot.source === "razorpay" ? "renews" : "paid until"} ${new Date(slot.paid_until + "Z").toLocaleDateString()}`
                            : "active"}
                      </span>
                      {slot.auto_renewal_pending && <>
                        <small>Recurring authorisation pending or scheduled</small>
                        <Button onClick={()=>continueRenewal(slot.id)} disabled={resumeRenewal.isPending}>Continue authorisation</Button>
                      </>}
                      {(slot.source === "razorpay" || slot.auto_renewal_pending) && !slot.cancel_at_period_end && (
                        <Button variant="ghost" onClick={() => disableRenewal(slot.id)} disabled={stopRenewal.isPending}>Cancel auto-renewal</Button>
                      )}
                      {slot.source === "manual" && !slot.auto_renewal_pending && renewal.data?.available && (
                        <Button variant="ghost" onClick={()=>enableRenewal("phone_number",numberPrice,slot.id)} disabled={renewing}>Enable auto-renewal for this number</Button>
                      )}
                    </div>
                  ))}
                </div>
              )}
              {numberSlots.data?.payment_page ? (
                <Button onClick={() => goToPaymentPage("phone_number")} disabled={openingPage !== null}>
                  {openingPage === "phone_number" ? "Opening payment page…" : "Add or renew a number"}
                </Button>
              ) : numberSlots.data?.checkout_enabled ? (
                <Button onClick={addNumber} disabled={buyingNumber}>
                  {buyingNumber ? "Opening checkout…" : "Add a number"}
                </Button>
              ) : (
                <Button variant="secondary" disabled title="Online payment is opening soon">
                  Contact DigiDARA
                </Button>
              )}
              {renewal.data?.available && <Button variant="secondary" className="mt-2" onClick={()=>enableRenewal("phone_number",numberPrice)} disabled={renewing}>
                Add a number with auto-renewal
              </Button>}
              <p className="billing-sub">Auto-renewal requires your authorisation. Existing paid time is preserved. Cancel future renewals from this page.</p>
            </div>
            <p className="billing-card-price">
              {formatPrice(numberPrice).replace("/mo", "")}<span>/month per number</span>
            </p>
          </article>
        </>
      ) : null}
    </section>
  );
}
