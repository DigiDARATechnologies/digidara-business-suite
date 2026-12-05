/** @type {import('tailwindcss').Config} */
const ocean = {
  50: '#EBF1FF', 100: '#D6E1FB', 200: '#B7C8F7', 300: '#8FAAF5', 400: '#6C8FF2',
  500: '#4A7BF0', 600: '#2456E5', 700: '#1C44C2', 800: '#17338F', 900: '#0F1E4D', 950: '#0A1433',
};

export default {
  content: [
    "./client/index.html",
    "./client/src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: { blue: ocean, indigo: ocean },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Inter', 'system-ui', 'sans-serif'],
      },
      animation: {
        'float': 'float 6s ease-in-out infinite',
        'bounce-slow': 'bounce-slow 3s infinite',
      },
      keyframes: {
        float: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-20px)' },
        },
        'bounce-slow': {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-10px)' },
        }
      }
    },
  },
  plugins: [],
}