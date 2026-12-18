/** @type {import('tailwindcss').Config} */
// Visual identity "Holonet": cold near-black space, hairline borders and one
// muted hologram-blue accent, after the official starwarsunlimited.com look
// (#05060a background, #1a1c21 surfaces, translucent white lines), toned down.
module.exports = {
  content: ['./src/**/*.{html,ts}'],
  safelist: ['tooltip-top', 'tooltip-bottom', 'tooltip-left', 'tooltip-right'],
  theme: {
    extend: {
      fontFamily: {
        heading: ['"Barlow Condensed"', 'Barlow', 'sans-serif'],
        body: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
      borderRadius: {
        DEFAULT: '2px',
        md: '2px',
        lg: '3px',
        xl: '4px',
      },
      colors: {
        // SWU aspects (card colours, slightly muted)
        vigilance: '#2f7fe0',
        command: '#2eaa5c',
        aggression: '#d9364f',
        cunning: '#e0b23a',
        heroism: '#e8e4d8',
        villainy: '#2a2b31',
        // Holonet palette
        holo: '#5b95dc', // accent: hologram blue
        steel: '#8a94a3', // secondary text, lines, icons
        space: '#07080c', // page background
        hairline: 'rgb(255 255 255 / 0.12)',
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
  plugins: [require('daisyui')],
  daisyui: {
    themes: [
      {
        cantina: {
          primary: '#5b95dc',
          'primary-content': '#04080f',
          secondary: '#8a94a3',
          'secondary-content': '#07080c',
          accent: '#5b95dc',
          'accent-content': '#04080f',
          neutral: '#22252c',
          'neutral-content': '#e4e7ec',
          'base-100': '#07080c',
          'base-200': '#101217',
          'base-300': '#1a1c21',
          'base-content': '#e4e7ec',
          info: '#5b95dc',
          success: '#3fae6b',
          warning: '#d9a441',
          error: '#d9485f',
          '--rounded-box': '3px',
          '--rounded-btn': '2px',
          '--rounded-badge': '2px',
          '--animation-btn': '0',
          '--btn-focus-scale': '1',
          '--border-btn': '1px',
        },
      },
    ],
  },
};
