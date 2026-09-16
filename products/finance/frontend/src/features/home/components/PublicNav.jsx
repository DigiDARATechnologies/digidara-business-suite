import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { FiArrowUpRight, FiLogIn, FiMenu, FiUserPlus, FiX } from "react-icons/fi";
import Logo from "../../../components/common/Logo";

const links = [
  { label: "Platform", href: "#platform" },
  { label: "Intelligence", href: "#intelligence" },
  { label: "Capabilities", href: "#capabilities" },
  { label: "How It Works", href: "#how-it-works" },
];

export default function PublicNav({ isAuthenticated }) {
  const [isOpen, setIsOpen] = useState(false);
  const dashboardLabel = isAuthenticated ? "Dashboard" : "Open Dashboard";
  const dashboardDestination = isAuthenticated ? "/dashboard" : "/login";

  useEffect(() => {
    const closeOnEscape = (event) => event.key === "Escape" && setIsOpen(false);
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, []);

  return (
    <header className="dd-nav-shell">
      <nav className="dd-nav" aria-label="Main navigation">
        <a className="dd-brand" href="#top" aria-label="DigiDARA AI Finance home">
          <Logo size="h-9" className="rounded-xl" />
          <span><strong>DigiDARA</strong><small>AI Finance</small></span>
        </a>
        <div className="dd-nav-links">{links.map((item) => <a href={item.href} key={item.href}>{item.label}</a>)}</div>
        <div className="dd-nav-actions">
          <Link className="dd-sign-in" to="/login"><FiLogIn aria-hidden="true" /> Login</Link>
          <Link className="dd-nav-sign-up" to="/register"><FiUserPlus aria-hidden="true" /> Sign Up</Link>
          <Link className="dd-nav-launch" to={dashboardDestination}>{dashboardLabel} <FiArrowUpRight aria-hidden="true" /></Link>
        </div>
        <button className="dd-menu-button" type="button" aria-label={isOpen ? "Close navigation menu" : "Open navigation menu"} aria-expanded={isOpen} aria-controls="dd-mobile-menu" onClick={() => setIsOpen((value) => !value)}>{isOpen ? <FiX /> : <FiMenu />}</button>
      </nav>
      {isOpen && <div id="dd-mobile-menu" className="dd-mobile-menu">{links.map((item) => <a href={item.href} key={item.href} onClick={() => setIsOpen(false)}>{item.label}</a>)}<Link to="/login" onClick={() => setIsOpen(false)}><FiLogIn aria-hidden="true" /> Login</Link><Link to="/register" onClick={() => setIsOpen(false)}><FiUserPlus aria-hidden="true" /> Sign Up</Link><Link className="dd-nav-launch" to={dashboardDestination} onClick={() => setIsOpen(false)}>{dashboardLabel} <FiArrowUpRight aria-hidden="true" /></Link></div>}
    </header>
  );
}
