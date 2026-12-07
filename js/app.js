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
      h('p', null, '启明英语 · BrightStart English，一天一点，从 1000 词到 1000 故事。'),
      h('div', { class: 'stats' },
        h('div', { class: 'stat' }, h('b', null, counts.words), '单词已就绪'),
        h('div', { class: 'stat' }, h('b', null, counts.sentences), '语句已就绪'),
        h('div', { class: 'stat' }, h('b', null, counts.stories), '故事已就绪'),
        h('div', { class: 'stat' }, h('b', null, audioN), '音频'),
        h('div', { class: 'stat' }, h('b', null, imgN), '真图'),
      )
    ));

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
    const fallback = w.fallbackImageUrl || '';
    const real = w.realImageUrl || '';  // 未来接真插画用；本轮全空
    if (real) {
      parts.push(h('img', { src: real, style: 'max-width:280px;border-radius:12px;', alt: w.word,
        onerror: (e) => { e.target.outerHTML = '<div style="font-size:96px;">' + (em || '📘') + '</div>'; } }));
    } else if (em) {
      parts.push(h('div', { style: 'font-size:96px;line-height:1;', 'data-role': 'primary-visual' }, em));
    } else if (fallback) {
      parts.push(h('img', { src: fallback, style: 'width:180px;height:180px;border-radius:12px;', alt: w.word }));
    } else {
      parts.push(h('div', { style: 'font-size:96px;' }, '📘'));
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
  async function renderStory(id) {
    let arr = [];
    try { arr = await Data.loadAll('stories'); } catch (_) {}
    const s = arr.find((x) => x.id === id);
    if (!s) { $app.appendChild(h('div', { class: 'empty-state' }, '未找到')); return; }
    Data.markSeen('stories', id);
    $app.appendChild(h('button', { class: 'btn-back', onclick: () => go('stories') }, '← 返回故事'));
    $app.appendChild(h('div', { class: 'detail-hero' },
      h('div', { class: 'visual' }, s.emoji || '📖'),
      h('div', { class: 'body' },
        h('div', { class: 'word', style: 'font-size:32px;' }, s.title),
        h('div', { class: 'zh' }, s.titleZh || ''),
        h('div', { class: 'actions' },
          h('button', { class: 'btn', onclick: () => playStory(s) }, '▶ 通听全文'),
          h('button', { class: 'btn secondary', onclick: () => { Audio.stop(); toast('已停止'); } }, '⏹ 停止'),
          h('button', { class: 'btn accent', onclick: (e) => { const on = Data.toggleFav('stories', id); e.currentTarget.textContent = on ? '⭐ 已收藏' : '☆ 收藏'; } }, Data.isFav('stories', id) ? '⭐ 已收藏' : '☆ 收藏'),
          h('button', { class: 'btn warn', onclick: () => showQuiz(s) }, '✏️ 小测'),
        )
      )
    ));
    const body = h('div', { class: 'story-body' });
    (s.lines || []).forEach((ln, i) => {
      body.appendChild(h('div', {
        class: 'story-line', 'data-idx': i,
        onclick: () => Audio.play({ kind: 'story-line', id: s.id + '#' + i, text: ln.en, path: ln.audio, label: s.title + ' #' + (i + 1) }),
      },
        h('div', { class: 'en' }, ln.en),
        h('div', { class: 'zh' }, ln.zh || ''),
      ));
    });
    $app.appendChild(body);
    // 生词表
    if (s.vocab && s.vocab.length) {
      const box = h('div', { class: 'accordion' });
      box.appendChild(accItem('生词表', h('div', { class: 'chip-list' }, s.vocab.map((v) => h('button', {
        class: 'chip-word',
        onclick: () => { if (v.id) go('word', { id: v.id }); else Audio.speakText(v.word); },
      }, (v.emoji || '') + ' ' + v.word + (v.zh ? ' · ' + v.zh : ''))))));
      $app.appendChild(box);
    }
    // 完成标记
    $app.appendChild(h('div', { style: 'text-align:center;margin-top:16px;' },
      h('button', { class: 'btn secondary', onclick: () => { Data.markDone('stories', id); toast('已标记读完 🎉'); } }, Data.isDone('stories', id) ? '✓ 已读完' : '○ 标记读完')
    ));
  }
  async function playStory(s) {
    const lines = s.lines || [];
    for (let i = 0; i < lines.length; i++) {
      document.querySelectorAll('.story-line.playing').forEach((el) => el.classList.remove('playing'));
      const el = document.querySelector('.story-line[data-idx="' + i + '"]');
      if (el) { el.classList.add('playing'); el.scrollIntoView({ behavior: 'smooth', block: 'center' }); }
      await new Promise((resolve) => {
        const onNotify = (ev) => {
          if (ev === 'end' || ev === 'stop') { Audio.on && Data; resolve(); }
        };
        // 简化：监听 ended
        const handler = (ev, info) => {
          if (ev === 'end') { Audio.off && Audio.off(handler); resolve(); }
        };
        Audio.on(handler);
        Audio.play({ kind: 'story-line', id: s.id + '#' + i, text: lines[i].en, path: lines[i].audio, label: s.title + ' #' + (i + 1) }, { lang: 'en-US' });
        // fallback：如果没有 mp3 且没有 speechSynthesis，1.5s 跳下一句
        setTimeout(() => { Audio.off && Audio.off(handler); resolve(); }, Math.max(3000, (lines[i].en.length * 100)));
      });
    }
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
        title.textContent = info.label || info.text || '';
        sub.textContent = info.src === 'mp3' ? '使用预生成音频' : '浏览器语音合成（TTS 降级）';
      } else if (ev === 'playing') {
        sub.textContent = '正在播放';
      } else if (ev === 'fallback') {
        sub.textContent = '音频未生成，已切浏览器 TTS';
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
