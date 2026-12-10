/* letters.js — 字母模块：字母学习 + 笔顺动态图 + 大小写对照 + 例词图 + 发音
 * 无第三方库、无网络依赖；纯内联 SVG + stroke-dashoffset 逐笔动画。
 * 与 app.js 解耦：UI/Data/AppAudio 走全局，go 由 app.js 传入。
 */
(function (global) {
  var UI = global.UI, Data = global.Data, Audio = global.AppAudio;
  var SVGNS = 'http://www.w3.org/2000/svg';
  var RM = false;
  try { RM = !!(global.matchMedia && global.matchMedia('(prefers-reduced-motion: reduce)').matches); } catch (_) {}

  var _cache = null;
  var _ltBtn = null;
  // 字母页发音按钮的按下态反馈：先 play 再加 is-tap（绝不被自身 stop 同帧抹掉）；
  // 与 app.js 的 _activeBtn 相互独立，各管各的按钮。
  if (Audio.on) {
    Audio.on(function (ev, info) {
      if (!_ltBtn) return;
      if (ev === 'error' || ev === 'silent') { _ltBtn.classList.remove('is-tap', 'is-play'); _ltBtn.classList.add('is-fail'); return; }
      if (ev === 'playing') { _ltBtn.classList.remove('is-tap', 'is-fail'); _ltBtn.classList.add('is-play'); }
      else if (ev === 'end') { _ltBtn.classList.remove('is-tap', 'is-play'); _ltBtn.classList.add('is-done'); var b = _ltBtn; later(function () { b.classList.remove('is-done'); }, 1200); }
      else if (ev === 'stop') { _ltBtn.classList.remove('is-play'); }
    });
  }
  function lplay(btn, item) {
    _ltBtn = btn || null;
    Audio.play(item, { lang: 'en-US' });                       // 先出声（内部同步 new+play）
    if (btn) { btn.classList.remove('is-play', 'is-done', 'is-fail'); btn.classList.add('is-tap'); }  // 加态在 play 之后
  }
  async function letters() {
    if (_cache) return _cache;
    _cache = await Data.loadLetters();
    return _cache;
  }
  function meta() {
    // upperViewBox / lowerViewBox 存在 letters.json 顶层；兜底常量
    var d = { upper: '0 0 100 130', lower: '0 0 100 145' };
    try { if (Data.State.letters.raw) { d.upper = Data.State.letters.raw.upperViewBox || d.upper; d.lower = Data.State.letters.raw.lowerViewBox || d.lower; } } catch (_) {}
    return d;
  }

  /* ---------- 播放器状态（离开路由时清理） ---------- */
  var _timers = [];
  function clearTimers() { _timers.forEach(function (t) { clearTimeout(t); }); _timers = []; _ltBtn = null; }
  function later(fn, ms) { var t = setTimeout(fn, ms); _timers.push(t); return t; }

  /* ---------- 单个字母笔顺 SVG（含淡色引导底 + 逐笔动画前景） ---------- */
  function strokeSvg(strokes, viewBox) {
    var svg = document.createElementNS(SVGNS, 'svg');
    svg.setAttribute('viewBox', viewBox);
    svg.setAttribute('class', 'lt-svg');
    svg.setAttribute('role', 'img');
    var g1 = document.createElementNS(SVGNS, 'g'); g1.setAttribute('class', 'lt-guide');
    var g2 = document.createElementNS(SVGNS, 'g'); g2.setAttribute('class', 'lt-ink');
    var numG = document.createElementNS(SVGNS, 'g'); numG.setAttribute('class', 'lt-num');
    strokes.forEach(function (s, i) {
      var a = document.createElementNS(SVGNS, 'path');
      a.setAttribute('d', s.d); a.setAttribute('class', 'lt-guide-path');
      g1.appendChild(a);
      var b = document.createElementNS(SVGNS, 'path');
      b.setAttribute('d', s.d); b.setAttribute('class', 'lt-ink-path'); b.setAttribute('data-i', i);
      g2.appendChild(b);
    });
    svg.appendChild(g1); svg.appendChild(g2); svg.appendChild(numG);
    return svg;
  }
  // 测量每笔长度，设为「隐藏」态（动画从第 0 笔逐笔描出）
  function prime(inks, reveal) {
    inks.forEach(function (p) {
      var len = 0;
      try { len = p.getTotalLength(); } catch (e) { len = 0; }
      if (!isFinite(len) || len <= 0) len = 300;      // 兜底：取不到长度也不崩，给个足够大的值
      p.dataset.len = String(len);
      if (reveal) { p.style.strokeDasharray = len; p.style.strokeDashoffset = '0'; p.style.transition = 'none'; }
      else { p.style.strokeDasharray = len; p.style.strokeDashoffset = len; p.style.transition = 'none'; }
    });
  }

  /* ---------- 列表页（26 宫格总览） ---------- */
  async function renderList(app, go) {
    clearTimers();
    app.appendChild(UI.h('h2', { class: 'sec-title' }, '🔤 字母 · Alphabet'));
    var arr;
    try { arr = await letters(); } catch (e) {
      app.appendChild(UI.h('div', { class: 'empty-state' }, UI.h('div', { class: 'em' }, '📭'),
        UI.h('div', null, '字母数据未加载：' + String(e && e.message || e)))); return;
    }
    if (!arr || !arr.length) {
      app.appendChild(UI.h('div', { class: 'empty-state' }, UI.h('div', { class: 'em' }, '📭'),
        UI.h('div', null, '字母数据尚未生成，请先运行 tools/pick_letter_words.py'))); return;
    }
    app.appendChild(UI.h('p', { class: 'lt-lead' }, '点一个字母，看它怎么写、听它怎么读、认它的例词。共 ' + arr.length + ' 个字母。'));
    var grid = UI.h('div', { class: 'lt-grid' });
    arr.forEach(function (L, idx) {
      var done = Data.isDone('letters', L.id);
      var seen = !!(Data.State.progress.seen.letters || {})[L.id];
      var tile = UI.h('button', { class: 'lt-tile' + (done ? ' is-done' : seen ? ' is-seen' : ''), 'data-s-kind': 'letters', 'data-s-id': L.id, onclick: function () { go('letter', { id: L.id }); } },
        UI.h('div', { class: 'lt-tile-letter' }, L.letter, UI.h('span', { class: 'lt-tile-lower' }, L.lower)),
        UI.h('div', { class: 'lt-tile-word' }, L.word ? (L.word) : (L.pendingImage ? '🔜' : '—')),
        done ? UI.h('div', { class: 'lt-tile-flag' }, '✓') : null
      );
      grid.appendChild(tile);
    });
    app.appendChild(grid);
  }

  /* ---------- 单字母详情 ---------- */
  async function renderDetail(app, id, go) {
    clearTimers();
    var arr = await letters();
    var L = arr.find(function (x) { return x.id === id; });
    if (!L) { app.appendChild(UI.h('div', { class: 'empty-state' }, '未找到该字母')); return; }
    Data.markSeen('letters', id);
    if (Audio.prefetchMany) Audio.prefetchMany([L.nameAudio, L.wordAudio].filter(Boolean));

    app.appendChild(UI.h('button', { class: 'btn-back', onclick: function () { go('letters'); } }, '← 返回字母表'));

    // 上/下字母导航 + 本页字母同屏一行（12-10 用户口径：上/下一个字母跟本页字母同一行，
    // 去掉 7/26 计数，省一行）。取序源仍＝离开字母表那一刻 DOM 里的真实顺序，首/尾禁用不绕回。
    var byId = {}; arr.forEach(function (x) { byId[x.id] = x; });
    var navRow = global.JLE.mkNavRow('letters', id, {
      cls: 'lt-nav',
      labelOf: function (nid) { return (byId[nid] && byId[nid].letter) || nid; },
      noCount: true,
    });
    var prevBtn = navRow.querySelector('[data-role="nav-prev"]');
    var nextBtn = navRow.querySelector('[data-role="nav-next"]');
    var navNote = navRow.querySelector('.nav-note');
    app.appendChild(UI.h('div', { class: 'lt-hero-row' },
      prevBtn,
      UI.h('div', { class: 'lt-hero' },
        UI.h('span', { class: 'lt-hero-up' }, L.letter),
        UI.h('span', { class: 'lt-hero-lower' }, L.lower)),
      nextBtn
    ));
    if (navNote) app.appendChild(navNote);

    var vb = meta();
    // （大字大小写对照已并入上方 hero-row，不再单独占一行）

    // ===== 笔顺动画区 =====
    var panelUp = strokeSvg(L.strokes.upper, vb.upper);
    var panelLow = strokeSvg(L.strokes.lower, vb.lower);
    var stage = UI.h('div', { class: 'lt-stage' },
      UI.h('div', { class: 'lt-cell' }, UI.h('div', { class: 'lt-cell-cap' }, '大写 ' + L.letter), panelUp),
      UI.h('div', { class: 'lt-cell' }, UI.h('div', { class: 'lt-cell-cap' }, '小写 ' + L.lower), panelLow)
    );
    var status = UI.h('div', { class: 'lt-status', 'aria-live': 'polite' }, '');

    var playBtn = UI.h('button', { class: 'btn lt-play', 'aria-pressed': 'false' }, '▶ 看笔顺');
    var resetBtn = UI.h('button', { class: 'btn secondary lt-reset' }, '↺ 重来');

    // 收集全部前景笔画（大写在前、小写在后），一笔一笔描
    var inks = [].slice.call(panelUp.querySelectorAll('.lt-ink-path'))
      .concat([].slice.call(panelLow.querySelectorAll('.lt-ink-path')));
    var totalStrokes = inks.length;

    function showStatic() { prime(inks, true); status.textContent = '静态显示（本设备已开「减弱动效」，笔顺为完整字形）'; playBtn.disabled = true; playBtn.textContent = '静态字形'; }

    var state = { i: 0, paused: false, playing: false };
    function step() {
      if (state.paused) { status.textContent = '已暂停 · 点「▶ 继续」'; return; }
      if (state.i >= inks.length) {
        state.playing = false; playBtn.setAttribute('aria-pressed', 'false'); playBtn.textContent = '▶ 看笔顺';
        status.textContent = '写完啦！共 ' + totalStrokes + ' 笔（大写' + L.strokes.upper.length + '＋小写' + L.strokes.lower.length + '）';
        return;
      }
      var p = inks[state.i];
      playBtn.setAttribute('aria-pressed', 'true');
      p.style.transition = 'stroke-dashoffset 0.75s ease';
      // 强制重排确保过渡生效
      void p.getBoundingClientRect();
      p.style.strokeDashoffset = '0';
      var i0 = state.i, Lu = L.strokes.upper.length, isUp = i0 < Lu, sub = isUp ? i0 : i0 - Lu;
      var dirTxt = (L.strokes[isUp ? 'upper' : 'lower'][sub] || {}).dir || '';
      var label = isUp ? ('大写第 ' + (i0 + 1) + ' 笔') : ('小写第 ' + (sub + 1) + ' 笔');
      status.textContent = '第 ' + (i0 + 1) + '/' + totalStrokes + ' 笔 · ' + label + ' · ' + dirTxt;
      state.i++;
      later(step, 820);
    }
    function play() {
      // 播放中再点＝暂停；暂停中再点＝继续；写完/未开始再点＝重播（一个按钮，触摸可发现）
      if (state.playing && !state.paused) {
        state.paused = true; playBtn.textContent = '▶ 继续'; playBtn.setAttribute('aria-pressed', 'false');
        status.textContent = '已暂停 · 点「▶ 继续」'; return;
      }
      if (state.paused) { state.paused = false; state.playing = true; playBtn.textContent = '⏸ 暂停'; playBtn.setAttribute('aria-pressed', 'true'); step(); return; }
      if (state.i === 0 || state.i >= inks.length) { prime(inks, false); state.i = 0; }
      state.playing = true; state.paused = false; playBtn.textContent = '⏸ 暂停'; step();
    }
    function reset() { clearTimers(); prime(inks, false); state.i = 0; state.paused = false; state.playing = false; playBtn.setAttribute('aria-pressed', 'false'); playBtn.textContent = '▶ 看笔顺'; status.textContent = ''; }

    playBtn.onclick = play;
    resetBtn.onclick = reset;

    app.appendChild(UI.h('div', { class: 'lt-write' },
      UI.h('div', { class: 'lt-write-title' }, '✍️ 怎么写 · 笔顺'),
      // 12-10 用户口径：笔顺说明小字与笔顺图并排（右侧栏，含逐笔状态），省一行
      UI.h('div', { class: 'lt-write-top' },
        stage,
        UI.h('div', { class: 'lt-side' },
          status,
          UI.h('div', { class: 'lt-note' }, '笔顺：' + (L.strokeOrderNote || ''))
        )
      ),
      UI.h('div', { class: 'lt-controls' }, playBtn, resetBtn)
    ));

    // 初始化：减弱动效→静态；否则隐藏待动画（12-10 用户口径：空闲提示不显示，省一行）
    if (RM) { showStatic(); } else { prime(inks, false); status.textContent = ''; }

    // ===== 例词区：图 + 词 + 中文 + 发音 =====
    var wordImg;
    if (L.wordImage && !L.pendingImage) {
      wordImg = UI.h('img', { class: 'lt-word-img', loading: 'lazy', src: L.wordImage, alt: L.word || '',
        onerror: function (e) { e.target.replaceWith(UI.h('div', { class: 'lt-word-pending' }, '🖼️', UI.h('div', null, '这张图加载失败，稍后重试'))); } });
    } else {
      wordImg = UI.h('div', { class: 'lt-word-pending' }, '🔜',
        UI.h('div', null, (L.pendingImage ? '这张图还在路上' : '例词图待补')));
    }
    var canPlayName = !!L.nameAudio;
    var nameBtn = UI.h('button', { class: 'btn lt-play', 'aria-pressed': 'false',
      onclick: function (e) {
        if (!canPlayName) { UI.toast('字母名音频待生成（服务恢复后补齐）', 3600); e.currentTarget.classList.add('is-fail'); return; }
        lplay(e.currentTarget, { kind: 'letter-name', id: L.id, text: L.nameText, path: L.nameAudio, label: L.letter + ' 的字母名' });
      } }, '🔤 字母名');

    var wordBtn;
    if (L.wordAudio && !L.pendingAudioWord) {
      wordBtn = UI.h('button', { class: 'btn secondary lt-play', 'aria-pressed': 'false',
        onclick: function (e) { lplay(e.currentTarget, { kind: 'letter-word', id: L.id, text: L.word, path: L.wordAudio, label: (L.word || '') + ' 例词' }); } }, '🗣️ 例词');
    } else {
      wordBtn = UI.h('button', { class: 'btn secondary lt-play', 'aria-pressed': 'false',
        onclick: function (e) { UI.toast('例词音频待生成', 3200); e.currentTarget.classList.add('is-fail'); } }, '🗣️ 例词（待生成）');
    }
    // 跟读：与单词/句子共用同一套 toggle（再点一次＝关），状态单一事实源＝AppAudio.isRepeat()
    // 旧写法只有 Audio.setRepeat(true)、关闭入口只剩 dock 的 🔁，实测「点了关不掉」即此
    var repeatBtn = global.JLE.mkRepeatBtn({
      cls: 'lt-play',
      playFn: lplay,
      playOpts: { lang: 'en-US' },
      canPlay: function (b) {
        if (L.wordAudio && !L.pendingAudioWord) return true;
        UI.toast('例词音频待生成', 3000);
        if (b) b.classList.add('is-fail');
        return false;
      },
      makeItem: function () { return { kind: 'letter-word', id: L.id, text: L.word, path: L.wordAudio, label: (L.word || '') + ' 跟读' }; },
    });

    var favBtn = UI.h('button', { class: 'btn btn-fav', 'aria-pressed': Data.isFav('letters', id) ? 'true' : 'false' }, Data.isFav('letters', id) ? '⭐ 已收藏' : '☆ 收藏');
    favBtn.onclick = function (e) { var v = Data.toggleFav('letters', id); e.currentTarget.setAttribute('aria-pressed', v ? 'true' : 'false'); e.currentTarget.textContent = v ? '⭐ 已收藏' : '☆ 收藏'; UI.toast(v ? '已收藏' : '已取消收藏'); };
    var doneBtn = UI.h('button', { class: 'btn secondary btn-done', 'aria-pressed': Data.isDone('letters', id) ? 'true' : 'false' }, Data.isDone('letters', id) ? '✓ 已学会' : '○ 标记学会');
    doneBtn.onclick = function (e) { var v = Data.toggleDone('letters', id); e.currentTarget.setAttribute('aria-pressed', v ? 'true' : 'false'); e.currentTarget.textContent = v ? '✓ 已学会' : '○ 标记学会'; UI.toast(v ? ('已学会 ' + L.letter + ' 🎉') : ('已取消学会 ' + L.letter)); };

    app.appendChild(UI.h('div', { class: 'lt-wordcard' },
      UI.h('div', { class: 'lt-word-visual' }, wordImg),
      UI.h('div', { class: 'lt-word-body' },
        UI.h('div', { class: 'lt-word-en' }, (L.word || '—')),
        L.zh ? UI.h('div', { class: 'lt-word-zh' }, L.zh) : null,
        L.word ? null : UI.h('div', { class: 'lt-word-pending-sm' }, '这个词的图/音还在路上'),
        UI.h('div', { class: 'lt-word-actions' }, nameBtn, wordBtn, repeatBtn, favBtn, doneBtn)
      )
    ));

    // 音频失败可见（字母名/例词若设备取不到，走 AppAudio 事件 → app.js 已 toast；此处补 dock）
    return function () { clearTimers(); };
  }

  global.Letters = { renderList: renderList, renderDetail: renderDetail, clearTimers: clearTimers };
})(window);
