import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { PRODUCTS } from '../data'
import Reveal from './Reveal'

const STEP_MS = 1400
const TAB_MS = STEP_MS * 4 + 2200

export default function Showcase() {
  const [active, setActive] = useState(0)
  const [shown, setShown] = useState(0)
  const [auto, setAuto] = useState(true)
  const p = PRODUCTS[active]
  const Icon = p.icon

  // Reveal messages one by one
  useEffect(() => {
    setShown(0)
    let n = 0
    const t = setInterval(() => {
      n += 1
      setShown(n)
      if (n >= p.demo.length) clearInterval(t)
    }, STEP_MS)
    return () => clearInterval(t)
  }, [active, p.demo.length])

  // Auto-advance tabs
  useEffect(() => {
    if (!auto) return
    const t = setTimeout(() => setActive(a => (a + 1) % PRODUCTS.length), TAB_MS)
    return () => clearTimeout(t)
  }, [active, auto])

  const next = p.demo[shown]
  const typing = shown < p.demo.length && next?.from === 'bot'

  return (
    <section className="section" id="demo">
      <div className="container">
        <Reveal className="section-head">
          <span className="eyebrow">🎬 Live preview</span>
          <h2>See your AI <span className="grad-text">in action</span></h2>
          <p>Real conversations your customers will have — across every channel, handled by AI.</p>
        </Reveal>

        <Reveal className="showcase">
          <div className="tabs">
            {PRODUCTS.map((pr, i) => {
              const TI = pr.icon
              const on = i === active
              return (
                <button key={pr.id} className={`tab ${on ? 'active' : ''}`} onClick={() => { setActive(i); setAuto(false) }}>
                  {on && <motion.span layoutId="tab-bg" className="tab-bg" transition={{ type: 'spring', stiffness: 300, damping: 30 }} />}
                  <span className="tab-icon" style={{ background: pr.color }}><TI size={19} /></span>
                  {pr.name}
                  {on && auto && (
                    <span className="tab-progress">
                      <motion.span
                        style={{ background: pr.color }}
                        initial={{ width: '0%' }}
                        animate={{ width: '100%' }}
                        transition={{ duration: TAB_MS / 1000, ease: 'linear' }}
                      />
                    </span>
                  )}
                </button>
              )
            })}
          </div>

          <AnimatePresence mode="wait">
            <motion.div
              key={p.id}
              className="device"
              initial={{ opacity: 0, y: 30, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -20, scale: 0.97 }}
              transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
              style={{ boxShadow: `0 30px 80px -30px ${p.color}` }}
            >
              <div className="device-top">
                <span className="avatar" style={{ background: p.color }}><Icon size={19} /></span>
                <div>
                  <b>{p.name}</b>
                  <small>● AI agent online</small>
                </div>
                <div className="dots"><i /><i /><i /></div>
              </div>
              <div className="chat">
                <AnimatePresence>
                  {p.demo.slice(0, shown).map((m, i) => (
                    <motion.div
                      key={i}
                      className={`bubble ${m.from}`}
                      style={m.from === 'bot' ? { background: `linear-gradient(135deg, ${p.color}, color-mix(in srgb, ${p.color} 60%, #1a1040))` } : undefined}
                      initial={{ opacity: 0, y: 15, scale: 0.9 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      transition={{ type: 'spring', stiffness: 260, damping: 22 }}
                    >
                      {m.text}
                    </motion.div>
                  ))}
                  {typing && (
                    <motion.div key="typing" className="typing" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                      <i /><i /><i />
                    </motion.div>
                  )}
                </AnimatePresence>
              </div>
              <div className="device-features">
                {p.features.map(f => <span key={f}>{f}</span>)}
              </div>
            </motion.div>
          </AnimatePresence>
        </Reveal>
      </div>
    </section>
  )
}
