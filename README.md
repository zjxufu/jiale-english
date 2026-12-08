# 家乐英语启蒙 · Jiale English

> 本项目 2026-12-07 由旧品牌「启明英语 · BrightStart English」更名而来；GitHub 仓库由 `brightstart-english` 更名为 `jiale-english`，旧 Pages 地址 `https://<login>.github.io/brightstart-english/` 随之失效，统一使用新地址。

面向 6–12 岁儿童的英语启蒙 Web App，覆盖 **小学 1000 词 / 1000 句 / 1000 故事** 三大部分。
纯静态站点、无后端、可 PWA 离线，安卓平板 Chrome 打开即用。

> **环境路径占位**：文中 `GITBIN`＝本机 git 2.x 可执行文件、`GITEXEC`＝其 `GIT_EXEC_PATH`、`JLE_TMP`/`$JLE_TMP`＝本地临时盘（TMPDIR）。系统无自带 git/gh/node，具体路径由值守环境 `export JLE_GIT / JLE_GIT_EXEC / JLE_TMP` 提供，仓库不写死某台机器的绝对路径。

## 版本与改动

各次发布（尤其 `sw.js` `VERSION` 每次严格递增）到底改了什么，见根目录 **`CHANGELOG.md`**；音频主线终裁＝纯预置 mp3。

## 在线访问

**https://zjxufu.github.io/jiale-english/** （GitHub Pages，main 分支根目录，2026-12-07 已验证可用）

## 安卓安装包（APK）

除网页版外，提供打包好的安卓 App（WebView 外壳 + 随包本地资源，无网也能看词/句/故事/字母文本与图）：

- **下载**：https://github.com/zjxufu/jiale-english/releases/tag/v1.1.0-apk （资产 `jiale-v1.1.0.apk`，约 27MB，sha256 `a486c2254b12c625…`）
- **安装步骤**：① 平板「设置 → 安全/隐私 → 允许未知来源安装」（HeyTap/ColorOS 一般在安装时弹窗允许）；② 打开 apk 安装；③ 首次打开即进首页。
- **离线音频**：App 内「我的/进度」页点「⬇ 下载离线音频」，顺序拉 `offline-audio/` 的 7 个分类 zip（fastly jsDelivr 优先、Pages 兜底，逐包 sha256 校验、解压入本地缓存），完成后全部发音离线可播；进度与失败在页面可见。
- **版本纪律**：每次 `sw.js`/`APP_VERSION` bump 后须重传对应 release 资产，避免线上包落后于 Pages。

## 本地打开

方式一（推荐）：本地起一个 HTTP 服务
```bash
cd jiale-english
python3 -m http.server 8080
# 浏览器打开 http://127.0.0.1:8080/index.html
```

方式二：双击 `index.html` 直接以 file:// 打开——顶部会显示提示横幅，站点仍能渲染交互，但分片 JSON 因浏览器安全策略无法加载，需要走方式一或 Pages。

## 三大部分与实际完成量

见根目录 `qc-report.json` 或 `简报.md`。**数字以实测为准**：
- 单词：JSON 分片条数 `jq '[.[] | .] | length' data/words/shard-*.json`
- 音频：`ls audio/word/*.mp3 | wc -l` 等
- 图片：`ls img/letter/*.svg | wc -l`（首字兜底色块；真图 `realImageUrl` 目前全空）

## 目录结构

```
jiale-english/
├── index.html          # 应用外壳
├── manifest.webmanifest # PWA manifest
├── sw.js               # Service Worker，负责离线
├── css/style.css       # 平板优先样式
├── js/
│   ├── app.js          # 主逻辑：路由/渲染/交互
│   ├── data.js         # 分片懒加载 + 收藏/进度持久化
│   ├── audio.js        # mp3 优先，缺 mp3 降级浏览器 speechSynthesis
│   └── ui.js           # 通用小工具
├── data/
│   ├── index.json      # 分片清单 + 计数
│   ├── words/          # 单词分片，每片 100 条
│   ├── sentences/      # 语句分片
│   └── stories/        # 故事分片
├── audio/
│   ├── word/           # 单词朗读 mp3
│   ├── example/        # 例句朗读 mp3
│   ├── sentence/       # 语句朗读 mp3
│   └── story/          # 故事逐句 mp3
├── img/
│   ├── icon-192.svg    # PWA 图标
│   ├── icon-512.svg
│   └── letter/         # 首字主题色块 SVG 兜底（wNNNN.svg）
└── tools/              # 数据/音频构建脚本（Python 3）
    ├── build.py
    ├── build_sentences.py
    ├── build_stories.py
    ├── gen_audio.py
    ├── gen_icons.py
    ├── qc.py
    └── audio-manifest.json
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

- `sw.js` 缓存三类：
  - **Shell**（HTML/CSS/JS/manifest）—— cache-first
  - **JSON 分片** —— network-first + 断网读缓存
  - **音频/图片** —— stale-while-revalidate
- 首次联网加载某分片/音频后，即可完全离线使用；「添加到主屏幕」后按独立 App 打开。
- 收藏与进度存 `localStorage`，卸载浏览器/App 会清空。

## 数据/音频重建

```bash
# 数据源在 JLETMP/sources/
python3 tools/build.py            # 生成 1000 词分片
python3 tools/build_sentences.py  # 生成语句分片
python3 tools/build_stories.py    # 生成故事分片
python3 tools/build.py            # 再跑一次以刷新 index.json
python3 tools/gen_audio.py --concurrency 6 --chunk 20  # 断点续跑
python3 tools/qc.py                # 质检
```

## 已知限制与后续批次（2026-12-07 22:2x 三缺陷修复后刷新）

- **音频可播性（缺陷一）**：`js/audio.js` 已重写为「点击同步起播 + 失败可见 + blob 预取 + 试音自检」，`js/sw.js` 修 Range 并升版 `jiale-v0.3.0`；Pages mp3 实测 200/正确字节。真机是否出声请按根目录 `真机音频验证清单.md` 逐条自证。
- **图片（缺陷二）**：emoji 返工 506 条（精确 758、🔤 抽象 228、📘 兜底 0）+ 自绘 47 张主题插画（`img/topic/`，1000/1000）。`realImageUrl` 仍全空（0 真图）——本机访问不到外网素材站，未硬撞；需真图见 `需要插画清单.md` 外网下载回填。诊断见 `图片诊断.md`。
- **故事动画（缺陷三）**：1000/1000 篇加 `scene`+逐句 `fx`（平均 2.45 标记/句，共 15,215；`data/stories/` +15.5%），CSS 新增 10 个 `@keyframes`。帧率须真机目测（本机无浏览器不可测）。
- **story 音频↔数据漂移**：已收口，`qc_audio` 四类 9,219/9,219 全一致、缺文件 0（早期"4,296 在修"作废）。
- **对比辨析**：实覆盖 253/1000。**反义词** 54 条；短语 `phrases` 104/1000，属后续批次目标。
- **1000 语句**：已达成 s0001–s1000 且全量配音；遗留保留段 4 组重复句、72 条 xxx2 历史伪码归并，见交接台账。
- **重建纪律**：禁止裸跑 `tools/build.py`，一律走 `tools/重跑顺序.sh`（已含 `apply_visuals.py`、`gen_story_anim.py` 两步，防返工被冲掉）。

