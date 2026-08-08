const CACHE_NAME = 'om-training-v2';

const STATIC_ASSETS = [
  '/',
  '/dashboard',
  '/login',
  '/static/css/style.css',
  '/static/js/app.js',
  '/static/manifest.json',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
];

// Install — cache static shell
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(STATIC_ASSETS);
    })
  );
  self.skipWaiting();
});

// Activate — clean old caches
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))
      );
    })
  );
  self.clients.claim();
});

// Fetch — network-first, fallback to cache
self.addEventListener('fetch', (event) => {
  // Only handle GET requests
  if (event.request.method !== 'GET') return;

  // API calls (anything under /admin or /diet, /progress) — network only
  const url = new URL(event.request.url);
  if (url.pathname.startsWith('/admin/') ||
      url.pathname.startsWith('/diet') ||
      url.pathname.startsWith('/progress') ||
      url.pathname.startsWith('/my-workout')) {
    event.respondWith(
      fetch(event.request).catch(() => {
        return new Response('Offline — data not available', { status: 503 });
      })
    );
    return;
  }

  // Static assets — cache-first
  event.respondWith(
    caches.match(event.request).then((cached) => {
      return cached || fetch(event.request).then((response) => {
        // Cache font, CSS, JS
        if (url.pathname.endsWith('.css') || url.pathname.endsWith('.js')) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
        }
        return response;
      });
    })
  );
});
