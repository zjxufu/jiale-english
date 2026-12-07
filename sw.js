/* Jiale English · tablet-first PWA service worker
 * 策略：shell 走 cache-first；JSON 分片走 network-first + 缓存兜底；
 *       音频/图片走「按需缓存 + 正确处理 Range」——绝不整包预缓存 9579 个 mp3。
 * 缺陷一相关：<audio> 用直连 URL 播放会发 Range 请求。老逻辑把 206 直接 cache.put 会存坏，
 *   且对 Range 请求返回整包 200 会打断 seek。这里对 Range 单独切 206，并把整包留在缓存供离线复用。
 */
const VERSION = 'jiale-v0.5.0';   // ← 升版（withTimeout/Promise.race 硬超时 + ?diagtest 自证开关），老设备才会甩 v0.4.x 旧缓存
const SHELL_CACHE = VERSION + '-shell';
const DATA_CACHE  = VERSION + '-data';
const MEDIA_CACHE = VERSION + '-media';
const MEDIA_MAX   = 800;           // 媒体缓存条目上限（≈12MB 量级），超出按近似先进先出裁剪

const SHELL_ASSETS = [
  './',
  './index.html',
  './manifest.webmanifest',
  './css/style.css',
  './js/data.js',
  './js/audio.js',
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

function isMedia(p) { return /\.(mp3|ogg|m4a|jpg|jpeg|png|webp|svg)$/i.test(p); }

// 把整包响应切成 206，满足 <audio> 的 Range 请求
function sliceTo206(fullRes, rangeHeader) {
  return fullRes.blob().then((blob) => {
    const m = /bytes=(\d*)-(\d*)/.exec(rangeHeader || '');
    let start = m && m[1] ? parseInt(m[1], 10) : 0;
    let end = (m && m[2]) ? parseInt(m[2], 10) : blob.size - 1;
    if (isNaN(end) || end >= blob.size) end = blob.size - 1;
    if (isNaN(start) || start > end) start = 0;
    const chunk = blob.slice(start, end + 1);
    return new Response(chunk, {
      status: 206, statusText: 'Partial Content',
      headers: {
        'Content-Range': 'bytes ' + start + '-' + end + '/' + blob.size,
        'Content-Type': blob.type || 'audio/mpeg',
        'Accept-Ranges': 'bytes'
      }
    });
  });
}

async function trimMediaCache(cache) {
  try {
    const keys = await cache.keys();
    if (keys.length > MEDIA_MAX) {
      const doomed = keys.slice(0, keys.length - MEDIA_MAX + 100); // 预清一批，避免频繁裁剪
      await Promise.all(doomed.map((k) => cache.delete(k)));
    }
  } catch (_) {}
}

async function handleMedia(req, url) {
  const base = new Request(url.href, { method: 'GET' });  // 去掉 Range，作为缓存键（存整包）
  const cache = await caches.open(MEDIA_CACHE);
  const range = req.headers.get('range');
  const cached = await cache.match(base);

  if (cached) {
    return range ? await sliceTo206(cached.clone(), range) : cached;   // 命中整包 → 按需切 206
  }

  if (range) {
    // 未缓存且是分段请求：本次透传给网络保证可播，同时后台拉整包入缓存供离线/seek
    fetch(base).then((r) => {
      if (r && r.status === 200) { const cp = r.clone(); trimMediaCache(cache).then(() => cache.put(base, cp)); }
    }).catch(() => {});
    return fetch(req);
  }

  const res = await fetch(req);
  if (res && res.status === 200) { const cp = res.clone(); await trimMediaCache(cache); cache.put(base, cp); }
  return res;
}

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  let url;
  try { url = new URL(req.url); } catch (_) { return; }
  if (url.origin !== self.location.origin) return;

  const path = url.pathname;
  // JSON 分片：network-first，断网读缓存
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
  // 音频/图片：按需缓存 + Range 正确切分 + 上限裁剪
  if (isMedia(path)) {
    e.respondWith(
      handleMedia(req, url).catch(() => caches.match(new Request(url.href, { method: 'GET' })))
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
