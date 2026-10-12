import { useEffect } from 'react'
import { motion, useMotionValue, useSpring, useScroll } from 'framer-motion'

const blobs = [
  { c: '#7c5cff', s: 520, x: '-10%', y: '-10%', d: 18 },
  { c: '#ff4ecd', s: 420, x: '70%', y: '5%', d: 22 },
  { c: '#00d4ff', s: 460, x: '40%', y: '60%', d: 26 },
]

export default function Background() {
  const mx = useMotionValue(-500)
  const my = useMotionValue(-500)
  const x = useSpring(mx, { stiffness: 120, damping: 20 })
  const y = useSpring(my, { stiffness: 120, damping: 20 })
  const { scrollYProgress } = useScroll()

  useEffect(() => {
    const move = e => { mx.set(e.clientX); my.set(e.clientY) }
    window.addEventListener('pointermove', move)
    return () => window.removeEventListener('pointermove', move)
  }, [mx, my])

  return (
    <>
      <motion.div className="scroll-progress" style={{ scaleX: scrollYProgress }} />
      <div className="bg-fx">
        <div className="bg-grid" />
        {blobs.map((b, i) => (
          <motion.div
            key={i}
            className="blob"
            style={{ background: b.c, width: b.s, height: b.s, left: b.x, top: b.y }}
            animate={{ x: [0, 80, -60, 0], y: [0, -60, 50, 0], scale: [1, 1.15, 0.9, 1] }}
            transition={{ duration: b.d, repeat: Infinity, ease: 'easeInOut' }}
          />
        ))}
      </div>
      <motion.div className="cursor-glow" style={{ left: x, top: y }} />
    </>
  )
}
