import { Link, useLocation } from "wouter";
import { motion } from "framer-motion";
import { BizBrand } from "./BizBrand";
import { Shield, ArrowRight, UserRound } from "lucide-react";

export default function Navbar() {
  const [location, setLocation] = useLocation();

  const scrollToSection = (id: string) => {
    if (location !== "/") {
      setLocation(`/#${id}`);
      return;
    }
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: "smooth" });
  };

  const handleLogoClick = () => {
    if (location === "/") {
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    setLocation("/");
  };

  return (
    <motion.nav
      initial={{ y: -12, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
      className="fixed top-0 left-0 right-0 z-50 bg-surface-card/85 backdrop-blur-xl border-b border-border/80 shadow-xs"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Brand */}
        <button
          type="button"
          onClick={handleLogoClick}
          className="flex items-center gap-3 focus:outline-none group"
        >
          <BizBrand />
        </button>

        {/* Desktop Navigation Links */}
        <div className="hidden md:flex items-center gap-7 text-xs font-semibold text-text-secondary">
          <button
            type="button"
            onClick={() => scrollToSection("features")}
            className="relative py-1 hover:text-primary transition-colors after:content-[''] after:absolute after:left-0 after:bottom-0 after:h-0.5 after:w-0 after:bg-primary after:transition-all after:duration-200 hover:after:w-full"
          >
            Modules
          </button>
          <button
            type="button"
            onClick={() => scrollToSection("security")}
            className="relative py-1 hover:text-primary transition-colors after:content-[''] after:absolute after:left-0 after:bottom-0 after:h-0.5 after:w-0 after:bg-primary after:transition-all after:duration-200 hover:after:w-full"
          >
            Enterprise Security
          </button>
          <button
            type="button"
            onClick={() => scrollToSection("contact-section")}
            className="relative py-1 hover:text-primary transition-colors after:content-[''] after:absolute after:left-0 after:bottom-0 after:h-0.5 after:w-0 after:bg-primary after:transition-all after:duration-200 hover:after:w-full"
          >
            Contact
          </button>
        </div>

        {/* CTA Buttons */}
        <div className="flex items-center gap-2.5">
          <Link
            href="/employee/login"
            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-xl border border-border bg-surface-card px-3.5 text-xs font-semibold text-text-primary shadow-xs hover:bg-surface-secondary hover:border-border-hover hover:-translate-y-0.5 transition-all duration-200"
          >
            <UserRound className="h-3.5 w-3.5 text-text-muted" />
            <span className="hidden sm:inline">Employee</span> Portal
          </Link>

          <Link
            href="/admin/login"
            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-primary to-brand-teal-hover px-4 text-xs font-semibold text-primary-foreground shadow-sm hover:shadow-glow hover:-translate-y-0.5 transition-all duration-200"
          >
            <Shield className="h-3.5 w-3.5" />
            Admin <span className="hidden sm:inline">Sign In</span>
            <ArrowRight className="h-3.5 w-3.5 hidden sm:inline" />
          </Link>
        </div>
      </div>
    </motion.nav>
  );
}
