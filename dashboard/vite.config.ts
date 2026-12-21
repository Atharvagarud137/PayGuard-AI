import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Keep local development and Playwright on the same API path as Vercel.
// Vite forwards the prefix to the local FastAPI process and strips the
// deployment-only prefix before the request reaches FastAPI.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api/backend': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\\/api\\/backend/, ''),
      },
    },
  },
})
