import { useEffect, useState } from 'react'
import { motion, AnimatePresence, useMotionValue, useTransform, useSpring } from 'framer-motion'
import { ArrowRight, PlayCircle, CheckCircle2, Sparkles, TrendingUp, PhoneCall, MessageCircle } from 'lucide-react'
import { PRODUCTS } from '../data'

const words = ['Website', 'WhatsApp', 'Instagram', 'Messenger', 'Calls', 'CRM']

const container = { hidden: {}, show: { transition: { staggerChildren: 0.12, delayChildren: 0.2 } } }
const item = { hidden: { opacity: 0, y: 30 }, show: { opacity: 1, y: 0, transition: { duration: 0.8, ease: [0.22, 1, 0.36, 1] } } }

export default function Hero() {
  const [i, setI] = useState(0)
  useEffect(() => {
    const t = setInterval(() => setI(v => (v + 1) % words.length), 2200)
    return () => clearInterval(t)
  }, [])

  // Mouse parallax for the visual
  const mx = useMotionValue(0)
  const my = useMotionValue(0)
  const rx = useSpring(useTransform(my, [-0.5, 0.5], [10, -10]), { stiffness: 100, damping: 15 })
  const ry = useSpring(useTransform(mx, [-0.5, 0.5], [-10, 10]), { stiffness: 100, damping: 15 })
  const onMove = e => {
    const r = e.currentTarget.getBoundingClientRect()
    mx.set((e.clientX - r.left) / r.width - 0.5)
    my.set((e.clientY - r.top) / r.height - 0.5)
  }

  return (
    <section className="hero">
      <div className="container hero-grid">
        <motion.div variants={container} initial="hidden" animate="show">
          <motion.h1 variants={item}>
            Automate every<br />conversation on{' '}
            <span className="rotator">
              <AnimatePresence mode="wait">
                <motion.span
                  key={words[i]}
                  className="grad-text"
                  style={{ display: 'inline-block' }}
                  initial={{ y: 40, opacity: 0, rotateX: -90 }}
                  animate={{ y: 0, opacity: 1, rotateX: 0 }}
                  exit={{ y: -40, opacity: 0, rotateX: 90 }}
                  transition={{ duration: 0.5 }}
                >
                  {words[i]}
                </motion.span>
              </AnimatePresence>
            </span>
          </motion.h1>
          <motion.p variants={item} className="lead">
            The all-in-one AI Business Suite: chatbots, WhatsApp, Instagram & Messenger automation,
            human-like voice agents and an AI CRM — working together to capture, convert and support
            your customers 24/7.
          </motion.p>
          <motion.div variants={item} className="hero-ctas">
            <a href="#pricing" className="btn btn-primary">Start free trial <ArrowRight size={18} /></a>
            <a href="#demo" className="btn btn-ghost"><PlayCircle size={18} /> See live demo</a>
          </motion.div>
          <motion.div variants={item} className="hero-trust">
            <span><CheckCircle2 size={16} /> 14-day free trial</span>
            <span><CheckCircle2 size={16} /> No credit card</span>
            <span><CheckCircle2 size={16} /> Setup in 10 minutes</span>
          </motion.div>
        </motion.div>

        <motion.div
          className="hero-visual"
          onMouseMove={onMove}
          onMouseLeave={() => { mx.set(0); my.set(0) }}
          style={{ perspective: 1000 }}
          initial={{ opacity: 0, scale: 0.85 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 1, delay: 0.3, ease: [0.22, 1, 0.36, 1] }}
        >
          <motion.div style={{ rotateX: rx, rotateY: ry, width: '100%', height: '100%', position: 'relative', transformStyle: 'preserve-3d' }}>
            <Orbit />

            <motion.div className="float-card" style={{ top: '6%', left: '0%' }}
              animate={{ y: [0, -14, 0] }} transition={{ duration: 5, repeat: Infinity, ease: 'easeInOut' }}>
              <span className="fc-icon" style={{ background: '#25d366' }}><MessageCircle size={18} /></span>
              <div><b>+128 new leads</b><small>from WhatsApp today</small></div>
            </motion.div>

            <motion.div className="float-card" style={{ bottom: '8%', right: '0%' }}
              animate={{ y: [0, 14, 0] }} transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut' }}>
              <span className="fc-icon" style={{ background: '#ff8a00' }}><PhoneCall size={18} /></span>
              <div><b>AI call completed</b><small>Appointment booked ✓</small></div>
            </motion.div>

            <motion.div className="float-card hide-sm" style={{ top: '42%', right: '-4%' }}
              animate={{ x: [0, 10, 0] }} transition={{ duration: 7, repeat: Infinity, ease: 'easeInOut' }}>
              <span className="fc-icon" style={{ background: 'linear-gradient(135deg,#7c5cff,#00d4ff)' }}><TrendingUp size={18} /></span>
              <div><b>Conversion +34%</b><small>AI CRM insight</small></div>
            </motion.div>
          </motion.div>
        </motion.div>
      </div>
    </section>
  )
}

function Orbit() {
  const radius = 205
  return (
    <>
      <div className="orbit-ring" style={{ width: radius * 2, height: radius * 2 }} />
      <div className="orbit-ring" style={{ width: 260, height: 260, borderStyle: 'solid', opacity: 0.6 }} />
      <motion.div
        style={{ position: 'absolute', inset: 0 }}
        animate={{ rotate: 360 }}
        transition={{ duration: 40, repeat: Infinity, ease: 'linear' }}
      >
        {PRODUCTS.map((p, idx) => {
          const a = (idx / PRODUCTS.length) * Math.PI * 2
          const Icon = p.icon
          return (
            <motion.div
              key={p.id}
              className="orbit-node"
              style={{
                left: `calc(50% + ${Math.cos(a) * radius}px - 32px)`,
                top: `calc(50% + ${Math.sin(a) * radius}px - 32px)`,
                color: p.color,
                boxShadow: `0 0 35px -8px ${p.color}`,
              }}
              animate={{ rotate: -360 }}
              transition={{ duration: 40, repeat: Infinity, ease: 'linear' }}
              whileHover={{ scale: 1.2 }}
              title={p.name}
            >
              <Icon size={28} />
            </motion.div>
          )
        })}
      </motion.div>
      <motion.div
        className="orbit-center"
        animate={{ scale: [1, 1.06, 1], rotate: [0, 4, -4, 0] }}
        transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut' }}
      >
        <Sparkles size={60} />
      </motion.div>
    </>
  )
}
