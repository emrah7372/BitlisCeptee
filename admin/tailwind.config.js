/** @type {import('tailwindcss').Config} */
//
// Palette mirrors the mobile app's "Van Gölü" tokens (core/theme.dart) so the
// admin surface feels like the same product. Keys intentionally match what
// Tailwind expects (50..900) — components below consume these via
// `bg-brand-600`, `text-accent-700`, `bg-surface`, etc.
//
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // Teal — "Van Gölü derin"
        brand: {
          50:  '#E3EEEE',  // primarySoft
          100: '#C7DDDE',
          200: '#9EC5C7',
          300: '#6FA7AA',
          400: '#3F898D',
          500: '#1F6F73',  // primary
          600: '#1F6F73',  // alias so btn-primary stays on the real teal
          700: '#175A5D',
          800: '#0F4E52',  // primaryDeep
          900: '#0A3739',
        },
        // Bal / toprak — sunset accents
        accent: {
          50:  '#F5E5CE',  // accentSoft
          100: '#EFD2AA',
          200: '#E6B881',
          300: '#D89A55',
          400: '#C77F32', // accent
          500: '#B06D24',
          600: '#9C5E1E',  // accentDeep
          700: '#7E4B15',
          800: '#5F380F',
          900: '#40260A',
        },
        // Parşömen / taş surface
        surface: {
          DEFAULT: '#F5EDE0',
          deep:    '#EADFCB',
          card:    '#FBF7EF',
          border:  '#E5DCCB',
          divider: '#EFE6D4',
        },
        // Metin
        ink: {
          DEFAULT: '#1A2332',
          soft:    '#5E6A7A',
          muted:   '#94A0AF',
        },
        success: { DEFAULT: '#2E7D32', soft: '#DFF2DF' },
        warning: { DEFAULT: '#E8A04E', soft: '#FBEBD2' },
        danger:  { DEFAULT: '#B84A4A', soft: '#F5D9D9' },
      },
      fontFamily: {
        sans:    ['Inter', 'system-ui', 'sans-serif'],
        display: ['Fraunces', 'Georgia', 'serif'],
      },
      boxShadow: {
        soft:   '0 6px 18px -6px rgba(26,35,50,0.09)',
        medium: '0 10px 28px -8px rgba(26,35,50,0.14)',
        glow:   '0 10px 24px -8px rgba(31,111,115,0.32)',
      },
      backgroundImage: {
        'lake-gradient':   'linear-gradient(135deg, #1F6F73 0%, #0F4E52 100%)',
        'sunset-gradient': 'linear-gradient(135deg, #C77F32 0%, #9C5E1E 100%)',
        'dawn-gradient':   'linear-gradient(135deg, #F5EDE0 0%, #EADFCB 100%)',
      },
    },
  },
  plugins: [],
}
