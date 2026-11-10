import { useState } from 'react'
import { motion } from 'framer-motion'
import { Check, Star, ArrowRight, Bot, PhoneCall, Users } from 'lucide-react'
import PageShell from './PageShell'

// Prices come from each product's billing code (Oct 2026), in INR per month, excluding GST.
const fmt = n => '₹' + n.toLocaleString('en-IN')

const PRODUCTS = [
  {
    id: 'automation',
    label: 'Automation',
    icon: Bot,
    tagline: 'Website chatbot + WhatsApp, Instagram and Messenger automation',
    unit: '/month',
    trial: '14-day free trial · No credit card required',
    link: '/automation',
    plans: [
      { name: 'Starter', price: 499, desc: 'For solo founders and small shops.', features: ['3M AI tokens / month', 'Website chat included', '1 social channel (WhatsApp, Instagram or Messenger)', '20 knowledge documents', 'Email support'] },
      { name: 'Pro', price: 1499, popular: true, desc: 'For growing teams selling on social.', features: ['12M AI tokens / month', 'Website chat included', '2 social channels', '100 knowledge documents', 'Email support'] },
      { name: 'Premium', price: 2999, desc: 'For brands that run every channel.', features: ['40M AI tokens / month', 'Website chat included', 'All 3 social channels', 'Unlimited knowledge documents', 'Priority support'] },
    ],
    addonsTitle: 'Add-ons and top-ups',
    addons: [
      ['Extra social channel', '₹199 / month each'],
      ['2M token pack', '₹399 one-time'],
      ['10M token pack', '₹1,799 one-time'],
      ['40M token pack', '₹5,999 one-time'],
    ],
    note: 'Plan tokens reset every month. Token packs never expire and are used after your monthly tokens run out.',
  },
  {
    id: 'voice',
    label: 'Voice AI',
    icon: PhoneCall,
    tagline: 'AI voice agents that answer and make calls in Indian languages',
    unit: '/month',
    trial: '14-day free trial with 30 AI call minutes',
    link: '/voiceai',
    plans: [
      { name: 'Starter', price: 1499, desc: 'For businesses starting with AI calling.', features: ['200 AI call minutes / month (₹7.5 per minute)', 'Extra minutes at ₹9 per minute', '1 team user', '2 campaigns', 'Calls one at a time (bulk calling starts on Pro)', 'English and Tamil conversations'] },
      { name: 'Pro', price: 4999, popular: true, desc: 'For teams that call every day and want results, not busywork.', features: ['700 AI call minutes / month (₹7.1 per minute)', 'Extra minutes at ₹8 per minute', '2 team users', '10 campaigns', 'Bulk calling included', 'English and Tamil conversations'] },
      { name: 'Growth', price: 7999, desc: 'For growing teams running many campaigns at once.', features: ['1,150 AI call minutes / month (₹7.0 per minute)', 'Extra minutes at ₹8 per minute', '3 team users', 'Unlimited campaigns', 'Bulk calling included', 'English and Tamil conversations'] },
      { name: 'Premium', price: 12999, desc: 'For call-heavy sales, admissions and support teams.', features: ['1,900 AI call minutes / month (₹6.8 per minute)', 'Extra minutes at ₹7.50 per minute', '3 team users', 'Unlimited campaigns', 'Bulk calling included', 'English and Tamil conversations'] },
    ],
    addonsTitle: 'Add-ons and top-ups',
    addons: [
      ['Dedicated calling number', '₹299 / month each'],
      ['100 minutes pack', '₹900 one-time'],
      ['500 minutes pack', '₹4,000 one-time'],
      ['1,000 minutes pack', '₹7,500 one-time'],
    ],
    note: 'Minutes are metered per month. Minute packs have one price list for every plan, and a dedicated calling number is an add-on on any plan.',
  },
  {
    id: 'crm',
    label: 'AI CRM',
    icon: Users,
    tagline: 'AI-powered CRM for leads, follow-ups and campaigns',
    unit: '/user/month',
    trial: '7-day free trial with all Premium features',
    link: '/crm',
    plans: [
      { name: 'Basic', price: 799, desc: 'For one person getting every lead into one tidy place.', features: ['1 CRM user license', 'Visual lead pipeline and customer records', 'Tasks, reminders and calendar', '1 lead source', 'Reports and dashboards', 'Email support'] },
      { name: 'Pro', price: 2499, popular: true, desc: 'For small teams that follow up consistently and automate the routine.', features: ['Everything in Basic', 'WhatsApp and email campaigns', 'AI lead classification and scoring', 'AI follow-ups', 'Voice AI and webhook integrations', '10 workflow automations', '3 lead sources', 'Email + chat support'] },
      { name: 'Premium', price: 4999, desc: 'For growing teams that want AI and control across the business.', features: ['Everything in Pro', 'AI Chat: ask your CRM in plain language', 'Custom roles and permissions', '50 workflow automations', '10 lead sources', 'Priority support and onboarding call'] },
      // Enterprise is contact-led (no online checkout), as in the CRM app's Plan & Billing screen.
      { name: 'Enterprise', custom: true, badge: 'Custom', priceLabel: 'Contact us', priceNote: 'tailored pricing', cta: 'Contact enterprise sales', ctaLink: '/crm/contact', desc: 'For larger teams that need custom capacity, rollout support, security planning and integrations.', features: ['Everything in Premium, plus:', 'Custom integrations', 'Advanced security', 'Data migration', 'Enterprise limits', 'Dedicated setup', 'Priority support'] },
    ],
    addonsTitle: 'Adding teammates',
    addons: [
      ['Each extra user licence', 'Same price as your plan'],
    ],
    note: 'CRM is priced per active user licence. Add as many users as you need at your plan’s per-user price.',
  },
]

export default function Pricing() {
  const [active, setActive] = useState('automation')
  const product = PRODUCTS.find(p => p.id === active)

  return (
    <PageShell
      eyebrow="💎 Pricing"
      title={<>Simple pricing for <span className="grad-text">every product</span></>}
      subtitle="Pick the product you need and pay only for that. Every product has its own plans, and you can start with a free trial."
    >
      <div className="pr-tabs" role="tablist">
        {PRODUCTS.map(p => {
          const Icon = p.icon
          return (
            <button key={p.id} role="tab" aria-selected={active === p.id} className={active === p.id ? 'on' : ''} onClick={() => setActive(p.id)}>
              <Icon size={18} /> {p.label}
            </button>
          )
        })}
      </div>

      <motion.div key={product.id} initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35 }}>
        <p className="pr-tagline">{product.tagline}</p>
        <p className="pr-trial">{product.trial}</p>

        <div className={`pricing-grid ${product.plans.length === 4 ? 'four' : ''}`}>
          {product.plans.map(p => (
            <div key={p.name} className={`plan ${p.popular ? 'popular' : ''} ${p.custom ? 'custom' : ''}`}>
              {p.popular && <span className="badge"><Star size={12} fill="#fff" /> Most popular</span>}
              {p.badge && <span className="tag">{p.badge}</span>}
              <h3>{p.name}</h3>
              <div className="pdesc">{p.desc}</div>
              <div className="price">{p.custom ? p.priceLabel : fmt(p.price)}<small>{p.custom ? p.priceNote : product.unit}</small></div>
              <ul>{p.features.map(f => f.endsWith(':') ? <li key={f} className="lead-in">{f}</li> : <li key={f}><Check size={17} /> {f}</li>)}</ul>
              <a href={p.ctaLink || product.link} className={`btn ${p.popular ? 'btn-primary' : 'btn-ghost'}`}>
                {p.cta || 'Start free trial'} <ArrowRight size={17} />
              </a>
            </div>
          ))}
        </div>

        <div className="pr-addons">
          <h3>{product.addonsTitle}</h3>
          <div className="pr-addon-list">
            {product.addons.map(([name, price]) => (
              <div key={name}><span>{name}</span><b>{price}</b></div>
            ))}
          </div>
          <p>{product.note}</p>
        </div>
      </motion.div>

      <p className="pr-foot">All prices are in Indian rupees per month and exclude GST. Cancel anytime. Need a custom setup for a larger team? <a href="/contact">Talk to us</a>.</p>
    </PageShell>
  )
}
