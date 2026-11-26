/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Plus Jakarta Sans", "ui-sans-serif", "system-ui", "sans-serif"]
      },
      // Small text sizes follow the global --font-scale knob in globals.css.
      fontSize: {
        xs: ["calc(0.75rem * var(--font-scale))", { lineHeight: "calc(1rem * var(--font-scale))" }],
        sm: ["calc(0.875rem * var(--font-scale))", { lineHeight: "calc(1.25rem * var(--font-scale))" }],
        base: ["calc(1rem * var(--font-scale))", { lineHeight: "calc(1.5rem * var(--font-scale))" }],
        lg: ["calc(1.125rem * var(--font-scale))", { lineHeight: "calc(1.75rem * var(--font-scale))" }]
      },
      boxShadow: {
        soft: "0 12px 35px rgba(15, 23, 42, 0.08)"
      }
    }
  },
  plugins: []
};
