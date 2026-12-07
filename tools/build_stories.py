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
            ("One day, I felt {Feel}.", "有一天，我感到{Feel1}。"),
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

# 追加多套骨架：降低「Part N」重复感
TEMPLATES["animals"].extend([
    ("{A} and the {B}", "{A1}和{B1}", [
        ("A little {A} lived near a farm.", "一只小{A1}住在农场旁。"),
        ("One day, {A_cap} met a {B}.", "一天，{A1}遇到了{B1}。"),
        ("\"Do you want to play?\" asked {A}.", "\"你想玩吗？\"{A1}问。"),
        ("\"Yes!\" said {B_cap} happily.", "\"好！\"{B1}开心地说。"),
        ("They chased butterflies all day.", "他们追蝴蝶玩了一整天。"),
        ("At sunset, they said goodbye.", "夕阳下，他们说了再见。"),
    ]),
    ("The Lost {A}", "走丢的{A1}", [
        ("A {A} wandered far from home.", "一只{A1}走得很远。"),
        ("{A_cap} looked left and right.", "{A1}左看右看。"),
        ("\"Where is my home?\" {A_cap} asked.", "\"我的家在哪里？\"{A1}问。"),
        ("A kind {B} helped {A}.", "一只善良的{B1}帮了{A1}。"),
        ("Together they found the farm.", "他们一起找到了农场。"),
        ("{A_cap} was home before dark.", "{A1}在天黑前回到家。"),
    ]),
])
TEMPLATES["food"].extend([
    ("A Day of {F}", "{F1}的一天", [
        ("Today we learn about {F}.", "今天我们来了解{F1}。"),
        ("{F_cap} is sweet and small.", "{F1}又小又甜。"),
        ("Mom puts {F} in a bowl.", "妈妈把{F1}放在碗里。"),
        ("I wash and peel the {F}.", "我洗净又剥开{F1}。"),
        ("Yummy! I eat them all.", "好吃！我全吃了。"),
        ("Can I have one more {F}?", "我能再来一个{F1}吗？"),
    ]),
    ("The {F} Tree", "{F1}树", [
        ("There is a {F} tree in our yard.", "我院子里有一棵{F1}树。"),
        ("In spring, it has white flowers.", "春天它开白花。"),
        ("In summer, {F}s grow big.", "夏天{F1}长大了。"),
        ("I pick one {F} today.", "我今天摘了一个{F1}。"),
        ("It tastes so good.", "尝起来真好吃。"),
        ("I save one for my friend.", "我给朋友留了一个。"),
    ]),
])
TEMPLATES["family"].extend([
    ("A Letter to My {Rel}", "给{Rel1}的一封信", [
        ("Dear {Rel_cap},", "亲爱的{Rel1}："),
        ("Thank you for all your love.", "谢谢你所有的爱。"),
        ("You read stories to me at night.", "你每晚给我读故事。"),
        ("You help me with my homework.", "你帮我做作业。"),
        ("I love you very much.", "我非常爱你。"),
        ("From your {A} friend.", "——你的朋友{A1}。"),
    ]),
])
TEMPLATES["colors"].extend([
    ("The {C} Balloon", "{C1}气球", [
        ("I have a {C} balloon.", "我有一个{C1}气球。"),
        ("It floats up in the sky.", "它飘到天上。"),
        ("The sun makes it shine.", "太阳照得它发亮。"),
        ("A bird sees the {C} light.", "一只鸟看到{C1}的光。"),
        ("It dances in the wind.", "它在风里跳舞。"),
        ("Finally it lands on grass.", "最后它落到草地上。"),
    ]),
])
TEMPLATES["transport"].extend([
    ("The Little {V}", "小{V1}", [
        ("There is a little {V} in the garage.", "车库里有一辆小{V1}。"),
        ("Every morning, it wakes up.", "每天早上，它醒了。"),
        ("It drives to the school gate.", "它开到学校门口。"),
        ("Kids climb in with big smiles.", "孩子们笑着上车。"),
        ("The {V} honks, \"Let's go!\"", "{V1}按喇叭：\"出发！\""),
        ("At night, the {V} rests.", "夜里，{V1}休息。"),
    ]),
])
TEMPLATES["nature"].extend([
    ("The Wind and the Tree", "风与树", [
        ("A tall tree stood on the hill.", "山上有棵高树。"),
        ("The wind came and pushed.", "风吹过又推它。"),
        ("The tree bent but did not break.", "树弯腰但没断。"),
        ("The wind blew harder.", "风吹得更猛。"),
        ("The tree danced in the storm.", "树在风里跳舞。"),
        ("Next day, it stood even taller.", "第二天，它站得更挺。"),
    ]),
])
TEMPLATES["home"].extend([
    ("My {Room}", "我的{Room1}", [
        ("My {Room} is small and warm.", "我的{Room1}又小又暖。"),
        ("A {A} is painted on the wall.", "墙上画着一只{A1}。"),
        ("My bed is next to the window.", "我的床在窗子旁边。"),
        ("I keep my toys in a box.", "我把玩具放在盒子里。"),
        ("At night, the moon peeks in.", "夜里月亮偷偷看进来。"),
        ("I love my little {Room}.", "我爱我的小{Room1}。"),
    ]),
])
TEMPLATES["clothing"].extend([
    ("The {Cloth} for Winter", "冬天要穿的{Cloth1}", [
        ("Winter is coming, it's cold.", "冬天来了，天冷了。"),
        ("Mom buys me a warm {Cloth}.", "妈妈给我买了件暖和的{Cloth1}。"),
        ("I put on the {Cloth} happily.", "我开心地穿上{Cloth1}。"),
        ("It is red with a soft hood.", "它是红色的，有软帽兜。"),
        ("I run outside in the snow.", "我穿着它去雪地里跑。"),
        ("Warm from head to toes!", "从头暖到脚！"),
    ]),
])
TEMPLATES["feeling"].extend([
    ("My {Feel} Day", "我{Feel1}的一天", [
        ("Today, I woke up feeling {Feel}.", "今天我醒来觉得{Feel1}。"),
        ("I didn't know why.", "我不知道为什么。"),
        ("Mom asked, \"What's wrong?\"", "妈妈问：\"怎么了？\""),
        ("I told her about my dream.", "我告诉了她我的梦。"),
        ("She gave me a big hug.", "她给了我一个大大的拥抱。"),
        ("Then I smiled again.", "我又笑了。"),
    ]),
])
TEMPLATES["numbers"].extend([
    ("Counting on the Farm", "农场数数", [
        ("On the farm, we can count.", "农场里我们数数。"),
        ("One {A} sits on the wall.", "一只{A1}坐在墙上。"),
        ("Two {A}s eat green grass.", "两只{A1}吃青草。"),
        ("Three {F}s hang on the tree.", "三个{F1}挂在树上。"),
        ("Four ducks swim in the pond.", "四只鸭在池塘游泳。"),
        ("Let's count again, one to ten!", "我们再数一次，一到十！"),
    ]),
])
TEMPLATES["time"].extend([
    ("A Day of Mine", "我的一天", [
        ("I wake up at seven o'clock.", "我七点醒。"),
        ("I brush my teeth and eat {F}.", "我刷牙，吃{F1}。"),
        ("At eight, I go to school.", "八点我去学校。"),
        ("At noon, we eat lunch together.", "中午我们一起吃午饭。"),
        ("After school, I play outside.", "放学后我在外面玩。"),
        ("At nine, I say good night.", "九点我说晚安。"),
    ]),
])
TEMPLATES["school"].extend([
    ("Show and Tell", "分享时间", [
        ("Today is show and tell day.", "今天是分享日。"),
        ("I bring my favorite {A}.", "我带上了我最喜欢的{A1}。"),
        ("I stand up and speak.", "我站起来讲。"),
        ("My {A} can hop and run.", "我的{A1}会跳会跑。"),
        ("Everyone claps and smiles.", "大家鼓掌微笑。"),
        ("School is fun with friends!", "有朋友在学校真开心！"),
    ]),
])
TEMPLATES["body"].extend([
    ("Head, Shoulders, Knees and Toes", "头肩膝脚趾", [
        ("Touch your head, nice and slow.", "慢慢摸你的头。"),
        ("Now shoulders, here we go.", "再摸肩膀，我们开始。"),
        ("Knees are bendy, one-two-three.", "膝盖能弯，一二三。"),
        ("Toes wiggle happily.", "脚趾开心地动。"),
        ("We do it twice, then again.", "我们做两次，再做一次。"),
        ("Now jump up — ten, nine, eight!", "现在跳起来——十、九、八！"),
    ]),
])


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

# 情感槽受控词表：修复「I felt want/see/hear」类非形容词泄漏。
# 只允许能自然接在 "I felt ___" / "I woke up feeling ___" 后的情感形容词。
FEEL_EMOTIONS = [
    ("happy","开心"),("sad","难过"),("tired","累"),("excited","兴奋"),
    ("nervous","紧张"),("proud","自豪"),("shy","害羞"),("afraid","害怕"),
    ("hungry","饿"),("sleepy","困"),("glad","高兴"),("worried","担心"),
    ("calm","平静"),("surprised","惊讶"),("lonely","孤单"),("curious","好奇"),
    ("brave","勇敢"),("sorry","愧疚"),("hopeful","充满希望"),("confused","困惑"),
    ("disappointed","失望"),("grateful","感激"),("content","满足"),("kind","友善"),
]

WORD_INDEX = {}

import os, json, re, random
from collections import defaultdict

# 英文正文合法性：不得含中日韩字符，也不得残留未填的 {slot} 占位
_CJK_RE = re.compile(r'[㐀-䶿一-鿿豈-﫿぀-ヿ]')
_SLOT_RE = re.compile(r'\{[^}]+\}')

ROOT = "/home/huarun/jiale-english"
DATA = os.path.join(ROOT, "data")
WORDS_SHARD = os.path.join(DATA, "words")
STORY_SHARD = os.path.join(DATA, "stories")
os.makedirs(STORY_SHARD, exist_ok=True)
random.seed(20261207)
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
            w = v['word']; zh = v.get('zh') or zh_label(w); cap = w[0].upper() + w[1:]
            ws = w + 's'  # 复数粗略
            s = s.replace('{'+k+'_cap}', cap).replace('{'+k+'}', w).replace('{'+k+'1}', zh).replace('{'+k+'z}', zh).replace('{'+k+'}', w)
            s = re.sub(r'\{'+k+r'\}', w, s)
            s = re.sub(r'\{'+k+r'1}', zh, s)
            s = re.sub(r'\{'+k+r'z}', zh, s)
        return s
    return [(rep(en), rep(zh)) for en, zh in tpl_lines]

def zh_label(w):
    """取词的中文短标签：ZH_LABEL 优先，回落到 WORD_INDEX 里的 translation 首段"""
    if w in ZH_LABEL: return ZH_LABEL[w]
    wx = WORD_INDEX.get(w)
    if wx:
        t = (wx.get('translation','') or '').replace('\\n', '\n').split('\n')[0]
        t = re.sub(r'^(vt|vi|n|a|adj|adv|prep|conj|pron|num|int)\s*[·\.．]\s*', '', t, flags=re.I)
        t = re.split(r'[；;，,、]', t)[0].strip()
        if t: return t[:8]
    return w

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
        # 同主题多模板轮询，减少标题重复
        variants = TEMPLATES.get(tp, [])
        if not variants: continue
        tpl = variants[(i // len(topics)) % len(variants)]
        title_tpl, title_zh_tpl, lines = tpl
        # 生成槽
        s = {}
        all_text = title_tpl + title_zh_tpl + ''.join([a+b for a,b in lines])
        for k in SLOT_WORDS:
            pat = re.compile(r'\{' + re.escape(k) + r'(?:_cap|1|z)?\}')
            if pat.search(all_text):
                if k == "Feel":
                    # 情感槽只用受控形容词池，杜绝 want/see/hear 等泄漏
                    w_, z_ = random.choice(FEEL_EMOTIONS)
                    wx = WORD_INDEX.get(w_, {})
                    s[k] = {"word": w_, "zh": z_, "id": wx.get('id'), "emoji": wx.get('emoji','')}
                    continue
                pool = slots.get(SLOT_WORDS[k]['topic'], [])
                if not pool: continue
                s[k] = random.choice(pool)
        try:
            title = title_tpl
            zh = title_zh_tpl
            for k, v in s.items():
                w = v['word']; z = v.get('zh') or zh_label(w); cap = w[0].upper() + w[1:]
                title = title.replace('{'+k+'_cap}', cap).replace('{'+k+'1}', z).replace('{'+k+'z}', z).replace('{'+k+'}', cap)
                zh = zh.replace('{'+k+'_cap}', cap).replace('{'+k+'1}', z).replace('{'+k+'z}', z).replace('{'+k+'}', z)
            filled = fill_template(lines, s)
            # 生成期断言：英文正文不得含中日韩字符或残留未填槽位，否则丢弃该故事
            for en_, zh_ in filled:
                if _CJK_RE.search(en_) or _SLOT_RE.search(en_) or _SLOT_RE.search(zh_):
                    raise ValueError("unfilled/CJK slot in en line: %r" % en_)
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
                        vocab.append({"word": low, "id": v['id'], "zh": zh_label(low), "emoji": v.get('emoji','')})
                        seen.add(low)
        if not vocab:
            # 从 filled 里找任一在词表里出现过的实词
            for en, _ in filled:
                for wtok in re.findall(r"[A-Za-z]+", en):
                    low = wtok.lower()
                    if low in WORD_INDEX and low not in seen:
                        w = WORD_INDEX[low]
                        vocab.append({"word": low, "id": w['id'], "zh": zh_label(low)[:8], "emoji": w.get('emoji','')})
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
    import sys
    target = 1000
    if len(sys.argv) > 1:
        try: target = int(sys.argv[1])
        except: pass
    st = build_stories(target)
    shards = write_shards(st)
    print(f"[story] built {len(st)} stories in {len(shards)} shards")
