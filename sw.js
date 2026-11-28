// Service worker sederhana untuk cache aset statis (model MediaPipe ~26MB).
// v4: menyertakan aset halaman admin dan memperbaiki cleanup cache agar
// tidak menghapus cache aktif (nama cache dibandingkan dengan CACHE_NAME,
// bukan dengan daftar URL precache). Fetch tetap network-first untuk HTML/JS.
const CACHE_NAME = "hvm-static-v4";
const PRECACHE = [
  "/",
  "/index.html",
  "/admin",
  "/frontend/styles.css",
  "/frontend/ui.js",
  "/frontend/admin.js",
  "/frontend/dist/vision/pipeline.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return cacheNames.filter((name) => {
        return name.startsWith("hvm-") && name !== CACHE_NAME;
      });
    }).then((staleCacheNames) => {
      return Promise.all(staleCacheNames.map((cache) => caches.delete(cache)));
    })
  );
  self.clients.claim();
});

// Network-first for HTML/JS/CSS: cache response untuk pengulangan cepat,
self.addEventListener("fetch", (event) => {
  // Hindari cache untuk request yang memerlukan autentikasi/body
  if (event.request.method !== 'GET') {
    return;
  }
  // Network-first strategy: fetch from network, fallback ke cache
  event.respondWith(
    fetch(event.request).then((response) => {
      // Clone response karena bisa dibaca sekali
      const responseClone = response.clone();
      caches.open(CACHE_NAME).then((cache) => {
        cache.put(event.request, responseClone).catch(() => {});
      });
      return response;
    }).catch(() => {
      // Fallback ke cache jika network gagal
      return caches.match(event.request);
    })
  );
});