/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: '#0f172a',
          900: '#0f172a',
          800: '#1e293b',
          700: '#334155',
        },
        slate: {
          surface: '#1e293b',
          border: '#334155',
        },
        accent: {
          blue: '#3b82f6',
          teal: '#14b8a6',
          'blue-light': '#60a5fa',
          'teal-light': '#2dd4bf',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
