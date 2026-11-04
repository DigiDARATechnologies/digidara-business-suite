import { useState } from "react";
import { IconArrowRight, IconCheck, IconChevronLeft } from "@tabler/icons-react";
import { Link } from "react-router-dom";
import "../styles/pricing.css";

const SALES_EMAIL = "support@digidaraaiagents.com";
const BASIC_PAYMENT_URL = "https://rzp.io/rzp/qsfHsgT9";
const PRO_PAYMENT_URL = "https://rzp.io/rzp/zNFn4M9g";
const PREMIUM_PAYMENT_URL = "https://rzp.io/rzp/mfzroKIu";

const plans = [
  {
    key: "basic",
    name: "Basic",
    price: "₹799",
    description: "Essential CRM organization for individuals and small teams.",
    featureIntro: "Core features",
    features: ["Lead Management", "Customer Management", "Task Management", "Pipeline View", "Standard Reports", "Global Search", "Data Export", "Email Support"],
    paymentUrl: BASIC_PAYMENT_URL,
  },
  {
    key: "pro",
    name: "Pro",
    price: "₹2,499",
    description: "AI scoring, follow-ups and workflow automation for growing teams.",
    featureIntro: "Everything in Basic +",
    features: ["Lead Assignment", "WhatsApp Messaging", "AI Scoring", "AI Follow-ups", "Workflow Rules", "Source Sync", "Bulk WhatsApp", "Chat Support"],
    popular: true,
    paymentUrl: PRO_PAYMENT_URL,
  },
  {
    key: "premium",
    name: "Premium",
    price: "₹4,999",
    description: "Advanced control, reporting and assistance for larger operations.",
    featureIntro: "Everything in Pro +",
    features: ["AI Assistant", "Custom Roles", "Access Control", "Advanced Reports", "Team Analytics", "Activity Logs", "Higher Limits", "Setup Session", "Data Assistance"],
    paymentUrl: PREMIUM_PAYMENT_URL,
  },
];

const groups = [
  ["CRM", [
    ["Lead Management", 0], ["Customer Management", 0], ["Task Management", 0],
    ["Pipeline View", 0], ["Global Search", 0], ["Data Export", 0],
  ]],
  ["Teamwork", [
    ["Lead Assignment", 0], ["Duplicate Detection", 0], ["Saved Views", 0],
    ["Bulk Updates", 0], ["Task Calendar", 0],
  ]],
  ["Communication", [
    ["WhatsApp Messaging", 1], ["Message History", 0], ["Customer Notes", 0],
    ["File Attachments", 0], ["Review Requests", 0],
  ]],
  ["Automation", [
    ["Workflow Rules", 1], ["Lead Capture", 0], ["Source Sync", 1], ["Bulk WhatsApp", 1],
  ]],
  ["AI", [
    ["AI Scoring", 1], ["AI Follow-ups", 1], ["AI Summaries", 1], ["AI Assistant", 2],
  ]],
  ["Control", [
    ["Custom Roles", 2], ["Access Control", 2], ["Advanced Reports", 2],
    ["Team Analytics", 2], ["Activity Logs", 2],
  ]],
  ["Service", [
    ["Email Support", 0], ["Chat Support", 1], ["Priority Support", 2],
    ["Setup Session", 2], ["Data Assistance", 2],
  ]],
];

function Brand() {
  return (
    <span className="pricing-brand">
      <img src="/assets/digidara-company-logo.png" alt="" />
      <span><strong>DigiDARA</strong><small>AI Powered CRM</small></span>
    </span>
  );
}

export default function Pricing() {
  const [enterpriseForm, setEnterpriseForm] = useState({ name: "", company: "", email: "", phone: "", teamSize: "", message: "" });

  const updateEnterpriseForm = (field) => (event) => {
    setEnterpriseForm((current) => ({ ...current, [field]: event.target.value }));
  };

  const contactEnterpriseSales = (event) => {
    event.preventDefault();
    const subject = `DigiDARA CRM enterprise enquiry — ${enterpriseForm.company}`;
    const body = [
      `Name: ${enterpriseForm.name}`,
      `Company: ${enterpriseForm.company}`,
      `Work email: ${enterpriseForm.email}`,
      `Phone: ${enterpriseForm.phone || "Not provided"}`,
      `Team size: ${enterpriseForm.teamSize}`,
      "",
      "Requirements:",
      enterpriseForm.message || "Please contact me to discuss an Enterprise CRM plan.",
    ].join("\n");
    window.location.href = `mailto:${SALES_EMAIL}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
  };

  return (
    <div className="pricing-page">
      <a className="pricing-skip" href="#pricing-main">Skip to pricing</a>
      <header className="pricing-header">
        <div className="pricing-container pricing-nav">
          <Link to="/" aria-label="DigiDARA CRM home"><Brand /></Link>
          <div>
            <Link className="pricing-home-link" to="/"><IconChevronLeft size={17} /> Back home</Link>
            <Link className="pricing-login" to="/login">Log in</Link>
            <Link className="pricing-signup" to="/signup">Start free <IconArrowRight size={16} /></Link>
          </div>
        </div>
      </header>

      <main id="pricing-main">
        <section className="pricing-hero">
          <div className="pricing-container">
            <span>PLANS &amp; PRICING</span>
            <h1>Choose the CRM plan<br />that fits your workflow.</h1>
            <p>Start with the essentials and add collaboration, automation and advanced control as your team grows.</p>
            <div className="pricing-billing-note"><IconCheck size={17} /> Prices are per active user license each month and exclude 18% GST.</div>
          </div>
        </section>

        <section className="pricing-plans" aria-labelledby="plan-visuals-title">
          <div className="pricing-container">
            <div className="pricing-section-heading">
              <div><span>SEE THE DIFFERENCE</span><h2 id="plan-visuals-title">Three plans. One clear path.</h2></div>
              <p>Choose Basic, Pro or Premium. Enterprise options are available separately below.</p>
            </div>
            <div className="pricing-card-grid">
              {plans.map((plan) => (
                <article className={`pricing-plan-card ${plan.key} ${plan.popular ? "is-popular" : ""}`} key={plan.key}>
                  {plan.popular && <span className="pricing-popular">Most Popular</span>}
                  <div className="pricing-card-head">
                    <h3>{plan.name}</h3>
                    <div className="pricing-card-price"><strong>{plan.price}</strong><span>/user/month</span></div>
                    <small>Billed monthly per active user license</small>
                    <p>{plan.description}</p>
                  </div>
                  <div className="pricing-card-features">
                    <strong>{plan.featureIntro}</strong>
                    <ul>{plan.features.map((feature) => <li key={feature}><IconCheck size={16} /><span>{feature}</span></li>)}</ul>
                  </div>
                  {plan.paymentUrl
                    ? <a className="pricing-card-action" href={plan.paymentUrl} target="_blank" rel="noopener noreferrer">Choose {plan.name} <IconArrowRight size={16} /></a>
                    : <Link className="pricing-card-action" to="/signup">Choose {plan.name} <IconArrowRight size={16} /></Link>}
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="pricing-comparison" aria-labelledby="comparison-title">
          <div className="pricing-container">
            <div className="pricing-section-heading">
              <div><span>FEATURE COMPARISON</span><h2 id="comparison-title">Compare every plan.</h2></div>
              <p>A checkmark shows that the feature is included in that plan.</p>
            </div>
            <div className="pricing-table-wrap" tabIndex="0" aria-label="Scrollable plan comparison">
              <table>
                <thead><tr><th>Feature</th>{plans.map((plan) => <th key={plan.key}><span>{plan.name}</span><strong>{plan.price}</strong></th>)}</tr></thead>
                <tbody>
                  {groups.flatMap(([group, rows]) => [
                    <tr className="pricing-group-row" key={`${group}-heading`}><th colSpan={plans.length + 1}>{group}</th></tr>,
                    ...rows.map(([feature, minimum]) => (
                      <tr key={feature}>
                        <th>{feature}</th>
                        {plans.map((plan, index) => <td key={plan.key}>{index >= minimum ? <IconCheck size={18} aria-label="Included" /> : <span aria-label="Not included">—</span>}</td>)}
                      </tr>
                    )),
                  ])}
                </tbody>
              </table>
            </div>
          </div>
        </section>

        <section className="pricing-enterprise" id="enterprise-contact" aria-labelledby="enterprise-contact-title">
          <div className="pricing-container pricing-enterprise-layout">
            <div className="pricing-enterprise-copy">
              <span>ENTERPRISE CRM</span>
              <h2 id="enterprise-contact-title">Let’s build the right plan for your organization.</h2>
              <p>Tell us about your team, integrations and rollout needs. Our enterprise team will contact you with a tailored plan and pricing.</p>
              <ul>
                <li><IconCheck size={17} /> Custom onboarding and migration</li>
                <li><IconCheck size={17} /> Integration and security planning</li>
                <li><IconCheck size={17} /> Enterprise limits and priority support</li>
              </ul>
            </div>
            <form className="pricing-enterprise-form" onSubmit={contactEnterpriseSales}>
              <div className="pricing-form-grid">
                <label><span>Your name</span><input value={enterpriseForm.name} onChange={updateEnterpriseForm("name")} autoComplete="name" required /></label>
                <label><span>Company name</span><input value={enterpriseForm.company} onChange={updateEnterpriseForm("company")} autoComplete="organization" required /></label>
                <label><span>Work email</span><input type="email" value={enterpriseForm.email} onChange={updateEnterpriseForm("email")} autoComplete="email" required /></label>
                <label><span>Phone number</span><input type="tel" value={enterpriseForm.phone} onChange={updateEnterpriseForm("phone")} autoComplete="tel" /></label>
                <label className="pricing-form-wide"><span>Team size</span><select value={enterpriseForm.teamSize} onChange={updateEnterpriseForm("teamSize")} required><option value="">Select team size</option><option>10–25 users</option><option>26–50 users</option><option>51–100 users</option><option>101–250 users</option><option>251+ users</option></select></label>
                <label className="pricing-form-wide"><span>What does your organization need?</span><textarea rows="5" value={enterpriseForm.message} onChange={updateEnterpriseForm("message")} placeholder="Share your integration, migration, security or rollout requirements." /></label>
              </div>
              <button type="submit">Request Enterprise Contact <IconArrowRight size={17} /></button>
              <small>Submitting opens your email application with the enquiry prepared for {SALES_EMAIL}.</small>
            </form>
          </div>
        </section>

        <section className="pricing-final">
          <div className="pricing-container">
            <div><span>7-DAY PREMIUM TRIAL</span><h2>Experience the complete CRM.</h2><p>Try the full workspace before choosing the plan that fits your team.</p></div>
            <Link to="/signup">Start free <IconArrowRight size={18} /></Link>
          </div>
        </section>
      </main>

      <footer className="pricing-footer">
        <div className="pricing-container"><Brand /><small>© {new Date().getFullYear()} DigiDARA Technologies. All rights reserved.</small><nav><Link to="/privacy">Privacy</Link><Link to="/terms">Terms</Link><Link to="/support">Support</Link></nav></div>
      </footer>
    </div>
  );
}
