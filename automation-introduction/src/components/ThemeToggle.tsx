"use client";

import { useEffect, useState } from "react";

type Theme = "light" | "dark";

function readTheme(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  document.documentElement.style.colorScheme = theme;
  try {
    localStorage.setItem("automation-intro-theme", theme);
  } catch {
    /* private mode: the choice just won't persist */
  }
  window.dispatchEvent(new Event("themechange"));
}

/** Sun/moon switch. The initial theme is set before paint by the inline
 *  script in app/layout.tsx; this only reads and flips it. */
export function ThemeToggle({ className = "", variant = "default" }: { className?: string; variant?: "default" | "onDark" }) {
  const [theme, setTheme] = useState<Theme | null>(null);

  useEffect(() => {
    setTheme(readTheme());
    const sync = () => setTheme(readTheme());
    window.addEventListener("themechange", sync);
    return () => window.removeEventListener("themechange", sync);
  }, []);

  const next: Theme = theme === "dark" ? "light" : "dark";
  const tone =
    variant === "onDark"
      ? "border-white/15 bg-white/10 text-white hover:bg-white/20"
      : "border-line bg-surface text-fg-2 hover:text-fg hover:bg-hover";

  return (
    <button
      type="button"
      onClick={() => applyTheme(next)}
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
      className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border transition focus:outline-none focus-visible:ring-4 focus-visible:ring-indigo-500/30 ${tone} ${className}`}
    >
      {/* Render both so there is no layout shift before the theme is known. */}
      {theme === "dark" ? (
        <svg className="h-[18px] w-[18px]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8} aria-hidden>
          <circle cx="12" cy="12" r="4" />
          <path strokeLinecap="round" d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
        </svg>
      ) : (
        <svg className="h-[18px] w-[18px]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8} aria-hidden>
          <path strokeLinecap="round" strokeLinejoin="round" d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" />
        </svg>
      )}
    </button>
  );
}
