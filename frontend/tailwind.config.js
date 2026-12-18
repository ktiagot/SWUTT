/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/**/*.{html,ts}"],
  safelist: [
    'tooltip-top',
    'tooltip-bottom',
    'tooltip-left',
    'tooltip-right',
  ],
  theme: {
    extend: {
      fontFamily: {
        heading: ['"Barlow Condensed"', 'Barlow', 'sans-serif'],
        body: ['Barlow', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        DEFAULT: '3px',
        md: '3px',
        lg: '4px',
        xl: '6px',
      },
      colors: {
        // SWU aspects
        vigilance: '#3b82f6',
        command: '#22c55e',
        aggression: '#ef4444',
        cunning: '#eab308',
        heroism: '#f0f0f0',
        villainy: '#1a1a2e',
        // Cantina palette
        brass: '#c49a45',
        steel: '#6d8a96',
        'cantina-dark': '#141311',
      },
      animation: {
        flipToHeads: 'flipToHeads 1.5s forwards',
        flipToTails: 'flipToTails 1.5s forwards',
      },
      keyframes: {
        flipToHeads: {
          '0%': { transform: 'rotateX(0deg)' },
          '100%': { transform: 'rotateX(1800deg)' },
        },
        flipToTails: {
          '0%': { transform: 'rotateX(0deg)' },
          '100%': { transform: 'rotateX(1980deg)' },
        },
      },
    },
  },
  plugins: [
    require('daisyui')
  ],
  daisyui: {
    themes: [
      {
        cantina: {
          "primary": "#c49a45",
          "primary-content": "#17130a",
          "secondary": "#6d8a96",
          "secondary-content": "#0f1416",
          "accent": "#c49a45",
          "neutral": "#242119",
          "base-100": "#141311",
          "base-200": "#1b1916",
          "base-300": "#242119",
          "base-content": "#e9e4d8",
          "info": "#6d8a96",
          "success": "#6f9a5a",
          "warning": "#c49a45",
          "error": "#b5503f",
          "--rounded-box": "4px",
          "--rounded-btn": "3px",
          "--rounded-badge": "3px",
          "--animation-btn": "0",
          "--btn-focus-scale": "1",
        },
      },
    ],
  },
}
