import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import api from "../../api/client";
import Badge from "../UI/Badge.jsx";
import Button from "../UI/Button.jsx";
import Card from "../UI/Card.jsx";
import Modal from "../UI/Modal.jsx";
import { useAuth } from "../../context/AuthContext.jsx";
import { planName } from "../../planAccess.js";
import { openSubscriptionCheckout } from "../../utils/razorpayCheckout.js";

const formatDate = (value) => value
  ? new Date(value).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })
  : "—";

const FEATURE_LABELS = {
  starter: ["Core CRM dashboard", "Lead, customer and task management", "Pipeline, import and export", "Individual WhatsApp and email", "Basic workflows and reports"],
  growth: ["Everything in Starter", "WhatsApp inbox and bulk messaging", "WhatsApp campaigns", "AI lead scoring and summaries", "Advanced workflows and reports"],
  pro: ["Everything in Growth", "Customer 360", "AI assistant and AI follow-ups", "Campaign exports", "Custom roles, branches and Voice AI"],
  business: ["Everything in Pro", "Confirmed CRM actions", "Higher AI, campaign and storage capacity", "Expanded workflow, form, field and branch capacity"],
};

const LIMIT_LABELS = {
  records: "Lead + customer records",
  storage_bytes: "Storage",
  custom_fields: "Custom fields",
  custom_forms: "Custom forms",
  workflows: "Workflows",
  ai_credits: "AI credits / month",
  campaign_contacts: "Campaign contacts / month",
  branches: "Branches",
};

const METHOD_LABELS = { card: "Card", upi: "UPI AutoPay", emandate: "Netbanking / debit-card e-mandate" };
const STATUS_LABELS = {
  trialing: "Trial", authenticated: "Autopay set up", active: "Active", past_due: "Payment failed",
  halted: "Payment failed", cancelled: "Cancelled", expired: "Expired", exempt: "Exempt", testing: "Testing",
};

const INDIAN_STATES = [
  "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh", "Chhattisgarh",
  "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir",
  "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
  "Mizoram", "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
  "Uttar Pradesh", "Uttarakhand", "West Bengal",
];

function formatLimit(key, value) {
  if (key === "storage_bytes") return `${Math.round(value / (1024 ** 3))} GB`;
  return Number(value).toLocaleString("en-IN");
}

const apiMessage = (error, fallback) => error?.response?.data?.message || error?.message || fallback;

function actionLabel(plan) {
  if (plan.action === "current") return "Current plan";
  if (plan.action === "scheduled") return "Scheduled";
  if (plan.action === "subscribe") return "Subscribe";
  if (plan.action === "resubscribe") return "Turn autopay back on";
  return `${plan.action === "upgrade" ? "Upgrade" : "Downgrade"} to ${plan.name}`;
}

function startsText(preview) {
  if (!preview) return "";
  if (preview.starts === "trial_end") return `from ${formatDate(preview.starts_at)}, when your trial ends`;
  if (preview.starts === "next_charge") return `from ${formatDate(preview.starts_at)}`;
  if (preview.billing_starts_at) return `today · first charge on ${formatDate(preview.billing_starts_at)}`;
  return "today";
}

function BillingBanner({ banner }) {
  if (!banner) return null;
  return <div className={`billing-banner ${banner.tone || "info"}`} role={banner.tone === "red" ? "alert" : "status"}>{banner.message}</div>;
}

function UsageCards({ sub }) {
  if (!sub) return null;
  const capacity = sub.capacity || {};
  return <>
    <Card>
      <div className="integration-head"><div><h2>Workspace capacity</h2><p>Every plan includes one protected Admin and one Employee.</p></div><Badge tone="teal">2 accounts</Badge></div>
      <div className="usage-grid">
        <span><small>Admin</small><strong>{capacity.active_admins ?? 0} / {capacity.admin_capacity ?? 1}</strong></span>
        <span><small>Employee</small><strong>{capacity.active_employees ?? 0} / {capacity.employee_capacity ?? 1}</strong></span>
        <span><small>Pending invitations</small><strong>{capacity.pending_employee_invitations ?? 0}</strong></span>
        <span><small>Available employee slots</small><strong>{Math.max(0, capacity.available_employee_slots ?? 0)}</strong></span>
      </div>
    </Card>
    {!sub.compatibility_mode && <Card>
      <div className="integration-head"><div><h2>Current usage</h2><p>Monthly counters reset at the start of the next UTC calendar month.</p></div></div>
      <div className="usage-grid">
        <span><small>Records</small><strong>{Number(sub.usage?.records || 0).toLocaleString("en-IN")} / {Number(sub.limits?.records || 0).toLocaleString("en-IN")}</strong></span>
        <span><small>Storage</small><strong>{(Number(sub.usage?.storage_bytes || 0) / (1024 ** 3)).toFixed(2)} / {Math.round(Number(sub.limits?.storage_bytes || 0) / (1024 ** 3))} GB</strong></span>
        <span><small>Workflows</small><strong>{Number(sub.usage?.workflows || 0)} / {Number(sub.limits?.workflows || 0)}</strong></span>
        <span><small>Branches</small><strong>{Number(sub.usage?.branches || 0)} / {Number(sub.limits?.branches || 0)}</strong></span>
        <span><small>AI credits</small><strong>{Number(sub.usage?.ai_credits?.used || 0)} / {Number(sub.limits?.ai_credits || 0)}</strong></span>
        <span><small>Campaign contacts</small><strong>{Number(sub.usage?.campaign_contacts?.used || 0)} / {Number(sub.limits?.campaign_contacts || 0)}</strong></span>
      </div>
    </Card>}
  </>;
}

function BillingDetails({ details, setToast, onSaved }) {
  const [form, setForm] = useState({ gstin: "", legal_name: "", state: "" });
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    setForm({ gstin: details?.gstin || "", legal_name: details?.legal_name || "", state: details?.state || "" });
  }, [details?.gstin, details?.legal_name, details?.state]);
  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      await api.put("/billing/details", form);
      setToast({ type: "success", message: "Billing details saved." });
      onSaved();
    } catch (error) {
      setToast({ type: "error", message: apiMessage(error, "Could not save billing details") });
    } finally {
      setSaving(false);
    }
  };
  return <Card>
    <div className="integration-head"><div><h2>Billing details (optional)</h2><p>Used for your GST invoice. Leave empty if you do not have a GSTIN.</p></div></div>
    <form className="billing-details-form" onSubmit={save}>
      <label><span>GSTIN</span><input value={form.gstin} maxLength={15} placeholder="33ABCDE1234F1Z5" onChange={(e) => setForm({ ...form, gstin: e.target.value.toUpperCase() })} /></label>
      <label><span>Legal name</span><input value={form.legal_name} maxLength={190} onChange={(e) => setForm({ ...form, legal_name: e.target.value })} /></label>
      <label><span>State</span><select value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value })}>
        <option value="">Select state</option>
        {INDIAN_STATES.map((state) => <option key={state} value={state}>{state}</option>)}
      </select></label>
      <div><Button type="submit" disabled={saving}>{saving ? "Saving…" : "Save details"}</Button></div>
    </form>
  </Card>;
}

export default function PlanBilling({ isAdmin, setToast }) {
  const { refreshSubscription } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [sub, setSub] = useState(null);
  const [billing, setBilling] = useState(null);
  const [busy, setBusy] = useState("");
  const [confirm, setConfirm] = useState(null);
  const autoOpened = useRef(false);

  const load = useCallback(async () => {
    try {
      const [subResponse, statusResponse] = await Promise.all([
        api.get("/billing/subscription"),
        isAdmin ? api.get("/billing/status") : Promise.resolve({ data: null }),
      ]);
      setSub(subResponse.data);
      setBilling(statusResponse.data);
    } catch (error) {
      setToast({ type: "error", message: apiMessage(error, "Could not load billing information") });
    }
    refreshSubscription().catch(() => {});
  }, [isAdmin, refreshSubscription, setToast]);

  useEffect(() => { load(); }, [load]);

  const openConfirm = useCallback(async (code) => {
    setBusy(`preview:${code}`);
    try {
      const { data } = await api.get("/billing/preview", { params: { plan: code } });
      setConfirm(data);
    } catch (error) {
      setToast({ type: "error", message: apiMessage(error, "Could not prepare this plan change") });
    } finally {
      setBusy("");
    }
  }, [setToast]);

  // Sidebar "Upgrade to Pro" opens the billing page with that plan pre-selected.
  useEffect(() => {
    const wanted = searchParams.get("upgrade_plan");
    if (!wanted || !billing || autoOpened.current || !isAdmin || !billing.configured || billing.exempt) return;
    autoOpened.current = true;
    const target = billing.plans?.find((plan) => plan.plan === wanted);
    if (target && !["current", "scheduled"].includes(target.action)) openConfirm(wanted);
  }, [billing, isAdmin, openConfirm, searchParams]);

  const closeConfirm = () => {
    setConfirm(null);
    if (searchParams.get("upgrade_plan")) {
      const next = new URLSearchParams(searchParams);
      next.delete("upgrade_plan");
      setSearchParams(next, { replace: true });
    }
  };

  const subscribe = async () => {
    if (!confirm || busy) return;
    const code = confirm.plan;
    setBusy(`subscribe:${code}`);
    try {
      const { data } = await api.post("/billing/subscribe", { plan: code });
      if (data.mode === "updated") {
        setToast({ type: "success", message: data.effective === "now"
          ? `Your workspace is now on the ${planName(code)} plan.`
          : `${planName(code)} starts on ${formatDate(data.effective_at)}.` });
        closeConfirm();
        await load();
        return;
      }
      closeConfirm();
      let response;
      try {
        response = await openSubscriptionCheckout({
          keyId: data.key_id,
          subscriptionId: data.subscription_id,
          planName: data.plan_name,
          prefill: data.prefill,
          onFailed: (message) => setToast({ type: "error", message }),
        });
      } catch (checkoutError) {
        if (checkoutError?.dismissed) {
          setToast({ type: "error", message: "Payment not completed, plan not changed." });
          return;
        }
        throw checkoutError;
      }
      await api.post("/billing/verify", {
        razorpay_payment_id: response.razorpay_payment_id,
        razorpay_subscription_id: response.razorpay_subscription_id,
        razorpay_signature: response.razorpay_signature,
      });
      setToast({ type: "success", message: "Autopay is set up. Thank you!" });
      await load();
    } catch (error) {
      setToast({ type: "error", message: apiMessage(error, "Could not start autopay") });
    } finally {
      setBusy("");
    }
  };

  const turnOffAutopay = async () => {
    if (!window.confirm("Turn off autopay? Your plan stays active until the end of the paid period.")) return;
    setBusy("cancel");
    try {
      const { data } = await api.post("/billing/cancel", {});
      setToast({ type: "success", message: data.message });
      await load();
    } catch (error) {
      setToast({ type: "error", message: apiMessage(error, "Could not turn off autopay") });
    } finally {
      setBusy("");
    }
  };

  if (!sub) return <Card><p>Loading plan…</p></Card>;

  if (!isAdmin) {
    return <div className="settings-stack">
      <BillingBanner banner={sub.banner} />
      <Card><h2>{planName(sub.plan_code)} plan</h2><p>Only a workspace admin can manage the subscription and payments.</p></Card>
      <UsageCards sub={sub} />
    </div>;
  }

  if (!billing) return <Card><p>Loading billing…</p></Card>;

  const subscription = billing.subscription;
  const failure = billing.payment_failure;
  const scheduled = billing.scheduled_change;
  const exempt = billing.exempt;

  return (
    <div className="settings-stack">
      {!billing.configured && <div className="billing-banner amber" role="status">Billing temporarily unavailable. Your plan and data are not affected; please try again later.</div>}
      <BillingBanner banner={billing.banner} />

      <Card className="billing-status-card">
        <div className="integration-head">
          <div>
            <span className="eyebrow">Current plan</span>
            <h2>{billing.plan_name}{billing.is_legacy_workspace && !exempt ? " (legacy)" : ""}</h2>
          </div>
          <Badge tone={["active", "authenticated", "exempt"].includes(billing.status) ? "teal" : ["past_due", "halted", "expired"].includes(billing.status) ? "red" : "purple"}>
            {STATUS_LABELS[billing.status] || billing.status}
          </Badge>
        </div>
        <div className="usage-grid">
          {billing.trial && <span><small>Trial ends</small><strong>{formatDate(billing.trial.ends_at)}</strong></span>}
          {subscription && <span><small>{subscription.cancel_at_cycle_end ? "Access until" : "Next charge"}</small><strong>{formatDate(subscription.cancel_at_cycle_end ? subscription.current_end : subscription.next_charge_at)}</strong></span>}
          {subscription && <span><small>Amount</small><strong>{subscription.amount_display ? `${subscription.amount_display}/month` : "—"}</strong></span>}
          {subscription && <span><small>Payment method</small><strong>{METHOD_LABELS[subscription.payment_method] || "—"}</strong></span>}
          {!subscription && !exempt && !billing.trial && <span><small>Autopay</small><strong>Not set up</strong></span>}
        </div>
        {scheduled && <p className="billing-note">Scheduled change: <strong>{scheduled.plan_name}</strong> ({scheduled.amount_display}/month incl. GST) {scheduled.effective === "now"
          ? `is unlocked now; billing starts ${formatDate(scheduled.billing_starts_at)}.`
          : `starts on ${formatDate(scheduled.billing_starts_at)}.`}</p>}
        {subscription?.cancel_at_cycle_end && <p className="billing-note">Autopay is off. Choose a plan below to turn it back on.</p>}
        {failure && <div className="billing-banner red" role="alert">
          Autopay payment failed{failure.error ? `: ${failure.error}` : ""}. Update your payment method by subscribing again below.
          {failure.grace_ends_at ? ` Full access continues until ${formatDate(failure.grace_ends_at)}.` : ""}
        </div>}
        {subscription && !subscription.cancel_at_cycle_end && billing.configured && <div className="billing-actions">
          <Button variant="secondary" onClick={turnOffAutopay} disabled={!!busy}>{busy === "cancel" ? "Turning off…" : "Turn off autopay"}</Button>
        </div>}
      </Card>

      <UsageCards sub={sub} />

      <section className="billing-catalog-head">
        <div><span>CRM SUBSCRIPTION PLANS</span><h2>Choose your plan</h2><p>Monthly autopay by UPI, card or netbanking e-mandate. Prices exclude 18% GST; one Admin + one Employee included.</p></div>
      </section>

      <div className="billing-plans autopay-plans">
        {billing.plans.map((plan) => {
          const current = plan.action === "current";
          const disabled = exempt || !billing.configured || ["current", "scheduled"].includes(plan.action) || !!busy;
          return (
            <Card key={plan.plan} className={`billing-plan ${current ? "recommended" : ""} ${searchParams.get("upgrade_plan") === plan.plan ? "upgrade-target" : ""}`}>
              <div className="integration-head"><div><h2 className="billing-plan-name">{plan.name}</h2></div>{current ? <Badge tone="teal">Current</Badge> : plan.plan === "growth" ? <Badge>Popular</Badge> : null}</div>
              <p className="billing-price">{plan.base_display} <small>+ GST /month</small></p>
              <p className="billing-total">{plan.total_display}/month incl. GST</p>
              <ul>{(FEATURE_LABELS[plan.plan] || []).map((item) => <li key={item}>{item}</li>)}</ul>
              <div className="billing-limit-list">{Object.entries(plan.limits || {}).filter(([key]) => LIMIT_LABELS[key]).map(([key, value]) => <small key={key}><span>{LIMIT_LABELS[key]}</span><strong>{formatLimit(key, value)}</strong></small>)}</div>
              {plan.high_value_mandate && <p className="billing-note">Your bank may ask you to approve each monthly debit. Netbanking/debit-card e-mandate is recommended.</p>}
              {!exempt && <Button variant={current ? "secondary" : undefined} disabled={disabled} onClick={() => openConfirm(plan.plan)}>
                {busy === `preview:${plan.plan}` ? "Loading…" : <span>{actionLabel(plan)}</span>}
              </Button>}
            </Card>
          );
        })}
      </div>

      <Card>
        <div className="integration-head"><div><h2>Autopay payments</h2><p>Charges collected by Razorpay autopay, with their invoices.</p></div></div>
        {billing.payments.length ? <div className="table-wrap"><table className="billing-payments">
          <thead><tr><th>Date</th><th>Plan</th><th>Period</th><th>Paid</th><th>Invoice</th></tr></thead>
          <tbody>{billing.payments.map((payment) => <tr key={payment.id}>
            <td>{formatDate(payment.paid_at)}</td>
            <td>{payment.plan_name}</td>
            <td>{payment.period_start ? `${formatDate(payment.period_start)} – ${formatDate(payment.period_end)}` : "—"}</td>
            <td>{payment.amount_display}</td>
            <td>{payment.invoice_url ? <a href={payment.invoice_url} target="_blank" rel="noopener noreferrer">View invoice</a> : "Pending"}</td>
          </tr>)}</tbody>
        </table></div> : <p className="billing-note">No autopay payments yet.</p>}
      </Card>

      <BillingDetails details={billing.billing_details} setToast={setToast} onSaved={load} />

      <Modal open={!!confirm} title="Confirm plan" onClose={closeConfirm}>
        {confirm && <div className="billing-confirm">
          <p><strong>New plan: {confirm.plan_name}</strong> · {confirm.price.base_display} + GST = {confirm.price.total_display}/month{confirm.was_display ? ` (was ${confirm.was_display})` : ""}</p>
          <p>Starts: {startsText(confirm)}</p>
          {confirm.mode === "checkout" && <p className="billing-note">You will approve a monthly autopay mandate in Razorpay. It is charged automatically every month until you turn it off.</p>}
          {confirm.price.high_value_mandate && <p className="billing-note">Your bank may ask you to approve each monthly debit. Netbanking/debit-card e-mandate is recommended.</p>}
          <div className="billing-actions">
            <Button variant="secondary" onClick={closeConfirm} disabled={!!busy}>Cancel</Button>
            <Button onClick={subscribe} disabled={!!busy}>{busy.startsWith("subscribe") ? "Please wait…" : confirm.mode === "update" ? "Confirm change" : "Continue to payment"}</Button>
          </div>
        </div>}
      </Modal>
    </div>
  );
}
