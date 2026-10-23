import { motion } from 'framer-motion'
import { ArrowRight } from 'lucide-react'
import PageShell from './PageShell'
import { PRODUCTS, SOLUTIONS } from '../data'

export default function Solutions() {
  return (
    <PageShell
      eyebrow="Solutions"
      title={<>AI that fits <span className="grad-text">your business</span></>}
      subtitle="Whatever you sell, your customers ask the same thing: “can you reply now?” Here is how DigiDARA helps different businesses say yes — every time."
    >
      <div className="sol-grid">
        {SOLUTIONS.map((s, i) => {
          const Icon = s.icon
          return (
            <motion.article
              key={s.id}
              id={s.id}
              className="sol-card"
              style={{ '--c': s.color }}
              initial={{ opacity: 0, y: 30 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, margin: '-40px' }}
              transition={{ duration: 0.5, delay: (i % 2) * 0.08 }}
            >
              <span className="sol-ico" style={{ color: s.color, background: `${s.color}1f` }}><Icon size={26} /></span>
              <h3>{s.name}</h3>
              <p>{s.text}</p>
              <div className="sol-chips">
                {s.products.map(id => {
                  const p = PRODUCTS.find(x => x.id === id)
                  return <a key={id} href={p.url}>{p.name}</a>
                })}
              </div>
            </motion.article>
          )
        })}
      </div>

      <div className="cta-box" style={{ margin: '40px 0' }}>
        <h2>Don't see your industry?</h2>
        <p>DigiDARA works for any business that talks to customers. Tell us what you do and we'll show you how.</p>
        <a href="/contact" className="btn" style={{ background: '#fff', color: '#15122e', fontWeight: 800 }}>
          Talk to us <ArrowRight size={18} />
        </a>
      </div>
    </PageShell>
  )
}
