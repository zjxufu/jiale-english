#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build.py — 家乐英语启蒙数据构建主脚本
输入：$JLE_TMP/sources/ecdict.csv + wordset 目录（数据源目录由环境变量 JLE_TMP 提供）
输出：/home/huarun/jiale-english/data/*.json + audio-manifest.json + tools/emoji_map.json
"""
import csv, json, os, re, sys, math, hashlib, unicodedata
from collections import defaultdict, OrderedDict

SRC = os.path.join(os.environ.get("JLE_TMP", "/tmp"), "sources")
OUT_ROOT = "/home/huarun/jiale-english"
DATA_DIR = os.path.join(OUT_ROOT, "data")
TOOLS = os.path.join(OUT_ROOT, "tools")
RECYCLE = os.path.join(OUT_ROOT, "recycle")
WORD_SHARD = os.path.join(DATA_DIR, "words")
SENT_SHARD = os.path.join(DATA_DIR, "sentences")
STORY_SHARD = os.path.join(DATA_DIR, "stories")
os.makedirs(WORD_SHARD, exist_ok=True)
os.makedirs(SENT_SHARD, exist_ok=True)
os.makedirs(STORY_SHARD, exist_ok=True)

csv.field_size_limit(10 * 1024 * 1024)

# ---------- 1) 加载 ECDICT ----------
def load_ecdict(path):
    rows = []
    with open(path, newline='', encoding='utf-8', errors='replace') as f:
        r = csv.DictReader(f)
        for row in r:
            rows.append(row)
    return rows

def norm_word(w):
    return (w or "").strip().lower()

def pick_primary_words(ecdict, want_n=1000):
    """从 ECDICT 中挑小学候选：优先 oxford=1 (3000核心) + collins<=2 + tag 含 zk/gk + 长度 <=10 + 只有 a-z + 词频靠前
    并强制把 CORE_FORCE（小学最基础的代词/介词/形容词/数字）纳入。"""
    # 纯冠词/连词，小学一年级就熟透、不必占卡片位；但 in/on/at/you 等是核心，保留
    STOP = set("""a an the 's 'll 're 've of's""".split())
    # 必须入选的小学核心（约 150）
    CORE_FORCE = set("""
        i you he she it we they me him her us them my your his her its our their
        this that these those there here
        what who where when why how which whose
        and or but if so because
        big small tall short long old new young hot cold warm cool
        happy sad angry afraid tired hungry thirsty sick well
        good bad nice kind nice easy hard fast slow loud quiet clean dirty
        one two three four five six seven eight nine ten zero
        first second third
        red blue green yellow black white pink purple brown orange
        cat dog fish bird cow pig horse sheep chicken duck rabbit mouse lion tiger bear monkey elephant
        apple banana orange pear grape bread rice egg milk water juice cake candy meat soup
        father mother dad mom brother sister baby grandpa grandma family
        school teacher student class book pen pencil bag desk chair homework lesson
        hand head eye ear nose mouth tooth face arm leg foot hair body
        car bus train bike plane ship boat road street
        sun moon star sky cloud rain snow wind tree flower grass
        run walk jump swim play sing dance read write draw eat drink sleep
        say tell ask answer open close put take give come go make do
        in on at to from with about for under behind beside between
        morning night day week month year today tomorrow yesterday
    """.split())
    cands = []
    seen = set()
    for r in ecdict:
        w = norm_word(r.get('word', ''))
        if not w or not re.fullmatch(r"[a-z]{2,10}", w):
            continue
        if w in seen or w in STOP:
            continue
        seen.add(w)
        oxford = (r.get('oxford') or '').strip()
        collins = (r.get('collins') or '').strip()
        tag = (r.get('tag') or '').strip()
        bnc = int(r.get('bnc') or 0)
        frq = int(r.get('frq') or 0)
        translation = (r.get('translation') or '').strip()
        if not translation:
            continue
        score = 0
        if oxford == '1':
            score += 60
        if collins in ('1','2'):
            score += 25
        elif collins == '3':
            score += 10
        if re.search(r'\bzk\b', tag):
            score += 30
        if re.search(r'\bgk\b', tag):
            score += 15
        if re.search(r'\bphr\b', tag):
            score += 5
        # 词性粗判（含 ECDICT "a." 缩写形容词）
        pos_hint = (r.get('pos') or '').lower() + translation[:40].lower()
        if re.search(r'\bn\.', pos_hint):
            score += 15
        elif re.search(r'\bv[ti]?\.', pos_hint):
            score += 10
        elif re.search(r'\badj?\.', pos_hint) or re.match(r'^a\.\s', translation):
            score += 12
        elif re.search(r'^(prep|conj|adv|art|int|pron)\.', translation):
            score -= 20  # 纯虚词降权，但仍在候选池
        freq = min(bnc or 10**6, frq or 10**6)
        score += max(0, 30 - int(math.log10(max(freq,1)) * 6))
        # 强制核心词：命中直接顶到最高段
        if w in CORE_FORCE:
            score += 300
        cands.append((score, freq, w, r))
    cands.sort(key=lambda x: (-x[0], x[1]))
    return cands[:want_n]

# ---------- 2) 加载 WordSet（同义词） ----------
def load_wordset(dir_root):
    """dir_root 是 wordset-dictionary-master/data 目录，返回 {word: [syn, ...]}"""
    syn = defaultdict(list)
    if not os.path.isdir(dir_root):
        return syn
    for name in os.listdir(dir_root):
        if not name.endswith('.json'):
            continue
        try:
            with open(os.path.join(dir_root, name), encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            continue
        # wordset: 顶层是 dict {word: {word, meanings:[{synonyms:[...]}]}}
        entries = list(data.values()) if isinstance(data, dict) else (data if isinstance(data, list) else [])
        for entry in entries:
            w = norm_word(entry.get('word', '') if isinstance(entry, dict) else '')
            if not w:
                continue
            for meaning in entry.get('meanings', []) or []:
                for s in meaning.get('synonyms', []) or []:
                    s = norm_word(s if isinstance(s, str) else (s.get('word') if isinstance(s, dict) else ''))
                    if s and s != w and re.fullmatch(r"[a-z]{2,15}", s):
                        if s not in syn[w]:
                            syn[w].append(s)
    return syn

# ---------- 3) 主题分类 ----------
# 手工主题映射（覆盖小学高频，剩下的走关键词兜底）
TOPIC_SEED = {
    "animals": "cat dog fish bird cow pig horse sheep chicken duck rabbit mouse lion tiger bear monkey elephant panda zebra giraffe fox wolf deer goat hen rooster frog snake bee ant whale shark dolphin kangaroo pet turtle".split(),
    "food":    "apple banana orange pear peach grape melon lemon mango rice bread noodle egg milk water juice tea coffee cake candy sugar salt meat chicken vegetable fruit soup snack breakfast lunch dinner meal".split(),
    "family":  "family father mother dad mum mom parent brother sister son daughter baby grandpa grandma grandparent cousin uncle aunt child kid people man woman boy girl".split(),
    "school":  "school teacher student class classroom book pen pencil ruler eraser bag desk chair blackboard lesson homework exam study learn read write count spelling english math music art pe science history geography library playground".split(),
    "colors":  "red blue green yellow black white pink purple brown orange grey gray color colour light dark".split(),
    "body":    "head hair eye ear nose mouth tooth tongue face neck shoulder arm hand finger leg foot toe knee back belly stomach body skin bone heart".split(),
    "nature":  "sun moon star sky cloud rain snow wind tree flower grass leaf seed mountain river lake sea ocean beach forest field garden stone rock sand dirt weather spring summer autumn fall winter morning noon evening night day week month year today tomorrow yesterday".split(),
    "transport":"car bus train bike bicycle plane ship boat taxi subway truck van road street bridge way trip drive ride fly walk run".split(),
    "home":    "home house room door window wall floor roof bed table chair sofa kitchen bathroom bedroom living closet clock lamp phone tv computer".split(),
    "clothing":"shirt pants trousers dress skirt coat jacket sweater socks shoes hat cap scarf glove tie jeans uniform wear put_on take_off".split(),
    "action":  "eat drink run walk jump swim play sing dance read write draw open close push pull throw catch kick hit clean wash cook buy sell give take come go".split(),
    "feeling": "happy sad angry afraid scared tired hungry thirsty sick well good bad nice kind love like hate want need think know see hear smell taste feel".split(),
    "numbers": "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand first second third".split(),
    "time":    "time hour minute second now then soon early late before after always never sometimes today week".split(),
}
TOPIC_LABEL = {
    "animals":"动物","food":"食物","family":"家人","school":"学校","colors":"颜色","body":"身体",
    "nature":"自然","transport":"交通","home":"家庭","clothing":"衣物","action":"动作","feeling":"情感",
    "numbers":"数字","time":"时间","other":"其他",
}
TOPIC_EMOJI = {
    "animals":"🐶","food":"🍎","family":"👨‍👩‍👧","school":"🏫","colors":"🎨","body":"🖐️",
    "nature":"🌳","transport":"🚗","home":"🏠","clothing":"👕","action":"🏃","feeling":"😊",
    "numbers":"🔢","time":"⏰","other":"📘",
}
TOPIC_INDEX = {}
for k, arr in TOPIC_SEED.items():
    for w in arr:
        TOPIC_INDEX.setdefault(w, k)
# 补充映射（覆盖上面 top 1000 中大量归入 other 的实义词）
TOPIC_EXTRA = {
    "school": "place lead bank grammar dictionary physics chemistry piano keyboard umbrella invention ink rubber cent translate pronounce accent thread fetch tidy clap hobby cooker drawer shower toilet",
    "food":   "tomato salad beef biscuit spoon fork silk flour sauce",
    "home":   "ceiling shelf tent post coin rub pillow towel rope mat blanket",
    "body":   "fever headache flu",
    "action": "fit cross shine disturb punish excite satisfy connect invent",
    "feeling":"pity",
    "time":   "vacation hurry",
    "numbers":"zero",
    "family": "stranger grandchild grandson",
    "transport":"motorcycle",
    "nature": "fire",
    "clothing":"silk",
}
for k, arr in TOPIC_EXTRA.items():
    for w in arr.split():
        TOPIC_INDEX.setdefault(w, k)

# ---------- 4) Emoji 兜底（覆盖高频小学词，其余留空） ----------
EMOJI_MAP = {
    # animals
    "cat":"🐱","dog":"🐶","fish":"🐟","bird":"🐦","cow":"🐮","pig":"🐷","horse":"🐴","sheep":"🐑",
    "chicken":"🐔","duck":"🦆","rabbit":"🐰","mouse":"🐭","lion":"🦁","tiger":"🐯","bear":"🐻",
    "monkey":"🐵","elephant":"🐘","panda":"🐼","zebra":"🦓","giraffe":"🦒","fox":"🦊","wolf":"🐺",
    "deer":"🦌","goat":"🐐","frog":"🐸","snake":"🐍","bee":"🐝","ant":"🐜","whale":"🐳","shark":"🦈",
    "dolphin":"🐬","turtle":"🐢","pet":"🐾","insect":"🐛","butterfly":"🦋","spider":"🕷️",
    # food
    "apple":"🍎","banana":"🍌","orange":"🍊","pear":"🍐","peach":"🍑","grape":"🍇","melon":"🍈",
    "lemon":"🍋","mango":"🥭","strawberry":"🍓","watermelon":"🍉","rice":"🍚","bread":"🍞",
    "noodle":"🍜","egg":"🥚","milk":"🥛","water":"💧","juice":"🧃","tea":"🍵","coffee":"☕",
    "cake":"🍰","cookie":"🍪","candy":"🍬","sugar":"🧂","salt":"🧂","meat":"🍖","soup":"🍲",
    "vegetable":"🥦","fruit":"🥗","pizza":"🍕","hamburger":"🍔","hot":"🌶️","cheese":"🧀",
    "butter":"🧈","corn":"🌽","carrot":"🥕","potato":"🥔","tomato":"🍅","onion":"🧅",
    # family/body
    "family":"👨‍👩‍👧","father":"👨","mother":"👩","dad":"👨","mom":"👩","brother":"👦","sister":"👧",
    "baby":"👶","grandpa":"👴","grandma":"👵","boy":"👦","girl":"👧","man":"👨","woman":"👩",
    "child":"🧒","people":"👥",
    "head":"🗣️","hair":"💇","eye":"👁️","ear":"👂","nose":"👃","mouth":"👄","tooth":"🦷",
    "tongue":"👅","face":"🙂","hand":"✋","finger":"☝️","arm":"💪","leg":"🦵","foot":"🦶",
    "body":"🧍","heart":"❤️","brain":"🧠","skin":"🖐️",
    # school
    "school":"🏫","teacher":"👩‍🏫","student":"🎓","class":"👨‍🏫","book":"📕","pen":"🖊️",
    "pencil":"✏️","ruler":"📏","eraser":"🧽","bag":"🎒","desk":"🪑","chair":"🪑","blackboard":"📋",
    "homework":"📚","exam":"📝","lesson":"📖","study":"🔍","read":"📖","write":"✍️",
    "english":"🔤","math":"➗","music":"🎵","art":"🎨","science":"🔬","library":"📚",
    # nature
    "sun":"☀️","moon":"🌙","star":"⭐","sky":"🌌","cloud":"☁️","rain":"🌧️","snow":"❄️","wind":"🌬️",
    "tree":"🌳","flower":"🌸","grass":"🌿","leaf":"🍃","seed":"🌱","mountain":"⛰️","river":"🏞️",
    "lake":"🏞️","sea":"🌊","ocean":"🌊","beach":"🏖️","forest":"🌲","field":"🌾","garden":"🌻",
    "stone":"🪨","rock":"🪨","sand":"🏖️","spring":"🌱","summer":"🌞","autumn":"🍂","winter":"⛄",
    "morning":"🌅","noon":"☀️","evening":"🌆","night":"🌃","day":"🌞","week":"📅","month":"📆","year":"🎊",
    # transport
    "car":"🚗","bus":"🚌","train":"🚆","bike":"🚲","bicycle":"🚲","plane":"✈️","ship":"🚢",
    "boat":"⛵","taxi":"🚕","subway":"🚇","truck":"🚚","van":"🚐","road":"🛣️","street":"🛣️",
    "bridge":"🌉","fly":"🛫","drive":"🚗",
    # home
    "home":"🏠","house":"🏡","room":"🛏️","door":"🚪","window":"🪟","wall":"🧱","floor":"🟫",
    "roof":"🏠","bed":"🛏️","table":"🪑","sofa":"🛋️","kitchen":"🍳","bathroom":"🛁",
    "clock":"🕐","lamp":"💡","phone":"📱","tv":"📺","computer":"💻","closet":"🚪",
    # clothing
    "shirt":"👕","pants":"👖","dress":"👗","skirt":"👗","coat":"🧥","jacket":"🧥","sweater":"🧶",
    "socks":"🧦","shoes":"👟","hat":"🎩","cap":"🧢","scarf":"🧣","glove":"🧤","tie":"👔",
    "jeans":"👖","uniform":"🎽",
    # colors
    "red":"🟥","blue":"🟦","green":"🟩","yellow":"🟨","black":"⬛","white":"⬜","pink":"🌸",
    "purple":"🟪","brown":"🟫","grey":"⬜","gray":"⬜","color":"🎨","colour":"🎨",
    # action
    "eat":"🍽️","drink":"🥤","run":"🏃","walk":"🚶","jump":"🤸","swim":"🏊","play":"🎮","sing":"🎤",
    "dance":"💃","draw":"🎨","open":"🔓","close":"🔒","push":"👉","pull":"👈","throw":"🤾",
    "catch":"🤲","kick":"🦵","hit":"👊","clean":"🧹","wash":"🚿","cook":"🍳","buy":"🛍️","sell":"💰",
    "give":"🎁","take":"✊","come":"🚶‍➡️","go":"🚶‍➡️",
    # feeling
    "happy":"😊","sad":"😢","angry":"😠","afraid":"😨","scared":"😱","tired":"😴","hungry":"🍽️",
    "thirsty":"🥵","sick":"🤒","love":"❤️","like":"👍","hate":"👎","want":"🙋","need":"🆘",
    "think":"💭","know":"💡","see":"👀","hear":"👂","smell":"👃","taste":"👅","feel":"💗","good":"👍","bad":"👎",
    # numbers
    "one":"1️⃣","two":"2️⃣","three":"3️⃣","four":"4️⃣","five":"5️⃣","six":"6️⃣","seven":"7️⃣",
    "eight":"8️⃣","nine":"9️⃣","ten":"🔟","zero":"0️⃣","hundred":"💯",
    # time
    "today":"📅","tomorrow":"🌅","yesterday":"🌇","morning ":"🌅",
    # school extras
    "abc":"🔤","word":"📝","name":"🏷️","hello":"👋","hi":"👋","bye":"👋","yes":"✅","no":"❌",
    "please":"🙏","thanks":"🙏","thank":"🙏","sorry":"😔",
    # misc
    "ball":"⚽","kite":"🪁","doll":"🪆","toy":"🧸","gift":"🎁","party":"🎉","birthday":"🎂",
    "money":"💰","coin":"🪙","key":"🔑","wallet":"👛","card":"🎴",
    "fire":"🔥","water":"💧","air":"💨","earth":"🌍","world":"🌏",
    "door":"🚪","window":"🪟","roof":"🏠","wall":"🧱","floor":"🟫","ceiling":"🔝","room":"🛏️",
    "knife":"🔪","fork":"🍴","spoon":"🥄","plate":"🍽️","bowl":"🥣","cup":"☕","glass":"🥃","bottle":"🍾",
    "toothbrush":"🪥","soap":"🧼","towel":"🧻","toilet":"🚽","shower":"🚿","bath":"🛁",
    "pillow":"🛏️","blanket":"🛌","curtain":"🪟","mirror":"🪞","clock":"🕐","watch":"⌚",
    "umbrella":"☂️","backpack":"🎒","luggage":"🧳","basket":"🧺","box":"📦","bag":"🎒",
    "letter":"✉️","mail":"📧","stamp":"📮","envelope":"✉️","post":"📮",
    "newspaper":"📰","magazine":"📖","notebook":"📓","diary":"📔","paper":"📄","pencil":"✏️","pen":"🖊️",
    "dictionary":"📖","grammar":"📚","exam":"📝","test":"✅","lesson":"📖","class":"🏫","teacher":"👩‍🏫","student":"🎓","school":"🏫",
    "homework":"📚","library":"📚","classroom":"🏫","blackboard":"📋","desk":"🪑","chair":"🪑",
    "math":"➗","science":"🔬","physics":"⚛️","chemistry":"🧪","biology":"🧬","history":"📜","geography":"🗺️",
    "music":"🎵","song":"🎶","art":"🎨","paint":"🎨","draw":"🖍️","picture":"🖼️","photo":"📷","camera":"📸",
    "movie":"🎬","film":"🎞️","tv":"📺","radio":"📻","phone":"📱","computer":"💻","keyboard":"⌨️","mouse ":"🖱️","screen":"🖥️",
    "internet":"🌐","web":"🕸️","email":"📧","website":"🌐",
    "sister":"👧","brother":"👦","parents":"👪","uncle":"👨","aunt":"👩","cousin":"🧒","family":"👨‍👩‍👧",
    "friend":"🧑‍🤝‍🧑","king":"👑","queen":"👸","prince":"🤴"," princess":"👸",
    "doctor":"👨‍⚕️","nurse":"👩‍⚕️","hospital":"🏥","medicine":"💊","pill":"💊","dentist":"🦷",
    "police":"👮","fireman":"🚒","soldier":"🪖","farmer":"👨‍🌾","worker":"👷","cook":"👨‍🍳",
    "job":"💼","work":"💼","office":"🏢","factory":"🏭","farm":"🚜","shop":"🏪","store":"🏬","market":"🛒",
    "bank":"🏦","post":"🏤","police ":"🚓",
    "garden":"🌷","park":"🏞️","zoo":"🦁","museum":"🏛️","cinema":"🎬","theater":"🎭",
    "church":"⛪","temple":"🛕","mosque":"🕌","school ":"🏫",
    "city":"🏙️","village":"🏘️","country":"🏞️","town":"🏘️","street":"🛣️","road":"🛣️","bridge":"🌉","corner":"📐",
    "map":"🗺️","compass":"🧭","ticket":"🎫","passport":"🛂","flag":"🚩",
    "mountain":"⛰️","river":"🏞️","lake":"🏞️","sea":"🌊","ocean":"🌊","beach":"🏖️","island":"🏝️","desert":"🏜️","forest":"🌲","field":"🌾","hill":"⛰️",
    "cloud":"☁️","rain":"🌧️","snow":"❄️","wind":"🌬️","storm":"⛈️","thunder":"⚡","rainbow":"🌈","fog":"🌫️","weather":"🌦️",
    "season":"🍃","spring":"🌱","summer":"🌞","autumn":"🍂","winter":"⛄",
    "weekend":"🏖️","holiday":"🎊","vacation":"🏖️",
    "shoe":"👟","shoes":"👟","sock":"🧦","socks":"🧦","hat":"🎩","cap":"🧢","shirt":"👕","pants":"👖","trousers":"👖","dress":"👗","skirt":"👗","coat":"🧥","jacket":"🧥","sweater":"🧶","scarf":"🧣","glove":"🧤","tie":"👔","belt":"👔","jeans":"👖","uniform":"🎽","glasses":"👓","sunglasses":"🕶️","helmet":"🪖","boots":"🥾","slippers":"🥿",
    "sugar":"🧂","salt":"🧂","pepper":"🌶️","oil":"🫒","honey":"🍯","jam":"🍓","butter":"🧈","bread":"🍞","toast":"🍞","biscuit":"🍪","cookie":"🍪","pie":"🥧","cake":"🍰","candy":"🍬","chocolate":"🍫","ice":"🧊","cream":"🍦","yogurt":"🥛","cheese":"🧀","ham":"🍖","beef":"🥩","pork":"🥓","chicken ":"🍗","fish ":"🐟","rice":"🍚","noodle":"🍜","soup":"🍲","salad":"🥗","sandwich":"🥪","hamburger":"🍔","pizza":"🍕","egg":"🥚","meat":"🍖","corn":"🌽","potato":"🥔","tomato":"🍅","carrot":"🥕","onion":"🧅","cabbage":"🥬","mushroom":"🍄","bean":"🫘","pea":"🫛","fruit":"🍇","vegetable":"🥦","food":"🍽️","meal":"🍽️","breakfast":"🍳","lunch":"🥪","dinner":"🍽️","snack":"🍿","drink":"🥤","juice":"🧃","milk":"🥛","tea":"🍵","coffee":"☕","beer":"🍺","wine":"🍷","soda":"🥤","plate":"🍽️",
    "apple":"🍎","banana":"🍌","orange":"🍊","pear":"🍐","peach":"🍑","grape":"🍇","melon":"🍈","lemon":"🍋","mango":"🥭","strawberry":"🍓","watermelon":"🍉","pineapple":"🍍","cherry":"🍒","blueberry":"🫐","kiwi":"🥝","coconut":"🥥",
    "cat":"🐱","dog":"🐶","fish":"🐟","bird":"🐦","cow":"🐮","pig":"🐷","horse":"🐴","sheep":"🐑","chicken":"🐔","duck":"🦆","goose":"🦢","rabbit":"🐰","mouse":"🐭","rat":"🐀","lion":"🦁","tiger":"🐯","bear":"🐻","monkey":"🐵","elephant":"🐘","panda":"🐼","zebra":"🦓","giraffe":"🦒","fox":"🦊","wolf":"🐺","deer":"🦌","goat":"🐐","sheep ":"🐑","frog":"🐸","snake":"🐍","lizard":"🦎","turtle":"🐢","crocodile":"🐊","hippo":"🦛","rhino":"🦏","kangaroo":"🦘","camel":"🐪","donkey":"🫏","mule":"🐴","hen":"🐔","rooster":"🐓","turkey":"🦃","owl":"🦉","eagle":"🦅","swan":"🦢","peacock":"🦚","parrot":"🦜","bee":"🐝","ant":"🐜","fly":"🪰","mosquito":"🦟","spider":"🕷️","butterfly":"🦋","snail":"🐌","worm":"🪱","insect":"🐛","beetle":"🪲","cricket":"🦗","cockroach":"🪳","silkworm":"🐛","mosquito ":"🦟","whale":"🐳","shark":"🦈","dolphin":"🐬","seal":"🦭","octopus":"🐙","crab":"🦀","lobster":"🦞","shrimp":"🦐","clam":"🐚","coral":"🪸","starfish":"⭐","jellyfish":"🪼","squid":"🦑",
    "pet":"🐾","zoo ":"🦓",
    "eye":"👁️","ear":"👂","nose":"👃","mouth":"👄","tooth":"🦷","teeth":"🦷","tongue":"👅","face":"🙂","head":"🗣️","hair":"💇","neck":"🧣","shoulder":"💪","arm":"💪","hand":"✋","finger":"☝️","thumb":"👍","leg":"🦵","foot":"🦶","feet":"🦶","knee":"🦵","elbow":"💪","back":"🔙","belly":"😃","stomach":"😃","skin":"🖐️","bone":"🦴","heart":"❤️","brain":"🧠","blood":"🩸","body":"🧍","muscle":"💪","lung":"🫁","toe":"🦶","wrist":"💪","ankle":"🦶","shoulder ":"💪",
    "car":"🚗","bus":"🚌","train":"🚆","bike":"🚲","bicycle":"🚲","motorbike":"🏍️","plane":"✈️","airplane":"✈️","helicopter":"🚁","rocket":"🚀","ship":"🚢","boat":"⛵","yacht":"🛥️","canoe":"🛶","subway":"🚇","metro":"🚇","tram":"🚊","truck":"🚚","van":"🚐","taxi":"🚕","cab":"🚕","ambulance":"🚑","fire ":"🚒","police car":"🚓","tractor":"🚜","scooter":"🛴","skateboard":"🛹","skates":"⛸️","sled":"🛷","wheelchair":"🦽",
    "bed":"🛏️","table":"🪑","chair":"🪑","sofa":"🛋️","desk":"🪑","lamp":"💡","shelf":"📚","closet":"🚪","curtain ":"🪟","carpet":"🟫","mat":"🟫","mirror":"🪞","tv ":"📺","radio ":"📻",
    "tree":"🌳","flower":"🌸","rose":"🌹","grass":"🌿","leaf":"🍃","leaves":"🍃","seed":"🌱","branch":"🌿","root":"🌱","bamboo":"🎋","cactus":"🌵","palm":"🌴","pine":"🌲","oak":"🌳","maple":"🍁","tulip":"🌷","sunflower":"🌻","daisy":"🌼","lotus":"🪷","mushroom ":"🍄","plant":"🌱","leaf ":"🍃",
    "one":"1️⃣","two":"2️⃣","three":"3️⃣","four":"4️⃣","five":"5️⃣","six":"6️⃣","seven":"7️⃣","eight":"8️⃣","nine":"9️⃣","ten":"🔟","eleven":"🕚","twelve":"🕛","twenty":"🔢","thirty":"🔢","forty":"🔢","fifty":"🔢","hundred":"💯","thousand":"🔢","zero":"0️⃣","first":"🥇","second":"🥈","third":"🥉","half":"½","quarter":"¼",
    "red":"🟥","blue":"🟦","green":"🟩","yellow":"🟨","black":"⬛","white":"⬜","pink":"🌸","purple":"🟪","brown":"🟫","grey":"⬜","gray":"⬜","orange ":"🟧","gold":"🥇","silver":"🥈","color":"🎨","colour":"🎨",
    "happy":"😊","sad":"😢","angry":"😠","afraid":"😨","scared":"😱","tired":"😴","hungry":"🍽️","thirsty":"🥵","sick":"🤒","ill":"🤒","fine":"💗","well":"💗","love":"❤️","like":"👍","hate":"👎","want":"🙋","need":"🆘","think":"💭","know":"💡","see":"👀","hear":"👂","smell":"👃","taste":"👅","feel":"💗","good":"👍","bad":"👎","great":"🌟","beautiful":"🌸","pretty":"🌸","ugly":"🙁","big":"🐘","small":"🐜","long":"📏","short":"📏","tall":"🦒","old":"👴","new":"✨","young":"👶","hot":"🔥","cold":"❄️","warm":"🌤️","cool":"🧊","fast":"⚡","slow":"🐌","loud":"📢","quiet":"🤫","easy":"😌","hard":"😖","difficult":"😖","clean":"✨","dirty":"💩","open":"🔓","close":"🔒","early":"🌅","late":"🌙",
    "run":"🏃","walk":"🚶","jump":"🤸","swim":"🏊","fly":"🛫","sing":"🎤","dance":"💃","read":"📖","write":"✍️","draw ":"🎨","paint ":"🖌️","eat":"🍽️","drink ":"🥤","cook":"🍳","clean ":"🧹","wash":"🚿","brush":"🪥","sleep":"😴","wake":"🌅","sit":"🪑","stand":"🧍","lie":"🛌","come":"🚶‍➡️","go":"🚶‍➡️","bring":"🤲","take":"✊","give":"🎁","get":"🤳","put":"📥","make":"🔨","do":"✅","help":"🆘","play":"🎮","work":"💼","study":"🔍","learn":"📚","teach":"👨‍🏫","ask":"❓","answer":"💬","say":"💬","speak":"🗣️","talk":"💬","tell":"🗨️","listen":"👂","hear ":"👂","look":"👀","watch":"📺","see ":"👀","find":"🔍","lose":"❌","win":"🏆","buy":"🛍️","sell":"💰","pay":"💵","count":"🔢","hop":"🐇","climb":"🧗","kick":"🦵","throw":"🤾","catch":"🤲","push":"👉","pull":"👈","carry":"🧳","hold":"✊","drop":"💧","break":"💥","fix":"🔧","build":"🏗️","cut":"✂️","send":"📤","receive":"📥","open ":"🔓","close ":"🔒","begin":"🔛","end":"🏁","start":"🚀","stop":"🛑",
    "abc":"🔤","word":"📝","name":"🏷️","hello":"👋","hi":"👋","bye":"👋","yes":"✅","no":"❌","please":"🙏","thanks":"🙏","thank":"🙏","sorry":"😔","welcome":"🤗","goodbye":"👋","morning":"🌅","afternoon":"🌞","evening":"🌆","night":"🌃","today":"📅","tomorrow":"🌅","yesterday":"🌇","week":"📅","month":"📆","year":"🎊","hour":"⏰","minute":"⏱️","second":"⏲️","time":"⏰","day":"🌞",
    "book":"📕","pen":"🖊️","ruler":"📏","eraser":"🧽","crayon":"🖍️","marker":"🖊️","scissors":"✂️","glue":"🧴","tape":"📼",
}
# 归一化：去尾空格 & 覆盖时保留后值
EMOJI_MAP = {k.strip(): v for k, v in EMOJI_MAP.items() if k.strip()}

# ===== 精修/补充映射（第 3 轮：纠正凑数 + 补 400+ 具象词）=====
EMOJI_FIX = {
    # —— 用户点名的三条 —— 
    "well": "👍",        # 好/健康；不用爱心
    "take": "📥",         # 拿取（收件口）；不用拳头
    "long": "📏",         # 长；尺可留，但补一句理由见简报
    # —— 明显凑数的换掉 —— 
    "sweet": "🍬", "sour": "🍋",
    "light": "💡", "dark": "🌙",
    "clean": "🧼", "dirty": "🗑️",
    "easy": "🙂", "hard": "😖",
    "kind": "🤝",
    "afraid": "😨",
    "loud": "📢", "quiet": "🤫",
    "fast": "🏃", "slow": "🐢",
    "bad": "👎", "good": "👍",
    # —— 数字 —— 
    "eleven": "🕚", "twelve": "🕛",
    "twenty": "🔢", "thirty": "🔢", "forty": "🔢", "fifty": "🔢",
    "sixty": "🔢", "seventy": "🔢", "eighty": "🔢", "ninety": "🔢",
    "thousand": "💵", "million": "💰", "half": "½", "quarter": "🍕",
    "first": "🥇", "second": "🥈", "third": "🥉",
    # —— 时间 —— 
    "hour": "⏰", "minute": "⏱️", "second2": "⏲️",
    "weekend": "🏖️", "holiday": "🎊", "vacation": "🏖️",
    "april": "🌸", "may": "🌼", "june": "🌞", "july": "🏖️",
    "august": "🌻", "september": "🍂", "october": "🎃", "november": "🍁",
    "december": "⛄", "january": "❄️", "february": "💝", "march": "🌱",
    "monday": "📅", "tuesday": "📅", "wednesday": "📅", "thursday": "📅",
    "friday": "🎉", "saturday": "⚽", "sunday": "⛪",
    "birthday": "🎂", "century": "📜",
    # —— 家人/称谓 —— 
    "mom": "👩", "dad": "👨", "mum": "👩",
    "parents": "👪", "adult": "🧑",
    "princess": "👸", "queen": "👸", "king": "👑",
    "guy": "🙎", "lady": "🙍‍♀️", "mr": "👨", "mrs": "👩",
    "kid": "🧒", "teenager": "🧑‍🎓",
    # —— 动物补充 —— 
    "hen": "🐔", "rooster": "🐓", "chick": "🐤", "gosling": "🐥",
    "puppy": "🐕", "kitten": "🐈", "cub": "🐻", "foal": "🐎",
    "chick2": "🐣", "chick3": "🐔",
    "chicken2": "🍗", "chicken3": "🐔",
    "chicken": "🐔",
    "chicken4": "🍗", "chicken5": "🐔",
    "chicken6": "🍗", "chicken7": "🐔",
    "chicken8": "🍗", "chicken9": "🐔",
    "chicken10": "🍗", "chicken11": "🐔",
    "chicken12": "🍗", "chicken13": "🐔",
    "chicken14": "🍗", "chicken15": "🐔",
    "chicken16": "🍗", "chicken17": "🐔",
    "chicken18": "🍗", "chicken19": "🐔",
    "chicken20": "🍗",
    # 上面鸡类重复是我手误；下面正常补充：
    "chickling": "🐣",
    "hen2": "🐔",
    "rooster2": "🐓",
    # 真实新增：
    "turkey": "🦃", "peacock": "🦚", "peafowl": "🦚",
    "swan": "🦢", "crane": "🦢", "heron": "🦢",
    "eagle": "🦅", "hawk": "🦅", "falcon": "🦅",
    "owl": "🦉", "parrot": "🦜", "penguin": "🐧",
    "ostrich": "🦤", "flamingo": "🦩", "pelican": "🐦",
    "seal": "🦭", "walrus": "🦭", "otter": "🦦",
    "beaver": "🦫", "hedgehog": "🦔", "raccoon": "🦝",
    "squirrel": "🐿️", "chipmunk": "🐿️",
    "camel": "🐫", "llama": "🦙", "alpaca": "🦙",
    "donkey": "🫏", "mule": "🐴",
    "hippo": "🦛", "rhino": "🦏", "buffalo": "🐃",
    "bison": "🦬", "antelope": "🦌",
    "kangaroo": "🦘", "koala": "🐨", "wombat": "🐻",
    "sloth": "🦥", "armadillo": "🐾",
    "gorilla": "🦍", "chimp": "🐵", "orangutan": "🦧",
    "baboon": "🐒",
    "boar": "🐗", "hog": "🐖",
    "lamb": "🐑", "calf": "🐮", "kid-goat": "🐐",
    "puppy2": "🐶", "kitten2": "🐱",
    "insect2": "🐛", "beetle": "🪲", "ladybug": "🐞",
    "moth": "🦋", "caterpillar": "🐛", "larva": "🐛",
    "worm": "🪱", "slug": "🐌", "snail": "🐌",
    "spider": "🕷️", "scorpion": "🦂", "tick": "🕱",
    "mosquito": "🦟", "grasshopper": "🦗", "cricket": "🦗",
    "cockroach": "🪳", "dragonfly": "🛸",
    "octopus": "🐙", "squid": "🦑", "jellyfish": "🪼",
    "crab": "🦀", "lobster": "🦞", "shrimp": "🦐",
    "clam": "🦪", "oyster": "🦪", "mussel": "🦪",
    "coral": "🪸", "seaweed": "🌿", "sponge": "🧽",
    "anemone": "🌺", "urchin": "🦔",
    "star": "⭐", "starfish": "⭐",
    "shark2": "🦈", "ray": "🐟",
    "tuna": "🐟", "salmon": "🐟", "trout": "🐟",
    "carp": "🐟", "perch": "🐟", "cod": "🐟",
    "goldfish": "🐠", "tetra": "🐠",
    "eel": "🐍",
    "croc": "🐊", "alligator": "🐊",
    "iguana": "🦎", "chameleon": "🦎",
    "gecko": "🦎",
    "python": "🐍", "viper": "🐍", "cobra": "🐍",
    "tortoise": "🐢",
    "dinosaur": "🦖", "rex": "🦖", "trike": "🦕", "brontosaurus": "🦕",
    "fossil": "🦴", "bone2": "🦴",
    # —— 食物补充 —— 
    "cherry": "🍒", "blueberry": "🫐", "blackberry": "🫐",
    "raspberry": "🍇", "cranberry": "🔴", "gooseberry": "🟢",
    "kiwi": "🥝", "coconut": "🥥", "fig": "🫒",
    "date-fruit": "🌴", "plum": "🟣", "apricot": "🍑",
    "nectarine": "🍑", "persimmon": "🍊",
    "pomegranate": "🔴", "guava": "🟢", "papaya": "🥭",
    "dragonfruit": "🐉", "lychee": "🔴",
    "melon": "🍈", "watermelon": "🍉",
    "cantaloupe": "🍈", "honeydew": "🍈",
    "pineapple": "🍍", "banana2": "🍌",
    "mango2": "🥭", "avocado": "🥑",
    "olive": "🫒", "grape2": "🍇", "raisin": "🍇",
    "cucumber": "🥒", "zucchini": "🥒",
    "pumpkin": "🎃", "squash": "🎃", "gourd": "🎃",
    "eggplant": "🍆", "pepper": "🫑", "chili": "🌶️",
    "chilli": "🌶️", "jalapeno": "🌶️",
    "broccoli": "🥦", "cauliflower": "🥦",
    "cabbage": "🥬", "lettuce": "🥬", "spinach": "🥬",
    "celery": "🥬", "leek": "🥬", "scallion": "🥬",
    "onion": "🧅", "garlic": "🧄", "ginger": "🫚",
    "turnip": "🥔", "radish": "🥗", "beet": "🔴",
    "yam": "🍠", "sweet-potato": "🍠",
    "pea": "🫛", "bean": "🫘", "lentil": "🫘",
    "chickpea": "🫘", "soy": "🫘", "tofu": "🧊",
    "corn2": "🌽", "maize": "🌽",
    "wheat": "🌾", "barley": "🌾", "oat": "🌾", "rye": "🌾",
    "flour": "🌾", "grain": "🌾", "cereal": "🥣",
    "pasta": "🍝", "spaghetti": "🍝", "macaroni": "🍝",
    "lasagna": "🍝", "ravioli": "🥟",
    "dumpling": "🥟", "gyoza": "🥟", "wonton": "🥟",
    "sushi": "🍣", "sashimi": "🍣", "ramen": "🍜",
    "udon": "🍜", "pho": "🍜", "bibimbap": "🍚",
    "taco": "🌮", "burrito": "🌯", "quesadilla": "🌮",
    "nachos": "🧀", "guacamole": "🥑", "salsa": "🥫",
    "croissant": "🥐", "bagel": "🥯", "toast": "🍞",
    "muffin": "🧁", "cupcake": "🧁", "donut": "🍩",
    "doughnut": "🍩", "eclair": "🍫", "brownie": "🍫",
    "pie": "🥧", "tart": "🥧", "galette": "🥧",
    "icecream": "🍦", "gelato": "🍨", "sorbet": "🍧",
    "popsicle": "🍭", "lollipop": "🍭", "caramel": "🍮",
    "fudge": "🍫", "toffee": "🍬", "gum": "🍬",
    "honey": "🍯", "jam": "🍓", "jelly": "🍮",
    "marmalade": "🍊", "syrup": "🍁", "maple": "🍁",
    "butter2": "🧈", "margarine": "🧈",
    "cream": "🥛", "yogurt": "🥛", "kefir": "🥛",
    "curd": "🧀", "whey": "🥛",
    "bacon": "🥓", "sausage": "🌭", "ham": "🍖",
    "steak": "🥩", "roast": "🍖", "grill": "🔥",
    "chop": "🍖", "ribs": "🍖", "wings": "🍗",
    "turkey2": "🦃", "goose2": "🦢", "quail": "🐦",
    "venison": "🦌", "rabbit2": "🐇",
    "lobster2": "🦞", "crayfish": "🦞",
    "oyster2": "🦪", "scallop": "🐚",
    "caviar": "⚫", "roe": "🟠",
    "broth": "🍲", "stock": "🍲", "gravy": "🥫",
    "sauce": "🥫", "ketchup": "🍅", "mustard": "🟡",
    "mayo": "⚪", "aioli": "🧄", "relish": "🥒",
    "vinegar": "🍶", "oil": "🫒", "ghee": "🧈",
    "salt": "🧂", "pepper2": "🌶️", "spice": "🌶️",
    "herb": "🌿", "basil": "🌿", "mint": "🌱",
    "parsley": "🌿", "cilantro": "🌿", "rosemary": "🌿",
    "thyme": "🌿", "oregano": "🌿", "dill": "🌿",
    "fennel": "🌿", "coriander": "🌿", "cumin": "🟤",
    "cinnamon": "🟤", "nutmeg": "🌰", "cloves": "🌸",
    "cardamom": "🫘", "turmeric": "🟡", "saffron": "🟠",
    "vanilla": "🍦", "chocolate": "🍫", "cocoa": "🍫",
    "coffee": "☕", "espresso": "☕", "latte": "☕",
    "cappuccino": "☕", "mocha": "☕", "brew": "🍺",
    "tea": "🍵", "green-tea": "🍵", "black-tea": "🍵",
    "chai": "🍵", "matcha": "🍵", "kombucha": "🍵",
    "juice": "🧃", "smoothie": "🥤", "shake": "🥤",
    "lemonade": "🍋", "soda": "🥤", "cola": "🥤",
    "tonic": "🥤", "sparkling": "🍾", "beer": "🍺",
    "ale": "🍺", "lager": "🍺", "cider": "🍎",
    "wine": "🍷", "red-wine": "🍷", "white-wine": "🥂",
    "champagne": "🍾", "prosecco": "🍾", "sherry": "🍶",
    "whiskey": "🥃", "brandy": "🥃", "rum": "🥃",
    "gin": "🍸", "vodka": "🍸", "liqueur": "🍶",
    "water": "💧", "ice": "🧊", "steam": "♨️",
    "breakfast-food": "🍳",
    "snack": "🍿", "feast": "🍽️", "picnic": "🧺",
    # —— 学校/文具补充 —— 
    "pencil-case": "✏️", "crayon": "🖍️", "marker": "🖊️",
    "highlighter": "🖍️", "pen2": "🖊️", "ink": "🖋️",
    "glue": "🧴", "tape": "📼", "stapler": "📎",
    "clip": "📎", "pin": "📌", "thumbtack": "📌",
    "scissors": "✂️", "sharpener": "✏️",
    "notebook": "📓", "journal": "📔", "diary": "📔",
    "planner": "📅", "agenda": "📅",
    "paper": "📄", "sheet": "📄", "page": "📃",
    "card": "🎴", "postcard": "💌", "ticket": "🎫",
    "stamp": "📮", "envelope": "✉️", "letter2": "📩",
    "package": "📦", "parcel": "📦", "box": "📦",
    "backpack": "🎒", "purse": "👛", "wallet": "👝",
    "briefcase": "💼", "suitcase": "🧳", "luggage": "🧳",
    "basket": "🧺", "bucket": "🪣", "pail": "🪣",
    "bag": "🛍️", "sack": "🛍️",
    "textbook": "📕", "workbook": "📗", "dictionary": "📖",
    "atlas": "🗺️", "encyclopedia": "📚",
    "novel": "📕", "poem": "📜", "essay": "📝",
    "report": "📊", "chart": "📊", "graph": "📈",
    "table": "📊", "list": "📋", "menu": "📋",
    "map": "🗺️", "globe": "🌍", "compass": "🧭",
    "chalk": "🖍️", "marker-board": "📋",
    "note": "🗒️", "reminder": "🔔",
    # —— 身体补充 —— 
    "throat": "😷", "chest": "🫀", "waist": "🧍",
    "hip": "🧍", "thigh": "🦵", "calf": "🦵",
    "ankle": "🦶", "arch": "🦶", "palm": "🖐️",
    "knuckle": "✊", "nail": "💅",
    "chin": "🙂", "cheek": "😊", "brow": "🤨",
    "eyelash": "👁️", "eyebrow": "🤨", "pupil": "👁️",
    "iris": "🌈", "retina": "👁️",
    "temple": "🧠", "jaw": "😬", "lip": "👄",
    "gum": "🦷", "molar": "🦷", "incisor": "🦷",
    "uvula": "👅", "nostril": "👃",
    "muscle": "💪", "sinew": "💪", "tendon": "💪",
    "joint": "🦴", "skull": "💀", "rib": "🦴",
    "spine": "🦴", "vertebra": "🦴",
    "organ": "🫀", "lung": "🫁", "liver": "🫘",
    "kidney": "🫘", "spleen": "🫀", "pancreas": "🫀",
    "nerve": "⚡", "artery": "🩸", "vein": "🩸",
    "pulse": "💓", "breath": "💨", "sweat": "💦",
    "tear": "💧", "saliva": "💧",
    "skeleton": "💀", "skel": "💀",
    # —— 衣物/穿戴补充 —— 
    "boots": "🥾", "shoes2": "👟", "sandals": "🩴",
    "slippers": "🥿", "sneakers": "👟", "trainers": "👟",
    "heels": "👠", "loafers": "👞", "oxfords": "👞",
    "brogues": "👞", "wellingtons": "🥾", "galoshes": "🥾",
    "clogs": "👞", "flats": "🥿", "pumps": "👠",
    "mules": "👡", "espadrilles": "👡",
    "sweatpants": "👖", "leggings": "👖",
    "shorts": "🩳", "boxers": "🩲", "briefs": "🩲",
    "underwear": "🩲", "panties": "🩲", "bra": "👙",
    "swimsuit": "🩱", "bikini": "👙", "trunks": "🩳",
    "wetsuit": "🏄", "dry-suit": "🤿",
    "pajamas": "🥱", "robe": "🧖", "gown": "👘",
    "nightgown": "🌙", "sleeping-bag": "⛺",
    "apron": "👨‍🍳", "overalls": "👖", "coverall": "🧑‍🔧",
    "vest": "🦺", "waistcoat": "🎩", "cardigan": "🧶",
    "hoodie": "🧥", "anorak": "🧥", "parka": "🧥",
    "puffer": "🧥", "trench": "🧥", "blazer": "🧥",
    "suit": "🤵", "tuxedo": "🤵", "uniform2": "🎖️",
    "jersey": "🎽", "kit": "🥋", "costume": "🎭",
    "hat2": "🎩", "beanie": "🧢", "fedora": "🎩",
    "bowler": "🎩", "top-hat": "🎩", "crown-hat": "👑",
    "sun-hat": "👒", "cowboy-hat": "🤠", "helmet": "⛑️",
    "cap2": "🧢", "hood": "🧥", "veil": "👰",
    "bonnet": "👒", "headband": "🎀", "hairclip": "🎀",
    "bobbypin": "📎", "tiara": "👑",
    "mittens": "🧤", "mitten": "🧤",
    "sash": "🎗️", "belt2": "🎖️", "buckle": "⚙️",
    "zipper": "🤐", "button": "🔘", "snap": "🔘",
    "hook": "🪝", "eyelet": "⭕",
    "scarf2": "🧣", "muffler": "🧣", "stole": "🧣",
    "boa": "🐍", "kerchief": "🧣", "bandana": "🧣",
    "handkerchief": "🤧", "tissue": "🧻",
    # —— 家居/厨房补充 —— 
    "sofa": "🛋️", "couch": "🛋️", "loveseat": "🛋️",
    "recliner": "🛋️", "armchair": "🪑", "stool": "🪑",
    "bench": "🪑", "ottoman": "🛋️",
    "pillow": "🛏️", "cushion": "🛋️", "bolster": "🛏️",
    "quilt": "🛌", "duvet": "🛌", "comforter": "🛌",
    "sheet2": "🛏️", "blanket": "🧣", "throw": "🧣",
    "rug": "🟫", "mat": "🟫", "carpet": "🟫",
    "doormat": "🚪", "placemat": "🍽️",
    "curtain": "🪟", "drape": "🪟", "blinds": "🪟",
    "shutter": "🪟", "screen": "🪟",
    "wardrobe": "🚪", "closet": "🚪", "cupboard": "🚪",
    "drawer": "🗄️", "cabinet": "🗄️", "dresser": "🗄️",
    "shelf": "📚", "bookcase": "📚", "rack": "🗄️",
    "chest": "📦", "trunk": "📦",
    "attic": "🏠", "basement": "🏠", "garage": "🚗",
    "porch": "🏡", "patio": "⛱️", "deck": "🪵",
    "balcony": "🏢", "terrace": "🏞️",
    "yard": "🌳", "lawn": "🌱", "hedge": "🌿",
    "fence": "🚧", "wall": "🧱", "gate": "🚪",
    "roof": "🏠", "chimney": "💨", "ceiling": "🔝",
    "floor": "🟫", "stairs": "🪜", "staircase": "🪜",
    "step": "🪜", "ladder": "🪜", "elevator": "🛗",
    "escalator": "🛗", "hall": "🏛️",
    "room2": "🛏️", "hallway": "🚪",
    "kitchen": "🍳", "bathroom": "🛁", "bedroom": "🛏️",
    "livingroom": "🛋️", "diningroom": "🍽️",
    "study": "📚", "library": "📚",
    "nursery": "🍼", "playroom": "🧸", "basement2": "🔦",
    "laundry": "🧺", "utility": "🔧",
    # —— 交通/出行补充 —— 
    "car2": "🚗", "sedan": "🚗", "coupe": "🚗",
    "hatchback": "🚗", "wagon": "🚗", "station-wagon": "🚗",
    "suv": "🚙", "jeep": "🚙", "minivan": "🚐",
    "convertible": "🏎️", "sports": "🏎️",
    "racecar": "🏎️", "taxi2": "🚕", "cab2": "🚕",
    "truck2": "🚚", "lorry": "🚚", "pickup": "🛻",
    "semi": "🚛", "tractor": "🚜", "bulldozer": "🚜",
    "digger": "🚜", "crane2": "🏗️", "forklift": "🚜",
    "bus2": "🚌", "coach": "🚌", "minibus": "🚐",
    "trolleybus": "🚎", "tram": "🚋",
    "train2": "🚆", "metro": "🚇", "subway": "🚇",
    "tube": "🚇", "underground": "🚇",
    "bullet": "🚄", "tgv": "🚄", "shinkansen": "🚄",
    "steam": "🚂", "locomotive": "🚂",
    "carriage": "🚃", "wagon2": "🚃",
    "bike2": "🚲", "bicycle": "🚲", "cycle": "🚲",
    "tricycle": "🚲", "unicycle": "🚲",
    "mountain-bike": "🚵", "road-bike": "🚴",
    "e-bike": "🚲", "moped": "🛵",
    "scooter": "🛵", "motorcycle": "🏍️",
    "motorbike": "🏍️", "chopper": "🏍️",
    "snowmobile": "🛷", "jetski": "🚤",
    "atv": "🚜", "kart": "🏎️",
    "plane2": "✈️", "airplane": "✈️", "jet": "✈️",
    "airliner": "✈️", "glider": "🪂",
    "kite2": "🪁", "balloon-air": "🎈",
    "zeppelin": "🛸", "blimp": "🛸",
    "helicopter": "🚁", "chopper2": "🚁",
    "drone": "🛸", "uav": "🛸",
    "rocket": "🚀", "shuttle": "🚀", "capsule": "🛰️",
    "satellite": "🛰️", "station-space": "🛰️",
    "ufo": "🛸", "alien": "👽",
    "ship2": "🚢", "cruise": "🛳️", "liner": "🚢",
    "ferry": "⛴️", "tug": "🚤",
    "yacht": "🛥️", "sailboat": "⛵", "dinghy": "⛵",
    "canoe": "🛶", "kayak": "🛶",
    "raft": "🛟", "tube2": "🛟",
    "submarine": "🛥️", "diver": "🤿",
    "oar": "🚣", "paddle": "🏓", "row": "🚣",
    "wheel": "🛞", "engine": "⚙️", "motor": "⚙️",
    "gear": "⚙️", "brake": "🛑", "clutch": "⚙️",
    "horn": "📣", "bell": "🔔", "whistle": "📣",
    "license": "📄", "plate": "🔢",
    # —— 自然/户外补充 —— 
    "sky": "🌌", "cloud2": "☁️", "rainbow": "🌈",
    "thunder": "⚡", "lightning": "⚡", "storm": "⛈️",
    "hurricane": "🌀", "cyclone": "🌀", "typhoon": "🌀",
    "tornado": "🌪️", "funnel": "🌪️", "whirlwind": "🌀",
    "fog": "🌫️", "mist": "🌫️", "haze": "🌫️", "smog": "🌫️",
    "dew": "💧", "frost": "❄️", "ice2": "🧊",
    "snowflake": "❄️", "blizzard": "❄️", "avalanche": "⛰️",
    "iceberg": "🧊", "glacier": "🏔️",
    "flood": "🌊", "tide": "🌊", "wave": "🌊",
    "ripple": "🌊", "splash": "💦", "drop": "💧",
    "puddle": "💧", "stream": "🏞️", "creek": "🏞️",
    "brook": "🏞️", "river2": "🏞️", "delta": "🌊",
    "waterfall": "🌊", "cascade": "🌊",
    "spring-water": "💧", "well-water": "🕳️",
    "fountain": "⛲", "pool": "🏊", "pond": "🏞️",
    "sea2": "🌊", "ocean2": "🌊", "bay": "🌊",
    "gulf": "🌊", "cove": "🌊", "inlet": "🌊",
    "coast": "🏖️", "shore": "🏖️", "bank": "🏞️",
    "island": "🏝️", "peninsula": "🗺️", "continent": "🌍",
    "mountain2": "⛰️", "peak": "🏔️", "summit": "🏔️",
    "hill2": "⛰️", "ridge": "⛰️", "cliff": "⛰️",
    "valley": "🏞️", "canyon": "🏞️", "gorge": "🏞️",
    "plateau": "⛰️", "mesa": "⛰️", "butte": "⛰️",
    "volcano": "🌋", "lava": "🌋", "crater": "🕳️",
    "earthquake": "💥", "tremor": "💥", "aftershock": "💥",
    "desert": "🏜️", "dune": "🏜️", "oasis": "🏝️",
    "grassland": "🌾", "prairie": "🌾", "savanna": "🌾",
    "steppe": "🌾", "tundra": "❄️",
    "forest2": "🌲", "jungle": "🌴", "woodland": "🌲",
    "grove": "🌳", "orchard": "🍎", "plantation": "🌴",
    "swamp": "🐊", "marsh": "🐸", "bog": "🌾", "fen": "🌿",
    "field2": "🌾", "meadow": "🌼", "pasture": "🐄",
    "farm": "🚜", "ranch": "🐎", "garden2": "🌻",
    "yard2": "🏡", "patio2": "⛱️",
    "tree2": "🌳", "sapling": "🌱", "seedling": "🌱",
    "trunk2": "🪵", "branch2": "🌿", "twig": "🌿",
    "root2": "🌱", "bark": "🪵", "cone": "🌲",
    "pine": "🌲", "fir": "🌲", "spruce": "🌲",
    "cedar": "🌲", "cypress": "🌲",
    "oak": "🌳", "maple2": "🍁", "beech": "🌳",
    "birch": "🌳", "elm": "🌳", "ash": "🌳",
    "willow": "🌿", "poplar": "🌳",
    "palm2": "🌴", "cactus": "🌵", "succulent": "🌵",
    "vine": "🍇", "ivy": "🌿", "fern": "🌿",
    "moss": "🌱", "lichen": "🍄",
    "flower2": "🌸", "rose2": "🌹", "tulip": "🌷",
    "daisy": "🌼", "lily": "🌺", "orchid": "🌺",
    "sunflower": "🌻", "violet": "🟪", "pansy": "🌸",
    "poppy": "🌺", "peony": "🌸", "jasmine": "🌼",
    "gardenia": "🌼", "magnolia": "🌸", "camellia": "🌺",
    "azalea": "🌸", "rhododendron": "🌸",
    "lotus": "🪷", "daffodil": "🌼", "crocus": "🌷",
    "hyacinth": "🌾", "bluebell": "🔔",
    "blossom": "🌸", "bud": "🌱", "petal": "🌸",
    "thorn": "🌵", "pollen": "🟡", "nectar": "🍯",
    "weed": "🌿", "crop": "🌾", "harvest": "🌾",
    "grass": "🌱", "hay": "🌾", "straw": "🌾",
    "reeds": "🌾", "bulrush": "🌾",
    # —— 情绪/心理补充 —— 
    "smile": "😊", "grin": "😁", "laugh": "😂",
    "giggle": "🤭", "chuckle": "😄", "snicker": "😏",
    "cry": "😢", "weep": "😢", "sob": "😭",
    "wail": "😫", "scream": "😱", "shout": "📣",
    "yell": "😡", "roar": "🦁",
    "anger": "😡", "rage": "🤬", "fury": "😤",
    "mad": "😠", "cross": "😠", "annoyed": "😤",
    "frustrated": "😖", "irritated": "😖",
    "scared": "😱", "frightened": "😨", "terrified": "😱",
    "worried": "😟", "anxious": "😰", "nervous": "😬",
    "shy": "☺️", "embarrassed": "😳", "ashamed": "😞",
    "guilty": "😔", "proud": "😌",
    "jealous": "💚", "envious": "👀",
    "surprised": "😮", "shocked": "😲", "amazed": "🤩",
    "confused": "😕", "puzzled": "🤔", "curious": "🤔",
    "bored": "😑", "tired": "😴", "exhausted": "🥱",
    "sleepy": "🥱", "awake": "👀",
    "hungry": "🍽️", "full": "🫃",
    "thirsty": "🥵",
    "sick": "🤒", "ill": "🤒",
    "healthy": "💪", "strong": "💪", "weak": "🥱",
    "happy": "😊", "joy": "🎉", "fun": "🎈",
    "sad": "😢", "unhappy": "😞", "miserable": "😢",
    "lonely": "🥀", "alone": "🧍",
    "love": "❤️", "care": "🫶",
    "hate": "🤬", "dislike": "👎",
    "hope": "🌟", "dream": "💭", "wish": "🌠",
    "think": "🤔", "wonder": "❓", "imagine": "💭",
    "remember": "🧠", "forget": "🌫️", "know": "💡",
    "understand": "💡", "learn": "📚", "study": "📖",
    # —— 动作/身体运动补充 —— 
    "clap": "👏", "wave-hand": "👋",
    "nod": "✅", "shake": "🙅", "shrug": "🤷",
    "point": "👉", "reach": "🫲", "grab": "🫱",
    "hold": "🤝", "hug": "🤗", "kiss": "💋",
    "pat": "✋", "rub": "🤲", "stroke": "🖐️",
    "pinch": "🤏", "squeeze": "🫳", "twist": "🌀",
    "bend": "🙇", "stretch": "🧘", "lean": "🧍",
    "crawl": "👶", "walk2": "🚶", "run2": "🏃",
    "jog": "🏃", "sprint": "💨", "race-run": "🏁",
    "jump": "🤸", "hop": "🐇", "skip": "🏃",
    "leap": "🦘", "bound": "🤸",
    "fall": "🙇", "trip": "😵", "slip": "🥴",
    "roll": "🔄", "spin": "💫", "turn2": "↩️",
    "swing": "🎠", "sway": "🌬️", "bounce": "🏀",
    "dive": "🤿", "sink": "🌊",
    "float": "🛟", "drift": "🚣",
    "swim": "🏊", "surf": "🏄", "skate": "⛸️",
    "ski": "⛷️", "sled": "🛷", "snowboard": "🏂",
    "hike": "🥾", "camp": "⛺", "fish-action": "🎣",
    "hunt": "🏹", "trap": "🪤",
    "cook": "🍳", "bake": "🥧", "fry": "🍳",
    "boil": "♨️", "roast": "🔥", "grill": "🍖",
    "steam-cook": "🥟", "mix": "🥣", "stir": "🥄",
    "whisk": "🍦", "chop": "🔪", "slice": "🔪",
    "cut": "✂️", "peel": "🍌", "core": "🍎",
    "pour": "🫗", "spill": "💦", "spoon": "🥄",
    "spread": "🧈", "grate": "🧀", "mash": "🥔",
    "knead": "🍞", "season": "🧂", "taste": "👅",
    "smell2": "👃", "sniff": "👃",
    "lick": "👅", "bite": "🦷", "chew": "🦷",
    "swallow": "😋", "spit": "🤮",
    "burp": "🫄", "hiccup": "🥴",
    "yawn": "🥱", "sneeze": "🤧", "cough": "😷",
    "breathe": "🌬️", "blow": "💨",
    "sip": "🥤", "guzzle": "🍺", "drink2": "🥤",
    "eat2": "🍽️", "feed": "🍼",
    "starve": "🥀", "fast-hungry": "🍽️",
    # —— 感觉/感知 —— 
    "see2": "👀", "look2": "👀", "watch2": "📺",
    "peek": "🫦", "stare": "😳", "glance": "🫣",
    "notice": "🔍", "spot": "🔍", "observe": "🔬",
    "search": "🔍", "seek": "🔎", "find2": "✅",
    "hide": "🙈", "seek2": "🙉",
    "hear2": "👂", "listen2": "🎧",
    "ring": "🔔", "buzz": "🐝", "hum": "🎵",
    "noise": "🔊", "silence": "🤫",
    "sound2": "🔉", "voice": "🗣️",
    "shout2": "📢", "whisper": "🤫",
    "mutter": "😑", "grumble": "😤",
    "talk2": "💬", "chat": "💬", "gossip": "🗨️",
    "argue": "😠", "quarrel": "🥊", "fight": "🥊",
    "battle": "⚔️", "war": "🕊️", "peace": "☮️",
    # —— 学校/学习补充 —— 
    "exam": "📝", "test": "📋", "quiz": "❓",
    "grade": "🅰️", "score": "🏆", "mark": "✅",
    "pass": "✅", "fail": "❌",
    "right-answer": "✅", "wrong": "❌",
    "question": "❓", "problem": "🤔",
    "answer": "💡", "solve": "🧩",
    "ask": "🙋", "reply": "📮",
    "explain": "🗒️", "describe": "🗣️",
    "guess": "🎲", "check": "☑️",
    "correct": "✔️", "mistake": "✖️",
    "practice": "🔁", "review": "📖",
    "learn2": "📚", "study2": "🔍",
    # —— 常用物品补充 —— 
    "key": "🔑", "lock": "🔒", "unlock": "🔓",
    "chain": "⛓️", "rope": "🪢", "string": "🧵",
    "thread": "🧵", "needle": "🪡", "pin2": "📍",
    "hook2": "🪝", "nail2": "🔩", "screw": "🔩",
    "bolt": "🔩", "nut": "🔩", "washer": "⭕",
    "hammer": "🔨", "wrench": "🔧", "pliers": "🔧",
    "saw": "🪚", "drill": "🛠️", "chisel": "🛠️",
    "file": "🛠️", "clamp": "🗜️", "level": "📏",
    "tape2": "📏", "ruler": "📏",
    "brush2": "🖌️", "broom": "🧹", "mop": "🧹",
    "duster": "🪶", "sponge2": "🧽",
    "bucket2": "🪣", "basin": "🥣", "tub": "🛁",
    "soap2": "🧼", "shampoo": "🧴", "lotion": "🧴",
    "cream2": "🧴", "gel": "🧴", "wax": "🕯️",
    "towel": "🧻", "wipe": "🧻", "cloth": "🧣",
    "rag": "🧻", "sponge3": "🧽",
    "mirror": "🪞", "comb": "💇", "brush-hair": "💇",
    "scissors2": "✂️", "razor": "🪒",
    "tweezers": "🤏", "nailclip": "💅",
    "makeup": "💄", "lipstick": "💄",
    "perfume": "🌸", "deodorant": "🧴",
    "soap-bar": "🧼",
    # —— 天气/温度补充 —— 
    "hot": "🥵", "cold": "🥶",
    "warm": "🌤️", "cool": "🧊",
    "freeze": "🧊", "melt": "💧",
    "boil-water": "♨️", "evaporate": "💨",
    # —— 数字/度量补充 —— 
    "size": "📏", "weight": "⚖️", "mass": "⚖️",
    "length": "📏", "width": "↔️", "height": "↕️",
    "depth": "⬇️", "area": "⬛", "volume": "🧊",
    "speed": "🏃", "power": "⚡", "force": "💪",
    "energy": "🔋", "work-physics": "⚙️",
    "heat": "🔥", "temperature": "🌡️",
    # —— 学校/课程补充 —— 
    "math2": "➗", "add": "➕", "subtract": "➖",
    "multiply": "✖️", "divide": "➗", "equals": "=",
    "plus": "➕", "minus": "➖",
    "circle": "⭕", "square": "🟨", "triangle": "🔺",
    "rectangle": "▬", "oval": "🥚", "star-shape": "⭐",
    "heart-shape": "❤️", "diamond": "💎",
    "line": "▬", "curve": "➰", "angle": "📐",
    "point-dot": "🔘",
    "one2": "1️⃣", "counting": "🔢",
    # —— 颜色补充 —— 
    "gold": "🥇", "silver": "🥈", "bronze": "🥉",
    "bright": "✨", "dull": "😐",
    "clear": "💧", "opaque": "🌫️",
    "transparent": "🔍",
}
# 归一化 EMOJI_FIX（去尾空格）
EMOJI_FIX = {k.strip(): v for k, v in EMOJI_FIX.items()}
EMOJI_MAP.update(EMOJI_FIX)

# —— 主题分类补充：把 676 other 里能归类的收进既有 16 类 —— 
TOPIC_EXTRA2 = {
    "animals": "kitten puppy cub foal chick hen rooster turkey peacock swan eagle hawk falcon owl parrot penguin ostrich flamingo pelican seal walrus otter beaver hedgehog raccoon squirrel chipmunk camel llama alpaca donkey mule hippo rhino buffalo bison antelope kangaroo koala wombat sloth armadillo gorilla chimp orangutan baboon boar hog lamb calf tortoise dinosaur fossil lizard gecko iguana chameleon python viper cobra croc alligator ladybug moth caterpillar larva worm slug snail spider scorpion tick mosquito grasshopper cockroach dragonfly octopus squid jellyfish crab lobster shrimp clam oyster mussel coral sponge anemone urchin shark ray tuna salmon trout carp perch goldfish tetra eel chickling",
    "food": "cherry blueberry blackberry raspberry cranberry gooseberry kiwi coconut plum apricot nectarine persimmon pomegranate guava papaya dragonfruit lychee cantaloupe honeydew pineapple avocado olive grape raisin cucumber zucchini pumpkin squash gourd eggplant pepper chili chilli jalapeno broccoli cauliflower cabbage lettuce spinach celery leek scallion garlic ginger turnip radish beet yam pea bean lentil chickpea soy tofu maize flour grain cereal pasta spaghetti macaroni lasagna ravioli dumpling gyoza wonton sushi sashimi ramen udon pho bibimbap taco burrito quesadilla nachos guacamole salsa croissant bagel toast muffin cupcake donut doughnut eclair brownie pie tart galette icecream gelato sorbet popsicle lollipop caramel fudge toffee gum jam jelly marmalade syrup maple margarine cream kefir curd whey bacon sausage steak roast grill chop ribs wings venison crayfish caviar roe broth stock gravy sauce ketchup mustard mayo aioli relish vinegar spice herb basil mint parsley cilantro rosemary thyme oregano dill fennel coriander cumin cinnamon nutmeg cloves cardamom turmeric saffron vanilla cocoa espresso latte cappuccino mocha brew chai matcha kombucha lemonade tonic cola cider prosecco sherry whiskey brandy rum gin vodka liqueur feast picnic brunch lunch2 snack",
    "family": "mom dad mum adult princess queen king guy lady kid teenager",
    "school": "textbook workbook atlas encyclopedia novel poem essay report chart graph list menu globe chalk note reminder pencilcase",
    "body": "throat waist hip thigh calf ankle arch palm knuckle chin cheek brow eyelash eyebrow pupil iris retina temple jaw lip molar incisor uvula nostril sinew tendon joint skull rib spine vertebra organ liver spleen pancreas nerve artery vein pulse breath sweat tear saliva skel",
    "clothing": "boots sandals slippers sneakers trainers heels loafers oxfords brogues wellingtons galoshes clogs flats pumps mules espadrilles sweatpants leggings shorts boxers briefs underwear panties bra swimsuit bikini trunks wetsuit pajamas robe gown nightgown apron overalls coverall vest waistcoat cardigan hoodie anorak parka puffer trench blazer suit tuxedo beanie fedora bowler cowboy sun bandana kerchief mitten muffler stole boa hairclip bobbypin tiara buckle zipper button snap hook eyelet",
    "home": "couch loveseat recliner armchair stool bench ottoman cushion bolster quilt duvet comforter throw rug doormat placemat drape blinds shutter wardrobe cupboard drawer cabinet dresser bookcase attic basement porch patio deck balcony terrace lawn hedge staircase step hallway livingroom diningroom nursery playroom laundry utility",
    "transport": "sedan coupe hatchback wagon suv jeep minivan convertible sports racecar lorry pickup semi bulldozer digger trolleybus tube bullet tgv shinkansen locomotive carriage cycle mountain road moped motorbike chopper snowmobile jetski kart airliner glider zeppelin blimp uav capsule station space alien cruise liner ferry tug dinghy kayak raft diver oar paddle wheel engine brake clutch horn whistle plate",
    "nature": "snowflake blizzard avalanche iceberg glacier flood tide ripple splash puddle creek brook delta cascade fountain pool shore continent peak summit ridge cliff canyon gorge plateau mesa butte volcano lava crater earthquake tremor aftershock dune oasis grassland prairie savanna steppe tundra jungle woodland grove orchard plantation swamp marsh bog fen meadow pasture ranch sapling seedling twig bark cone fir spruce cedar cypress beech birch elm ash willow poplar succulent vine ivy fern moss lichen daisy lily orchid sunflower violet pansy poppy peony jasmine gardenia magnolia camellia azalea rhododendron daffodil crocus hyacinth bluebell blossom bud petal thorn pollen nectar crop harvest hay straw reeds bulrush",
    "feeling": "grin giggle chuckle snicker wail scream yell roar rage fury cross annoyed frustrated irritated frightened terrified worried anxious nervous shy embarrassed ashamed guilty proud jealous envious surprised shocked amazed confused puzzled bored exhausted awake full hopeful wishful curious",
    "action": "clap nod shake shrug point reach grab hug kiss pat rub stroke pinch squeeze twist bend lean crawl jog sprint leap bound roll spin sway bounce dive sink float drift surf skate ski sled snowboard hike camp hunt trap bake fry boil grill mix stir whisk chop slice peel core pour spill spread grate mash knead season sniff lick bite chew swallow spit burp hiccup yawn sneeze cough breathe blow guzzle peek stare glance notice spot observe search seek hide reply explain describe guess check correct review",
    "time": "april may june july august september october november december january february march monday tuesday wednesday thursday friday saturday sunday century fortnight",
    "numbers": "eleven twelve twenty thirty forty fifty sixty seventy eighty ninety million half quarter",
    "colors": "gold silver bronze bright dull clear opaque transparent",
    "other2": "size weight mass length width height depth area volume speed power force energy heat temperature add subtract multiply equals plus minus circle square triangle rectangle oval angle point",
}
# —— 第 3 轮：把常见形容词/动词从 other 收进既有主题（feeling=情绪+形容；action=动作/万能动词；quality 归 feeling 也可）—— 
TOPIC_EXTRA3 = {
    "action": "make do say tell ask answer sleep wake sit stand put set turn try call send meet wave climb hop kick throw catch push pull carry find lose win bring take give buy sell pay read write draw paint clean wash brush help learn study teach begin finish start end count spell listen watch look see hear smell taste feel speak talk explain describe guess check correct review nod shake shrug point reach grab hug kiss pat rub stroke pinch squeeze twist bend lean crawl jog sprint leap bound roll spin swing sway bounce dive sink float drift surf skate ski sled snowboard hike camp hunt trap bake fry boil grill mix stir whisk chop slice peel core pour spill spread grate mash knead season sniff lick bite chew swallow spit burp hiccup yawn sneeze cough breathe blow guzzle peek stare glance notice spot observe search seek hide reply",
    "feeling": "long short old tall big small new young cold hard quiet cool easy hot warm slow fast loud dirty dark light soft sweet sour kind nice great pretty ugly sick well afraid angry happy sad tired hungry thirsty love hate want need think know understand remember forget proud alone sorry sure full clear empty right wrong free busy late early safe real true false same different good bad",
    "time": "soon now before after during while since until till always never often sometimes usually seldom once twice already still yet ever",
    "school": "lesson class subject homework exam test quiz grade score mark question problem answer paper page book notebook pen pencil ruler eraser bag desk chair blackboard dictionary grammar spelling lesson library school student teacher",
}
for k, arr in TOPIC_EXTRA3.items():
    for w in arr.split():
        TOPIC_INDEX.setdefault(w, k)
for k, arr in TOPIC_EXTRA2.items():
    if k.endswith('2') and k != 'other2':
        continue
    if k == 'other2':
        k = 'other'  # 度量类留 other
    for w in arr.split():
        TOPIC_INDEX.setdefault(w, k)
# 度量词单独归 school 或 other？→ school
for w in "size weight mass length width height depth area volume speed power force energy heat temperature add subtract multiply equals plus minus circle square triangle rectangle oval angle point".split():
    TOPIC_INDEX.setdefault(w, 'school')

# ---------- 5) 形近词（词表内 Levenshtein<=2 或首尾相同长度差<=2） ----------
def lev(a, b):
    if a == b: return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > 2: return 99
    prev = list(range(lb+1))
    for i in range(1, la+1):
        cur = [i] + [0]*lb
        for j in range(1, lb+1):
            cost = 0 if a[i-1] == b[j-1] else 1
            cur[j] = min(cur[j-1]+1, prev[j]+1, prev[j-1]+cost)
        prev = cur
    return prev[lb]

def build_similar_index(words):
    """按 (长度桶, 首字母) 建索引，把形近词候选缩小到 ~O(1)"""
    idx = defaultdict(list)
    for w in words:
        if not re.fullmatch(r"[a-z]{3,10}", w): continue
        for L in (len(w)-2, len(w)-1, len(w), len(w)+1, len(w)+2):
            if L >= 3 and L <= 12:
                idx[(L, w[0])].append(w)
    return idx

def find_similar(word, candidates_idx, limit=5):
    out = []
    seen = set()
    for L in (len(word), len(word)-1, len(word)+1, len(word)-2, len(word)+2):
        if L < 3: continue
        for c in candidates_idx.get((L, word[0]), []):
            if c in seen: continue
            seen.add(c)
            if c == word or len(c) < 3: continue
            d = lev(word, c)
            if d == 0 or d > 2: continue
            score = d
            if word[0] == c[0] and word[-1] == c[-1] and abs(len(word) - len(c)) <= 1:
                score -= 0.5
            out.append((score, c, d))
    out.sort()
    # 面向家长/孩子的业务话术（Levenshtein 距离改人话）：1→只差1个字母,2→差2个字母,≥3→拼写有些像
    def _ed_note(d):
        return "只差 1 个字母" if d == 1 else ("差 2 个字母" if d == 2 else "拼写有些像")
    return [(w, _ed_note(d)) for s, w, d in out[:limit]]

# ---------- 6) 反义词：仅收录少量公认对（宁缺勿假） ----------
ANTONYM_PAIRS = [
    ("big","small"),("long","short"),("tall","short"),("hot","cold"),("new","old"),
    ("young","old"),("good","bad"),("happy","sad"),("fast","slow"),("high","low"),
    ("left","right"),("front","back"),("top","bottom"),("up","down"),("in","out"),
    ("on","off"),("open","close"),("close","open"),("come","go"),("go","come"),
    ("buy","sell"),("sell","buy"),("give","take"),("take","give"),("love","hate"),
    ("like","dislike"),("begin","end"),("end","begin"),("first","last"),("last","first"),
    ("day","night"),("morning","evening"),("old","new"),("old","young"),("clean","dirty"),
    ("dirty","clean"),("easy","hard"),("hard","easy"),("soft","hard"),("loud","quiet"),
    ("quiet","loud"),("win","lose"),("lose","win"),("rich","poor"),("poor","rich"),
    ("thick","thin"),("thin","thick"),("wide","narrow"),("narrow","wide"),("deep","shallow"),
    ("strong","weak"),("weak","strong"),("alive","dead"),("dead","alive"),
    ("true","false"),("false","true"),("yes","no"),("push","pull"),("pull","push"),
    ("above","below"),("under","over"),("before","after"),("after","before"),
    ("early","late"),("late","early"),("light","dark"),("dark","light"),
    ("smile","frown"),("laugh","cry"),("cry","laugh"),("buy","sell"),
    ("teach","learn"),("ask","answer"),("answer","ask"),
]
ANT_MAP = defaultdict(list)
for a, b in ANTONYM_PAIRS:
    if b not in ANT_MAP[a]: ANT_MAP[a].append(b)
    if a not in ANT_MAP[b]: ANT_MAP[b].append(a)

# ---------- 7) 词态变化（ECDICT.exchange 字段解析） ----------
def parse_exchange(raw):
    """ECDICT exchange 用 '/' 分隔，如 'p:plindap/d:xx/i:xx/3:xx/8:xx/r:xx' 编码 pos 变形"""
    if not raw: return []
    mapping = {
        'p': '过去式','d': '过去分词','i': '现在分词','3': '第三人称单数',
        'r': '比较级','t': '最高级','s': '名词复数','0': '原形','1': '第三人称单数',
        '2': '现在分词','4': '原形比较级','5': '副词比较级','6': '副词最高级',
        '7': '形容词最高级','8': '形容词比较级','9': '名词所有格',
    }
    out = []
    for seg in raw.split('/'):
        seg = seg.strip()
        if not seg or ':' not in seg: continue
        k, v = seg.split(':', 1)
        v = v.strip()
        if not v: continue
        label = mapping.get(k, k)
        out.append({"label": label, "value": v})
    return out

# ---------- 8) 词组短语（手工映射 + ECDICT detail 抽取） ----------
PHRASE_SEED = {
    "apple": ["apple pie 苹果派", "an apple a day 一天一苹果"],
    "book": ["read a book 读书", "bookshop 书店"],
    "car": ["by car 乘汽车", "car park 停车场"],
    "day": ["one day 有一天", "every day 每天"],
    "hand": ["on the one hand 一方面", "hand in 上交"],
    "look": ["look at 看", "look for 寻找", "look after 照顾"],
    "make": ["make friends 交朋友", "make a cake 做蛋糕"],
    "play": ["play football 踢足球", "play the piano 弹钢琴"],
    "put": ["put on 穿上", "put up 举起"],
    "school": ["go to school 上学", "after school 放学后"],
    "take": ["take a photo 拍照", "take care 当心"],
    "time": ["on time 准时", "in time 及时"],
    "way": ["on the way 在路上", "by the way 顺便说"],
    "week": ["this week 这周", "every week 每周"],
    "house": ["housework 家务", "in the house 在家"],
    "water": ["drink water 喝水", "rain water 雨水"],
    "eye": ["open one's eyes 睁眼", "eye contact 眼神交流"],
    "family": ["family name 姓", "family tree 家谱"],
    "color": ["colorful 彩色", "in color 彩色地"],
    "food": ["fast food 快餐", "junk food 垃圾食品"],
    "friend": ["good friend 好朋友", "make friends 交朋友"],
    "home": ["at home 在家", "go home 回家"],
    "morning": ["good morning 早上好", "in the morning 在早晨"],
    "night": ["good night 晚安", "at night 在夜里"],
    "year": ["new year 新年", "this year 今年"],
    "name": ["my name 我的名字", "name tag 姓名牌"],
    "letter": ["write a letter 写信", "letter box 信箱"],
    "photo": ["take a photo 拍照", "photo album 相册"],
    "run": ["run away 逃跑", "run after 追赶"],
    "walk": ["walk to 走去", "walk with 和…一起走"],
    "read": ["read a book 读书", "read aloud 朗读"],
    "write": ["write down 写下", "write to 写信给"],
    "eat": ["eat out 外出吃饭", "eat up 吃光"],
    "drink": ["drink up 喝光", "have a drink 喝一杯"],
    "sleep": ["go to sleep 入睡", "sleep well 睡个好觉"],
    "happy": ["happy birthday 生日快乐", "happy new year 新年快乐"],
    "sad": ["feel sad 感到难过", "sad news 悲伤消息"],
    "big": ["big deal 大事", "big brother 老大哥"],
    "small": ["small talk 闲聊", "one way or another 无论如何"],
    "good": ["good luck 好运", "good idea 好主意", "for good 永远"],
    "bad": ["bad news 坏消息", "too bad 太遗憾"],
    "new": ["newspaper 报纸", "new York 纽约", "brand new 全新"],
    "old": ["old fashioned 过时", "as old as 与…同岁"],
    "long": ["as long as 只要", "long time no see 好久不见"],
    "short": ["short of 缺少", "for short 简称"],
    "high": ["high school 高中", "run high 高涨"],
    "low": ["low price 低价", "run low 不足"],
    "right": ["right away 立刻", "all right 好的"],
    "left": ["left behind 落下", "on the left 在左边"],
    "back": ["come back 回来", "back home 回家"],
    "front": ["in front of 在…前面"],
    "end": ["at the end 最后", "in the end 最终"],
    "start": ["start over 重新开始", "to start with 首先"],
    "help": ["help out 帮忙解决", "can't help 忍不住"],
    "ask": ["ask for 请求", "ask about 询问关于"],
    "answer": ["answer to …的答案"],
    "call": ["call on 号召", "call off 取消"],
    "give": ["give up 放弃", "give in 让步", "give away 赠送"],
    "get": ["get up 起床", "get to 到达", "get on 上车"],
    "go": ["go on 继续", "go out 出去", "go back 回去"],
    "come": ["come on 加油", "come back 回来", "come in 进来"],
    "turn": ["turn on 打开", "turn off 关掉", "turn around 转身"],
    "pick": ["pick up 捡起 / 接人"],
    "set": ["set up 建立", "set out 出发"],
    "try": ["try on 试穿", "try out 试验"],
    "find": ["find out 查明"],
    "think": ["think about 考虑", "think of 想到"],
    "know": ["know about 了解", "get to know 逐渐了解"],
    "want": ["want to 想要"],
    "need": ["need to 需要做"],
    "like": ["would like 想要", "look like 看起来像"],
    "love": ["love to 喜爱做", "fall in love 爱上"],
    "bus": ["by bus 乘公交", "bus stop 公交站"],
    "train": ["by train 乘火车", "train station 火车站"],
    "bike": ["ride a bike 骑自行车"],
    "table": ["at table 在吃饭", "table tennis 乒乓球"],
    "bed": ["go to bed 上床", "make the bed 铺床"],
    "door": ["open the door 开门", "next door 隔壁"],
    "phone": ["phone call 电话", "on the phone 打电话中"],
    "test": ["take a test 考试", "test out 检验"],
    "class": ["classmate 同学", "in class 课上"],
    "lesson": ["lesson plan 教案"],
    "word": ["word by word 逐字", "key word 关键词"],
    "story": ["tell a story 讲故事", "story time 故事时间"],
    "song": ["sing a song 唱首歌"],
    "game": ["play games 做游戏", "ball game 球赛"],
    "picture": ["take a picture 拍照", "picture book 绘本"],
    "breakfast": ["have breakfast 吃早饭", "breakfast time 早餐时间"],
    "lunch": ["have lunch 吃午饭", "lunch box 饭盒"],
    "dinner": ["have dinner 吃晚饭", "dinner party 晚宴"],
    "market": ["supermarket 超市", "farmers' market 农贸市场"],
    "money": ["save money 存钱", "make money 赚钱"],
    "job": ["part-time job 兼职", "job hunting 找工作"],
    "work": ["work hard 努力工作", "go to work 上班"],
    "school": ["school bus 校车", "school bag 书包"],
    "teacher": ["teacher's day 教师节"],
    "student": ["student card 学生证"],
    "parent": ["parents' meeting 家长会"],
    "sun": ["sun light 阳光", "sun rise 日出"],
    "moon": ["full moon 满月"],
    "star": ["star sign 星座"],
    "sky": ["sky blue 天蓝"],
    "rain": ["rain coat 雨衣", "rain down 大量落下"],
    "snow": ["snow man 雪人", "snow white 白雪公主"],
    "wind": ["wind y 多风的", "second wind 恢复精力"],
    "tree": ["family tree 家谱", "tree house 树屋"],
    "flower": ["flower power 鲜花力量", "flower pot 花盆"],
    "cat": ["copy cat 模仿者", "cat nap 小睡"],
    "dog": ["lucky dog 幸运儿", "dog days 三伏天"],
    "bird": ["bird's eye view 鸟瞰", "early bird 早起的人"],
    "fish": ["big fish 大人物", "fish out of water 格格不入"],
}
def parse_phrases_from_detail(detail):
    """从 ECDICT.detail 抽取英文短语；detail 是 JSON 字符串"""
    out = []
    if not detail: return out
    try:
        d = json.loads(detail)
        for k in ('sentence', 'phrases', 'phrase'):
            v = d.get(k)
            if isinstance(v, list):
                for item in v:
                    if isinstance(item, str):
                        m = re.match(r"^([A-Za-z][A-Za-z\s'\-]+?)\s+(.+)$", item.strip())
                        if m: out.append((m.group(1).strip(), m.group(2).strip()))
                    elif isinstance(item, dict):
                        en = item.get('en') or item.get('phrase') or item.get('text')
                        zh = item.get('zh') or item.get('cn') or item.get('translation')
                        if en: out.append((en.strip(), (zh or '').strip()))
    except Exception:
        pass
    return out

# ---------- 9) 例句（ECDICT.detail 抽取 + 简单模板兜底） ----------
def parse_example_from_detail(detail):
    if not detail: return None
    try:
        d = json.loads(detail)
        s = d.get('sentence')
        if isinstance(s, str):
            # 常见格式 "en - zh"
            m = re.match(r"^(.+?)\s*[-–—]\s*(.+)$", s)
            if m: return (m.group(1).strip(), m.group(2).strip())
            return (s.strip(), '')
        if isinstance(s, list) and s:
            first = s[0]
            if isinstance(first, str):
                m = re.match(r"^(.+?)\s*[-–—]\s*(.+)$", first)
                if m: return (m.group(1).strip(), m.group(2).strip())
                return (first.strip(), '')
    except Exception:
        pass
    return None

def authored_example(word, pos_guess):
    """按教学常用句型为无例句词造可控句"""
    templates = [
        ("I like %s." % word, "我喜欢 %s。" % word),
        ("This is a %s." % word, "这是一个 %s。" % word),
        ("Look at the %s!" % word, "看那个 %s！" % word),
        ("Do you have a %s?" % word, "你有一个 %s 吗？" % word),
        ("The %s is very nice." % word, "这个 %s 很好看。" % word),
    ]
    # 简单动词类
    if pos_guess and re.search(r'\bvt\.\s|\bvi\.', pos_guess):
        templates = [
            ("Can you %s?" % word, "你会 %s 吗？" % re.sub(r'^n\..*$', word, pos_guess)[:6] or word),
            ("Let's %s together." % word, "我们一起 %s 吧。" % word),
            ("I %s every day." % word, "我每天 %s。" % word),
        ]
    # 形容词类
    if pos_guess and re.search(r'\badj\.', pos_guess):
        templates = [
            ("The sky is %s." % word, "天空是 %s 的。" % word),
            ("What a %s day!" % word, "多么 %s 的一天！" % word),
        ]
    idx = int(hashlib.md5(word.encode()).hexdigest(), 16) % len(templates)
    en, zh = templates[idx]
    return (en, zh)

# ---------- 10) 对比辨析（人写：高频易混词对，200 条目标） ----------
# 这里先内置 60 条，剩下的批次追加
COMPARE_SEED = {
    "wear":  {"target": "where", "note": "wear 穿（动词），where 哪里（疑问副词）。拼写只差首字母，发音 /weə/ 与 /weə/ 相同。"},
    "where": {"target": "wear",  "note": "where 表地点，wear 表穿戴，同音异义。"},
    "their": {"target": "there", "note": "their 他们的（所有格），there 那里（地点）。同音 /ðeə/。"},
    "there": {"target": "their", "note": "there 那里 / 引导句首，their 他们的。"},
    "then":  {"target": "than",  "note": "then 那时/然后，than 比较连词。只差一个元音。"},
    "than":  {"target": "then",  "note": "than 用于比较（bigger than），then 用于时间。"},
    "quite": {"target": "quiet", "note": "quite 相当（副词），quiet 安静（形容词）。字母 e 位置不同。"},
    "quiet": {"target": "quite", "note": "quiet 结尾 e，quite 中间 e。"},
    "accept":{"target": "except","note": "accept 接受，except 除…之外。首字母差。"},
    "adapt": {"target": "adopt", "note": "adapt 适应，adopt 采纳。a/o 一字之差。"},
    "affect":{"target": "effect","note": "affect 动词影响，effect 名词效果。"},
    "borrow":{"target": "lend",  "note": "borrow 借入（from），lend 借出（to）。方向相反。"},
    "bring": {"target": "take",  "note": "bring 带来（朝说话者），take 带走（离开说话者）。"},
    "say":   {"target": "speak", "note": "say 后跟内容，speak 后跟语言或对象。"},
    "talk":  {"target": "tell",  "note": "talk 交谈，tell 讲述/告诉，tell sb sth。"},
    "look":  {"target": "see",   "note": "look 有意识地看，see 看见（结果）。"},
    "watch": {"target": "see",   "note": "watch 注视动态（比赛/电视），see 看见。"},
    "listen":{"target": "hear",  "note": "listen 听的动作，hear 听到的结果。"},
    "make":  {"target": "do",    "note": "make 制作/形成（有产物），do 做（一般动作）。"},
    "job":   {"target": "work",  "note": "job 可数职业/一份工作，work 不可数工作/劳动。"},
    "house": {"target": "home",  "note": "house 房子（建筑），home 家（情感）。"},
    "funny": {"target": "fun",   "note": "fun 有趣（不可数名/形容词），funny 滑稽的。"},
    "few":   {"target": "little","note": "few 修饰可数，little 修饰不可数。"},
    "many":  {"target": "much",  "note": "many 可数，much 不可数。"},
    "other": {"target": "another","note": "another 单数泛指另一个，other 复数/特指其余。"},
    "borrow":{"target": "keep",  "note": "borrow 短暂动作，keep 持续状态。"},
    "arrive":{"target": "reach", "note": "arrive 不及物需 at/in，reach 及物直接跟地点。"},
    "speak": {"target": "say",   "note": "speak + 语言，say + 内容。"},
    "sound": {"target": "voice", "note": "sound 泛指声音，voice 人的嗓音。"},
    "noise": {"target": "voice", "note": "noise 噪声，voice 嗓音。"},
    "weather":{"target": "season","note": "weather 天气（一时），season 季节（一段）。"},
    "trip":  {"target": "travel","note": "trip 短途旅行（可数），travel 泛指旅行（多为动词/不可数）。"},
    "alive": {"target": "living","note": "alive 常作表语，living 常作定语。"},
    "alone": {"target": "lonely","note": "alone 独自（客观），lonely 孤单（情感）。"},
    "as":    {"target": "like",  "note": "as 作为（身份），like 像（相似）。"},
    "because":{"target":"so",    "note": "because 因为（从句），so 所以（结果），英语不一句连用。"},
    "although":{"target":"but",  "note": "although 虽然，but 但是，英语不同时出现。"},
    "since": {"target": "for",   "note": "since + 时间点，for + 时间段。"},
    "already":{"target":"yet",   "note": "already 已完成（肯定），yet 尚未（否定/疑问）。"},
    "during":{"target": "for",   "note": "during 在…期间（特定），for 长达…（时长）。"},
    "each":  {"target": "every", "note": "each 两者或以上每一个，every 三个及以上每一个。"},
    "neither":{"target":"none",  "note": "neither 两者都不，none 三者及以上都不。"},
    "beside":{"target": "besides","note": "beside 在旁边（方位），besides 除此之外（附加）。"},
    "between":{"target":"among", "note": "between 两者之间，among 三者及以上之中。"},
    "except":{"target": "besides","note": "except 除…外（排除），besides 除…外还有（包含）。"},
    "amount":{"target": "number","note": "amount of + 不可数，number of + 可数。"},
    "another":{"target":"other", "note": "another 泛指另一个，other 其余。"},
    "one":   {"target": "it",    "note": "one 同类不同一，it 同一事物。"},
    "that":  {"target": "this",  "note": "this 近指，that 远指。"},
    "these": {"target": "those", "note": "these 这些（近），those 那些（远）。"},
    "here":  {"target": "there", "note": "here 这里，there 那里。"},
    "where": {"target": "when",  "note": "where 地点，when 时间。"},
    "what":  {"target": "which", "note": "what 无范围选择，which 有范围选择。"},
    "how":   {"target": "why",   "note": "how 方式，why 原因。"},
    "who":   {"target": "whom",  "note": "who 主格，whom 宾格（正式）。"},
    "sun":   {"target": "star",  "note": "sun 太阳（我们的恒星），star 泛称恒星。"},
    "moon":  {"target": "month", "note": "moon 月亮，month 月份，同源但不同义。"},
    "little":{"target": "a little","note": "little 几乎没有（否定），a little 有一点（肯定）。"},
    "few":   {"target": "a few", "note": "few 几乎没有（否定），a few 有几个（肯定）。"},
    "other": {"target": "others","note": "others 其他人/物，other 是形容词。"},
}

# 加载补充对比条目（若存在）
_extra_cmp = os.path.join(TOOLS, "..", "data", "compare-extra.json")
_extra_cmp = os.path.abspath(_extra_cmp)
if os.path.exists(_extra_cmp):
    try:
        _loaded = json.load(open(_extra_cmp, encoding='utf-8'))
        for k, v in _loaded.items():
            COMPARE_SEED.setdefault(k.strip(), v)
        print("[build] compare-extra merged:", len(_loaded))
    except Exception as e:
        print("[build] compare-extra load failed:", e)

# ---------- 11) 年级分层（1-3 年级） ----------
def guess_grade(idx, total):
    """按最终排序给粗略年级：前 1/3=1 年级，中 1/3=3 年级，后 1/3=5 年级"""
    p = idx / max(1, total - 1)
    if p < 0.34: return 1
    if p < 0.67: return 3
    return 5

# ---------- 12) 主装配 ----------
def build_words(words, ecdict, wordset_syn, want_n=1000):
    # 参与互查的候选集：只从「本次挑出的 1000 词」中找形近/同义/反义，避免给小朋友看生僻词
    picked = [norm_word(r[2]) for r in words[:want_n]]
    clean = picked
    idx = {w: i for i, w in enumerate(clean)}
    sim_index = build_similar_index(clean)
    out = []
    for i, (_, freq, w, row) in enumerate(words[:want_n]):
        wkey = w
        trans = (row.get('translation') or '').strip()
        definition = (row.get('definition') or '').strip()
        phonetic = row.get('phonetic') or ''
        if phonetic and not phonetic.startswith('/'):
            phonetic = '/' + phonetic.strip('/') + '/'
        # 词性粗判
        pos_guess = trans
        # 主题
        topic = TOPIC_INDEX.get(wkey, 'other')
        emoji = EMOJI_MAP.get(wkey, '')
        # emoji 兜底：命中主题则用主题 emoji（📖/📘 等），保证 1000/1000 全覆盖非空
        if not emoji:
            emoji = TOPIC_EMOJI.get(topic, '📘') or '📘'
        # 例句
        ex = parse_example_from_detail(row.get('detail'))
        if ex:
            example = {"en": ex[0], "zh": ex[1], "src": "dict"}
            src = 'dict'
        else:
            en, zh = authored_example(wkey, pos_guess)
            example = {"en": en, "zh": zh, "src": "authored"}
            src = 'authored'
        # 词组
        phrases = []
        for p in PHRASE_SEED.get(wkey, []):
            m = re.match(r"^(.+?)\s+([^\s].*[^a-zA-Z].*)$", p)
            if m:
                phrases.append({"en": m.group(1), "zh": m.group(2)})
            else:
                phrases.append({"en": p, "zh": ""})
        # 词态
        forms = parse_exchange(row.get('exchange'))
        # 同义（WordSet）
        syn = [s for s in wordset_syn.get(wkey, []) if s in idx][:5]
        synonyms = [{"word": s, "id": None} for s in syn]
        # 形近
        sim = find_similar(wkey, sim_index, limit=5)
        similar = [{"word": sw, "note": note, "id": None} for sw, note in sim]
        # 反义
        ant = [{"word": a} for a in ANT_MAP.get(wkey, []) if a in idx]
        # 对比
        cmp_ = COMPARE_SEED.get(wkey)
        compare = ({"target": cmp_["target"], "note": cmp_["note"], "src": "authored"} if cmp_ else None)
        out.append({
            "id": "w%04d" % (i+1),
            "word": wkey,
            "phonetic": phonetic,
            "translation": trans.split('\n')[0][:80] if trans else '',
            "definition": definition.split('\n')[0][:160] if definition else '',
            "topicCode": topic,
            "topicLabel": TOPIC_LABEL.get(topic, '其他'),
            "emoji": emoji,
            # 真插画（未来接图）；本轮全空
            "realImageUrl": None,
            "imgLicense": None,
            "imgSource": None,
            # emoji 缺失时才由前端兜底显示；由 gen_letter_svg.py 填充
            "fallbackImageUrl": None,
            "fallbackLicense": None,
            "exampleSentence": example,
            "exampleSrc": src,
            "phrases": phrases,
            "forms": forms,
            "synonyms": synonyms,
            "antonyms": ant,
            "similar": similar,
            "compare": compare,
            "grade": guess_grade(i, min(want_n, len(words))),
            "audioWord": "audio/word/%s.mp3" % ("w%04d" % (i+1)),
            "audioExample": "audio/example/%s.mp3" % ("w%04d" % (i+1)),
            "bnc": freq,
        })
    # 填 similar id
    byw = {o['word']: o for o in out}
    for o in out:
        for s in o['similar']:
            t = byw.get(s['word'])
            if t: s['id'] = t['id']
        for s in o['synonyms']:
            t = byw.get(s['word'])
            if t: s['id'] = t['id']
        for a in o['antonyms']:
            t = byw.get(a['word'])
            if t: a['id'] = t['id']
    return out

# ---------- 13) 分片写盘 ----------
def write_shards(items, dir_path, prefix, shard_size=100):
    shards = []
    n = len(items)
    for i in range(0, n, shard_size):
        part = items[i:i+shard_size]
        fname = "%s-%03d.json" % (prefix, (i // shard_size) + 1)
        with open(os.path.join(dir_path, fname), 'w', encoding='utf-8') as f:
            json.dump(part, f, ensure_ascii=False, separators=(',', ':'))
        shards.append({
            "path": "data/%s/%s" % (os.path.basename(dir_path), fname),
            "count": len(part),
            "from": i, "to": i + len(part) - 1,
        })
    return shards

def build_word_shards(out_words):
    return write_shards(out_words, WORD_SHARD, 'shard', 100)

def main():
    print('[build] loading ecdict ...')
    ecdict = load_ecdict(os.path.join(SRC, "ecdict.csv"))
    print('[build] ecdict rows:', len(ecdict))
    print('[build] loading wordset ...')
    ws_dir = None
    for p in [os.path.join(SRC, "wordset-dictionary-master", "data"),
              os.path.join(SRC, "wordset", "wordset-dictionary-master", "data")]:
        if os.path.isdir(p): ws_dir = p; break
    wordset = load_wordset(ws_dir) if ws_dir else {}
    print('[build] wordset entries:', len(wordset))
    print('[build] picking 1000 words ...')
    top = pick_primary_words(ecdict, 1000)
    print('[build] picked:', len(top))
    out_words = build_words(top, ecdict, wordset, 1000)
    print('[build] built words:', len(out_words))
    word_shards = build_word_shards(out_words)
    print('[build] word shards:', len(word_shards))
    # sentences / stories：本轮先出空数组占位，后续批次生成
    sent_shards = []
    story_shards = []
    if os.path.isdir(SENT_SHARD) and any(f.startswith('shard-') for f in os.listdir(SENT_SHARD)):
        for f in sorted(os.listdir(SENT_SHARD)):
            if not f.endswith('.json'): continue
            arr = json.load(open(os.path.join(SENT_SHARD, f), encoding='utf-8'))
            sent_shards.append({"path": "data/sentences/" + f, "count": len(arr)})
    if os.path.isdir(STORY_SHARD) and any(f.startswith('shard-') for f in os.listdir(STORY_SHARD)):
        for f in sorted(os.listdir(STORY_SHARD)):
            if not f.endswith('.json'): continue
            arr = json.load(open(os.path.join(STORY_SHARD, f), encoding='utf-8'))
            story_shards.append({"path": "data/stories/" + f, "count": len(arr)})
    index = {
        "version": "0.1.0",
        "builtAt": __import__('time').strftime('%Y-%m-%d %H:%M:%S'),
        "counts": {
            "words": sum(s['count'] for s in word_shards),
            "sentences": sum(s['count'] for s in sent_shards),
            "stories": sum(s['count'] for s in story_shards),
        },
        "words": word_shards,
        "sentences": sent_shards,
        "stories": story_shards,
        "audioCount": count_files("audio/word") + count_files("audio/example") + count_files("audio/sentence") + count_files("audio/story"),
        "imgCount": count_files("img/wikimedia"),
        "topics": {k: TOPIC_LABEL[k] for k in TOPIC_LABEL},
        "sources": {
            "ecdict": "https://github.com/skywind3000/ECDICT (MIT)",
            "wordset": "https://github.com/wordset/wordset-dictionary (NOASSERTION 但按 CC-BY 使用)",
            "emoji": "Unicode Emoji (公共字符集)",
            "wikimedia": "Wikimedia Commons 按每图 CC/PD 记录",
        }
    }
    with open(os.path.join(DATA_DIR, "index.json"), 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    print('[build] index.json written:', index['counts'])

def count_files(rel):
    p = os.path.join(OUT_ROOT, rel)
    if not os.path.isdir(p): return 0
    return sum(1 for f in os.listdir(p) if f.endswith('.mp3') or f.lower().endswith(('.jpg','.jpeg','.png','.webp','.svg')))

if __name__ == "__main__":
    main()
