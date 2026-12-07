/* audio.js — 优先播放 mp3（edge-tts 生成），失败或不存在时降级到 speechSynthesis */
(function (global) {
  let current = null;      // {kind, id, text, path, src}
  let repeat = false;
  const listeners = [];

  const state = { ttsReady: false, voices: [] };
  function pickVoice() {
    if (!('speechSynthesis' in global)) return null;
    const vs = global.speechSynthesis.getVoices();
    state.voices = vs;
    // 优先 en-US Google/自然
    return vs.find((v) => v.lang && /^en[-_]US/i.test(v.lang) && /google|natural/i.test(v.name))
        || vs.find((v) => v.lang && /^en[-_]US/i.test(v.lang))
        || vs.find((v) => /^en/i.test(v.lang || '')) || null;
  }
  if ('speechSynthesis' in global) {
    pickVoice();
    global.speechSynthesis.onvoiceschanged = pickVoice;
    state.ttsReady = true;
  }

  function speakText(text, lang) {
    if (!state.ttsReady) return false;
    try {
      global.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      const v = pickVoice();
      if (v) u.voice = v;
      u.lang = lang || 'en-US';
      u.rate = 0.95;
      u.pitch = 1.0;
      global.speechSynthesis.speak(u);
      return true;
    } catch (_) { return false; }
  }

  async function play(item, opts) {
    stop();
    opts = opts || {};
    const info = { kind: item.kind, id: item.id, text: item.text || item.word || '', path: item.path || null, label: item.label || '' };
    current = info;
    notify('start', info);
    if (item.path) {
      try {
        const res = await fetch(item.path, { cache: 'default' });
        if (!res.ok) throw new Error(res.status);
        const blob = await res.blob();
        if (blob.size === 0) throw new Error('empty');
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        current.audio = audio;
        current.src = 'mp3';
        audio.onended = () => {
          if (repeat) play(item, opts);
          else notify('end', info);
        };
        audio.onerror = () => {
          URL.revokeObjectURL(url);
          current.src = 'fallback';
          speakText(info.text, opts.lang);
          notify('fallback', info);
        };
        await audio.play();
        notify('playing', info);
        return;
      } catch (err) {
        // 走降级
      }
    }
    current.src = 'fallback';
    speakText(info.text, opts.lang);
    notify('playing', info);
  }

  function stop() {
    if (current && current.audio) { try { current.audio.pause(); } catch (_) {} }
    if (state.ttsReady) { try { global.speechSynthesis.cancel(); } catch (_) {} }
    current = null;
    notify('stop', null);
  }
  function setRepeat(v) { repeat = !!v; notify('repeat', repeat); }
  function isRepeat() { return repeat; }
  function getCurrent() { return current; }
  function on(fn) { listeners.push(fn); }
  function notify(ev, data) { listeners.forEach((f) => { try { f(ev, data); } catch (_) {} }); }

  global.Audio = { play, stop, setRepeat, isRepeat, getCurrent, on, speakText };
})(window);
