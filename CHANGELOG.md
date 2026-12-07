# CHANGELOG · 家乐英语启蒙 (Jiale English)

> sw.js 的 `VERSION` 每次发布必须取「严格递增且从未用过」的新值，否则平板命中旧缓存看不到改动。
> 下面记录每个版本号到底改了什么，避免"版本号跳得快却被当成小修"。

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
