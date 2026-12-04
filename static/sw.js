// Minimal service worker: makes the site installable and keeps the app shell for flaky connections.
// API calls and videos always go to the network.
const SHELL = "zatlann-shell-v2";
const FILES = ["/", "/static/style.css", "/static/app.js", "/static/editor.js", "/static/editor.css", "/static/NotoSansMyanmar-Regular.ttf"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(FILES)).catch(() => {}).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== SHELL).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return;
  if (u.pathname.startsWith("/api/") || u.pathname.startsWith("/files/") || u.pathname === "/login") return;
  if (FILES.includes(u.pathname)) {
    // network first, fall back to the saved copy when offline
    e.respondWith(fetch(e.request).then((r) => {
      if (r.ok && !r.redirected) { const copy = r.clone(); caches.open(SHELL).then((c) => c.put(e.request, copy)); }
      return r;
    }).catch(() => caches.match(e.request)));
  }
});
