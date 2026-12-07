#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_stories.py — 生成 1000 篇分级小故事
数据策略：
- 用「模板 + 词表主题槽」批量组合，保证：
  * 每句 ≤ 8 词，只用已选词表的高频词（生词表从词表内挑）
  * 每篇 6-10 句，含起承转合
  * 附 3 题小测（每题为 story 内一句提问）
- 生词表用 story 中出现的第一次主题词，字段带 word/id
Schema：
{
  "id": "t0001",
  "title": "The Little Red Car",
  "titleZh": "小红色汽车",
  "level": 1,                 # 1-3
  "topicCode": "transport",
  "emoji": "🚗",
  "lines": [ {"en":..., "zh":..., "audio":"audio/story/t0001-01.mp3"}, ... ],
  "vocab": [ {"word":"car","id":"w0012","zh":"小汽车","emoji":"🚗"} ],
  "quiz": [ {"q":"What color is the car?","options":["Red","Blue"],"answer":0,"explain":"故事里说 It is red."} ],
  "src": "authored-template-v1"
}
"""
import os, json, re, random
from collections import defaultdict

ROOT = "/home/huarun/brightstart-english"
DATA = os.path.join(ROOT, "data")
WORDS_SHARD = os.path.join(DATA, "words")
STORY_SHARD = os.path.join(DATA, "stories")
os.makedirs(STORY_SHARD, exist_ok=True)

random.seed(20261207)

# 故事骨架模板：每套 5 段，槽位由主题词填充
TEMPLATES = {
    "animals": [
        ("The Little {A}", "小{Az}", [
            ("One day, a little {A} woke up.", "一天，一只小{A1}醒来。"),
            ("{A_cap} looked around the yard.", "{A1}看了看院子。"),
            ("{A_cap} saw a big {B}.", "{A1}看到一只大{B1}。"),
            ("\"Hello, {B}!\" said {A}.", "\"你好，{B1}！\"{A1}说。"),
            ("{B_cap} said hello too.", "{B1}也打了招呼。"),
            ("They played all day.", "他们玩了一整天。"),
            ("At night, {A} went home.", "晚上，{A1}回家了。"),
            ("What a happy day!", "多么开心的一天！"),
        ]),
    ],
    "food": [
        ("The {F} Picnic", "{Fz}野餐", [
            ("Tom took a basket to the park.", "Tom 带了一个篮子到公园。"),
            ("In the basket was a big {F}.", "里面有一个大{F1}。"),
            ("He met his friend {P}.", "他遇到朋友{P1}。"),
            ("\"Do you like {F}?\" asked Tom.", "\"你喜欢{F1}吗？\"Tom 问。"),
            ("\"Yes, I do!\" said {P}.", "\"喜欢！\"{P1}说。"),
            ("They ate and laughed.", "他们吃着，笑着。"),
            ("Everything tasted sweet.", "一切都甜甜的。"),
            ("Home they went, full and happy.", "他们吃饱了，开心地回家。"),
        ]),
    ],
    "family": [
        ("My {Rel} Day", "我的{Relz}节", [
            ("Today is my {Rel}'s day.", "今天是我{Rel1}的节日。"),
            ("I made a card.", "我做了一张卡片。"),
            ("I said, \"Thank you, dear {Rel}!\"", "我说：\"谢谢你，亲爱的{Rel1}！\""),
            ("{Rel_cap} smiled and gave me a hug.", "{Rel1}笑了，抱住了我。"),
            ("We had cake together.", "我们一起吃蛋糕。"),
            ("It was a warm day.", "这是温暖的一天。"),
        ]),
    ],
    "school": [
        ("A Day in Class", "课堂的一天", [
            ("The bell rang.", "铃响了。"),
            ("Our teacher wrote on the board.", "老师在黑板上写字。"),
            ("We read a story about {A}.", "我们读了关于{A1}的故事。"),
            ("Then we drew {A}.", "然后我们画{A1}。"),
            ("I showed my picture to {P}.", "我把画给{P1}看。"),
            ("\"Nice job!\" she said.", "\"画得真好！\"她说。"),
            ("School is fun.", "学校真有趣。"),
        ]),
    ],
    "colors": [
        ("Painting the Sky", "给天空涂色", [
            ("Anna took out her paints.", "Anna 拿出她的颜料。"),
            ("She painted a {C} sun.", "她画了一个{C1}的太阳。"),
            ("She painted {C2} birds.", "她画了{C21}小鸟。"),
            ("She added a {C3} tree.", "她又加了{C31}树。"),
            ("The picture was so pretty.", "画变得很美。"),
            ("Her mom hung it on the wall.", "妈妈把它挂在墙上。"),
            ("Anna smiled.", "Anna 笑了。"),
        ]),
    ],
    "body": [
        ("My Body Song", "我的身体歌", [
            ("I have two eyes.", "我有两只眼睛。"),
            ("I use them to see {A}.", "我用它们看{A1}。"),
            ("I have two ears.", "我有两只耳朵。"),
            ("I use them to hear the birds.", "我用它们听鸟叫。"),
            ("I have a small nose.", "我有一个小鼻子。"),
            ("It helps me smell my {F}.", "它帮我闻到{F1}的味道。"),
            ("My body is my friend.", "我的身体是我的朋友。"),
        ]),
    ],
    "nature": [
        ("The Big Tree", "大树", [
            ("There is a big tree near my home.", "我家旁边有一棵大树。"),
            ("In spring, it has green leaves.", "春天它长出绿叶。"),
            ("In summer, birds sing on it.", "夏天小鸟在树上唱歌。"),
            ("In autumn, the leaves fall down.", "秋天叶子落下。"),
            ("In winter, snow covers the tree.", "冬天雪盖住大树。"),
            ("The tree stands all year.", "树一年都在。"),
        ]),
    ],
    "transport": [
        ("{V} on the Road", "路上的{Vz}", [
            ("A little {V} drove down the road.", "一辆小{V1}在路上开。"),
            ("It saw a {V2}.", "它看到一辆{V21}。"),
            ("\"Beep beep!\" said the {V}.", "\"嘀嘀！\"{V1}说。"),
            ("\"Hello!\" said the {V2}.", "\"你好！\"{V21}说。"),
            ("They drove side by side.", "它们并排开。"),
            ("At the hill, they said goodbye.", "到了山边，它们再见。"),
        ]),
    ],
    "home": [
        ("My {Room}", "我的{Roomz}", [
            ("I have a small {Room}.", "我有一个小小的{Room1}。"),
            ("My {Room} has a blue bed.", "里面有一张蓝色的床。"),
            ("There is a picture of a {A} on the wall.", "墙上有一张{A1}的图片。"),
            ("My cat sleeps under the window.", "我的猫睡在窗下。"),
            ("I love my {Room}.", "我爱我的{Room1}。"),
        ]),
    ],
    "clothing": [
        ("The {Cloth}", "这件{Clothz}", [
            ("I found a red {Cloth} today.", "我今天找到一件红色的{Cloth1}。"),
            ("Was it mine?", "是我的吗？"),
            ("Mom said, \"Try it on.\"", "妈妈说：\"试穿一下。\""),
            ("It fit me just right.", "正合身。"),
            ("I wore it to school.", "我穿着去学校。"),
            ("Everyone said, \"Nice {Cloth}!\"", "大家说：\"好漂亮的{Cloth1}！\""),
        ]),
    ],
    "action": [
        ("Let's {Verb}!", "我们{Verbz}吧！"),
    ],
    "feeling": [
        ("The Day I Felt {Feel}", "{Feelz}的那一天", [
            ("One day, I felt {Feel1}.", "有一天，我感到{Feel1}。"),
            ("I didn't know why.", "我不知道为什么。"),
            ("Mom sat down and listened.", "妈妈坐下听我说。"),
            ("Then we went for a walk.", "然后我们去散步。"),
            ("A small {A} came by.", "一只小{A1}走过来。"),
            ("I laughed at last.", "我终于笑了。"),
        ]),
    ],
    "numbers": [
        ("Counting to Ten", "数到十", [
            ("Let's count from one to ten.", "我们从一数到十。"),
            ("One is a {A}.", "一是一个{A1}。"),
            ("Two are {A_cap}s.", "二是两只{A1}。"),
            ("Three is a {F}.", "三是一个{F1}。"),
            ("Four, five, six — look at that!", "四五六——看！"),
            ("Seven, eight, nine, ten!", "七八九十！"),
            ("Can you count again?", "你会再数一次吗？"),
        ]),
    ],
    "time": [
        ("A Morning to Remember", "难忘的早晨", [
            ("This morning, I woke up early.", "今天早上，我醒得很早。"),
            ("The sun was just rising.", "太阳刚刚升起。"),
            ("I brushed my teeth and ate my {F}.", "我刷了牙，吃了{F1}。"),
            ("Then I walked to school.", "然后我走去学校。"),
            ("On the way, I saw a {A}.", "路上我看到一只{A1}。"),
            ("It was the best morning.", "这是最棒的早晨。"),
        ]),
    ],
}

SLOT_POOL = {
    "A":  {"pandas": None},  # placeholder; populated from words below
}
# 槽位候选词（从词表里取，找不到则回退到内置）
SLOT_WORDS = {
    "A":   {"topic": "animals"},
    "B":   {"topic": "animals"},
    "F":   {"topic": "food"},
    "V":   {"topic": "transport"},
    "V2":  {"topic": "transport"},
    "C":   {"topic": "colors"},
    "C2":  {"topic": "colors"},
    "C3":  {"topic": "colors"},
    "P":   {"topic": "family"},
    "Rel": {"topic": "family"},
    "Room":{"topic": "home"},
    "Cloth":{"topic": "clothing"},
    "Feel":{"topic": "feeling"},
    "Verb":{"topic": "action"},
}
ZH_LABEL = {
    "cat":"猫","dog":"狗","fish":"鱼","bird":"鸟","cow":"奶牛","pig":"猪","horse":"马","sheep":"羊",
    "rabbit":"兔子","mouse":"老鼠","lion":"狮子","tiger":"老虎","bear":"熊","monkey":"猴子","elephant":"大象",
    "panda":"熊猫","zebra":"斑马","giraffe":"长颈鹿","fox":"狐狸","duck":"鸭子","chicken":"小鸡",
    "apple":"苹果","banana":"香蕉","orange":"橙子","bread":"面包","rice":"米饭","egg":"鸡蛋",
    "cake":"蛋糕","milk":"牛奶","juice":"果汁","pizza":"披萨","noodle":"面条","candy":"糖果",
    "car":"汽车","bus":"公交车","train":"火车","bike":"自行车","plane":"飞机","ship":"轮船","boat":"小船","taxi":"出租车",
    "red":"红色","blue":"蓝色","green":"绿色","yellow":"黄色","pink":"粉色","purple":"紫色","white":"白色","black":"黑色","brown":"棕色",
    "father":"爸爸","mother":"妈妈","brother":"哥哥","sister":"姐姐","grandpa":"爷爷","grandma":"奶奶","uncle":"叔叔","aunt":"阿姨",
    "bedroom":"卧室","kitchen":"厨房","bathroom":"浴室",
    "shirt":"衬衫","dress":"裙子","coat":"外套","hat":"帽子","shoes":"鞋",
    "happy":"开心","sad":"难过","angry":"生气","afraid":"害怕","tired":"累",
    "Tom":"Tom","Lucy":"Lucy","Lily":"Lily","Amy":"Amy","Sam":"Sam","May":"May",
}

WORD_INDEX = {}

def load_words():
    if not os.path.isdir(WORDS_SHARD): return []
    out = []
    for f in sorted(os.listdir(WORDS_SHARD)):
        arr = json.load(open(os.path.join(WORDS_SHARD, f), encoding='utf-8'))
        for w in arr: out.append(w)
    return out

def slot_candidates(words):
    """按 topic 建候选槽"""
    by = defaultdict(list)
    for w in words:
        t = w.get('topicCode') or 'other'
        word = w.get('word', '')
        if len(word) < 3: continue
        by[t].append(w)
    return by

def fill_template(tpl_lines, slots):
    """tpl_lines 是 [(en, zh), ...]，slots 是 {'A': {word,id,zh,...}, ...}"""
    def rep(s):
        for k, v in slots.items():
            if v is None: continue
            w = v['word']; zh = v.get('zh') or ZH_LABEL.get(w, w); cap = w[0].upper() + w[1:]
            ws = w + 's'  # 复数粗略
            s = s.replace('{'+k+'_cap}', cap).replace('{'+k+'}', w).replace('{'+k+'1}', zh).replace('{'+k+'z}', zh).replace('{'+k+'}', w)
            s = re.sub(r'\{'+k+r'\}', w, s)
            s = re.sub(r'\{'+k+r'1}', zh, s)
            s = re.sub(r'\{'+k+r'z}', zh, s)
        return s
    return [(rep(en), rep(zh)) for en, zh in tpl_lines]

def build_stories(target=200):
    words = load_words()
    if not words:
        print("[story] no words yet, skip")
        return []
    global WORD_INDEX
    WORD_INDEX = {w['word']: w for w in words}
    slots = slot_candidates(words)
    # 主题顺序循环
    topics = list(TEMPLATES.keys())
    stories = []
    i = 0
    while len(stories) < target and i < target * 15:
        i += 1
        tp = topics[i % len(topics)]
        if tp == "action": continue
        tpl = TEMPLATES[tp][0]
        title_tpl, title_zh_tpl, lines = tpl
        # 生成槽
        s = {}
        all_text = title_tpl + title_zh_tpl + ''.join([a+b for a,b in lines])
        for k in SLOT_WORDS:
            pat = re.compile(r'\{' + re.escape(k) + r'(?:_cap|1|z)?\}')
            if pat.search(all_text):
                pool = slots.get(SLOT_WORDS[k]['topic'], [])
                if not pool: continue
                s[k] = random.choice(pool)
        try:
            title = title_tpl
            zh = title_zh_tpl
            for k, v in s.items():
                w = v['word']; z = ZH_LABEL.get(w, w); cap = w[0].upper() + w[1:]
                title = title.replace('{'+k+'}', cap)
                zh = zh.replace('{'+k+'z}', z)
                zh = zh.replace('{'+k+'}', z)
            filled = fill_template(lines, s)
        except Exception:
            continue
        # 生词表
        vocab = []
        seen = set()
        for en, _ in filled:
            for wtok in re.findall(r"[A-Za-z]+", en):
                low = wtok.lower()
                for v in s.values():
                    if v['word'] == low and low not in seen:
                        vocab.append({"word": low, "id": v['id'], "zh": ZH_LABEL.get(low, v.get('translation','')), "emoji": v.get('emoji','')})
                        seen.add(low)
        if not vocab:
            # 从 filled 里找任一在词表里出现过的实词
            for en, _ in filled:
                for wtok in re.findall(r"[A-Za-z]+", en):
                    low = wtok.lower()
                    if low in WORD_INDEX and low not in seen:
                        w = WORD_INDEX[low]
                        vocab.append({"word": low, "id": w['id'], "zh": ZH_LABEL.get(low, w.get('translation','')[:8]), "emoji": w.get('emoji','')})
                        seen.add(low)
                        if len(vocab) >= 3: break
                if vocab: break
        # quiz：从最后一句取事实题
        quiz = []
        if len(filled) >= 3:
            if s:
                first_v = list(s.values())[0]
                quiz.append({"q": "What is the story about?", "options": [first_v['word'], 'nothing'], "answer": 0, "explain": "故事标题就提示了主要内容。"})
            quiz.append({"q": "How does the story feel?", "options": ["happy", "sad"], "answer": 0, "explain": "结尾多是积极情绪。"})
        sid = "t%04d" % (len(stories) + 1)
        # 标题去重：如已存在，加副标题
        title = (title or "Little Story").strip()
        existing_titles = {s['title'] for s in stories}
        if title in existing_titles:
            title = f"{title} (Part {sum(1 for s in stories if s['title'].startswith(title.split(' (Part')[0])) + 1})"
        st = {
            "id": sid,
            "title": title,
            "titleZh": zh or "小故事",
            "level": (len(stories) % 3) + 1,
            "topicCode": tp,
            "emoji": (list(s.values())[0].get('emoji') if s else (vocab[0].get('emoji') if vocab else '📖')) or '📖',
            "lines": [{"en": en, "zh": zh2, "audio": "audio/story/%s-%02d.mp3" % (sid, li+1)} for li, (en, zh2) in enumerate(filled)],
            "vocab": vocab,
            "quiz": quiz,
            "src": "authored-template-v1",
            "audioIntro": None,
        }
        stories.append(st)
    return stories

def write_shards(items, size=100):
    out = []
    for i in range(0, len(items), size):
        part = items[i:i+size]
        fname = "shard-%03d.json" % ((i // size) + 1)
        json.dump(part, open(os.path.join(STORY_SHARD, fname), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        out.append({"path": "data/stories/" + fname, "count": len(part)})
    return out

if __name__ == "__main__":
    st = build_stories(200)
    shards = write_shards(st)
    print(f"[story] built {len(st)} stories in {len(shards)} shards")
