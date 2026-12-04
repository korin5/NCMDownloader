/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './templates/search.html',
    './frontend/index.html',
    './frontend/src/**/*.{vue,js,ts}'
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: '#ec4141',
          strong: '#d73535',
          dark: '#ff5c5c'
        },
        app: {
          light: '#f6f7f9',
          dark: '#202124',
          surface: '#ffffff',
          'surface-dark': '#292a2d',
          'surface-2': '#f1f3f5',
          'surface-2-dark': '#35363a',
          'surface-3': '#e6e9ed',
          'surface-3-dark': '#3c4043',
          text: '#1f2329',
          'text-dark': '#e8eaed',
          muted: '#7d8590',
          'muted-dark': '#9aa0a6',
          placeholder: '#a8aeb8',
          'placeholder-dark': '#7a7d81',
          border: '#e7e9ee',
          'border-dark': '#3c4043',
          'border-strong': '#d8dce3',
          'border-strong-dark': '#4a4d52',
          hover: '#f0f2f5',
          'hover-dark': '#2a2b2e'
        },
        quality: {
          gray: '#6c757d',
          'gray-dark': '#5f6670',
          red: '#ec4141',
          'red-dark': '#ff5c5c'
        }
      },
      keyframes: {
        fadeUp: {
          '0%': { opacity: '0', transform: 'translateY(6px)' },
          '100%': { opacity: '1', transform: 'none' }
        }
      },
      animation: {
        'fade-up': 'fadeUp .3s ease both'
      }
    }
  },
  plugins: []
};
