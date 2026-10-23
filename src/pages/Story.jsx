import { motion, AnimatePresence } from 'framer-motion'
import { ArrowRight } from 'lucide-react'
import useScrollSpy from './useScrollSpy'

const ACADEMY_URL = 'https://digidaraaiacademy.com/'

const CHAPTERS = [
  {
    id: 'c1', tag: '2024 · We began', title: 'It began with a simple love for learning',
    body: [
      'In 2024, DigiDARA opened its doors with one purpose — to teach. AI was changing the world quickly, and something about it bothered us: the people who needed it most were the last to hear about it.',
      'So we started where every good thing starts — a classroom. We sat with students who were anxious about their future, and professionals who feared being left behind. We showed them that AI is not magic, and it is not meant only for big cities and big companies.',
      'Watching someone say “I can do this” for the first time — that feeling is what DigiDARA was built on.',
    ],
  },
  {
    id: 'c2', tag: 'We listened', title: 'Then we started listening',
    body: [
      'The more we taught, the more we listened. And the stories we heard were not really about technology. They were about people — the owners of small shops, clinics, institutes, workshops and agencies, giving everything to keep their dreams alive.',
      'They told us about messages that arrive at midnight and go unanswered. About customers who ask once and never come back. About being the owner, the receptionist, the salesperson and the support team — all at the same time.',
      'Learning AI was not enough for them. They needed AI that already worked.',
    ],
    quote: 'Every unanswered message is a customer who felt unseen.',
  },
  {
    id: 'c3', tag: 'Our belief', title: 'Every small business deserves a big-business team',
    body: [
      'India runs on its MSMEs. They employ our neighbours, feed our families and keep our towns alive. Yet the best technology has always been built for companies with big budgets and bigger teams.',
      'We believe that is wrong. A small business should be able to reply instantly, follow up politely and never miss a customer — just like the biggest brands do. Not someday. Today.',
    ],
  },
  {
    id: 'c4', tag: 'Today', title: 'So we started building',
    body: [
      'That belief became the DigiDARA AI Business Suite — AI chatbots for your website, automation for WhatsApp, Instagram and Messenger, voice agents that answer calls, and an AI CRM that keeps every lead in one place.',
      'We build it for the shop owner who has never written a line of code. Simple to set up. Honest in price. Friendly to your customers the way you would be, if you could be everywhere at once.',
    ],
    cta: { href: '/#products', label: 'See what we’ve built' },
  },
  {
    id: 'c5', tag: 'Our home', title: 'Made in India, for India',
    body: [
      'We are proud to build from Trichy, Tamil Nadu. Our focus is India — its languages, its habits, the way its customers talk and the way its businesses grow.',
      'We are not trying to be everything for everyone. We want to be the most useful partner for the Indian business owner. That is the whole ambition.',
    ],
  },
  {
    id: 'c6', tag: 'Tomorrow', title: 'And this is only the beginning',
    body: [
      'We started in 2024 to teach. We still teach, through the DigiDARA AI Academy. And now we build — side by side with the business owners we once only taught.',
      'If you are running a business and dreaming bigger, we would love to walk with you.',
    ],
    cta: { href: '/contact', label: 'Get in touch' },
    cta2: { href: ACADEMY_URL, label: 'Visit the Academy', external: true },
  },
]

export default function Story() {
  const active = useScrollSpy(CHAPTERS.map(c => c.id))
  const current = CHAPTERS.find(c => c.id === active) || CHAPTERS[0]

  return (
    <>
      <section className="st-hero">
        <div className="container">
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7 }}>
            <span className="ab-kicker">Our story</span>
            <span className="ab-rule" />
            <h1>We are DigiDARA.<br />This is our story.</h1>
            <p>It started in a classroom in 2024. It continues in the shops, clinics and offices of India’s small businesses.</p>
          </motion.div>
        </div>
      </section>

      <div className="container st-layout">
        <aside className="st-left">
          <div className="st-photo">
            <img src="/gemini1.png" alt="Senthil Rajamarthandan, Founder & Managing Director of DigiDARA Technologies" />
            <div className="st-chip">
              <AnimatePresence mode="wait">
                <motion.span key={current.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.2 }}>
                  {current.tag}
                </motion.span>
              </AnimatePresence>
            </div>
          </div>
          <div className="st-name">
            <b>Senthil Rajamarthandan</b>
            <span>Founder &amp; Managing Director, DigiDARA Technologies</span>
          </div>
          <div className="st-dots">
            {CHAPTERS.map(c => <a key={c.id} href={`#${c.id}`} aria-label={c.tag} className={active === c.id ? 'on' : ''} />)}
          </div>
        </aside>

        <div className="st-right">
          {CHAPTERS.map(c => (
            <motion.section
              key={c.id} id={c.id} className="st-chapter"
              initial={{ opacity: 0, y: 30 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: '-100px' }} transition={{ duration: 0.6 }}
            >
              <span className="st-tag">{c.tag}</span>
              <h2>{c.title}</h2>
              {c.body.map((p, i) => <p key={i}>{p}</p>)}
              {c.quote && <blockquote>{c.quote}</blockquote>}
              {(c.cta || c.cta2) && (
                <div className="st-ctas">
                  {c.cta && <a href={c.cta.href} className="btn btn-primary">{c.cta.label} <ArrowRight size={17} /></a>}
                  {c.cta2 && <a href={c.cta2.href} className="btn btn-ghost" {...(c.cta2.external ? { target: '_blank', rel: 'noopener noreferrer' } : {})}>{c.cta2.label}</a>}
                </div>
              )}
            </motion.section>
          ))}
        </div>
      </div>
    </>
  )
}
