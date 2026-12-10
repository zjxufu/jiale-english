/* offline.js — 离线音频下载器（健壮版）。
 * 主控 13:1x 实测：jsDelivr 的领先是「小请求省 RTT」不是「带宽大」——大文件会 0 字节卡死
 * （story-2.zip 26.6MB 在 fastly 45s 拿到 0 字节，Pages 同窗口 0.13MB/s）。故：
 *  ① 不写死「快源优先」：先 3 秒小 Range 探测选可用源，探测失败默认 Pages。
 *  ② 每源设「首字节超时（默认 6s 无数据即弃）+ 整体超时」，切源时把「已尝试源+原因」写进进度。
 *  ③ 显示 ETA（按实测字节速率推算剩余时间），进度条不空转。
 *  ④ 默认只下「当前常用」分类（word/example/sentence/phrase/letter ≈ 47MB），story 两只包 66MB 单独按需。
 * 依赖现代内核：crypto.subtle + DecompressionStream + Cache Storage（Chrome 115/HeyTap 具备）。
 * 与 app.js 解耦：暴露 OfflineAudio.renderSection(container)。
 */
(function (global) {
  var UI = global.UI;
  var CDN = 'https://fastly.jsdelivr.net/gh/zjxufu/jiale-english@main';
  var STORY_CATS = { 'story-1': 1, 'story-2': 1 };   // 体积大、非默认
  var FIRST_BYTE_MS = 6000;   // 首字节/相邻块最大间隔，超时判「卡住」
  var PROBE_MS = 3000;        // 探测 8KB 的超时
  var _pickedBase = null;     // 本轮选定的源（'CDN' 或 'PAGES'）

  function appBase() { var p = location.pathname.replace(/[^/]*$/, ''); return location.origin + p; }
  function srcUrl(base, rel) { return base === 'CDN' ? (CDN + '/' + rel) : (appBase() + rel); }

  async function sha256Hex(buf) {
    var h = await crypto.subtle.digest('SHA-256', buf);
    return Array.from(new Uint8Array(h)).map(function (b) { return ('0' + b.toString(16)).slice(-2); }).join('');
  }

  // 带首字节/整体超时的 fetch → ArrayBuffer；onBytes 每块回调累计字节
  async function fetchBuffer(url, opts) {
    var ctl = new AbortController();
    var totalTimer = setTimeout(function () { ctl.abort(); }, opts.totalMs || 3600000);
    var onBytes = opts.onBytes;
    try {
      var r = await fetch(url, { signal: ctl.signal, headers: opts.headers || {} });
      if (!r.ok) throw new Error('HTTP ' + r.status);
      if (!r.body || !r.body.getReader) {
        var ab = await r.arrayBuffer();
        if (onBytes) onBytes(ab.byteLength);
        return ab;
      }
      var reader = r.body.getReader();
      var chunks = [], got = 0, lastByteAt = Date.now();
      var gapTimer = setInterval(function () {
        if (Date.now() - lastByteAt > (opts.firstByteMs || FIRST_BYTE_MS)) ctl.abort();
      }, 1000);
      try {
        while (true) {
          var res;
          try { res = await reader.read(); }
          catch (e) { throw new Error('卡住或中断（' + (Date.now() - lastByteAt) + 'ms 无新数据）'); }
          if (res.done) break;
          chunks.push(res.value); got += res.value.byteLength; lastByteAt = Date.now();
          if (onBytes) onBytes(got);
        }
      } finally { clearInterval(gapTimer); }
      var out = new Uint8Array(got); var off = 0;
      for (var i = 0; i < chunks.length; i++) { out.set(chunks[i], off); off += chunks[i].byteLength; }
      return out.buffer;
    } catch (e) {
      var msg = (e && e.name === 'AbortError') ? '超时/无响应' : String(e && e.message || e);
      throw new Error(msg);
    } finally { clearTimeout(totalTimer); }
  }

  // 探测某源能否吐数（小 Range，PROBE_MS 超时）
  async function probe(base, rel) {
    try {
      await fetchBuffer(srcUrl(base, rel), { totalMs: PROBE_MS, firstByteMs: PROBE_MS, headers: { Range: 'bytes=0-8191' } });
      return true;
    } catch (_) { return false; }
  }
  async function pickSource(rel, note) {
    if (_pickedBase) return _pickedBase;
    var cdnOk = await probe('CDN', rel);
    _pickedBase = cdnOk ? 'CDN' : 'PAGES';
    note && note('源探测：' + (cdnOk ? '快源(jsDelivr)可用' : '快源无响应，已切 Pages'));
    return _pickedBase;
  }

  // ZIP 解析 + 解压（同前）
  function parseZip(buf) {
    var dv = new DataView(buf), u8 = new Uint8Array(buf), dec = new TextDecoder('utf-8');
    var eocd = -1;
    for (var i = buf.byteLength - 22; i >= 0 && i > buf.byteLength - 66000; i--) { if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; } }
    if (eocd < 0) throw new Error('zip 结构损坏（无 EOCD）');
    var count = dv.getUint16(eocd + 10, true), p = dv.getUint32(eocd + 16, true), entries = [];
    for (var n = 0; n < count; n++) {
      if (dv.getUint32(p, true) !== 0x02014b50) break;
      var method = dv.getUint16(p + 10, true), csize = dv.getUint32(p + 20, true),
          nameLen = dv.getUint16(p + 28, true), extraLen = dv.getUint16(p + 30, true),
          cmtLen = dv.getUint16(p + 32, true), lho = dv.getUint32(p + 42, true);
      var name = dec.decode(u8.subarray(p + 46, p + 46 + nameLen));
      entries.push({ name: name, method: method, csize: csize, lho: lho });
      p += 46 + nameLen + extraLen + cmtLen;
    }
    return entries;
  }
  function localDataOffset(dv, lho) {
    if (dv.getUint32(lho, true) !== 0x04034b50) throw new Error('zip 本地头损坏');
    return lho + 30 + dv.getUint16(lho + 26, true) + dv.getUint16(lho + 28, true);
  }
  async function inflate(dataBuf, method) {
    if (method === 0) return dataBuf;
    if (method === 8) {
      if (typeof DecompressionStream === 'undefined') throw new Error('本内核不支持 DecompressionStream');
      var stream = new Blob([dataBuf]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
      return await new Response(stream).arrayBuffer();
    }
    throw new Error('不支持的压缩方法 ' + method);
  }

  async function mediaCacheName() {
    var keys = await caches.keys();
    var m = keys.filter(function (k) { return /-media$/.test(k); }).sort();
    return m.length ? m[m.length - 1] : 'jale-media';
  }

  // 下载：opts.includeStory 决定是否含故事包；onProgress 收富对象
  async function downloadAll(onProgress, opts) {
    opts = opts || {};
    if (!('caches' in global)) throw new Error('本环境无 Cache Storage，离线不可用');
    var manBuf = await fetchBuffer(srcUrl(await pickSource('offline-audio/manifest.json', onProgress), 'offline-audio/manifest.json'), { firstByteMs: FIRST_BYTE_MS });
    var man = JSON.parse(new TextDecoder().decode(manBuf));
    var zips = man.zips.filter(function (z) { return opts.includeStory || !STORY_CATS[z.name.replace('.zip', '')]; });
    var totalBytes = zips.reduce(function (a, z) { return a + z.bytes; }, 0);
    var cache = await caches.open(await mediaCacheName());
    var doneBytes = 0, stored = 0, t0 = Date.now(), failed = [];
    function emit(phase, extra) {
      var secs = Math.max(1, (Date.now() - t0) / 1000);
      var rate = doneBytes / secs;
      var eta = rate > 0 ? Math.round((totalBytes - doneBytes) / rate) : null;
      var p = { phase: phase, doneBytes: doneBytes, totalBytes: totalBytes, stored: stored,
                rateKBs: Math.round(rate / 1024), etaSec: eta };
      if (extra) for (var k in extra) p[k] = extra[k];
      onProgress && onProgress(p);
    }
    emit('准备', { total: zips.length });
    for (var zi = 0; zi < zips.length; zi++) {
      var z = zips[zi], rel = 'offline-audio/' + z.name, buf = null, tried = [];
      var base = _pickedBase || 'PAGES';
      var order = base === 'CDN' ? ['CDN', 'PAGES'] : ['PAGES', 'CDN'];
      for (var oi = 0; oi < order.length; oi++) {
        var b = order[oi];
        try {
          emit('下载 ' + z.name + '（源 ' + b + '）', { total: zips.length, tried: tried.slice() });
          var before = doneBytes;
          buf = await fetchBuffer(srcUrl(b, rel), { firstByteMs: FIRST_BYTE_MS, onBytes: function (n) { doneBytes = before + n; emit('下载 ' + z.name, { total: zips.length, tried: tried.slice() }); } });
          break;
        } catch (e) {
          tried.push(b + ':' + (e && e.message || e));
          doneBytes = before; // 该源失败，字节回退
        }
      }
      if (!buf) { failed.push(z.name + ' 各源均失败[' + tried.join(' | ') + ']'); continue; }
      var got = await sha256Hex(buf);
      if (got !== z.sha256) { failed.push(z.name + ' sha256 不符'); doneBytes -= buf.byteLength; continue; }
      var entries;
      try { entries = parseZip(buf); } catch (e) { failed.push(z.name + ':' + e.message); continue; }
      var dv = new DataView(buf);
      for (var ei = 0; ei < entries.length; ei++) {
        var en = entries[ei];
        if (!/\.mp3$/i.test(en.name)) continue;
        try {
          var off = localDataOffset(dv, en.lho);
          var audioBuf = await inflate(buf.slice(off, off + en.csize), en.method);
          await cache.put(new Request(appBase() + en.name, { method: 'GET' }), new Response(audioBuf, { headers: { 'Content-Type': 'audio/mpeg' } }));
          stored++;
        } catch (e) { failed.push(en.name + ':' + (e && e.message || e)); }
      }
    }
    emit('完成', { total: zips.length });
    return { stored: stored, failed: failed, secs: Math.round((Date.now() - t0) / 1000), totalBytes: totalBytes };
  }

  function fmtETA(s) { if (s == null) return '—'; if (s < 60) return s + ' 秒'; return Math.floor(s / 60) + ' 分 ' + (s % 60) + ' 秒'; }

  // APK 壳（虚拟源 ?apk=1）不注册 SW：Cache Storage 装了也没人供 → 下载器在壳内是无效动作，如实说明
  var IN_SHELL = /[?&]apk=1/.test(location.search) || location.host === 'jiale.appassets.local';

  function renderSection(container) {
    if (IN_SHELL) {
      return UI.h('div', { class: 'offline-block' },
        UI.h('div', { class: 'set-title' }, '离线音频（APK 版）'),
        UI.h('div', { class: 'diag-detail' },
          'APK 版自 v1.1.14 起：单词 / 例句 / 语句 / 词组 / 字母五类发音已随包内置，无网可直接播；' +
          '故事语音体积大（约 66MB）未随包，联网播放时自动按 CDN→Pages 换源。'),
        UI.h('div', { class: 'diag-detail' },
          '本「下载离线音频」功能依赖 Service Worker，只适用于网页版（浏览器打开 Pages 地址）；' +
          'APK 壳内不启用 SW，装了缓存也读不回来，故此处在 APK 内不提供下载按钮。'),
        UI.h('div', { class: 'diag-detail' }, '当前环境：' + location.protocol + '//' + (location.host || '本地文件')));
    }
    var fill = UI.h('div', { class: 'off-bar-fill' });
    var bar = UI.h('div', { class: 'off-bar' }, fill);
    var status = UI.h('div', { class: 'off-status', 'aria-live': 'polite' }, '未下载');
    var btnCore = UI.h('button', { class: 'btn secondary' }, '⬇ 下载常用离线音频（不含故事，约 47MB）');
    var btnAll = UI.h('button', { class: 'btn secondary' }, '⬇⬇ 含故事全部（约 143MB）');
    function run(includeStory) {
      btnCore.disabled = btnAll.disabled = true; status.className = 'off-status'; status.textContent = '探测可用源…';
      downloadAll(function (p) {
        status.textContent = p.phase + ' · ' + Math.round(p.doneBytes / 1048576) + '/' + Math.round(p.totalBytes / 1048576) + 'MB · ' + p.rateKBs + 'KB/s · 预计剩 ' + fmtETA(p.etaSec) + ' · 已装 ' + p.stored + ' 条' + (p.tried && p.tried.length ? ' · 换源:' + p.tried.join(';') : '');
        fill.style.width = Math.min(100, Math.round(p.doneBytes / Math.max(1, p.totalBytes) * 100)) + '%';
      }, { includeStory: includeStory }).then(function (r) {
        status.className = r.failed.length ? 'off-status bad' : 'off-status ok';
        status.textContent = (r.failed.length ? '⚠ 完成但有失败：' : '✓ 离线就绪：装入 ') + r.stored + ' 条 · ' + r.secs + 's' + (r.failed.length ? ' · 失败 ' + r.failed.length + ' 项(' + r.failed.slice(0, 3).join(';') + '…)' : '');
      }).catch(function (e) {
        status.className = 'off-status bad';
        status.textContent = '✗ 离线下载失败：' + String(e && e.message || e) + '（在线播放不受影响，可稍后重试）';
      }).finally(function () { btnCore.disabled = btnAll.disabled = false; });
    }
    btnCore.onclick = function () { run(false); };
    btnAll.onclick = function () { run(true); };
    return UI.h('div', { class: 'offline-block' },
      UI.h('div', { class: 'set-title' }, '离线音频'),
      UI.h('div', { class: 'diag-detail' }, '大文件走 jsDelivr 可能卡死，故先探测可用源、失败自动切 Pages 并显示预计时间；逐包 sha256 校验后解压入本地缓存。故事语音占约 65%（66MB），默认不强制下载。'),
      UI.h('div', { class: 'lt-controls' }, btnCore, btnAll), bar, status);
  }

  global.OfflineAudio = { renderSection: renderSection, downloadAll: downloadAll };
})(window);
