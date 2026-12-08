import { defineConfig, type ProxyOptions } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath } from 'node:url'
import type { ServerResponse } from 'node:http'

// The landing page: what a visitor who isn't logged in sees at the main address,
// online. It shares the Studio's packages (this folder's node_modules) but is its
// own page: FastAPI serves the built files at /landing and its index.html at /.
// `npm run dev:landing` to work on it, `npm run build:landing` to update it.

// The developer copy has only the landing page. Its links into the platform ("Log
// in", the app's icons) go on to a Static Trace server running on this PC: the
// one-login server (deploy/start_from_pc.ps1, port 8013) unless STATIC_TRACE_URL
// says another.
const server = process.env.STATIC_TRACE_URL || 'http://127.0.0.1:8013'
const platform = ['^/$', '/visualize', '/api', '/sales', '/studio', '/portal', '/c/', '/setup', '/health']

const toServer: ProxyOptions = {
  target: server,
  changeOrigin: true,
  configure: (proxy) => {
    // No server running: say so, instead of an empty error page.
    proxy.on('error', (_err, _req, res) => {
      const out = res as ServerResponse
      if (!('writeHead' in out) || out.headersSent) return
      out.writeHead(502, { 'Content-Type': 'text/html; charset=utf-8' })
      out.end(
        `<!doctype html><meta charset="utf-8"><title>Static Trace isn't running</title>
<body style="font-family:system-ui,sans-serif;max-width:36rem;margin:4rem auto;padding:0 1rem;color:#2C2724;background:#FAF7F2;line-height:1.5">
<h1 style="font-size:1.4rem">This is the landing page's developer copy</h1>
<p>It has only the landing page. Log in and the rest of Static Trace come from the
server at <b>${server}</b>, and nothing is answering there.</p>
<p>Start Static Trace on this PC ("Static Trace (one login, your data)"), then try again.
Or open the server's own address to see the page exactly as visitors will.</p>
<p><a href="/landing/" style="color:#3D6B69">Back to the landing page</a></p></body>`,
      )
    })
  },
}

export default defineConfig({
  root: fileURLToPath(new URL('./landing', import.meta.url)),
  base: '/landing/',
  plugins: [react(), tailwindcss()],
  build: {
    outDir: fileURLToPath(new URL('../backend/static/landing', import.meta.url)),
    emptyOutDir: true,
  },
  server: {
    port: 5174,
    proxy: Object.fromEntries(platform.map((path) => [path, toServer])),
  },
})
