import { Link, useLocation } from "wouter";
import { Instagram, Globe, ArrowRight } from "lucide-react";
import { motion } from "framer-motion";

const WhatsAppIcon = ({ className }: { className?: string }) => (
  <svg 
    viewBox="0 0 24 24" 
    fill="currentColor" 
    className={className}
    xmlns="http://www.w3.org/2000/svg"
  >
    <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.438 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.414 0 .004 5.412.001 12.046c0 2.121.54 4.191 1.566 6.06L0 24l6.094-1.6c1.81.986 3.847 1.507 5.922 1.508h.005c6.636 0 12.045-5.412 12.048-12.047a11.802 11.802 0 00-3.48-8.498z"/>
  </svg>
);

export default function Footer() {
  const [location, setLocation] = useLocation();

  const scrollToContact = () => {
    if (location !== "/") {
      setLocation("/#contact-section");
      return;
    }
    const el = document.getElementById("contact-section");
    if (el) {
      el.scrollIntoView({ behavior: "smooth" });
    }
  };

  return (
    <footer className="relative bg-slate-950 text-white overflow-hidden">
      {/* Decorative Background Glows */}
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-full h-[500px] bg-blue-600/5 blur-[120px] rounded-full pointer-events-none"></div>
      <div className="absolute bottom-0 right-0 w-[400px] h-[400px] bg-indigo-600/5 blur-[100px] rounded-full pointer-events-none"></div>

      <div className="container mx-auto px-6 relative z-10">
        {/* Pre-footer CTA */}
        <div className="py-20 border-b border-white/5">
          <div className="flex flex-col md:flex-row items-center justify-between gap-8 p-12 bg-white/5 rounded-[3rem] border border-white/10 backdrop-blur-sm">
            <div>
              <h3 className="text-3xl md:text-4xl font-black mb-4 tracking-tight">
                Ready to transform your <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-indigo-400">workforce?</span>
              </h3>
              <p className="text-slate-400 text-lg font-medium">Join 500+ companies streamlining their HR operations today.</p>
            </div>
            <button 
              onClick={scrollToContact}
              className="group h-16 px-10 bg-white text-slate-950 rounded-2xl font-black text-lg flex items-center gap-3 transition-all hover:scale-105 active:scale-95 shadow-xl shadow-white/10"
            >
              Get Started Now
              <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
            </button>
          </div>
        </div>

        {/* Main Footer Content */}
        <div className="py-20 grid grid-cols-1 md:grid-cols-4 gap-16">
          <div className="md:col-span-2">
            <Link href="/" className="flex items-center gap-4 mb-8">
              <div className="p-2 bg-white rounded-xl shadow-lg">
                <img src="/DD logo.jpg" alt="DigiDARA" className="h-10 w-auto" />
              </div>
              <span className="font-black text-3xl text-white tracking-tighter">
                DigiDARA <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-indigo-400 uppercase text-2xl tracking-widest">People</span>
              </span>
            </Link>
            <p className="text-slate-400 max-w-lg leading-relaxed text-xl mb-10 font-medium">
              The unified workforce intelligence platform. Merging biometric precision with automated personnel tracking and payroll automation.
            </p>
            <div className="flex flex-wrap gap-4 mb-10">
              <span className="inline-flex items-center gap-2 text-sm font-bold text-slate-300 bg-white/5 px-5 py-2.5 rounded-2xl border border-white/10 backdrop-blur-md">
                📍 Trichy, Tamil Nadu
              </span>
              <span className="inline-flex items-center gap-2 text-sm font-bold text-slate-300 bg-white/5 px-5 py-2.5 rounded-2xl border border-white/10 backdrop-blur-md">
                📧 support@digidaratechnologies.com
              </span>
            </div>
          </div>

          <div className="space-y-8">
            <h4 className="font-black text-sm text-slate-500 uppercase tracking-[0.3em]">Quick Links</h4>
            <ul className="space-y-5 text-slate-300">
              <li>
                <button onClick={scrollToContact} className="text-lg font-bold hover:text-blue-400 transition-colors">Contact Support</button>
              </li>
              <li>
                <Link href="/privacy" className="text-lg font-bold hover:text-blue-400 transition-colors">Privacy & Data</Link>
              </li>
              <li>
                <Link href="/terms" className="text-lg font-bold hover:text-blue-400 transition-colors">Terms of Service</Link>
              </li>
            </ul>
          </div>

          <div className="space-y-8">
            <h4 className="font-black text-sm text-slate-500 uppercase tracking-[0.3em]">Stay Connected</h4>
            <div className="flex gap-4">
              <a 
                href="https://wa.me/919500406945" 
                target="_blank" 
                rel="noopener noreferrer"
                className="w-14 h-14 rounded-2xl bg-white/5 border border-white/10 flex items-center justify-center text-slate-300 hover:bg-green-500 hover:text-white hover:border-green-500 transition-all hover:-translate-y-1 shadow-lg"
              >
                <WhatsAppIcon className="w-6 h-6" />
              </a>
              <a 
                href="https://www.instagram.com/digidara_technologies" 
                target="_blank" 
                rel="noopener noreferrer"
                className="w-14 h-14 rounded-2xl bg-white/5 border border-white/10 flex items-center justify-center text-slate-300 hover:bg-pink-600 hover:text-white hover:border-pink-600 transition-all hover:-translate-y-1 shadow-lg"
              >
                <Instagram className="w-6 h-6" />
              </a>
              <a 
                href="https://digidaratechnologies.com" 
                target="_blank" 
                rel="noopener noreferrer"
                className="w-14 h-14 rounded-2xl bg-white/5 border border-white/10 flex items-center justify-center text-slate-300 hover:bg-blue-600 hover:text-white hover:border-blue-600 transition-all hover:-translate-y-1 shadow-lg"
              >
                <Globe className="w-6 h-6" />
              </a>
            </div>
          </div>
        </div>

        {/* Bottom Bar */}
        <div className="py-10 border-t border-white/5 flex flex-col md:flex-row justify-between items-center gap-6">
          <div className="flex items-center gap-6 text-slate-500 text-sm font-bold">
            <span>© {new Date().getFullYear()} DigiDARA Technologies</span>
            <span className="w-1 h-1 bg-slate-800 rounded-full"></span>
            <span>All rights reserved.</span>
          </div>
          <div className="flex items-center gap-2 px-6 py-2 bg-white/5 rounded-full border border-white/10">
            <span className="text-slate-400 text-sm font-black tracking-widest uppercase">Made in Trichy</span>
            <span className="animate-pulse">❤️</span>
          </div>
        </div>
      </div>
    </footer>
  );
}
