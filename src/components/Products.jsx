import { motion, useMotionValue, useSpring, useTransform } from 'framer-motion'
import { Check, ArrowRight } from 'lucide-react'
import { PRODUCTS, UPCOMING } from '../data'
import Reveal from './Reveal'

function ProductCard({ p, index }) {
  const Icon = p.icon
  const mx = useMotionValue(0.5)
  const my = useMotionValue(0.5)
  const rx = useSpring(useTransform(my, [0, 1], [8, -8]), { stiffness: 200, damping: 18 })
  const ry = useSpring(useTransform(mx, [0, 1], [-8, 8]), { stiffness: 200, damping: 18 })

  const onMove = e => {
    const r = e.currentTarget.getBoundingClientRect()
    const x = (e.clientX - r.left) / r.width
    const y = (e.clientY - r.top) / r.height
    mx.set(x); my.set(y)
    e.currentTarget.style.setProperty('--mx', `${x * 100}%`)
    e.currentTarget.style.setProperty('--my', `${y * 100}%`)
  }

  return (
    <motion.a
      href={p.url}
      className="product-card"
      style={{ '--c': p.color, rotateX: rx, rotateY: ry, transformPerspective: 900 }}
      onMouseMove={onMove}
      onMouseLeave={() => { mx.set(0.5); my.set(0.5) }}
      initial={{ opacity: 0, y: 50 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-60px' }}
      transition={{ duration: 0.7, delay: (index % 3) * 0.12, ease: [0.22, 1, 0.36, 1] }}
      whileHover={{ y: -8 }}
    >
      <motion.div
        className="p-icon"
        style={{ background: `linear-gradient(135deg, ${p.color}, color-mix(in srgb, ${p.color} 55%, #000))` }}
        whileHover={{ rotate: [0, -12, 12, 0], scale: 1.1 }}
        transition={{ duration: 0.5 }}
      >
        <Icon size={26} />
      </motion.div>
      {p.soon && <span className="soon-badge">Coming soon</span>}
      <h3>{p.name}</h3>
      <p>{p.short}</p>
      <ul>
        {p.features.map(f => <li key={f}><Check size={16} /> {f}</li>)}
      </ul>
      <span className="p-link">{p.cta} <ArrowRight size={16} /></span>
    </motion.a>
  )
}

export default function Products() {
  return (
    <section className="section" id="products">
      <div className="container">
        <Reveal className="section-head">
          <span className="eyebrow">⚡ 6 products live · 2 coming soon</span>
          <h2>Everything your business needs to <span className="grad-text">talk, sell & support</span></h2>
          <p>Pick one product or unlock the full suite. Every tool shares one AI brain and one customer database.</p>
        </Reveal>
        <div className="products-grid">
          {[...PRODUCTS, ...UPCOMING].map((p, i) => <ProductCard key={p.id} p={p} index={i} />)}
        </div>
      </div>
    </section>
  )
}
