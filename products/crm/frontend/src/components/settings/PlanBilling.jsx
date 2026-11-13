import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "../../api/client";
import Badge from "../UI/Badge.jsx";
import Button from "../UI/Button.jsx";
import Card from "../UI/Card.jsx";
import { useAuth } from "../../context/AuthContext.jsx";
import { planName } from "../../planAccess.js";

const rupees = (paise) => `₹${Math.round((paise || 0) / 100).toLocaleString("en-IN")}`;
const billingDate = (value) => value
  ? new Date(value).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })
  : "No expiry date";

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

function formatLimit(key, value) {
  if (key === "storage_bytes") return `${Math.round(value / (1024 ** 3))} GB`;
  return Number(value).toLocaleString("en-IN");
}

export default function PlanBilling({ isAdmin, setToast }) {
  const { refreshSubscription } = useAuth();
  const navigate = useNavigate();
  const [plans, setPlans] = useState([]);
  const [sub, setSub] = useState(null);

  useEffect(() => {
    Promise.all([api.get("/billing/plans"), api.get("/billing/subscription")])
      .then(([planResponse, subResponse]) => {
        setPlans(planResponse.data.plans || []);
        setSub(subResponse.data);
        refreshSubscription().catch(() => {});
      })
      .catch((error) => setToast({ type: "error", message: error?.response?.data?.message || "Could not load subscription information" }));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (!sub) return <Card><p>Loading plan…</p></Card>;
  const capacity = sub.capacity || {};
  return (
    <div className="settings-stack">
      <div className="access-denied" role="status">
        <strong>{sub.compatibility_mode ? "Legacy subscription access preserved" : `${planName(sub.plan_code)} · ${sub.status}`}</strong>
        <span>{sub.compatibility_mode
          ? "Your existing access and data remain unchanged until an authorized administrator assigns a new catalogue plan."
          : `Subscription access ${sub.period_end ? `is scheduled through ${billingDate(sub.period_end)}` : "has no configured expiry"}.`}</span>
      </div>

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

      <section className="billing-catalog-head">
        <div><span>CRM SUBSCRIPTION PLANS</span><h2>Plan comparison</h2><p>Commercial prices exclude GST. Subscription changes are assigned through the authorized administrative process; this page does not collect payment.</p></div>
        {isAdmin && <Button variant="secondary" onClick={() => navigate("/contact-support?topic=CRM plan change")}>Request plan change</Button>}
      </section>

      <div className="billing-plans">
        {plans.map((plan) => {
          const current = !sub.compatibility_mode && plan.code === sub.plan_code;
          return (
            <Card key={plan.code} className={`billing-plan ${plan.code === "growth" ? "recommended" : ""}`}>
              <div className="integration-head"><div><h2 className="billing-plan-name">{plan.name}</h2></div>{current ? <Badge tone="teal">Current</Badge> : plan.code === "growth" ? <Badge>Popular</Badge> : null}</div>
              <p className="billing-price">{rupees(plan.monthly_price_paise)}<small>/month</small></p>
              <p><strong>{rupees(plan.annual_price_paise)} annually</strong><br />One Admin + one Employee included.</p>
              <ul>{FEATURE_LABELS[plan.code].map((item) => <li key={item}>{item}</li>)}</ul>
              <div className="billing-limit-list">{Object.entries(plan.limits || {}).filter(([key]) => LIMIT_LABELS[key]).map(([key, value]) => <small key={key}><span>{LIMIT_LABELS[key]}</span><strong>{formatLimit(key, value)}</strong></small>)}</div>
            </Card>
          );
        })}
      </div>
      <small className="credential-note billing-footnote">No employee add-ons, checkout, automatic renewal or payment collection are available in the CRM. Existing provider records remain retained for historical reconciliation.</small>
    </div>
  );
}
