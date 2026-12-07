import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath } from 'node:url'

// The landing page: what a visitor who isn't logged in sees at the main address,
// online. It shares the Studio's packages (this folder's node_modules) but is its
// own page: FastAPI serves the built files at /landing and its index.html at /.
// `npm run dev:landing` to work on it, `npm run build:landing` to update it.
export default defineConfig({
  root: fileURLToPath(new URL('./landing', import.meta.url)),
  base: '/landing/',
  plugins: [react(), tailwindcss()],
  build: {
    outDir: fileURLToPath(new URL('../backend/static/landing', import.meta.url)),
    emptyOutDir: true,
  },
  server: { port: 5174 },
})
