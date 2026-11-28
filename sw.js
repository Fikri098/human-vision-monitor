// Service worker sederhana untuk cache aset statis (model MediaPipe ~26MB).
// v5: tidak menyimpan response /api/ (termasuk laporan & sesi terautentikasi)
// dan tidak menyimpan response dengan Cache-Control: no-store/private/no-cache.
// v4: menyertakan aset halaman admin dan memperbaiki cleanup cache agar
// tidak menghapus cache aktif (nama cache dibandingkan dengan CACHE_NAME,
// bukan dengan daftar URL precache). Fetch tetap network-first untuk HTML/JS.
const CACHE_NAME = "hvm-static-v5";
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
  // Hanya GET statis yang boleh masuk Cache Storage. Endpoint API memuat
  // data terautentikasi dan harus selalu network-only.
  if (event.request.method !== 'GET') {
    return;
  }
  const url = new URL(event.request.url);
  if (url.pathname.startsWith('/api/')) {
    return;
  }
  // Network-first strategy: fetch from network, fallback ke cache
  event.respondWith(
    fetch(event.request).then((response) => {
      if (!response.ok) return response;
      const cacheControl = (response.headers.get('Cache-Control') || '').toLowerCase();
      if (/no-store|private|no-cache/.test(cacheControl)) return response;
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