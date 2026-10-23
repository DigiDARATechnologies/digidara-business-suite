import { Linkedin, Twitter, Instagram, Youtube } from 'lucide-react'
import { BRAND, PRODUCTS, SOLUTIONS, UPCOMING } from '../data'

const ACADEMY_URL = 'https://digidaraaiacademy.com/'
const PHONE = '+91 95004 06945'

const SOCIALS = [
  { Icon: Linkedin, label: 'LinkedIn', href: 'https://www.linkedin.com/in/senthilrajamarthandan/' },
  { Icon: Twitter, label: 'X (Twitter)', href: 'https://x.com/SenthilRaj16078' },
  { Icon: Instagram, label: 'Instagram', href: 'https://www.instagram.com/digidara.ai/' },
  { Icon: Youtube, label: 'YouTube', href: 'https://www.youtube.com/@SenthilRajamarthandan' },
]

const LEGAL = [['Contact Us', '/contact'], ['Help Centre', '/help'], ['Privacy Policy', '/privacy'], ['Terms of Service', '/terms']]

export default function Footer({ theme }) {
  return (
    <footer className="footer">
      <div className="container">
        <div className="footer-grid">
          <div>
            <a href="/" className="logo">
              <img className="logo-img" src={theme === 'dark' ? '/logo-transparent-dark.png' : '/logo-transparent-light.png'} alt={`${BRAND.name} ${BRAND.suffix}`} />
            </a>
            <p>{BRAND.tagline}. Chatbots, social automation, voice agents and CRM — powered by one AI.</p>
          </div>
          <div>
            <h4>Products</h4>
            <ul>
              {PRODUCTS.map(p => <li key={p.id}><a href={p.url}>{p.name}</a></li>)}
              {UPCOMING.map(p => <li key={p.id}><a href={p.url}>{p.name} <em className="nav-soon">Soon</em></a></li>)}
            </ul>
          </div>
          <div>
            <h4>Solutions</h4>
            <ul>{SOLUTIONS.map(s => <li key={s.id}><a href={`/solutions#${s.id}`}>{s.name.replace('DigiDARA for ', '')}</a></li>)}</ul>
          </div>
          <div>
            <h4>Learn</h4>
            <ul>
              <li><a href={ACADEMY_URL} target="_blank" rel="noopener noreferrer">DigiDARA AI Academy ↗</a></li>
              <li><a href="/help">Help Centre</a></li>
              <li><a href="/#faq">FAQ</a></li>
              <li><a href="/#pricing">Pricing</a></li>
            </ul>
          </div>
          <div>
            <h4>Company</h4>
            <ul>
              <li><a href="/about">About Us</a></li>
              <li><a href="/story">Our Story</a></li>
              <li><a href="/contact">Contact</a></li>
            </ul>
            <h4 style={{ marginTop: 26 }}>Contact Us</h4>
            <ul>
              <li><a href="tel:+919500406945">{PHONE}</a></li>
              <li><a href={`mailto:${BRAND.email}`}>{BRAND.email}</a></li>
            </ul>
          </div>
        </div>

        <div className="footer-center">
          <div className="socials">
            {SOCIALS.map(({ Icon, label, href }) => (
              <a key={label} href={href} className="icon-btn" aria-label={label} target="_blank" rel="noopener noreferrer"><Icon size={17} /></a>
            ))}
          </div>
          <nav className="footer-legal">
            {LEGAL.map(([l, h]) => <a key={l} href={h}>{l}</a>)}
          </nav>
        </div>

        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} {BRAND.name} Technologies. All rights reserved.</span>
          <span>Made with ♥ in Trichy, India</span>
        </div>
      </div>
    </footer>
  )
}
