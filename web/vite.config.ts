// vite.config.ts: builds the UI — in development it proxies /api and /mcp to the development server on 8766 (the real tool
// keeps 8765); after the build the server serves it itself
import { readFileSync } from 'node:fs'

import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const product = JSON.parse(readFileSync(new URL('./src/lib/product.json', import.meta.url), 'utf-8')) as { first: string; second: string }

export default defineConfig({
  // the page's title is the product's name from src/lib/product.json, written into index.html before the script runs
  plugins: [react(), { name: 'product-title', transformIndexHtml: (html) => html.replace('%PRODUCT_NAME%', product.first + product.second) }],
  server: {
    port: 5180,
    // "Connect an agent" imports the plugin's own files: the development server serves them beside web/
    fs: { allow: ['.', '../plugin', '../.claude-plugin'] },
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8766',
        // the server refuses a cookie write whose Origin names another host than its Host header (deps.py, CSRF), and
        // this proxy would otherwise put its target's address in Host: the page's own host goes back in
        configure: (proxy) => proxy.on('proxyReq', (proxyReq, req) => {
          if (req.headers.host) proxyReq.setHeader('host', req.headers.host)
        }),
      },
      // "Connect an agent" writes the page's address, so an agent set up from it in development reaches the door here
      '/mcp': 'http://127.0.0.1:8766',
    },
  },
  // the libraries are built apart from the tool's own code: they change only when updated, so a browser keeps them
  // across the tool's updates. The tool's own code is one file on purpose: the browser keeps it after the first visit,
  // and splitting it by page would leave a tab open across an update asking for a file that is gone. The warning's
  // limit, in kB, sits above that file, so Vite warns only when it grows well past the size it was set for
  build: {
    chunkSizeWarningLimit: 1000,
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            { name: 'react', test: /node_modules[\\/](react|react-dom|react-router|react-router-dom|scheduler)[\\/]/ },
            { name: 'react-aria', test: /node_modules[\\/](react-aria|react-aria-components|react-stately|@react-aria|@react-stately|@react-types|@internationalized|@swc)[\\/]/ },
            { name: 'vendor', test: /node_modules[\\/]/ },
          ],
        },
      },
    },
  },
  // the style files are read as text by the style guards (toneStyles.test.ts, tokens.test.ts) — without this, vitest
  // replaces every CSS file with an empty one. The timeout is there to catch a hang, not a slow test: under a full
  // parallel run a page test that clicks through a form takes 3 to 5 s on the
  // owner's machine, so the default 5 s failed one test or another at random. `src/test/setup.ts` gives Testing Library's
  // `findBy` and `waitFor` the same 5 s in place of their 1 s. The test timeout is 60 s: the tickets board's
  // filters test takes 8 s alone and passed 20 s once in a full run.
  // The clock of the suite is Amman's on any machine: an automatic zone follows the browser, and the fixtures' person is
  // in Amman, so another zone would send a write no test stubs.
  test: { env: { TZ: 'Asia/Amman' }, environment: 'jsdom', globals: true, css: { include: /styles\/.*\.css/ }, testTimeout: 60_000, setupFiles: ['src/test/setup.ts'] },
})
