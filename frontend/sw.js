/* Service Worker do Alume (PWA).
 * - Estratégia network-first para assets estáticos locais (sempre prioriza versão atualizada).
 * - Nunca intercepta nem cacheia chamadas de API (/api/*, cross-origin ou métodos != GET).
 */

const CACHE_NAME = 'alume-shell-v2';

const APP_SHELL = [
  '/',
  '/index.html',
  '/public/manifest.json',
  '/public/icons/icon-192.png',
  '/public/icons/icon-512.png',
  '/public/icons/icon-192.svg',
  '/public/icons/icon-512.svg',
  '/src/shared/styles.css',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL)).catch(() => undefined),
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))),
    ),
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  // Nunca intercepta requisições para o backend (proxy /api em produção) nem CDNs externos
  if (url.origin !== self.location.origin || url.pathname.startsWith('/api/')) return;

  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response && response.ok && response.type === 'basic') {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy)).catch(() => undefined);
        }
        return response;
      })
      .catch(async () => {
        const cached = await caches.match(request);
        return cached || new Response('Sem conexão no momento.', { status: 503, statusText: 'Offline' });
      }),
  );
});
