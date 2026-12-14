import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const api = process.env.API_URL ?? 'http://localhost:8120'
const proxy = { '/api': api, '/desk': api }

// Social previews need an absolute address. Vercel gives the production domain at build time.
const domain = process.env.VERCEL_PROJECT_PRODUCTION_URL
process.env.VITE_SITE_URL ??= domain ? `https://${domain}` : 'http://localhost:5190'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': new URL('./src', import.meta.url).pathname } },
  server: { port: 5190, proxy },
  preview: { port: 5191, proxy },
  test: { include: ['src/**/*.test.ts'] },
})
