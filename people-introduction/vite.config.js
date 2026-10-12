import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from 'tailwindcss'
import autoprefixer from 'autoprefixer'
import config from './tailwind.config.js'
import { fileURLToPath } from 'node:url'
// People's own public home page (product/people client/src/pages/home.tsx), copied; wouter links resolve to the People app.
export default defineConfig({root:fileURLToPath(new URL('.',import.meta.url)),base:'/people/',plugins:[react()],resolve:{alias:{'@':fileURLToPath(new URL('./src',import.meta.url)),'wouter':fileURLToPath(new URL('./src/shims/wouter.tsx',import.meta.url))}},css:{postcss:{plugins:[tailwindcss(config),autoprefixer()]}},build:{outDir:fileURLToPath(new URL('../dist/people',import.meta.url)),emptyOutDir:true}})
