# DigiDARA AI Suite: Landing Page

A modern, animated SaaS landing page built with **React 18 + Vite + Framer Motion**.

## Quick start

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # production build in /dist
npm run preview  # preview the production build
```

Requires Node.js 18+.

## What's inside

| Section | Animations |
|---|---|
| Navbar | Glass blur on scroll, dark/light theme toggle, mobile menu |
| Hero | Rotating channel word, 3D mouse-parallax, orbiting product icons, floating stat cards |
| Integrations | Infinite logo marquee (pauses on hover) |
| Products (6) | 3D tilt cards with a cursor-following glow |
| Live demo | Auto-playing chat per product with typing indicator & tab progress bar |
| How it works | Animated connector line + staggered steps |
| Stats | Count-up numbers on scroll |
| Pricing | Monthly/Yearly toggle with sliding pill & animated prices |
| FAQ | Smooth accordion |
| CTA | Pulsing rings, email capture |
| Global | Scroll progress bar, floating gradient blobs, cursor glow, grid background |

## Customize

- **Brand, products, demo chats, pricing, FAQs**: `src/data.js` (single source of content)
- **Colors / theme**: CSS variables at the top of `src/index.css` (`:root` = dark, `[data-theme='light']` = light)
- **Sign-up form**: wire your API in `src/components/CTA.jsx` (`submit` function)

> Note: pricing figures, stats and demo conversations are placeholders. Replace them with your real numbers before going live.

## Structure

```
src/
  App.jsx            # page composition + theme state
  data.js            # all editable content
  index.css          # design system & responsive styles
  components/        # Navbar, Hero, Products, Showcase, HowItWorks, Stats, Pricing, FAQ, CTA, Footer, Background, Reveal
```

## Deploy

Run `npm run build` and upload `dist/` to Vercel, Netlify, Cloudflare Pages, or any static host.

## Product introduction builds
`npm run build` builds the suite home, then the standalone CRM and Voice AI introductions.
- `/crm` reuses the original deployed CRM `Landing.jsx`, stylesheet and logo in `crm-introduction/`; login/signup links open `https://crm.digidaraaibusiness.com`.
- `/voiceai` reuses the Voice AI landing component in `voiceai-introduction/`.
Deploy all three output folders together. Server active files are under `/www/wwwroot/digidaraaibusiness.com/current`; releases preserve rollback builds.
