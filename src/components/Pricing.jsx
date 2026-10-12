import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Check, Star } from 'lucide-react'
import { PLANS } from '../data'
import Reveal from './Reveal'

const fmt = n => '₹' + n.toLocaleString('en-IN')

export default function Pricing() {
  const [yearly, setYearly] = useState(true)
  return (
    <section className="section" id="pricing">
      <div className="container">
        <Reveal className="section-head">
          <span className="eyebrow">💎 Pricing</span>
          <h2>Simple plans that <span className="grad-text">scale with you</span></h2>
          <p>Start free for 14 days. Upgrade, downgrade or cancel anytime.</p>
          <div className="billing-toggle">
            {['Monthly', 'Yearly'].map(l => {
              const on = (l === 'Yearly') === yearly
              return (
                <button key={l} className={on ? 'on' : ''} onClick={() => setYearly(l === 'Yearly')}>
                  {on && <motion.span layoutId="pill" className="pill" transition={{ type: 'spring', stiffness: 400, damping: 30 }} />}
                  {l}{l === 'Yearly' && <span className="save-tag">-20%</span>}
                </button>
              )
            })}
          </div>
        </Reveal>

        <div className="pricing-grid">
          {PLANS.map((p, i) => {
            const price = p.monthly ? Math.round(yearly ? p.monthly * 0.8 : p.monthly) : null
            return (
              <Reveal key={p.name} delay={i * 0.12} style={{ display: 'flex' }}>
                <motion.div
                  className={`plan ${p.popular ? 'popular' : ''}`}
                  style={{ width: '100%' }}
                  whileHover={{ y: -10 }}
                  transition={{ type: 'spring', stiffness: 300, damping: 20 }}
                >
                  {p.popular && <span className="badge"><Star size={12} fill="#fff" /> Most popular</span>}
                  <h3>{p.name}</h3>
                  <div className="pdesc">{p.desc}</div>
                  <div className="price">
                    {price ? (
                      <>
                        <AnimatePresence mode="wait">
                          <motion.span
                            key={price}
                            initial={{ y: -20, opacity: 0 }}
                            animate={{ y: 0, opacity: 1 }}
                            exit={{ y: 20, opacity: 0 }}
                            transition={{ duration: 0.25 }}
                          >
                            {fmt(price)}
                          </motion.span>
                        </AnimatePresence>
                        <small>/month</small>
                      </>
                    ) : 'Custom'}
                  </div>
                  <ul>{p.features.map(f => <li key={f}><Check size={17} /> {f}</li>)}</ul>
                  <a href="#cta" className={`btn ${p.popular ? 'btn-primary' : 'btn-ghost'}`}>
                    {price ? 'Start free trial' : 'Talk to sales'}
                  </a>
                </motion.div>
              </Reveal>
            )
          })}
        </div>
      </div>
    </section>
  )
}
