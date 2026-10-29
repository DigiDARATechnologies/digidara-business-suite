import { Instagram, Linkedin, Twitter, Youtube } from "lucide-react";
import { BRAND, PRODUCTS, SOLUTIONS, UPCOMING } from "../src/data.js";
import "./suite-footer.css";

// Same footer as BizDARA Automation (product/web-chatbot MarketingFooter) and the main site.
const SITE = typeof window !== "undefined" && window.location.hostname === "localhost" ? "http://localhost:5173" : "";
const abs = (u) => (u.startsWith("/") ? `${SITE}${u}` : u);
const ACADEMY_URL = "https://digidaraaiacademy.com/";
const PHONE = "+91 95004 06945";
const SOCIALS = [
  { Icon: Linkedin, label: "LinkedIn", href: "https://www.linkedin.com/in/senthilrajamarthandan/" },
  { Icon: Twitter, label: "X (Twitter)", href: "https://x.com/SenthilRaj16078" },
  { Icon: Instagram, label: "Instagram", href: "https://www.instagram.com/digidara.ai/" },
  { Icon: Youtube, label: "YouTube", href: "https://www.youtube.com/@SenthilRajamarthandan" },
];
const LEGAL = [["Contact Us", "/contact"], ["Help Centre", "/help"], ["Privacy Policy", "/privacy"], ["Terms of Service", "/terms"]];

export default function SuiteFooter({ logo }) {
  return (
    <footer className="bzf">
      <div className="bzf-wrap">
        <div className="bzf-grid">
          <div>
            <a href={abs("/")} aria-label="BizDARA home"><img className="bzf-logo" src={logo} alt="BizDARA" /></a>
            <p>{BRAND.tagline}. Chatbots, social automation, voice agents and CRM — powered by one AI.</p>
          </div>
          <div>
            <h4>Products</h4>
            <ul>
              {PRODUCTS.map((p) => <li key={p.id}><a href={abs(p.url)}>{p.name}</a></li>)}
              {UPCOMING.map((p) => <li key={p.id}><a href={abs(p.url)}>{p.name}<em className="bzf-soon">Soon</em></a></li>)}
            </ul>
          </div>
          <div>
            <h4>Solutions</h4>
            <ul>{SOLUTIONS.map((s) => <li key={s.id}><a href={abs(`/solutions#${s.id}`)}>{s.name.replace("DigiDARA for ", "")}</a></li>)}</ul>
          </div>
          <div>
            <h4>Learn</h4>
            <ul>
              <li><a href={ACADEMY_URL} target="_blank" rel="noopener noreferrer">DigiDARA AI Academy ↗</a></li>
              <li><a href={abs("/help")}>Help Centre</a></li>
              <li><a href={abs("/#faq")}>FAQ</a></li>
              <li><a href={abs("/#pricing")}>Pricing</a></li>
            </ul>
          </div>
          <div>
            <h4>Company</h4>
            <ul>
              <li><a href={abs("/about")}>About Us</a></li>
              <li><a href={abs("/story")}>Our Story</a></li>
              <li><a href={abs("/contact")}>Contact</a></li>
            </ul>
            <h4 style={{ marginTop: 26 }}>Contact Us</h4>
            <ul>
              <li><a href="tel:+919500406945">{PHONE}</a></li>
              <li><a href={`mailto:${BRAND.email}`}>{BRAND.email}</a></li>
            </ul>
          </div>
        </div>
        <div className="bzf-center">
          <div className="bzf-socials">
            {SOCIALS.map(({ Icon, label, href }) => (
              <a key={label} href={href} aria-label={label} target="_blank" rel="noopener noreferrer"><Icon size={17} /></a>
            ))}
          </div>
          <nav className="bzf-legal" aria-label="Legal">
            {LEGAL.map(([l, h]) => <a key={l} href={abs(h)}>{l}</a>)}
          </nav>
        </div>
        <div className="bzf-bottom">
          <span>© {new Date().getFullYear()} DigiDARA Technologies. All rights reserved.</span>
          <span>Made with ♥ in Trichy, India</span>
        </div>
      </div>
    </footer>
  );
}
