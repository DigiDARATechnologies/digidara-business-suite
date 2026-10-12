import { useState } from 'react'
import { motion } from 'framer-motion'
import Reveal from './Reveal'

export default function CTA() {
  const [email, setEmail] = useState('')
  const [done, setDone] = useState(false)
  const submit = e => {
    e.preventDefault()
    // TODO: connect to your backend / signup API
    if (email) setDone(true)
  }
  return (
    <section className="section" id="cta">
      <div className="container">
        <Reveal className="cta-box">
          {[300, 500, 700].map((s, i) => (
            <motion.span
              key={s}
              className="cta-ring"
              style={{ width: s, height: s, left: `calc(50% - ${s / 2}px)`, top: `calc(50% - ${s / 2}px)` }}
              animate={{ scale: [1, 1.15, 1], opacity: [0.5, 0.15, 0.5] }}
              transition={{ duration: 4, delay: i * 0.6, repeat: Infinity }}
            />
          ))}
          <div style={{ position: 'relative' }}>
            <h2>Ready to put your business on AI autopilot?</h2>
            <p>Join forward-thinking businesses automating sales and support across every channel.</p>
            {done ? (
              <motion.p initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} style={{ fontWeight: 800, fontSize: 20 }}>
                🎉 You’re on the list! We’ll be in touch shortly.
              </motion.p>
            ) : (
              <form className="cta-form" onSubmit={submit}>
                <input type="email" required placeholder="Enter your work email" value={email} onChange={e => setEmail(e.target.value)} />
                <motion.button whileHover={{ scale: 1.04 }} whileTap={{ scale: 0.96 }} type="submit">Get started free</motion.button>
              </form>
            )}
          </div>
        </Reveal>
      </div>
    </section>
  )
}
