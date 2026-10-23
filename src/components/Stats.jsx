import { useEffect, useRef, useState } from 'react'
import { useInView, animate } from 'framer-motion'
import { ArrowRight } from 'lucide-react'
import { STATS } from '../data'
import Reveal from './Reveal'

function Counter({ to, suffix }) {
  const ref = useRef(null)
  const inView = useInView(ref, { once: true })
  const [val, setVal] = useState(0)
  useEffect(() => {
    if (!inView) return
    const c = animate(0, to, { duration: 2, ease: 'easeOut', onUpdate: v => setVal(Math.round(v)) })
    return () => c.stop()
  }, [inView, to])
  return <b ref={ref}>{val}{suffix}</b>
}

export default function Stats() {
  return (
    <section className="made-band">
      <div className="made-glow" />
      <div className="container">
        <Reveal>
          <h2>Made in India.<br />Made for India's businesses.</h2>
          <span className="made-rule" />
          <div className="made-stats">
            {STATS.map(s => (
              <div className="made-stat" key={s.label}>
                <Counter to={s.value} suffix={s.suffix} />
                <span>{s.label}</span>
              </div>
            ))}
          </div>
          <a href="/story" className="made-btn">Read our story <ArrowRight size={16} /></a>
        </Reveal>
      </div>
    </section>
  )
}
