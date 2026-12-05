import { defineConfig } from 'vite'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [tailwindcss()],
  build: {rollupOptions:{input:{home:'index.html',app:'app.html'}}},
  server: { port: 5173, strictPort: true },
})

