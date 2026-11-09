const CACHE = 'fieldmrv-shell-i18n-230cfa04ac92';
const ASSETS = ['/static/offline.html', '/static/field.js', '/static/field-v15.js', '/static/report-workflow.js', '/static/photo-info.js', '/static/field.css','/static/field-v14.css', '/static/languages.js', '/static/translation-core.js', '/static/translations/catalog.json', '/static/offline-status.js'];
self.addEventListener('install', event => { event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(ASSETS)).then(() => self.skipWaiting())); });
self.addEventListener('activate', event => { event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith('fieldmrv-shell-') && key !== CACHE).map(key => caches.delete(key)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin || event.request.method !== 'GET') return;
  if (event.request.mode === 'navigate' && ['/field', '/'].includes(url.pathname)) {
    event.respondWith(fetch(event.request).catch(() => caches.open(CACHE).then(cache => cache.match('/static/offline.html'))));
  } else if (ASSETS.includes(url.pathname)) {
    event.respondWith(caches.open(CACHE).then(cache => cache.match(event.request, {ignoreSearch:true})).then(saved => saved || fetch(event.request)));
  }
});
