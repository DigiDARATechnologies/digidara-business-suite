import { fontFamily } from "tailwindcss/defaultTheme";

/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,jsx,ts,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "Plus Jakarta Sans", ...fontFamily.sans],
        heading: ["Plus Jakarta Sans", "Inter", ...fontFamily.sans],
      },
      colors: {
        brand: {
          primary: "var(--purple-600)",
          secondary: "var(--purple-500)",
          accent: "var(--purple-100)",
          success: "var(--success)",
          warning: "var(--pending)",
          danger: "var(--danger)",
          bg: "var(--purple-50)",
          card: "var(--color-brand-card)",
        },
      },
      boxShadow: {
        card: "var(--shadow-card)",
        "card-hover": "var(--shadow-card-hover)",
        float: "0 20px 40px -8px rgba(0,0,0,0.1)",
        button: "var(--shadow-button)",
        glass: "0 8px 32px 0 rgba(31, 38, 135, 0.05)",
        focus: "var(--shadow-focus)",
      },
      animation: {
        "fade-in": "fade-in 0.4s cubic-bezier(0.16, 1, 0.3, 1)",
        "slide-up": "slide-up 0.5s cubic-bezier(0.16, 1, 0.3, 1)",
        "scale-in": "scale-in 0.3s cubic-bezier(0.16, 1, 0.3, 1)",
        "pulse-soft": "pulse-soft 2.5s ease-in-out infinite",
        "gradient-rotate": "gradient-rotate 8s ease-in-out infinite",
      },
      keyframes: {
        "fade-in": {
          "from": { opacity: "0" },
          "to": { opacity: "1" },
        },
        "slide-up": {
          "from": { opacity: "0", transform: "translateY(16px)" },
          "to": { opacity: "1", transform: "translateY(0)" },
        },
        "scale-in": {
          "from": { opacity: "0", transform: "scale(0.96)" },
          "to": { opacity: "1", transform: "scale(1)" },
        },
        "pulse-soft": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.8" },
        },
        "gradient-rotate": {
          "0%": { "background-position": "0% 50%" },
          "50%": { "background-position": "100% 50%" },
          "100%": { "background-position": "0% 50%" },
        },
      },
      // Add custom animation utilities
      utilities: {
        'animate-gradient-rotate': {
          'animation': 'gradient-rotate 8s ease-in-out infinite',
        },
      },
    },
  },
  plugins: [
    require('@tailwindcss/forms'),
    require('@tailwindcss/typography'),
  ],
};
