import { defineConfig } from 'vite'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  define: process.env.VERCEL ? {'import.meta.env.VITE_API_URL': JSON.stringify('/')} : {},
  plugins: [tailwindcss()],
  build: {rollupOptions:{input:{home:'index.html',app:'app.html'}}},
  server: { port: 5173, strictPort: true },
})

