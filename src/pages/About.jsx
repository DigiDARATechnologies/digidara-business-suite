import { motion } from 'framer-motion'
import { ArrowRight } from 'lucide-react'
import Stats from '../components/Stats'
import useScrollSpy from './useScrollSpy'

const ACADEMY_URL = 'https://digidaraaiacademy.com/'

const SECTIONS = [
  {
    id: 'why', nav: 'Why we exist', title: 'Behind every small business is a big dream',
    body: [
      'Every morning, across India, someone pulls up a shutter, opens a clinic, switches on a classroom light or logs in to run a business they built from nothing. The shop. The salon. The workshop. The institute. A family’s hopes, held together by hard work.',
      'These owners do everything — they sell, serve, answer, follow up and keep the books, often at the same time, often late into the night. They are the backbone of this country, and the best technology has rarely been built with them in mind.',
      'That is why DigiDARA exists. We want every small business in India to have the same powerful tools as the biggest brands — simple enough to start today, and kind enough to feel like a friend.',
    ],
    quote: 'Our customers are not “users”. They are shop owners, doctors, teachers and dreamers — and we never forget it.',
  },
  {
    id: 'learning', nav: 'It started with learning', title: 'We began in 2024 with one purpose: to teach',
    body: [
      'DigiDARA did not start as a product company. In 2024 we started with a classroom and a simple belief — that AI should not be a secret kept by a few.',
      'We sat with students who were worried about their future and professionals who feared being left behind. We showed them that AI is learnable, practical and meant for them. Every time someone said, “I can actually do this,” we knew we were on the right path.',
    ],
    link: { href: ACADEMY_URL, label: 'Visit DigiDARA AI Academy' },
  },
  {
    id: 'building', nav: 'Now we build', title: 'Then we listened — and started building',
    body: [
      'The more we taught, the more we listened. And the stories we heard were rarely about technology. They were about missed messages, lost customers and owners stretched too thin.',
      'Learning AI was not enough for them — they needed AI that already worked. So we began building the DigiDARA AI Business Suite for MSMEs: chatbots for your website, automation for WhatsApp, Instagram and Messenger, voice agents that answer calls, and an AI CRM that keeps every lead in one place.',
      'Built for the owner who has never written a line of code. Simple to set up. Honest in price. Warm with your customers.',
    ],
  },
  {
    id: 'promise', nav: 'Our promise', title: 'We do not replace the human touch. We protect it.',
    body: [
      'AI should give you time back — not take your place. Our promise is to build tools that answer quickly, speak kindly and hand over to you whenever a conversation needs a person.',
    ],
    list: ['Simple enough to start in minutes', 'Fair, transparent pricing', 'Your customers’ trust treated like our own', 'Support from real people who pick up the phone'],
  },
  {
    id: 'india', nav: 'Made in India', title: 'Made in India. Focused on India.',
    body: [
      'We are proud to build from Trichy, Tamil Nadu. Our focus is India — the way its customers talk, the way its businesses grow and the way its families build things to last.',
      'We are not trying to be everything for everyone. We want to be the most useful partner for the Indian business owner. That is the whole ambition.',
    ],
  },
]

export default function About() {
  const active = useScrollSpy(SECTIONS.map(s => s.id))

  return (
    <>
      {/* HERO */}
      <section className="ab-hero">
        <div className="container">
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7 }}>
            <span className="ab-kicker">About us</span>
            <span className="ab-rule" />
            <h1>For the small business owner who never stops, we built an AI that never sleeps.</h1>
          </motion.div>
        </div>
      </section>

      {/* STATEMENT */}
      <section className="ab-statement">
        <div className="container">
          <motion.p initial={{ opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ duration: 0.7 }}>
            Technology is easy to build. Trust is not. Every line of what we make is written with one thought in mind —
            the person on the other side of the conversation. Software isn’t just our work:
          </motion.p>
          <motion.h2 initial={{ opacity: 0, scale: 0.96 }} whileInView={{ opacity: 1, scale: 1 }} viewport={{ once: true }} transition={{ duration: 0.8, delay: 0.15 }}>
            It’s our promise.
          </motion.h2>
        </div>
      </section>

      {/* SIDEBAR + SECTIONS */}
      <div className="container ab-layout">
        <nav className="ab-side" aria-label="About sections">
          {SECTIONS.map(s => (
            <a key={s.id} href={`#${s.id}`} className={active === s.id ? 'on' : ''}>{s.nav}</a>
          ))}
        </nav>
        <div className="ab-content">
          {SECTIONS.map(s => (
            <motion.section
              key={s.id} id={s.id} className="ab-sec"
              initial={{ opacity: 0, y: 30 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-80px' }} transition={{ duration: 0.6 }}
            >
              <h2>{s.title}</h2>
              {s.body.map((p, i) => <p key={i}>{p}</p>)}
              {s.quote && <blockquote>{s.quote}</blockquote>}
              {s.list && <ul>{s.list.map(l => <li key={l}>{l}</li>)}</ul>}
              {s.link && <a href={s.link.href} target="_blank" rel="noopener noreferrer" className="ab-link">{s.link.label} <ArrowRight size={16} /></a>}
            </motion.section>
          ))}
          <a href="/story" className="ab-story-link">
            <span>
              <small>Our story</small>
              <b>Read how a classroom became a mission</b>
            </span>
            <ArrowRight size={22} />
          </a>
        </div>
      </div>

      {/* STATS BAND */}
      <Stats />

      {/* CTA */}
      <section className="ab-cta">
        <div className="container">
          <h2>Ready to grow with AI?</h2>
          <p>Let’s get you started.</p>
          <div className="ab-cta-btns">
            <a href="/#pricing" className="btn btn-primary">Start free trial <ArrowRight size={18} /></a>
            <a href="/contact" className="btn btn-ghost">Talk to us</a>
          </div>
        </div>
      </section>
    </>
  )
}
