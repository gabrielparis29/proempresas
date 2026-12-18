import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Proxies /api/v1 to the backend so the browser only ever talks to one origin:
// no CORS setup needed, and the httpOnly refresh cookie works like it will in production.
export default defineConfig({
  // GitHub Pages serves a project site from /<repo-name>/, not /; deploy-pages.yml sets this.
  base: process.env.VITE_BASE_PATH || '/',
  plugins: [react()],
  server: {
    proxy: {
      '/api/v1': 'http://127.0.0.1:8000',
    },
  },
})