const CACHE = 'fieldmrv-shell-v7';
const ASSETS = ['/static/offline.html', '/static/field.js', '/static/field.css'];
self.addEventListener('install', event => { event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(ASSETS)).then(() => self.skipWaiting())); });
self.addEventListener('activate', event => { event.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin || event.request.method !== 'GET') return;
  if (event.request.mode === 'navigate' && ['/field', '/'].includes(url.pathname)) {
    event.respondWith(fetch(event.request).catch(() => caches.match('/static/offline.html')));
  } else if (ASSETS.includes(url.pathname)) {
    event.respondWith(caches.match(event.request).then(saved => saved || fetch(event.request)));
  }
});
