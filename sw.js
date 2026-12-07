/* BrightStart English · tablet-first PWA service worker
 * 策略：shell 走 cache-first；音频/图片走 stale-while-revalidate；JSON 分片走 network-first + cache 兜底
 */
const VERSION = 'brightstart-v0.1.0';
const SHELL_CACHE = VERSION + '-shell';
const DATA_CACHE  = VERSION + '-data';
const MEDIA_CACHE = VERSION + '-media';

const SHELL_ASSETS = [
  './',
  './index.html',
  './manifest.webmanifest',
  './css/style.css',
  './js/data.js',
  './js/audio.js',
  './js/ui.js',
  './js/app.js',
  './img/icon-192.svg',
  './img/icon-512.svg',
  './data/index.json'
];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(SHELL_CACHE).then((c) => c.addAll(SHELL_ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys.filter((k) => !k.startsWith(VERSION)).map((k) => caches.delete(k))
    )).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  let url;
  try { url = new URL(req.url); } catch (_) { return; }
  if (url.origin !== self.location.origin) return;

  const path = url.pathname;
  // JSON 分片：network-first，断网时读缓存
  if (path.includes('/data/')) {
    e.respondWith(
      fetch(req).then((res) => {
        const copy = res.clone();
        caches.open(DATA_CACHE).then((c) => c.put(req, copy));
        return res;
      }).catch(() => caches.match(req))
    );
    return;
  }
  // 音频/图片：stale-while-revalidate
  if (/\.(mp3|ogg|jpg|jpeg|png|webp|svg)$/i.test(path)) {
    e.respondWith(
      caches.open(MEDIA_CACHE).then(async (cache) => {
        const cached = await cache.match(req);
        const netPromise = fetch(req).then((res) => {
          if (res && res.status === 200) cache.put(req, res.clone());
          return res;
        }).catch(() => null);
        return cached || netPromise || Response.error();
      })
    );
    return;
  }
  // 其他 shell 资源：cache-first
  e.respondWith(
    caches.match(req).then((cached) => cached || fetch(req).then((res) => {
      const copy = res.clone();
      caches.open(SHELL_CACHE).then((c) => c.put(req, copy));
      return res;
    }))
  );
});
