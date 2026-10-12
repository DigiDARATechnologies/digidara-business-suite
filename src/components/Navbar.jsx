import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Sun, Moon, Menu, X } from 'lucide-react'
import { BRAND } from '../data'
const CRM_APP_URL = 'https://crm.digidaraaibusiness.com'

const links = [
  ['Products', '#products'],
  ['Demo', '#demo'],
  ['How it works', '#how'],
  ['Pricing', '#pricing'],
  ['FAQ', '#faq'],
]

export default function Navbar({ theme, toggleTheme, isCrmPage = false }) {
  const pageLinks = isCrmPage ? [['Features', '#crm-features'], ['Workflow', '#crm-workflow'], ['Access controls', '#crm-security'], ['Contact', '#crm-support']] : links
  const [scrolled, setScrolled] = useState(false)
  const [open, setOpen] = useState(false)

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
    >
      <div className="container">
        <div className="nav-inner">
          <a href="/" className="logo">
            <img className="logo-img" src={theme === 'dark' ? '/logo-transparent-dark.png' : '/logo-transparent-light.png'} alt={`${BRAND.name} ${BRAND.suffix}`} />
          </a>
          <nav className="nav-links">
            {pageLinks.map(([l, h]) => <a key={h} href={h}>{l}</a>)}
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
            <a href={isCrmPage ? `${CRM_APP_URL}/login` : '#pricing'} className="btn btn-primary" style={{ padding: '11px 20px' }}>{isCrmPage ? 'Open CRM' : 'Start free trial'}</a>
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
              {pageLinks.map(([l, h]) => <a key={h} href={h} onClick={() => setOpen(false)}>{l}</a>)}
              <a href={isCrmPage ? `${CRM_APP_URL}/login` : '#pricing'} className="btn btn-primary" onClick={() => setOpen(false)}>{isCrmPage ? 'Open CRM' : 'Start free trial'}</a>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.header>
  )
}

