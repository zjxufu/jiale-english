# 简报 · A 组 UX 七条（v1.1.0）

更新：2026-12-08 12:4x。commit `3c83614`（A）→ `e53bc8b`（B），远端 main==本地 HEAD==`e53bc8b`，Pages 12/12 指纹一致。

## 七条落地（代码位置，主控已逐条核过合格）
1. **切 tab 归位**：`go()` 改 async，`scrollTop()` 前后各调一次；`scrollTop()` 同时打 `$app.scrollTop / document.scrollingElement / window.scrollTo` 三处（容器与窗口两种滚动源都覆盖）。根因：真正滚动容器是 `main{overflow:auto}`，`window.scrollTo` 单独无效。
2. **故事生词表默认展开**：`accItem('生词表', …, true)`（原已传 true，§15/§23 证实，未改其他折叠项）。
3. **四类收藏+已会统一**：`mkFavBtn/mkDoneBtn` 工厂，调用点 words/sentences/stories/letters 全接；`Data.toggleDone` 已加并导出。
4. **已学会可取消**：done 按钮走 `toggleDone`，文案 ○/✓ 翻转、toast 报「已学会/已取消」，计数随翻转增减（取消不虚高）。
5. **收藏态色区分**：独立类 `.btn-fav`（未选 panel-2+描边 / 已选 accent 实心）、`.btn-done`（已选 good 实心），点后立即改 textContent，不只靠 aria-pressed。
6. **去分页全量渲染**：删 `PAGE=60`、「加载更多」、语句 `slice(0,200)`；全量 + `requestAnimationFrame` 分帧 append + 图片 `loading=lazy`；页面显示「共 N 词 · 渲染 Xms」并存 `window.__jleRenderMs`。
7. **收藏/进度页含 letters** 四类桶；版本 app.js/sw.js 同步 `jiale-v1.1.0`。

自检 §22–§27 全绿；`python3 tools/qc.py` exit 0。

## 1000 词渲染毫秒数（诚实：本机测不了，不编数）
本机 Kylin aarch64 **无浏览器、无 node、无 jsdom**，无法产出真实浏览器布局/绘制的渲染毫秒数——按纪律「没证据就算没做」，这里**不放估计值冒充实测**。真机读取方法（平板 Chrome/HeyTap 控制台）：
```js
// 打开单词页、等渲染完，控制台执行：
console.log('words render ms =', window.__jleRenderMs, 'count =', window.__jleRenderCount);
```
页面底部也会直接显示「共 1000 词 · 渲染 Xms」。拿到真数后回填此行即可。分帧 append 的设计目标是首屏可交互不被 1000 张卡的同步构建阻塞（图片 lazy 不触发解码），实际帧率/毫秒须真机确认。

## 故事按钮「读完」vs 用户原话「已会」口径（一处口径说明）
用户原话四类统一叫「标记已会」；故事详情/底部按钮我用了「✓ 已读完 / ○ 标记读完」（读完更贴故事语义）。**为口径一致，进度页对应项也统一叫「故事读完」**（不是「故事学会」），收藏页叫「收藏故事」。即：单词/语句/字母用「学会」、故事用「读完」，按钮文案与统计标签同一套词，不出现「学会/读完」混用。若用户坚持四类都叫「已会」，改 `mkDoneBtn('stories', …)` 的 doneText/todoText + 进度页 label 即可（一处改）。

## 取数命令
```bash
cd /home/huarun/jiale-english
grep -c "requestAnimationFrame" js/app.js        # ≥2（全量分帧）
grep -c "加载更多\|slice(0, 200)\|PAGE = 60" js/app.js   # 应 0
grep -n "toggleDone" js/data.js                  # 定义+导出
bash "/home/huarun/桌面/随笔文档/家乐启蒙英语/项目资料MD/tools/自检.sh"  # §22-§27
```
