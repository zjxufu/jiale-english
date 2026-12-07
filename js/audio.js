/* audio.js — 安卓真机可用的播放器
 * 关键修复（对应缺陷一「发不出声音」）：
 *  1) 点击即「同一同步调用栈」内 new Audio().play()，不在 play 前 await，
 *     否则安卓 Chrome 会判定脱离用户手势链而静默拒绝（NotAllowedError）。
 *  2) fetch+blob 只用于「后台预取加速 + 离线复用」，绝不挡在首次播放的手势链上。
 *  3) 三类失败一律可见：play() 被拒 / 音频解码或网络错误 / TTS 降级也无引擎，
 *     统一 notify('error', {reason,msg})，由界面层展示，禁止静默无响应。
 *  4) probe() 提供一次性「试音」自检，返回 mp3 / tts / fail:原因。
 */
(function (global) {
  'use strict';

  var current = null;          // 正在播放项
  var repeat = false;
  var listeners = [];
  var TEST_PATH = 'audio/word/w0001.mp3'; // 试音用最短 mp3

  /* ---------- blob 预取缓存（LRU，只缓存听过的、上限固定，勿囤 9579 个） ---------- */
  var BLOB_MAX = 48;           // 约 ≤ 1.5MB（平均 ~15KB/件），平板内存友好
  var blobMap = new Map();     // path -> objectURL（Map 保持插入序，做 LRU）
  var inflight = new Set();

  function useBlobUrl(path) {
    if (blobMap.has(path)) {
      var u = blobMap.get(path);
      blobMap.delete(path); blobMap.set(path, u);   // touch → MRU
      return u;
    }
    return null;
  }
  function evictIfNeeded() {
    while (blobMap.size > BLOB_MAX) {
      var oldest = blobMap.keys().next().value;
      var url = blobMap.get(oldest);
      blobMap.delete(oldest);
      try { URL.revokeObjectURL(url); } catch (_) {}
    }
  }
  // 后台预取：不阻塞、不抛错，成功仅入缓存
  function prefetch(path) {
    if (!path || blobMap.has(path) || inflight.has(path)) return;
    inflight.add(path);
    try {
      fetch(path, { cache: 'force-cache' })
        .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.blob(); })
        .then(function (b) {
          if (b && b.size > 0) { blobMap.set(path, URL.createObjectURL(b)); evictIfNeeded(); }
        })
        .catch(function () {})
        .then(function () { inflight.delete(path); });
    } catch (_) { inflight.delete(path); }
  }
  function prefetchMany(paths) {
    (paths || []).forEach(function (p) { prefetch(p); });
  }

  /* ---------- TTS（speechSynthesis） ---------- */
  var state = { ttsReady: ('speechSynthesis' in global), voices: [] };
  function pickVoice() {
    if (!state.ttsReady) return null;
    var vs = global.speechSynthesis.getVoices();
    state.voices = vs || [];
    return vs.find(function (v) { return v.lang && /^en[-_]US/i.test(v.lang) && /google|natural/i.test(v.name); })
        || vs.find(function (v) { return v.lang && /^en[-_]US/i.test(v.lang); })
        || vs.find(function (v) { return /^en/i.test(v.lang || ''); })
        || null;
  }
  if (state.ttsReady) {
    pickVoice();
    try { global.speechSynthesis.onvoiceschanged = pickVoice; } catch (_) {}
  }
  function ttsAvailable() {
    if (!state.ttsReady) return false;
    try { return global.speechSynthesis.getVoices().length > 0; } catch (_) { return false; }
  }
  function speakText(text, lang) {
    if (!state.ttsReady || !text) return false;
    try {
      global.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      var v = pickVoice(); if (v) u.voice = v;
      u.lang = lang || 'en-US'; u.rate = 0.95; u.pitch = 1.0;
      global.speechSynthesis.speak(u);
      return true;
    } catch (_) { return false; }
  }

  /* ---------- 核心：同步手势播放 ---------- */
  function play(item, opts) {
    stop();
    opts = opts || {};
    var info = {
      kind: item.kind, id: item.id,
      text: item.text || item.word || '',
      path: item.path || null, label: item.label || '',
      lang: opts.lang, src: null, _settled: false
    };
    current = info;

    if (!info.path) { fallbackTTS(info); return; }

    var cachedUrl = useBlobUrl(info.path);
    var a = new Audio();
    a.preload = 'auto';
    a.src = cachedUrl || info.path;        // 有 blob 用 blob，否则直连路径（同源、SW 可缓存）
    current.audio = a;
    current.src = 'mp3';
    notify('start', info);

    a.onended = function () {
      if (repeat && current === info) { play(item, opts); }
      else { notify('end', info); }
    };
    a.onerror = function () {             // 解码失败 / 网络 404 / 离线缺缓存
      fallbackTTS(info, 'audio-unavailable');
    };

    var p;
    try { p = a.play(); }                 // ★ 同一同步调用栈发起，保住用户手势
    catch (e) { fallbackTTS(info, String(e && e.name || e)); return; }

    if (p && typeof p.then === 'function') {
      p.then(function () {
        if (current !== info) return;
        notify('playing', info);
        if (!cachedUrl) prefetch(info.path);   // 首播是直连 → 后台补 blob 供下次/离线
      }).catch(function (err) {
        if (current !== info) return;
        var name = (err && err.name) || String(err);
        if (name === 'NotAllowedError' || name === 'AbortError') {
          // AbortError 常见于极快点两次（上一次已 stop），仅提示不打断；NotAllowedError 明确可见
          notify('error', { reason: 'autoplay-blocked',
            msg: name === 'AbortError' ? '' : '浏览器拦截了这次自动播放，请再点一次播放键' });
        } else {
          fallbackTTS(info, name);
        }
      });
    } else {
      notify('playing', info);            // 老内核 play() 不返回 Promise
      if (!cachedUrl) prefetch(info.path);
    }
  }

  // mp3 走不通 → 落 TTS；TTS 也没有 → 可见失败
  function fallbackTTS(info, fromReason) {
    if (current !== info || info._settled) return;
    info._settled = true;
    if (info.audio) { try { info.audio.pause(); } catch (_) {} }
    if (speakText(info.text, info.lang)) {
      info.src = 'tts';
      notify('fallback', { info: info, fromReason: fromReason || '' });
      notify('playing', info);
    } else {
      notify('error', { info: info, reason: 'no-tts',
        msg: (fromReason ? '音频不可用（' + fromReason + '）' : '音频不可用') +
             '，且本设备没有可用的语音引擎。请在系统设置安装 TTS，或改用 Chrome。' });
    }
  }

  function stop() {
    if (current && current.audio) { try { current.audio.pause(); } catch (_) {} }
    if (state.ttsReady) { try { global.speechSynthesis.cancel(); } catch (_) {} }
    current = null;
    notify('stop', null);
  }

  /* ---------- 一次性「试音」自检 ---------- */
  function probe(path) {
    path = path || TEST_PATH;
    return new global.Promise(function (resolve) {
      var done = false, a;
      function fin(r) { if (done) return; done = true; if (a) { try { a.pause(); } catch (_) {} } resolve(r); }
      a = new Audio(); a.preload = 'auto'; a.src = path;
      a.onended = function () { fin({ via: 'mp3' }); };
      a.onerror = function () {
        if (speakText('hello')) fin({ via: 'tts', note: 'mp3 播放失败，已验证 TTS 可用' });
        else fin({ via: 'fail', reason: 'mp3 无法解码且无 TTS 引擎' });
      };
      var p;
      try { p = a.play(); } catch (e) { fin({ via: 'fail', reason: String(e && e.name || e) }); return; }
      if (p && p.catch) p.catch(function (err) {
        var name = (err && err.name) || String(err);
        if (name === 'NotAllowedError') fin({ via: 'fail', reason: '浏览器拒绝自动播放（请点触后再试）' });
        else if (speakText('hello')) fin({ via: 'tts', note: 'mp3 被拒/失败，TTS 可用' });
        else fin({ via: 'fail', reason: name });
      });
      setTimeout(function () { fin({ via: 'fail', reason: '试音超时（可能无网络或文件缺失）' }); }, 6000);
    });
  }

  function setRepeat(v) { repeat = !!v; notify('repeat', repeat); }
  function isRepeat() { return repeat; }
  function getCurrent() { return current; }
  function on(fn) { listeners.push(fn); }
  function off(fn) { var i = listeners.indexOf(fn); if (i >= 0) listeners.splice(i, 1); }
  function notify(ev, data) { for (var i = 0; i < listeners.length; i++) { try { listeners[i](ev, data); } catch (_) {} } }

  global.Audio = {
    play: play, stop: stop, setRepeat: setRepeat, isRepeat: isRepeat,
    getCurrent: getCurrent, on: on, off: off,
    speakText: speakText, ttsAvailable: ttsAvailable,
    prefetch: prefetch, prefetchMany: prefetchMany, probe: probe,
    TEST_PATH: TEST_PATH, BLOB_MAX: BLOB_MAX,
    _blobCount: function () { return blobMap.size; }
  };
})(window);
