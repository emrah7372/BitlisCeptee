import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  base: '/admin/',
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 3000,
    allowedHosts: true,
    proxy: {
      '/api':    { target: 'http://localhost:8001', changeOrigin: true },
      '/media':  { target: 'http://localhost:8001', changeOrigin: true },
      '/health': { target: 'http://localhost:8001', changeOrigin: true },
      '/ready':  { target: 'http://localhost:8001', changeOrigin: true },
      '/status': { target: 'http://localhost:8001', changeOrigin: true },
    },
  },
})
