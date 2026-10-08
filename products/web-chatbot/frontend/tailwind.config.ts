import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}"],
  // `dark:` utilities apply under <html data-theme="dark"> (set by the inline
  // script in app/layout.tsx and the ThemeToggle).
  darkMode: ["variant", '&:where([data-theme="dark"], [data-theme="dark"] *)'],
  theme: {
    extend: {
      // Semantic, theme-aware colours. Values live in app/globals.css as CSS
      // variables, so a class like `text-fg` is legible in BOTH themes.
      colors: {
        canvas: "var(--c-canvas)",
        surface: "var(--c-surface)",
        pack: "var(--c-pack)",
        line: "var(--c-line)",
        track: "var(--c-track)",
        hover: "var(--c-hover)",
        fg: "var(--c-fg)",
        "fg-2": "var(--c-fg-2)",
        "fg-3": "var(--c-fg-3)",
      },
      boxShadow: {
        card: "var(--shadow-card)",
      },
    },
  },
  plugins: [],
};

export default config;
