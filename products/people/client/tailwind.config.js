/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class", ".midnight"],
  content: [
    "./client/index.html",
    "./client/src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        surface: {
          DEFAULT: 'var(--bg-main)',
          card: 'var(--bg-card)',
          secondary: 'var(--bg-secondary)',
          hover: 'var(--bg-hover)',
          subtle: 'var(--bg-subtle)',
          elevated: 'var(--bg-elevated)',
        },
        card: {
          DEFAULT: 'var(--bg-card)',
          foreground: 'var(--text-primary)',
        },
        border: {
          DEFAULT: 'var(--border)',
          hover: 'var(--border-hover)',
          subtle: 'var(--border-subtle)',
          input: 'var(--border-input)',
        },
        text: {
          primary: 'var(--text-primary)',
          secondary: 'var(--text-secondary)',
          muted: 'var(--text-muted)',
          heading: 'var(--heading)',
        },
        primary: {
          DEFAULT: 'var(--primary)',
          hover: 'var(--primary-hover)',
          subtle: 'var(--primary-subtle)',
          foreground: 'var(--primary-foreground)',
        },
        accent: {
          DEFAULT: 'var(--accent)',
          foreground: 'var(--accent-foreground)',
        },
        brand: {
          teal: 'var(--brand-teal)',
          'teal-hover': 'var(--brand-teal-hover)',
          'teal-subtle': 'var(--brand-teal-subtle)',
          indigo: 'var(--brand-indigo)',
          coral: 'var(--brand-coral)',
          'coral-hover': 'var(--brand-coral-hover)',
          'coral-subtle': 'var(--brand-coral-subtle)',
        },
        status: {
          success: 'var(--success)',
          'success-subtle': 'var(--success-subtle)',
          'success-fg': 'var(--success-foreground)',
          warning: 'var(--warning)',
          'warning-subtle': 'var(--warning-subtle)',
          'warning-fg': 'var(--warning-foreground)',
          danger: 'var(--danger)',
          'danger-subtle': 'var(--danger-subtle)',
          'danger-fg': 'var(--danger-foreground)',
          info: 'var(--info)',
          'info-subtle': 'var(--info-subtle)',
          'info-fg': 'var(--info-foreground)',
        },
        sidebar: {
          bg: 'var(--sidebar-bg)',
          text: 'var(--sidebar-text)',
          muted: 'var(--sidebar-text-muted)',
          active: 'var(--sidebar-active-bg)',
          'active-text': 'var(--sidebar-active-text)',
          hover: 'var(--sidebar-hover-bg)',
          border: 'var(--sidebar-border)',
        },
      },
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'Roboto', 'sans-serif'],
        heading: ['Outfit', 'Inter', '-apple-system', 'sans-serif'],
        display: ['Outfit', 'Inter', '-apple-system', 'sans-serif'],
      },
      borderRadius: {
        xs: 'var(--radius-xs)',
        sm: 'var(--radius-sm)',
        md: 'var(--radius-md)',
        lg: 'var(--radius-lg)',
        xl: 'var(--radius-xl)',
        full: 'var(--radius-full)',
      },
      boxShadow: {
        xs: 'var(--shadow-xs)',
        sm: 'var(--shadow-sm)',
        md: 'var(--shadow-md)',
        lg: 'var(--shadow-lg)',
        glow: 'var(--shadow-glow)',
      },
      animation: {
        'float': 'float 6s ease-in-out infinite',
        'bounce-slow': 'bounce-slow 3s infinite',
        'fade-up': 'fade-up 0.35s cubic-bezier(0.16, 1, 0.3, 1) both',
        'shimmer': 'shimmer 2.5s linear infinite',
        'pulse-glow': 'pulse-glow 3s ease-in-out infinite',
        'gradient-x': 'gradient-x 8s ease infinite',
      },
      keyframes: {
        float: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-14px)' },
        },
        'bounce-slow': {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-8px)' },
        },
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(10px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        shimmer: {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
        'pulse-glow': {
          '0%, 100%': { boxShadow: '0 0 0 0 rgba(13, 148, 136, 0.25)' },
          '50%': { boxShadow: '0 0 0 8px rgba(13, 148, 136, 0)' },
        },
        'gradient-x': {
          '0%, 100%': { backgroundPosition: '0% 50%' },
          '50%': { backgroundPosition: '100% 50%' },
        },
      }
    },
  },
  plugins: [],
}
