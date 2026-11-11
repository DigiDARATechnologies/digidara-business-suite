import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../../api/client";
import Badge from "../UI/Badge.jsx";
import Button from "../UI/Button.jsx";
import Card from "../UI/Card.jsx";
import { useAuth } from "../../context/AuthContext.jsx";
import { nextPlanCode, planName } from "../../planAccess.js";

const rupees = (paise) => `₹${(paise / 100).toLocaleString("en-IN")}`;
const billingDate = (value) => value ? new Date(value).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "Pending provider confirmation";
const APPROVED_PLAN_DISPLAY = {
  starter: { name: "Basic", price_paise: 79_900 },
  pro: { name: "Pro", price_paise: 249_900 },
  premium: { name: "Premium", price_paise: 499_900 },
};
const UPGRADE_LABELS = {
  ai_chat: "AI chat requires the Premium plan.",
  ai_followups: "AI follow-ups require the Pro or Premium plan.",
  workflows: "Workflow automation requires the Pro or Premium plan.",
  campaigns: "Lead Campaigns require the Pro or Premium plan.",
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
  const navigate = useNavigate();
  const [plans, setPlans] = useState([]);
  const [sub, setSub] = useState(null);
  const [busy, setBusy] = useState("");

  const load = () => Promise.all([api.get("/billing/plans"), api.get("/billing/subscription")])
    .then(([planResponse, subResponse]) => {
      setPlans(planResponse.data.plans.map((plan) => ({ ...plan, ...APPROVED_PLAN_DISPLAY[plan.code] })));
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
      .then(async ({ data }) => {
        setToast({ type: "success", message: data.message });
        const url = new URL(window.location.href);
        url.searchParams.delete("upgrade_plan");
        [...url.searchParams.keys()].filter((key) => key.startsWith("razorpay_")).forEach((key) => url.searchParams.delete(key));
        window.history.replaceState({}, "", url);
        window.localStorage.removeItem("crm_payment_page_plan");
        await load();
        navigate("/dashboard", { replace: true });
      })
      .catch(async (error) => {
        if (error?.response?.status !== 404) {
          setToast({ type: "error", message: error?.response?.data?.message || "Could not verify the recent payment" });
        }
        await load();
      })
      .finally(() => { setBusy(""); });
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const subscribe = async (code) => {
    if (!["active", "past_due"].includes(sub?.status)) {
      setBusy(code);
      try {
        if (!window.Razorpay) {
          await new Promise((resolve, reject) => {
            const script = document.createElement("script");
            script.src = "https://checkout.razorpay.com/v1/checkout.js";
            script.onload = resolve;
            script.onerror = () => { script.remove(); reject(new Error("Could not load payment checkout. Please retry.")); };
            document.head.appendChild(script);
          });
        }
        const { data } = await api.post("/billing/checkout", { plan_code: code });
        const checkout = new window.Razorpay({
          key: data.razorpay_key_id,
          subscription_id: data.razorpay_subscription_id,
          name: "BizDARA CRM",
          description: "Monthly CRM subscription",
          handler: async () => {
            setToast({ type: "success", message: "Payment submitted. Your plan updates after Razorpay confirms payment." });
            setBusy("");
            await load();
          },
          modal: { ondismiss: () => { setBusy(""); load(); } },
        });
        checkout.on("payment.failed", () => {
          setToast({ type: "error", message: "Payment was not completed. Please check billing before retrying." });
          setBusy("");
        });
        checkout.open();
      } catch (error) {
        setToast({ type: "error", message: error?.response?.data?.message || error.message || "Could not open subscription checkout" });
        setBusy("");
      }
      return;
    }
    setBusy(code);
    try {
      const { data } = await api.post("/billing/upgrade", { plan_code: code });
      setToast({ type: "success", message: data.message || "Your plan has been upgraded." });
      await load();
      navigate("/dashboard", { replace: true });
    } catch (error) {
      setToast({ type: "error", message: error?.response?.data?.message || error.message || "Checkout failed" });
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
      navigate("/dashboard", { replace: true });
    } catch (error) {
      setToast({ type: "error", message: error?.response?.data?.message || "Could not enable Premium test access" });
    } finally {
      setBusy("");
    }
  };

  if (!sub) return <Card><p>Loading plan…</p></Card>;
  const paidLive = ["active", "past_due"].includes(sub.status);
  const nextUpgrade = nextPlanCode(sub);
  const requestedUpgrade = new URLSearchParams(window.location.search).get("upgrade");
  const requestedPlan = new URLSearchParams(window.location.search).get("upgrade_plan");
  const highlightedUpgrade = requestedPlan === nextUpgrade ? requestedPlan : nextUpgrade;
  return (
    <div className="settings-stack">
      {sub.status === "trialing" && (
        <div className="access-denied" role="status">
          <strong>Your 7-day Premium trial is active</strong>
          <span>You can use every Premium feature until {billingDate(sub.period_end)}. Choose any plan before the trial ends to keep uninterrupted access.</span>
        </div>
      )}
      {sub.status === "expired" && (
        <div className="access-denied" role="status">
          <strong>Your 7-day Premium trial has ended</strong>
          <span>Choose a plan below to reactivate your workspace and continue to the dashboard.</span>
        </div>
      )}
      {sub.payment_test_mode && (
        <div className="access-denied" role="status">
          <strong>Razorpay Test Mode</strong>
          <span>Basic is {rupees(sub.payment_validation_amounts_paise?.starter || 100)}, Pro is {rupees(sub.payment_validation_amounts_paise?.pro || 200)}, and Premium is {rupees(sub.payment_validation_amounts_paise?.premium || 300)}. No real money is charged.</span>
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
      <section className="billing-catalog-head">
        <div>
          <span>CRM PLAN ACCESS</span>
          <h2>Choose the right plan for your workspace</h2>
          <p>{nextUpgrade ? `Your next available upgrade is ${planName(nextUpgrade)}. Review its features below.` : "Features and limits below match the finalized DigiDARA AI Powered CRM plan structure."}</p>
        </div>
      </section>

      <div className="billing-plans">
        {plans.map((plan) => {
          const isCurrent = ["active", "past_due", "testing"].includes(sub.status) && plan.code === sub.plan_code;
          const presentation = planPresentation(plan);
          const validationAmount = sub.payment_validation_amounts_paise?.[plan.code];
          const isUpgradeTarget = plan.code === nextUpgrade;
          const canChoosePlan = isAdmin && (paidLive ? isUpgradeTarget : !["exempt", "testing"].includes(sub.status));
          return (
            <Card key={plan.code} className={`billing-plan ${plan.code === "pro" ? "recommended" : ""} ${plan.code === highlightedUpgrade ? "upgrade-target" : ""}`}>
              <div className="integration-head"><div><h2 className="billing-plan-name">{plan.name}</h2></div>{plan.code === "pro" && <Badge tone="teal">Recommended</Badge>}</div>
              <p className="billing-price">{rupees(plan.price_paise)}<small>/license/month</small></p>
              <p>{rupees(Math.round(plan.price_paise * 1.18))} including GST / month</p>
              <p><strong>1 CRM user license</strong><br />One active user, including the administrator.</p>
              {presentation.heading && <h3>{presentation.heading}</h3>}
              <ul>{presentation.items.map((item) => <li key={item}>{item}</li>)}</ul>
              {isCurrent ? <Button variant="secondary" disabled>Current plan</Button> : canChoosePlan ? (
                <Button disabled={!!busy} onClick={() => {
                  if (sub.test_upgrade_enabled && plan.code === "premium") {
                    enableTestPremium();
                    return;
                  }
                  subscribe(plan.code);
                }}>
                  {busy === "premium-test" ? "Enabling test access..." : busy === plan.code ? "Opening payment..." : sub.test_upgrade_enabled && plan.code === "premium" ? "Test Premium access" : `${paidLive ? "Upgrade to" : "Subscribe to"} ${plan.name}${validationAmount ? ` · ${rupees(validationAmount)}` : ""}`}

                </Button>
              ) : isUpgradeTarget ? <small className="credential-note">Ask an admin to upgrade to {plan.name}.</small> : null}
            </Card>
          );
        })}
      </div>
      <section className="billing-enterprise-row" aria-labelledby="enterprise-plan-title">
        <Card className="billing-plan enterprise-plan">
          <div className="integration-head"><div><h2 className="billing-plan-name" id="enterprise-plan-title">Enterprise</h2></div><Badge>Custom</Badge></div>
          <p className="billing-price enterprise-price">Contact us<small>tailored pricing</small></p>
          <p>For larger teams that need custom capacity, rollout support, security planning and integrations.</p>
          <h3>Everything in Premium, plus:</h3>
          <ul className="enterprise-feature-grid">
            <li>Custom integrations</li>
            <li>Advanced security</li>
            <li>Data migration</li>
            <li>Enterprise limits</li>
            <li>Dedicated setup</li>
            <li>Priority support</li>
          </ul>
          {isAdmin
            ? <Button onClick={() => navigate("/contact-support?topic=Enterprise plan")}>Contact Enterprise Sales</Button>
            : <small className="credential-note">Ask an administrator to contact Enterprise Sales.</small>}
        </Card>
      </section>
      <small className="credential-note billing-footnote">Each price is for one active CRM user license, including the administrator. Prices exclude 18% GST. Annual billing (12 months for the price of 10) is available on request.</small>
    </div>
  );
}
