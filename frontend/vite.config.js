import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The browser only talks to Vite; Vite forwards /api to Flask, so no CORS setup is needed.
const proxy = { '/api': process.env.API_URL || 'http://127.0.0.1:8000' }

export default defineConfig({
  plugins: [react()],
  server: { proxy },
  preview: { proxy },
})
