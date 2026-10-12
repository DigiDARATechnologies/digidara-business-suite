import { motion } from 'framer-motion'
import { STEPS } from '../data'
import Reveal from './Reveal'

export default function HowItWorks() {
  return (
    <section className="section" id="how">
      <div className="container">
        <Reveal className="section-head">
          <span className="eyebrow">🚀 How it works</span>
          <h2>Go live in <span className="grad-text">four simple steps</span></h2>
          <p>No developers, no long onboarding. Launch your AI workforce today.</p>
        </Reveal>
        <div className="steps">
          <div className="steps-line">
            <motion.span
              initial={{ scaleX: 0 }}
              whileInView={{ scaleX: 1 }}
              viewport={{ once: true }}
              transition={{ duration: 1.6, ease: 'easeInOut' }}
            />
          </div>
          {STEPS.map((s, i) => (
            <Reveal key={s.title} delay={i * 0.18} className="step">
              <motion.div className="step-num" whileHover={{ scale: 1.1, rotate: 6 }}>
                <span className="grad-text">0{i + 1}</span>
              </motion.div>
              <h3>{s.title}</h3>
              <p>{s.text}</p>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  )
}
