/* app.js — 主逻辑：路由 + 首页 + 单词/语句/故事 + 收藏/进度 */
(function () {
  const { h, clear, toast, debounce, escapeAttr } = UI;
  const $app = document.getElementById('app');
  // audio.js 不再覆盖 window.Audio（原生构造器保留）；命名空间在 window.AppAudio。
  // 本文件 29 处 Audio.* 调用通过下面的别名指向 AppAudio，一行不用改；new <audio> 用原生 NativeAudio。
  var Audio = window.AppAudio;
  var NativeAudio = window.Audio;
  // 与 sw.js 的 VERSION 保持一致；每次改 sw 版本同步改这里，页脚会显示，便于确认设备命中哪版
  var APP_VERSION = 'jiale-v1.1.17';
  // 「我的」页升级检查的数据源：网页版用相对路径（即 Pages 本身）；壳内相对路径拿到的是
  // 随包副本（永远等于当前构建、永远「已是最新」），必须读线上清单（Pages→CDN 双源，取不到即如实报离线）
  var IS_APK_SHELL = /[?&]apk=1/.test(location.search) || location.host === 'jiale.appassets.local';

  // 外层硬超时保险：Promise.race，避免任何异步链整体不 resolve 时面板卡死
  function withTimeout(p, ms) {
    return Promise.race([
      Promise.resolve(p).then(function (v) { return { ok: true, val: v }; },
                              function (e) { return { ok: false, err: String(e && e.message || e) }; }),
      new Promise(function (r) { setTimeout(function () { r({ ok: false, timeout: true }); }, ms); })
    ]);
  }

  const TOPIC_META = {
    animals:  { label: '动物',   emoji: '🐶' },
    food:     { label: '食物',   emoji: '🍎' },
    family:   { label: '家人',   emoji: '👨‍👩‍👧' },
    school:   { label: '学校',   emoji: '🏫' },
    colors:   { label: '颜色',   emoji: '🎨' },
    body:     { label: '身体',   emoji: '🖐️' },
    nature:   { label: '自然',   emoji: '🌳' },
    transport:{ label: '交通',   emoji: '🚗' },
    home:     { label: '家庭',   emoji: '🏠' },
    clothing: { label: '衣物',   emoji: '👕' },
    action:   { label: '动作',   emoji: '🏃' },
    feeling:  { label: '情感',   emoji: '😊' },
    time:     { label: '时间',   emoji: '⏰' },
    numbers:  { label: '数字',   emoji: '🔢' },
    other:    { label: '其他',   emoji: '📘' },
  };

  let route = { name: 'home' };

  /* ---------- 跟读（repeat）按钮：单一事实源＝Audio.isRepeat() ----------
   * 旧缺陷：卡上「🔁 跟读」onclick 只有 Audio.setRepeat(true)，全仓唯一关闭入口在播放坞
   * #dock-repeat，用户够不着 → 体验就是「点了关不掉」；且 repeat 是 audio.js 模块级全局，
   * 不随路由复位 → 切页/切下一个词后上一条仍在无限重播。
   * 现在：再点一次＝关（setRepeat(false) + Audio.stop()，关闭不再重新起播）；
   *       开启时才走同步起播（playFn→Audio.play 在点击栈里 new+play，iOS/鸿蒙手势授权不丢）；
   *       dock 的 🔁 与卡上按钮共用 paintAllRepBtns() 刷同一状态，不各画各的。
   */
  function paintRepBtn(b, on) {
    if (!b) return;
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    b.textContent = on ? '🔁 跟读中（点一下停）' : '🔁 跟读';
    b.title = on ? '跟读：开（再点一下停）' : '跟读：关';
    b.classList.toggle('is-repeat', !!on);
  }
  function paintAllRepBtns() {
    var on = !!(window.AppAudio && AppAudio.isRepeat());
    var list = document.querySelectorAll('[data-role="repeat-btn"]');
    for (var i = 0; i < list.length; i++) paintRepBtn(list[i], on);
  }
  function mkRepeatBtn(o) {
    var b = h('button', {
      class: 'btn secondary play-btn' + (o.cls ? ' ' + o.cls : ''),
      'data-role': 'repeat-btn', 'aria-pressed': Audio.isRepeat() ? 'true' : 'false',
    }, '🔁 跟读');
    paintRepBtn(b, Audio.isRepeat());
    b.onclick = function (e) {
      var btn = e.currentTarget;
      if (o.canPlay && !o.canPlay(btn)) return;        // 缺音频等前置：由调用方给可见提示，不改 repeat 态
      var on = !Audio.isRepeat();
      Audio.setRepeat(on);                            // notify('repeat') → dock 与本组按钮一起刷
      if (on) (o.playFn || playBtn)(btn, o.makeItem(), o.playOpts || { lang: 'en-US' });
      else { Audio.stop(); btn.classList.remove('is-tap', 'is-play', 'is-press'); }
      paintAllRepBtns();
      toast(on ? '跟读：开（再点一下停）' : '跟读：已停');
    };
    return b;
  }

  /* ---------- 换内容即停：切模块 / 进出详情 / 切下一个词句故事 / 滑切词 全走这里 ----------
   * repeat 是 audio.js 的模块级全局，不随路由复位就会跨页循环；故事「通听全文」另用
   * _storyEl 独立通道，必须一起停，否则离开故事页还在逐句念。
   */
  function resetPlaybackForNewContent() {
    try { if (Audio.isRepeat()) Audio.setRepeat(false); } catch (_) {}
    try { if (typeof stopStoryPlaylist === 'function') stopStoryPlaylist(); } catch (_) {}
    try { Audio.stop(); } catch (_) {}
  }

  /* ---------- 列表现场：实际渲染顺序 + 滚动位置 ----------
   * 取序只认「离开列表那一刻 DOM 里真正渲染出来的卡片顺序」（含筛选/搜索结果），
   * 绝不退回 Data 的全量序——筛选态下全量序会让前后跳错条目。
   * 顺序按 kind 分桶（收藏页同时含单词与字母，故按卡片自带的 data-s-kind 归类）；
   * 滚动位置按列表路由名分桶。拿不到序时按钮禁用并写明原因，不静默瞎跳。
   */
  var listOrders = {};
  var listScroll = {};
  /* 用户 12-10 改口径：由「切模块 tab 全局归位」升级为「分模块各自记位置」。
   * 只有四个列表路由参与记忆；首页/收藏/进度等非列表页仍按原逻辑每次归顶。
   * 取序（listOrders）不受此限制——它按 DOM 里的卡片归类，收藏页里的单词卡照样能拿到序。 */
  var SCROLL_ROUTES = { words: 1, sentences: 1, stories: 1, letters: 1 };
  var KIND_OF_ROUTE = { word: 'words', sentence: 'sentences', story: 'stories', letter: 'letters' };
  var ROUTE_OF_KIND = { words: 'word', sentences: 'sentence', stories: 'story', letters: 'letter' };
  var pendingScroll = null;

  function captureListContext() {
    var nodes = $app.querySelectorAll('[data-s-id]');
    if (!nodes.length) return;                     // 详情页没有列表卡片：保留上一次抓到的序
    var byKind = {};
    for (var i = 0; i < nodes.length; i++) {
      var k = nodes[i].getAttribute('data-s-kind'), id = nodes[i].getAttribute('data-s-id');
      if (!k || !id) continue;
      (byKind[k] = byKind[k] || []).push(id);
    }
    Object.keys(byKind).forEach(function (k) { listOrders[k] = byKind[k]; });
  }
  function applyScroll(y) {
    try { $app.scrollTop = y; } catch (_) {}       // 真实滚动容器是 main#app（window.scrollTo 对本页无效）
    try { if (document.scrollingElement) document.scrollingElement.scrollTop = y; } catch (_) {}
  }
  function applyPendingScroll() { if (pendingScroll != null) applyScroll(pendingScroll); }
  function neighbour(kind, id, dir) {
    var ord = listOrders[kind];
    if (!ord || !ord.length) return { err: 'no-order' };
    var i = ord.indexOf(id);
    if (i < 0) return { err: 'not-in-order', total: ord.length };
    var j = i + dir;
    if (j < 0 || j >= ord.length) return { edge: true, index: i, total: ord.length };
    return { id: ord[j], index: j, total: ord.length };
  }
  /* 详情页「上一个 / 下一个」：与点卡片走同一条 go(详情,{id})，
   * 于是收藏/已学会刷态、跟读停播、底色态类都自动跟着对。 */
  function mkNavRow(kind, id, o) {
    o = o || {};
    var row = h('div', { class: 'nav-row' + (o.cls ? ' ' + o.cls : '') });
    var prev = neighbour(kind, id, -1), next = neighbour(kind, id, 1);
    function mkStep(dir, res, label) {
      var b = h('button', { class: 'btn secondary nav-step', 'data-role': dir < 0 ? 'nav-prev' : 'nav-next', 'aria-label': label },
        (dir < 0 ? '← 上一个' : '下一个 →'));
      if (o.labelOf && res.id) b.textContent = dir < 0 ? '← ' + o.labelOf(res.id) : o.labelOf(res.id) + ' →';
      if (res.err || res.edge) {
        b.disabled = true;
        b.setAttribute('aria-disabled', 'true');
        b.title = res.err === 'no-order' ? '没拿到当前列表的显示顺序，暂时无法定位' + label
          : res.err === 'not-in-order' ? '这条不是从列表点进来的，暂时无法定位' + label
            : (dir < 0 ? '已经是第一个' : '已经是最后一个');
      } else {
        b.title = label;
        b.onclick = function () { go(ROUTE_OF_KIND[kind], { id: res.id }); };
      }
      return b;
    }
    var ord = listOrders[kind] || [];
    var idx = ord.indexOf(id);
    var pos = (idx >= 0 && ord.length) ? ((idx + 1) + ' / ' + ord.length) : '— / —';
    row.appendChild(mkStep(-1, prev, '上一个'));
    if (!o.noCount) row.appendChild(h('span', { class: 'nav-pos', 'data-role': 'nav-pos' }, pos));
    row.appendChild(mkStep(1, next, '下一个'));
    if (prev.err || next.err) row.appendChild(h('span', { class: 'nav-note' },
      (prev.err === 'no-order' || next.err === 'no-order') ? '（没拿到列表显示顺序，前后暂不可用）' : '（这条不是从列表点进来的，前后暂不可用）'));
    return row;
  }

  /* 空态文案必须区分「加载失败」与「真没数据」。
   * file:// 下 fetch 被 CORS 拦时旧文案写「数据尚未生成」，把故障说成没数据，
   * 害得排查从打包查起（12-10 APK 实拍实证：包里 30 个分片齐全、index 路径也对）。 */
  function emptyDataState(label) {
    var err = (window.Data && Data.getLastError) ? Data.getLastError() : null;
    var kids = [h('div', { class: 'em' }, err ? '⚠️' : '📭'),
      h('div', null, err ? (label + '加载失败（不是没有数据）') : (label + '数据尚未生成，请先运行 tools/build.py'))];
    if (err) kids.push(h('div', { class: 'diag-detail' }, '原因：' + err));
    kids.push(h('div', { class: 'diag-detail' },
      '环境：' + location.protocol + '//' + (location.host || '本地文件') +
      ' · 分片靠 fetch 读取；file:// 需 WebView 允许本地文件互访，APK 请用「进度页 → 数据自检」核对四模块条数'));
    return h('div', { class: 'empty-state' }, kids);
  }

  /* 播放按钮状态反馈（缺陷：按下态曾被 stop 自抹 + start 无分支导致状态真空） */
  let _activeBtn = null;
  function diagStr(diag) {
    if (!diag) return '';
    return ' [r' + diag.readyState + ' n' + diag.networkState + ' t' + diag.currentTime +
           ' err' + (diag.errcode == null ? '-' : diag.errcode) +
           ' d' + (diag.duration == null ? '?' : diag.duration) + (diag.paused ? ' paused' : '') + ']';
  }
  function playBtn(btn, item, opts) {
    _activeBtn = btn || null;
    Audio.play(item, opts);                     // 先跑：内部 stop/start 同步发生
    // 按下态加在 Audio.play 之后，stop 自抹只作用于上一次，绝不抹掉本次点击帧
    if (btn) { btn.classList.remove('is-play', 'is-done', 'is-fail'); btn.classList.add('is-tap'); }
  }
  Audio.on(function (ev, info) {
    // 失败/降级必须先无条件给文字（不因没绑按钮而静默）——满足“任一步失败/挂起数秒内可读结论”
    if (ev === 'error' || ev === 'silent') {
      const payload = info || {};
      const msg = (payload.msg || payload.reason || '播放失败：未知原因') + (payload.diag ? diagStr(payload.diag) : '');
      toast('✗ ' + msg, 4600);
      if (_activeBtn) { _activeBtn.classList.remove('is-tap', 'is-press', 'is-play'); _activeBtn.classList.add('is-fail'); }
      return;
    }
    if (!_activeBtn) return;
    const b = _activeBtn;
    if (ev === 'start') { /* 保持 is-tap；dock 显示“取音频…” */ }
    else if (ev === 'playing') { b.classList.remove('is-tap', 'is-press'); b.classList.add('is-play'); }
    else if (ev === 'end') { b.classList.remove('is-tap', 'is-play'); b.classList.add('is-done'); setTimeout(function () { b.classList.remove('is-done'); }, 1200); }
    else if (ev === 'stop') { b.classList.remove('is-play', 'is-press', 'is-done'); }
  });

  // 六类条目/生词表发音入口：优先用数据里的 x.audio（syn/ant/similar 已回填 audio/word/<id>.mp3，零成本），
  // 其次按 id 兜底推 path，都没有才回落 TTS。
  function playEntry(x) {
    if (typeof x === 'string') { Audio.speakReport(x); return; }
    var text = (x && (x.word || x.en || x.value)) || '';
    var path = (x && x.audio) || (x && x.id ? 'audio/word/' + x.id + '.mp3' : null);
    if (path) Audio.play({ kind: 'extra', id: x && x.id, text: text, path: path, label: text }, { lang: 'en-US' });
    else Audio.speakReport(text);
  }

  /* 收藏 / 已学会 通用按钮（四类行为与视觉完全一致，点后立即改文案，不靠 aria-pressed 单独驱动） */
  /* ---------- 卡片学习态底色 ----------
   * 挂在卡片根元素（.card / .detail-hero）上的 is-learned / is-fav，由 Data.isDone / Data.isFav
   * （localStorage 持久化）驱动，跟 playBtn 那一闪而过的 .is-done（1.2s 后摘掉）是两回事。
   * 绑定表随 render() 重置，避免旧 DOM 的钩子堆积；点按钮后 refreshStateClasses() 让当前屏
   * 上所有已绑元素即时改底色——含「取消学会」的即时回退，不依赖重新进页。
   */
  var _stateHooks = [];
  function syncStateClass(el, kind, id) {
    if (!el) return;
    el.classList.toggle('is-learned', !!Data.isDone(kind, id));
    el.classList.toggle('is-fav', !!Data.isFav(kind, id));
  }
  function bindStateClass(el, kind, id) {
    if (!el || !id) return el;
    el.setAttribute('data-s-kind', kind);
    el.setAttribute('data-s-id', id);
    _stateHooks.push([el, kind, id]);
    syncStateClass(el, kind, id);
    return el;
  }
  function refreshStateClasses() {
    for (var i = 0; i < _stateHooks.length; i++) {
      try { syncStateClass(_stateHooks[i][0], _stateHooks[i][1], _stateHooks[i][2]); } catch (_) {}
    }
  }
  function mkFavBtn(kind, id) {
    var on = Data.isFav(kind, id);
    var b = h('button', { class: 'btn btn-fav', 'aria-pressed': on ? 'true' : 'false' },
      on ? '⭐ 已收藏' : '☆ 收藏');
    b.onclick = function (e) {
      var v = Data.toggleFav(kind, id);
      e.currentTarget.setAttribute('aria-pressed', v ? 'true' : 'false');
      e.currentTarget.textContent = v ? '⭐ 已收藏' : '☆ 收藏';
      refreshStateClasses();
      toast(v ? '已收藏' : '已取消收藏');
    };
    return b;
  }
  function mkDoneBtn(kind, id, doneText, todoText, noun) {
    var done = Data.isDone(kind, id);
    var b = h('button', { class: 'btn secondary btn-done', 'aria-pressed': done ? 'true' : 'false' },
      done ? doneText : todoText);
    b.onclick = function (e) {
      var v = Data.toggleDone(kind, id);
      e.currentTarget.setAttribute('aria-pressed', v ? 'true' : 'false');
      e.currentTarget.textContent = v ? doneText : todoText;
      refreshStateClasses();
      toast(v ? ('已' + (noun || '学会') + ' 🎉') : ('已取消' + (noun || '学会')));
    };
    return b;
  }

  function setNavActive(name) {
    document.querySelectorAll('.tabs .tab').forEach((b) => {
      b.classList.toggle('active', b.dataset.nav === name);
    });
  }

  // 滚动归位：真正的滚动容器是 <main id="app">（CSS main{overflow:auto}），window.scrollTo 对它无效，
  // 必须 $app.scrollTop=0；两者都置一遍更稳（file://、不同内核 overflow 归属可能变）。
  function scrollTop() {
    try { $app.scrollTop = 0; } catch (_) {}
    try { if (document.scrollingElement) document.scrollingElement.scrollTop = 0; } catch (_) {}
    try { window.scrollTo(0, 0); } catch (_) {}
  }

  async function go(name, params, o) {
    o = o || {};
    var from = route.name;
    if (SCROLL_ROUTES[from]) listScroll[from] = $app.scrollTop;   // 离开列表：记下该模块看到哪儿了
    if (from !== name) captureListContext();                       // 趁旧列表还在 DOM 里抓真实渲染序
    route = { name, params: params || {} };
    setNavActive(name === 'word' ? 'words' : name === 'sentence' ? 'sentences' : name === 'story' ? 'stories' : name === 'letter' ? 'letters' : name);
    pendingScroll = null;
    // 12-10 改口径：tab 与返回都恢复到「该模块上次离开时」的位置；该模块本次会话没进过（无记录）才归顶
    if (!o.resetScroll && SCROLL_ROUTES[name] && typeof listScroll[name] === 'number') pendingScroll = listScroll[name];
    scrollTop();                       // 先归位，内容再流式填充
    await render();                    // 等分片/数据加载、DOM 建完
    if (pendingScroll != null) applyPendingScroll();   // 同步列表在这里落位；分帧列表由 onDone 再落一次
    else scrollTop();                  // 高度长出来后再归位一次（切 tab/进详情都生效）
  }

  async function render() {
    clear($app);
    _stateHooks = [];                    // 换屏即丢弃旧卡片的状态钩子
    resetPlaybackForNewContent();        // 换内容即停：跟读循环与上一条播放绝不跨页存活
    scrollTop();
    if (window.Letters && Letters.clearTimers) { try { Letters.clearTimers(); } catch (_) {} }
    // file:// 兜底横幅
    if (Data.State.isFile) {
      $app.appendChild(h('div', { class: 'banner' },
        h('b', null, '本地以 file:// 打开无法加载 JSON 分片。'),
        ' 请用 ', h('code', null, 'python3 -m http.server 8080'),
        ' 起本地服务，或访问线上 Pages。'
      ));
    }
    try {
      // 必须 await：旧写法 `return renderX()` 把 promise 直接交出去，异步 reject 逃过本 try/catch，
      // 页面只剩「渲染到一半」的静默残缺（语句详情四个折叠区消失就是这么被吞掉的）
      switch (route.name) {
        case 'home': return await renderHome();
        case 'words': return await renderWords();
        case 'word': return await renderWord(route.params.id);
        case 'sentences': return await renderSentences();
        case 'sentence': return await renderSentence(route.params.id);
        case 'stories': return await renderStories();
        case 'story': return await renderStory(route.params.id);
        case 'letters': return await Letters.renderList($app, go);
        case 'letter': return await Letters.renderDetail($app, route.params.id, go);
        case 'favorites': return await renderFavorites();
        case 'progress': return await renderProgress();
        case 'mine': return await renderMine();
        case 'sound': return await renderSoundDiag();
        default: return await renderHome();
      }
    } catch (err) {
      console.error(err);
      $app.appendChild(h('div', { class: 'empty-state' },
        h('div', { class: 'em' }, '😵'),
        h('div', null, '加载失败：' + String(err.message || err)),
        h('button', { class: 'btn', onclick: () => go('home') }, '返回首页')
      ));
    }
  }

  /* ---------- 首页 ---------- */
  async function renderHome() {
    let index = null;
    try { index = await Data.ensureIndex(); } catch (_) {}
    const counts = (index && index.counts) || { words: 0, sentences: 0, stories: 0 };
    const audioN = (index && index.audioCount) || 0;
    const imgN = (index && index.imgCount) || 0;

    $app.appendChild(h('section', { class: 'hero' },
      h('h1', null, '你好，小朋友！'),
      h('p', null, '家乐英语启蒙 · Jiale English，一天一点，从 1000 词到 1000 故事。'),
      h('div', { class: 'stats' },
        h('div', { class: 'stat' }, h('b', null, counts.words), '单词已就绪'),
        h('div', { class: 'stat' }, h('b', null, counts.sentences), '语句已就绪'),
        h('div', { class: 'stat' }, h('b', null, counts.stories), '故事已就绪'),
        h('div', { class: 'stat' }, h('b', null, (index && index.letterCount) || 26), '字母'),
        h('div', { class: 'stat' }, h('b', null, audioN), '音频'),
        h('div', { class: 'stat' }, h('b', null, imgN), '真图'),
      )
    ));

    // 一次性「试音」自检：点一下播最短 mp3，回显 mp3 / TTS / 失败:原因，便于真机判断设备能否出声
    $app.appendChild(renderAudioProbe());

    const modules = [
      { nav: 'words', em: '🔤', title: '单词卡', sub: '看图、听音、跟读、自测', count: counts.words + ' 词' },
      { nav: 'sentences', em: '💬', title: '日常语句', sub: '场景句 + 关键词', count: counts.sentences + ' 句' },
      { nav: 'stories', em: '📖', title: '分级故事', sub: '听 · 读 · 回答问题', count: counts.stories + ' 篇' },
      { nav: 'letters', em: '🅰️', title: '字母', sub: '看笔顺 · 听发音 · 认字母', count: (index && index.letterCount ? index.letterCount + ' 个' : '26 个') },
      { nav: 'favorites', em: '⭐', title: '我的收藏', sub: '随时回看', count: (Data.State.favorites.words || []).length + ' 词' },
      { nav: 'progress', em: '📈', title: '我的进度', sub: '看过 / 学会', count: '' },
    ];
    const grid = h('section', { class: 'modules' });
    modules.forEach((m) => grid.appendChild(h('button', {
      class: 'module', onclick: () => go(m.nav),
    },
      h('div', { class: 'em' }, m.em),
      h('div', { class: 'title' }, m.title),
      h('div', { class: 'sub' }, m.sub),
      m.count ? h('div', { class: 'count' }, m.count) : null,
    )));
    $app.appendChild(grid);

    // 首页可见的安卓 App 下载入口（指向 GitHub Release）
    $app.appendChild(h('div', { class: 'home-apk' },
      h('a', { href: 'https://github.com/zjxufu/jiale-english/releases/tag/v1.1.12-apk', target: '_blank', rel: 'noopener', class: 'link' }, '📱 想离线用？下载安卓 App（约 38MB）→')
    ));
  }

  /* ---------- 试音自检组件（首页一次性，复用诊断引擎） ---------- */
  function renderAudioProbe() {
    const status = h('div', { class: 'probe-status', id: 'probe-status' }, '未测试');
    const btn = h('button', { class: 'btn secondary', id: 'btn-probe' }, '🔊 快速试音');
    btn.onclick = () => {
      // 纯 HTMLAudio 直连（不经 Audio.play/诊断引擎）——与 well 的 ▶ 形成对照，用来看是不是 play 链的问题
      status.textContent = '取音频…'; status.className = 'probe-status run'; btn.disabled = true;
      const a = new NativeAudio('audio/word/w0001.mp3');
      let done = false;
      const diag = () => 'r' + a.readyState + ' n' + a.networkState + ' t' + (+a.currentTime).toFixed(2) +
                         ' err' + (a.error ? a.error.code : '-') + ' d' + (isFinite(a.duration) ? a.duration.toFixed(2) : a.duration);
      const finish = (cls, txt) => { if (done) return; done = true; clearTimeout(wd); btn.disabled = false; status.className = 'probe-status ' + cls; status.textContent = txt; };
      const wd = setTimeout(() => finish('bad', '✗ 8s超时未出声 ' + diag() + ' → 与 well▶ 对比定位'), 8000);
      a.oncanplay = () => { status.textContent = '可播，播放中…'; };
      a.onplaying = () => { status.textContent = '播放中（出声）…'; };
      a.onended = () => finish('ok', '✓ 有声（预置 mp3 正常）');
      a.onerror = () => finish('bad', '✗ 没播开(404/解码) ' + diag() + ' → 开判定页查');
      let p; try { p = a.play(); } catch (e) { return finish('bad', '✗ ' + String(e && e.name || e)); }
      if (p && p.then) p.then(() => {}).catch((e) => {
        const n = e && e.name;
        if (n === 'NotAllowedError') finish('warn', '△ 被拦自动播放，请再点一次');
        else if (n !== 'AbortError') finish('bad', '✗ ' + (n || '失败') + ' ' + diag() + ' → 开判定页查');
      });
    };
    const link = h('button', { class: 'link', onclick: () => go('sound') }, '高级诊断（部分浏览器会卡，仅供排查）→');
    let L = null; try { L = Audio.getLastDiag && Audio.getLastDiag(); } catch (_) {}
    // 只走预置 mp3 后，AudioContext.state 与出声无关——不再据它报"引擎受限"（会误报）。
    // 仅当本机无英文 TTS 时给一条【事实性、非告警】说明：影响的是无 mp3 的词组/同义词点读，单词/例句/故事不受影响。
    // 仅当本浏览器【有】 speechSynthesis 但无英文声音时才提示；完全没有 TTS 的设备不提此事（免得用户找不存在的功能）
    const hasTTS = ('speechSynthesis' in window);
    const ttsNone = hasTTS && !!(L && L.s4 && L.s4.en === 0);
    const ttsNote = ttsNone ? h('div', { class: 'probe-compat' },
      'ℹ 本机无英文语音引擎：词组、同义词等没有预置音频的条目不能点读；单词/例句/故事都有 mp3，正常有声。') : null;
    return h('section', { class: 'probe' },
      h('div', { class: 'probe-title' }, '设备能不能出声？点「快速试音」直连播一个 mp3；要一锤定音用判定页 → ',
        h('a', { href: 'audio-test.html', class: 'link' }, '打开判定页')),
      h('div', { class: 'probe-row' }, btn, status),
      ttsNote,
      h('div', { style: 'margin-top:8px;' }, link),
    );
  }

  /* ---------- 单词列表 ---------- */
  const wordFilter = { letter: 'all', topic: 'all', grade: 'all', q: '' };
  async function renderWords() {
    $app.appendChild(h('h2', { class: 'sec-title' }, '🔤 小学 1000 词'));
    let words = [];
    try { words = await Data.loadAll('words'); }
    catch (e) {
      $app.appendChild(emptyDataState('单词'));
      return;
    }
    if (!words.length) {
      $app.appendChild(h('div', { class: 'empty-state' },
        h('div', { class: 'em' }, '📭'), h('div', null, '还没有单词数据')));
      return;
    }
    // 筛选栏
    const letters = ['all', ...Array.from(new Set(words.map((w) => (w.word[0] || '').toUpperCase()))).filter(Boolean).sort()];
    const topics = ['all', ...Array.from(new Set(words.map((w) => w.topicCode).filter(Boolean)))];
    const grades = ['all', ...Array.from(new Set(words.map((w) => w.grade).filter(Boolean))).sort()];
    const bar = h('div', { class: 'filters' },
      mkSelect('字母', letters, wordFilter.letter, (v) => { wordFilter.letter = v; renderWordsList(words); }),
      mkSelect('主题', topics, wordFilter.topic, (v) => { wordFilter.topic = v; renderWordsList(words); }, (v) => TOPIC_META[v] ? TOPIC_META[v].label + (TOPIC_META[v].emoji ? ' ' + TOPIC_META[v].emoji : '') : v),
      mkSelect('年级', grades, wordFilter.grade, (v) => { wordFilter.grade = v; renderWordsList(words); }),
      h('input', {
        type: 'search', placeholder: '搜索单词或中文…',
        oninput: debounce((e) => { wordFilter.q = e.target.value.trim().toLowerCase(); renderWordsList(words); }, 200),
      })
    );
    $app.appendChild(bar);
    const listWrap = h('div', { id: 'word-list' });
    $app.appendChild(listWrap);
    renderWordsList(words, applyPendingScroll);
  }
  function mkSelect(label, options, value, onChange, fmt) {
    const sel = h('select', { 'aria-label': label, onchange: (e) => onChange(e.target.value) });
    options.forEach((o) => sel.appendChild(h('option', { value: o, selected: o === value }, (fmt ? fmt(o) : o))));
    return h('label', { class: 'chip-label', style: 'display:flex;align-items:center;gap:6px;font-size:14px;color:var(--ink-2);' }, label, sel);
  }
  function filterWords(words) {
    return words.filter((w) => {
      if (wordFilter.letter !== 'all' && (w.word[0] || '').toUpperCase() !== wordFilter.letter) return false;
      if (wordFilter.topic !== 'all' && w.topicCode !== wordFilter.topic) return false;
      if (wordFilter.grade !== 'all' && String(w.grade) !== String(wordFilter.grade)) return false;
      if (wordFilter.q) {
        const hay = (w.word + ' ' + (w.translation || '') + ' ' + (w.zh || '')).toLowerCase();
        if (!hay.includes(wordFilter.q)) return false;
      }
      return true;
    });
  }
  function renderWordsList(words, onDone) {
    const wrap = document.getElementById('word-list');
    if (!wrap) return;
    const filtered = filterWords(words);
    clear(wrap);
    const grid = h('div', { class: 'grid' });
    const info = h('div', { class: 'info', style: 'text-align:center;color:var(--ink-2);margin-top:12px;' }, '');
    wrap.appendChild(grid); wrap.appendChild(info);
    const total = filtered.length;
    if (!total) { info.textContent = '没有符合条件的词'; if (onDone) onDone(); return; }
    // 全量渲染（已去掉分页按钮），分帧 append 防卡顿；图片走 loading=lazy
    const t0 = (window.performance && performance.now) ? performance.now() : Date.now();
    let i = 0; const CHUNK = 120;
    function step() {
      const frag = document.createDocumentFragment();
      const n = Math.min(i + CHUNK, total);
      for (; i < n; i++) frag.appendChild(wordCard(filtered[i]));
      grid.appendChild(frag);
      if (i < total) { info.textContent = '加载中… ' + i + '/' + total; requestAnimationFrame(step); }
      else {
        const t1 = (window.performance && performance.now) ? performance.now() : Date.now();
        const ms = Math.round(t1 - t0);
        info.textContent = '共 ' + total + ' 词 · 渲染 ' + ms + 'ms';
        try { window.__jleRenderMs = ms; window.__jleRenderCount = total; } catch (_) {}
        if (onDone) onDone();          // 分帧建完才落滚动位（早落会被没长够的高度夹住）
      }
    }
    requestAnimationFrame(step);
  }
  function renderWordGrid(words, limit) {
    const g = h('div', { class: 'grid' });
    words.slice(0, limit).forEach((w) => g.appendChild(wordCard(w)));
    return g;
  }
  // 真图降级链：有 realImageUrl → 真图；真图加载失败→ 兜底SVG；再失败/无兜底→ emoji。
  // 无 realImageUrl 时仍以 emoji 为主（不退回字母块，避免"全是首字母"的老问题）。
  function wordVisual(w, cls) {
    var em = w.emoji || '', fallback = w.fallbackImageUrl || '', real = w.realImageUrl || '';
    function emojiEl() { return h('div', { class: 'em', 'data-word': w.word }, em || '📘'); }
    function fallbackEl() {
      if (!fallback) return emojiEl();
      var f = h('img', { class: cls || 'img', loading: 'lazy', src: fallback, alt: w.word });
      f.onerror = function () { f.replaceWith(emojiEl()); };
      return f;
    }
    if (real) {
      var r = h('img', { class: (cls || 'img') + ' real-img', loading: 'lazy', src: real, alt: w.word });
      r.onerror = function () { r.replaceWith(fallbackEl()); };  // 真图挂了可见降级，不空白
      return r;
    }
    if (em) return emojiEl();
    return fallbackEl();
  }
  function wordCard(w) {
    const visual = wordVisual(w, 'img');
    const tags = h('div', { class: 'tags' });
    if (w.grade) tags.appendChild(h('span', { class: 'tag' }, w.grade + ' 年级'));
    if (w.topicCode && TOPIC_META[w.topicCode]) tags.appendChild(h('span', { class: 'tag' }, TOPIC_META[w.topicCode].label));
    return bindStateClass(h('button', { class: 'card', onclick: () => go('word', { id: w.id }) },
      visual,
      h('div', { class: 'word' }, w.word),
      w.phonetic ? h('div', { class: 'phon' }, w.phonetic) : null,
      h('div', { class: 'zh' }, truncate(zhClean(w.translation || w.zh || ''), 26)),
      tags,
    ), 'words', w.id);
  }
  function truncate(s, n) { s = String(s || ''); return s.length > n ? s.slice(0, n - 1) + '…' : s; }
  // ECDICT 释义里的分隔是字面 "\n"（反斜杠+n 两个字符），直接透传会显示成乱码串（12-10 截图发现）；
  // 统一洗成中文分号再展示（真实换行也一并处理）
  function zhClean(s) { return String(s || '').replace(/\\n/g, '；').replace(/\n/g, '；'); }

  /* ---------- 单词详情（十项维度） ---------- */
  async function renderWord(id) {
    const w = await Data.getWord(id);
    if (!w) { $app.appendChild(h('div', { class: 'empty-state' }, '未找到该词')); return; }
    Data.markSeen('words', id);
    // 进入详情即后台预取该词音频（不挡手势链，只为下次点击瞬时+离线可播）
    if (Audio.prefetchMany) Audio.prefetchMany([w.audioWord, w.audioExample].filter(Boolean));
    const back = h('button', { class: 'btn-back', onclick: () => go('words') }, '← 返回单词');
    $app.appendChild(back);
    $app.appendChild(mkNavRow('words', id));      // 上一个/下一个：走与点卡片同一条 go('word',{id})

    // 主显：真图→兜底SVG→emoji（无真图时仍 emoji 为主，见 wordVisual）
    const heroVisual = h('div', { class: 'visual' }, wordVisual(w, 'visual-img'));

    const hero = bindStateClass(h('div', { class: 'detail-hero' },
      heroVisual,
      h('div', { class: 'body' },
        h('div', { class: 'word' }, w.word),
        w.phonetic ? h('div', { class: 'phon' }, w.phonetic) : null,
        h('div', { class: 'zh' }, zhClean(w.translation || w.zh || '')),
        h('div', { class: 'actions' },
          h('button', { class: 'btn play-btn', onclick: (e) => playBtn(e.currentTarget, { kind: 'word', id, text: w.word, path: w.audioWord, label: w.word }, { lang: 'en-US' }) }, '🔊 读音'),
          w.exampleSentence && h('button', { class: 'btn secondary play-btn', onclick: (e) => playBtn(e.currentTarget, { kind: 'example', id, text: w.exampleSentence.en, path: w.audioExample, label: w.word + ' 例句' }, { lang: 'en-US' }) }, '🗣️ 例句'),
          // 单词跟读：真 toggle（再点即停）；慢速：0.7 倍速。开启时首次出声仍在点击同步栈（playBtn→Audio.play 同步 new+play）
          mkRepeatBtn({ makeItem: function () { return { kind: 'word', id: id, text: w.word, path: w.audioWord, label: w.word }; }, playOpts: { lang: 'en-US' } }),
          h('button', { class: 'btn secondary play-btn', onclick: (e) => playBtn(e.currentTarget, { kind: 'word', id, text: w.word, path: w.audioWord, label: w.word + ' 慢速' }, { lang: 'en-US', rate: 0.7 }) }, '🐢 慢速'),
          mkFavBtn('words', id),
          mkDoneBtn('words', id, '✓ 已学会', '○ 标记学会', '学会'),
        )
      )
    ), 'words', id);
    $app.appendChild(hero);

    // 十项维度
    const acc = h('div', { class: 'accordion' });
    const sections = [
      { title: '① 读音播报', body: readAloudBlock(w) },
      { title: '② 图片理解', body: imageBlock(w) },
      { title: '③ 中英文解释', body: explainBlock(w) },
      { title: '④ 例句', body: exampleBlock(w) },
      { title: '⑤ 词组短语', body: phraseBlock(w) },
      { title: '⑥ 词态变化', body: formBlock(w) },
      { title: '⑦ 同义词', body: listBlock(w.synonyms, '暂无同义词') },
      { title: '⑧ 形近词', body: similarBlock(w.similar) },
      { title: '⑨ 反义词', body: listBlock(w.antonyms, '暂无（小学词常见，未硬凑）', false) },
      { title: '⑩ 对比辨析', body: compareBlock(w) },
    ];
    // 全部维度默认展开（旧版仅前 4 项 open，词组/词态/近反义/对比被折叠→用户以为“没展开”）
    sections.forEach((s, i) => acc.appendChild(accItem(s.title, s.body, true)));
    $app.appendChild(acc);
  }
  function accItem(title, body, defaultOpen) {
    const item = h('div', { class: 'acc-item' + (defaultOpen ? ' open' : '') });
    const head = h('button', { class: 'acc-head', onclick: () => item.classList.toggle('open') },
      h('span', null, title),
      h('span', { class: 'arrow' }, '▾')
    );
    const bodyWrap = h('div', { class: 'acc-body' });
    if (Array.isArray(body)) body.forEach((b) => bodyWrap.appendChild(b)); else bodyWrap.appendChild(body);
    item.appendChild(head); item.appendChild(bodyWrap);
    return item;
  }
  function empty(msg) { return h('div', { class: 'empty' }, msg || '暂无'); }
  function readAloudBlock(w) {
    return h('div', null,
      h('div', { class: 'row' },
        h('button', { class: 'mini-play play-btn', onclick: (e) => playBtn(e.currentTarget, { kind: 'word', id: w.id, text: w.word, path: w.audioWord, label: w.word }) }, '▶'),
        h('span', { class: 'en' }, w.word),
        w.phonetic ? h('span', { class: 'zh' }, w.phonetic) : null,
      ),
      h('p', { style: 'margin-top:10px;color:var(--ink-2);font-size:14px;' }, '小提示：先听，再复述，最后拼读字母。'),
    );
  }
  function imageBlock(w) {
    const parts = [];
    const em = w.emoji || '';
    const fallback = w.fallbackImageUrl || '';       // 首字母色块，仅 emoji 缺失时兜底
    const topicIll = w.topicIllustration || '';       // 自绘主题插画（能表意的图形）
    const real = w.realImageUrl || '';                // 未来接真插画用；本轮全空
    if (real) {
      parts.push(h('img', { src: real, style: 'max-width:280px;border-radius:12px;', alt: w.word,
        onerror: (e) => { e.target.outerHTML = '<div style="font-size:96px;">' + (em || '📘') + '</div>'; } }));
    } else {
      if (em) parts.push(h('div', { style: 'font-size:96px;line-height:1;', 'data-role': 'primary-visual' }, em));
      else if (fallback) parts.push(h('img', { src: fallback, style: 'width:180px;height:180px;border-radius:12px;', alt: w.word }));
      else parts.push(h('div', { style: 'font-size:96px;' }, '📘'));
      // 主题插画层：抽象词也能有一张表意图形，而不是首字母
      if (topicIll) parts.push(h('div', { class: 'topic-ill' },
        h('img', { src: topicIll, alt: (w.topicLabel || '') + ' 主题插画', loading: 'lazy',
          onerror: (e) => { e.target.style.display = 'none'; } })));
    }
    if (w.imgLicense || w.imgSource) {
      parts.push(h('div', { style: 'color:var(--ink-2);font-size:12px;margin-top:8px;' },
        '图源：', (w.imgSource ? h('a', { href: w.imgSource, target: '_blank', rel: 'noopener' }, '原图') : null),
        w.imgLicense ? ' · ' + w.imgLicense : ''
      ));
    }
    return parts;
  }
  function explainBlock(w) {
    const parts = [];
    if (w.translation) parts.push(h('div', { class: 'row' }, h('b', null, '中文：'), zhClean(w.translation)));
    if (w.definition) parts.push(h('div', { class: 'row' }, h('b', null, 'English：'), w.definition));
    if (!parts.length) parts.push(empty());
    return parts;
  }
  function exampleBlock(w) {
    if (!w.exampleSentence) return empty();
    const ex = w.exampleSentence;
    return h('div', { class: 'row' },
      h('button', { class: 'mini-play play-btn', onclick: (e) => playBtn(e.currentTarget, { kind: 'example', id: w.id, text: ex.en, path: w.audioExample, label: w.word + ' 例句' }) }, '▶'),
      h('div', null,
        h('div', { class: 'en' }, ex.en),
        h('div', { class: 'zh' }, ex.zh || ''),
        ex.src ? h('div', { class: 'zh', style: 'opacity:.6;font-size:12px;' }, '来源：' + ex.src) : null,
      )
    );
  }
  function phraseBlock(w) {
    if (!w.phrases || !w.phrases.length) return empty();
    return w.phrases.map((p) => h('div', { class: 'row' },
      h('button', { class: 'mini-play play-btn', onclick: (e) => playEntry(p) }, '▶'),
      h('div', null, h('div', { class: 'en' }, p.en), h('div', { class: 'zh' }, p.zh || ''))
    ));
  }
  function formBlock(w) {
    if (!w.forms || !w.forms.length) return empty();
    const box = h('div', { class: 'forms' });
    w.forms.forEach((f) => box.appendChild(h('button', { class: 'form play-btn', onclick: () => playEntry(f) },
      h('b', null, f.label || f.pos), ' ', f.value, h('span', { class: 'form-sp', 'aria-hidden': 'true' }, ' 🔊'))));
    return box;
  }
  function listBlock(items, emptyMsg, withSpeak) {
    if (!items || !items.length) return empty(emptyMsg || '暂无');
    const box = h('div', { class: 'chip-list' });
    items.forEach((x) => box.appendChild(h('button', { class: 'chip-word play-btn', onclick: () => { if (withSpeak !== false) playEntry(x); } }, typeof x === 'string' ? x : (x.en || x.word || ''))));
    return box;
  }
  function similarBlock(items) {
    if (!items || !items.length) return empty();
    const box = h('div', { class: 'chip-list' });
    items.forEach((s) => box.appendChild(h('button', { class: 'chip-word play-btn', onclick: () => playEntry(s) },
      s.word, s.note ? h('span', { style: 'color:var(--ink-2);font-size:12px;margin-left:6px;' }, s.note) : null,
      s.id ? h('span', { class: 'chip-goto', title: '查看该词', onclick: (e) => { e.stopPropagation(); go('word', { id: s.id }); } }, '↗') : null,
    )));
    return box;
  }
  function compareBlock(w) {
    if (!w.compare || !w.compare.note) return empty('该词暂无对比辨析（占位，后续补齐）');
    return h('div', null,
      w.compare.target ? h('div', { style: 'font-weight:700;margin-bottom:6px;' }, '与 ', w.compare.target, ' 比较') : null,
      h('div', null, w.compare.note),
      w.compare.src ? h('div', { style: 'color:var(--ink-2);font-size:12px;margin-top:6px;' }, '来源：' + w.compare.src) : null,
    );
  }

  /* ---------- 语句列表 ---------- */
  const sentFilter = { scene: 'all', q: '' };
  async function renderSentences() {
    $app.appendChild(h('h2', null, '💬 小学 1000 句'));
    let arr = [];
    try { arr = await Data.loadAll('sentences'); } catch (_) {}
    if (!arr.length) { $app.appendChild(emptyDataState('语句')); return; }
    const scenes = ['all', ...Array.from(new Set(arr.map((s) => s.scene).filter(Boolean)))];
    const bar = h('div', { class: 'filters' },
      mkSelect('场景', scenes, sentFilter.scene, (v) => { sentFilter.scene = v; drawList(); }),
      h('input', { type: 'search', placeholder: '搜索句子或中文…', oninput: debounce((e) => { sentFilter.q = e.target.value.trim().toLowerCase(); drawList(); }, 200) })
    );
    $app.appendChild(bar);
    const wrap = h('div', { id: 'sent-list' }); $app.appendChild(wrap);
    function drawList(onDone) {
      const f = arr.filter((s) => {
        if (sentFilter.scene !== 'all' && s.scene !== sentFilter.scene) return false;
        if (sentFilter.q) {
          const hay = ((s.en || '') + ' ' + (s.zh || '')).toLowerCase();
          if (!hay.includes(sentFilter.q)) return false;
        }
        return true;
      });
      clear(wrap);
      const g = h('div', { class: 'grid' });
      wrap.appendChild(g);
      // 全量渲染（去掉 200 上限），分帧 append 防卡顿
      const total = f.length; let i = 0; const CH = 150;
      (function step() {
        const frag = document.createDocumentFragment();
        const n = Math.min(i + CH, total);
        for (; i < n; i++) frag.appendChild(sentCard(f[i]));
        g.appendChild(frag);
        if (i < total) requestAnimationFrame(step);
        else { wrap.appendChild(h('div', { class: 'info', style: 'text-align:center;color:var(--ink-2);margin-top:12px;' }, '共 ' + total + ' 句')); if (onDone) onDone(); }
      })();
    }
    drawList(applyPendingScroll);
  }
  // 语句组合图：s.images 为 [主图, 细节图2, 细节图3]（1-3 张），逐张 onerror 降级，全失败回落 sceneEmoji
  function sentenceVisual(s) {
    const imgs = (s.images || []).filter(Boolean);
    if (!imgs.length) return h('div', { class: 'em' }, s.sceneEmoji || '💬');
    const wrap = h('div', { class: 'sent-imgs' });
    imgs.forEach(function (src, i) {
      const im = h('img', { class: 'sent-img' + (i === 0 ? ' main' : ' detail'), loading: 'lazy', src: src, alt: (s.en || '').slice(0, 40) });
      im.onerror = function () { im.style.display = 'none'; if (!wrap.querySelector('.sent-img:not([style*="none"])') ) wrap.appendChild(h('div', { class: 'em' }, s.sceneEmoji || '💬')); };
      wrap.appendChild(im);
    });
    return wrap;
  }
  function sentCard(s) {
    const thumb = (s.images && s.images.length)
      ? h('img', { class: 'img', loading: 'lazy', src: s.images[0], alt: '', onerror: (e) => { e.target.replaceWith(h('div', { class: 'em' }, s.sceneEmoji || '💬')); } })
      : h('div', { class: 'em' }, s.sceneEmoji || '💬');
    return bindStateClass(h('button', { class: 'card', onclick: () => go('sentence', { id: s.id }) },
      thumb,
      h('div', { class: 'word', style: 'font-size:16px;font-weight:600;line-height:1.4;' }, truncate(s.en, 42)),
      h('div', { class: 'zh' }, truncate(s.zh, 30)),
      s.scene ? h('div', { class: 'tags' }, h('span', { class: 'tag' }, s.scene)) : null,
    ), 'sentences', s.id);
  }
  async function renderSentence(id) {
    let arr = [];
    try { arr = await Data.loadAll('sentences'); } catch (_) {}
    const s = arr.find((x) => x.id === id);
    if (!s) { $app.appendChild(h('div', { class: 'empty-state' }, '未找到')); return; }
    Data.markSeen('sentences', id);
    $app.appendChild(h('button', { class: 'btn-back', onclick: () => go('sentences') }, '← 返回语句'));
    $app.appendChild(mkNavRow('sentences', id));
    $app.appendChild(bindStateClass(h('div', { class: 'detail-hero' },
      h('div', { class: 'visual' }, sentenceVisual(s)),
      h('div', { class: 'body' },
        h('div', { class: 'word', style: 'font-size:32px;' }, s.en),
        h('div', { class: 'zh', style: 'margin-top:8px;' }, s.zh),
        h('div', { class: 'actions' },
          h('button', { class: 'btn play-btn', onclick: (e) => playBtn(e.currentTarget, { kind: 'sentence', id, text: s.en, path: s.audio, label: s.en }) }, '🔊 朗读'),
          mkRepeatBtn({ makeItem: function () { return { kind: 'sentence', id: id, text: s.en, path: s.audio, label: s.en }; }, playOpts: { lang: 'en-US' } }),
          mkFavBtn('sentences', id),
          mkDoneBtn('sentences', id, '✓ 已会', '○ 标记已会', '会'),
        )
      )
    ), 'sentences', id));
    const box = h('div', { class: 'accordion' });
    if (s.keywords && s.keywords.length) {
      // 关键词元素形状归一：现网是 {word,id} 对象（897/1000 条命中），旧写法把对象直接当子节点
      // 塞进 UI.h → appendChild(对象) 抛 TypeError，导致本页四个折叠区整块静默消失。
      // 字符串直接用；对象取 .word 显示、按 .id 接上跳词（与故事生词表 chip 同一套 chip-goto 写法）。
      box.appendChild(accItem('关键词', h('div', { class: 'chip-list' }, s.keywords.map((raw) => {
        var kw = (typeof raw === 'string') ? { word: raw, id: null } : (raw || {});
        var text = kw.word || kw.en || '';
        if (!text) return null;
        return h('button', { class: 'chip-word play-btn', onclick: () => playEntry(kw) }, text,
          kw.id ? h('span', { class: 'chip-goto', title: '查看该词', onclick: (e) => { e.stopPropagation(); go('word', { id: kw.id }); } }, '↗') : null);
      }).filter(Boolean)), true));
    }
    if (s.scene) box.appendChild(accItem('场景', h('div', null, s.scene + (s.sceneNote ? ' · ' + s.sceneNote : '')), true));
    if (s.grade) box.appendChild(accItem('年级', h('div', null, s.grade), true));
    if (s.note) box.appendChild(accItem('讲解', h('div', null, s.note), true));
    if (box.children.length) $app.appendChild(box);
  }

  /* ---------- 故事列表 ---------- */
  async function renderStories() {
    $app.appendChild(h('h2', null, '📖 分级故事'));
    let arr = [];
    try { arr = await Data.loadAll('stories'); } catch (_) {}
    if (!arr.length) { $app.appendChild(emptyDataState('故事')); return; }
    const levels = ['all', ...Array.from(new Set(arr.map((s) => s.level).filter(Boolean)))];
    const box = h('div', { class: 'filters' }, mkSelect('难度', levels, 'all', (v) => { draw(v); }));
    $app.appendChild(box);
    const wrap = h('div', { id: 'story-list' }); $app.appendChild(wrap);
    function draw(lv, onDone) {
      const f = lv && lv !== 'all' ? arr.filter((s) => s.level === lv) : arr;
      clear(wrap);
      const g = h('div', { class: 'grid' });
      f.forEach((s) => g.appendChild(storyCard(s)));
      wrap.appendChild(g);
      if (onDone) onDone();                 // 故事列表同步建完，可直接落位
    }
    draw('all', applyPendingScroll);
  }
  function storyCard(s) {
    return bindStateClass(h('button', { class: 'card', onclick: () => go('story', { id: s.id }) },
      h('div', { class: 'em' }, s.emoji || '📖'),
      h('div', { class: 'word', style: 'font-size:18px;' }, truncate(s.title, 20)),
      h('div', { class: 'zh' }, truncate(s.titleZh || '', 26)),
      h('div', { class: 'tags' },
        s.level ? h('span', { class: 'tag' }, 'L' + s.level) : null,
        (s.lines ? s.lines.length + ' 句' : null),
      )
    ), 'stories', s.id);
  }
  /* ---------- 故事（带动画舞台，缺陷三修复） ---------- */
  // 场景背景 key（CSS 里有对应渐变/装饰）：优先用数据里的 s.scene（批量脚本写入），回落到 emoji 推导
  function sceneOf(s) {
    if (s.scene) return s.scene;
    const t = s.topicCode || '';
    const map = {
      animals: 'bg-forest', nature: 'bg-forest', transport: 'bg-city', school: 'bg-school',
      home: 'bg-room', family: 'bg-room', clothing: 'bg-room', food: 'bg-room',
      feeling: 'bg-sky', action: 'bg-sky', time: 'bg-night', numbers: 'bg-default', colors: 'bg-default',
    };
    if (map[t]) return map[t];
    const em = s.emoji || '';
    if (/[🌙⭐🌌🌛]/.test(em)) return 'bg-night';
    if (/[🌊🏝⛵🐟🦈]/.test(em)) return 'bg-sea';
    if (/[🌲🌳🍄🦋🐝]/.test(em)) return 'bg-forest';
    if (/[🏙🚗🚌🚇🏢🚦]/.test(em)) return 'bg-city';
    return 'bg-default';
  }
  // 取本句要「脉冲强调」的关键词：优先命中的生词表词，回落到最长实词
  function emphasisOf(lineEn, vocab) {
    const words = (lineEn || '').match(/[A-Za-z']+/g) || [];
    if (vocab && vocab.length) {
      const set = {}; vocab.forEach((v) => { if (v && v.word) set[v.word.toLowerCase()] = 1; });
      for (const w of words) if (set[w.toLowerCase()]) return w;
    }
    let best = ''; for (const w of words) if (w.length > best.length) best = w;
    return best;
  }
  // 逐行动画标记：来自数据的 fx（批量脚本生成），缺失时按行序推导，保证每句都有动效
  function lineFx(s, i) {
    const ln = (s.lines && s.lines[i]) || {};
    if (ln.fx && ln.fx.length) return ln.fx;
    const base = ['fade-scene', i % 2 ? 'slide-r' : 'slide-l', 'bob', 'pop'];
    return base;
  }

  let _story = null, _storyEl = null;   // 通听全文：全程复用同一个 HTMLAudio 元素顺序换 src
  async function renderStory(id) {
    let arr = [];
    try { arr = await Data.loadAll('stories'); } catch (_) {}
    const s = arr.find((x) => x.id === id);
    if (!s) { $app.appendChild(h('div', { class: 'empty-state' }, '未找到')); return; }
    Data.markSeen('stories', id);
    stopStoryPlaylist();                       // 离开/重进时清掉上一串的播放
    if (Audio.prefetchMany) Audio.prefetchMany((s.lines || []).map((l) => l.audio).filter(Boolean).slice(0, 12));
    // 预取每句插图，通听时换图不空等（图片走 SW 媒体缓存）
    try { (s.lines || []).forEach(function (l, idx) { if (l.image) { var im = new Image(); im.src = l.image; } }); } catch (_) {}
    $app.appendChild(h('button', { class: 'btn-back', onclick: () => go('stories') }, '← 返回故事'));
    $app.appendChild(mkNavRow('stories', id));

    $app.appendChild(bindStateClass(h('div', { class: 'detail-hero' },
      h('div', { class: 'visual' }, s.emoji || '📖'),
      h('div', { class: 'body' },
        h('div', { class: 'word', style: 'font-size:32px;' }, s.title),
        h('div', { class: 'zh' }, s.titleZh || ''),
        h('div', { class: 'actions' },
          h('button', { class: 'btn', onclick: () => playStory(s) }, '▶ 通听全文（动画）'),
          h('button', { class: 'btn secondary', onclick: () => { stopStoryPlaylist(); Audio.stop(); toast('已停止'); } }, '⏹ 停止'),
          mkFavBtn('stories', id),
          h('button', { class: 'btn warn', onclick: () => showQuiz(s) }, '✏️ 小测'),
        )
      )
    ), 'stories', id));

    // ===== 动画舞台 =====
    const stage = h('div', { class: 'story-stage ' + sceneOf(s), id: 'story-stage' });
    const sky = h('div', { class: 'stage-bg' });
    // 每句一图：通听全文时随播放进度换图（lines[i].image）；无图/加载失败则退回 emoji 舞台，不留黑块
    const art = h('img', { class: 'stage-art', id: 'stage-art', alt: '', loading: 'eager' });
    art.style.display = 'none';
    art.onerror = function () { art.style.display = 'none'; stage.classList.remove('has-art'); };
    const props = h('div', { class: 'stage-props' });
    const character = h('div', { class: 'stage-char' }, s.emoji || '📖');
    const caption = h('div', { class: 'stage-caption' });
    stage.appendChild(sky); stage.appendChild(art); stage.appendChild(props); stage.appendChild(character); stage.appendChild(caption);
    $app.appendChild(stage);

    // 逐句列表（可点单句，也是动画同步的行）
    const body = h('div', { class: 'story-body' });
    (s.lines || []).forEach((ln, i) => {
      const emph = emphasisOf(ln.en, s.vocab);
      const enEl = h('div', { class: 'en' });
      (ln.en || '').split(/(\s+)/).forEach((tok) => {
        if (emph && tok.trim().toLowerCase() === emph.toLowerCase()) enEl.appendChild(h('span', { class: 'kw', 'data-kw': tok }, tok));
        else enEl.appendChild(document.createTextNode(tok));
      });
      body.appendChild(h('div', {
        class: 'story-line play-btn', 'data-idx': i,
        onclick: (e) => { stopStoryPlaylist(); playBtn(e.currentTarget, { kind: 'story-line', id: s.id + '#' + i, text: ln.en, path: ln.audio, label: s.title + ' #' + (i + 1) }, { lang: 'en-US' }); },
      }, enEl, h('div', { class: 'zh' }, ln.zh || '')));
    });
    $app.appendChild(body);

    if (s.vocab && s.vocab.length) {
      const box = h('div', { class: 'accordion' });
      box.appendChild(accItem('生词表', h('div', { class: 'chip-list' }, s.vocab.map((v) => h('button', {
        class: 'chip-word play-btn',
        onclick: () => playEntry(v),
      }, (v.emoji || '') + ' ' + v.word + (v.zh ? ' · ' + v.zh : ''),
        v.id ? h('span', { class: 'chip-goto', title: '查看该词', onclick: (e) => { e.stopPropagation(); go('word', { id: v.id }); } }, '↗') : null
      ))), true));
      $app.appendChild(box);
    }
    $app.appendChild(h('div', { style: 'text-align:center;margin-top:16px;' },
      mkDoneBtn('stories', id, '✓ 已读完', '○ 标记读完', '读完')
    ));
  }

  // ★ fx→动画 + 句意名词→道具/表情 的映射表（写死规则，非随机播放；详见 tools/fx_map.md）
  var FX_MOTION = { 'slide-l':'act-slide-l', 'slide-r':'act-slide-r', 'bob':'act-bob', 'pop':'act-pop', 'jump':'act-pop', 'wiggle':'act-wiggle', 'shake':'act-wiggle' };
  var PROP_LEX = { dog:'🐶',cat:'🐱',bird:'🐦',fish:'🐟',rabbit:'🐰',cow:'🐮',pig:'🐷',horse:'🐴',sheep:'🐑',duck:'🦆',apple:'🍎',banana:'🍌',bread:'🍞',milk:'🥛',egg:'🥚',cake:'🍰',orange:'🍊',grape:'🍇',water:'💧',juice:'🧃',car:'🚗',bus:'🚌',bike:'🚲',train:'🚆',boat:'⛵',ball:'⚽',kite:'🪁',book:'📖',pen:'🖊️',bag:'🎒',hat:'👒',shoe:'👟',sun:'☀️',moon:'🌙',star:'⭐',rain:'🌧️',snow:'❄️',cloud:'☁️',tree:'🌳',flower:'🌸',park:'🏞️',school:'🏫',home:'🏠',house:'🏡',mom:'👩',dad:'👨',boy:'👦',girl:'👧',baby:'👶',friend:'🧑‍🤝‍🧑',teacher:'👩‍🏫',basket:'🧺',picnic:'🧺',river:'🏞️',sea:'🌊',beach:'🏖️' };
  var EMOTION_LEX = { happy:'😄',glad:'😄',sad:'😢',angry:'😠',mad:'😠',scared:'😨',afraid:'😨',tired:'😴',surprised:'😲',laugh:'😂',laughing:'😂',smile:'🙂',cry:'😢',crying:'😢',hungry:'🤤',thirsty:'🥵',sleepy:'😴' };
  function lineContent(s, ln) {
    var words = (ln.en || '').toLowerCase().match(/[a-z']+/g) || [];
    var props = [], emo = null;
    words.forEach(function (wd) {
      if (EMOTION_LEX[wd]) emo = EMOTION_LEX[wd];
      if (PROP_LEX[wd] && props.indexOf(PROP_LEX[wd]) < 0) props.push(PROP_LEX[wd]);
    });
    (s.vocab || []).forEach(function (v) {
      if (v && v.emoji && v.word && words.indexOf(v.word.toLowerCase()) >= 0 && props.indexOf(v.emoji) < 0 && props.length < 4) props.push(v.emoji);
    });
    return { props: props.slice(0, 3), emo: emo };
  }

  // 播放第 i 句的动画（角色位移/表情、场景转场、逐句高亮、关键词脉冲）
  function applyStageFx(i) {
    const stage = document.getElementById('story-stage');
    if (!stage || !_story) return;
    const s = _story.s, lines = s.lines || [];
    const ln = lines[i] || {};
    const charEl = stage.querySelector('.stage-char');
    const caption = stage.querySelector('.stage-caption');
    const fx = lineFx(s, i);
    // 每句一图：随播放进度换图；本句没图或图没加载成就退回 emoji 舞台，绝不出现空白块
    const art = stage.querySelector('.stage-art');
    if (art) {
      if (ln.image) {
        if (art.getAttribute('data-src') !== ln.image) {
          art.setAttribute('data-src', ln.image);
          art.style.display = 'none';
          art.src = ln.image;
          art.onload = function () { art.style.display = ''; stage.classList.add('has-art'); };
          art.onerror = function () { art.style.display = 'none'; stage.classList.remove('has-art'); };
        } else if (art.complete && art.naturalWidth > 0) {
          art.style.display = ''; stage.classList.add('has-art');
        }
      } else { art.style.display = 'none'; stage.classList.remove('has-art'); }
    }
    // 场景转场：重放 bg 动画
    stage.classList.remove('is-switching'); void stage.offsetWidth; stage.classList.add('is-switching');
    // 角色动作：先清空动画类再挂新类，保证重复播放能重触发
    const content = lineContent(s, ln);
    // 道具层：句中出现的名词（dog/apple/school…）→ 生成对应 emoji 道具，逐句重放、可辨识、与句意绑定
    const propsEl = stage.querySelector('.stage-props');
    if (propsEl) { propsEl.innerHTML = '';
      content.props.forEach(function (e, idx) {
        const sp = h('span', { class: 'stage-prop act-prop-in' }, e);
        sp.style.left = (14 + idx * 24) + '%'; sp.style.top = (54 + (idx % 2) * 10) + '%';
        sp.style.animationDelay = (idx * 0.12) + 's';
        propsEl.appendChild(sp);
      });
    }
    if (charEl) {
      charEl.className = 'stage-char';
      // ≥2 项随 fx 的可辨识变化：入场方向 + 姿态动作（来自该句 fx 标记，非随机）
      let applied = 0;
      fx.forEach(function (f) { const cls = FX_MOTION[f]; if (cls && !charEl.classList.contains(cls)) { charEl.classList.add(cls); applied++; } });
      if (applied < 2) charEl.classList.add('act-bob');   // 至少两项
      // 表情：句中有情绪词→换表情，否则举本句关键生词 emoji，再否则故事主图
      const emph = emphasisOf(ln.en, s.vocab);
      const vk = emph && (s.vocab || []).find((v) => v.word && v.word.toLowerCase() === emph.toLowerCase());
      charEl.textContent = content.emo || (vk && vk.emoji) || (s.emoji || '📖');
    }
    if (caption) { caption.textContent = ''; caption.classList.remove('act-pop'); void caption.offsetWidth;
      caption.appendChild(document.createTextNode(ln.en || ''));
      caption.classList.add('act-pop'); }
    // 高亮当前句 + 滚动
    document.querySelectorAll('.story-line.playing').forEach((el) => el.classList.remove('playing'));
    const row = document.querySelector('.story-line[data-idx="' + i + '"]');
    if (row) { row.classList.add('playing'); row.scrollIntoView({ behavior: 'smooth', block: 'center' }); }
    // 关键词脉冲
    document.querySelectorAll('.story-line .kw.glow').forEach((el) => el.classList.remove('glow'));
    if (row) { const k = row.querySelector('.kw'); if (k) k.classList.add('glow'); }
  }

  // ★ 通听全文（⑤）：全程【同一个 HTMLAudio 元素】顺序换 src，绝不新建元素。
  //   v1.1.15：换 src 前先过 AppAudio.srcCandidates 候选链（壳内：随包分类本地直供，缺文件 CDN→Pages；
  //   网页版恒相对路径）。每句失败先换下一源重试，全源用尽才在该句行上如实标注
  //   （附 error.code / readyState / networkState / 已试源——不再出现 ready=undefined）。
  //   token 防旧源晚到的 error 事件把新源跳过或误判失败。
  function playStory(s) {
    const lines = s.lines || [];
    if (!lines.length) { toast('这篇故事没有可播放的行'); return; }
    stopStoryPlaylist();
    _story = { s: s, lines: lines, i: 0, cands: null, srcIdx: 0, srcToken: 0 };
    _storyEl = new NativeAudio();
    _storyEl.preload = 'auto';
    _storyEl.addEventListener('ended', onStoryEnded);
    _storyEl.addEventListener('error', onStoryErr);
    _storyEl.addEventListener('playing', onStoryPlaying);
    storyPlayCurrent();
  }
  function storyPlayCurrent() {
    const p = _story; if (!p || !_storyEl) return;
    applyStageFx(p.i); highlightStoryLine(p.i);
    const ln = p.lines[p.i];
    p.cands = (window.AppAudio && AppAudio.srcCandidates) ? AppAudio.srcCandidates(ln.audio) : [ln.audio];
    p.srcIdx = 0;
    storyPlaySrc();
  }
  function storyPlaySrc() {
    const p = _story; if (!p || !_storyEl) return;
    p.srcToken += 1;
    const token = p.srcToken;
    _storyEl.src = p.cands[p.srcIdx];
    try { _storyEl.currentTime = 0; } catch (_) {}
    // 单源看门狗：12s 内没等到 playing 就按失败走换源链（防 CDN/慢网把整条通听卡死）
    if (p._wd) { clearTimeout(p._wd); p._wd = null; }
    p._wd = setTimeout(() => { if (_story === p && p.srcToken === token) storyLineFail(p.i, token, null); }, 12000);
    let pr; try { pr = _storyEl.play(); } catch (e) { storyLineFail(p.i, token, e); return; }
    if (pr && pr.then) pr.catch((e) => storyLineFail(p.i, token, e));
  }
  function onStoryPlaying() { const p = _story; if (p && p._wd) { clearTimeout(p._wd); p._wd = null; } }
  // 本句当前源失败：还有下一源就换源重试（同一元素），用尽才如实报错。AbortError=正常打断不计。
  function storyLineFail(i, token, e) {
    const p = _story; if (!p || p.i !== i || p.srcToken !== token) return;
    if (e && e.name === 'AbortError') return;
    if (p.srcIdx + 1 < p.cands.length) { p.srcIdx += 1; storyPlaySrc(); return; }
    showStoryLineErr(i, e, _storyEl);
  }
  function onStoryEnded() {
    const p = _story; if (!p) return;
    p.i += 1;
    if (p.i >= p.lines.length) { toast('通听完毕 🎉'); stopStoryPlaylist(); return; }
    storyPlayCurrent();
  }
  function onStoryErr() { const p = _story; if (!p) return; storyLineFail(p.i, p.srcToken, null); }
  function highlightStoryLine(i) {
    document.querySelectorAll('.story-line.playing').forEach((el) => el.classList.remove('playing'));
    const row = document.querySelector('.story-line[data-idx="' + i + '"]');
    if (row) { row.classList.add('playing'); try { row.scrollIntoView({ behavior: 'smooth', block: 'center' }); } catch (_) {} }
  }
  function srcLabel(u) { return (u && u.indexOf('http') === 0) ? (u.indexOf('jsdelivr') > 0 ? 'CDN' : 'Pages') : '本地'; }
  function showStoryLineErr(i, e, el) {
    const p = _story;
    const reason = (e && e.name) || (el && el.error ? 'audio-error' : 'unknown');
    const tried = p && p.cands ? p.cands.map(srcLabel).join('→') : '';
    const row = document.querySelector('.story-line[data-idx="' + i + '"]');
    if (row) {
      row.classList.add('line-fail');
      let note = row.querySelector('.line-err');
      if (!note) { note = h('div', { class: 'line-err' }); row.appendChild(note); }
      note.textContent = '✗ 第' + (i + 1) + '句未出声 reason=' + reason +
        (el && el.error ? ' code=' + el.error.code : '') +
        (el ? ' ready=' + el.readyState + ' net=' + el.networkState : '') +
        (e && e.message ? ' msg=' + e.message : '') +
        (tried ? ' 已试源:' + tried : '');
    }
    toast('第' + (i + 1) + '句播放失败：' + reason + (tried ? '（已试 ' + tried + '）' : ''), 3600);
    stopStoryPlaylist();
  }
  function stopStoryPlaylist() {
    if (_story && _story._wd) { clearTimeout(_story._wd); _story._wd = null; }
    if (_storyEl) { try { _storyEl.pause(); _storyEl.removeAttribute('src'); } catch (_) {} }
    _story = null; _storyEl = null;
    document.querySelectorAll('.story-line.playing').forEach((el) => el.classList.remove('playing'));
  }
  function showQuiz(s) {
    const quiz = s.quiz || [];
    if (!quiz.length) { toast('该故事暂无小测'); return; }
    const overlay = h('div', { class: 'detail' });
    overlay.appendChild(h('h2', null, '✏️ 理解小测'));
    quiz.forEach((q, qi) => {
      const row = h('div', { class: 'acc-item open', style: 'background:var(--panel);padding:14px;border-radius:12px;margin-bottom:10px;box-shadow:var(--shadow);' });
      row.appendChild(h('div', { style: 'font-weight:700;' }, (qi + 1) + '. ' + q.q));
      (q.options || []).forEach((op, oi) => {
        row.appendChild(h('button', { class: 'chip-word', style: 'display:block;width:100%;text-align:left;margin-top:6px;', onclick: (e) => {
          if (oi === q.answer) { e.target.style.background = 'var(--good)'; e.target.style.color = '#fff'; toast('答对啦 🎉'); }
          else { e.target.style.background = 'var(--warn)'; e.target.style.color = '#fff'; toast('再听听看'); }
        } }, op));
      });
      if (q.explain) row.appendChild(h('div', { style: 'color:var(--ink-2);font-size:14px;margin-top:6px;' }, q.explain));
      overlay.appendChild(row);
    });
    const back = h('button', { class: 'btn-back', onclick: () => go('story', { id: s.id }) }, '← 返回故事');
    clear($app);
    $app.appendChild(back); $app.appendChild(overlay);
  }

  /* ---------- 声音诊断面板 ---------- */
  function renderSoundDiag() {
    $app.appendChild(h('button', { class: 'btn-back', onclick: () => go('home') }, '← 返回首页'));
    $app.appendChild(h('h2', null, '🔊 声音诊断'));

    // 顶部：当前内核判定（防护点④）
    let env = null; try { env = Audio.kernelInfo ? Audio.kernelInfo() : null; } catch (_) {}
    if (env) $app.appendChild(h('div', { class: 'diag-env' },
      h('b', null, '内核：' + env.brand + (env.isWebview ? '（WebView）' : '')),
      h('span', null, ' · AudioContext ' + (env.hasAudioContext ? '有' : '无')),
      h('span', null, ' · webkitAudioContext ' + (env.hasWebkitAudio ? '有' : '无')),
      h('span', null, ' · speechSynthesis ' + (env.hasTTS ? '有' : '无')),
      env.note ? h('div', { class: 'diag-env-note' }, '⚠ ' + env.note) : null,
      h('div', { class: 'diag-ua' }, env.ua)));

    $app.appendChild(h('div', { class: 'diag-guide' },
      h('b', null, '先只做这一步（判定这台设备能不能出声，最可靠）：'),
      h('a', { href: 'audio-test.html', class: 'btn', style: 'display:inline-block;margin-top:8px;text-decoration:none' }, '▶▶ 打开「能否出声」判定页'),
      h('div', { class: 'diag-detail', style: 'margin-top:8px' }, '那是一个不加载本 App 代码的极简页，点一下就把 play() 的成功/报错原样显示。自带浏览器（HeyTapBrowser 等）常无 speechSynthesis / enumerateDevices，只走预置 mp3——若判定页有声而 App 里没声，才是 App 的问题。下面的「高级诊断」在部分浏览器会卡住，仅供排查，非必须。')));

    // 上次结果（内存缓存，不用 localStorage）——防护点：可只看结果不重跑
    const lastWrap = h('div', { class: 'diag-last' });
    function showLast() {
      const L = Audio.getLastDiag && Audio.getLastDiag();
      clear(lastWrap);
      if (!L) { lastWrap.appendChild(h('div', { class: 'diag-detail' }, '（本会话还没有诊断结果，点「开始诊断」）')); return; }
      lastWrap.appendChild(h('div', { class: 'diag-conclusion ' + (L.conclusion ? L.conclusion.cls : '') },
        '上次结论：' + (L.conclusion ? L.conclusion.text : '（无）') + '　' + (L.ts || '')));
    }
    showLast();
    $app.appendChild(lastWrap);

    const adv = h('details', { class: 'diag-adv' });
    adv.appendChild(h('summary', null, '高级诊断（部分浏览器会卡住，仅供排查）'));
    const runBtn = h('button', { class: 'btn secondary', id: 'btn-diag' }, '▶ 运行高级诊断（会播 0.5s 测试音）');
    const onlyBtn = h('button', { class: 'btn secondary' }, '👁 只看上次结果');
    onlyBtn.onclick = () => { const L = Audio.getLastDiag && Audio.getLastDiag(); if (!L) { toast('还没有结果'); return; } renderFromCache(L); };
    adv.appendChild(h('div', { class: 'diag-actions' }, runBtn, onlyBtn));

    const out = h('div', { class: 'diag-out', id: 'diag-out' });
    adv.appendChild(out);
    $app.appendChild(adv);

    const KEYS = ['s1', 's2', 's3', 's4', 's5'];
    const NAMES = { s1: '① 音频引擎 AudioContext', s2: '② 输出信号峰值', s3: '③ 预置音频(mp3)', s4: '④ TTS 语音引擎', s5: '⑤ 输出设备' };
    function badge(s) { if (s.timeout) return ['⏱', 'warn']; if (s.error) return ['⚠', 'bad']; return s.ok ? ['✓', 'ok'] : ['✕', 'bad']; }
    function buildSlots() {
      clear(out);
      const concl = h('div', { class: 'diag-conclusion', id: 'diag-concl', hidden: true });
      out.appendChild(concl);
      KEYS.forEach(function (k) {
        out.appendChild(h('div', { class: 'diag-row run', id: 'row-' + k },
          h('span', { class: 'diag-badge' }, '…'),
          h('div', { class: 'diag-txt' }, h('b', null, NAMES[k]), h('div', { class: 'diag-detail', id: 'det-' + k }, '进行中…'))));
      });
      return concl;
    }
    function paint(key, res) {
      const row = document.getElementById('row-' + key); if (!row) return;
      const b = badge(res);
      row.className = 'diag-row ' + b[1];
      row.querySelector('.diag-badge').textContent = b[0];
      const det = document.getElementById('det-' + key);
      if (det) det.textContent = (res.detail || '') + (res.name && key === 's1' ? '' : '');
    }
    function run() {
      const concl = buildSlots();
      runBtn.disabled = true;
      let settled = false;
      const finish = function (R) {
        if (settled) return; settled = true;
        R = R || {};
        runBtn.disabled = false;
        KEYS.forEach(function (k) { if (R[k]) paint(k, R[k]); });   // 兜底补画（防漏回调）
        // 外层硬超时兜底：若某步连 onStep 都没触发，到这里仍缺的项标超时，绝不留白
        KEYS.forEach(function (k) { if (!R[k]) paint(k, { ok: false, timeout: true, detail: '⏱ 超时（该步未返回，外层兜底跳过）' }); });
        concl.hidden = false; concl.className = 'diag-conclusion ' + (R.conclusion ? R.conclusion.cls : '');
        concl.textContent = R.conclusion ? R.conclusion.text : '诊断完成';
        exportRow(R);
      };
      // 渐进：onStep 每完成一项即时渲染；整体再包 withTimeout 做最外层保险
      withTimeout(Audio.diagnose({ onStep: function (k, res) { paint(k, res); } }), 8000)
        .then(function (r) { finish((r && r.val) || (Audio.getLastDiag && Audio.getLastDiag()) || {}); });
    }
    function renderFromCache(R) {
      const concl = buildSlots();
      KEYS.forEach(function (k) { if (R[k]) paint(k, R[k]); });
      concl.hidden = false; concl.className = 'diag-conclusion ' + (R.conclusion ? R.conclusion.cls : '');
      concl.textContent = R.conclusion ? R.conclusion.text : '（上次结果）';
      exportRow(R);
    }
    function exportRow(R) {
      const jsonStr = JSON.stringify({ ts: R.ts || new Date().toISOString(), env: R.env || (Audio.kernelInfo && Audio.kernelInfo()),
        s1: R.s1, s2: R.s2, s3: R.s3, s4: R.s4, s5: R.s5, conclusion: R.conclusion }, null, 1);
      const ta = h('textarea', { class: 'diag-json', readonly: true, rows: 6, style: 'width:100%;font-size:11px;margin-top:8px;' }); ta.value = jsonStr; ta.hidden = true;
      const copyBtn = h('button', { class: 'btn secondary' }, '📋 复制结果 JSON');
      copyBtn.onclick = () => { ta.hidden = false; try { ta.select(); document.execCommand && document.execCommand('copy'); } catch (_) {} if (navigator.clipboard) navigator.clipboard.writeText(jsonStr).catch(() => {}); toast('已复制，粘贴发给助手'); };
      const dlBtn = h('button', { class: 'btn secondary' }, '⬇ 下载 audio-diagnose.json');
      dlBtn.onclick = () => { const blob = new Blob([jsonStr], { type: 'application/json' }); const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'audio-diagnose.json'; a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000); };
      out.appendChild(h('div', { style: 'margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;' }, copyBtn, dlBtn));
      out.appendChild(ta);
      out.appendChild(h('div', { style: 'margin-top:12px;color:var(--ink-2);font-size:14px;' },
        '仍没声音？', h('button', { class: 'chip-word', onclick: () => go('words') }, '去单词页点🔊听一个词'),
        '，看 dock 文案：『输出峰值≈0』＝音量/设备，『拒绝自动播放』＝手势，『引擎不可用/已改兼容模式』＝内核限制。'));
    }
    runBtn.onclick = run;
  }

  /* ---------- 收藏 ---------- */
  async function renderFavorites() {
    $app.appendChild(h('h2', null, '⭐ 我的收藏'));
    const favs = Data.State.favorites;
    const words = (favs.words || []).length, sentences = (favs.sentences || []).length, stories = (favs.stories || []).length, letters = (favs.letters || []).length;
    if (!words && !sentences && !stories && !letters) {
      $app.appendChild(h('div', { class: 'empty-state' }, h('div', { class: 'em' }, '🌟'), h('div', null, '还没有收藏，先去卡片页点☆')));
      return;
    }
    $app.appendChild(h('div', { class: 'stat-grid' },
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, words), h('div', { class: 'lbl' }, '收藏单词')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, sentences), h('div', { class: 'lbl' }, '收藏语句')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, stories), h('div', { class: 'lbl' }, '收藏故事')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, letters), h('div', { class: 'lbl' }, '收藏字母')),
    ));
    if (words) {
      const all = await Data.loadAll('words');
      const list = favs.words.map((id) => all.find((w) => w.id === id)).filter(Boolean);
      $app.appendChild(h('h3', null, '单词'));
      $app.appendChild(renderWordGrid(list, list.length));
    }
    if (letters) {
      let larr = []; try { larr = await Data.loadLetters(); } catch (_) {}
      const list = favs.letters.map((id) => larr.find((x) => x.id === id)).filter(Boolean);
      $app.appendChild(h('h3', null, '字母'));
      const g = h('div', { class: 'lt-grid' });
      list.forEach((L) => g.appendChild(h('button', { class: 'lt-tile', 'data-s-kind': 'letters', 'data-s-id': L.id, onclick: () => go('letter', { id: L.id }) },
        h('div', { class: 'lt-tile-letter' }, L.letter, h('span', { class: 'lt-tile-lower' }, L.lower)),
        h('div', { class: 'lt-tile-word' }, L.word || '—'))));
      $app.appendChild(g);
    }
  }

  /* ---------- 进度 ---------- */
  async function renderProgress() {
    $app.appendChild(h('h2', null, '📈 我的进度'));
    let index = null; try { index = await Data.ensureIndex(); } catch (_) {}
    const counts = (index && index.counts) || {};
    const seenW = Data.seenCount('words'), doneW = Data.doneCount('words');
    const seenS = Data.seenCount('sentences'), doneS = Data.doneCount('sentences');
    const seenT = Data.seenCount('stories'), doneT = Data.doneCount('stories');
    const seenL = Data.seenCount('letters'), doneL = Data.doneCount('letters');
    const letterTotal = (index && index.letterCount) || 26;
    $app.appendChild(h('div', { class: 'stat-grid' },
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, seenW + '/' + (counts.words || 0)), h('div', { class: 'lbl' }, '单词浏览')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, doneW + '/' + (counts.words || 0)), h('div', { class: 'lbl' }, '单词学会')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, seenS + '/' + (counts.sentences || 0)), h('div', { class: 'lbl' }, '语句浏览')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, doneS + '/' + (counts.sentences || 0)), h('div', { class: 'lbl' }, '语句学会')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, seenT + '/' + (counts.stories || 0)), h('div', { class: 'lbl' }, '故事浏览')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, doneT + '/' + (counts.stories || 0)), h('div', { class: 'lbl' }, '故事读完')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, seenL + '/' + letterTotal), h('div', { class: 'lbl' }, '字母浏览')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, doneL + '/' + letterTotal), h('div', { class: 'lbl' }, '字母学会')),
    ));
    // 音频设置：TTS 开关仅在本浏览器确有 speechSynthesis 时才出现（HeyTap 等自带浏览器没有，别摆个用不了的开关）
    const hasTTS = ('speechSynthesis' in window);
    const settingsKids = [h('div', { class: 'set-title' }, '音频设置')];
    if (hasTTS) {
      const ttsChk = h('input', { type: 'checkbox', onchange: (e) => { Audio.setTtsEnabled(e.target.checked); toast(e.target.checked ? '已开启实验性本机语音' : '已关闭，仅用预置 mp3'); } });
      ttsChk.checked = !!(Audio.ttsEnabled && Audio.ttsEnabled());
      settingsKids.push(h('label', { class: 'chip-label', style: 'display:flex;align-items:center;gap:8px;' }, ttsChk,
        h('span', null, '实验性：本机语音引擎（TTS）'), h('span', { style: 'color:var(--ink-2);font-size:13px' }, '默认关闭；播放只走预置 mp3')));
    } else {
      settingsKids.push(h('div', { class: 'diag-detail' }, '本浏览器无语音引擎（TTS），播放只走预置 mp3。'));
    }
    settingsKids.push(h('a', { href: 'audio-test.html', class: 'link' }, '打不开声？用「能否出声」判定页 →'));
    $app.appendChild(h('div', { class: 'settings-block' }, settingsKids));
    // 离线音频一键下载（jsDelivr 快源 + Pages 兜底 + sha256 校验 + 解压入 SW 缓存）
    if (window.OfflineAudio && OfflineAudio.renderSection) {
      try { $app.appendChild(OfflineAudio.renderSection($app)); } catch (_) {}
    }
    $app.appendChild(renderDataSelfCheck());
    // 安卓 App 下载入口（GitHub Release）
    $app.appendChild(h('div', { class: 'apk-block' },
      h('a', { class: 'btn secondary', href: 'https://github.com/zjxufu/jiale-english/releases/tag/v1.1.12-apk', target: '_blank', rel: 'noopener' }, '📱 下载安卓 App（约 38MB）'),
      h('div', { class: 'diag-detail', style: 'margin-top:6px;' }, '安装前在系统设置允许「未知来源」；离线音频请在 App 内点「下载离线音频」。装好后先看页脚构建号是否与本页面一致。')
    ));
    $app.appendChild(h('div', { style: 'margin-top:20px;color:var(--ink-2);font-size:14px;' }, '数据保存在设备本地，卸载浏览器会清空。'));
  }

  /* 数据自检（12-10 APK 实拍后新增）：一眼回答「是加载失败还是真没数据」。
   * 报出协议/源、四类各自条数、最近一次失败原因——用户截一张图就能定位，不用回头猜打包。 */
  function renderDataSelfCheck() {
    var box = h('div', { class: 'settings-block' }, h('div', { class: 'set-title' }, '数据自检'));
    var out = h('div', { class: 'diag-detail' }, '');
    var btn = h('button', { class: 'btn secondary' }, '▶ 跑一遍');
    btn.onclick = async function () {
      btn.disabled = true; out.textContent = '自检中…';
      var rows = [];
      var kinds = [['words', '单词'], ['sentences', '语句'], ['stories', '故事']];
      for (var i = 0; i < kinds.length; i++) {
        var n = 0, err = '';
        try { n = (await Data.loadAll(kinds[i][0])).length; } catch (e) { err = String(e && e.message || e).slice(0, 46); }
        rows.push(kinds[i][1] + ' ' + n + (err ? '（失败：' + err + '）' : ''));
      }
      var ln = 0, lerr = '';
      try { ln = (await Data.loadLetters()).length; } catch (e) { lerr = String(e && e.message || e).slice(0, 46); }
      rows.push('字母 ' + ln + (lerr ? '（失败：' + lerr + '）' : ''));
      out.textContent = '环境 ' + location.protocol + '//' + (location.host || '本地文件') +
        ' ｜ ' + rows.join(' ｜ ') + ' ｜ 最近错误：' + ((Data.getLastError && Data.getLastError()) || '无');
      btn.disabled = false;
    };
    box.appendChild(h('div', { class: 'probe-row' }, btn,
      h('span', { class: 'diag-detail' }, 'APK 或离线打开后点一下，四模块条数与失败原因显示在这里')));
    box.appendChild(out);
    return box;
  }

  /* ---------- 我的（版本检查 / 应用内更新 / 赞助 / 私人订制）----------
   * 内容真实性优先于功能完整度：
   *  · 当前构建号一律读 APP_VERSION 常量（不另写字符串），与页脚同源——用户就是靠它判断命中哪版；
   *  · 检查更新真发请求（壳内 Pages→CDN 双源），取不到就明说「无法检查更新（离线）」，绝不显示「已是最新」糊弄；
   *  · 发现新版本 → 按钮变「立即更新」：
   *    壳内（window.JialeUpd 桥）＝原生下载（进度条+sha256 校验）→ 系统安装弹窗，学习记录/进度保留；
   *    网页＝注销 SW + 清 Cache Storage + 带参刷新（不动 localStorage），专治旧版本缓存；
   *  · 赞助与私人订制为占位卡片：12-10 用户要求撤下收款码（隐私），本页不放任何收款信息。
   */
  function verParts(s) { var m = String(s || '').match(/v(\d+)\.(\d+)\.(\d+)/); return m ? [+m[1], +m[2], +m[3]] : null; }
  function cmpVer(a, b) {
    var x = verParts(a), y = verParts(b);
    if (!x || !y) return null;                                  // 解析不了＝不知道，不猜
    for (var i = 0; i < 3; i++) { if (x[i] !== y[i]) return x[i] - y[i]; }
    return 0;
  }
  var MANIFEST_URLS = IS_APK_SHELL
    ? ['https://zjxufu.github.io/jiale-english/version.json',
       'https://fastly.jsdelivr.net/gh/zjxufu/jiale-english@main/version.json']
    : ['version.json'];
  async function fetchVersionManifest() {
    var lastErr = '';
    for (var i = 0; i < MANIFEST_URLS.length; i++) {
      try {
        var res = await fetch(MANIFEST_URLS[i] + (MANIFEST_URLS[i].indexOf('http') === 0 ? (MANIFEST_URLS[i].indexOf('?') > 0 ? '&' : '?') + 't=' + Date.now() : '?t=' + Date.now()), { cache: 'no-store' });
        if (!res.ok) { lastErr = MANIFEST_URLS[i] + ' HTTP ' + res.status; continue; }
        var got = await res.json();
        if (got && got.version) return { got: got, from: MANIFEST_URLS[i] };
        lastErr = MANIFEST_URLS[i] + ' 无 version 字段';
      } catch (e) { lastErr = MANIFEST_URLS[i] + ' ' + String(e && e.name || e); }
    }
    throw new Error(lastErr || '全部检查源不可达');
  }
  function renderMine() {
    $app.appendChild(h('h2', null, '👤 我的'));

    // ① 升级到最新版本（检查更新 → 立即更新）
    var box = h('div', { class: 'settings-block' }, h('div', { class: 'set-title' }, '升级到最新版本'));
    var cur = h('div', { class: 'diag-detail' }, '当前构建：' + APP_VERSION + '（读自 app.js 的 APP_VERSION，与页脚同一个值）');
    var stat = h('div', { class: 'probe-status' }, '尚未检查');
    var btn = h('button', { class: 'btn secondary' }, '▶ 检查更新');
    var upBtn = h('button', { class: 'btn', hidden: true }, '⬇ 立即更新');
    var fill = h('div', { class: 'off-bar-fill', id: 'jle-upd-fill' });
    var bar = h('div', { class: 'off-bar', id: 'jle-upd-bar', hidden: true }, fill);
    var notes = h('div', { class: 'diag-detail' }, '');
    var updGot = null;                                          // 本次检查拿到的线上清单
    function setUpdHandlers(newer, got) {
      upBtn.hidden = !newer;
      updGot = newer ? got : null;
      if (newer) {
        upBtn.textContent = '⬇ 立即更新到 ' + got.version +
          (window.JialeUpd && JialeUpd.startUpdate ? '' : '（网页：清缓存刷新）');
      }
    }
    btn.onclick = async function () {
      btn.disabled = true; stat.className = 'probe-status run'; stat.textContent = '检查中…';
      bar.hidden = true;
      var pair = null;
      try { pair = await fetchVersionManifest(); }
      catch (e) { pair = null; notes.textContent = ''; }
      btn.disabled = false;
      var got = pair && pair.got;
      if (!got || !got.version) {
        stat.className = 'probe-status warn';
        stat.textContent = '无法检查更新（离线或全部检查源不可达）';
        notes.textContent = '联网后再点一次。取不到时本页面不会替你显示「已是最新」。';
        setUpdHandlers(false, null);
        return;
      }
      var d = cmpVer(got.version, APP_VERSION);
      if (d === null) {
        stat.className = 'probe-status warn';
        stat.textContent = '无法判断（线上版本号格式不认识：' + String(got.version).slice(0, 24) + '）';
        setUpdHandlers(false, null); return;
      }
      var newer = d > 0;
      stat.className = 'probe-status ' + (newer ? 'warn' : 'ok');
      stat.textContent = newer ? ('发现新版本 ' + got.version + '（当前 ' + APP_VERSION + '）') : ('已是最新（线上 ' + got.version + '）');
      if (got.notes) notes.textContent = '本次更新：' + got.notes;
      setUpdHandlers(newer, got);
    };
    // 立即更新：壳内=原生下载+安装；网页=清缓存刷新（都不动学习记录）
    upBtn.onclick = async function () {
      if (!updGot) return;
      if (window.JialeUpd && JialeUpd.startUpdate) {
        if (!updGot.apk) { stat.className = 'probe-status bad'; stat.textContent = '✗ 线上清单缺 apk 下载地址'; return; }
        upBtn.disabled = true; btn.disabled = true; bar.hidden = false; fill.style.width = '0%';
        stat.className = 'probe-status run'; stat.textContent = '准备下载…';
        window.__jleUpdProgress = function (p) {                       // 原生桥回调（可能晚于页面重绘，按 id 自取）
          var f = document.getElementById('jle-upd-fill'), b = document.getElementById('jle-upd-bar');
          var el = f && b ? { f: f, b: b } : null;
          if (p.phase === 'download') {
            if (el) el.b.hidden = false;
            var pct = p.pct == null ? 0 : p.pct;
            if (el) el.f.style.width = Math.min(100, pct) + '%';
            stat.className = 'probe-status run';
            stat.textContent = '下载中 ' + pct + '% · ' + (p.gotMB || 0) + '/' + (p.totalMB || '?') + 'MB · ' + (p.rateKBs || 0) + 'KB/s';
          } else if (p.phase === 'verify') {
            stat.className = 'probe-status run'; stat.textContent = '下载完成，校验 sha256…';
          } else if (p.phase === 'install') {
            if (el) el.f.style.width = '100%';
            stat.className = 'probe-status ok';
            stat.textContent = '✓ ' + (p.msg || '已提交系统安装');
            notes.textContent = '请在系统安装弹窗中点「安装/继续」。升级安装会保留全部学习记录与收藏；不要卸载旧版后再装。';
            upBtn.disabled = false; btn.disabled = false;
          } else if (p.phase === 'error') {
            if (el) el.b.hidden = true;
            stat.className = 'probe-status bad';
            stat.textContent = '✗ 更新失败：' + (p.msg || '未知原因');
            notes.textContent = '可到 GitHub releases 页手动下载，或稍后重试。学习记录未受影响。';
            upBtn.disabled = false; btn.disabled = false;
          }
        };
        try {
          var r = JialeUpd.startUpdate(updGot.apk, updGot.apkSha256 || '');
          if (r !== 'started') { stat.className = 'probe-status bad'; stat.textContent = '✗ 无法启动下载：' + r; upBtn.disabled = false; btn.disabled = false; bar.hidden = true; }
        } catch (e) {
          stat.className = 'probe-status bad'; stat.textContent = '✗ 启动下载异常：' + String(e && e.name || e);
          upBtn.disabled = false; btn.disabled = false; bar.hidden = true;
        }
      } else {
        // 网页：注销 SW + 清 Cache Storage + 带参刷新。localStorage（收藏/进度）不动。
        upBtn.disabled = true; btn.disabled = true;
        stat.className = 'probe-status run'; stat.textContent = '清理旧版本缓存中…';
        var wiped = [];
        try { if (navigator.serviceWorker) { var regs = await navigator.serviceWorker.getRegistrations(); for (var i = 0; i < regs.length; i++) await regs[i].unregister(); wiped.push('注销SW×' + regs.length); } } catch (e) { wiped.push('SW注销失败:' + String(e && e.name || e)); }
        try { if (window.caches) { var ks = await caches.keys(); for (var j = 0; j < ks.length; j++) await caches.delete(ks[j]); wiped.push('清缓存×' + ks.length); } } catch (e) { wiped.push('清缓存失败:' + String(e && e.name || e)); }
        stat.textContent = '已 ' + wiped.join('，') + '，正在刷新…（收藏与进度不受影响）';
        setTimeout(function () { location.replace(location.pathname + '?upd=' + Date.now()); }, 700);
      }
    };
    box.appendChild(h('div', { class: 'probe-row' }, btn, stat));
    box.appendChild(cur);
    box.appendChild(h('div', { class: 'probe-row', style: 'margin-top:8px;' }, upBtn));
    box.appendChild(bar);
    box.appendChild(notes);
    box.appendChild(h('div', { class: 'diag-detail', style: 'margin-top:8px;' },
      (IS_APK_SHELL ? 'APK 内：更新=原生下载+系统安装，学习记录保留' : '网页：更新=清缓存刷新，收藏与进度保留') +
      ' ｜ 检查源：' + MANIFEST_URLS.join(' → ') + ' ｜ 环境：' + location.protocol + '//' + (location.host || '本地文件')));
    $app.appendChild(box);

    // ② 付款赞助（12-10 用户要求：收款码不上架，需要赞助方式请另行联系获取）
    $app.appendChild(h('div', { class: 'mine-card' },
      h('div', { class: 'mine-card-title' }, '💗 付款赞助'),
      h('div', { class: 'mine-card-body' }, '如愿意支持本项目（图库/音频/运营成本），请通过私信联系我们获取赞助方式。'),
      h('div', { class: 'mine-card-tag' }, '收款方式不上架，私信获取')
    ));

    // ③ 私人订制（12-10 用户要求：联系方式不上架）
    $app.appendChild(h('div', { class: 'mine-card' },
      h('div', { class: 'mine-card-title' }, '✏️ 私人订制'),
      h('div', { class: 'mine-card-body' }, '定制词库/语音/功能：请通过私信联系洽谈需求与报价。'),
      h('div', { class: 'mine-card-tag' }, '联系方式不上架，私信获取')
    ));

    $app.appendChild(h('div', { style: 'margin-top:16px;color:var(--ink-2);font-size:14px;' },
      '收藏与学习进度保存在本机浏览器/App 的本地存储里，卸载或清除站点数据会清空（升级安装不受影响）。'));
  }

  /* ---------- Dock 绑定 ---------- */
  function bindDock() {
    const dock = document.getElementById('dock');
    const title = document.getElementById('dock-title');
    const sub = document.getElementById('dock-sub');
    document.getElementById('dock-close').onclick = () => Audio.stop();
    const rb = document.getElementById('dock-repeat');
    function paintRepeat() {
      const on = Audio.isRepeat();
      rb.setAttribute('aria-pressed', on ? 'true' : 'false');
      rb.textContent = on ? '🔁开' : '🔁';           // 文字态，不只靠颜色
      rb.title = on ? '跟读：开（再点关闭）' : '跟读：关';
    }
    paintRepeat();
    rb.onclick = () => { const v = !Audio.isRepeat(); Audio.setRepeat(v); paintRepeat(); paintAllRepBtns(); toast(v ? '跟读：开' : '跟读：已停'); };
    Audio.on((ev, info) => {
      // repeat 状态只有一个事实源：卡上按钮、dock 图标都跟着 notify('repeat') 刷，不各画各的
      if (ev === 'repeat') { paintRepeat(); paintAllRepBtns(); return; }
      if (ev === 'start') {
        dock.hidden = false;
        title.textContent = (info && (info.label || info.text)) || '';
        sub.textContent = info && info.src === 'mp3' ? '取音频…（预置 mp3）' : '准备播放…';
      } else if (ev === 'playing') {
        sub.textContent = (info && info.src === 'tts') ? '浏览器语音合成（TTS）' : '播放中';
      } else if (ev === 'fallback') {
        const payload = info || {};
        sub.textContent = '音频未就绪，已切浏览器 TTS';
        if (payload.fromReason) toast('音频不可用（' + payload.fromReason + '），已改用语音合成');
      } else if (ev === 'error') {
        const payload = info || {};
        dock.hidden = false;
        const d = (payload.msg || '播放失败') + (payload.diag ? diagStr(payload.diag) : '');
        sub.textContent = d;
        toast(d, 4600);
      } else if (ev === 'silent') {
        const payload = info || {};
        dock.hidden = false;
        sub.textContent = payload.msg || '已播放但输出为 0（查媒体音量/设备）';
        toast(payload.msg || '已播放但输出为 0，请查媒体音量', 3600);
      } else if (ev === 'end' || ev === 'stop') {
        if (ev === 'stop') dock.hidden = true;
        else sub.textContent = '播放完毕';
      }
    });
  }

  /* ---------- 事件绑定 ---------- */
  function bindNav() {
    document.querySelectorAll('[data-nav]').forEach((b) => {
      // 顶部 tab＝切模块：12-10 改口径后不再强制归零，而是恢复该模块自己的记忆位（无记录才归顶）
      b.addEventListener('click', () => go(b.dataset.nav));
    });
    // 滑动切条：左右滑切上/下一个（v1.1.17 重写判定）。
    // 旧实现只看横向位移（|dx|>60 就切）：竖向长滑带着横向漂移会误切（用户实测「上下滑动很容易触发」）。
    // 优秀实践（Android/iOS 手势判定同款思路）：
    //  ① 双轴记录 + 【滑动早期锁向】：touchmove 里位移超过 12px 就按 |dx| 与 |dy| 的比例锁定 h/v，
    //     竖向手势立刻出局——竖滑到收尾时的横向漂移不再被误判；
    //  ② 触发需【同时】满足：横向主导（|dx| ≥ 1.6×|dy|）、最小位移（|dx| ≥ 60px）、
    //     手势时长 ≤ 800ms（快速轻扫才切，慢拖阅读不切）；
    //  ③ 多指/中途抬起第二根手指视为取消；touchstart 不做元素白名单（卡片上左滑仍是合法手势）。
    let g = null;                                     // {x0,y0,t0,res:'h'|'v'|null}
    $app.addEventListener('touchstart', (e) => {
      g = (e.touches.length === 1)
        ? { x0: e.touches[0].clientX, y0: e.touches[0].clientY, t0: Date.now(), res: null }
        : null;
    }, { passive: true });
    $app.addEventListener('touchmove', (e) => {
      if (!g || g.res || e.touches.length !== 1) return;
      const dx = e.touches[0].clientX - g.x0, dy = e.touches[0].clientY - g.y0;
      if (Math.abs(dx) < 12 && Math.abs(dy) < 12) return;
      g.res = (Math.abs(dx) > Math.abs(dy) * 1.6) ? 'h' : 'v';   // 早期锁向：竖向即出局
    }, { passive: true });
    $app.addEventListener('touchend', (e) => {
      if (!g) return;
      const gg = g; g = null;
      if (e.touches.length > 0) return;                 // 还有手指按着＝多指手势，不判
      if (gg.res === 'v') return;                       // 早期已判为竖向 → 无论收尾如何都不切
      const dx = e.changedTouches[0].clientX - gg.x0;
      const dy = e.changedTouches[0].clientY - gg.y0;
      const dur = Date.now() - gg.t0;
      const isH = Math.abs(dx) >= 60 && Math.abs(dx) >= Math.abs(dy) * 1.6 && dur <= 800;
      if (!isH) return;
      const kind = KIND_OF_ROUTE[route.name];
      if (!kind || !route.params.id) return;
      const r = neighbour(kind, route.params.id, dx < 0 ? 1 : -1);
      if (r.id) go(ROUTE_OF_KIND[kind], { id: r.id });  // 首/尾或拿不到序→不动，不绕回
    }, { passive: true });
  }

  /* ---------- 启动 ---------- */
  // 供 letters.js 复用同一套跟读按钮 / 前后切换行 / 现场抓取（同一事实源，不各画各的）；模块内部辅助，非公开 API
  window.JLE = {
    mkRepeatBtn: mkRepeatBtn, paintAllRepBtns: paintAllRepBtns, playBtn: playBtn,
    mkNavRow: mkNavRow, captureListContext: captureListContext,
  };

  function boot() {
    bindNav(); bindDock();
    var v = document.getElementById('appver'); if (v) v.textContent = '构建 ' + APP_VERSION + ' · 预置 mp3 播放';
    // APK 壳（虚拟 https 源带 ?apk=1）不注册 SW：assets 由 shouldInterceptRequest 直供，
    // 自定义源＋请求拦截下 SW 的缓存语义不可靠，宁可不吃缓存也不要出错
    var inApkShell = /[?&]apk=1/.test(location.search);
    if (!Data.State.isFile && !inApkShell && 'serviceWorker' in navigator) {
      navigator.serviceWorker.register('sw.js').catch(() => {});
    }
    go('home');
  }
  document.addEventListener('DOMContentLoaded', boot);
})();
