// Transpiles the app's JSX in the browser using Babel, so it can run without a build step.
// If you edit this file, browsers pick up the new version on the next visit
// (or call `await window.serviceWorkerRegistration.unregister()` in the browser).

// Babel is vendored and pinned (see scripts/vendor-deps.sh). Do NOT load it from a CDN
// without a version: Babel 8 changed the default JSX runtime and broke the app.
importScripts('./vendor/babel.min.js')

const BABEL_OPTIONS = {
  // 'classic' emits React.createElement(...) which works with the global UMD React.
  // ('automatic' would emit `import ... from "react/jsx-runtime"`, which browsers can't resolve.)
  presets: [['react', { runtime: 'classic' }]],
}

// Only the app's own sources are transpiled. Vendored libraries are served untouched.
const APP_SRC_DIR = new URL('./js/', self.location).pathname

self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()))
// A page that was loaded without the service worker (e.g. after a hard reload) asks to be claimed.
self.addEventListener('message', (e) => {
  if (e.data === 'claim') {
    e.waitUntil(self.clients.claim())
  }
})

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url)
  if (
    e.request.method === 'GET' &&
    url.origin === self.location.origin &&
    url.pathname.startsWith(APP_SRC_DIR) &&
    url.pathname.endsWith('.js')
  ) {
    e.respondWith(transpile(e.request, url))
  }
})

// propagate the cache-busting version param to imported modules
const addVersionToImports = (code, version) =>
  code.replace(
    /(\bfrom\s*|\bimport\s*\(?\s*)(['"])(\.{1,2}\/[^'"?]+\.js)\2/g,
    (_, prefix, quote, path) =>
      `${prefix}${quote}${path}?cryptic-version=${encodeURIComponent(version)}${quote}`,
  )

async function transpile(request, url) {
  const response = await fetch(request)
  if (response.status !== 200) {
    return response
  }
  const source = await response.text()
  let code
  try {
    code = Babel.transform(source, {
      ...BABEL_OPTIONS,
      filename: url.pathname,
    }).code
  } catch (err) {
    console.error(err)
    code = `throw new SyntaxError(${JSON.stringify(
      `Babel failed to transpile ${url.pathname}: ${err.message}`,
    )})`
  }
  const version = url.searchParams.get('cryptic-version')
  if (version) {
    code = addVersionToImports(code, version)
  }
  const headers = new Headers(response.headers)
  headers.set('Content-Type', 'text/javascript; charset=utf-8')
  headers.delete('Content-Length')
  headers.delete('Content-Encoding')
  return new Response(code, {
    status: response.status,
    statusText: response.statusText,
    headers,
  })
}
