import { IconArrowRight, IconCheck, IconChevronLeft } from "@tabler/icons-react";
import { Link } from "react-router-dom";
import "../styles/pricing.css";

const plans = [
  {
    key: "starter",
    name: "Starter",
    price: "₹999",
    description: "Essential CRM organization for individuals and small teams.",
    featureIntro: "Core features",
    features: ["Lead Management", "Customer Management", "Task Management", "Pipeline View", "Standard Reports", "Global Search", "Data Export", "Contact Support"],
  },
  {
    key: "growth",
    name: "Growth",
    price: "₹2,999",
    description: "AI scoring, follow-ups and workflow automation for growing teams.",
    featureIntro: "Everything in Starter +",
    features: ["WhatsApp Inbox", "Bulk WhatsApp", "WhatsApp Campaigns", "AI Scoring", "AI Message Generation", "AI Summaries", "Advanced Workflows", "Advanced Reports"],
    popular: true,
  },
  {
    key: "pro",
    name: "Pro",
    price: "₹6,999",
    description: "Advanced control, reporting and assistance for larger operations.",
    featureIntro: "Everything in Growth +",
    features: ["Customer 360", "AI Rescoring", "AI Assistant", "AI Follow-ups", "Campaign Export", "Custom Roles", "Branch Management", "Connected Product Sync"],
  },
  {
    key: "business",
    name: "Business",
    price: "₹14,999",
    description: "Confirmed CRM actions and expanded business capacity.",
    featureIntro: "Everything in Pro +",
    features: ["Confirmed CRM Actions", "10,000 AI Credits", "50,000 Campaign Contacts", "150 GB Storage", "200 Workflows", "Expanded Fair-use Limits"],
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
    ["Role-Based Access", 0], ["Activity Logs", 0], ["Custom Roles", 2],
    ["Granular Permissions", 2], ["Advanced Reports", 1], ["Team Analytics", 1],
  ]],
  ["Service", [
    ["Contact Support", 0],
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
            <div className="pricing-billing-note"><IconCheck size={17} /> Every plan includes one Admin and one Employee. Prices exclude GST.</div>
          </div>
        </section>

        <section className="pricing-plans" aria-labelledby="plan-visuals-title">
          <div className="pricing-container">
            <div className="pricing-section-heading">
              <div><span>SEE THE DIFFERENCE</span><h2 id="plan-visuals-title">Four plans. One clear path.</h2></div>
              <p>Choose Starter, Growth, Pro or Business.</p>
            </div>
            <div className="pricing-card-grid">
              {plans.map((plan) => (
                <article className={`pricing-plan-card ${plan.key} ${plan.popular ? "is-popular" : ""}`} key={plan.key}>
                  {plan.popular && <span className="pricing-popular">Most Popular</span>}
                  <div className="pricing-card-head">
                    <h3>{plan.name}</h3>
                    <div className="pricing-card-price"><strong>{plan.price}</strong><span>/month</span></div>
                    <small>Includes one Admin and one Employee</small>
                    <p>{plan.description}</p>
                  </div>
                  <div className="pricing-card-features">
                    <strong>{plan.featureIntro}</strong>
                    <ul>{plan.features.map((feature) => <li key={feature}><IconCheck size={16} /><span>{feature}</span></li>)}</ul>
                  </div>
                  <Link className="pricing-subscribe-button" to="/signup">Start 7-day Growth trial</Link>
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

        <section className="pricing-final">
          <div className="pricing-container">
            <div><span>7-DAY GROWTH TRIAL</span><h2>Experience the growing CRM workspace.</h2><p>Try Growth before an authorized plan assignment.</p></div>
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
