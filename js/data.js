/* data.js — 分片懒加载器 + file:// 兜底 + 收藏/进度存储
 * 约定：/data/index.json 列出三类资源的分片清单与总数
 *      /data/words/shard-XXX.json 每片 ≤100 条
 */
(function (global) {
  const State = {
    isFile: location.protocol === 'file:',
    index: null,
    words: { shards: new Map(), byId: new Map(), allLoaded: false },
    sentences: { shards: new Map(), byId: new Map(), allLoaded: false },
    stories: { shards: new Map(), byId: new Map(), allLoaded: false },
    letters: { items: null, raw: null },
    favorites: loadLocal('bse-fav', { words: [], sentences: [], stories: [], letters: [] }),
    progress: loadLocal('bse-prog', { seen: {}, completed: {} }),
  };

  function loadLocal(key, def) {
    // PWA 环境 localStorage 可用；无则退化为内存（file:// 也可用）
    try {
      const raw = (global.localStorage && global.localStorage.getItem(key)) || null;
      if (raw) return Object.assign({}, def, JSON.parse(raw));
    } catch (_) {}
    global['__bse_' + key] = def;
    return JSON.parse(JSON.stringify(def));
  }
  function saveLocal(key, val) {
    try { if (global.localStorage) global.localStorage.setItem(key, JSON.stringify(val)); } catch (_) {}
    global['__bse_' + key] = val;
  }

  async function fetchJson(path) {
    var res;
    try {
      res = await fetch(path, { cache: 'no-store' });
    } catch (err) {
      // fetch 本身抛错（file:// 下被 CORS 拦＝TypeError: Failed to fetch）必须留痕，
      // 否则调用方 catch(_) 之后只会显示「数据尚未生成」，把加载失败说成没数据——本轮 APK 实拍就是这么被藏的
      rememberError(path + '：fetch 抛错 ' + String(err && err.name || '') + ' ' + String(err && err.message || '').slice(0, 60));
      throw err;
    }
    if (!res.ok) { rememberError(path + '：HTTP ' + res.status); throw new Error('fetch failed: ' + path + ' ' + res.status); }
    return res.json();
  }

  // 最近一次数据加载失败的原因（供页面可见显示，绝不静默吞错）
  var lastError = null;
  function rememberError(msg) { lastError = msg; try { global.__jleLastError = msg; } catch (_) {} }
  function getLastError() { return lastError; }

  async function ensureIndex() {
    if (State.index) return State.index;
    try {
      State.index = await fetchJson('data/index.json');
    } catch (err) {
      if (!lastError) rememberError('data/index.json：' + String(err && err.message || err));
      State.index = { error: String(err), words: [], sentences: [], stories: [] };
      throw err;
    }
    return State.index;
  }

  async function loadShard(kind, shardPath) {
    const bucket = State[kind];
    if (bucket.shards.has(shardPath)) return bucket.shards.get(shardPath);
    const arr = await fetchJson(shardPath);
    bucket.shards.set(shardPath, arr);
    (Array.isArray(arr) ? arr : []).forEach((x) => { if (x && x.id) bucket.byId.set(x.id, x); });
    return arr;
  }

  async function loadAll(kind) {
    await ensureIndex();
    const shards = (State.index[kind] || []);
    const bucket = State[kind];
    await Promise.all(shards.map((s) => loadShard(kind, s.path || s)));
    bucket.allLoaded = true;
    return Array.from(bucket.byId.values());
  }

  async function getWord(id) {
    if (State.words.byId.has(id)) return State.words.byId.get(id);    await ensureIndex();
    const meta = (State.index.wordById || {})[id];
    if (meta && meta.shard) {
      await loadShard('words', meta.shard);
      return State.words.byId.get(id) || null;
    }
    // 兜底：全量扫片（数据量小可接受）
    await loadAll('words');
    return State.words.byId.get(id) || null;
  }

  function toggleFav(kind, id) {
    const list = State.favorites[kind] || (State.favorites[kind] = []);
    const i = list.indexOf(id);
    if (i >= 0) list.splice(i, 1); else list.push(id);
    saveLocal('bse-fav', State.favorites);
    return i < 0;
  }
  function isFav(kind, id) {
    return (State.favorites[kind] || []).indexOf(id) >= 0;
  }
  function markSeen(kind, id) {
    State.progress.seen[kind] = State.progress.seen[kind] || {};
    State.progress.seen[kind][id] = Date.now();
    saveLocal('bse-prog', State.progress);
  }
  function markDone(kind, id) {
    State.progress.completed[kind] = State.progress.completed[kind] || {};
    State.progress.completed[kind][id] = Date.now();
    saveLocal('bse-prog', State.progress);
    return true;
  }
  // 可取消：翻转会话内「已学会」态，返回新态；计数随之增减（不再出现取消后虚高）
  function toggleDone(kind, id) {
    State.progress.completed[kind] = State.progress.completed[kind] || {};
    const has = !!State.progress.completed[kind][id];
    if (has) delete State.progress.completed[kind][id];
    else State.progress.completed[kind][id] = Date.now();
    saveLocal('bse-prog', State.progress);
    return !has;
  }
  function isDone(kind, id) {
    return !!((State.progress.completed[kind] || {})[id]);
  }
  function seenCount(kind) { return Object.keys(State.progress.seen[kind] || {}).length; }
  function doneCount(kind) { return Object.keys(State.progress.completed[kind] || {}).length; }

  // 字母模块：单文件 data/letters.json（26 条，不分片），一次载入缓存
  async function loadLetters() {
    if (State.letters.items) return State.letters.items;
    const d = await fetchJson('data/letters.json');
    State.letters.raw = d;
    State.letters.items = (d && d.items) || [];
    return State.letters.items;
  }
  async function getLetter(id) {
    const arr = await loadLetters();
    return arr.find((x) => x.id === id) || null;
  }

  global.Data = {
    State, ensureIndex, loadShard, loadAll, getWord,
    loadLetters, getLetter,
    toggleFav, isFav, markSeen, markDone, toggleDone, isDone, seenCount, doneCount,
    saveLocal, getLastError,
  };
})(window);
