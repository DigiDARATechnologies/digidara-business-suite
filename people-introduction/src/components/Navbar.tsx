import { Link, useLocation } from "wouter";
import { Button } from "@/components/ui/button";
import { Phone } from "lucide-react";

export default function Navbar() {
  const [location, setLocation] = useLocation();

  const scrollToContact = () => {
    if (location !== "/") {
      setLocation("/#contact-section");
      return;
    }
    const el = document.getElementById("contact-section");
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
    <nav className="future-public-nav fixed top-0 left-0 right-0 z-50 bg-white/90 backdrop-blur-xl border-b border-slate-100 shadow-sm">
      <div className="container mx-auto px-6 h-20 flex items-center justify-between">
        <button type="button" onClick={handleLogoClick} className="flex items-center gap-3 group outline-none">
          <img src={`${import.meta.env.BASE_URL}DD logo.jpg`} alt="DigiDARA" className="h-10 w-auto rounded-lg" />
          <span className="font-black text-2xl text-slate-900 tracking-tight">
            DigiDARA <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-600 to-indigo-600">People</span>
          </span>
        </button>
        <div className="flex items-center gap-2 sm:gap-3">
          <Link href="/employee/login" className="future-login-card inline-flex h-10 items-center justify-center whitespace-nowrap rounded-xl border border-blue-500/20 bg-blue-600 px-3 text-sm font-bold text-white shadow-md transition-all hover:bg-blue-700 hover:shadow-lg sm:px-4">
            Employee <span className="hidden sm:inline">Login</span>
          </Link>
          <Link href="/admin/login" className="future-login-card inline-flex h-10 items-center justify-center whitespace-nowrap rounded-xl border border-blue-500/20 bg-blue-600 px-3 text-sm font-bold text-white shadow-md transition-all hover:bg-blue-700 hover:shadow-lg sm:px-4">
            Admin <span className="hidden sm:inline">Login</span>
          </Link>
          <Button
            onClick={scrollToContact}
            className="hidden md:flex bg-blue-600 hover:bg-blue-700 text-white font-bold px-6 py-2 rounded-xl shadow-md hover:shadow-lg transition-all items-center gap-2"
          >
            <Phone className="w-4 h-4" />
            Contact Us
          </Button>
        </div>
      </div>
    </nav>
  );
}
