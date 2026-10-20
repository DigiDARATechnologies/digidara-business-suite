import { useEffect, useState } from "react";
import api from "../../api/client";
import Badge from "../UI/Badge.jsx";
import Button from "../UI/Button.jsx";
import Card from "../UI/Card.jsx";
import { useAuth } from "../../context/AuthContext.jsx";
import { nextPlanCode, planName } from "../../planAccess.js";

const rupees = (paise) => `₹${(paise / 100).toLocaleString("en-IN")}`;
const STATUS_LABELS = {
  legacy: ["Unlimited (early workspace)", "teal"],
  exempt: ["Internal company access", "teal"],
  trialing: ["3-day free trial", "amber"],
  active: ["Active", "teal"],
  testing: ["Testing only", "amber"],
  past_due: ["Payment due", "red"],
  expired: ["Ended — choose a plan", "red"],
  cancelled: ["Cancelled", "red"],
  halted: ["Payment failed", "red"],
};

const UPGRADE_LABELS = {
  ai_chat: "AI chat requires the Premium plan.",
  ai_followups: "AI follow-ups require the Pro or Premium plan.",
  workflows: "Workflow automation requires the Pro or Premium plan.",
  campaigns: "Campaigns require the Pro or Premium plan.",
};

function planPresentation(plan) {
  if (plan.code === "starter") return {
    heading: null,
    items: [
      "Leads, customers & staff assignment",
      "Pipeline, tasks & calendar",
      "Dashboard & standard reports",
      "Search, filters & duplicate detection",
      "CSV import / export",
      "Lead field customization",
      "Basic admin / staff permissions",
      "Manual WhatsApp & email sending",
      "1 connected lead source",
      "Email support",
    ],
  };
  if (plan.code === "pro") return {
    heading: "Everything in Basic, plus:",
    items: [
      "WhatsApp & email campaigns",
      "AI Hot / Warm / Cold classification",
      "Automated AI follow-ups & scoring",
      "3 connected lead sources (total)",
      "10 workflow rules",
      "Webhooks & Voice AI integration",
      "Email + chat support",
    ],
  };
  return {
    heading: "Everything in Pro, plus:",
    items: [
      "10 connected lead sources (total)",
      "50 workflow rules (total)",
      "AI chat on permitted CRM data",
      "Custom roles & permissions",
      "Priority support + onboarding call",
    ],
  };
}

export default function PlanBilling({ isAdmin, setToast }) {
  const { refreshSubscription } = useAuth();
  const [plans, setPlans] = useState([]);
  const [sub, setSub] = useState(null);
  const [busy, setBusy] = useState("");
  const [extraUsers, setExtraUsers] = useState({});

  const load = () => Promise.all([api.get("/billing/plans"), api.get("/billing/subscription")])
    .then(([planResponse, subResponse]) => {
      setPlans(planResponse.data.plans);
      setSub(subResponse.data);
      refreshSubscription().catch(() => {});
    })
    .catch((error) => setToast({ type: "error", message: error?.response?.data?.message || "Could not load billing" }));

  useEffect(() => {
    const callbackParams = new URLSearchParams(window.location.search);
    const paymentId = callbackParams.get("razorpay_payment_id");
    const storedCode = window.localStorage.getItem("crm_payment_page_plan");
    const code = ["starter", "pro", "premium"].includes(storedCode)
      ? storedCode
      : callbackParams.get("upgrade_plan");
    if (!["starter", "pro", "premium"].includes(code)) {
      load();
      return;
    }
    setBusy(code);
    api.post("/billing/claim-recent-payment", { plan_code: code, payment_id: paymentId || undefined })
      .then(({ data }) => {
        setToast({ type: "success", message: data.message });
        const url = new URL(window.location.href);
        url.searchParams.delete("upgrade_plan");
        [...url.searchParams.keys()].filter((key) => key.startsWith("razorpay_")).forEach((key) => url.searchParams.delete(key));
        window.history.replaceState({}, "", url);
        window.localStorage.removeItem("crm_payment_page_plan");
      })
      .catch((error) => {
        if (error?.response?.status !== 404) {
          setToast({ type: "error", message: error?.response?.data?.message || "Could not verify the recent payment" });
        }
      })
      .finally(() => { setBusy(""); load(); });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const subscribe = async (code, selectedExtraUsers = Number(extraUsers[code] || 0)) => {
    const usePlanPaymentLink = !["active", "past_due"].includes(sub?.status)
      || sub?.payment_test_mode
      || sub?.payment_live_validation_mode;
    if (usePlanPaymentLink) {
      setBusy(code);
      try {
        const { data } = await api.post("/billing/payment-page-intent", {
          plan_code: code,
          extra_users: Number(selectedExtraUsers),
        });
        window.localStorage.setItem("crm_payment_page_plan", code);
        window.location.assign(data.payment_url);
      } catch (error) {
        setToast({ type: "error", message: error?.response?.data?.message || "Could not start payment" });
        setBusy("");
      }
      return;
    }
    setBusy(code);
    try {
      const { data } = await api.post("/billing/upgrade", { plan_code: code, extra_users: Number(selectedExtraUsers) });
      setToast({ type: "success", message: data.message || "Your plan has been upgraded." });
      await load();
    } catch (error) {
      setToast({ type: "error", message: error?.response?.data?.message || error.message || "Checkout failed" });
    } finally {
      setBusy("");
    }
  };

  const addSeats = async (additionalUsers) => {
    setBusy("seats");
    try {
      const { data } = await api.post("/billing/seats", { additional_users: Number(additionalUsers) });
      setToast({ type: "success", message: data.message || "Employee seats added." });
      await load();
    } catch (error) {
      setToast({ type: "error", message: error?.response?.data?.message || "Could not add employee seats" });
    } finally {
      setBusy("");
    }
  };

  const enableTestPremium = async () => {
    if (!window.confirm("Enable Premium for testing? This access will stop when Razorpay is configured.")) return;
    setBusy("premium-test");
    try {
      const { data } = await api.post("/billing/test-upgrade", { plan_code: "premium" });
      setToast({ type: "success", message: data.message });
      await load();
    } catch (error) {
      setToast({ type: "error", message: error?.response?.data?.message || "Could not enable Premium test access" });
    } finally {
      setBusy("");
    }
  };

  const cancel = async () => {
    if (!window.confirm("Cancel your plan? It stays active until the end of the current billing period.")) return;
    setBusy("cancel");
    try {
      const { data } = await api.post("/billing/cancel");
      setToast({ type: "success", message: data.message });
      load();
    } catch (error) {
      setToast({ type: "error", message: error?.response?.data?.message || "Cancel failed" });
    } finally {
      setBusy("");
    }
  };

  if (!sub) return <Card><p>Loading plan…</p></Card>;
  const [statusLabel, tone] = STATUS_LABELS[sub.status] || [sub.status, "amber"];
  const current = plans.find((plan) => plan.code === sub.plan_code);
  const live = ["active", "past_due", "testing"].includes(sub.status);
  const paidLive = ["active", "past_due"].includes(sub.status);
  const nextUpgrade = nextPlanCode(sub);
  const meters = [
    ["Users", sub.usage.users, sub.limits.users],
    ["Workflow rules", sub.usage.workflows, sub.limits.workflows],
    ["Connected lead sources", sub.usage.sources, sub.limits.sources],
  ];
  const providerUsage = sub.provider_usage?.services || {};
  const requestedUpgrade = new URLSearchParams(window.location.search).get("upgrade");
  const requestedPlan = new URLSearchParams(window.location.search).get("upgrade_plan");
  const requestedExtraUsers = Math.max(0, Math.min(100, Number(new URLSearchParams(window.location.search).get("extra_users")) || 0));
  const highlightedUpgrade = requestedPlan === nextUpgrade ? requestedPlan : nextUpgrade;
  const providerMeters = [
    ["WhatsApp messages", providerUsage.whatsapp?.units || 0],
    ["AI requests", providerUsage.ai?.units || 0],
    ["Voice AI calls started", providerUsage.voice_ai?.units || 0],
  ];

  return (
    <div className="settings-stack">
      {sub.payment_test_mode && (
        <div className="access-denied" role="status">
          <strong>Razorpay Test Mode</strong>
          <span>Basic is {rupees(sub.payment_validation_amounts_paise?.starter || 100)}, Pro is {rupees(sub.payment_validation_amounts_paise?.pro || 200)}, and Premium is {rupees(sub.payment_validation_amounts_paise?.premium || 300)}. No real money is charged.</span>
        </div>
      )}
      {sub.payment_live_validation_mode && (
        <div className="access-denied" role="alert">
          <strong>LIVE plan validation</strong>
          <span>Basic is {rupees(sub.payment_validation_amounts_paise?.starter || 100)}, Pro is {rupees(sub.payment_validation_amounts_paise?.pro || 200)}, and Premium is {rupees(sub.payment_validation_amounts_paise?.premium || 300)}. These are real Razorpay payments.</span>
        </div>
      )}
      {UPGRADE_LABELS[requestedUpgrade] && (
        <div className="access-denied" role="status">
          <strong>Upgrade required</strong>
          <span>{UPGRADE_LABELS[requestedUpgrade]} Your Basic CRM data and features remain available.</span>
        </div>
      )}
      {isAdmin && !sub.online_payment && (
        <div className="access-denied" role="status">
          <strong>Premium checkout is unavailable</strong>
          <span>{sub.online_payment_message || "Online payment is not available on this server."} {sub.test_upgrade_enabled ? "Testing-only Premium access is available below." : "Your current plan remains active; Premium access is granted only after a verified upgrade."}</span>
        </div>
      )}
      <Card>
        <div className="integration-head">
          <div>
            <h2>{sub.status === "legacy" ? "Early workspace" : sub.status === "exempt" ? "DigiDARA internal workspace" : `${current?.name || "Pro"} ${sub.status === "trialing" ? "trial" : "plan"}`}</h2>
            <p>
              {sub.status === "legacy" && "Your workspace predates billing and has unlimited access. Choose a plan whenever you're ready."}
              {sub.status === "exempt" && "This verified company workspace has full access without purchasing a plan."}
              {sub.status === "trialing" && sub.period_end && `Trial ends ${new Date(sub.period_end + "Z").toLocaleDateString()} — Pro features included.`}
              {live && sub.period_end && `Renews ${new Date(sub.period_end + "Z").toLocaleDateString()}.`}
              {sub.read_only && "Your workspace is read-only until you choose a plan below."}
            </p>
          </div>
          <Badge tone={tone}>{statusLabel}</Badge>
        </div>
        <div className="billing-meters">
          {meters.map(([label, used, limit]) => (
            <div key={label}>
              <span>{label}</span>
              <strong>{used}{limit == null ? "" : ` / ${limit}`}</strong>
              {limit ? <i style={{ width: `${Math.min(100, (used / limit) * 100)}%` }} /> : null}
            </div>
          ))}
        </div>
        <h3>Separate provider usage ({sub.provider_usage?.period || "current month"})</h3>
        <div className="billing-meters">
          {providerMeters.map(([label, used]) => (
            <div key={label}><span>{label}</span><strong>{used}</strong></div>
          ))}
        </div>
        <small className="credential-note">
          WhatsApp, AI and Voice AI provider usage is outside the plan price.
          {sub.provider_usage?.total_charge_paise > 0 ? ` Current configured usage charge: ${rupees(sub.provider_usage.total_charge_paise)}.` : " Usage rates are awaiting final approval."}
        </small>
        {paidLive && isAdmin && <Button variant="secondary" disabled={busy === "cancel"} onClick={cancel}>{busy === "cancel" ? "Cancelling..." : "Cancel plan"}</Button>}
      </Card>

      {requestedExtraUsers > 0 && current && (
        <Card className="extra-user-billing-card">
          <div>
            <span>EXTRA CRM ACCESS</span>
            <h2>Add employees to your {current.name} plan</h2>
            <p>Your plan includes {current.users} users including the admin. Additional users cost {rupees(current.extra_user_paise)} per user/month.</p>
          </div>
          <label>
            <span>Extra users</span>
            <select value={extraUsers[sub.plan_code] || requestedExtraUsers} onChange={(event) => setExtraUsers((old) => ({ ...old, [sub.plan_code]: Number(event.target.value) }))}>
              <option value="1">1 user</option>
              <option value="2">2 users</option>
            </select>
          </label>
          <div className="extra-user-total">
            <span>Additional monthly cost</span>
            <strong>{rupees(current.extra_user_paise * Number(extraUsers[sub.plan_code] || requestedExtraUsers))}</strong>
          </div>
          {isAdmin ? <Button disabled={!!busy} onClick={() => paidLive ? addSeats(extraUsers[sub.plan_code] || requestedExtraUsers) : subscribe(sub.plan_code, extraUsers[sub.plan_code] || requestedExtraUsers)}>{busy === "seats" ? "Adding seats..." : paidLive ? `Add ${extraUsers[sub.plan_code] || requestedExtraUsers} extra user${Number(extraUsers[sub.plan_code] || requestedExtraUsers) === 1 ? "" : "s"}` : `Pay for ${current.name} securely`}</Button> : <small className="credential-note">Ask an admin to add paid users.</small>}
        </Card>
      )}

      <section className="billing-catalog-head">
        <div>
          <span>CRM PLAN ACCESS</span>
          <h2>Choose the right plan for your workspace</h2>
          <p>{nextUpgrade ? `Your next available upgrade is ${planName(nextUpgrade)}. Review its features below.` : "Features and limits below match the finalized DigiDARA CRM plan structure."}</p>
        </div>
      </section>

      {isAdmin && (
        <Card className="razorpay-payment-page-card">
          <div>
            <span>RAZORPAY SECURE PAYMENT</span>
            <h2>Plan-specific secure checkout</h2>
            <p>Choose a plan below. DigiDARA creates the correct Razorpay payment link and applies only the plan whose exact amount is verified.</p>
          </div>
        </Card>
      )}

      <div className="billing-plans">
        {plans.map((plan) => {
          const isCurrent = ["active", "past_due", "testing"].includes(sub.status) && plan.code === sub.plan_code;
          const seatCount = Number(extraUsers[plan.code] ?? (plan.code === sub.plan_code ? requestedExtraUsers : 0));
          const totalPrice = plan.price_paise + seatCount * plan.extra_user_paise;
          const presentation = planPresentation(plan);
          const validationAmount = sub.payment_validation_amounts_paise?.[plan.code];
          const isUpgradeTarget = plan.code === nextUpgrade;
          const canChoosePlan = isAdmin && (paidLive ? isUpgradeTarget : !["exempt", "testing"].includes(sub.status));
          return (
            <Card key={plan.code} className={`billing-plan ${plan.code === "pro" ? "recommended" : ""} ${plan.code === highlightedUpgrade ? "upgrade-target" : ""}`}>
              <div className="integration-head"><div><h2>{plan.name}</h2></div>{plan.code === "pro" && <Badge tone="teal">Recommended</Badge>}</div>
              <p className="billing-price">{rupees(totalPrice)}<small>/month</small></p>
              <p><strong>{plan.users} users including admin</strong><br />Extra user: {rupees(plan.extra_user_paise)} / month</p>
              {presentation.heading && <h3>{presentation.heading}</h3>}
              <ul>{presentation.items.map((item) => <li key={item}>{item}</li>)}</ul>
              {canChoosePlan && <label className="credential-note">Extra users
                <input type="number" min="0" max="100" value={seatCount} disabled={!!busy}
                  onChange={(event) => setExtraUsers((old) => ({ ...old, [plan.code]: Math.max(0, Math.min(100, Number(event.target.value) || 0)) }))} />
              </label>}
              {isCurrent ? <Button variant="secondary" disabled>Current plan</Button> : canChoosePlan ? (
                <Button disabled={!!busy} onClick={() => {
                  if (sub.test_upgrade_enabled && plan.code === "premium") {
                    enableTestPremium();
                    return;
                  }
                  subscribe(plan.code, seatCount);
                }}>
                  {busy === "premium-test" ? "Enabling test access..." : busy === plan.code ? "Opening payment..." : sub.test_upgrade_enabled && plan.code === "premium" ? "Test Premium access" : `${paidLive ? "Upgrade to" : "Pay for"} ${plan.name}${validationAmount ? ` · ${rupees(validationAmount)}` : ""}`}
                </Button>
              ) : isUpgradeTarget ? <small className="credential-note">Ask an admin to upgrade to {plan.name}.</small> : null}
            </Card>
          );
        })}
      </div>
      <div className="billing-policy-grid">
        <Card className="billing-policy-card">
          <span className="billing-policy-icon" aria-hidden="true">₹</span>
          <div>
            <h3>Billing & access</h3>
            <p>WhatsApp, AI and Voice AI provider usage is charged separately. Workflow execution limits will be finalized separately. Integrations are available only when verified working.</p>
          </div>
        </Card>
      </div>
      <small className="credential-note billing-footnote">Prices exclude 18% GST. Annual billing (12 months for the price of 10) is available on request.</small>
    </div>
  );
}
