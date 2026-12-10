# 家乐英语启蒙 · Jiale English

> 本项目 2026-12-07 由旧品牌「启明英语 · BrightStart English」更名而来；GitHub 仓库由 `brightstart-english` 更名为 `jiale-english`，旧 Pages 地址 `https://<login>.github.io/brightstart-english/` 随之失效，统一使用新地址。

面向 6–12 岁儿童的英语启蒙应用，覆盖 **小学 1000 词 / 1000 句 / 1000 故事 / 26 字母** 四个模块。
网页版纯静态、无后端、可 PWA 离线；另有安卓 APK（WebView 外壳，v1.1.15 起全部发音随包内置，无网可播）。

![单词页截图](img/screenshot-words.png)

> 单词页实机截图（900×1300 平板视口，1350×1950 实际像素）：顶栏 tab 单词/语句/故事/字母/收藏/进度/我的；卡片含词/音标/中文释义/年级主题标签/主题插画。

> **环境路径占位**：文中 `GITBIN`＝本机 git 2.x 可执行文件、`GITEXEC`＝其 `GIT_EXEC_PATH`、`JLE_TMP`/`$JLE_TMP`＝本地临时盘（TMPDIR）。系统无自带 git/gh/node，具体路径由值守环境 `export JLE_GIT / JLE_GIT_EXEC / JLE_TMP` 提供，仓库不写死某台机器的绝对路径。

## 版本与改动

各次发布（尤其 `sw.js` `VERSION` 每次严格递增）到底改了什么，见根目录 **`CHANGELOG.md`**；音频主线终裁＝纯预置 mp3。

## 在线访问

**https://zjxufu.github.io/jiale-english/** （GitHub Pages，main 分支根目录；发布后回读线上 sw/版本清单为准）

## 安卓安装包（APK）

除网页版外，提供打包好的安卓 App（WebView 外壳 + 随包本地资源）。**v1.1.16 起全部发音随包内置（含故事 6,219 件），无网也能全功能使用**（v1.1.15 号作废撤回，未采用）：

- **下载（当前 v1.1.17）**：https://github.com/zjxufu/jiale-english/releases/tag/v1.1.17-apk （资产 `jiale-v1.1.17.apk`，sha256 见 release 说明，versionCode 10117）
  直链：https://github.com/zjxufu/jiale-english/releases/download/v1.1.17-apk/jiale-v1.1.17.apk
- **应用内更新**：「我的 → 检查更新」发现新版本后按钮变「立即更新」——APK 内原生下载（进度条+sha256 校验）→ 系统安装弹窗，**学习记录/收藏/进度保留**（升级安装，不要卸载重装）；网页版「立即更新」= 清缓存刷新（不动 localStorage），专治旧版本缓存。
- **音频策略（v1.1.16 起）**：六类 mp3 共 11,454 件全部随包，飞行模式全功能；音频源解析带 本地→CDN→Pages 回退链作兜底，播放失败自动换源并在报错里显示已试源。
- **安装步骤**：① 平板「设置 → 安全/隐私 → 允许未知来源安装」（HeyTap/ColorOS 一般在安装时弹窗允许）；② 打开 apk 安装（与旧版同签名证书，直接覆盖安装）；③ 首次打开即进首页。
- **装后自证**：飞行模式点单词/例句/语句/词组/字母 🔊 应出声；故事页「▶ 通听全文（动画）」逐句出声、动画不并行；字母页笔顺逐笔串行、小写 f 顶钩长竖、大写 H 第二笔横；「我的→检查更新→立即更新」全流程；详情页**上下滚动不切上/下一个**，快速左右轻扫才切。
- **赞助/私人订制**：「我的」页仅作占位，收款方式/联系方式不上架（需私信获取）。
- **版本纪律**：`sw.js`/`APP_VERSION` bump 后须重传对应 release 资产；`version.json`（含 apk/apkSha256/releasePage）是「我的→检查更新」的线上数据源，必须与最新 release 同步。

## 本地打开

方式一（推荐）：本地起一个 HTTP 服务
```bash
cd jiale-english
python3 -m http.server 8080
# 浏览器打开 http://127.0.0.1:8080/index.html
```

方式二：双击 `index.html` 直接以 file:// 打开——顶部会显示提示横幅，站点仍能渲染交互，但分片 JSON 因浏览器安全策略无法加载，需要走方式一或 Pages。

## 三大部分与实际完成量

四个模块（单词/语句/故事/字母），数字以实测为准（根目录 `qc-report.json`）：
- 单词/语句/故事：`python3 -c "import json;print(json.load(open('data/index.json'))['counts'])"`
- 音频：`ls audio/word/*.mp3 | wc -l` 等
- 图片：`ls img/letter/*.svg | wc -l`（首字兜底色块；真图 `realImageUrl` 目前全空）

## 目录结构

```
jiale-english/
├── index.html          # 应用外壳（顶栏 tabs：单词/语句/故事/字母/收藏/进度/我的）
├── manifest.webmanifest # PWA manifest
├── sw.js               # Service Worker，负责离线（网页版；APK 壳内不注册）
├── version.json        # 「我的→检查更新」线上数据源（version/apk/releasePage/notes）
├── audio-test.html     # 音频四路探针页（真机排障用；APK 随包）
├── CHANGELOG.md        # 每版改了什么（版本号严格递增）
├── css/style.css       # 平板优先样式
├── js/
│   ├── app.js          # 主逻辑：路由/渲染/交互/「我的」页
│   ├── data.js         # 分片懒加载 + file:// 兜底 + 收藏/进度持久化
│   ├── audio.js        # 播放器：预置 mp3 直连 + 壳内多源回退链 + 声音诊断五项
│   ├── letters.js      # 字母模块（认字母/笔顺/大小写/例词）
│   ├── offline.js      # 离线音频下载器（网页版；APK 壳内降级为说明）
│   └── ui.js           # 通用小工具
├── data/
│   ├── index.json      # 分片清单 + 计数
│   ├── words/ sentences/ stories/   # 各 10 片，每片 100 条
│   └── letters.json    # 字母模块数据（26 字母）
├── audio/
│   ├── word/ example/ sentence/ phrase/ letter/   # 共 5,234 件（APK v1.1.14 全部随包）
│   ├── story/          # 逐句 mp3（约 66MB，APK 不随包，联网 CDN→Pages）
│   └── test-tone.mp3   # 诊断试音
├── offline-audio/      # 7 个分类 zip + sha manifest（网页版离线下载器数据源）
├── img/
│   ├── icon-192.svg / icon-512.svg
│   ├── letter/         # 首字主题色块 SVG 兜底
│   └── topic/          # 47 张自绘主题插画
└── tools/              # 数据/音频构建与质检脚本（Python 3；重跑一律走 重跑顺序.sh）
```

## 数据 Schema

### 单词（`data/words/shard-XXX.json` 每项）
| 字段 | 说明 |
| --- | --- |
| `id` | 全局唯一，形如 `w0001` |
| `word` | 小写原形 |
| `phonetic` | 音标，`/.../` 包裹 |
| `translation` | 中文释义（源自 ECDICT `translation` 字段） |
| `definition` | 英文释义（源自 ECDICT `definition`） |
| `topicCode` / `topicLabel` | 主题分类（动物/食物/家庭…） |
| **`emoji`** | **主显视觉**——Unicode emoji，安卓真机走 Noto Color Emoji 出彩色图形；`js/app.js` 卡片/详情页/维度② 都优先渲染这个字段 |
| **`fallbackImageUrl`** | **兜底视觉**——仅当 `emoji` 空时前端才加载的首字主题色块 SVG（`img/letter/wNNNN.svg`）；不再是主显 |
| **`realImageUrl`** | **真插画槽位**——本轮全部 `null`；上真图后填这里，前端 `imageBlock(w)` 优先渲染它，emoji 降到兜底。清单见根目录 `需要插画清单.md` |
| **`topicIllustration`** | **主题插画**——自绘场景矢量图 `img/topic/<scene>.svg`（47 张，离线零依赖，1000/1000 覆盖）。词详情维度②在 emoji 之下追加此图，让抽象词也有一张表意图形而非首字母。由 `tools/apply_visuals.py` + `tools/topic_map.json` 写入 |
| `imgLicense` / `imgSource` | 真插画的许可与来源 URL（接图时填） |
| `exampleSentence` | `{en, zh, src}`；`src ∈ {dict, authored}` 表明来源 |
| `phrases` | 常见词组短语 |
| `forms` | 词形变化：过去式/过去分词/现在分词/第三人称单数/复数/比较级/最高级 |
| `synonyms` | 同义词（WordSet 派生，未派生则为空数组，前端显示"暂无"） |
| `antonyms` | 反义词（严格白名单，宁缺勿假） |
| `similar` | 形近词（本表内 Levenshtein ≤2 且首字母相同） |
| `compare` | 对比辨析（人写，仅易混词覆盖，其余 `null` → 前端"暂无"） |
| `grade` | 年级（1/3/5 粗分层） |
| `audioWord` / `audioExample` | 音频相对路径 |

**渲染优先级**（`js/app.js` 的 `wordCard()` 与 `imageBlock()` 两处一致）：
1. `realImageUrl` 有值 → 渲染真插画；
2. 否则 `emoji` 有值 → 渲染 emoji（**当前全 1000 走这条**）；
3. 否则 `fallbackImageUrl` 有值 → 渲染首字 SVG 色块（**当前所有词 emoji 都有，SVG 只是保险**）；
4. 全空 → 📘 兜底。

### 语句（`data/sentences/shard-XXX.json` 每项）
| 字段 | 说明 |
| --- | --- |
| `id` | `s0001` |
| `en` / `zh` | 英文句子 + 中文翻译 |
| `scene` / `sceneCode` / `sceneEmoji` | 场景标签（问候/课堂/家庭/饮食…） |
| `grade` | 年级 1/2/3 |
| `keywords` | 关联到 `data/words` 中的关键词 |
| `audio` | 音频相对路径 |

### 故事（`data/stories/shard-XXX.json` 每项）
| 字段 | 说明 |
| --- | --- |
| `id` | `t0001` |
| `title` / `titleZh` | 中英标题 |
| `level` | 1-3 分级 |
| `topicCode` | 主题 |
| `emoji` | 首图 |
| `lines` | 逐句 `{en, zh, audio}` |
| `vocab` | 生词表（回链到 words 分片） |
| `quiz` | 理解小测（每题 `q + options + answer + explain`） |
| `src` | 内容来源标记 |

## 数据来源与许可

- **ECDICT**（MIT License）—— <https://github.com/skywind3000/ECDICT> ；用于单词表、音标、中英释义、词形变化。
- **WordSet Dictionary**（数据仓库声明"Other"许可，实际按 CC-BY 使用；本项目仅提取同义词列表）—— <https://github.com/wordset/wordset-dictionary> 。
- **Wikimedia Commons**（每图各自 CC BY / CC BY-SA / Public Domain）—— 若启用真图，`imgLicense` / `imgSource` 记录每条来源。
- **Emoji**：Unicode 通用字符集，本机/系统字体渲染，无版权捆绑。
- **音频**：Microsoft Edge TTS 生成，按微软服务条款用于个人/教学；如需商用请自评估。
- **语句 / 故事 / 例句 / 对比辨析**：本项目撰写，无外部依赖。

## 平板与触摸适配

- **断点**：`≥1024px` 横屏平板（三栏 / 宽版式）、`700–1023px` 竖屏平板/横屏手机、`<700px` 手机；均在 `css/style.css` 底部有 `@media` 明确定义。
- **最小触摸目标**：`--touch: 48px`，所有按钮、tabs、卡片、迷你播放键、chip 单词，均满足 `min-width/min-height ≥ 48px`。
- **不依赖 hover**：所有可点元素使用 `:active { transform: scale(.96~.97) }` 反馈，鼠标悬停不承载关键信息。
- **字号**：正文 18px，卡片单词 22px，详情页单词大字 56px（横屏平板），符合儿童阅读。
- **滑动手势**：单词详情页左右滑动切换上/下一个词（阈值 60px）。
- **安全区**：顶部 `env(safe-area-inset-top)`、底部 `env(safe-area-inset-bottom)` 适配刘海/圆角屏。
- **深色模式**：`prefers-color-scheme: dark` 自动切色板。

## 离线说明

- **网页版**（PWA，`sw.js` 缓存三类）：
  - **Shell**（HTML/CSS/JS/manifest）—— cache-first
  - **JSON 分片** —— network-first + 断网读缓存
  - **音频/图片** —— stale-while-revalidate
  - 首次联网加载某分片/音频后即可离线使用；「添加到主屏幕」后按独立 App 打开。
- **APK 版**：壳为虚拟同源 `https://jiale.appassets.local` + `shouldInterceptRequest` 直供 assets（不注册 SW）；v1.1.15 起全部发音随包内置（含故事），无网全功能；音频源解析带 本地→CDN→Pages 回退链兜底。
- 收藏与进度存 `localStorage`，卸载浏览器/App 会清空。

## 数据/音频重建

```bash
# ⚠️ 禁止裸跑 tools/build.py：会把例句重置回通用模板、冲掉返工与音频。
# 一律走固化排雷链：bash tools/重跑顺序.sh（DRY_RUN=1 可预演）
python3 tools/qc.py                 # 质检（含 qc_audio strict 闸）
```

## 已知限制与后续批次（2026-12-10 v1.1.16 后刷新）

- **APK（v1.1.16 已修/新增，待真机自证）**：故事通听接线修复＋全部发音随包＋应用内「立即更新」＋字母笔顺纠错，桌面 chromium 壳内等价环境实测 19/19（源解析/随包故事真播/通听首句起播无失败/笔顺逐笔串行/H-h-f 字形/检查更新接线/四模块/探针 A/网页口径）。**真机（安卓平板）逐条自证仍待用户完成**（清单见上方「装后自证」）。
- **v1.1.12 versionCode 纠账**：其实物 manifest 实为 versionCode=1（`aapt2 link` 无 `--replace-version` 不覆盖 manifest 已写死的 1），与 CHANGELOG 当时声称的 10112 不符；v1.1.14 起已修（10114/10115 实测复核）。
- **网页版**：Pages 每请求延迟明显（主控实测 `/` 3.66s）；音频全部随包后网页版仍走 Pages/CDN，jsDelivr fastly 对大文件曾实测 0 字节卡死（小 mp3 正常）。
- **图片**：emoji 主显 1000/1000（返工 506）+ 自绘 47 张主题插画；`realImageUrl` 仍全空（0 真图），需外网素材见 `需要插画清单.md`。
- **语句遗留**：保留段 4 组重复句、72 条 xxx2 历史伪码待归并（JLE-009）；keywords 缺失 103/1000（JLE-014）；story 孤儿 mp3 清理（JLE-015）；短语 phrases 104/1000（JLE-007）。
- **重建纪律**：禁止裸跑 `tools/build.py`，一律走 `tools/重跑顺序.sh`（已含 `apply_visuals.py`、`gen_story_anim.py` 等步骤，防返工被冲掉）。

> AI生成