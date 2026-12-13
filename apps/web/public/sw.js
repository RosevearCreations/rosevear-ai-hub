/* Build 442: offline launcher only. Never persist authenticated pages, API or assets.
 * No background sync, push, offline action queue or private route caching.
 */
const CACHE_VERSION = "rosevear-pwa-static-v442";
const OFFLINE_URL = "/offline.html";
const SAFE_PRECACHE = [OFFLINE_URL, "/manifest.webmanifest", "/icons/rosevear-192.png", "/icons/rosevear-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_VERSION)
      .then((cache) => cache.addAll(SAFE_PRECACHE))
      .then(() => self.skipWaiting()),
  );
});
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys
        .filter((key) => key.startsWith("rosevear-pwa-static-") && key !== CACHE_VERSION)
        .map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});
self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET" || request.mode !== "navigate") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || url.pathname !== "/" || url.search) return;
  event.respondWith(
    fetch(request, { cache: "no-store" }).catch(async () => {
      const cache = await caches.open(CACHE_VERSION);
      return (await cache.match(OFFLINE_URL)) || Response.error();
    }),
  );
});
