# CHANGELOG · 家乐英语启蒙 (Jiale English)

> sw.js 的 `VERSION` 每次发布必须取「严格递增且从未用过」的新值，否则平板命中旧缓存看不到改动。
> 下面记录每个版本号到底改了什么，避免"版本号跳得快却被当成小修"。

## v1.1.17（滑动切条误触修复：上下滚动不再切上/下一个）
- **触发**：用户实测「触摸滑动会触发上一页/下一页，太灵敏了，上下滑动屏幕很容易触发」。
- **根因**：`bindNav` 的滑动切条只判横向位移（`|dx|>60` 即切），不看竖向分量——竖向长滑只要末端带 ≥60px 的横向漂移（滚动时极易出现）就误切。
- **修复（移动端手势判定通用做法，Android/iOS 同款思路）**：
  - **双轴记录＋早期锁向**：touchstart 记 (x0,y0,t0)；touchmove 位移超 12px 即按 `|dx| > 1.6×|dy|` 锁定 h/v，判为竖向立刻出局——竖滑收尾的横向漂移不再被误判；
  - **三重触发条件**（须同时满足）：横向主导 `|dx| ≥ 1.6×|dy|`、最小位移 `|dx| ≥ 60px`、手势时长 ≤ 800ms（快速轻扫才切，慢拖阅读不切）；
  - **多指取消**：touchend 时若仍有手指按着（多指手势）不判定。
  - 左滑=下一个、右滑=上一个的语义与取序源（当前渲染序）不变；首/尾不绕回不变。
- **验证**：桌面 chromium 合成 TouchEvent 五组对照——竖滑（dy=300/dx=30）不切、竖滑大横漂（dy=250/dx=100）不切、慢拖（1200ms）不切、快速左滑（dx=-120/dy=10/250ms）切下一个、快速右滑切上一个。
- 版本 v1.1.16→**v1.1.17**（versionCode 10117）。

## v1.1.16（= v1.1.15 全部内容，撤下收款码；v1.1.15 号作废）
- **版本说明**：v1.1.15 曾短暂占用 release 位，因「我的」页上架了微信收款码，按用户要求整体撤回删除、版本号作废跳过；本版内容与 v1.1.15 完全一致（仅无收款码，赞助/私人订制改为「私信获取」占位），versionCode 顺延 10116。
- **故事通听接线修复**：v1.1.14 里故事「通听全文」用独立 HTMLAudio（`app.js` `_storyEl`）没接换源链（真机 code=4 实证）→ 重写为逐句过 `AppAudio.srcCandidates`（随包本地→CDN→Pages），token 防旧源晚到事件误推进、单源 12 秒看门狗防挂死，报错附「已试源」与元素真实 readyState/net（修 ready=undefined 显示 bug）。
- **全部发音随包**：六类 mp3 11,454 件（含故事 6,219 件/95.4MB）全部打进 assets——APK 98MB→约 191MB，飞行模式全功能；`audio-bundled.json` 六类口径；换源链保留兜底。
- **应用内「立即更新」**：发现新版本→按钮变「立即更新」。壳内 `window.JialeUpd` 桥：原生下载（0.8s 节流进度：百分比/MB/速率）→流式 sha256 对照线上 version.json `apkSha256`→PackageInstaller 会话提交→动态广播接收器处理 PENDING_USER_ACTION 拉系统安装弹窗；升级安装保留学习记录（JS 提示勿卸载重装），manifest 加 REQUEST_INSTALL_PACKAGES。网页版=注销 SW+清 Cache Storage+带参刷新（不动 localStorage）。检查源壳内 Pages→CDN 双源。
- **字母笔顺纠错（用户真机逐条）**：根因=生成器 `quad()/line()` 拼接的多段弧每段带 `M`，浏览器虚线动画逐子路径重启相位→同一笔并行显形（BbCcDdefGghJjmnPpRrSsUu 半圆、kVvwYyz 斜笔、lt 勾勾全中）。`letter_strokes.py` 加 `merge_subpaths()` 生成前统一连成单 M 连续笔（不连续抛错），`pick_letter_words.py` 重出 letters.json（多 M 残留 0，笔画数口径不变）；小写 f 改标准上伸部（顶钩 y=18 起钩、长竖到基线，横杠在 x 高度）；大写 H 按用户口径改序「左竖→中横→右竖」；小写 h 左竖延长到上格顶。`字母笔顺核对表.md` 同批重出。
- **字母页省行**：上/下一个字母与「Bb」大字同一行（mkNavRow 加 noCount，去 7/26 计数）；「点看笔顺跟着写（长按按钮可暂停）」空闲提示不再显示；笔顺说明小字与笔顺图并排（右侧栏含逐笔状态）。
- **释义显示纠错**：ECDICT 释义含字面 `\n` 直接透传成乱码串（截图发现）→ `zhClean()` 统一洗成「；」（卡片/详情/中文行三处）。
- **验证**：桌面 chromium 壳内等价环境 19/19（源解析/随包故事真播/通听接线/笔顺串行/H-h-f 字形/无多M/收款位检查更新/四模块/探针 A/网页口径/无异常）；`python3 tools/qc.py` exit 0；versionCode=10116 实测复核（--replace-version）。

## v1.1.14（APK 无声根因修复：五类 mp3 随包 + 壳内源解析回退链）
- **触发**：用户平板跑 `audio-test.html` 探针（A–E 五路）回报：A/B `<audio>` 全 `code=4 MEDIA_ELEMENT_ERROR: Format error`；A–D 的 HEAD/fetch 全 `TypeError: Failed to fetch`；E `AppAudio.play()` 8 秒超时 `[r0 n2 t0 err- dNaN]`。网页版（Pages）一切正常。
- **根因（探针逐格解读，链路闭合）**：v1.1.12 起 APK 壳用虚拟源 `https://jiale.appassets.local`，`shouldInterceptRequest` 只拦 assets/www 里**存在**的文件，不存在则 `return null` 交回 WebView 默认处理 → WebView 真发网络请求到 `jiale.appassets.local`——这个域名**不存在** → fetch 全 `TypeError`（探针 A–D 的 HEAD）、`<audio>` 全 `code 4` / 永远 loading（探针 A/B/E）。而 assets/www 里**根本没有 audio/**（183MB 音频按 12-08 方案走「离线包下载」，但壳内不注册 SW，Cache Storage 装了也读不回来，下载器在壳内是无效动作）。v1.1.12 只修了数据加载，音频仍在走这条死路。
- **修复（双保险）**：
  - **随包音频**：构建期把 `audio/{word,example,sentence,phrase,letter}` 五类 mp3（5,234 件、约 39MB）+ `audio/test-tone.mp3` 打进 `assets/www/audio/`，并生成 `www/audio-bundled.json` 声明随包分类。这五类覆盖单词卡/例句/语句页/词组/字母全部高频播放场景，**无网直接出声**。
  - **源解析回退链**（`js/audio.js`）：壳内（`?apk=1` 或 `jiale.appassets.local`）按「随包分类→本地拦截直供，未随包（story）→CDN→Pages」生成候选源；`onerror`/`play()` 拒绝/8 秒看门狗任一触发即自动换下一源重试，全部用尽才报错，失败文案附「已试源：本地→CDN→Pages」。带 `audio-bundled.json` 声明，避免未随包分类白白等 8 秒本地超时。网页版候选源恒为单一路径，行为与 v1.1.13 完全一致。
- **连带修复**：
  - 「我的」页升级检查（v1.1.13 遗留缺陷）：壳内 `fetch('version.json')` 拿到的是随包副本，永远「已是最新」→ 改读线上 `https://zjxufu.github.io/jiale-english/version.json`，取不到如实报「无法检查更新（离线）」。
  - 进度页「下载离线音频」在壳内降级为说明文案（依赖 SW，壳内无效，不再显示按钮误导下载 47MB）。
  - `MainActivity` 无需改动：拦截器对 mp3 已按 `audio/mpeg` 供 MIME，随包文件自动生效。
- **体积与升级**：APK 39.76MB → **约 79MB**（+39MB 音频）；versionCode 10112→**10114**（v1.1.13 未出过包，跳过 10113）；签名复用同一 keystore，可覆盖安装。
- **待真机自证（本机无安卓设备）**：装 v1.1.14 后①飞行模式点单词/例句/语句/词组/字母🔊应出声；②开网进故事点🔊应出声（换源自动）；③`audio-test.html` 的 A/B 应显示 `HEAD → HTTP 200` 且 `currentTime` 推进；④「我的→检查更新」离线时应显示「无法检查更新」、联网时对比线上版本。
- 版本 v1.1.13→**v1.1.14**（`APP_VERSION` 与 `sw.js` 同步）。

## v1.1.13（新增「我的」页：版本检查 / 赞助与私人订制占位）
- **新页面**：顶栏新增「我的」tab（`index.html` + `js/app.js` `renderMine()` + `css/style.css` `.mine-card*`）。
- **版本检查**：按钮真发 `fetch('version.json')`，与 `APP_VERSION` 常量比较；取不到时如实显示「无法检查更新（离线）」，绝不显示「已是最新」糊弄；发现新版本给出 release 页链接。数据源 `version.json`（本轮新增入库，含 `version`/`apk`/`releasePage`/`notes`/`minAppVersion`）。
- **占位卡片**：付款赞助、私人订制两块只做占位并标注「待用户提供」（收款码/联系方式未录入前不放任何信息）。
- `sw.js` `VERSION` → `jiale-v1.1.13`；本版随 v1.1.12 的壳（虚拟 https 源）使用。
- 注：本版本代码完成于 12-10 晨、当时未提交；由 v1.1.14 会话补提交入库（内容原样，未改动）。

## v1.1.12（APK 壳改虚拟 https 源；数据加载失败不再谎报为「尚未生成」）
- **触发**：用户 06:46 平板实拍——页脚「构建 jiale-v1.1.0」、顶部 file:// 黄条、语句页整块「语句数据尚未生成」。判定用的是 APK 不是 Pages，所以当晚 v1.1.5–v1.1.11 七刀一条都不在手机上
- **先排除打包问题（实测，不猜）**：`unzip -l` 数旧包 `assets/www/data/**` 共 **33 个文件**，其中 `sentences/shard-001..010`、`words/…010`、`stories/…010` 各 10 个全在（sentences 每片 25–29KB）；包内 `data/index.json` 声明的 10 个 sentences 路径与 assets 实际路径逐一对得上，`counts.sentences=1000`。**不是漏打，也不是路径/大小写错**
- **file:// 真跑（playwright chromium 直接开 file://，两组对照）**：不开旗标→四模块 `words 0 / sentences 0 / stories 0 / letters 0`，控制台原文 `Access to fetch at 'file:///…/data/index.json' from origin 'null' has been blocked by CORS policy` + `net::ERR_FAILED`，字母页显示「字母数据未加载：Failed to fetch」；开 `--allow-file-access-from-files`（等价 `MainActivity` 那两个旗标）→ `words 1000 / sentences 1000 / stories 1000 / letters 26`，控制台零报错。⇒ 应用与数据都没问题，**成败全押在设备 WebView 是否认那两个旗标**；用户设备上明显没认（这两个 API 在新版 Android System WebView 已被弱化），所以《简报-安卓APK》第四节「file:// 两坑（已防）」的结论不成立
- **改法：去掉对旗标的依赖**。`MainActivity` 不再用 `file:///android_asset/www/index.html` 起页，改开虚拟同源 https：`https://jiale.appassets.local/index.html?apk=1`，由 `shouldInterceptRequest` 把该源请求映射到 `assets/www/<path>`（目录穿越防护、按扩展名给 MIME、`Cache-Control: no-cache`）。fetch 从此是普通同源请求，不需要任何旗标；旧两个旗标保留作兜底
- **web 侧配套**：boot 里按 `?apk=1` 跳过 SW 注册（自定义源＋请求拦截下 SW 缓存语义不可靠，宁可不吃缓存）；`js/data.js` 的 `fetchJson` 记录最近一次失败原因并导出 `getLastError()`；四类空态改用 `emptyDataState()`——**区分「加载失败」与「真没数据」**，失败时显示 ⚠️＋原因＋环境行，不再一律写「数据尚未生成」；进度页新增「数据自检 ▶ 跑一遍」，一键报出四模块条数与失败原因，用户截一张图就能定位；顺带修 `ensureIndex` 失败兜底里 `stories` 被置成对象导致自检报 `shards.map is not a function` 的次生误导
- **代价（如实）**：① 页面源由 `file://` 变 `https://jiale.appassets.local`，localStorage 按源隔离——**旧版 App 里的收藏/进度不会自动带过来**（一次性）；② 壳内不启用 SW，离线靠随包 assets 与「下载离线音频」；③ 包体积 28.5MB → **39.76MB**（`img/` 自 12-08 起从 36M 长到 47M，非本轮新增依赖）；④ `versionCode` 由 1 提到 **10112**，签名复用同一把钥匙（新旧包证书 SHA-256 均为 `bd3f98f146e5…bc3892`，实测一致）⇒ 可升级安装、不必卸载
- **实测**：模拟壳内运行（同源 http + `?apk=1`）页脚 `构建 jiale-v1.1.12`、file:// 黄条不出现、**SW 注册调用 0 次**、四模块 `1000/1000/1000/26`、控制台零报错；file:// 直开仍复现四模块全空并如实显示「⚠️语句加载失败（不是没有数据）原因：data/index.json：fetch 抛错 TypeError Failed to fetch」
- **构建方式**：不跑原 `build_apk.sh`（其内含对用户目录的递归删除）。改在工作区建 `apk-build-1210/` 副本、产物写新目录 `*-run`，`assets-run/www` 由当前 HEAD 组装（30 分片齐、包内 app.js/sw.js 均为 v1.1.12），keystore 以 600 权限复用、口令不进命令行/日志
- **待设备上验证（本机无安卓设备，如实说）**：`shouldInterceptRequest` 在桌面 chromium 上以等价语义验过，真实 Android System WebView 的拦截行为仍需平板确认；「数据自检」按钮已做进进度页，点一下截图即可判定
- 版本 v1.1.11→**v1.1.12**（`APP_VERSION` 与 `sw.js` 同步）；APK 下载入口两处（首页链接、进度页按钮）改指 `releases/tag/v1.1.12-apk`，文案 27MB→38MB

## v1.1.11（滚动口径改判：切模块 tab 由「全局归零」改为「分模块记忆位置」）
- **用户 12-10 改口径**：四个列表页（单词/语句/故事/字母）各自记住自己的滚动位置——点 tab 进某模块恢复到该模块上次离开时的位置，本次会话没进过（无记录）才回顶部；详情返回列表仍恢复；首页/收藏/进度这些非列表页不参与记忆，仍每次归顶。「归位」不再是全局动作，而是「没有记录才归位」——他当初要归位烦的就是停在别处的滚动位、看到半截内容，分模块记忆正好解决，不与旧诉求矛盾
- **实现**：`LIST_ROUTES` 拆成 `SCROLL_ROUTES`（只含四个列表路由，收藏页移出）；`bindNav` 的 tab 点击不再传 `{resetScroll:true}`；`go()` 里离开列表按路由名存 `$app.scrollTop`、进列表若有记录就恢复。`o.resetScroll` 作为显式归顶入口保留（现无调用方）
- **取序不受影响**：`captureListContext()` 按卡片自带 `data-s-kind` 归类，收藏页里的单词卡照样拿得到序，前后切换在收藏页里仍可用
- **坑①（恢复时机）**：真实滚动容器是 `main#app`，必须在内容 DOM 建完之后再设 `scrollTop`，写早了高度没长出来会被浏览器夹回 0。单词/语句是 rAF 分帧 append，`go()` 里那次落位会夹住，真正到位靠分帧建完的 `onDone` 回调再落一次（v1.1.8 已铺好这条钩子，本轮验证它确实必要）
- **坑②（不能只看数字）**：断言除 `scrollTop` 差值外，还比对「视口上沿第一张未完全滚出的卡」的 id＋文本＋像素偏移，防「数字对了但内容错位」。首轮工装锚点定义太窄（只认 top∈[-5,100]，整行跨在上沿时取空→假失败），改成 `bottom>8 && top<160` 后四模块锚点前后一致
- **pre-fix 真跑**（v1.1.10 旧规则，`verify-scrollmem.mjs` 四模块各测首次进入/切走切回/列表↔详情）：四模块全 FAIL，`tabDelta = -35484 / -27733 -25414 / -270`（位置整个丢掉），锚点一致 false
- **post-fix**：四模块全 PASS，`tabDelta=0`、`detailDelta=0`，锚点前后同一条（words `w0541` top=-150、sentences `s0501` top=10、stories `t0533` top=-133、letters `letter-a` top=26）；`firstVisitIsTop` 四模块均 true（无记录仍归顶）
- **字母模块说明**：平板视口 900×1300 下 26 张字母卡 maxScroll≈490 可测；工装内置「无可滚距离则换 390×740 手机视口重测，仍不可滚就如实记 NOT-TESTABLE」，本轮四模块都在平板视口测得
- **verify-nav.mjs 的 T4 判据同步改口径**：旧断言「切 tab 后 scrollTop=0」正是要废的规则，现改为「首次进入无记录模块仍归顶」，位置保持交给 verify-scrollmem.mjs
- 版本 v1.1.10→**v1.1.11**（按要求并入滚动/前后翻那轮，但 v1.1.8 那一轮已发布、v1.1.9/v1.1.10 也已发布，历史不可回并，故另起新号；`APP_VERSION` 与 `sw.js` 同步）


## v1.1.10（热修收口：语句详情页四个折叠区整块静默消失 + 异常不再被无声吞掉）
- **本刀含四件里的第 3、4 件**（第 1 件字母 `[object HTMLSpanElement]` 已在 v1.1.7、第 2 件 `accItem` 括号已在 v1.1.9 分别发布，历史已推远端不可回并，故分列）
- **③-a keywords 元素形状归一**：现网 `s.keywords` 是 `{word,id}` 对象，旧写法把对象直接当子节点塞 `UI.h` → `appendChild(对象)` 抛 TypeError ⇒ **897/1000 条语句详情页只渲染出 hero，关键词/场景/年级区整块消失**。现改为字符串直接用、对象取 `.word` 显示、有 `.id` 就接上 `chip-goto` 跳词（照故事生词表那套），空项 filter 掉。附带把发音入口从 `Audio.speakReport(对象)` 换成 `playEntry(kw)`——真机无英文 TTS，旧写法即使不抛错也念不出；对象带 id 时现在能走 `audio/word/<id>.mp3` 真出声
- **③-b `render()` 补 await**：旧写法 `case 'x': return renderX()` 把 promise 直接交出去，异步 reject 逃过本函数 try/catch ⇒ 页面只剩渲染到一半的残缺、连「😵 加载失败」都没有。现 12 个 case 全改 `return await renderX()`。**这条不是可选美化**：改前 24 条抽样 `pageerror=25` 且 `errorState=null`（无声）；改后 `pageerror=0`。中途我自己写错过一个括号（`.filter` 挂到了 `h('div')` 返回值上），正是这条 await 让页面显式吐出「😵加载失败：h(...).filter is not a function」而不是再次静默——反向证明了它的价值
- **④ 同类拼接全仓复扫结果**：`grep -rnE "\+ *(UI\.)?h\(" js/*.js` 命中 **0**（v1.1.7 已清）；`appendChild(` / `replaceWith(` 其余调用点传的都是元素工厂返回值（mkStep / renderAudioProbe / wordCard / sentCard / storyCard / mkNavRow / h(...)），无第二处；数据侧对 words·sentences·stories 三套被直接当子节点渲染的字段做类型普查，唯一对象型字段就是 `sentences.keywords`（1759 项 dict / 897 条命中，另 103 条空列表，**0 条是字符串**）
- **pre-fix 真跑（同口径 24 条抽样，跨 10 分片均匀取）**：`passCount=0 / failCount=24`，`accCount=0`（一个折叠区都没渲染出来）24/24 条，`pageerror=25`，`errorState=null`
- **post-fix**：`passCount=24/24`，`accCount=3`（关键词/场景/年级），关键词 `open=true / display=block / height=56 / chips≥1`，`pageerror=0`
- **判据按数据期望写，不为变绿放宽**：普查发现 `note` 字段 **1000 条全空** ⇒「讲解」区合法缺席，期望是 897 条三区 / 103 条两区；断言按 `expectedAcc = keyword ? 3 : 2` 计算，不是硬要四个
- **字符串型 keywords 分支**（现网 0 条数据可跑）：隔离副本注入后真跑——全字符串型 chips `['good','morning']` 无 ↗；对象+字符串混合型 chips `['cat↗','dog']`、`goto=1`；两条分支 `pageerror=0`。在役 `data/` 未动
- **故事生词表（第 2 件回归确认）**：`open=true / display=block / chips=2`
- **常驻断言新增 `verify-sentacc.mjs`**：抽样语句详情断言折叠区数量＝数据期望、各区 `open`＋computed `display==='block'`＋chip>0＋**整轮 pageerror 必须为 0**，并入每轮回归
- 版本 v1.1.9→**v1.1.10**（app.js 与 sw.js 同步；按要求本应「一个 commit 用 v1.1.6」，但 v1.1.6/7/8/9 已各自发布、历史不可回并，四件分列在 v1.1.7 / v1.1.9 / v1.1.10 三刀）

## v1.1.9（热修：故事「生词表」/语句「关键词」的默认展开从未生效——参数括号放错位置）
- **用户诉求**：12-08 就提过「故事生词表默认展开」，04:25 平板实拍仍是收起（箭头 ▾ 未翻转、词条不露），至今没真正生效
- **根因（不是 CSS、不是状态没写）**：`box.appendChild(accItem(…), true)` —— 按括号深度逐字符核过，`accItem(...)` 在深度回到 1 时已闭合，那个 `true` 落给了 DOM 的 `appendChild`（它忽略第二个参数），于是 `accItem(title, body, defaultOpen)` 收到的 `defaultOpen` 是 `undefined`，`.acc-item` 不带 `open` 类；线上 CSS 是 `.acc-body{display:none}` + `.acc-item.open .acc-body{display:block}`，必然收起。命中两处：故事「生词表」（app.js:912-917 跨行写法）、语句「关键词」（app.js:778）。其余四处（场景/年级/讲解/单词十维度）写法本来就对，未动
- **pre-fix 真跑复现**（`verify-accopen.mjs`，读 DOM 不读代码）：生词表 `openClass=false / .acc-body display:none / height=0`，而 **chip 已在 DOM 里（2 个）**——内容在、只是被藏；对照单词十个维度 `10/10 open、blockedBodies=0`（证明是这两处调用点的问题，不是 CSS）
- **post-fix**：生词表 `openClass=true / display=block / height=56 / chips=3`，箭头 computed transform `matrix(-1,0,0,-1,0,0)`（＝rotate(180°)，用户说的「箭头没翻转」同步好了）
- **语句「关键词」诚实标注，不报绿**：括号已修对，但现网 `keywords` 项是对象 `{word,id}`，`renderSentence` 在渲染折叠区**之前**就抛 `appendChild` TypeError（897/1000 条命中，另 103 条压根没 keywords，全库**没有一条**是全字符串），所以这条断言在现网观察不到。隔离副本（在制树拷贝 + 只打 `k.word || k` 一行）实测：关键词 `open=true / display=block / height=56 / chips=2`、`pageerrors=0` ⇒ 那一行是使本需求可见的充分条件。**未把它并入本次热修**（用户两次未拍板、且明确说别顺手重构这段拼装），工装 verdict 记 `BLOCKED-BY-KNOWN-DEFECT` 而非 PASS
- **顺带回答「配图卡片上下空白横条」**：不是数据缺字段。全库 1000 篇 6219 行，`en` 或 `zh` 为空的行 **0 条**；实拍那篇（The Bread Picnic）8 行每行 88px 且 en/zh 都有文本。真正看到的是 `.stage-caption`——高 16、底色 `rgba(255,255,255,.55)`、静止时无文本（通听全文时才放当前句），所以在图卡下沿呈一条白色空条；图卡上沿那条未复现出第二个独立空元素，舞台静止时 `.stage-art` 是 `display:none`（逐句插画随播放才出现），若实拍里确有第二条，请给故事 id 我再定位
- **常驻断言**：`verify-accopen.mjs` 并入每轮回归——断言 `.acc-item` 含 `open`、`.acc-body` computed `display==='block'`、chip 数 > 0（报实际数量），故事侧硬失败、语句侧区分 PASS / BLOCKED-BY-KNOWN-DEFECT / FAIL
- 版本 v1.1.8→**v1.1.9**（app.js 与 sw.js 同步；按要求本应与字母 P0 合成一个 commit 用 v1.1.6，但 v1.1.6 已被跟读那刀占用发布、v1.1.7 已被字母 P0 占用发布、v1.1.8 已被前后翻占用发布，历史已推远端不可复用，故另取新号）


## v1.1.8（详情页加「上一个 / 下一个」+ 返回列表恢复滚动位置）
- **用户诉求**：详情页只有左上角返回，没有前后切换；返回后列表又跳回最顶部，得重新翻找。以单词为例，句子/故事/字母同样办
- **pre-fix 真跑复现**（`verify-nav.mjs` 八项断言）：四类详情页 `[data-role=nav-prev/nav-next]` 全部不存在（prev/next=None）；单词列表滚到 `scrollTop=3200` 点进详情再点返回 → **回到 0**（差 -3200）；筛选剩 5 条时「下一条」无从谈起；切 tab 前=0 后=0（基线）
- **取序只认真实渲染序**：`captureListContext()` 在离开列表那一刻从 DOM 抓 `[data-s-id]`（v1.1.5 的 bindStateClass 已经给每张卡打了 `data-s-kind/data-s-id`），按 kind 分桶存 `listOrders`。**不退回 `Data` 全量序**——旧滑切就是拿 `Data.State.words.byId.values()` 全量序，筛选/搜索态下会前后跳错条目。拿不到序或当前条不在序里（例如从形近词 ↗ 跳进来）→ 按钮 `disabled` + `aria-disabled` + title 写明原因 + 行内可见提示，不静默瞎跳
- **前后切换与点卡片同一条路径**：按钮 onclick 就是 `go(ROUTE_OF_KIND[kind], {id})`，所以收藏/已学会态类、跟读停播闸、底色都自动跟着对（实测切条后 `isRepeat=false`、上一条播放余播 0、新条目 hero 无 `is-learned` 底色）
- **首/尾禁用不绕回**：`neighbour()` 越界返回 `{edge}` → 按钮禁用，title「已经是第一个/最后一个」，点击不动（实测首条点 prev 标题不变）
- **四类都接上**：单词/语句/故事新增 nav row；字母详情页原本就有 `← B / 3 / 26 / C →`（`letters.js:119-127`，取数据数组序），本轮**换成同一组件**（保留邻字母标签外观 `cls:'lt-nav'` + `labelOf`），取序源改为真实渲染序；字母 tile 与收藏页字母 tile 补 `data-s-kind/data-s-id`
- **滚动位置两条规则分开、不打架**：`go()` 里离开列表时按路由名存 `$app.scrollTop`；「返回列表」才恢复（`pendingScroll`），「切模块 tab」仍一律归位——`bindNav` 的 tab 点击显式传 `{resetScroll:true}`，没删 `scrollTop()` 本身。恢复落位时机：分帧列表（单词/语句）在 chunk 建完的 `onDone` 里落，同步列表（故事/字母）在 `go()` 里落，早落会被没长够的 `scrollHeight` 夹住
- **滑切保留并扩到四类**：`bindNav` 的 touchstart/touchend 改走同一个 `neighbour()`，`route.name` 支持 word/sentence/story/letter 四类，首尾不绕回
- **切条后再返回也恢复（实测，非只覆盖"直接返回"）**：列表滚到 3200 → 进详情 `day` → 连点两次「下一个」到 `afraid`、`do`（详情每次从顶部开始）→ 点「返回单词」→ `scrollTop` 仍是 3200。原因：`listScroll` 按列表路由名存，详情间互切不触碰它
- **post-fix 实测**：T1 进入前 3200 → 返回后 3200（差 0）；T2 按钮存在且计数「51 / 1000」；T3 搜索 'ous' 筛剩 5 条，「下一条」得到的是**筛选后可见序**的下一条（matchesFiltered=true）；T5 首条 prev 禁用/末条 next 禁用且不绕回；T6 语句/故事/字母都能前后切（字母 Aa→Bb）；T4 reload 复位筛选后 切tab前 2500（1000 卡/高 66802）→ 切tab后 0；T7 切条后 isRepeat=false 余播 0；T8 切条后底色即时回干净
- **工装踩坑记录（不算应用缺陷但值得留）**：T4 头三次读到「切tab前=0」是工装自己的问题——T3 遗留的搜索筛选让列表只剩 5 条根本滚不动，而 `fill('')` 在值本来为空时不触发 oninput，等于没清；改为 `page.reload()` 复位内存筛选态后才拿到真数。教训：断言失败先量现场（卡片数/scrollHeight/overflowY），别连着猜三轮
- 版本 v1.1.7→**v1.1.8**（app.js 与 sw.js 同步；v1.1.7 已被 P0 热修占用并发布，按「严格递增且从未用过」另取新值）

## v1.1.7（P0 热修：字母卡大小写标签整屏显示成 `[object HTMLSpanElement]`）
- **用户可见形态**（04:18 平板实拍）：字母页 26 张卡整屏是 `G[object ...` 这种巨型乱码，小写字母根本不显示、字压字把卡片撑爆；例词 gift/hat/ink 仍可见
- **根因**：`L.letter + UI.h('span', …)` —— 字符串加 DOM 元素触发强制转字符串，得到 `"G[object HTMLSpanElement]"`，那个小写 span 也永远进不了 DOM。两处同写法：`js/letters.js:97`（字母列表页）、`js/app.js:1130`（收藏页的字母宫格）。修法＝两个子节点分开传，不相加
- **归属（不甩错）**：`1c664da` 字母模块 v1.0.10 引入，`3c83614` A组UX v1.1.0 又复制了一份进 app.js；**与本轮 v1.1.5 底色、v1.1.6 跟读无关**，线上 v1.1.5/v1.1.6 均已带病发布（线上 grep 到该相加写法实证）
- **pre-fix 真跑复现**（常驻工装 `verify-object-concat.mjs`，遍历 12 个页面）：字母列表页 `document.body.innerText` 命中 26 处 `[object `、26 张 tile 的 `.lt-tile-letter` 文本全为 `A[object HTMLSpanElement]`；收藏页（预置 2 个收藏字母）命中 2 处。字母详情页 0 命中（`lt-hero-lower` 本就是分离子节点，写法正确）
- **post-fix**：12 页命中总数 0；26 张 tile 文本全部匹配 `/^([A-Z][a-z])$/`（`Aa`…`Zz`），收藏页 2 张同样干净；截图排版恢复正常（大写主字＋小写次字＋例词一行）
- **同类写法全仓扫过**：`grep -rnE "\b[A-Za-z_.]+ *\+ *(UI\.)?h\(" js/*.js` 仅这两处，无第三处
- **常驻断言**：`verify-object-concat.mjs` 从此每轮回归必跑——断言「渲染文本里不得出现 `[object `」＋「字母 tile 必须形如大小写两字符」，防同类拼接再上线
- 版本 `jiale-v1.1.6`→**v1.1.7**（app.js 与 sw.js 同步；原定热修用 v1.1.6，但 v1.1.6 已被跟读那刀占用并发布，按「版本号严格递增且从未用过」规矩另取新值，否则平板不弃缓存）

## v1.1.6（跟读按钮改真 toggle + 换内容即停，循环不再跨页存活）
- **根因（用户实测定位，本轮复核一致）**：`js/app.js` 单词/句子两处跟读 onclick 只有 `Audio.setRepeat(true)`——只有开没有关；全仓唯一关闭入口是播放坞 `#dock-repeat`，用户够不着。`js/audio.js` 的 `repeat` 是模块级全局且不随路由复位，切页/切下一个词后仍为 true → 上一条无限重播。字母 `js/letters.js:224` 走**同一条 AppAudio repeat 通道**（实测 `getCurrent().kind='letter-word'`），同病，不是"没事"。
- **pre-fix 真跑复现**（本机 chromium 141 可解码 mp3，w0001 dur=1.488s，循环次数=真实 `HTMLMediaElement.play` 调用计数，非合成事件）：
  - 单词：再点一次后 `isRepeat` 仍 true，其后 4.2s 窗口内**又播 2 次**；按钮 `aria-pressed` 恒为 `null`、文案恒「🔁 跟读」（无开关态）。滑动切到下一个词后 `isRepeat` 仍 true 且 `getCurrent().id` 还是**上一页的 w0001**，4.2s 内**又播 4 次**。
  - 句子：再点后仍 true（又播 1 次）；切下一条后**又播 3 次**，cur 仍是 s0301。
  - 字母：`aria-pressed` 恒 'false'（属性在但从不更新），再点后仍 true（又播 2 次）。
  - 故事：点「通听全文」后切到语句页，`_storyEl` 独立通道**继续逐句又播 2 句**（`render()` 从不叫 `stopStoryPlaylist()`，旧代码只在进故事页时调）。
- **改法**：① 新增共用工厂 `mkRepeatBtn()` + `paintRepBtn()/paintAllRepBtns()`，单一事实源 `Audio.isRepeat()`——再点即 `setRepeat(false)` + `Audio.stop()`（关闭不重新起播），开启才起播；文案「🔁 跟读 ↔ 🔁 跟读中（点一下停）」+ `aria-pressed` + `.is-repeat` 实心 `--brand`（不复用 `--accent`，避开与收藏态撞色的旧规矩）。② dock 的 `paintRepeat()` 与卡上按钮都挂到 `notify('repeat')` 上同步刷，不各画各的（实测卡上开→dock 显示「🔁开」，dock 关→卡上文案回落）。③ `render()` 复位钩子里加 `resetPlaybackForNewContent()`：`setRepeat(false)` + `stopStoryPlaylist()` + `Audio.stop()`，切模块/进出详情/切下一条/滑动切词/切集全覆盖。④ `audio.js` `onended` 守卫加严：`current !== info` 即静默 `pause()` 返回，不把上一条的循环带进新页。⑤ 字母接同一工厂（`canPlay` 保留"例词音频待生成"的可见提示，缺音频时不改 repeat 态）。
- **post-fix 同一脚本**：三入口再点后 `isRepeat=false`、`loopAfterOff=0`；滑动切词后 `plays` 增量为 0 且 `cur=null`；故事切集后 `storyPlaysAfterSwitch=0`；字母 `aria-pressed` true↔false 正常翻转。
- **没破坏的两条硬约束**（实测）：首次出声仍在点击同步栈（点「读音」同一 tick `play()` 由 0→1）；慢速仍生效（`playbackRate=0.7`）。v1.1.5 的三态底色与角标数值回归不变。
- **本轮实测发现两处旧缺陷，未修、待拍板**（都不在本次需求范围，归属旧提交）：
  1. `renderSentence` 把 `s.keywords` 的对象项（`{word,id}`）直接当 Node 塞给 `UI.h` → `appendChild` TypeError。**897/1000 条语句**命中（`git log -L` 归属 `eb17140`）；用户可见形态＝详情页只渲染出 hero，「关键词/场景/年级/讲解」四个折叠区**静默消失**（连报错面板都没有，容易被当成新改动搞坏）。一行可修：`h('button', {...}, k.word || k)` 并把 `speakReport(k.word)` 传对。
  2. `render()` 里 `case 'sentence': return renderX()` 缺 `await`，异步 reject 逃出它的 try/catch → 上面那条才没有走到「😵 加载失败」兜底。改 `return await` 即可让所有数据加载失败重新可见。
- sw/APP v1.1.5→**v1.1.6**；qc 见下条（本轮未动数据/音频，闸门不变）

## v1.1.5（卡片按「已学会 / 已收藏」持久态整块换底色，一眼可辨）
- **缺口**：此前只有按钮上色（`.btn-done[aria-pressed=true]` / `.btn-fav[aria-pressed=true]`），卡片容器没有任何学过/未学的底色区分；字母的 `.lt-tile.is-done` 只改 border-color。pre-fix 真跑复现：三模块「已学会+收藏 / 只收藏 / 没标」三张卡 `getComputedStyle().backgroundColor` 全为 `rgb(255,255,255)`，态间亮度对比 1.0（=无区分）
- **状态类**（`js/app.js`）：新增 `bindStateClass/syncStateClass/refreshStateClasses`，在卡片根元素挂 `is-learned` / `is-fav`，取值走 `Data.isDone` / `Data.isFav`（localStorage 持久化），**不是** playBtn 那一闪 1.2s 即摘的 `.is-done`；绑定表随 `render()` 重置防泄漏。接入 6 个点：`wordCard`/`sentCard`/新抽出的 `storyCard`（列表页）+ 单词/语句/故事三处 `.detail-hero`（详情页）。`mkDoneBtn`/`mkFavBtn` 点击后调 `refreshStateClasses()`，取消学会即时回退（实测 `is-learned is-fav`→`is-fav`→无态类，底色 绿→橙→白）
- **底色**（`css/style.css`）：`--tint-learned` / `--tint-fav` 只用既有变量派生（`color-mix(in srgb, var(--good) 20%, var(--panel))`，橙同理用 `--accent`），不新造色值；`@supports` 外先给 `rgba(--good/--accent, .22)` 兜底给不支持 color-mix 的旧内核。实测浅色：已学 `rgb(211,240,227)`｜只收藏 `rgb(255,233,216)`｜没标 `rgb(255,255,255)`；深色：`rgb(24,65,55)`｜`rgb(69,57,44)`｜`rgb(22,36,40)`
- **角标**：整块底色之外再加 `::after` 字面胶囊「✓ 已学会 / ✓ 已学会 ⭐ / ⭐ 收藏」，家长不用记「绿=学会」，辨色力弱也读得出；胶囊底 `--panel`＋字 `--ink`（浅深两套实测 14.89:1，比白字压 `--good` 的 2.65:1 好得多）。`.card`/`.detail-hero` 补 `position:relative`（否则 `::after` 挂到文档坐标，详情页角标曾跑到屏外——本轮实测踩到并修）；`.detail-hero .word` 让位 120px，37 字符最长句实测文字右缘距角标左缘余 39px 不压字
- **顺带纠一处旧缺陷**：`.card` 是 `<button>`，浏览器不继承 `color`，实测两套方案标题都是 `rgb(0,0,0)`——深色方案下黑压深底约 1.1:1 几乎不可读（改动前就存在，但会拖垮新底色可读性），补 `color: var(--ink)`；卡内 `.word` 于三态底 12.31/12.66/14.89，`.zh` 4.56/4.69/5.52（均过 AA）
- **字母**：`letters.js` 是独立组件（`.lt-tile`），本轮**只加 CSS 一条**（`.lt-tile.is-done` 补 `background-color: var(--tint-learned)`，原 border 保留），不动其 JS；实测已学 `rgb(211,240,227)` vs 未学 `rgb(255,255,255)`。收藏页里的字母宫格仍未带态类（旧行为，未扩范围）
- **回归**：切模块 `$app.scrollTop=0` 归位仍生效（实测切 tab 后 scrollTop 0）；单词全量 1000 卡不分页（`#word-list .card`=1000、无 pager 按钮、渲染 329–566ms）；`python3 tools/qc.py` exit 0 全闸门绿，`qc-report.json` 与改前逐字段 diff=0
- 版本 `jiale-v1.1.4`→**v1.1.5**（`js/app.js` APP_VERSION 与 `sw.js` VERSION 同步，强制手机弃旧 CSS 缓存）
- **待真机**：本机用 chromium 141 headless 取证（含深色方案、跨进程 localStorage 重现、无 color-mix 降级副本三轮）；OPPO 平板 HeyTapBrowser（Chrome 115 内核，支持 color-mix）真机目测仍待用户回话确认

## v1.1.3（离线下载器健壮化：jsDelivr 大文件会卡死 → 探测选源+超时+ETA）
- **纠 jsDelivr 前提**（主控 13:1x 实测）：jsDelivr 只在小请求省 RTT，大文件会 0 字节卡死（story-2.zip 26.6MB 在 fastly 45s 拿 0 字节，Pages 同窗口 0.13MB/s）→ 之前"快源优先"对整包批量拉是错的
- `js/offline.js` 重写：① 先 3 秒小 Range 探测选可用源，探测失败默认 Pages（不写死快源优先）；② 每源首字节/相邻块超时 6s + 整体超时，卡住即弃并**切另一源**；③ 进度显示 已下/总 MB、KB/s、**预计剩余 ETA**、换源原因（不空转、不静默）；④ 默认只下「常用」分类（word/example/sentence/phrase/letter≈47MB），story 两只包 66MB 单独按钮按需（故事占 65% 不强制）
- `refresh_index.py` 加 `storyVisualCount`（有图故事行数=32）/`sentenceVisualCount`（有图语句数=48）字段，**不并入 imgCount 口径**（imgCount 仍=img/word+img/sentence 真插画=790），让分镜插画在对外数字可见；定义写进脚本 docstring
- SHELL_ASSETS 加 `js/offline.js`；自检 §29 断言健壮化标记 + storyVisualCount==实际；qc exit 0；sw/APP v1.1.2→v1.1.3
- **待真机**：探测/超时/解压/Cache 写入浏览器执行本机无浏览器不可测（失败路径已可见）

## v1.1.2（离线提速：jsDelivr 快源 + 离线音频下载器 + APK 下载入口）
- **sw.js handleMedia 改「jsDelivr 优先、Pages 兜底」**：媒体未缓存时先取 `fastly.jsdelivr.net/gh/zjxufu/jiale-english@main/<path>`（实测 0.667s vs Pages 3.66s），成功用同源 Response 入缓存，失败静默回落 Pages——直接治「打开慢」（逐请求付费）
- **js/offline.js 离线音频下载器**：进度页「下载离线音频」按钮顺序拉 `offline-audio/manifest.json` 的 7 个 zip（jsDelivr 优先/Pages 兜底）→ 每包 `crypto.subtle` sha256 校验 → 原生 `DecompressionStream('deflate-raw')` 解 deflate 条目 → 逐 mp3 `cache.put` 进 SW 媒体缓存（同源键）→ 之后离线可播；进度条 + 任一步失败几秒内可读（不静默）
- **APK 分发入口**：进度页加「📱 下载安卓 App（约 27MB）」指向 GitHub Release `v1.1.0-apk`（主控代发，直链实测 200/206 可下）；README/简报补安装步骤（允许未知来源）
- **离线包入仓**：`offline-audio/` 7 个 zip（合计 102MB，单包 ≤40MB<100MB 线）+ manifest.json 提交进仓供 jsDelivr/Pages 拉取（代价：公开仓 +102MB git 历史，已透明标注）
- 自检新增 §28 离线接线断言；qc exit 0；sw/APP v1.1.1→v1.1.2
- **待真机**：DecompressionStream 解压 + Cache Storage 写入 + jsDelivr CORS 读取均本机无浏览器不可测，须平板验证（失败路径已可见）

## v1.1.1（出图工单首批：storyline batch0 chunk1 九宫格 9 张故事分行插画）
- 生图服务恢复后跑通端到端闭环：open-image-2 生成 3×3 网格（1024²）→ `tools/grid_slice.py` 按实际像素切 9 格（341²，empty/seam 判据 0）→ 逐格读 contact 核对内容与顺序（全对、儿童适宜）→ `tools/backfill_batch_images.py` 回填 t0003-01..07 + t0004-01..02 到 `img/story/*.jpg` + story.lines[].image
- 采用 3×3 分片（非 4×4）：实测 4×4 大请求易触发后端 fetch failed，3×3 序全对更稳（batch0 剩 7 行 + 后续批次按此推进）
- 修 `backfill_batch_images.py`：只重写「真正改到」的分片并保留其原分隔符/换行——此前 flush 把没动分片整体重排（紧凑→带空格）造成 17 文件伪 diff，已 revert 并修好（重跑 touched 0）
- 已知小瑕疵：cell_08 右下角带模型「AI生成」合规水印（仅 1 格，接受不重出）；put() 比较 dest-JPEG vs cell-PNG sha 故每次重编码（确定性字节、git 无变化，待优化为 dest 存在即跳）
- 口径：story 图不入 imgCount（现口径 img/word+img/sentence），qc 全绿 exit 0；story 有图行数 14→23
- sw/APP v1.1.0→v1.1.1

## v1.0.10（新增「字母」模块：认字母 + 笔顺动态图 + 大小写对照 + 例词图 + 发音）
- **数据层** `data/letters.json`（26 条）：letter/lower/nameText/nameAudio/word/wordId/wordAudio/wordImage/zh/pendingImage/strokes{upper,lower}/strokeOrderNote；例词优先复用已有真图+音频（`tools/pick_letter_words.py` 按首字母匹配，命中率 25/26=96.2%，仅 X 无首字母插画→box 标 pendingImage 诚实待补，**不拿别的字母词凑数**）；双跑 payload sha 一致（幂等）。
- **书写动态图**：`tools/letter_strokes.py` 逐字母定义大写+小写 SVG path（印刷手写体，一笔一条，数组序=笔顺）；前端 stroke-dasharray/dashoffset 逐笔动画，「▶ 看笔顺/⏸ 暂停/↺ 重来」，无网络无第三方库；`prefers-reduced-motion` 降级为静态字形；笔顺重点字母（B3/D2/K3/M4/N3/W4/Z3）逐笔校验。`tools/glyph_ascii.py` 纯 python 点阵渲染逐字核对形状可读（本机无浏览器替代自证）。核对表 `tools/字母笔顺核对表.md` 与 letters.json 同批生成、笔画数不漂移。
- **发音**：例词直接复用 `audio/word/<id>.mp3`（零成本）；26 条字母名音频 `audio/letter/<x>.mp3`（edge-tts，服务已恢复全部生成成功）；缺音频/缺图前端均有可见提示分支（「字母名音频待生成」「这张图还在路上」），绝不静默。
- **UI/导航**：首页模块在「分级故事」后插入 letters（🅰️ 看笔顺·听发音·认字母），顶部新增「字母」tab；字母页含 26 宫格总览 + 单字母详情（大小写对照/笔顺动画/例词图/发音组/跟读/收藏/学会，复用 Data.markSeen/markDone/isFav 与 AppAudio）。
- **口径接入**：refresh_index AUDIO_DIRS 扩到 6 目录（含 letter）→ audioCount 11427→**11453**；新增 `letterCount=26`；reconcile_audio 加 letter 第六类（disk26/refs26/orphan0/missing0，数据源=data/letters.json nameAudio）；qc 新增字母模块对账闸门 + imgCount 口径修正 742→**790**（48 条语句插画早入库但 index 之前未刷，现补正，note 同步）。
- **环境纠账**：交接说「生图/TTS 服务故障」，实测 edge-tts 此刻可用（已据此生成字母音频）；自检 §11 旧口径(4 目录 9219)与 refresh(5/6 目录)不符长期红，已修 §11 为六目录口径。
- 自检新增 §18 字母数据完整 / §19 aria-pressed 按钮 class↔CSS / §20 缺图缺音可见降级分支 / §21 字母进导航，全 ✓。
- sw/APP v1.0.9→**v1.0.10**；SHELL_ASSETS 加 js/letters.js+data/letters.json，26 条字母音频走非阻塞 precache。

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

> AI生成