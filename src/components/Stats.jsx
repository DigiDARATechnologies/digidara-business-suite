import { useEffect, useRef, useState } from 'react'
import { useInView, animate } from 'framer-motion'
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
  return <b ref={ref} className="grad-text">{val}{suffix}</b>
}

export default function Stats() {
  return (
    <section style={{ padding: '40px 0' }}>
      <div className="container">
        <Reveal className="stats-box">
          {STATS.map(s => (
            <div className="stat" key={s.label}>
              <Counter to={s.value} suffix={s.suffix} />
              <span>{s.label}</span>
            </div>
          ))}
        </Reveal>
      </div>
    </section>
  )
}
