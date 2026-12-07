/* Khulasa AI upload dashboard — service worker.
   Caches the app shell (page, CSS, JS, icons) so the installed app opens
   fast and works for navigation when the network is flaky.
   API responses (/api/*) are NEVER cached — day data and upload status
   must always be fresh. */
const CACHE_NAME = "khulasa-dashboard-v1";
const SHELL = ["/", "/static/style.css", "/static/app.js", "/static/icon-192.png", "/static/icon-512.png", "/manifest.json"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  // Never cache API calls or non-GET requests.
  if (event.request.method !== "GET" || url.pathname.startsWith("/api/")) {
    return;
  }
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        // Cache a fresh copy of shell assets for offline opens.
        if (response.ok && (url.pathname === "/" || url.pathname.startsWith("/static/") || url.pathname === "/manifest.json")) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy)).catch(() => {});
        }
        return response;
      })
      .catch(() => caches.match(event.request))
  );
});
