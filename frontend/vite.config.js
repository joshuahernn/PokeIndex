import react from '@vitejs/plugin-react'
import { env } from 'node:process'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': env.POKEINDEX_BACKEND_URL || 'http://127.0.0.1:8000',
    },
  },
})
