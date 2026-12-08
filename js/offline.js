/* offline.js — 离线音频一键下载：拉 manifest 的 7 个分类 zip（jsDelivr 优先、Pages 兜底）→
 * 每包 sha256 校验 → 用原生 DecompressionStream 解 deflate 条目 → 逐 mp3 写入 SW 媒体缓存（同源键），
 * 之后 App 播放走缓存即离线可播。进度与任一步失败都即时可读（不静默）。
 * 依赖：现代内核（Chrome 115/HeyTap 具备）crypto.subtle + DecompressionStream + Cache Storage。
 * 与 app.js 解耦：暴露 OfflineAudio.renderSection(container)。
 */
(function (global) {
  var UI = global.UI;
  var CDN = 'https://fastly.jsdelivr.net/gh/zjxufu/jiale-english@main';

  function appBase() {
    // Pages 是子路径 /jiale-english/；取当前 URL 目录段作为同源缓存键前缀
    var p = location.pathname.replace(/[^/]*$/, '');
    return location.origin + p;
  }

  async function sha256Hex(buf) {
    var h = await crypto.subtle.digest('SHA-256', buf);
    var a = Array.from(new Uint8Array(h));
    return a.map(function (b) { return ('0' + b.toString(16)).slice(-2); }).join('');
  }

  async function fetchWithFallback(relPath) {
    // relPath 形如 'offline-audio/word.zip'（仓库根相对）
    var urls = [CDN + '/' + relPath, appBase() + relPath];
    var lastErr = null;
    for (var i = 0; i < urls.length; i++) {
      try {
        var r = await fetch(urls[i], { mode: 'cors' });
        if (r && r.status === 200) return await r.arrayBuffer();
        lastErr = 'HTTP ' + (r && r.status);
      } catch (e) { lastErr = String(e && e.message || e); }
    }
    throw new Error('取不到 ' + relPath + '（' + (lastErr || '网络') + '）');
  }

  // 最小 ZIP 解析：读 EOCD + 中央目录，逐条取方法/压缩大小/本地头偏移
  function parseZip(buf) {
    var dv = new DataView(buf), u8 = new Uint8Array(buf);
    // 找 EOCD（尾部 0x06054b50）
    var eocd = -1;
    for (var i = buf.byteLength - 22; i >= 0 && i > buf.byteLength - 66000; i--) {
      if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
    }
    if (eocd < 0) throw new Error('zip 结构损坏（无 EOCD）');
    var cdCount = dv.getUint16(eocd + 10, true);
    var cdOff = dv.getUint32(eocd + 16, true);
    var entries = [], p = cdOff;
    var dec = new TextDecoder('utf-8');
    for (var n = 0; n < cdCount; n++) {
      if (dv.getUint32(p, true) !== 0x02014b50) break;
      var method = dv.getUint16(p + 10, true);
      var csize = dv.getUint32(p + 20, true);
      var usize = dv.getUint32(p + 24, true);
      var nameLen = dv.getUint16(p + 28, true);
      var extraLen = dv.getUint16(p + 30, true);
      var cmtLen = dv.getUint16(p + 32, true);
      var lho = dv.getUint32(p + 42, true);
      var name = dec.decode(u8.subarray(p + 46, p + 46 + nameLen));
      entries.push({ name: name, method: method, csize: csize, usize: usize, lho: lho });
      p += 46 + nameLen + extraLen + cmtLen;
    }
    return entries;
  }

  function localDataOffset(dv, u8, lho) {
    // 本地文件头 0x04034b50；跳 30 + nameLen + extraLen 到数据起点
    if (dv.getUint32(lho, true) !== 0x04034b50) throw new Error('zip 本地头损坏');
    var nameLen = dv.getUint16(lho + 26, true);
    var extraLen = dv.getUint16(lho + 28, true);
    return lho + 30 + nameLen + extraLen;
  }

  async function inflate(dataBuf, method) {
    if (method === 0) return dataBuf; // stored
    if (method === 8) {
      if (typeof DecompressionStream === 'undefined') throw new Error('本内核不支持 DecompressionStream，无法离线解压');
      var ds = new DecompressionStream('deflate-raw');
      var stream = new Blob([dataBuf]).stream().pipeThrough(ds);
      return await new Response(stream).arrayBuffer();
    }
    throw new Error('不支持的 zip 压缩方法 ' + method);
  }

  async function downloadAll(onProgress) {
    if (!('caches' in global)) throw new Error('本环境无 Cache Storage，离线不可用');
    var manBuf = await fetchWithFallback('offline-audio/manifest.json');
    var man = JSON.parse(new TextDecoder().decode(manBuf));
    var cache = await caches.open(await mediaCacheName());
    var totalZips = man.zips.length, doneZips = 0, stored = 0, failed = [];
    onProgress && onProgress({ phase: '开始', zip: 0, total: totalZips, stored: 0 });
    for (var zi = 0; zi < totalZips; zi++) {
      var z = man.zips[zi];
      onProgress && onProgress({ phase: '下载 ' + z.name, zip: zi + 1, total: totalZips, stored: stored });
      var buf;
      try { buf = await fetchWithFallback('offline-audio/' + z.name); }
      catch (e) { failed.push(z.name + ':' + e.message); continue; }
      var got = await sha256Hex(buf);
      if (got !== z.sha256) { failed.push(z.name + ':sha256 不符(' + got.slice(0, 12) + '≠' + z.sha256.slice(0, 12) + ')'); continue; }
      var entries;
      try { entries = parseZip(buf); } catch (e) { failed.push(z.name + ':' + e.message); continue; }
      var dv = new DataView(buf), u8 = new Uint8Array(buf);
      for (var ei = 0; ei < entries.length; ei++) {
        var en = entries[ei];
        if (!/\.mp3$/i.test(en.name)) continue;
        try {
          var off = localDataOffset(dv, u8, en.lho);
          var comp = buf.slice(off, off + en.csize);
          var audioBuf = await inflate(comp, en.method);
          var url = appBase() + en.name;
          var resp = new Response(audioBuf, { headers: { 'Content-Type': 'audio/mpeg' } });
          await cache.put(new Request(url, { method: 'GET' }), resp);
          stored++;
        } catch (e) { failed.push(en.name + ':' + String(e && e.message || e)); }
      }
      doneZips++;
      onProgress && onProgress({ phase: '已装 ' + z.name, zip: zi + 1, total: totalZips, stored: stored });
    }
    return { totalZips: totalZips, doneZips: doneZips, stored: stored, failed: failed };
  }

  async function mediaCacheName() {
    // 找到当前 VERSION 的 -media 缓存名（与 sw.js 对齐）
    var keys = await caches.keys();
    var m = keys.filter(function (k) { return /-media$/.test(k); }).sort();
    return m.length ? m[m.length - 1] : (keys[0] || 'jale-media');
  }

  async function estimate() {
    try {
      if (navigator.storage && navigator.storage.estimate) {
        var e = await navigator.storage.estimate();
        return { usage: e.usage || 0, quota: e.quota || 0 };
      }
    } catch (_) {}
    return null;
  }

  function renderSection(container) {
    var bar = UI.h('div', { class: 'off-bar' }, UI.h('div', { class: 'off-bar-fill', id: 'off-fill' }));
    var status = UI.h('div', { class: 'off-status', 'aria-live': 'polite' }, '未下载');
    var btn = UI.h('button', { class: 'btn secondary' }, '⬇ 下载离线音频（约 143MB，7 包）');
    var wrap = UI.h('div', { class: 'offline-block' },
      UI.h('div', { class: 'set-title' }, '离线音频'),
      UI.h('div', { class: 'diag-detail' }, '下载后无网也能听全部单词/例句/语句/故事/短语/字母发音。走 jsDelivr 快源、Pages 兜底，逐包校验 sha256。'),
      btn, bar, status);
    btn.onclick = async function () {
      btn.disabled = true; status.textContent = '准备中…'; status.className = 'off-status';
      var t0 = Date.now();
      try {
        var res = await downloadAll(function (p) {
          status.textContent = p.phase + '（' + p.zip + '/' + p.total + '，已装 ' + p.stored + ' 条）';
          var fill = document.getElementById('off-fill');
          if (fill) fill.style.width = Math.round(p.zip / p.total * 100) + '%';
        });
        var secs = Math.round((Date.now() - t0) / 1000);
        if (res.failed && res.failed.length) {
          status.className = 'off-status bad';
          status.textContent = '完成但有失败：装入 ' + res.stored + ' 条，' + res.failed.length + ' 项失败（' + res.failed.slice(0, 3).join('；') + '…）· ' + secs + 's';
        } else {
          status.className = 'off-status ok';
          status.textContent = '✓ 离线音频就绪：装入 ' + res.stored + ' 条（' + res.doneZips + '/' + res.totalZips + ' 包）· ' + secs + 's';
        }
      } catch (e) {
        status.className = 'off-status bad';
        status.textContent = '✗ 离线下载失败：' + String(e && e.message || e) + '（可稍后重试，在线播放不受影响）';
      } finally {
        btn.disabled = false;
      }
    };
    estimate().then(function (est) {
      if (est && est.usage > 5 * 1024 * 1024) {
        status.textContent = '已占用本地存储约 ' + Math.round(est.usage / 1048576) + 'MB（可能已下载过）';
      }
    });
    return wrap;
  }

  global.OfflineAudio = { renderSection: renderSection, downloadAll: downloadAll, estimate: estimate };
})(window);
