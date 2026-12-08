/* Jiale English · tablet-first PWA service worker
 * 策略：shell cache-first；JSON 分片 network-first + 缓存兜底；
 *       音频/图片按需缓存(StaleWhileRevalidate + 正确处理 Range)——绝不整包预缓存 9,579 个 mp3。
 *       但额外【预缓存最高频 200 词 mp3】(约 1.8MB)，保证无网时核心词能出声（预制 mp3 主线）。
 */
const VERSION = 'jiale-v1.1.3';   // ← 升版（离线下载器健壮化：探测选源+首字节超时+ETA+默认不含story；index 加 storyVisualCount/sentenceVisualCount；SHELL 加 offline.js）
const SHELL_CACHE = VERSION + '-shell';
const DATA_CACHE  = VERSION + '-data';
const MEDIA_CACHE = VERSION + '-media';
const MEDIA_MAX   = 800;           // 媒体缓存条目上限（≈12MB 量级），超出按近似先进先出裁剪
// jsDelivr 快源（主控实测 fastly 0.667s vs Pages 3.66s）：媒体未缓存时优先走它，失败回落 Pages。
// 仓库在 Pages 是子路径 /jiale-english/，映射到 jsDelivr 仓库根需去掉该前缀。
const CDN = 'https://fastly.jsdelivr.net/gh/zjxufu/jiale-english@main';

const SHELL_ASSETS = [
  './',
  './index.html',
  './audio-test.html',
  './manifest.webmanifest',
  './css/style.css',
  './js/data.js',
  './js/audio.js',
  './js/letters.js',
  './js/offline.js',
  './js/app.js',
  './img/icon-192.svg',
  './img/icon-512.svg',
  './data/index.json',
  './data/letters.json'
];

// 字母名音频（26 条，约 240KB）：走后台非阻塞 precache（单条失败忽略），不进原子 addAll
const LETTER_AUDIO = ['a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z']
  .map((x) => 'audio/letter/' + x + '.mp3');


// 高频 200 词 mp3（离线核心可播）；由 tools/gen_precache.py 生成，勿手改
const AUDIO_PRECACHE = [
  'audio/word/w0349.mp3',
  'audio/word/w0158.mp3',
  'audio/word/w0072.mp3',
  'audio/word/w0159.mp3',
  'audio/word/w0452.mp3',
  'audio/word/w0160.mp3',
  'audio/word/w0161.mp3',
  'audio/word/w0024.mp3',
  'audio/word/w0162.mp3',
  'audio/word/w0163.mp3',
  'audio/word/w0164.mp3',
  'audio/word/w0165.mp3',
  'audio/word/w0053.mp3',
  'audio/word/w0166.mp3',
  'audio/word/w0054.mp3',
  'audio/word/w0167.mp3',
  'audio/word/w0168.mp3',
  'audio/word/w0169.mp3',
  'audio/word/w0170.mp3',
  'audio/word/w0171.mp3',
  'audio/word/w0172.mp3',
  'audio/word/w0173.mp3',
  'audio/word/w0174.mp3',
  'audio/word/w0175.mp3',
  'audio/word/w0361.mp3',
  'audio/word/w0176.mp3',
  'audio/word/w0073.mp3',
  'audio/word/w0232.mp3',
  'audio/word/w0177.mp3',
  'audio/word/w0178.mp3',
  'audio/word/w0179.mp3',
  'audio/word/w0538.mp3',
  'audio/word/w0613.mp3',
  'audio/word/w0180.mp3',
  'audio/word/w0181.mp3',
  'audio/word/w0018.mp3',
  'audio/word/w0182.mp3',
  'audio/word/w0025.mp3',
  'audio/word/w0183.mp3',
  'audio/word/w0345.mp3',
  'audio/word/w0667.mp3',
  'audio/word/w0157.mp3',
  'audio/word/w0229.mp3',
  'audio/word/w0453.mp3',
  'audio/word/w0003.mp3',
  'audio/word/w0039.mp3',
  'audio/word/w0185.mp3',
  'audio/word/w0668.mp3',
  'audio/word/w0186.mp3',
  'audio/word/w0187.mp3',
  'audio/word/w0214.mp3',
  'audio/word/w0188.mp3',
  'audio/word/w0454.mp3',
  'audio/word/w0573.mp3',
  'audio/word/w0086.mp3',
  'audio/word/w0189.mp3',
  'audio/word/w0230.mp3',
  'audio/word/w0190.mp3',
  'audio/word/w0455.mp3',
  'audio/word/w0614.mp3',
  'audio/word/w0615.mp3',
  'audio/word/w0049.mp3',
  'audio/word/w0050.mp3',
  'audio/word/w0616.mp3',
  'audio/word/w0191.mp3',
  'audio/word/w0225.mp3',
  'audio/word/w0617.mp3',
  'audio/word/w0192.mp3',
  'audio/word/w0193.mp3',
  'audio/word/w0618.mp3',
  'audio/word/w0074.mp3',
  'audio/word/w0511.mp3',
  'audio/word/w0512.mp3',
  'audio/word/w0513.mp3',
  'audio/word/w0001.mp3',
  'audio/word/w0514.mp3',
  'audio/word/w0515.mp3',
  'audio/word/w0194.mp3',
  'audio/word/w0051.mp3',
  'audio/word/w0516.mp3',
  'audio/word/w0758.mp3',
  'audio/word/w0195.mp3',
  'audio/word/w0196.mp3',
  'audio/word/w0517.mp3',
  'audio/word/w0518.mp3',
  'audio/word/w0226.mp3',
  'audio/word/w0236.mp3',
  'audio/word/w0103.mp3',
  'audio/word/w0216.mp3',
  'audio/word/w0669.mp3',
  'audio/word/w0237.mp3',
  'audio/word/w0670.mp3',
  'audio/word/w0539.mp3',
  'audio/word/w0540.mp3',
  'audio/word/w0212.mp3',
  'audio/word/w0541.mp3',
  'audio/word/w0542.mp3',
  'audio/word/w0104.mp3',
  'audio/word/w0543.mp3',
  'audio/word/w0544.mp3',
  'audio/word/w0238.mp3',
  'audio/word/w0545.mp3',
  'audio/word/w0856.mp3',
  'audio/word/w0546.mp3',
  'audio/word/w0547.mp3',
  'audio/word/w0055.mp3',
  'audio/word/w0056.mp3',
  'audio/word/w0548.mp3',
  'audio/word/w0549.mp3',
  'audio/word/w0671.mp3',
  'audio/word/w0105.mp3',
  'audio/word/w0197.mp3',
  'audio/word/w0550.mp3',
  'audio/word/w0857.mp3',
  'audio/word/w0858.mp3',
  'audio/word/w0551.mp3',
  'audio/word/w0672.mp3',
  'audio/word/w0228.mp3',
  'audio/word/w0859.mp3',
  'audio/word/w0339.mp3',
  'audio/word/w0552.mp3',
  'audio/word/w0553.mp3',
  'audio/word/w0554.mp3',
  'audio/word/w0555.mp3',
  'audio/word/w0673.mp3',
  'audio/word/w0556.mp3',
  'audio/word/w0060.mp3',
  'audio/word/w0574.mp3',
  'audio/word/w0575.mp3',
  'audio/word/w0576.mp3',
  'audio/word/w0577.mp3',
  'audio/word/w0578.mp3',
  'audio/word/w0579.mp3',
  'audio/word/w0580.mp3',
  'audio/word/w0061.mp3',
  'audio/word/w0199.mp3',
  'audio/word/w0200.mp3',
  'audio/word/w0980.mp3',
  'audio/word/w0581.mp3',
  'audio/word/w0094.mp3',
  'audio/word/w0231.mp3',
  'audio/word/w0062.mp3',
  'audio/word/w0981.mp3',
  'audio/word/w0582.mp3',
  'audio/word/w0583.mp3',
  'audio/word/w0584.mp3',
  'audio/word/w0095.mp3',
  'audio/word/w0585.mp3',
  'audio/word/w0586.mp3',
  'audio/word/w0759.mp3',
  'audio/word/w0760.mp3',
  'audio/word/w0982.mp3',
  'audio/word/w0587.mp3',
  'audio/word/w0761.mp3',
  'audio/word/w0588.mp3',
  'audio/word/w0762.mp3',
  'audio/word/w0589.mp3',
  'audio/word/w0063.mp3',
  'audio/word/w0763.mp3',
  'audio/word/w0590.mp3',
  'audio/word/w0217.mp3',
  'audio/word/w0764.mp3',
  'audio/word/w0983.mp3',
  'audio/word/w0591.mp3',
  'audio/word/w0342.mp3',
  'audio/word/w0984.mp3',
  'audio/word/w0985.mp3',
  'audio/word/w0592.mp3',
  'audio/word/w0593.mp3',
  'audio/word/w0594.mp3',
  'audio/word/w0064.mp3',
  'audio/word/w0595.mp3',
  'audio/word/w0065.mp3',
  'audio/word/w0765.mp3',
  'audio/word/w0218.mp3',
  'audio/word/w0596.mp3',
  'audio/word/w0066.mp3',
  'audio/word/w0067.mp3',
  'audio/word/w0350.mp3',
  'audio/word/w0117.mp3',
  'audio/word/w0597.mp3',
  'audio/word/w0986.mp3',
  'audio/word/w0343.mp3',
  'audio/word/w0068.mp3',
  'audio/word/w0069.mp3',
  'audio/word/w0598.mp3',
  'audio/word/w0004.mp3',
  'audio/word/w0860.mp3',
  'audio/word/w0075.mp3',
  'audio/word/w0233.mp3',
  'audio/word/w0076.mp3',
  'audio/word/w0619.mp3',
  'audio/word/w0620.mp3',
  'audio/word/w0621.mp3',
  'audio/word/w0106.mp3',
  'audio/word/w0077.mp3',
  'audio/word/w0861.mp3',
  'audio/word/w0622.mp3',
  'audio/word/w0862.mp3',
  'audio/word/w0623.mp3'
];

function precacheAudio() {
  return caches.open(MEDIA_CACHE).then(function (cache) {
    return Promise.all([].concat(AUDIO_PRECACHE, LETTER_AUDIO).map(function (u) {
      return cache.match(u).then(function (hit) {
        if (hit) return hit;
        return fetch(u).then(function (r) { if (r && r.status === 200) return cache.put(u, r.clone()); }).catch(function(){});
      });
    }));
  }).catch(function(){});
}

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(SHELL_CACHE).then((c) => c.addAll(SHELL_ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys.filter((k) => !k.startsWith(VERSION)).map((k) => caches.delete(k))
    )).then(() => self.clients.claim()).then(() => {
      // 后台预缓存高频 200 词（不阻塞 activate 完成；单条失败忽略）
      precacheAudio();
    })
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

function guessType(p) {
  if (/\.mp3$/i.test(p)) return 'audio/mpeg';
  if (/\.jpg|\.jpeg$/i.test(p)) return 'image/jpeg';
  if (/\.png$/i.test(p)) return 'image/png';
  if (/\.webp$/i.test(p)) return 'image/webp';
  if (/\.svg$/i.test(p)) return 'image/svg+xml';
  return 'application/octet-stream';
}

async function handleMedia(req, url) {
  const base = new Request(url.href, { method: 'GET' });  // 去掉 Range，作为缓存键（存整包）
  const cache = await caches.open(MEDIA_CACHE);
  const range = req.headers.get('range');
  const cached = await cache.match(base);

  if (cached) {
    return range ? await sliceTo206(cached.clone(), range) : cached;   // 命中整包 → 按需切 206
  }

  // 未缓存：优先 jsDelivr 快源（去掉 Pages 子路径前缀），成功则用同源 Response 入缓存；失败静默回落 Pages
  try {
    const rel = url.pathname.replace(/^\/jiale-english(?=\/|$)/, '');
    const cr = await fetch(CDN + rel, { mode: 'cors' });
    if (cr && cr.status === 200) {
      const blob = await cr.blob();
      const resp = new Response(blob, { headers: { 'Content-Type': cr.headers.get('content-type') || guessType(url.pathname) } });
      await trimMediaCache(cache);
      try { await cache.put(base, resp.clone()); } catch (_) {}
      return range ? await sliceTo206(resp, range) : resp;
    }
  } catch (_) { /* jsDelivr 不可用，走下面 Pages 兜底 */ }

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
