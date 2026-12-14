/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          plum: '#241A32',
          'plum-light': '#322545',
          'plum-dark': '#181122',
          gold: '#F2D47A',
          'gold-light': '#F8E09B',
          'gold-dark': '#D4B34C',
          cream: '#FAF8F5',
          surface: '#FFFFFF',
          muted: '#6B6275',
          'muted-light': '#9D95A5',
          border: '#E8E3DD',
          'border-dark': '#D5CEC5',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
