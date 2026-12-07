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
        if (now - t0 < (ms || 500)) { (global.requestAnimationFrame || setTimeout)(loop, 16); }
        else resolve(peak);
      })();
    });
  }

  /* ================= blob 预取缓存（LRU，勿囤 9579 件） ================= */
  var BLOB_MAX = 48;
  var blobMap = new Map();
  var inflight = new Set();
  function useBlobUrl(path) {
    if (blobMap.has(path)) { var u = blobMap.get(path); blobMap.delete(path); blobMap.set(path, u); return u; }
    return null;
  }
  function evict() { while (blobMap.size > BLOB_MAX) { var k = blobMap.keys().next().value; var u = blobMap.get(k); blobMap.delete(k); try { URL.revokeObjectURL(u); } catch (_) {} } }
  function prefetch(path) {
    if (!path || blobMap.has(path) || inflight.has(path)) return;
    inflight.add(path);
    try {
      fetch(path, { cache: 'force-cache' }).then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.blob(); })
        .then(function (b) { if (b && b.size > 0) { blobMap.set(path, URL.createObjectURL(b)); evict(); } })
        .catch(function () {}).then(function () { inflight.delete(path); });
    } catch (_) { inflight.delete(path); }
  }
  function prefetchMany(paths) { (paths || []).forEach(prefetch); }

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
        if (el < 2500) { (global.requestAnimationFrame || setTimeout)(poll, 100); }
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

  /* ================= 播放 ================= */
  function play(item, opts) {
    stop();
    opts = opts || {};
    var info = { kind: item.kind, id: item.id, text: item.text || item.word || '',
      path: item.path || null, label: item.label || '', lang: opts.lang, src: null, _settled: false };
    current = info;
    resumeCtx();  // 同步在手势里唤醒 AudioContext（次要但无害）

    if (!info.path) { ttsFallback(info, 'no-audio-path'); return; }

    // 首选 DOM <audio> 同步起播（ctx suspended 也能出声，跨设备最稳）
    var cached = useBlobUrl(info.path);
    var a = new Audio();
    a.preload = 'auto';
    a.src = cached || info.path;
    current.el = a; current.src = 'dom';
    if (global.__jleSinkId && a.setSinkId) { try { a.setSinkId(global.__jleSinkId); } catch (_) {} }
    notify('start', info);
    a.onended = function () { if (repeat && current === info) play(item, opts); else notify('end', info); };
    a.onerror = function () { playViaWebAudio(info, opts); };  // DOM 解码/网络失败 → 换 Web Audio 引擎
    var p;
    try { p = a.play(); } catch (e) { playViaWebAudio(info, opts); return; }
    if (p && p.then) {
      p.then(function () {
        if (current !== info) return;
        notify('playing', info);
        if (!cached) prefetch(info.path);
      }).catch(function (err) {
        if (current !== info) return;
        var name = (err && err.name) || String(err);
        if (name === 'AbortError') return;               // 极快点两次，属正常打断
        if (name === 'NotAllowedError') notify('error', { info: info, reason: 'autoplay-blocked',
          msg: '浏览器拒绝自动播放：请先点一下页面任意处再点播放' });
        else playViaWebAudio(info, opts);                // 其它失败 → 换 Web Audio 引擎
      });
    } else { notify('playing', info); if (!cached) prefetch(info.path); }
  }

  // 备用引擎：Web Audio（BufferSource → Analyser → destination），顺带实测有无输出信号
  function playViaWebAudio(info, opts) {
    if (current !== info) return;
    var c = resumeCtx();
    if (!c) { ttsFallback(info, 'no-webaudio'); return; }
    var path = info.path;
    var ready = blobMap.has(path);   // 若有 blob，走它；否则 fetch
    (ready ? fetch(path).then(function (r) { return r.arrayBuffer(); })
           : fetch(path, { cache: 'force-cache' }).then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.arrayBuffer(); }))
      .then(function (ab) { return c.decodeAudioData(ab); })
      .then(function (buf) {
        if (current !== info) return;
        var src = c.createBufferSource(); src.buffer = buf;
        var an = c.createAnalyser(); an.fftSize = 2048;
        src.connect(an); an.connect(c.destination);
        current.bufferSource = src; current.analyser = an; info.src = 'webaudio';
        src.onended = function () { if (repeat && current === info) play({ kind: info.kind, id: info.id, text: info.text, path: path, label: info.label }, opts); else notify('end', info); };
        src.start(0);
        notify('playing', info);
        // 播 0.6s 实测输出峰值：0=「播了但没出声」(音量/设备)，非0=引擎正常
        meterPeak(an, 600).then(function (peak) {
          if (current !== info) return;
          info._peak = peak;
          if (peak <= 2) notify('silent', { info: info, reason: 'zero-output',
            msg: '已解码并在播，但输出峰值≈0——多半是【媒体音量为 0】或输出设备被静音，请查媒体音量条（不是铃声音量）' });
        });
      })
      .catch(function (e) { ttsFallback(info, 'decode:' + String(e && e.name || e)); });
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
  function diagnose(o) {
    o = o || {};
    var R = {};
    return new global.Promise(function (resolve) {
      // ① AudioContext 起没起来
      var c = resumeCtx();
      R.s1 = { name: '① 音频引擎 AudioContext',
        ok: !!c,
        state: c ? c.state : 'none',
        running: c ? (c.state === 'running') : false,
        sampleRate: c ? c.sampleRate : null,
        detail: c ? ('state=' + c.state + ' / ' + c.sampleRate + 'Hz（suspended 表示未被用户手势解锁）') : ('不支持或创建失败：' + (ctxError || 'unknown')) };

      var next = function () {
        // ② 播放 0.5s 测试音并读 Analyser 峰值
        if (!c) { R.s2 = { name: '② 输出信号峰值', ok: false, detail: '无 AudioContext，跳过' }; return step3(); }
        try {
          var osc = c.createOscillator(), an = c.createAnalyser(); an.fftSize = 2048;
          osc.type = 'sine'; osc.frequency.value = 440; osc.connect(an); an.connect(c.destination);
          osc.start();
          meterPeak(an, 500).then(function (peak) {
            try { osc.stop(); } catch (_) {}
            var audible = peak > 2;
            R.s2 = { name: '② 输出信号峰值', ok: audible, peak: peak,
              detail: '峰值偏差 ' + peak + '／128' + (audible ? '（有信号→引擎&输出通）'
                  : '（≈0：若你其实没听到＝媒体音量为0或输出设备静音；若听到了＝采集点未挂上，属自检局限）') };
            step3();
          });
        } catch (e) { R.s2 = { name: '② 输出信号峰值', ok: false, detail: '测试音失败：' + String(e && e.name || e) }; step3(); }
      };

      // ③ mp3 能否 fetch + 解码
      var step3 = function () {
        var p = (o.quick ? 'audio/word/w0001.mp3' : TEST_PATH);
        var chain = fetch(p, { cache: 'no-store' }).then(function (r) {
          if (!r.ok) throw new Error('HTTP ' + r.status);
          return r.arrayBuffer();
        });
        if (!c) { chain.then(function (ab) { R.s3 = { name: '③ 预置音频(mp3)', ok: true, bytes: ab.byteLength, detail: 'fetch 成功 ' + ab.byteLength + 'B（无 ctx 未做解码）' }).then(step4); })
          .catch(function (e) { R.s3 = { name: '③ 预置音频(mp3)', ok: false, detail: '拉取失败：' + String(e && e.name || e) }; step4(); }); return; }
        chain.then(function (ab) { return c.decodeAudioData(ab).then(function (buf) {
          R.s3 = { name: '③ 预置音频(mp3)', ok: true, bytes: ab.byteLength, dur: Math.round(buf.duration * 100) / 100,
            detail: 'fetch ' + ab.byteLength + 'B、解码 ' + buf.duration.toFixed(2) + 's ✓' };
        }); }).catch(function (e) { R.s3 = { name: '③ 预置音频(mp3)', ok: false, detail: 'fetch/解码失败：' + String(e && e.name || e) }; })
          .then(step4);
      };

      // ④ TTS 有无 en 声音 + 真跑一次 speak 采事件
      var step4 = function () {
        var ti = ttsInfo();
        probeTTS('hello').then(function (pt) {
          R.s4 = { name: '④ TTS 语音引擎', ok: ti.en > 0, total: ti.total, en: ti.en, enUS: ti.enUS,
            started: pt.started, errored: pt.errored, errorType: pt.errorType || '',
            detail: '共 ' + ti.total + ' 声音、en ' + ti.en + '、en-US ' + ti.enUS +
              (ti.sampleVoice ? ('、择用「' + ti.sampleVoice + '」') : '') +
              '；实测 speak("hello")：' + (pt.started ? '已起播' : '未起播') +
              (pt.errored ? ('、报错 ' + pt.errorType) : (pt.noEvent ? '、onstart 未触发' : '')) +
              (ti.en === 0 ? ' → 本机无英文语音引擎，降级路径不可用，只用预置音频' : '') };
          step5();
        });
      };

      // ⑤ 输出设备列表
      var step5 = function () {
        devicesInfo().then(function (dv) {
          R.s5 = { name: '⑤ 输出设备', ok: dv.supported && dv.outputs.length > 0, count: dv.outputs.length,
            setSink: dv.setSinkSupported,
            detail: (dv.supported ? ('audiooutput 设备 ' + dv.outputs.length + ' 个' + (dv.setSinkSupported ? '、支持 setSinkId 选输出' : '、不支持 setSinkId（多数安卓如此）'))
                : ('不可枚举：' + (dv.error || dv.note || '无 API'))) };
          R.conclusion = verdict(R);
          resolve(R);
        });
      };

      next();
    });
  }

  // 把五项收敛成一句人话结论 + 一个颜色档（ok/warn/bad）
  function verdict(R) {
    if (!R.s1.ok) return { cls: 'bad', text: '音频引擎不可用：本浏览器/WebView 无 AudioContext 或被禁用。建议换最新版 Chrome。' };
    if (R.s1.state === 'suspended') return { cls: 'warn', text: 'AudioContext 仍 suspended：需在真实点击里解锁（本面板已尝试唤醒；若仍停此项，说明你的浏览器手势策略很严，请再点一次「重新诊断」）。' };
    if (R.s3 && R.s3.ok === false) return { cls: 'bad', text: '预置 mp3 拉取/解码失败（网络或格式）——请检查网络或在能上网处再试。' };
    if (R.s2 && R.s2.ok === false) return { cls: 'warn', text: '引擎正常、mp3 可解码，但输出峰值≈0：最可能是【媒体音量为 0】或输出设备静音/蓝牙被占。请把系统「媒体」音量拉起来（不是铃声音量），或用外放再测一次。' };
    if (R.s4 && R.s4.en === 0) return { cls: 'warn', text: '预置音频通路正常，但本机没有英文 TTS 声音：一旦某词 mp3 缺失将无法降级朗读。建议只用预置音频，或安装 Google TTS。' };
    return { cls: 'ok', text: '五项全绿：音频引擎、输出信号、mp3 解码、TTS、输出设备均正常。若仍听不到，基本可断定是系统媒体音量/静音键。' };
  }

  function setSinkId(id) { global.__jleSinkId = id || null; }
  function setRepeat(v) { repeat = !!v; notify('repeat', repeat); }
  function isRepeat() { return repeat; }
  function getCurrent() { return current; }
  function on(fn) { listeners.push(fn); }
  function off(fn) { var i = listeners.indexOf(fn); if (i >= 0) listeners.splice(i, 1); }
  function notify(ev, data) { for (var i = 0; i < listeners.length; i++) { try { listeners[i](ev, data); } catch (_) {} } }

  global.Audio = {
    play: play, stop: stop, setRepeat: setRepeat, isRepeat: isRepeat, getCurrent: getCurrent,
    on: on, off: off, speakText: speakText,
    prefetch: prefetch, prefetchMany: prefetchMany,
    probe: probe, diagnose: diagnose, ttsInfo: ttsInfo, probeTTS: probeTTS, devicesInfo: devicesInfo,
    ctxState: function () { var c = ensureCtx(); return c ? c.state : (ctxError || 'none'); },
    setSinkId: setSinkId, TEST_PATH: TEST_PATH, BLOB_MAX: BLOB_MAX
  };
})(window);
