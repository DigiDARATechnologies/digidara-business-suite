import { Linkedin, Twitter, Instagram, Youtube } from 'lucide-react'
import { BRAND, PRODUCTS } from '../data'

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
            <div className="socials">
              {[Linkedin, Twitter, Instagram, Youtube].map((I, i) => (
                <a key={i} href="#" className="icon-btn" aria-label="social"><I size={17} /></a>
              ))}
            </div>
          </div>
          <div>
            <h4>Products</h4>
            <ul>{PRODUCTS.map(p => <li key={p.id}><a href={p.id === 'crm' ? '/crm' : p.id === 'voice' ? '/voiceai' : p.id === 'chatbot' ? '/automation' : '/#products'}>{p.name}</a></li>)}</ul>
          </div>
          <div>
            <h4>Company</h4>
            <ul>{['About', 'Careers', 'Blog', 'Partners', 'Contact'].map(l => <li key={l}><a href="#">{l}</a></li>)}</ul>
          </div>
          <div>
            <h4>Resources</h4>
            <ul>{['Help center', 'API docs', 'Templates', 'Privacy policy', 'Terms'].map(l => <li key={l}><a href="#">{l}</a></li>)}</ul>
          </div>
        </div>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} {BRAND.name} Technologies. All rights reserved.</span>
          <span>{BRAND.email}</span>
        </div>
      </div>
    </footer>
  )
}
