# 主题插画覆盖说明（topic illustrations coverage）

本层共 47 张自绘内联 SVG（`img/topic/<场景key>.svg`，viewBox 0 0 160 160，扁平大色块圆角风格，零外部引用），
`tools/topic_map.json` 将 1000 个单词各归入其中一个场景 key，供详情大图/故事场景选用。

## 场景总表

| 场景key | 插画简述 | 归类词数 |
|---|---|---|
| `letters-abstract` | 抽象功能词中性图：A/B 字母积木＋问号 | 280 |
| `emotion-face` | 情绪表情：开心/惊讶/生气/难过四张脸 | 52 |
| `family-people` | 家庭人物：爸妈和宝宝三张笑脸 | 40 |
| `numbers-shapes` | 数字形状：123 大字＋圆形三角方形＋尺子 | 39 |
| `calendar-seasons` | 日历季节：红头日历＋秋叶 | 38 |
| `school-classroom` | 教室：绿板书写 ABC 的黑板＋课桌 | 37 |
| `action-move` | 动作移动：红蓝箭头＋脚印 | 33 |
| `body-parts` | 身体部位：小朋友全身像＋爱心 | 30 |
| `home-rooms` | 房屋房间：红顶房子＋门窗烟囱 | 23 |
| `weather-sky` | 天气天空：太阳＋白云＋雨点＋月亮 | 22 |
| `town-places` | 城镇场所：黄灰橙白四栋楼房＋尖顶教堂 | 21 |
| `food-meal` | 食物正餐：纸杯蛋糕＋煎蛋＋面包＋米饭碗 | 20 |
| `jobs-people` | 职业人物：戴安全帽穿工装的人＋胸前星章 | 20 |
| `shopping-money` | 购物金钱：遮阳篷商店＋金币＋购物袋 | 19 |
| `sports-play` | 运动游戏：足球＋篮球架 | 19 |
| `voice-sound` | 声音说话：橙色扩音器＋声波 | 19 |
| `clinic-health` | 医疗健康：红十字药箱＋药丸 | 18 |
| `vehicle-road` | 公路交通：红汽车＋虚线马路＋停车标志 | 18 |
| `daily-routine` | 日常起居：床铺＋月亮＋Z字 | 15 |
| `landscape-sea` | 山水风景：雪山＋海洋波浪＋小岛椰子树 | 15 |
| `size-opposites` | 大小对比：大方块BIG＋小方块＋高矮条 | 14 |
| `clothes` | 服饰：蓝T恤＋长裤＋遮阳帽 | 13 |
| `colors-swatches` | 颜色：红橙黄绿彩虹拱＋彩色圆点 | 13 |
| `materials` | 材料：砖块＋金属锭＋布卷线轴 | 13 |
| `furniture` | 家具：床＋枕头＋床头柜 | 12 |
| `library-books` | 阅读书籍：三本叠放的书＋打开的书 | 12 |
| `media-screen` | 电子屏幕：显示器＋播放按钮 | 12 |
| `time-clock` | 时间时钟：红色双铃闹钟 | 11 |
| `travel-map` | 旅行地图：三折地图＋红定位钉＋指南针 | 11 |
| `tools-work` | 工具劳作：锤子＋扳手 | 10 |
| `animals-wild` | 野生动物：橙色鬃毛狮子脸＋丛林叶片 | 9 |
| `daily-objects` | 日常物品：镜子＋纸箱＋挂锁 | 8 |
| `stationery-art` | 文具绘画：铅笔＋调色盘＋画笔 | 8 |
| `army-military` | 军事：军绿头盔＋金星徽章＋红旗 | 7 |
| `instruments-music` | 音乐乐器：钢琴键＋音符 | 7 |
| `plants-nature` | 植物花园：大树＋粉色花朵＋草地 | 7 |
| `tableware` | 餐具：盘子＋叉子＋勺子 | 7 |
| `animals-farm` | 农场：粉猪头像＋木栅栏＋太阳 | 6 |
| `animals-pet` | 宠物：棕色小狗脸＋骨头 | 6 |
| `drinks` | 饮品：橙汁盒＋咖啡杯＋水滴 | 6 |
| `fruit` | 水果：红苹果＋黄香蕉＋紫葡萄串 | 6 |
| `post-mail` | 邮政信件：紫色信封＋邮票 | 6 |
| `fire-light` | 火光照明：橙黄火焰＋木柴＋灯泡 | 5 |
| `vehicle-rail` | 轨道列车：红色火车头＋铁轨 | 4 |
| `vehicle-water` | 水上行船：帆船＋蓝色波浪 | 4 |
| `vegetables` | 蔬菜：西兰花＋胡萝卜＋红番茄 | 3 |
| `vehicle-air` | 空中飞行：白飞机＋云朵 | 2 |

## 覆盖情况

- 1000 词全部命中已绘场景：1000/1000，topic_map.json 中出现的 key 均能在 img/topic/ 找到对应 SVG，无缺图 key。
- 共 47 个场景插画；单张体积 432–1244 字节（全部远小于 3KB），合计 34.8 KB。
- 归入 `letters-abstract`（抽象/功能词中性插画）的词数：280；其余 1000-280=720 个具象/半具象词分到 46 个表意场景。
- 最大具象场景 `emotion-face` 52 词，最小场景 `vehicle-air` 2 词（plane/fly 等仍各有图形）。
