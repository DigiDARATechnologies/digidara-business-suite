import { INTEGRATIONS } from '../data'

export default function Integrations() {
  const list = [...INTEGRATIONS, ...INTEGRATIONS]
  return (
    <section style={{ padding: '30px 0 20px' }}>
      <div className="marquee-label">Plugs into the tools you already use</div>
      <div className="marquee">
        <div className="marquee-track">
          {list.map((n, i) => <span className="chip" key={i}>{n}</span>)}
        </div>
      </div>
    </section>
  )
}
