import { useEffect, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Sun, Moon, Menu, X, ChevronDown, ChevronRight, ArrowRight } from 'lucide-react'
import { BRAND, SOLUTIONS, PRODUCTS, UPCOMING } from '../data'
const CRM_APP_URL = 'https://crm.digidaraaibusiness.com'

// Categories shown in the Products mega menu
const MEGA_CATS = [
  { id: 'all', label: 'All products', ids: ['chatbot', 'whatsapp', 'instagram', 'messenger', 'voice', 'crm', 'people', 'finance'] },
  { id: 'chat', label: 'Chat & social automation', ids: ['chatbot', 'whatsapp', 'instagram', 'messenger'] },
  { id: 'voice', label: 'Voice AI', ids: ['voice'] },
  { id: 'crm', label: 'CRM & sales', ids: ['crm'] },
  { id: 'soon', label: 'Coming soon', ids: ['people', 'finance'] },
]

// 'products' opens the mega menu, 'solutions' / 'resources' render dropdowns; everything else is [label, href]
const links = [
  'products',
  'solutions',
  ['How it works', '#how'],
  ['Pricing', '#pricing'],
  'resources',
  ['About', '/about'],
  ['Our Story', '/story'],
  ['Contact', '/contact'],
]

export default function Navbar({ theme, toggleTheme, isCrmPage = false }) {
  // on sub pages (/about, /contact …) in-page anchors must point back to the home page
  const pre = window.location.pathname === '/' ? '' : '/'
  const pageLinks = isCrmPage ? [['Features', '#crm-features'], ['Workflow', '#crm-workflow'], ['Access controls', '#crm-security'], ['Contact', '#crm-support']] : links.map(x => (typeof x === 'string' ? x : [x[0], x[1].startsWith('#') ? pre + x[1] : x[1]]))
  const trialHref = `${pre}#pricing`
  const [scrolled, setScrolled] = useState(false)
  const [open, setOpen] = useState(false)
  const [mega, setMega] = useState(false)
  const [cat, setCat] = useState('all')
  const headerRef = useRef(null)
  const megaItems = MEGA_CATS.find(c => c.id === cat).ids.map(id => [...PRODUCTS, ...UPCOMING].find(p => p.id === id))

  useEffect(() => {
    const onKey = e => { if (e.key === 'Escape') setMega(false) }
    // the mega menu stays open until: ✕, Esc, a click outside the header, or hovering another menu item
    const onDown = e => { if (headerRef.current && !headerRef.current.contains(e.target)) setMega(false) }
    window.addEventListener('keydown', onKey)
    window.addEventListener('mousedown', onDown)
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('mousedown', onDown) }
  }, [])

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 20)
    onScroll()
    window.addEventListener('scroll', onScroll)
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  return (
    <motion.header
      className={`nav ${scrolled ? 'scrolled' : ''}`}
      initial={{ y: -100, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
      ref={headerRef}
    >
      <div className="container">
        <div className="nav-inner">
          <a href="/" className="logo">
            <img className="logo-img" src={theme === 'dark' ? '/logo-transparent-dark.png' : '/logo-transparent-light.png'} alt={`${BRAND.name} ${BRAND.suffix}`} />
          </a>
          <nav className="nav-links">
            {pageLinks.map(x => x === 'products' ? (
              <div key="products" className="nav-dd">
                <button type="button" className={`nav-dd-btn ${mega ? 'is-open' : ''}`} onClick={() => { if (!mega) setCat('all'); setMega(m => !m) }} aria-expanded={mega}>
                  Products <ChevronDown size={14} style={{ transform: mega ? 'rotate(180deg)' : 'none', transition: 'transform .2s' }} />
                </button>
              </div>
            ) : x === 'resources' ? (
              <div key="resources" className="nav-dd" onMouseEnter={() => setMega(false)}>
                <button type="button" className="nav-dd-btn">Resources <ChevronDown size={14} /></button>
                <div className="nav-dd-menu" style={{ minWidth: 220 }}>
                  {[['Help centre', '/help'], ['FAQ', `${pre}#faq`], ['Privacy Policy', '/privacy'], ['Terms of Service', '/terms']].map(([l, h]) => <a key={l} href={h}>{l}</a>)}
                </div>
              </div>
            ) : x === 'solutions' ? (
              <div key="solutions" className="nav-dd" onMouseEnter={() => setMega(false)}>
                <button type="button" className="nav-dd-btn">Solutions <ChevronDown size={14} /></button>
                <div className="nav-dd-menu">
                  {SOLUTIONS.map(s => <a key={s.id} href={`/solutions#${s.id}`}>{s.name}</a>)}
                  <a href="/solutions" className="nav-dd-all">View all solutions →</a>
                </div>
              </div>
            ) : <a key={x[1]} href={x[1]} onMouseEnter={() => setMega(false)}>{x[0]}</a>)}
          </nav>
          <div className="nav-actions">
            <button className="icon-btn" onClick={toggleTheme} aria-label="Toggle theme">
              <AnimatePresence mode="wait" initial={false}>
                <motion.span
                  key={theme}
                  initial={{ rotate: -90, opacity: 0, scale: 0.5 }}
                  animate={{ rotate: 0, opacity: 1, scale: 1 }}
                  exit={{ rotate: 90, opacity: 0, scale: 0.5 }}
                  transition={{ duration: 0.25 }}
                  style={{ display: 'grid' }}
                >
                  {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
                </motion.span>
              </AnimatePresence>
            </button>
            <a href={isCrmPage ? `${CRM_APP_URL}/login` : trialHref} className="btn btn-primary" style={{ padding: '11px 20px' }}>{isCrmPage ? 'Open CRM' : 'Start free trial'}</a>
            <button className="icon-btn menu-btn" onClick={() => setOpen(o => !o)} aria-label="Menu">
              {open ? <X size={18} /> : <Menu size={18} />}
            </button>
          </div>
        </div>
        <AnimatePresence>
          {open && (
            <motion.div
              className="mobile-menu"
              initial={{ opacity: 0, y: -10, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -10, scale: 0.98 }}
            >
              {pageLinks.map(x => x === 'products'
                ? <a key="products" href={`${pre}#products`} onClick={() => setOpen(false)}>Products</a>
                : x === 'resources'
                ? <a key="resources" href="/help" onClick={() => setOpen(false)}>Resources</a>
                : x === 'solutions'
                ? <a key="solutions" href="/solutions" onClick={() => setOpen(false)}>Solutions</a>
                : <a key={x[1]} href={x[1]} onClick={() => setOpen(false)}>{x[0]}</a>)}
              <a href={isCrmPage ? `${CRM_APP_URL}/login` : trialHref} className="btn btn-primary" onClick={() => setOpen(false)}>{isCrmPage ? 'Open CRM' : 'Start free trial'}</a>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      <AnimatePresence>
        {mega && !isCrmPage && (
          <motion.div
            className="mega"
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.18 }}
          >
            <div className="mega-top">
              <b>DigiDARA AI Business Suite</b>
              <a href={`${pre}#products`} onClick={() => setMega(false)}>Explore all products <ArrowRight size={15} /></a>
              <button type="button" className="mega-x" onClick={() => setMega(false)} aria-label="Close menu"><X size={20} /></button>
            </div>
            <div className="mega-body">
              <div className="mega-side">
                {MEGA_CATS.map(c => (
                  <button key={c.id} type="button" className={cat === c.id ? 'on' : ''} onClick={() => setCat(c.id)}>
                    {c.label}
                    <ChevronRight size={16} />
                  </button>
                ))}
                <a href={`${pre}#products`} className="mega-all" onClick={() => setMega(false)}>Explore all products <ArrowRight size={16} /></a>
              </div>
              <div className="mega-main">
                <h3>{MEGA_CATS.find(c => c.id === cat).label}</h3>
                <div className="mega-grid">
                  {megaItems.map(p => {
                    const Icon = p.icon
                    return (
                      <a key={p.id} href={p.url} className="mega-card" style={{ '--c': p.color }} onClick={() => setMega(false)}>
                        <div className="mega-card-head">
                          <span style={{ color: p.color, background: `${p.color}1f` }}><Icon size={26} /></span>
                          <b>{p.name}</b>
                          {p.soon && <em className="nav-soon">Soon</em>}
                        </div>
                        <p>{p.short}</p>
                        <span className="mega-link">{p.soon ? 'Get early access' : 'Try now'} <ChevronRight size={15} /></span>
                      </a>
                    )
                  })}
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.header>
  )
}

