import { useEffect, useState } from "react";
import api from "../../api/client";
import Badge from "../UI/Badge.jsx";
import Button from "../UI/Button.jsx";
import Card from "../UI/Card.jsx";

const rupees = (paise) => `₹${(paise / 100).toLocaleString("en-IN")}`;
const STATUS_LABELS = {
  legacy: ["Unlimited (early workspace)", "teal"],
  trialing: ["Free trial", "amber"],
  active: ["Active", "teal"],
  past_due: ["Payment due", "red"],
  expired: ["Ended — choose a plan", "red"],
  cancelled: ["Cancelled", "red"],
  halted: ["Payment failed", "red"],
};

function features(plan) {
  return [
    `${plan.users} users included · extra user ${rupees(plan.extra_user_paise)}/mo`,
    "Leads, pipeline, tasks, calendar, customers",
    plan.campaigns ? "WhatsApp & email campaigns + templates" : "WhatsApp & Gmail manual sends",
    plan.ai_followups ? "AI follow-ups & lead scoring" : null,
    plan.workflows === 0 ? null : plan.workflows == null ? "Unlimited workflow automation" : `${plan.workflows} workflow rules`,
    plan.sources == null ? "Connect Voice AI, Automation & webhooks" : `${plan.sources} connected lead source`,
    plan.ai_chat ? "AI Chat on your CRM data" : null,
    plan.custom_roles ? "Custom roles & permissions" : null,
    `${plan.support} support`,
  ].filter(Boolean);
}

function loadCheckoutScript() {
  if (window.Razorpay) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = resolve;
    script.onerror = () => reject(new Error("Could not load Razorpay checkout"));
    document.body.appendChild(script);
  });
}

export default function PlanBilling({ isAdmin, setToast }) {
  const [plans, setPlans] = useState([]);
  const [sub, setSub] = useState(null);
  const [busy, setBusy] = useState("");

  const load = () => Promise.all([api.get("/billing/plans"), api.get("/billing/subscription")])
    .then(([planResponse, subResponse]) => { setPlans(planResponse.data.plans); setSub(subResponse.data); })
    .catch((error) => setToast({ type: "error", message: error?.response?.data?.message || "Could not load billing" }));

  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const subscribe = async (code) => {
    setBusy(code);
    try {
      const { data } = await api.post("/billing/checkout", { plan_code: code });
      await loadCheckoutScript();
      new window.Razorpay({
        key: data.razorpay_key_id,
        subscription_id: data.razorpay_subscription_id,
        name: "DigiDARA CRM",
        description: `${plans.find((p) => p.code === code)?.name} plan`,
        handler: () => { setToast({ type: "success", message: "Payment received — your plan activates in a moment." }); setTimeout(load, 4000); },
        theme: { color: "#2e2a6b" },
      }).open();
    } catch (error) {
      setToast({ type: "error", message: error?.response?.data?.message || error.message || "Checkout failed" });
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
  const live = sub.status === "active" || sub.status === "past_due";
  const meters = [
    ["Users", sub.usage.users, sub.limits.users],
    ["Workflow rules", sub.usage.workflows, sub.limits.workflows],
    ["Connected lead sources", sub.usage.sources, sub.limits.sources],
  ];

  return (
    <div className="settings-stack">
      <Card>
        <div className="integration-head">
          <div>
            <h2>{sub.status === "legacy" ? "Early workspace" : `${current?.name || "Pro"} ${sub.status === "trialing" ? "trial" : "plan"}`}</h2>
            <p>
              {sub.status === "legacy" && "Your workspace predates billing and has unlimited access. Choose a plan whenever you're ready."}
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
        {live && isAdmin && <Button variant="secondary" disabled={busy === "cancel"} onClick={cancel}>{busy === "cancel" ? "Cancelling..." : "Cancel plan"}</Button>}
      </Card>

      <div className="billing-plans">
        {plans.map((plan) => {
          const isCurrent = live && plan.code === sub.plan_code;
          return (
            <Card key={plan.code} className={`billing-plan ${plan.code === "pro" ? "recommended" : ""}`}>
              <div className="integration-head"><div><h2>{plan.name}</h2></div>{plan.code === "pro" && <Badge tone="teal">Recommended</Badge>}</div>
              <p className="billing-price">{rupees(plan.price_paise)}<small>/month</small></p>
              <ul>{features(plan).map((item) => <li key={item}>{item}</li>)}</ul>
              {isCurrent ? <Button variant="secondary" disabled>Current plan</Button> : isAdmin ? (
                <Button disabled={!!busy || live || !sub.online_payment} onClick={() => subscribe(plan.code)}>
                  {busy === plan.code ? "Opening checkout..." : !sub.online_payment ? "Contact DigiDARA to subscribe" : live ? "Cancel current plan to switch" : `Choose ${plan.name}`}
                </Button>
              ) : <small className="credential-note">Ask an admin to change the plan.</small>}
            </Card>
          );
        })}
      </div>
      <small className="credential-note">Prices exclude 18% GST. Annual billing (12 months for the price of 10) is available on request.</small>
    </div>
  );
}
