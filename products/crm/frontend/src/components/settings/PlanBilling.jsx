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
      navigate("/dashboard", { replace: true });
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
      const url = new URL(window.location.href);
      url.searchParams.delete("extra_users");
      window.history.replaceState({}, "", url);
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
      navigate("/dashboard", { replace: true });
    } catch (error) {
      setToast({ type: "error", message: error?.response?.data?.message || "Could not enable Premium test access" });
    } finally {
      setBusy("");
    }
  };

  if (!sub) return <Card><p>Loading plan…</p></Card>;
  const current = plans.find((plan) => plan.code === sub.plan_code);
  const paidLive = ["active", "past_due"].includes(sub.status);
  const nextUpgrade = nextPlanCode(sub);
  const requestedUpgrade = new URLSearchParams(window.location.search).get("upgrade");
  const requestedPlan = new URLSearchParams(window.location.search).get("upgrade_plan");
  const requestedExtraUsers = Math.max(0, Math.min(100, Number(new URLSearchParams(window.location.search).get("extra_users")) || 0));
  const highlightedUpgrade = requestedPlan === nextUpgrade ? requestedPlan : nextUpgrade;
  const selectedMemberCount = current
    ? Math.max(1, Number(extraUsers[sub.plan_code] ?? (requestedExtraUsers || 1)))
    : 1;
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
          const seatCount = Number(extraUsers[plan.code] ?? (plan.code === sub.plan_code ? requestedExtraUsers : 0));
          const totalPrice = plan.price_paise + seatCount * plan.extra_user_paise;
          const presentation = planPresentation(plan);
          const validationAmount = sub.payment_validation_amounts_paise?.[plan.code];
          const isUpgradeTarget = plan.code === nextUpgrade;
          const canChoosePlan = isAdmin && (paidLive ? isUpgradeTarget : !["exempt", "testing"].includes(sub.status));
          return (
            <Card key={plan.code} className={`billing-plan ${plan.code === "pro" ? "recommended" : ""} ${plan.code === highlightedUpgrade ? "upgrade-target" : ""}`}>
              <div className="integration-head"><div><h2 className="billing-plan-name">{plan.name}</h2></div>{plan.code === "pro" && <Badge tone="teal">Recommended</Badge>}</div>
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
      <small className="credential-note billing-footnote">Prices exclude 18% GST. Annual billing (12 months for the price of 10) is available on request.</small>

      {current && <section className="member-addon-section" aria-labelledby="member-addon-title">
        <h2 id="member-addon-title">Add-ons</h2>
        <Card className="extra-user-billing-card">
          <div className="member-addon-copy">
            <div className="member-addon-heading"><h3>Additional CRM member</h3><Badge tone="purple">Add-on</Badge></div>
            <ul>
              <li>Give one more employee their own secure CRM login</li>
              <li>Available with every plan; add only the members you need</li>
              <li>Billed monthly with your workspace subscription</li>
            </ul>
            <p>Your {current.name} plan includes {current.users} member{current.users === 1 ? "" : "s"}, including the administrator. You currently have {sub.extra_user_count || 0} paid add-on member{sub.extra_user_count === 1 ? "" : "s"}.</p>
          </div>
          <div className="member-addon-price">
            <strong>{rupees(current.extra_user_paise)}</strong>
            <span>/month per member</span>
          </div>
          <div className="member-addon-purchase">
            <label>
              <span>Members to add</span>
              <select value={selectedMemberCount} disabled={!!busy} onChange={(event) => setExtraUsers((old) => ({ ...old, [sub.plan_code]: Number(event.target.value) }))}>
                {Array.from({ length: 10 }, (_, index) => index + 1).map((count) => <option value={count} key={count}>{count} member{count === 1 ? "" : "s"}</option>)}
              </select>
            </label>
            <div className="extra-user-total">
              <span>Additional monthly cost</span>
              <strong>{rupees(current.extra_user_paise * selectedMemberCount)}</strong>
            </div>
            {isAdmin ? <Button disabled={!!busy || !sub.online_payment || ["exempt", "testing"].includes(sub.status)} onClick={() => paidLive ? addSeats(selectedMemberCount) : subscribe(sub.plan_code, selectedMemberCount)}>{busy === "seats" ? "Adding members..." : busy === sub.plan_code ? "Opening payment..." : paidLive ? `Add ${selectedMemberCount} member${selectedMemberCount === 1 ? "" : "s"}` : `Continue with ${current.name}`}</Button> : <small className="credential-note">Ask an administrator to add paid members.</small>}
            {!sub.online_payment && <small className="credential-note">Member checkout becomes available when online billing is connected.</small>}
          </div>
        </Card>
      </section>}

      {sub.extra_user_count > 0 && current && (
        <Card className="employee-seat-summary">
          <div className="employee-seat-summary-head">
            <div><span>EMPLOYEE SEAT BILLING</span><h2>{sub.extra_user_count} additional employee seat{sub.extra_user_count === 1 ? "" : "s"}</h2><p>Extra seats are included in the workspace's monthly plan renewal.</p></div>
            <Badge tone="teal">Monthly</Badge>
          </div>
          <div className="employee-seat-summary-grid">
            <div><span>Total seat capacity</span><strong>{sub.limits?.users ?? "Unlimited"}</strong></div>
            <div><span>Monthly seat charge</span><strong>{rupees(sub.extra_user_count * (sub.extra_user_price_paise || current.extra_user_paise))}</strong></div>
            <div><span>Seats added</span><strong>{billingDate(sub.seat_added_at)}</strong></div>
            <div><span>Next renewal</span><strong>{billingDate(sub.period_end)}</strong></div>
          </div>
          <p className="employee-seat-reminder-note">All active employees receive a CRM notification when seats are added and after each monthly renewal.</p>
        </Card>
      )}
    </div>
  );
}
