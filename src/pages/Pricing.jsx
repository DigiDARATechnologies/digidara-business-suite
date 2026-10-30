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
    trial: '14-day free trial with trial call minutes',
    link: '/voiceai',
    plans: [
      { name: 'Starter', price: 1499, desc: 'For businesses starting with AI calling.', features: ['200 call minutes / month', '2 team seats', '1 calling campaign', 'Extra minutes at ₹9 / min', 'Email support'] },
      { name: 'Pro', price: 4999, popular: true, desc: 'For teams that call at volume.', features: ['700 call minutes / month', '5 team seats', 'Unlimited campaigns', 'Bulk calling', 'Extra minutes at ₹8 / min'] },
      { name: 'Premium', price: 12999, desc: 'For call-heavy sales and support teams.', features: ['1,900 call minutes / month', '20 team seats', 'Unlimited campaigns', 'Bulk calling', 'Extra minutes at ₹7.50 / min'] },
    ],
    addonsTitle: 'Add-ons and top-ups',
    addons: [
      ['Dedicated calling number', '₹299 / month each'],
      ['100 minutes pack', '₹900 one-time'],
      ['500 minutes pack', '₹4,000 one-time'],
      ['1,000 minutes pack', '₹7,500 one-time'],
    ],
    note: 'Minutes are metered per month. Minute packs have one price list for every plan.',
  },
  {
    id: 'crm',
    label: 'AI CRM',
    icon: Users,
    tagline: 'AI-powered CRM for leads, follow-ups and campaigns',
    unit: '/user/month',
    trial: '7-day free trial with all Platinum features',
    link: '/crm',
    plans: [
      { name: 'Basic', price: 799, desc: 'For one person tracking leads.', features: ['1 lead source', 'Leads, pipeline and tasks', 'Email support'] },
      { name: 'Pro', price: 1599, popular: true, desc: 'For sales teams that follow up with AI.', features: ['3 lead sources', '10 workflow automations', 'WhatsApp and email campaigns', 'AI lead scoring and AI follow-ups', 'Voice AI and webhook integrations', 'Email + chat support'] },
      { name: 'Platinum', price: 2799, desc: 'For teams that want the full AI CRM.', features: ['10 lead sources', '50 workflow automations', 'Everything in Pro', 'AI Chat assistant', 'Custom roles', 'Priority support + onboarding call'] },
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

        <div className="pricing-grid">
          {product.plans.map(p => (
            <div key={p.name} className={`plan ${p.popular ? 'popular' : ''}`}>
              {p.popular && <span className="badge"><Star size={12} fill="#fff" /> Most popular</span>}
              <h3>{p.name}</h3>
              <div className="pdesc">{p.desc}</div>
              <div className="price">{fmt(p.price)}<small>{product.unit}</small></div>
              <ul>{p.features.map(f => <li key={f}><Check size={17} /> {f}</li>)}</ul>
              <a href={product.link} className={`btn ${p.popular ? 'btn-primary' : 'btn-ghost'}`}>
                Start free trial <ArrowRight size={17} />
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
