import { Mail, Phone, MapPin, Linkedin, Twitter, Instagram, Youtube } from 'lucide-react'
import PageShell from './PageShell'
import { BRAND } from '../data'

const PHONE = '+91 95004 06945'
const PHONE_HREF = 'tel:+919500406945'

const SOCIALS = [
  { Icon: Linkedin, label: 'LinkedIn', href: 'https://www.linkedin.com/in/senthilrajamarthandan/' },
  { Icon: Twitter, label: 'X (Twitter)', href: 'https://x.com/SenthilRaj16078' },
  { Icon: Instagram, label: 'Instagram', href: 'https://www.instagram.com/digidara.ai/' },
  { Icon: Youtube, label: 'YouTube', href: 'https://www.youtube.com/@SenthilRajamarthandan' },
]

export default function Contact() {
  return (
    <PageShell
      eyebrow="Contact us"
      title={<>We'd love to <span className="grad-text">hear from you</span></>}
      subtitle="Questions, ideas or a business you want to grow with AI — write or call and a real person will get back to you."
    >
      <div className="ct-simple">
        <a href={`mailto:${BRAND.email}`} className="ct-item ct-wide">
          <span><Mail size={20} /></span>
          <div><small>Email us</small><b>{BRAND.email}</b></div>
        </a>
        <a href={PHONE_HREF} className="ct-item">
          <span><Phone size={20} /></span>
          <div><small>Call us</small><b>{PHONE}</b></div>
        </a>
        <div className="ct-item">
          <span><MapPin size={20} /></span>
          <div><small>Based in</small><b>Trichy, Tamil Nadu, India</b></div>
        </div>
        <div className="ct-item" style={{ flexDirection: 'column', alignItems: 'flex-start' }}>
          <small>Follow our journey</small>
          <div className="socials">
            {SOCIALS.map(({ Icon, label, href }) => (
              <a key={label} href={href} className="icon-btn" aria-label={label} target="_blank" rel="noopener noreferrer"><Icon size={17} /></a>
            ))}
          </div>
        </div>
      </div>
    </PageShell>
  )
}
