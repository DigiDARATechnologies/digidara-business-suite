import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { fileURLToPath } from 'node:url';
// Finance's own public home page (product/finance features/home + its index.css, Tailwind v4),
// built with its own dependencies because the rest of Business-landing uses Tailwind 3.
// react-router links resolve to the Finance app.
export default defineConfig({
  root: fileURLToPath(new URL('.', import.meta.url)),
  base: '/finance/',
  plugins: [react(), tailwindcss()],
  resolve: { alias: { 'react-router-dom': fileURLToPath(new URL('./src/shims/react-router-dom.jsx', import.meta.url)) } },
  build: { outDir: fileURLToPath(new URL('../dist/finance', import.meta.url)), emptyOutDir: true },
});
