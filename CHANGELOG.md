# CHANGELOG · 家乐英语启蒙 (Jiale English)

> sw.js 的 `VERSION` 每次发布必须取「严格递增且从未用过」的新值，否则平板命中旧缓存看不到改动。
> 下面记录每个版本号到底改了什么，避免"版本号跳得快却被当成小修"。

## v1.0.7（⑥⑦ 图片/动画：接入管线 + 故事 fx 内容绑定，画风待用户点编号）
- img/word/、img/sentence/ 目录建（.gitkeep）；tools/backfill_word_images.py：img/word/<id>.png 存在即回填 realImageUrl（现命中0，待用户图）
- app.js：新增 wordVisual()——真图→兜底SVG→emoji 可见降级链（真图 onerror 换兜底、无真图仍 emoji 为主不回归字母块）；wordCard/详情hero接入
- 故事动画内容绑定：新增 FX_MOTION/PROP_LEX/EMOTION_LEX + lineContent()；applyStageFx 每句按 fx 施加≥2项角色变化 + 句中名词(dog/apple/school…)生成道具层 emoji + 情绪词切表情；映射表 tools/fx_map.md；.stage-props CSS + jle-prop-in，支持 prefers-reduced-motion
- index.imgCount 口径改为统计 img/word+img/sentence 真插画(现0)；qc 新增「图片↔数据双向对账」image_reconcile(disk/refs/orphan/missing，缺图非零)；§17 断言
- 画风：候选 FB-004/FB-003/FD-005/FC-007（用户生成同题样张发用户选），02 记候选+待用户点编号后抄录所选原描述——**未自定画风**
- sw/APP v1.0.6→v1.0.7

## v1.0.6（② 定稿落地：phrases/forms 2208 条新音频生成+回填+入库）
- tools/gen_extra_audio.py --all 生成 **audio/phrase/pNNNN.mp3**（去重字典序编号，2208 条全成功、失败 0）+ tools/extra-audio-map.json（归一文本→文件名，幂等可复现）+ 失败清单
- --backfill：3,298 处 phrases/forms/compare 补 `audio` 字段（指向 audio/phrase 或复用 audio/word）
- app.js：phraseBlock 走 playEntry(p.audio)、formBlock 改可点 button + playEntry(f.audio)，无音频则可见提示不静默
- refresh_index 口径扩到 **5 目录**(含 audio/phrase)：audioCount 9219→**11427**；qc audio_reconcile 加 **phrase 第五类**(disk2208/refs2208/orphan0/missing0)；重跑顺序.sh 加 5b2 gen_extra+backfill(在刷 index 前)
- 自检 §16「六类均有可发音路径」断言 ✓；audio/phrase 全量入 git(26MB)
- sw/APP v1.0.5→v1.0.6

## v1.0.5（六类发音按定稿口径落数据字段 + 故事区块展开断言）
- data/words：3,878 条 synonyms/antonyms/similar 补 `audio:'audio/word/<id>.mp3'`（mp3 实测全在，零成本、数据驱动），chip 点击即播
- app.js playEntry：优先用 `x.audio` 字段→再按 id 推 path→再回落 TTS；仍同步栈起播
- gen_extra_audio.py 改口径：phrases/forms/compare 去重按字典序 → `audio/phrase/pNNNN.mp3` + `tools/extra-audio-map.json`（归一→文件名，可复现幂等）+ `--backfill` + 失败清单；冒烟通过，全量2208后台生成中
- build.py 彻底去掉「编辑距离」字样（全库现 0）；数据 2831 条 note 已是「只差N个字母/拼写有些像」
- 自检 §15 故事页五区块默认展开断言（含多行 accItem，现跑 无✓）
- audio/phrase 暂 gitignore，待全量批跑完+回填+纳入 index(5目录)/qc(5类)双向对账后一次性入库
## v1.0.4（真机音频结案后的体验七条·第二批）
- 故事页五个 accItem 区块默认展开（关键词/场景/年级/讲解/生词表）——此前漏传 defaultOpen 恒折叠=「生词表默认展开」实锤缺陷
- 六类+生词表发音入口：带 id 的直接播 audio/word/<id>.mp3（synonyms 991+antonyms 56+similar 2831+vocab 149 全部零成本可听），无 id 回落 TTS
- 「编辑距离」→业务话术：改 build.py:932 格式串 + tools/fix_similar_note.py 就地刷历史分片（2831 条：1→只差1个字母/2→差2个字母/≥3→拼写有些像，残留0）；02 记术语对照；重跑顺序.sh 加 3a 步
- 自检 §13(aria-pressed 选择器匹配)+§14(六类发音入口齐+去黑话)断言
- ② phrases/forms 新生成(约2118)与 ⑥⑦ 图片美化见下节（网络批/素材，进行中）
## v1.0.3（真机音频已响·结案后修交互七条中的①③④⑤）
- ① 词卡六区块默认展开（app.js accItem 由 i<4 改 true）
- ③ 词卡加 🔁跟读 / 🐢慢速(playbackRate0.7)，首次出声仍在点击同步栈
- ④ 修「跟读关不掉」：根因 index.html dock 按钮是 `.dock-btn`、CSS 只有 `.btn[aria-pressed]` 选不中→状态切了视觉不变；补 `.dock-btn[aria-pressed=true/false]` + 按钮文字态 🔁开/🔁
- ⑤ 通听全文停第一句：改全程同一个 HTMLAudio 元素顺序换 src（不再每句 new Audio/不在手势外新建），失败把 reason/error.code/readyState/networkState/currentTime 原样打在该句行；`.story-stage` sticky 置顶；prefers-reduced-motion 关动画
- 自检 §13 新增「aria-pressed 按钮 class 都有对应 CSS」断言（就是④那类坑）
- ② 建 tools/gen_extra_audio.py（六类去重生成、命名 audio/extra/<sha1[:12]>.mp3、断点续跑、复用已有词音频）+5 条冒烟通过；实测唯一需新生成 **2208**（非 831；其中 synonyms/antonyms/similar 需新=0，可复用 4253 处，forms 占 2097）——全量批待口径确认再跑

## jiale-v0.9.3（★ 真·根因修复：global.Audio 覆盖了原生构造器）
- **`js/audio.js` 末尾 `global.Audio = {play,stop,…}` 会覆盖浏览器原生 `window.Audio` 构造器**。此前 `play()` 里 `new Audio(path)` 实际 `new` 的是那个普通对象 → 严格模式 `TypeError: Audio is not a constructor` → 点了没声、按钮也不变。**这很可能才是 app 内一直不出声的真正原因**（直链、audio-test.html 不受影响故有声），单靠"去 await"没治到它。
- 修复：文件顶部（覆盖前）`var NativeAudio = global.Audio;` 抓住原生构造器并 `global.NativeAudio = NativeAudio` 暴露；`play()` 改 `new NativeAudio(path)`（js/audio.js:21/158/409）；`js/app.js` 快速试音同步改 `new NativeAudio(...)`（app.js:151）。
- 说明：这一版把之前误提交在别处的 `NativeAudio` 修复正式落到 HEAD，并 `sw.js`/`APP_VERSION` 升 v0.9.2→**v0.9.3** 让设备重拉。

## jiale-v0.9.2（音频诊断报告纠错 + 不支持时不渲染）
- `js/audio.js` 诊断 **s3.bytes 恒为 0 修复**：`decodeAudioData(ab,…)` 会 detach 传入的 ArrayBuffer，回调里再读 `ab.byteLength`=0；改为调用前 `var n = ab.byteLength;`、上报用 `n`。修复前实测 `bytes:0`，修复后=w0001 真实 **8,928**。
- `js/app.js`：**TTS 开关/文案仅在 `'speechSynthesis' in window` 为真时渲染**（进度页 + 首页）；本无 enumerateDevices 的浏览器不渲染输出设备下拉。

## jiale-v0.9.0 / v0.9.1（页脚版本水印）
- index.html 加 `#appver` 页脚、`js/app.js` `APP_VERSION` 常量并在 boot() 显示，便于确认真机命中哪一版。

## jiale-v0.8.0（音频主线终裁 · 纯预置 mp3）
- `js/audio.js::play()` 改最原始：首次出声路径只有 `new Audio(path)` → 同栈 `a.play()`，**删除** 播放路径上的 `await fetch→blob→createObjectURL`、`AudioContext`、`decodeAudioData`、`getVoices`、`speechSynthesis`；TTS 退到默认关的实验开关，mp3 失败默认可见报错。根因：真机直链 w0001.mp3 有声、app 内无声 → 判定为播放链 await 断手势链。

## jiale-v0.7.0（判定工具 + Pages 修复）
- 新增 `audio-test.html`（原生十几行、无依赖，同步 `new Audio().play()`、逐字显示 play() resolve/reject/onerror/oncanplay/onended + UA）——回归判定工具。
- 新增仓库根 `.nojekyll`：GitHub Pages 的 Jekyll 默认丢弃下划线开头文件（`_test.mp3` 曾 404）；此后 `_` 文件可上线。测试页改用 `w0001.mp3` 双保险。

## jiale-v0.6.0（**离线音频缓存策略**，非小修）
- `sw.js` 音频缓存改造：`audio/**` 走 **StaleWhileRevalidate + 正确处理 Range**（命中整包按需切 206、未命中分段透传并后台整包入缓存），`MEDIA_MAX=800` 上限裁剪；
- **预缓存高频 200 词 mp3**（清单由 `tools/gen_precache.py` 生成，实测 **1.79 MB**），activate 后台逐条预热、单条失败忽略——无网时核心词仍可出声；shell 预缓存加入 audio-test.html 等。**这是本次 sw 新增 ~200 行的主要内容。**

## jiale-v0.5.0（诊断面板防卡死）
- `js/audio.js` 诊断五项由串行链改为**并行 + 每项 `withTimeout`(Promise.race) + onStep 即时渲染**；`?diagtest=hangN` 强制挂起自证开关；`window.__JLE_DIAG__`。

## jiale-v0.4.x（引擎诊断早期尝试，后被 v0.8.0 终裁取代为主路径）
- v0.4.0 Web Audio 双引擎 + Analyser 峰值 + 五项 diagnose + 顶栏面板 + enumerateDevices/setSinkId；v0.4.1 TTS utterance 事件采集 + 导出 JSON；v0.4.2 面板 withTimeout/渐进。注：这些 Web Audio/TTS 能力自 v0.8.0 起**不再是播放主路径**，仅存于折叠的高级诊断面板。

## 更早
- v0.3.0 音频手势同步起播首版 + sw Range 修复；v0.2.0 品牌改名（brightstart→jiale）；图形主显翻转 emoji 优先（历史提交 `ae7fada`）。
