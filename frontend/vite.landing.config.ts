import { defineConfig, loadEnv, type Plugin, type ProxyOptions } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath } from 'node:url'
import type { ServerResponse } from 'node:http'
import { readFileSync } from 'node:fs'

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

// The standalone build (`npm run build:landing:standalone`): the page on a host of its
// own (Vercel), apart from the platform. Its two addresses are in landing/.env.standalone:
// LANDING_SITE_URL, where the page is (the link preview needs full addresses), and
// VITE_PLATFORM_URL, where "Log in" goes. It builds into frontend/dist/landing-standalone,
// with the page at / and the icons inside; the server's build above is unchanged.
function standalone(site: string): Plugin {
  const icon = (path: string) => readFileSync(fileURLToPath(new URL(path, import.meta.url)))
  return {
    name: 'landing-standalone',
    transformIndexHtml: (html) =>
      html
        .replaceAll('__ORIGIN__/landing/og.jpg', `${site}/og.jpg`)
        .replaceAll('__ORIGIN__', site)
        .replace('/sales/favicon.png', '/favicon.png')
        .replace('/sales/icons/Icon-180.png', '/icon-180.png'),
    generateBundle() {
      this.emitFile({ type: 'asset', fileName: 'favicon.png', source: icon('../web/favicon.png') })
      this.emitFile({ type: 'asset', fileName: 'icon-180.png', source: icon('../web/icons/Icon-180.png') })
    },
  }
}

export default defineConfig(({ mode }) => {
  const root = fileURLToPath(new URL('./landing', import.meta.url))
  const alone = mode === 'standalone'
  const env = loadEnv(mode, root, '')
  const site = (env.LANDING_SITE_URL ?? '').replace(/\/+$/, '')
  if (alone && (!/^https:\/\//.test(site) || !/^https:\/\//.test(env.VITE_PLATFORM_URL ?? ''))) {
    throw new Error('Set LANDING_SITE_URL and VITE_PLATFORM_URL (https://...) in landing/.env.standalone')
  }
  return {
  root,
  base: alone ? '/' : '/landing/',
  plugins: [react(), tailwindcss(), ...(alone ? [standalone(site)] : [])],
  build: {
    outDir: alone
      ? fileURLToPath(new URL('./dist/landing-standalone', import.meta.url))
      : fileURLToPath(new URL('../backend/static/landing', import.meta.url)),
    emptyOutDir: true,
  },
  server: {
    port: 5174,
    proxy: Object.fromEntries(platform.map((path) => [path, toServer])),
  },
}
})
