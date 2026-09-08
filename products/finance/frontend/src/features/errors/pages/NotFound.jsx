import React from "react";
import { Link } from "react-router-dom";
import { FiHome, FiAlertCircle } from "react-icons/fi";

function NotFound() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-[var(--purple-50)] p-6 animate-fade-in">
      <div className="max-w-md w-full text-center space-y-8">
        
        {/* Animated Icon */}
        <div className="relative flex justify-center items-center w-32 h-32 mx-auto">
          <div className="absolute inset-0 bg-[var(--purple-100)] rounded-full animate-pulse-glow opacity-50"></div>
          <div className="bg-white p-6 rounded-full shadow-float relative z-10">
            <FiAlertCircle className="w-12 h-12 text-[var(--purple-500)]" />
          </div>
        </div>

        <div>
          <h1 className="text-8xl font-extrabold text-slate-900 tracking-tighter mb-4">404</h1>
          <h2 className="text-2xl font-bold text-slate-800 mb-2">Page not found</h2>
          <p className="text-slate-500 font-medium">
            Sorry, we couldn't find the page you're looking for. It might have been moved or deleted.
          </p>
        </div>

        <Link 
          to="/"
          className="inline-flex items-center justify-center gap-2 w-full py-3.5 px-4 bg-gradient-to-r from-[var(--purple-600)] to-[var(--purple-700)] hover:from-[var(--purple-700)] hover:to-[var(--purple-900)] text-white font-bold rounded-xl shadow-md shadow-[var(--purple-600)]/20 transition-all active:scale-[0.98]"
        >
          <FiHome size={20} />
          Return to Dashboard
        </Link>
      </div>
    </div>
  );
}

export default NotFound;
