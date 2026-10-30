import { useState } from 'react'
import { motion } from 'framer-motion'
import { ArrowRight, Phone, Mail, ChevronDown, Sparkles, Send } from 'lucide-react'
import { PRODUCT_PAGES } from './productPages'
import { BRAND, UPCOMING } from '../data'

const fade = { initial: { opacity: 0, y: 30 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: '-60px' }, transition: { duration: 0.6 } }

export default function ProductLanding({ id }) {
  const page = PRODUCT_PAGES[id]
  const product = UPCOMING.find(p => p.id === id)
  const Icon = product.icon
  const [open, setOpen] = useState(0)
  const c = page.color

  return (
    <div style={{ '--pc': c }} className="pl">
      {/* HERO */}
      <section className="pl-hero">
        <div className="pl-glow" />
        <div className="container pl-hero-grid">
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7 }}>
            <span className="pl-badge"><Sparkles size={14} /> Coming soon · Early access open</span>
            <div className="pl-name"><span style={{ background: `${c}26`, color: c }}><Icon size={20} /></span>{page.title}</div>
            <h1>{page.heroTitle[0]}<br /><span style={{ color: `color-mix(in srgb, ${c} 80%, #000)` }}>{page.heroTitle[1]}</span></h1>
            <p>{page.heroText}</p>
            <div className="pl-btns">
              <a href="#early-access" className="btn btn-primary">Get early access <ArrowRight size={18} /></a>
              <a href="tel:+919500406945" className="btn btn-ghost" style={{ color: '#15122e', borderColor: 'rgba(21,18,46,.25)' }}><Phone size={17} /> +91 95004 06945</a>
            </div>
          </motion.div>

          <motion.div className="pl-preview" initial={{ opacity: 0, y: 30, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: 0.8, delay: 0.15 }}>
            <div className="pl-preview-head" style={{ background: `linear-gradient(135deg, ${c}, color-mix(in srgb, ${c} 55%, #000))` }}>
              <span><Icon size={18} /></span>
              <div><b>{page.preview.label}</b><small>● sample conversation</small></div>
            </div>
            <div className="pl-preview-body">
              {page.preview.rows.map((r, i) => (
                <motion.div
                  key={i} className={`pl-msg ${r.from}`}
                  style={r.from === 'user' ? { background: c } : undefined}
                  initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.5 + i * 0.25 }}
                >
                  {r.text}
                </motion.div>
              ))}
            </div>
          </motion.div>
        </div>
      </section>

      {/* PROBLEMS */}
      <section className="section pl-section">
        <div className="container">
          <motion.div {...fade} className="section-head">
            <span className="eyebrow">Sound familiar?</span>
            <h2>{page.problemsTitle}</h2>
          </motion.div>
          <div className="pl-grid4">
            {page.problems.map((p, i) => {
              const I = p.icon
              return (
                <motion.div key={p.title} {...fade} transition={{ duration: 0.5, delay: i * 0.08 }} className="pl-card pain">
                  <span className="pl-ico" style={{ background: '#ef444422', color: '#ef4444' }}><I size={22} /></span>
                  <h3>{p.title}</h3>
                  <p>{p.text}</p>
                </motion.div>
              )
            })}
          </div>
        </div>
      </section>

      {/* FEATURES */}
      <section className="section pl-section">
        <div className="container">
          <motion.div {...fade} className="section-head">
            <span className="eyebrow">What you will get</span>
            <h2>{page.featuresTitle}</h2>
            <p>Planned for launch — and shaped together with early-access members.</p>
          </motion.div>
          <div className="pl-grid3">
            {page.features.map((f, i) => {
              const I = f.icon
              return (
                <motion.div key={f.title} {...fade} transition={{ duration: 0.5, delay: (i % 3) * 0.08 }} className="pl-card feat">
                  <span className="pl-ico" style={{ background: `${c}22`, color: c }}><I size={24} /></span>
                  <h3>{f.title}</h3>
                  <p>{f.text}</p>
                </motion.div>
              )
            })}
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section className="section pl-section">
        <div className="container">
          <motion.div {...fade} className="section-head">
            <span className="eyebrow">How it works</span>
            <h2>{page.stepsTitle}</h2>
          </motion.div>
          <div className="pl-steps">
            {page.steps.map((s, i) => (
              <motion.div key={s.title} {...fade} transition={{ duration: 0.5, delay: i * 0.1 }} className="pl-step">
                <b style={{ background: c }}>{i + 1}</b>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* WHO */}
      <section className="section pl-section">
        <div className="container">
          <motion.div {...fade} className="section-head">
            <span className="eyebrow">Who it is for</span>
            <h2>{page.whoTitle}</h2>
          </motion.div>
          <motion.div {...fade} className="pl-who">
            {page.who.map(w => <span key={w}>{w}</span>)}
          </motion.div>
        </div>
      </section>

      {/* FAQ */}
      <section className="section pl-section">
        <div className="container">
          <motion.div {...fade} className="section-head">
            <span className="eyebrow">Questions</span>
            <h2>Frequently asked questions</h2>
          </motion.div>
          <div className="faq">
            {page.faqs.map(([q, a], i) => {
              const on = open === i
              return (
                <div key={q} className="faq-item">
                  <button className="faq-q" onClick={() => setOpen(on ? null : i)} aria-expanded={on}>
                    {q}
                    <span className="plus"><ChevronDown size={16} style={{ transform: on ? 'rotate(180deg)' : 'none', transition: 'transform .2s' }} /></span>
                  </button>
                  {on && <div className="faq-a">{a}</div>}
                </div>
              )
            })}
          </div>
        </div>
      </section>

      {/* EARLY ACCESS */}
      <section className="pl-cta" id="early-access">
        <div className="container">
          <motion.div {...fade} className="pl-cta-box" style={{ background: `linear-gradient(135deg, ${c}, color-mix(in srgb, ${c} 45%, #1e1b4b))` }}>
            <h2>Be the first to try {page.title}</h2>
            <p>We are building it right now. Get in touch and we will add you to the early-access list and keep you updated.</p>
            <div className="pl-cta-contact">
              <a href="tel:+919500406945"><Phone size={18} /> +91 95004 06945</a>
              <a href={`mailto:${BRAND.email}?subject=${encodeURIComponent(`Early access – ${page.title}`)}`}><Mail size={18} /> {BRAND.email}</a>
            </div>
            <a href="/contact" className="btn" style={{ background: '#fff', color: '#15122e', fontWeight: 800 }}>Contact us <Send size={16} /></a>
          </motion.div>
        </div>
      </section>
    </div>
  )
}
