/* app.js — 主逻辑：路由 + 首页 + 单词/语句/故事 + 收藏/进度 */
(function () {
  const { h, clear, toast, debounce, escapeAttr } = UI;
  const $app = document.getElementById('app');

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

  function setNavActive(name) {
    document.querySelectorAll('.tabs .tab').forEach((b) => {
      b.classList.toggle('active', b.dataset.nav === name);
    });
  }

  function go(name, params) {
    route = { name, params: params || {} };
    setNavActive(name === 'word' ? 'words' : name === 'sentence' ? 'sentences' : name === 'story' ? 'stories' : name);
    render();
    window.scrollTo(0, 0);
  }

  async function render() {
    clear($app);
    // file:// 兜底横幅
    if (Data.State.isFile) {
      $app.appendChild(h('div', { class: 'banner' },
        h('b', null, '本地以 file:// 打开无法加载 JSON 分片。'),
        ' 请用 ', h('code', null, 'python3 -m http.server 8080'),
        ' 起本地服务，或访问线上 Pages。'
      ));
    }
    try {
      switch (route.name) {
        case 'home': return renderHome();
        case 'words': return renderWords();
        case 'word': return renderWord(route.params.id);
        case 'sentences': return renderSentences();
        case 'sentence': return renderSentence(route.params.id);
        case 'stories': return renderStories();
        case 'story': return renderStory(route.params.id);
        case 'favorites': return renderFavorites();
        case 'progress': return renderProgress();
        case 'sound': return renderSoundDiag();
        default: return renderHome();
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
  }

  /* ---------- 试音自检组件（首页一次性，复用诊断引擎） ---------- */
  function renderAudioProbe() {
    const status = h('div', { class: 'probe-status', id: 'probe-status' }, '未测试');
    const btn = h('button', { class: 'btn secondary', id: 'btn-probe' }, '🔊 试音自检');
    btn.onclick = () => {
      status.textContent = '测试中…（约 1 秒，会播测试音）'; status.className = 'probe-status run';
      btn.disabled = true;
      // probe 在按钮 click 的同步栈里解锁 AudioContext，跨 await 也保住授权
      Promise.resolve(Audio.probe()).then((R) => {
        btn.disabled = false;
        const cls = (R.conclusion && R.conclusion.cls) || '';
        status.className = 'probe-status ' + (cls === 'ok' ? 'ok' : cls === 'warn' ? 'warn' : cls === 'bad' ? 'bad' : 'run');
        status.textContent = R.conclusion ? R.conclusion.text : '完成';
      });
    };
    const link = h('button', { class: 'link', onclick: () => go('sound') }, '打开完整声音诊断面板 →');
    return h('section', { class: 'probe' },
      h('div', { class: 'probe-title' }, '设备能不能出声？先自检（引擎/音量/设备/TTS 一眼定位）'),
      h('div', { class: 'probe-row' }, btn, status),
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
      $app.appendChild(h('div', { class: 'empty-state' },
        h('div', { class: 'em' }, '📭'),
        h('div', null, '数据尚未生成，请先运行 tools/build.py')
      ));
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
    renderWordsList(words);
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
  let shownCount = 0, PAGE = 60;
  function renderWordsList(words) {
    const wrap = document.getElementById('word-list');
    if (!wrap) return;
    const filtered = filterWords(words);
    shownCount = Math.min(PAGE, filtered.length);
    clear(wrap);
    wrap.appendChild(renderWordGrid(filtered, shownCount));
    const pager = h('div', { class: 'pager' });
    const info = h('div', { class: 'info' }, `已显示 ${Math.min(shownCount, filtered.length)} / ${filtered.length}`);
    const more = h('button', null, '加载更多');
    more.onclick = () => {
      shownCount = Math.min(shownCount + PAGE, filtered.length);
      clear(wrap);
      wrap.appendChild(renderWordGrid(filtered, shownCount));
      info.textContent = `已显示 ${shownCount} / ${filtered.length}`;
      more.disabled = shownCount >= filtered.length;
    };
    more.disabled = shownCount >= filtered.length;
    pager.appendChild(more); pager.appendChild(info);
    wrap.appendChild(pager);
  }
  function renderWordGrid(words, limit) {
    const g = h('div', { class: 'grid' });
    words.slice(0, limit).forEach((w) => g.appendChild(wordCard(w)));
    return g;
  }
  function wordCard(w) {
    // 主显：emoji（安卓真机 Noto Color Emoji 直出彩色图形）
    // 兜底：仅当 emoji 缺失或渲染失败时才用 fallbackImageUrl（主题色块首字母 SVG）
    const em = w.emoji || '';
    const fallback = w.fallbackImageUrl || '';
    let visual;
    if (em) {
      visual = h('div', { class: 'em', 'data-word': w.word }, em);
    } else if (fallback) {
      visual = h('img', { class: 'img', loading: 'lazy', src: fallback, alt: w.word,
        onerror: (e) => { e.target.outerHTML = '<div class="em">📘</div>'; } });
    } else {
      visual = h('div', { class: 'em' }, '📘');
    }
    const tags = h('div', { class: 'tags' });
    if (w.grade) tags.appendChild(h('span', { class: 'tag' }, w.grade + ' 年级'));
    if (w.topicCode && TOPIC_META[w.topicCode]) tags.appendChild(h('span', { class: 'tag' }, TOPIC_META[w.topicCode].label));
    return h('button', { class: 'card', onclick: () => go('word', { id: w.id }) },
      visual,
      h('div', { class: 'word' }, w.word),
      w.phonetic ? h('div', { class: 'phon' }, w.phonetic) : null,
      h('div', { class: 'zh' }, truncate(w.translation || w.zh || '', 26)),
      tags,
    );
  }
  function truncate(s, n) { s = String(s || ''); return s.length > n ? s.slice(0, n - 1) + '…' : s; }

  /* ---------- 单词详情（十项维度） ---------- */
  async function renderWord(id) {
    const w = await Data.getWord(id);
    if (!w) { $app.appendChild(h('div', { class: 'empty-state' }, '未找到该词')); return; }
    Data.markSeen('words', id);
    // 进入详情即后台预取该词音频（不挡手势链，只为下次点击瞬时+离线可播）
    if (Audio.prefetchMany) Audio.prefetchMany([w.audioWord, w.audioExample].filter(Boolean));
    const back = h('button', { class: 'btn-back', onclick: () => go('words') }, '← 返回单词');
    $app.appendChild(back);

    // 主显优先 emoji；emoji 空或渲染失败时才落回 fallbackImageUrl 首字色块；再空则 📘
    const em = w.emoji || '';
    const fallback = w.fallbackImageUrl || '';
    let heroVisual;
    if (em) heroVisual = h('div', { class: 'visual', 'data-word': w.word }, em);
    else if (fallback) heroVisual = h('div', { class: 'visual' },
      h('img', { src: fallback, alt: w.word, style: 'width:100%;height:100%;object-fit:cover;',
        onerror: (e) => { e.target.outerHTML = '📘'; } }));
    else heroVisual = h('div', { class: 'visual' }, '📘');

    const hero = h('div', { class: 'detail-hero' },
      heroVisual,
      h('div', { class: 'body' },
        h('div', { class: 'word' }, w.word),
        w.phonetic ? h('div', { class: 'phon' }, w.phonetic) : null,
        h('div', { class: 'zh' }, w.translation || w.zh || ''),
        h('div', { class: 'actions' },
          h('button', { class: 'btn', onclick: () => Audio.play({ kind: 'word', id, text: w.word, path: w.audioWord, label: w.word }, { lang: 'en-US' }) }, '🔊 读音'),
          w.exampleSentence && h('button', { class: 'btn secondary', onclick: () => Audio.play({ kind: 'example', id, text: w.exampleSentence.en, path: w.audioExample, label: w.word + ' 例句' }, { lang: 'en-US' }) }, '🗣️ 例句'),
          h('button', { class: 'btn accent', onclick: (e) => { const on = Data.toggleFav('words', id); e.currentTarget.setAttribute('aria-pressed', on ? 'true' : 'false'); toast(on ? '已收藏' : '已取消'); } }, Data.isFav('words', id) ? '⭐ 已收藏' : '☆ 收藏'),
          h('button', { class: 'btn secondary', onclick: (e) => { Data.markDone('words', id); toast('已标记学会'); e.currentTarget.textContent = '✓ 已学会'; } }, Data.isDone('words', id) ? '✓ 已学会' : '○ 标记学会'),
        )
      )
    );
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
    sections.forEach((s, i) => acc.appendChild(accItem(s.title, s.body, i < 4)));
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
        h('button', { class: 'mini-play', onclick: () => Audio.play({ kind: 'word', id: w.id, text: w.word, path: w.audioWord, label: w.word }) }, '▶'),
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
    if (w.translation) parts.push(h('div', { class: 'row' }, h('b', null, '中文：'), w.translation));
    if (w.definition) parts.push(h('div', { class: 'row' }, h('b', null, 'English：'), w.definition));
    if (!parts.length) parts.push(empty());
    return parts;
  }
  function exampleBlock(w) {
    if (!w.exampleSentence) return empty();
    const ex = w.exampleSentence;
    return h('div', { class: 'row' },
      h('button', { class: 'mini-play', onclick: () => Audio.play({ kind: 'example', id: w.id, text: ex.en, path: w.audioExample, label: w.word + ' 例句' }) }, '▶'),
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
      h('button', { class: 'mini-play', onclick: () => Audio.speakText(p.en) }, '▶'),
      h('div', null, h('div', { class: 'en' }, p.en), h('div', { class: 'zh' }, p.zh || ''))
    ));
  }
  function formBlock(w) {
    if (!w.forms || !w.forms.length) return empty();
    const box = h('div', { class: 'forms' });
    w.forms.forEach((f) => box.appendChild(h('span', { class: 'form' }, h('b', null, f.label || f.pos), ' ', f.value)));
    return box;
  }
  function listBlock(items, emptyMsg, withSpeak) {
    if (!items || !items.length) return empty(emptyMsg || '暂无');
    const box = h('div', { class: 'chip-list' });
    items.forEach((x) => box.appendChild(h('button', { class: 'chip-word', onclick: () => withSpeak !== false && Audio.speakText(typeof x === 'string' ? x : x.en) }, typeof x === 'string' ? x : (x.en || ''))));
    return box;
  }
  function similarBlock(items) {
    if (!items || !items.length) return empty();
    const box = h('div', { class: 'chip-list' });
    items.forEach((s) => box.appendChild(h('button', { class: 'chip-word', onclick: () => {
      if (s.id) go('word', { id: s.id }); else Audio.speakText(s.word);
    } },
      s.word, s.note ? h('span', { style: 'color:var(--ink-2);font-size:12px;margin-left:6px;' }, s.note) : null,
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
    if (!arr.length) { $app.appendChild(h('div', { class: 'empty-state' }, h('div', { class: 'em' }, '📭'), h('div', null, '语句数据尚未生成'))); return; }
    const scenes = ['all', ...Array.from(new Set(arr.map((s) => s.scene).filter(Boolean)))];
    const bar = h('div', { class: 'filters' },
      mkSelect('场景', scenes, sentFilter.scene, (v) => { sentFilter.scene = v; drawList(); }),
      h('input', { type: 'search', placeholder: '搜索句子或中文…', oninput: debounce((e) => { sentFilter.q = e.target.value.trim().toLowerCase(); drawList(); }, 200) })
    );
    $app.appendChild(bar);
    const wrap = h('div', { id: 'sent-list' }); $app.appendChild(wrap);
    function drawList() {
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
      f.slice(0, 200).forEach((s) => g.appendChild(sentCard(s)));
      wrap.appendChild(g);
      if (f.length > 200) wrap.appendChild(h('div', { class: 'info', style: 'text-align:center;color:var(--ink-2);margin-top:12px;' }, `共 ${f.length} 句，仅显示前 200 条`));
    }
    drawList();
  }
  function sentCard(s) {
    return h('button', { class: 'card', onclick: () => go('sentence', { id: s.id }) },
      h('div', { class: 'em' }, s.sceneEmoji || '💬'),
      h('div', { class: 'word', style: 'font-size:16px;font-weight:600;line-height:1.4;' }, truncate(s.en, 42)),
      h('div', { class: 'zh' }, truncate(s.zh, 30)),
      s.scene ? h('div', { class: 'tags' }, h('span', { class: 'tag' }, s.scene)) : null,
    );
  }
  async function renderSentence(id) {
    let arr = [];
    try { arr = await Data.loadAll('sentences'); } catch (_) {}
    const s = arr.find((x) => x.id === id);
    if (!s) { $app.appendChild(h('div', { class: 'empty-state' }, '未找到')); return; }
    Data.markSeen('sentences', id);
    $app.appendChild(h('button', { class: 'btn-back', onclick: () => go('sentences') }, '← 返回语句'));
    $app.appendChild(h('div', { class: 'detail-hero' },
      h('div', { class: 'visual' }, s.sceneEmoji || '💬'),
      h('div', { class: 'body' },
        h('div', { class: 'word', style: 'font-size:32px;' }, s.en),
        h('div', { class: 'zh', style: 'margin-top:8px;' }, s.zh),
        h('div', { class: 'actions' },
          h('button', { class: 'btn', onclick: () => Audio.play({ kind: 'sentence', id, text: s.en, path: s.audio, label: s.en }) }, '🔊 朗读'),
          h('button', { class: 'btn secondary', onclick: () => { Audio.setRepeat(true); Audio.play({ kind: 'sentence', id, text: s.en, path: s.audio, label: s.en }); toast('已开启重复'); } }, '🔁 跟读'),
          h('button', { class: 'btn accent', onclick: (e) => { const on = Data.toggleFav('sentences', id); e.currentTarget.textContent = on ? '⭐ 已收藏' : '☆ 收藏'; } }, Data.isFav('sentences', id) ? '⭐ 已收藏' : '☆ 收藏'),
        )
      )
    ));
    const box = h('div', { class: 'accordion' });
    if (s.keywords && s.keywords.length) {
      box.appendChild(accItem('关键词', h('div', { class: 'chip-list' }, s.keywords.map((k) => h('button', { class: 'chip-word', onclick: () => Audio.speakText(k) }, k)))));
    }
    if (s.scene) box.appendChild(accItem('场景', h('div', null, s.scene + (s.sceneNote ? ' · ' + s.sceneNote : ''))));
    if (s.grade) box.appendChild(accItem('年级', h('div', null, s.grade)));
    if (s.note) box.appendChild(accItem('讲解', h('div', null, s.note)));
    if (box.children.length) $app.appendChild(box);
  }

  /* ---------- 故事列表 ---------- */
  async function renderStories() {
    $app.appendChild(h('h2', null, '📖 分级故事'));
    let arr = [];
    try { arr = await Data.loadAll('stories'); } catch (_) {}
    if (!arr.length) { $app.appendChild(h('div', { class: 'empty-state' }, h('div', { class: 'em' }, '📭'), h('div', null, '故事数据尚未生成'))); return; }
    const levels = ['all', ...Array.from(new Set(arr.map((s) => s.level).filter(Boolean)))];
    const box = h('div', { class: 'filters' }, mkSelect('难度', levels, 'all', (v) => { draw(v); }));
    $app.appendChild(box);
    const wrap = h('div', { id: 'story-list' }); $app.appendChild(wrap);
    function draw(lv) {
      const f = lv && lv !== 'all' ? arr.filter((s) => s.level === lv) : arr;
      clear(wrap);
      const g = h('div', { class: 'grid' });
      f.forEach((s) => g.appendChild(h('button', { class: 'card', onclick: () => go('story', { id: s.id }) },
        h('div', { class: 'em' }, s.emoji || '📖'),
        h('div', { class: 'word', style: 'font-size:18px;' }, truncate(s.title, 20)),
        h('div', { class: 'zh' }, truncate(s.titleZh || '', 26)),
        h('div', { class: 'tags' },
          s.level ? h('span', { class: 'tag' }, 'L' + s.level) : null,
          (s.lines ? s.lines.length + ' 句' : null),
        )
      )));
      wrap.appendChild(g);
    }
    draw('all');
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

  let storyPlaylist = null;   // { sid, lines, i, s }
  async function renderStory(id) {
    let arr = [];
    try { arr = await Data.loadAll('stories'); } catch (_) {}
    const s = arr.find((x) => x.id === id);
    if (!s) { $app.appendChild(h('div', { class: 'empty-state' }, '未找到')); return; }
    Data.markSeen('stories', id);
    stopStoryPlaylist();                       // 离开/重进时清掉上一串的播放
    if (Audio.prefetchMany) Audio.prefetchMany((s.lines || []).map((l) => l.audio).filter(Boolean).slice(0, 12));
    $app.appendChild(h('button', { class: 'btn-back', onclick: () => go('stories') }, '← 返回故事'));

    $app.appendChild(h('div', { class: 'detail-hero' },
      h('div', { class: 'visual' }, s.emoji || '📖'),
      h('div', { class: 'body' },
        h('div', { class: 'word', style: 'font-size:32px;' }, s.title),
        h('div', { class: 'zh' }, s.titleZh || ''),
        h('div', { class: 'actions' },
          h('button', { class: 'btn', onclick: () => playStory(s) }, '▶ 通听全文（动画）'),
          h('button', { class: 'btn secondary', onclick: () => { stopStoryPlaylist(); Audio.stop(); toast('已停止'); } }, '⏹ 停止'),
          h('button', { class: 'btn accent', onclick: (e) => { const on = Data.toggleFav('stories', id); e.currentTarget.textContent = on ? '⭐ 已收藏' : '☆ 收藏'; } }, Data.isFav('stories', id) ? '⭐ 已收藏' : '☆ 收藏'),
          h('button', { class: 'btn warn', onclick: () => showQuiz(s) }, '✏️ 小测'),
        )
      )
    ));

    // ===== 动画舞台 =====
    const stage = h('div', { class: 'story-stage ' + sceneOf(s), id: 'story-stage' });
    const sky = h('div', { class: 'stage-bg' });
    const character = h('div', { class: 'stage-char' }, s.emoji || '📖');
    const caption = h('div', { class: 'stage-caption' });
    stage.appendChild(sky); stage.appendChild(character); stage.appendChild(caption);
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
        class: 'story-line', 'data-idx': i,
        onclick: () => { stopStoryPlaylist(); Audio.play({ kind: 'story-line', id: s.id + '#' + i, text: ln.en, path: ln.audio, label: s.title + ' #' + (i + 1) }, { lang: 'en-US' }); },
      }, enEl, h('div', { class: 'zh' }, ln.zh || '')));
    });
    $app.appendChild(body);

    if (s.vocab && s.vocab.length) {
      const box = h('div', { class: 'accordion' });
      box.appendChild(accItem('生词表', h('div', { class: 'chip-list' }, s.vocab.map((v) => h('button', {
        class: 'chip-word',
        onclick: () => { if (v.id) go('word', { id: v.id }); else Audio.speakText(v.word); },
      }, (v.emoji || '') + ' ' + v.word + (v.zh ? ' · ' + v.zh : ''))))));
      $app.appendChild(box);
    }
    $app.appendChild(h('div', { style: 'text-align:center;margin-top:16px;' },
      h('button', { class: 'btn secondary', onclick: () => { Data.markDone('stories', id); toast('已标记读完 🎉'); } }, Data.isDone('stories', id) ? '✓ 已读完' : '○ 标记读完')
    ));
  }

  // 播放第 i 句的动画（角色位移/表情、场景转场、逐句高亮、关键词脉冲）
  function applyStageFx(i) {
    const stage = document.getElementById('story-stage');
    if (!stage || !storyPlaylist) return;
    const s = storyPlaylist.s, lines = s.lines || [];
    const ln = lines[i] || {};
    const charEl = stage.querySelector('.stage-char');
    const caption = stage.querySelector('.stage-caption');
    const fx = lineFx(s, i);
    // 场景转场：重放 bg 动画
    stage.classList.remove('is-switching'); void stage.offsetWidth; stage.classList.add('is-switching');
    // 角色动作：先清空动画类再挂新类，保证重复播放能重触发
    if (charEl) {
      charEl.className = 'stage-char';
      if (/slide-l/.test(fx.join(' '))) charEl.classList.add('act-slide-l');
      else if (/slide-r/.test(fx.join(' '))) charEl.classList.add('act-slide-r');
      if (/bob/.test(fx.join(' '))) charEl.classList.add('act-bob');
      if (/jump|pop/.test(fx.join(' '))) charEl.classList.add('act-pop');
      if (/shake|wiggle/.test(fx.join(' '))) charEl.classList.add('act-wiggle');
      // 表情/道具：本行有关键生词时角色「举起」该 emoji
      const emph = emphasisOf(ln.en, s.vocab);
      const vk = emph && (s.vocab || []).find((v) => v.word && v.word.toLowerCase() === emph.toLowerCase());
      charEl.textContent = (vk && vk.emoji) ? vk.emoji : (s.emoji || '📖');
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

  // ★ 通听全文：首句必须在 click 的同步栈里起播（保住安卓用户手势链），后续靠 Audio 事件推进
  function playStory(s) {
    const lines = s.lines || [];
    if (!lines.length) { toast('这篇故事没有可播放的行'); return; }
    storyPlaylist = { sid: s.id, s: s, lines: lines, i: 0 };
    applyStageFx(0);
    Audio.play({ kind: 'story-line', id: s.id + '#0', text: lines[0].en, path: lines[0].audio, label: s.title + ' #1' }, { lang: 'en-US' });
  }
  // 由 Audio 的 end / error 事件驱动的推进器（bindDock 里注册一次）
  function onAudioEventForStory(ev, info) {
    if (!storyPlaylist) return;
    if (ev === 'end') {
      storyPlaylist.i += 1;
      if (storyPlaylist.i >= storyPlaylist.lines.length) { stopStoryPlaylist(); return; }
      applyStageFx(storyPlaylist.i);
      const ln = storyPlaylist.lines[storyPlaylist.i];
      // 上一句 end 属于用户已交互过的会话，Chrome 允许继续自动播放
      Audio.play({ kind: 'story-line', id: storyPlaylist.sid + '#' + storyPlaylist.i, text: ln.en, path: ln.audio, label: storyPlaylist.s.title + ' #' + (storyPlaylist.i + 1) }, { lang: 'en-US' });
    } else if (ev === 'error') {
      const payload = info || {};
      if (payload.reason === 'AbortError') return;
      stopStoryPlaylist();
      toast('播放中断：' + (payload.msg || payload.reason || '未知'), 3200);
    } else if (ev === 'stop') {
      // 用户手动停止，清高亮即可
    }
  }
  function stopStoryPlaylist() {
    storyPlaylist = null;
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
    $app.appendChild(h('div', { class: 'diag-guide' },
      h('b', null, '先做这一步：'), '把系统『媒体音量』拉起来（不是铃声音量）——安卓上「有动画但没声音」最常见就是媒体音量为 0。JS 读不到系统音量，所以面板只判断『引擎/信号/解码/TTS/设备』，音量这一步靠你确认。'));

    const runBtn = h('button', { class: 'btn', id: 'btn-diag' }, '▶ 开始诊断（会播 0.5s 测试音）');
    const out = h('div', { class: 'diag-out', id: 'diag-out' }, '尚未诊断。');
    $app.appendChild(h('div', { class: 'diag-actions' }, runBtn));
    $app.appendChild(out);

    function row(s) {
      const badge = s.ok ? '✓' : '✕';
      const cls = s.ok ? 'ok' : 'bad';
      return h('div', { class: 'diag-row ' + cls },
        h('span', { class: 'diag-badge' }, badge),
        h('div', { class: 'diag-txt' }, h('b', null, s.name), h('div', { class: 'diag-detail' }, s.detail || '')));
    }
    function run() {
      out.className = 'diag-out';
      out.textContent = '诊断中…（AudioContext 唤醒 → 测试音 → 拉取解码 mp3 → 查 TTS → 枚举设备）';
      runBtn.disabled = true;
      Audio.diagnose().then(function (R) {
        runBtn.disabled = false;
        clear(out);
        out.appendChild(h('div', { class: 'diag-conclusion ' + (R.conclusion ? R.conclusion.cls : '') },
          R.conclusion ? R.conclusion.text : '诊断完成'));
        ['s1', 's2', 's3', 's4', 's5'].forEach(function (k) { if (R[k]) out.appendChild(row(R[k])); });
        // 输出设备选择（若支持 setSinkId）
        if (R.s5 && R.s5.setSink) {
          Audio.devicesInfo().then(function (dv) {
            const sel = h('select', { 'aria-label': '输出设备', onchange: (e) => { Audio.setSinkId(e.target.value || null); toast('已切换输出'); } },
              h('option', { value: '' }, '默认输出'));
            (dv.outputs || []).forEach((d, i) => sel.appendChild(h('option', { value: d.id }, d.label || ('输出 ' + (i + 1)))));
            out.appendChild(h('div', { class: 'diag-row' }, h('div', { class: 'diag-txt' }, h('b', null, '输出设备选择'), sel)));
          });
        }
        // 导出机器可读 JSON（本机无浏览器代跑，把真机面板结果发回给助手定位）
        const jsonStr = JSON.stringify({ ts: new Date().toISOString(), ua: navigator.userAgent,
          ctxState: (Audio.ctxState && Audio.ctxState()) || null, s1: R.s1, s2: R.s2, s3: R.s3, s4: R.s4, s5: R.s5,
          conclusion: R.conclusion }, null, 1);
        const ta = h('textarea', { class: 'diag-json', readonly: true, rows: 6, style: 'width:100%;font-size:11px;margin-top:8px;' });
        ta.value = jsonStr;
        const copyBtn = h('button', { class: 'btn secondary' }, '📋 复制结果 JSON');
        copyBtn.onclick = () => {
          ta.hidden = false;
          try { ta.select(); document.execCommand && document.execCommand('copy'); } catch (_) {}
          if (navigator.clipboard) navigator.clipboard.writeText(jsonStr).catch(() => {});
          toast('已复制，可粘贴发给助手');
        };
        const dlBtn = h('button', { class: 'btn secondary' }, '⬇ 下载 audio-diagnose.json');
        dlBtn.onclick = () => {
          const blob = new Blob([jsonStr], { type: 'application/json' });
          const a = document.createElement('a'); a.href = URL.createObjectURL(blob);
          a.download = 'audio-diagnose.json'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
        };
        out.appendChild(h('div', { style: 'margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;' }, copyBtn, dlBtn));
        out.appendChild(ta); ta.hidden = true;
        out.appendChild(h('div', { style: 'margin-top:12px;color:var(--ink-2);font-size:14px;' },
          '仍没声音？', h('button', { class: 'chip-word', onclick: () => go('words') }, '去单词页点🔊听一个词'),
          '，看播放 dock 是否显示『已解码但在播，输出峰值≈0…』（=音量/设备问题）还是『拒绝自动播放』（=手势问题）。'));
      });
    }
    runBtn.onclick = run;
  }

  /* ---------- 收藏 ---------- */
  async function renderFavorites() {
    $app.appendChild(h('h2', null, '⭐ 我的收藏'));
    const favs = Data.State.favorites;
    const words = (favs.words || []).length, sentences = (favs.sentences || []).length, stories = (favs.stories || []).length;
    if (!words && !sentences && !stories) {
      $app.appendChild(h('div', { class: 'empty-state' }, h('div', { class: 'em' }, '🌟'), h('div', null, '还没有收藏，先去卡片页点☆')));
      return;
    }
    $app.appendChild(h('div', { class: 'stat-grid' },
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, words), h('div', { class: 'lbl' }, '收藏单词')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, sentences), h('div', { class: 'lbl' }, '收藏语句')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, stories), h('div', { class: 'lbl' }, '收藏故事')),
    ));
    if (words) {
      const all = await Data.loadAll('words');
      const list = favs.words.map((id) => all.find((w) => w.id === id)).filter(Boolean);
      $app.appendChild(h('h3', null, '单词'));
      $app.appendChild(renderWordGrid(list, list.length));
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
    $app.appendChild(h('div', { class: 'stat-grid' },
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, seenW + '/' + (counts.words || 0)), h('div', { class: 'lbl' }, '单词浏览')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, doneW + '/' + (counts.words || 0)), h('div', { class: 'lbl' }, '单词学会')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, seenS + '/' + (counts.sentences || 0)), h('div', { class: 'lbl' }, '语句浏览')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, doneS + '/' + (counts.sentences || 0)), h('div', { class: 'lbl' }, '语句学会')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, seenT + '/' + (counts.stories || 0)), h('div', { class: 'lbl' }, '故事浏览')),
      h('div', { class: 'stat-tile' }, h('div', { class: 'num' }, doneT + '/' + (counts.stories || 0)), h('div', { class: 'lbl' }, '故事读完')),
    ));
    $app.appendChild(h('div', { style: 'margin-top:20px;color:var(--ink-2);font-size:14px;' }, '数据保存在设备本地，卸载浏览器会清空。'));
  }

  /* ---------- Dock 绑定 ---------- */
  function bindDock() {
    Audio.on(onAudioEventForStory);   // 故事播放推进/失败提示（缺陷一+三联动）
    const dock = document.getElementById('dock');
    const title = document.getElementById('dock-title');
    const sub = document.getElementById('dock-sub');
    document.getElementById('dock-close').onclick = () => Audio.stop();
    const rb = document.getElementById('dock-repeat');
    rb.setAttribute('aria-pressed', Audio.isRepeat() ? 'true' : 'false');
    rb.onclick = () => { const v = !Audio.isRepeat(); Audio.setRepeat(v); rb.setAttribute('aria-pressed', v ? 'true' : 'false'); };
    Audio.on((ev, info) => {
      if (ev === 'start') {
        dock.hidden = false;
        title.textContent = (info && (info.label || info.text)) || '';
        sub.textContent = info && info.src === 'mp3' ? '使用预生成音频' : '准备播放…';
      } else if (ev === 'playing') {
        sub.textContent = (info && info.src === 'tts') ? '浏览器语音合成（TTS）' : '正在播放';
      } else if (ev === 'fallback') {
        const payload = info || {};
        sub.textContent = '音频未就绪，已切浏览器 TTS';
        if (payload.fromReason) toast('音频不可用（' + payload.fromReason + '），已改用语音合成');
      } else if (ev === 'error') {
        const payload = info || {};
        dock.hidden = false;
        sub.textContent = (payload.msg || '播放失败');
        if (payload.msg) toast(payload.msg, 3200);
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
      b.addEventListener('click', () => go(b.dataset.nav));
    });
    // 滑动切词：左右滑（简单阈值）
    let x0 = null;
    $app.addEventListener('touchstart', (e) => { if (e.touches.length === 1) x0 = e.touches[0].clientX; }, { passive: true });
    $app.addEventListener('touchend', (e) => {
      if (x0 == null) return;
      const dx = (e.changedTouches[0].clientX - x0);
      if (Math.abs(dx) > 60 && route.name === 'word') {
        // 切上/下一个词
        const all = Array.from(Data.State.words.byId.values());
        if (!all.length) return;
        const i = all.findIndex((w) => w.id === route.params.id);
        if (i < 0) return;
        const ni = Math.max(0, Math.min(all.length - 1, i + (dx < 0 ? 1 : -1)));
        go('word', { id: all[ni].id });
      }
      x0 = null;
    }, { passive: true });
  }

  /* ---------- 启动 ---------- */
  function boot() {
    bindNav(); bindDock();
    // 注册 SW（仅 HTTP 环境）
    if (!Data.State.isFile && 'serviceWorker' in navigator) {
      navigator.serviceWorker.register('sw.js').catch(() => {});
    }
    go('home');
  }
  document.addEventListener('DOMContentLoaded', boot);
})();
