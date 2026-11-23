import { Link, useLocation } from "wouter";
import { Button } from "@/components/ui/button";
import { BizBrand } from "./BizBrand";
import { Shield, ArrowRight, UserRound, Phone } from "lucide-react";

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
    <nav className="fixed top-0 left-0 right-0 z-50 bg-surface-card/95 backdrop-blur-md border-b border-border shadow-xs">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Brand */}
        <button
          type="button"
          onClick={handleLogoClick}
          className="flex items-center gap-3 focus:outline-none"
        >
          <BizBrand />
        </button>

        {/* Desktop Navigation Links */}
        <div className="hidden md:flex items-center gap-7 text-xs font-semibold text-text-secondary">
          <button
            type="button"
            onClick={() => scrollToSection("features")}
            className="hover:text-primary transition-colors"
          >
            Modules
          </button>
          <button
            type="button"
            onClick={() => scrollToSection("security")}
            className="hover:text-primary transition-colors"
          >
            Enterprise Security
          </button>
          <button
            type="button"
            onClick={() => scrollToSection("contact-section")}
            className="hover:text-primary transition-colors"
          >
            Contact
          </button>
        </div>

        {/* CTA Buttons */}
        <div className="flex items-center gap-2.5">
          <Link
            href="/employee/login"
            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-border bg-surface-card px-3.5 text-xs font-semibold text-text-primary shadow-xs hover:bg-surface-secondary hover:border-border-hover transition-colors"
          >
            <UserRound className="h-3.5 w-3.5 text-text-muted" />
            <span className="hidden sm:inline">Employee</span> Portal
          </Link>

          <Link
            href="/admin/login"
            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-primary px-3.5 text-xs font-semibold text-primary-foreground shadow-xs hover:bg-primary-hover transition-all"
          >
            <Shield className="h-3.5 w-3.5" />
            Admin <span className="hidden sm:inline">Sign In</span>
            <ArrowRight className="h-3.5 w-3.5 hidden sm:inline" />
          </Link>
        </div>
      </div>
    </nav>
  );
}
