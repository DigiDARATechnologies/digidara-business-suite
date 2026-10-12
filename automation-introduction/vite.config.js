import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from 'tailwindcss'
import autoprefixer from 'autoprefixer'
import config from './tailwind.config.js'
import { fileURLToPath } from 'node:url'
export default defineConfig({root:fileURLToPath(new URL('.',import.meta.url)),base:'/automation/',plugins:[react()],css:{postcss:{plugins:[tailwindcss(config),autoprefixer()]}},build:{outDir:fileURLToPath(new URL('../dist/automation',import.meta.url)),emptyOutDir:true}})
