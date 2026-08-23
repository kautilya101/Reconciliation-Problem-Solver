import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // The API lives on 8000; proxying keeps the browser on one origin.
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
