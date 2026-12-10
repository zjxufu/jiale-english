/* audio.js — 安卓真机可用播放器 + 声音自检
 *
 * 主线（按用户 12-07 改向）：先查「音频引擎 / 音量 / 输出设备」，把
 *   - Web Audio 引擎（AudioContext.resume / state / sampleRate）
 *   - 播放是否真有输出信号（AnalyserNode 峰值）
 *   - TTS 引擎可用性（voices / en-US）
 *   - 输出设备（enumerateDevices / setSinkId）
 * 全部做成【可观测、可显示】的，用 diagnose() 一次跑完给结论。
 * 能区分「引擎不可用」「引擎正常但输出疑似 0（音量/设备）」「没播开」三种情况。
 *
 * 次要（保留、无害但不再当根因）：首次播放仍在 click 的同步调用栈里发起，
 *   这样 DOM <audio> 与 AudioContext 都能在用户手势里解锁，跨 await 也不丢授权。
 */
(function (global) {
  'use strict';

  // 【关键】本文件末尾用 global.Audio 挂了播放命名空间，会覆盖浏览器原生的
  // window.Audio 构造器；必须在覆盖之前把原生构造器抓住，否则下面 new Audio() 
  // 命中的是普通对象，严格模式下抛 TypeError: Audio is not a constructor，
  // 表现为「点了没声音、按钮也没变化」。
  var NativeAudio = global.Audio;

  /* ================= APK 壳内音频源解析（v1.1.14） =================
   * 根因（12-10 探针 A–E 五路定位）：v1.1.12+ 壳用虚拟源 https://jiale.appassets.local，
   * shouldInterceptRequest 只拦 assets 里存在的文件；audio/ 没打进包，返回 null 后
   * WebView 去真发网络请求到 jiale.appassets.local（域名不存在）→
   *   fetch = TypeError: Failed to fetch（探针 A–D 的 HEAD/GET 全中）
   *   <audio> = code 4 MEDIA_ERR_SRC_NOT_SUPPORTED / 永远 loading（探针 E：8 秒超时 dNaN）
   * 解法双保险：
   *  ① 构建期把 word/example/sentence/phrase/letter 五类 mp3 打进 assets（build 脚本），
   *     并生成 www/audio-bundled.json 声明随包分类；
   *  ② 运行期壳内按「随包分类→本地拦截直供，其余→CDN→Pages」解析候选源，error 后逐级回退。
   * 网页版（Pages/localhost）不受影响：候选源恒为相对路径，行为与 v1.1.13 完全一致。
   */
  var IS_SHELL = /[?&]apk=1/.test((global.location && global.location.search) || '') ||
                 (global.location && global.location.host) === 'jiale.appassets.local';
  var CDN_BASE = 'https://fastly.jsdelivr.net/gh/zjxufu/jiale-english@main/';
  var PAGES_BASE = 'https://zjxufu.github.io/jiale-english/';
  var bundledCats = null;       // null=清单未加载；数组=随包分类名
  var bundledPromise = null;
  function loadBundled() {
    if (!IS_SHELL) return global.Promise.resolve([]);
    if (bundledPromise) return bundledPromise;
    bundledPromise = fetch('audio-bundled.json', { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { bundledCats = (j && j.categories) || []; return bundledCats; })
      .catch(function () { bundledCats = []; return bundledCats; });
    return bundledPromise;
  }
  if (IS_SHELL) { loadBundled(); }   // 页面加载即预取清单，用户点播放时多半已就绪
  // audio/word/w0001.mp3 → 'word'；audio/test-tone.mp3 → null
  function catOf(path) { var m = /^audio\/([^/]+)\//.exec(path || ''); return m ? m[1] : null; }
  // 候选源列表（首位优先）。网页版恒 [相对路径]；壳内：随包分类本地优先，其余 CDN→Pages
  function srcCandidates(path) {
    if (!IS_SHELL) return [path];
    var cat = catOf(path);
    var isBundled = (cat == null) || (bundledCats && bundledCats.indexOf(cat) >= 0);
    var list = [];
    if (isBundled) list.push(path);              // 本地：shouldInterceptRequest 直供（离线可播）
    list.push(CDN_BASE + path);                   // CDN（小文件快；大文件曾 0 字节卡死）
    list.push(PAGES_BASE + path);                 // Pages 兑底（实测慢但稳）
    return list;
  }

  var current = null;
  var repeat = false;
  var listeners = [];
  var TEST_PATH = 'audio/word/w0001.mp3';   // 试音/诊断用最短 mp3

  /* ================= Web Audio 引擎 ================= */
  var ctx = null, ctxError = null;
  function ensureCtx() {
    if (ctx || ctxError) return ctx;
    var AC = global.AudioContext || global.webkitAudioContext;
    if (!AC) { ctxError = 'no-AudioContext'; return null; }
    try { ctx = new AC(); } catch (e) { ctxError = String(e && e.name || e); ctx = null; }
    return ctx;
  }
  // 必须在用户手势里调，把 suspended 的 ctx 唤醒（安卓「有动效没声音」的典型锁）
  function resumeCtx() {
    var c = ensureCtx();
    if (c && c.state === 'suspended') { try { c.resume(); } catch (_) {} }
    return c;
  }
  // 实测输出信号峰值（128 是静音中心，deviation>2 视为有信号）
  function meterPeak(analyser, ms) {
    return new global.Promise(function (resolve) {
      var arr = new Uint8Array(analyser.fftSize);
      var peak = 0, t0 = (performance || Date).now();
      (function loop() {
        try {
          analyser.getByteTimeDomainData(arr);
          for (var i = 0; i < arr.length; i++) { var v = Math.abs(arr[i] - 128); if (v > peak) peak = v; }
        } catch (_) {}
        var now = (performance || Date).now();
        if (now - t0 < (ms || 500)) { setTimeout(loop, 30); }
        else resolve(peak);
      })();
    });
  }

  /* ================= 后台预热（仅热身 HTTP/SW 缓存，绝不进 play 路径、不建 blob） ================= */
  var inflight = new Set();
  function prefetch(path) {
    if (!path || inflight.has(path)) return;
    inflight.add(path);
    var url = srcCandidates(path)[0];   // 壳内预热首位候选源（随包分类=本地，网页=相对路径）
    try { fetch(url, { cache: 'force-cache' }).then(function () {}).catch(function () {}).then(function () { inflight.delete(path); }); }
    catch (_) { inflight.delete(path); }
  }
  function prefetchMany(paths) { (paths || []).slice(0, 24).forEach(prefetch); }

  /* ================= TTS 引擎（可诊断） ================= */
  var ttsReady = ('speechSynthesis' in global);
  var voicesChangedFired = false;
  // utterance 级事件采集（安卓「有列表但 speak 无反应」要靠这个分辨）
  var ttsLast = { started: false, ended: false, errored: false, errorType: '', at: 0 };
  if (ttsReady) {
    try { global.speechSynthesis.onvoiceschanged = function () { voicesChangedFired = true; }; } catch (_) {}
    try { global.speechSynthesis.getVoices(); } catch (_) {}
  }
  function pickVoice() {
    if (!ttsReady) return null;
    var vs = global.speechSynthesis.getVoices() || [];
    return vs.find(function (v) { return /^en[-_]US/i.test(v.lang || '') && /google|natural/i.test(v.name); })
        || vs.find(function (v) { return /^en[-_]US/i.test(v.lang || ''); })
        || vs.find(function (v) { return /^en/i.test(v.lang || ''); }) || null;
  }
  function ttsInfo() {
    if (!ttsReady) return { ready: false, total: 0, en: 0, enUS: 0, speaking: false, pending: false, voicesChanged: false };
    var vs = global.speechSynthesis.getVoices() || [];
    var en = vs.filter(function (v) { return /^en/i.test(v.lang || ''); });
    var enUS = vs.filter(function (v) { return /^en[-_]US/i.test(v.lang || ''); });
    var ss = global.speechSynthesis;
    return { ready: true, total: vs.length, en: en.length, enUS: enUS.length,
      speaking: !!ss.speaking, pending: !!ss.pending, voicesChanged: voicesChangedFired,
      lastSpeak: { started: ttsLast.started, ended: ttsLast.ended, errored: ttsLast.errored, errorType: ttsLast.errorType },
      sampleVoice: (pickVoice() || {}).name || null };
  }
  function speakText(text, lang) {
    if (!ttsReady || !text) return false;
    try {
      global.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      var v = pickVoice(); if (v) u.voice = v;
      u.lang = lang || 'en-US'; u.rate = 0.95; u.pitch = 1.0;
      u.onstart = function () { ttsLast.started = true; ttsLast.errored = false; ttsLast.at = Date.now(); };
      u.onend   = function () { ttsLast.ended = true; };
      u.onerror = function (e) { ttsLast.errored = true; ttsLast.errorType = (e && (e.error || e.name)) || 'error'; };
      global.speechSynthesis.speak(u);
      return true;
    } catch (_) { return false; }
  }
  // 真跑一次 TTS：speak 后观察 utterance 事件，返回「是否真出声/报错」——面板第④项用
  function probeTTS(word) {
    if (!ttsReady) return global.Promise.resolve({ supported: false, reason: '无 speechSynthesis' });
    var ti = ttsInfo();
    if (ti.en === 0) return global.Promise.resolve({ supported: true, hasEn: false, started: false, errored: false, reason: '无英文声音' });
    ttsLast = { started: false, ended: false, errored: false, errorType: '', at: 0 };
    speakText(word || 'hello', 'en-US');
    return new global.Promise(function (resolve) {
      var t0 = (performance || Date).now();
      (function poll() {
        var el = (performance || Date).now() - t0;
        if (ttsLast.errored) return resolve({ supported: true, hasEn: true, started: ttsLast.started, errored: true, errorType: ttsLast.errorType });
        if (ttsLast.ended) return resolve({ supported: true, hasEn: true, started: true, ended: true });
        if (el < 2500) { setTimeout(poll, 100); }
        else resolve({ supported: true, hasEn: true, started: ttsLast.started, noEvent: !ttsLast.started,
          reason: ttsLast.started ? '已起播（可能还在说）' : 'speak 已调用但 onstart 未触发（常见于无 TTS 引擎或被系统挂起）' });
      })();
    });
  }

  /* ================= 输出设备 / sinkId ================= */
  function devicesInfo() {
    if (!(global.navigator && global.mediaDevices && global.mediaDevices.enumerateDevices)) {
      return Promise.resolve({ supported: false, outputs: [], note: '无 mediaDevices.enumerateDevices' });
    }
    return global.mediaDevices.enumerateDevices()
      .then(function (ds) {
        var outs = ds.filter(function (d) { return d.kind === 'audiooutput'; })
          .map(function (d) { return { id: d.deviceId, label: d.label || '(未授权，标签需先获得麦克风权限才显示)' }; });
        return { supported: true, outputs: outs, setSinkSupported: ('setSinkId' in global.HTMLMediaElement.prototype),
          note: outs.length && !outs[0].label.includes('未授权') ? '' : '设备标签需用户授权后才有名，未授权时只见数量' };
      })
      .catch(function (e) { return { supported: false, outputs: [], error: String(e && e.name || e) }; });
  }

  /* ================= 播放：最原始 HTMLAudio 直连（用户终裁·预置 mp3） =================
   * 壳内带候选源回退：首位失败（onerror / play() 拒绝 / 8 秒看门狗）自动换下一源重试；
   * 网页版候选源只有 1 个（相对路径），回退链不会触发，行为与旧版完全一致。
   * 首次 play() 前【无任何 await／异步依赖】：不 fetch、不 blob、不 createObjectURL、不 AudioContext、
   * 不 decodeAudioData、不 getVoices/speechSynthesis。
   */
  function play(item, opts) {
    stop();
    opts = opts || {};
    var info = { kind: item.kind, id: item.id, text: item.text || item.word || '',
      path: item.path || null, label: item.label || '', lang: opts.lang, src: 'mp3', _settled: false };
    current = info;

    if (!info.path) { onAudioFail(info, 'no-path', '该条没有预置音频文件'); return; }

    info._candidates = srcCandidates(info.path);
    info._srcIdx = 0;
    startSrc(item, info, opts);
  }

  // 用第 info._srcIdx 个候选源起播（所有失败出口都先走 nextSrc 换源，没有下一源才最终失败可见）
  function startSrc(item, info, opts) {
    var myIdx = info._srcIdx;
    var url = info._candidates[myIdx];
    info.src = url === info.path ? 'mp3' : (url.indexOf(CDN_BASE) === 0 ? 'mp3-cdn' : 'mp3-pages');
    var a = new NativeAudio(url);  // ← 唯一出声：原生 HTMLAudio 指向预置 mp3 的 URL
    current.el = a;
    if (opts.rate) { try { a.playbackRate = opts.rate; } catch (_) {} }  // 慢速跟读用；不影响同步起播
    notify('start', info);
    function settle() { if (info._wd) { clearTimeout(info._wd); info._wd = null; } }
    // ★ 硬超时：8 秒内没等到 playing/ended/error → 主动判失败换源，并附原生元素【原始数值】定位卡在哪
    info._wd = setTimeout(function () {
      if (current !== info || info._settled || info._srcIdx !== myIdx) return;
      var diag = {
        errcode: a.error ? a.error.code : null,
        readyState: a.readyState, networkState: a.networkState,
        currentTime: +(a.currentTime || 0).toFixed(2),
        duration: (a.duration != null && isFinite(a.duration)) ? +a.duration.toFixed(2) : a.duration,
        paused: a.paused, source: url
      };
      try { a.pause(); } catch (_) {}
      nextSrc(item, info, opts, 'timeout', '8 秒超时未出声（可能一直在 loading）', diag);
    }, 8000);
    a.onended = function () {
      settle();
      // 循环守卫加严：这条已不是最新展示条目（被切走/已停）→ 静默停掉，绝不把上一条的循环带到新页
      if (current !== info) { try { a.pause(); } catch (_) {} return; }
      if (repeat) play(item, opts); else notify('end', info);
    };
    a.onerror = function () {
      settle();
      if (current !== info || info._srcIdx !== myIdx) return;
      var diag = {
        errcode: a.error ? a.error.code : null,
        readyState: a.readyState, networkState: a.networkState,
        currentTime: +(a.currentTime || 0).toFixed(2),
        duration: (a.duration != null && isFinite(a.duration)) ? +a.duration.toFixed(2) : a.duration,
        paused: a.paused, source: url
      };
      try { a.pause(); } catch (_) {}
      nextSrc(item, info, opts, 'audio-error', '无法播放（网络 404 或解码失败）', diag);
    };
    var p;
    try { p = a.play(); }                // ← 与 click 同一同步调用栈发出，保住安卓用户手势
    catch (e) { settle(); nextSrc(item, info, opts, 'play-throw', '无法播放：' + String(e && e.name || e)); return; }
    if (p && p.then) {
      p.then(function () { settle(); if (current === info) notify('playing', info); })
       .catch(function (err) {
          settle();
          if (current !== info || info._srcIdx !== myIdx) return;
          var name = (err && err.name) || String(err);
          if (name === 'AbortError') return;                     // 极快点两次的正常打断
          if (name === 'NotAllowedError') { notify('error', { info: info, reason: 'autoplay-blocked', msg: '浏览器拒绝自动播放：请先点一下页面，再点播放' }); return; }
          nextSrc(item, info, opts, name, '无法播放：' + name);
       });
    } else { settle(); notify('playing', info); }
    prefetch(info.path);                 // 起播之后再后台预热 HTTP/缓存，绝不挡在首次 play() 前
  }

  // 换下一个候选源重试；换不了才走 onAudioFail（最终失败可见）。防止旧元素晚到的 onerror 重复推进
  function nextSrc(item, info, opts, reason, msg, diag) {
    if (current !== info || info._settled) return;
    if ((info._candidates || []).length > info._srcIdx + 1) {
      info._srcIdx++;
      if (info.el) { try { info.el.pause(); } catch (_) {} }
      startSrc(item, info, opts);
      return;
    }
    // 候选源用尽：把换源痕迹写进失败文案，用户能看到试过哪几源
    var tried = (info._candidates || []).map(function (u) {
      return u === info.path ? '本地' : (u.indexOf(CDN_BASE) === 0 ? 'CDN' : 'Pages');
    }).join('→');
    onAudioFail(info, reason, (msg || '无法播放') + '（已试源：' + (tried || info.path) + '）', diag);
  }

  // mp3 失败：默认【只可见报错】；仅当实验性 TTS 开关打开才尝试 speechSynthesis
  function onAudioFail(info, reason, msg, diag) {
    if (!info || info._settled) return;
    if (info._wd) { clearTimeout(info._wd); info._wd = null; }
    if (ttsEnabled()) { ttsFallback(info, reason); return; }
    info._settled = true;
    if (info.el) { try { info.el.pause(); } catch (_) {} }
    notify('error', { info: info, reason: reason, diag: diag || null,
      msg: (msg || ('无法播放：' + reason)) + '（预置音频未播开；如需实验性本机语音，请在进度页开启）' });
  }

  // 实验性 TTS：默认关闭。开启后仅用于 mp3 失败时兜底、以及无 mp3 的词组/同义词点读。
  function ttsEnabled() { return !!global.__JLE_TTS; }
  function setTtsEnabled(v) { try { global.__JLE_TTS = !!v; } catch (_) {} notify('tts', !!v); }
  // 供按钮用：若 TTS 关闭或无英文声音，给可见结论，不静默
  function speakReport(text, lang) {
    if (!text) return;
    if (!ttsEnabled()) { notify('error', { reason: 'tts-off', msg: '该条无预置音频，且实验性本机语音未开启（进度页可开）' }); return; }
    if (!speakText(text, lang)) notify('error', { reason: 'no-tts', msg: '本机无可用语音引擎，无法朗读' });
  }

  // 最后兜底：TTS；TTS 也没英文声音 → 明确可见失败
  function ttsFallback(info, fromReason) {
    if (current !== info || info._settled) return;
    info._settled = true;
    if (info.el) { try { info.el.pause(); } catch (_) {} }
    if (info.bufferSource) { try { info.bufferSource.stop(); } catch (_) {} }
    var ti = ttsInfo();
    if (ti.en > 0 && speakText(info.text, info.lang)) {
      info.src = 'tts';
      notify('fallback', { info: info, fromReason: fromReason || '' });
      notify('playing', info);
    } else {
      notify('error', { info: info, reason: (fromReason || 'audio-failed'),
        msg: '预置音频没播开' + (fromReason ? '（' + fromReason + '）' : '') +
             '，且' + (ti.ready ? '本机没有可用的英文语音引擎' : '本机无 TTS') + '。建议只用预置音频，或到系统设置安装 Google/厂商 TTS。' });
    }
  }

  function stop() {
    if (current) {
      if (current.el) { try { current.el.pause(); } catch (_) {} }
      if (current.bufferSource) { try { current.bufferSource.stop(); } catch (_) {} }
    }
    if (ttsReady) { try { global.speechSynthesis.cancel(); } catch (_) {} }
    current = null;
    notify('stop', null);
  }

  /* ================= 一次性「试音」（走诊断，最直观） ================= */
  function probe() {
    return diagnose({ quick: true });
  }

  /* ================= 声音诊断五项（面板用） ================= */
  // 返回 {s1..s5, conclusion, verdictClass}，全部可显示、可截图
  function estr(e) { return String((e && (e.name || e.message)) || e); }

  // 内核判定横幅（防护点④：先把环境说清楚，再谈结论）
  // 通用硬超时：Promise.race（防护点②③——任何 API 永不 resolve 也会被超时兜住并继续）
  function withTimeout(p, ms, label) {
    return global.Promise.race([
      global.Promise.resolve(p).then(
        function (v) { return { ok: true, val: v }; },
        function (e) { return { ok: false, threw: true, err: estr(e) }; }),
      new global.Promise(function (r) { setTimeout(function () { r({ ok: false, timeout: true }); }, ms); })
    ]);
  }
  // ?diagtest=hangN 强制让第 N 步永不 resolve，验证超时+渐进确实生效（本机无浏览器，靠用户真机跑此开关自证）
  function hangTarget() {
    try {
      var m = /[?&]diagtest=hang([1-5])\b/.exec(global.location && global.location.search || '');
      return m ? ('s' + m[1]) : null;
    } catch (_) { return null; }
  }
  // 单步执行：forced-hang 放进被 race 的 promise 内，确保 withTimeout 能兜住它（自证用）
  function runStep(key, name, fn, ms) {
    var work = (hangTarget() === key)
      ? function () { return new global.Promise(function () { /* 永不 resolve，模拟该 API 挂起 */ }); }
      : fn;
    return withTimeout(global.Promise.resolve().then(work), ms).then(function (res) {
      if (res.timeout) return { name: name, ok: false, timeout: true, detail: '⏱ 超时（该内核此 API 未返回，已跳过 ' + ms + 'ms）' };
      if (res.threw) return { name: name, ok: false, error: true, detail: '抛错：' + res.err };
      var v = res.val || {}; if (!v.name) v.name = name; return v;
    });
  }

  function kernelInfo() {
    var ua = (global.navigator && global.navigator.userAgent) || '';
    var isChrome = /Chrome\/\d/.test(ua) && !/Chromium\/|Edg\/|OPR\//.test(ua);
    var isWebview = /; wv\)/i.test(ua) || /\bWebView\b/i.test(ua);
    var brand = (isWebview ? '系统 WebView' : isChrome ? 'Chrome' :
      (/Firefox/i.test(ua) ? 'Firefox' : /HuaweiBrowser|VivoBrowser|HeyTapBrowser|MiuiBrowser|SamsungBrowser|XiaoMi|MZBrowser|QQBrowser|UCBrowser/i.test(ua) ? '自带/三方浏览器' : '未知内核'));
    return { ua: ua, brand: brand, isChrome: isChrome, isWebview: isWebview,
      hasAudioContext: !!(global.AudioContext || global.webkitAudioContext),
      hasWebkitAudio: !!global.webkitAudioContext, hasTTS: ('speechSynthesis' in global),
      note: (isChrome && !isWebview) ? '' : '非标准 Chrome，Web Audio/TTS 支持差异大' };
  }

  // getVoices 首次可能空数组：有界等待 onvoiceschanged + 超时（防护点②：别死等）
  function collectVoices(maxWait) {
    var ss = global.speechSynthesis;
    function build() {
      var vs = (ss && ss.getVoices()) || [];
      return { total: vs.length,
        en: vs.filter(function (v) { return /^en/i.test(v.lang || ''); }).length,
        enUS: vs.filter(function (v) { return /^en[-_]US/i.test(v.lang || ''); }).length,
        sampleVoice: (pickVoice() || {}).name || null };
    }
    if (!ss) return global.Promise.resolve({ no: true, total: 0, en: 0, enUS: 0 });
    var g = build();
    if (g.total > 0) return global.Promise.resolve(g);
    return new global.Promise(function (resolve) {
      var done = false;
      function fin() { if (done) return; done = true; resolve(build()); }
      try { ss.onvoiceschanged = function () { voicesChangedFired = true; if (build().total > 0) fin(); }; } catch (_) {}
      setTimeout(fin, maxWait || 1200);
    });
  }

  var lastDiag = null;
  function setCompat(flag) { try { global.__JLE_COMPAT = !!flag; } catch (_) {} }

  // 五项【并行 + 各自渐进渲染 + 硬超时 + 异常可见】；onStep(key,res) 每项完成即回调（防护点①②③）
  function diagnose(o) {
    o = o || {};
    var onStep = o.onStep || function () {};
    var R = { env: kernelInfo(), ts: new Date().toISOString(), steps: {} };
    try { global.__JLE_DIAG__ = R; } catch (_) {}
    function emit(key, res) { R.steps[key] = res; R[key] = res; try { global.__JLE_DIAG__ = R; } catch (_) {} onStep(key, res); }
    var c = null; try { c = ensureCtx(); } catch (_) { c = null; }

    // ① AudioContext（resume 可能不 resolve → 整步超时 3500）
    var p1 = runStep('s1', '① 音频引擎 AudioContext', function () {
      if (!c) return { ok: false, state: 'none', detail: '无 AudioContext → 引擎受限，播放只用 HTMLAudio 兼容模式' };
      return global.Promise.resolve(c.resume && c.resume()).then(function () {
        return { ok: c.state === 'running', state: c.state, sampleRate: c.sampleRate,
          detail: 'state=' + c.state + ' / ' + c.sampleRate + 'Hz' + (c.state !== 'running' ? '（suspended：未被手势解锁）' : '') };
      });
    }, 3500);

    // ② 测试音 + Analyser 峰值（meterPeak 用 setTimeout 不靠 rAF → 4000）
    var p2 = runStep('s2', '② 输出信号峰值', function () {
      if (!c) return { ok: false, detail: '无 ctx，跳过峰值' };
      return global.Promise.resolve(c.resume && c.resume()).then(function () {
        var osc = c.createOscillator(), an = c.createAnalyser(); an.fftSize = 2048;
        osc.type = 'sine'; osc.frequency.value = 440; osc.connect(an); an.connect(c.destination); osc.start();
        return meterPeak(an, 600).then(function (peak) {
          try { osc.stop(); } catch (_) {}
          return { ok: peak > 2, peak: peak,
            detail: '峰值 ' + peak + '/128' + (peak > 2 ? '（有信号→输出通）' : '（≈0：没听到＝媒体音量/设备静音；听到＝采集点局限）') };
        });
      });
    }, 4000);

    // ③ mp3 fetch + 解码（decodeAudioData 回调式双保险 → 4000）
    var p3 = runStep('s3', '③ 预置音频(mp3)', function () {
      return fetch(TEST_PATH, { cache: 'no-store' }).then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status); return r.arrayBuffer();
      }).then(function (ab) {
        var n = ab.byteLength;   // ★ decodeAudioData 会 detach 传入的 ArrayBuffer，必须在调用前取长度
        if (!c) return { ok: true, bytes: n, detail: 'fetch ' + n + 'B（无 ctx，未解码）' };
        return new global.Promise(function (res) {
          var d = false;
          function ok(buf) { if (d) return; d = true; res({ ok: true, bytes: n, dur: Math.round(buf.duration * 100) / 100, detail: 'fetch ' + n + 'B、解码 ' + buf.duration.toFixed(2) + 's ✓' }); }
          function err(e) { if (d) return; d = true; res({ ok: false, detail: 'decodeAudioData 失败：' + estr(e) }); }
          try { var ret = c.decodeAudioData(ab, ok, err); if (ret && ret.then) ret.then(ok, err); } catch (e) { err(e); }
        });
      });
    }, 4000);

    // ④ TTS（voices 有界等待 + 真跑 speak 探针 → 6000）
    var p4 = runStep('s4', '④ TTS 语音引擎', function () {
      if (!('speechSynthesis' in global)) return { ok: false, en: 0, detail: '无 speechSynthesis → TTS 不可用，只用预置音频' };
      return collectVoices(1200).then(function (ti) {
        if (ti.no) return { ok: false, en: 0, detail: 'speechSynthesis 不可用' };
        if (ti.en === 0) return { ok: false, en: 0, total: ti.total, detail: '共 ' + ti.total + ' 声音、en 0 → 本机无英文语音引擎，只用预置音频' };
        return probeTTS('hello').then(function (pt) {
          return { ok: !!pt.started, total: ti.total, en: ti.en, enUS: ti.enUS, started: pt.started, errored: pt.errored,
            detail: 'en ' + ti.en + '、en-US ' + ti.enUS + (ti.sampleVoice ? ('、择「' + ti.sampleVoice + '」') : '') +
              '；实测 speak("hello")：' + (pt.started ? '已起播' : 'onstart 未触发') + (pt.errored ? ('、报错 ' + pt.errorType) : '') };
        });
      });
    }, 6000);

    // ⑤ 输出设备（enumerateDevices 可能长时间 pending → 硬超时 3500）
    var p5 = runStep('s5', '⑤ 输出设备', function () {
      if (!(global.navigator && global.mediaDevices && global.mediaDevices.enumerateDevices)) return { ok: false, detail: '无 enumerateDevices' };
      return global.mediaDevices.enumerateDevices().then(function (ds) {
        var outs = (ds || []).filter(function (d) { return d.kind === 'audiooutput'; });
        return { ok: outs.length > 0, count: outs.length, setSink: ('setSinkId' in global.HTMLMediaElement.prototype),
          detail: 'audiooutput ' + outs.length + ' 个' + (('setSinkId' in global.HTMLMediaElement.prototype) ? '、支持 setSinkId 选输出' : '、不支持 setSinkId（多数安卓如此）') };
      });
    }, 3500);

    p1.then(function (r) { emit('s1', r); }); p2.then(function (r) { emit('s2', r); });
    p3.then(function (r) { emit('s3', r); }); p4.then(function (r) { emit('s4', r); });
    p5.then(function (r) { emit('s5', r); });

    return global.Promise.all([p1, p2, p3, p4, p5]).then(function (rs) {
      R.conclusion = verdict(R);
      var engineLimited = !R.s1 || R.s1.ok === false || (R.s1.state && R.s1.state !== 'running');
      setCompat(engineLimited && (!R.s4 || R.s4.en === 0));
      try { global.__JLE_DIAG__ = R; } catch (_) {}
      lastDiag = R;
      return R;
    });
  }
  function getLastDiag() { return lastDiag; }

  // 五项收敛成人话结论（每项可能 timeout/error，都要兜住）
  function verdict(R) {
    var e1 = R.s1, e2 = R.s2, e3 = R.s3, e4 = R.s4;
    if (e1 && (e1.timeout || e1.error)) return { cls: 'bad', text: '音频引擎检测' + (e1.timeout ? '超时' : '抛错') + '：该内核 Web Audio 可能不可用，已退回 HTMLAudio 兼容模式。' };
    if (e1 && !e1.ok) return { cls: 'bad', text: '音频引擎不可用（' + (e1.detail || '无 AudioContext') + '）。已用 HTMLAudio 兼容播放；仍无声多为媒体音量。建议换最新版 Chrome。' };
    if (e1 && e1.state === 'suspended') return { cls: 'warn', text: 'AudioContext 仍 suspended（未被手势解锁）。请再点一次「重新诊断」（此按钮即手势）。仍停此项＝该内核手势策略很严，换 Chrome。' };
    if (e3 && e3.ok === false) return { cls: 'bad', text: '预置 mp3 拉取/解码失败（' + (e3.detail || '') + '）：检查网络，或该内核不支持 mp3。' };
    if (e2 && e2.ok === false) return { cls: 'warn', text: '引擎正常、mp3 可解码，但输出峰值≈0：最可能【媒体音量为 0】或设备静音/蓝牙被占。请把系统「媒体」音量拉起（不是铃声）再测。' };
    if (e4 && e4.en === 0) return { cls: 'warn', text: '预置音频通路正常，但本机无英文 TTS：某词 mp3 缺失时无法朗读。建议只用预置音频或装 Google TTS。' };
    return { cls: 'ok', text: '五项全绿：音频引擎/输出信号/解码/TTS/设备均正常。若仍听不到，基本是系统媒体音量或静音键。' };
  }

  function setSinkId(id) { global.__jleSinkId = id || null; }
  function setRepeat(v) { repeat = !!v; notify('repeat', repeat); }
  function isRepeat() { return repeat; }
  function getCurrent() { return current; }
  function on(fn) { listeners.push(fn); }
  function off(fn) { var i = listeners.indexOf(fn); if (i >= 0) listeners.splice(i, 1); }
  function notify(ev, data) { for (var i = 0; i < listeners.length; i++) { try { listeners[i](ev, data); } catch (_) {} } }

  // ★ 不再覆盖原生 window.Audio（旧版 `global.Audio = {…}` 会把构造器顶掉，导致任何 new Audio() 抛
  //   TypeError 且无 error 事件 = 「没声＋按钮没反应」的根因）。改为挂到独立名 AppAudio。
  global.NativeAudio = NativeAudio;   // 供需要的地方显式取原生构造器（现在 window.Audio 本身就是原生，可不用）

  global.AppAudio = {
    play: play, stop: stop, setRepeat: setRepeat, isRepeat: isRepeat, getCurrent: getCurrent,
    on: on, off: off, speakText: speakText,
    prefetch: prefetch, prefetchMany: prefetchMany,
    probe: probe, diagnose: diagnose, ttsInfo: ttsInfo, probeTTS: probeTTS, devicesInfo: devicesInfo,
    kernelInfo: kernelInfo, getLastDiag: getLastDiag,
    ttsEnabled: ttsEnabled, setTtsEnabled: setTtsEnabled, speakReport: speakReport,
    ctxState: function () { var c = ensureCtx(); return c ? c.state : (ctxError || 'none'); },
    setSinkId: setSinkId, TEST_PATH: TEST_PATH,
    isShell: function () { return IS_SHELL; },
    srcCandidates: srcCandidates,   // 候选源链（app.js 故事通听复用；网页恒单路径）
    srcInfo: function (path) { return { shell: IS_SHELL, bundled: bundledCats, candidates: srcCandidates(path) }; },
    reloadBundled: function () { bundledPromise = null; bundledCats = null; return loadBundled(); }
  };
})(window);
