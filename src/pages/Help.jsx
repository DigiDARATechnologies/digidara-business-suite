import { useState, useMemo } from 'react'
import { Search, ChevronDown, Rocket, MessagesSquare, Bot, CreditCard, Mail } from 'lucide-react'
import PageShell from './PageShell'
import { BRAND } from '../data'

const TOPICS = [
  {
    icon: Rocket, title: 'Getting started',
    items: [
      ['How do I get started?', 'Start your free trial, connect the channels you use (website, WhatsApp, Instagram, Messenger or phone), add your business information and switch your AI on. Most teams are live within minutes.'],
      ['Do I need technical skills?', 'No. The chatbot and automation builders are no-code, with ready-made templates you can customise.'],
      ['Can I try before I pay?', 'Yes — every plan starts with a free trial and no credit card is required.'],
    ],
  },
  {
    icon: MessagesSquare, title: 'Channels & integrations',
    items: [
      ['Which channels are supported?', 'Website chat, WhatsApp, Instagram, Facebook Messenger and AI voice calling, all managed together with the AI CRM.'],
      ['How do I connect WhatsApp?', 'WhatsApp automation uses the official WhatsApp Business API. Follow the guided setup in your dashboard to link your business number and approve your message templates.'],
      ['Why is my Instagram or Messenger automation not replying?', 'Check that your account is connected with the required permissions and that the automation is switched on. If it still does not reply, contact support and we will help.'],
    ],
  },
  {
    icon: Bot, title: 'AI chatbot & training',
    items: [
      ['How do I train my AI?', 'Add your website URL, upload documents such as PDFs, or enter FAQs. The AI learns from that content to answer on your behalf.'],
      ['Can a human take over a conversation?', 'Yes. You can step into any conversation from the inbox whenever you want to.'],
      ['Which languages are supported?', 'The platform supports multiple Indian languages for chat, and voice agents work in Hindi, English and regional languages.'],
    ],
  },
  {
    icon: CreditCard, title: 'Billing & account',
    items: [
      ['How does pricing work?', 'Plans are billed monthly and differ by channels, AI conversations and voice minutes. See the Pricing section on the home page for details.'],
      ['Can I change or cancel my plan?', 'You can change or cancel at any time from your account. Contact support if you need a hand.'],
      ['Where can I get an invoice?', `Write to ${BRAND.email} with your account email and we will send it across.`],
    ],
  },
]

export default function Help() {
  const [q, setQ] = useState('')
  const [open, setOpen] = useState(null)

  const topics = useMemo(() => {
    const s = q.trim().toLowerCase()
    if (!s) return TOPICS
    return TOPICS.map(t => ({ ...t, items: t.items.filter(([a, b]) => (a + b).toLowerCase().includes(s)) })).filter(t => t.items.length)
  }, [q])

  return (
    <PageShell
      eyebrow="Help centre"
      title={<>How can we <span className="grad-text">help you today?</span></>}
      subtitle="Find quick answers below — or reach out and we'll help you personally."
    >
      <label className="help-search">
        <Search size={18} />
        <input value={q} onChange={e => setQ(e.target.value)} placeholder="Search for answers…" />
      </label>

      <div className="help-wrap">
        {topics.map(t => {
          const Icon = t.icon
          return (
            <section key={t.title} className="help-topic">
              <h2><span className="about-icon"><Icon size={18} /></span>{t.title}</h2>
              <div className="faq" style={{ maxWidth: 'none' }}>
                {t.items.map(([a, b]) => {
                  const id = t.title + a
                  const on = open === id
                  return (
                    <div key={id} className="faq-item">
                      <button className="faq-q" onClick={() => setOpen(on ? null : id)} aria-expanded={on}>
                        {a}
                        <span className="plus"><ChevronDown size={16} style={{ transform: on ? 'rotate(180deg)' : 'none', transition: 'transform .2s' }} /></span>
                      </button>
                      {on && <div className="faq-a">{b}</div>}
                    </div>
                  )
                })}
              </div>
            </section>
          )
        })}
        {!topics.length && <p style={{ textAlign: 'center', color: 'var(--muted)' }}>No answers matched “{q}”. Try another word or contact us below.</p>}
      </div>

      <div className="help-contact">
        <Mail size={22} />
        <div>
          <b>Still need help?</b>
          <p>Our team is happy to help. Write to <a href={`mailto:${BRAND.email}`}>{BRAND.email}</a> or use the contact page.</p>
        </div>
        <a href="/contact" className="btn btn-primary">Contact us</a>
      </div>
    </PageShell>
  )
}
