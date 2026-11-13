import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { ArrowRight, PlayCircle, Send, Sparkles } from 'lucide-react'
import { PRODUCTS } from '../data'

const THEMES = {
  chatbot: { from: '#7c5cff', to: '#5a3fd4', avatar: '🤖', userBubble: '#7c5cff' },
  whatsapp: { from: '#075e54', to: '#128c7e', avatar: '💬', userBubble: '#dcf8c6', userText: '#111' },
  instagram: { from: '#833ab4', to: '#fd1d1d', avatar: '📸', userBubble: '#a43bb0' },
  messenger: { from: '#0084ff', to: '#0050cc', avatar: '💙', userBubble: '#0084ff' },
  voice: { from: '#ff8a00', to: '#cc6e00', avatar: '📞', userBubble: '#e07a00' },
  ivr: { from: '#0d9488', to: '#0f766e', avatar: '☎️', userBubble: '#0d9488' },
  crm: { from: '#00b4d8', to: '#0077b6', avatar: '📊', userBubble: '#0096c7' },
}

const TOKENS = {
  dark: {
    bg: 'linear-gradient(135deg, #0a0a1a, #0d0a2e, #0a1628)', text: '#fff', muted: 'rgba(255,255,255,.7)', muted2: 'rgba(255,255,255,.75)',
    line: 'rgba(255,255,255,.1)', card: 'rgba(255,255,255,.04)', cardHover: 'rgba(255,255,255,.09)', grid: 'rgba(255,255,255,.04)',
    titleA: '#fff', titleB: '#a5b4fc', badgeText: '#e0e7ff', bubble: '#0d0f23', beam: 'rgba(99,102,241,.4)', glow: 1,
  },
  light: {
    bg: 'linear-gradient(135deg, #f7f6ff, #eef0ff, #e6f4ff)', text: '#15122e', muted: '#5c5880', muted2: '#4a4670',
    line: 'rgba(21,18,46,.14)', card: 'rgba(255,255,255,.7)', cardHover: '#ffffff', grid: 'rgba(30,20,90,.06)',
    titleA: '#15122e', titleB: '#4f46e5', badgeText: '#4338ca', bubble: '#ffffff', beam: 'rgba(99,102,241,.22)', glow: 0,
  },
}

const ACCENT = 'linear-gradient(135deg, #6366f1, #22d3ee)'
const CYCLE_MS = 4500
const RING = 520

const css = `
.hx-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:64px;align-items:center}.hx-grid>*{min-width:0}
.hx-title{font-size:clamp(2.3rem,4.4vw,3.9rem);line-height:1.06;letter-spacing:-0.035em;font-weight:800;margin:0;text-wrap:balance}
.hx-white{background:linear-gradient(180deg,var(--hx-title-a) 35%,var(--hx-title-b));-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;color:transparent}
.hx-name{display:block;margin-top:6px;white-space:nowrap}
.hx-chip{position:relative;overflow:hidden;display:inline-flex;align-items:center;gap:9px;padding:9px 16px 9px 10px;border-radius:999px;border:1px solid var(--hx-line);background:var(--hx-card);color:var(--hx-muted2);font-size:14px;font-weight:600;cursor:pointer;transition:background .25s,border-color .25s,color .25s,transform .2s}
.hx-chip:hover{background:var(--hx-card-hover);transform:translateY(-2px)}
.hx-chip.on{color:var(--hx-text)}
.hx-cta{position:relative;overflow:hidden}
.hx-cta::after{content:'';position:absolute;inset:0;background:linear-gradient(110deg,transparent 35%,rgba(255,255,255,.35),transparent 65%);transform:translateX(-120%);animation:hxShine 3s infinite 1s}
@keyframes hxShine{to{transform:translateX(120%)}}
@keyframes hxPing{0%{transform:scale(.9);opacity:.7}100%{transform:scale(1.5);opacity:0}}
@media (max-width:1100px){.hx-name{white-space:normal}.hx-orbit{display:none!important}}
@media (max-width:900px){.hx-grid{grid-template-columns:minmax(0,1fr);gap:44px}}@media (max-width:680px){.hx-title{font-size:clamp(2rem,9vw,2.6rem);line-height:1.18}.hx-name{margin-top:4px}.hx-chip{font-size:13px;padding:8px 12px 8px 8px}.hx-cta{max-width:100%}}
`

export default function Hero({ theme: pageTheme = 'dark' }) {
  const t = TOKENS[pageTheme === 'light' ? 'light' : 'dark']
  const [active, setActive] = useState(0)
  const [paused, setPaused] = useState(false)
  const op = PRODUCTS[active]
  const theme = THEMES[op.id]
  const external = op.url.startsWith('http') && !op.url.startsWith('https://bizdara.com/')

  // auto-advance one product at a time; restarts whenever the active product changes
  useEffect(() => {
    if (paused) return
    const t = setTimeout(() => setActive(a => (a + 1) % PRODUCTS.length), CYCLE_MS)
    return () => clearTimeout(t)
  }, [active, paused])

  return (
    <section
      style={{
        position: 'relative', overflow: 'hidden', color: t.text, padding: '150px 0 90px', background: t.bg, transition: 'background .4s, color .4s',
        '--hx-text': t.text, '--hx-muted': t.muted, '--hx-muted2': t.muted2, '--hx-line': t.line, '--hx-card': t.card, '--hx-card-hover': t.cardHover,
        '--hx-title-a': t.titleA, '--hx-title-b': t.titleB,
      }}
    >
      <style>{css}</style>

      <div
        style={{
          position: 'absolute', inset: 0, pointerEvents: 'none',
          backgroundImage:
            `linear-gradient(${t.grid} 1px, transparent 1px), linear-gradient(90deg, ${t.grid} 1px, transparent 1px)`,
          backgroundSize: '56px 56px',
          WebkitMaskImage: 'radial-gradient(ellipse at 50% 35%, #000 20%, transparent 75%)',
          maskImage: 'radial-gradient(ellipse at 50% 35%, #000 20%, transparent 75%)',
        }}
      />
      <div style={{ position: 'absolute', top: -240, left: '50%', width: 900, height: 420, transform: 'translateX(-50%)', background: `radial-gradient(ellipse at center, ${t.beam}, transparent 70%)`, pointerEvents: 'none' }} />
      <motion.div
        animate={{ x: [0, 40, 0], y: [0, 30, 0] }}
        transition={{ x: { duration: 14, repeat: Infinity }, y: { duration: 14, repeat: Infinity } }}
        style={{ position: 'absolute', top: '-14%', left: '-12%', width: 720, height: 720, borderRadius: '50%', background: `radial-gradient(circle, ${op.color}, transparent 68%)`, opacity: 0.3, pointerEvents: 'none', willChange: 'transform' }}
      />
      <motion.div
        animate={{ x: [0, -40, 0], y: [0, -30, 0] }}
        transition={{ x: { duration: 16, repeat: Infinity }, y: { duration: 16, repeat: Infinity } }}
        style={{ position: 'absolute', bottom: '-20%', right: '-12%', width: 760, height: 760, borderRadius: '50%', background: `radial-gradient(circle, ${theme.to}, transparent 68%)`, opacity: 0.28, pointerEvents: 'none', willChange: 'transform' }}
      />

      <div className="container hx-grid" style={{ position: 'relative', zIndex: 1 }}>
        {/* LEFT */}
        <div>
          <span
            style={{
              display: 'inline-flex', alignItems: 'center', gap: 8, padding: '7px 16px', marginBottom: 22,
              borderRadius: 999, fontSize: 13, fontWeight: 600, color: t.badgeText,
              background: 'linear-gradient(135deg, rgba(99,102,241,.22), rgba(34,211,238,.12))',
              border: '1px solid rgba(129,140,248,.45)', boxShadow: '0 0 30px -6px rgba(99,102,241,.6)',
            }}
          >
            <span style={{ position: 'relative', width: 8, height: 8, borderRadius: '50%', background: '#22c55e' }}>
              <span style={{ position: 'absolute', inset: 0, borderRadius: '50%', background: '#22c55e', animation: 'hxPing 1.8s infinite' }} />
            </span>
            <Sparkles size={14} style={{ color: '#22d3ee' }} /> AI Business Suite · Made in India
          </span>

          <h1 className="hx-title">
            <span className="hx-white">Automate every conversation on</span>
            <AnimatePresence mode="wait">
              <motion.span
                key={op.id}
                className="hx-name"
                style={{ color: op.color, position: 'relative', textShadow: t.glow ? `0 0 46px ${op.color}80` : 'none' }}
                initial={{ opacity: 0, y: 18, filter: 'blur(6px)' }}
                animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
                exit={{ opacity: 0, y: -18, filter: 'blur(6px)' }}
                transition={{ duration: 0.35 }}
              >
                {op.name}
                <motion.span
                  initial={{ scaleX: 0 }}
                  animate={{ scaleX: 1 }}
                  transition={{ duration: 0.6, delay: 0.15 }}
                  style={{ display: 'block', height: 4, width: '45%', marginTop: 8, borderRadius: 4, transformOrigin: 'left', background: `linear-gradient(90deg, ${op.color}, transparent)` }}
                />
              </motion.span>
            </AnimatePresence>
          </h1>

          <div style={{ minHeight: 56, margin: '22px 0 26px', maxWidth: 520 }}>
            <AnimatePresence mode="wait">
              <motion.p
                key={op.id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.25 }}
                style={{ fontSize: 17.5, lineHeight: 1.6, color: t.muted }}
              >
                {op.short}
              </motion.p>
            </AnimatePresence>
          </div>

          {/* product chips — auto-cycle, click to choose */}
          <div
            onMouseEnter={() => setPaused(true)}
            onMouseLeave={() => setPaused(false)}
            style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginBottom: 30 }}
          >
            {PRODUCTS.map((p, idx) => {
              const Icon = p.icon
              const on = idx === active
              return (
                <motion.button
                  key={p.id}
                  type="button"
                  className={`hx-chip ${on ? 'on' : ''}`}
                  initial={{ opacity: 0, y: 14 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.15 + idx * 0.07 }}
                  onClick={() => setActive(idx)}
                  aria-pressed={on}
                  style={on ? { borderColor: `${p.color}88`, background: `${p.color}26`, boxShadow: `0 10px 28px -12px ${p.color}` } : undefined}
                >
                  <span
                    style={{
                      width: 28, height: 28, borderRadius: '50%', display: 'grid', placeItems: 'center',
                      color: on ? '#fff' : p.color, background: on ? p.color : `${p.color}22`,
                      boxShadow: on ? `0 0 16px ${p.color}` : 'none', transition: 'all .25s',
                    }}
                  >
                    <Icon size={15} />
                  </span>
                  {p.name}
                  {on && (
                    <motion.span
                      key={`bar-${active}-${paused}`}
                      initial={{ width: '0%' }}
                      animate={{ width: paused ? '0%' : '100%' }}
                      transition={{ duration: CYCLE_MS / 1000, ease: 'linear' }}
                      style={{ position: 'absolute', left: 0, bottom: 0, height: 2.5, background: p.color }}
                    />
                  )}
                </motion.button>
              )
            })}
          </div>

          <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap' }}>
            <a
              href="/pricing"
              className="btn hx-cta"
              style={{ background: ACCENT, color: '#fff', border: 'none', fontWeight: 700, boxShadow: '0 14px 36px -10px rgba(99,102,241,.9)' }}
            >
              Start free trial <ArrowRight size={18} />
            </a>
            <a
              href="/story"
              className="btn btn-ghost"
              style={{ color: t.text, borderColor: t.line, background: t.card, backdropFilter: 'blur(8px)' }}
            >
              <PlayCircle size={18} /> Our story
            </a>
          </div>
        </div>

        {/* RIGHT */}
        <div
          onMouseEnter={() => setPaused(true)}
          onMouseLeave={() => setPaused(false)}
          style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 22 }}
        >
          <div style={{ position: 'relative', width: '100%', maxWidth: 440 }}>
            {/* orbiting channel icons behind the chat */}
            <motion.div
              className="hx-orbit"
              animate={{ rotate: 360 }}
              transition={{ duration: 60, repeat: Infinity, ease: 'linear' }}
              style={{
                position: 'absolute', top: '50%', left: '50%', width: RING, height: RING, marginTop: -RING / 2, marginLeft: -RING / 2,
                borderRadius: '50%', border: `1px dashed ${t.line}`, pointerEvents: 'none',
              }}
            >
              {PRODUCTS.map((p, i) => {
                const a = (i / PRODUCTS.length) * Math.PI * 2 - Math.PI / 2
                const Icon = p.icon
                const on = i === active
                return (
                  <motion.span
                    key={p.id}
                    animate={{ rotate: -360 }}
                    transition={{ duration: 60, repeat: Infinity, ease: 'linear' }}
                    style={{
                      position: 'absolute', width: 46, height: 46, borderRadius: '50%', display: 'grid', placeItems: 'center',
                      left: `calc(50% + ${Math.cos(a) * (RING / 2)}px - 23px)`, top: `calc(50% + ${Math.sin(a) * (RING / 2)}px - 23px)`,
                      color: p.color, background: t.bubble, border: `1px solid ${on ? p.color : t.line}`,
                      boxShadow: on ? `0 0 26px ${p.color}` : 'none', transition: 'all .4s',
                    }}
                  >
                    <Icon size={20} />
                  </motion.span>
                )
              })}
            </motion.div>

            <AnimatePresence mode="wait">
              <motion.div
                key={op.id}
                initial={{ opacity: 0, y: 20, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -20, scale: 0.97 }}
                transition={{ duration: 0.3 }}
                style={{
                  position: 'relative', zIndex: 2, borderRadius: 26, padding: 1.5,
                  background: `linear-gradient(145deg, ${theme.from}, rgba(255,255,255,.06) 45%, ${theme.to})`,
                  boxShadow: `0 40px 100px -24px ${op.color}aa`,
                }}
              >
                <div style={{ borderRadius: 25, overflow: 'hidden', background: '#0b0e1c' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '14px 18px', background: `linear-gradient(135deg, ${theme.from}, ${theme.to})` }}>
                    <span style={{ width: 42, height: 42, borderRadius: '50%', display: 'grid', placeItems: 'center', fontSize: 22, background: 'rgba(255,255,255,.2)' }}>
                      {theme.avatar}
                    </span>
                    <div>
                      <b style={{ display: 'block', fontSize: 15 }}>{op.name}</b>
                      <small style={{ opacity: 0.92, fontSize: 12 }}>
                        <span style={{ color: '#4ade80' }}>●</span> online • AI agent active
                      </small>
                    </div>
                  </div>

                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10, padding: 18, minHeight: 300 }}>
                    {op.demo.map((m, idx) => {
                      const isUser = m.from === 'user'
                      return (
                        <motion.div
                          key={idx}
                          initial={{ opacity: 0, y: 10 }}
                          animate={{ opacity: 1, y: 0 }}
                          transition={{ delay: 0.15 + idx * 0.18 }}
                          style={{
                            alignSelf: isUser ? 'flex-end' : 'flex-start',
                            maxWidth: '84%', padding: '10px 14px', fontSize: 14, lineHeight: 1.45,
                            borderRadius: isUser ? '16px 16px 4px 16px' : '16px 16px 16px 4px',
                            background: isUser ? theme.userBubble : 'rgba(255,255,255,.09)',
                            color: isUser ? theme.userText || '#fff' : '#eef0fa',
                          }}
                        >
                          {m.text}
                        </motion.div>
                      )
                    })}
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '12px 14px', borderTop: '1px solid rgba(255,255,255,.08)' }}>
                    <div style={{ flex: 1, padding: '10px 16px', borderRadius: 999, fontSize: 14, background: 'rgba(255,255,255,.06)', color: 'rgba(255,255,255,.42)' }}>
                      Type a message...
                    </div>
                    <span style={{ width: 40, height: 40, borderRadius: '50%', display: 'grid', placeItems: 'center', background: `linear-gradient(135deg, ${theme.from}, ${theme.to})` }}>
                      <Send size={17} />
                    </span>
                  </div>
                </div>
              </motion.div>
            </AnimatePresence>
          </div>

          <AnimatePresence mode="wait">
            <motion.a
              key={op.id}
              href={op.url}
              {...(external ? { target: '_blank', rel: 'noopener noreferrer' } : {})}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.25 }}
              className="hx-cta"
              style={{
                position: 'relative', zIndex: 2, display: 'inline-flex', alignItems: 'center', gap: 8, padding: '13px 28px',
                borderRadius: 14, fontWeight: 700, fontSize: 15, color: '#fff', textDecoration: 'none',
                background: `linear-gradient(135deg, ${theme.from}, ${theme.to})`,
                boxShadow: `0 14px 34px -10px ${op.color}`,
              }}
            >
              Explore {op.name} <ArrowRight size={18} />
            </motion.a>
          </AnimatePresence>
        </div>
      </div>
    </section>
  )
}
