import { motion } from 'framer-motion'

export default function PageShell({ eyebrow, title, subtitle, children, narrow = false }) {
  return (
    <>
      <section className="pg-hero">
        <div className="container">
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}>
            {eyebrow && <span className="eyebrow">{eyebrow}</span>}
            <h1 className="pg-title">{title}</h1>
            {subtitle && <p className="pg-sub">{subtitle}</p>}
          </motion.div>
        </div>
      </section>
      <div className="container" style={narrow ? { maxWidth: 860 } : undefined}>{children}</div>
    </>
  )
}
