# 故事动画 fx→视觉 映射表（写死规则，非随机）
## A. ln.fx token → 舞台变化（app.js applyStageFx / FX_MOTION）
| fx token | 视觉变化 | CSS |
|---|---|---|
| slide-l | 角色从左侧滑入 | act-slide-l |
| slide-r | 角色从右侧滑入 | act-slide-r |
| bob | 角色上下浮动 | act-bob |
| pop / jump | 角色弹入放大 | act-pop |
| wiggle / shake | 角色左右摇摆 | act-wiggle |
| glow | 当前句关键词脉冲高亮 | .kw.glow |
| fade-scene | 场景背景转场 | is-switching / jle-scene-switch |
规则：每句按 fx 施加 ≥2 项（不足补 act-bob），并整场常驻背景视差 jle-drift。

## B. 句意名词 → 道具层（app.js PROP_LEX，lineContent）
每句扫描英文名词，命中即在 .stage-props 生成对应 emoji 道具（最多3个，逐一 pop-in 入场），与句意绑定。例：
- "a big **dog**" → 🐶；"**apple** tree" → 🍎+🌳；"to **school**" → 🏫；"**bus**" → 🚗/🚌
- 生词表(vocab)里的词 emoji 也计入道具。

## C. 句意情绪 → 角色表情（EMOTION_LEX）
句中出现 happy/sad/angry/scared/tired… → 角色 emoji 切成对应表情；否则举本句关键生词 emoji，再否则故事主图。

## D. 场景背景（scene）
story.scene / topicCode → bg-forest/city/sky/night/room/sea/school（CSS 渐变，纯本地）。

（本表与 app.js 中 FX_MOTION/PROP_LEX/EMOTION_LEX 常量一一对应；新增名词只需扩 PROP_LEX。）
