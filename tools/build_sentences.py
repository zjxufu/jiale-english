#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_sentences.py — 生成 1000 条小学日常语句
数据源：以 ECDICT 已选词表 + 场景模板 + 少量 ECDICT 例句复用
每条 schema：
{
  "id": "s0001",
  "en": "Good morning, teacher!",
  "zh": "老师，早上好！",
  "scene": "问候",
  "sceneEmoji": "☀️",
  "grade": 1,
  "keywords": [{"word":"morning","id":"w0042"}],
  "note": "早晨打招呼，句首 Good，句尾加称呼。",
  "audio": "audio/sentence/s0001.mp3"
}
"""
import os, json, re, sys

ROOT = "/home/huarun/brightstart-english"
DATA = os.path.join(ROOT, "data")
WORDS_SHARD = os.path.join(DATA, "words")
SENT_SHARD = os.path.join(DATA, "sentences")
os.makedirs(SENT_SHARD, exist_ok=True)

SCENES = [
    ("greet", "问候", "👋", [
        ("Good morning!", "早上好！"),
        ("Good afternoon!", "下午好！"),
        ("Good evening!", "晚上好！"),
        ("Good night!", "晚安！"),
        ("Hello, how are you?", "你好，你好吗？"),
        ("I'm fine, thank you.", "我很好，谢谢你。"),
        ("Nice to meet you.", "很高兴见到你。"),
        ("See you tomorrow.", "明天见。"),
        ("Bye-bye!", "再见！"),
        ("What's your name?", "你叫什么名字？"),
        ("My name is Tom.", "我的名字是 Tom。"),
        ("How old are you?", "你几岁了？"),
        ("I'm eight years old.", "我八岁了。"),
        ("Where are you from?", "你从哪里来？"),
        ("I'm from China.", "我来自中国。"),
        ("Welcome to our school.", "欢迎来到我们学校。"),
    ]),
    ("class", "课堂", "🏫", [
        ("Open your book, please.", "请打开书。"),
        ("Close the door.", "关上门。"),
        ("Raise your hand.", "举手。"),
        ("Listen to me, please.", "请听我说。"),
        ("Read after me.", "跟我读。"),
        ("Repeat the sentence.", "重复这个句子。"),
        ("What page are we on?", "我们翻到第几页？"),
        ("May I come in?", "我可以进来吗？"),
        ("Sit down, please.", "请坐。"),
        ("Stand up, please.", "请起立。"),
        ("Do you understand?", "你明白了吗？"),
        ("I don't understand.", "我不明白。"),
        ("Say it again, please.", "请再说一遍。"),
        ("Can you help me?", "你能帮我吗？"),
        ("Let's do an exercise.", "我们来做个练习。"),
        ("Who can answer this question?", "谁能回答这个问题？"),
        ("Very good!", "很好！"),
        ("Try again.", "再试一次。"),
        ("You did it!", "你做到了！"),
        ("Homework is on page ten.", "作业在第十页。"),
    ]),
    ("family", "家庭", "👨‍👩‍👧", [
        ("This is my family.", "这是我的家庭。"),
        ("My father is a doctor.", "我爸爸是医生。"),
        ("My mother is a teacher.", "我妈妈是老师。"),
        ("I have a little brother.", "我有一个小弟弟。"),
        ("I love my family.", "我爱我的家人。"),
        ("Grandma, can I have some water?", "奶奶，我能喝点水吗？"),
        ("Let's have dinner together.", "我们一起吃晚饭吧。"),
        ("I help my mom clean the room.", "我帮妈妈打扫房间。"),
        ("Dad is reading a newspaper.", "爸爸在看报纸。"),
        ("Sister is doing her homework.", "姐姐在做作业。"),
    ]),
    ("food", "饮食", "🍽️", [
        ("I'm hungry.", "我饿了。"),
        ("I'm thirsty.", "我渴了。"),
        ("Would you like some rice?", "你想吃点米饭吗？"),
        ("Yes, please.", "好的，谢谢。"),
        ("No, thanks.", "不用了，谢谢。"),
        ("I like apples.", "我喜欢苹果。"),
        ("I don't like fish.", "我不喜欢鱼。"),
        ("What would you like?", "你想要什么？"),
        ("I'd like a glass of milk.", "我想要一杯牛奶。"),
        ("Breakfast is ready.", "早饭准备好了。"),
        ("Let's eat noodles.", "我们吃面条吧。"),
        ("This cake is sweet.", "这个蛋糕很甜。"),
        ("Can I have more soup?", "我能再喝点汤吗？"),
        ("An apple a day keeps the doctor away.", "一天一苹果，医生远离我。"),
        ("Yummy!", "好吃！"),
    ]),
    ("feel", "情感", "😊", [
        ("I feel happy today.", "我今天很开心。"),
        ("Are you OK?", "你还好吗？"),
        ("I'm sad.", "我很难过。"),
        ("Don't cry.", "别哭。"),
        ("Don't be afraid.", "别害怕。"),
        ("I'm angry with him.", "我对他很生气。"),
        ("I'm tired.", "我累了。"),
        ("Are you excited?", "你兴奋吗？"),
        ("I miss my grandma.", "我想奶奶了。"),
        ("That's wonderful!", "太棒了！"),
        ("What a beautiful day!", "多么美好的一天！"),
        ("I love my mom.", "我爱我妈妈。"),
        ("Thank you very much.", "非常感谢。"),
        ("You're welcome.", "不客气。"),
        ("I'm sorry.", "对不起。"),
        ("Never mind.", "没关系。"),
        ("Excuse me.", "打扰一下。"),
        ("Good luck!", "祝你好运！"),
        ("Congratulations!", "恭喜你！"),
        ("Take care.", "保重。"),
    ]),
    ("time", "时间", "⏰", [
        ("What time is it?", "几点了？"),
        ("It's seven o'clock.", "现在七点。"),
        ("It's half past eight.", "八点半。"),
        ("What day is it today?", "今天星期几？"),
        ("Today is Monday.", "今天是星期一。"),
        ("What's the date?", "今天是几号？"),
        ("My birthday is in June.", "我的生日在六月。"),
        ("School starts at eight.", "学校八点开始。"),
        ("I get up at six thirty.", "我六点半起床。"),
        ("I go to bed at nine.", "我九点上床睡觉。"),
        ("See you next week.", "下周见。"),
        ("It's time for lunch.", "该吃午饭了。"),
        ("It's time to go home.", "该回家了。"),
    ]),
    ("weather", "天气", "🌦️", [
        ("How's the weather today?", "今天天气怎么样？"),
        ("It's sunny.", "晴天。"),
        ("It's cloudy.", "多云。"),
        ("It's raining.", "下雨了。"),
        ("It's snowing.", "下雪了。"),
        ("It's windy.", "有风。"),
        ("It's hot today.", "今天很热。"),
        ("It's cold outside.", "外面很冷。"),
        ("Take your umbrella.", "带上你的雨伞。"),
        ("Wear your coat.", "穿上你的外套。"),
        ("What a beautiful day!", "多么美好的一天！"),
        ("Let's play inside.", "我们在屋里玩吧。"),
        ("The sun is very bright.", "阳光很亮。"),
    ]),
    ("place", "地点", "🗺️", [
        ("Where is the library?", "图书馆在哪里？"),
        ("It's next to the classroom.", "就在教室旁边。"),
        ("Turn left at the corner.", "在拐角处向左转。"),
        ("Go straight ahead.", "一直向前走。"),
        ("Is it far from here?", "离这里远吗？"),
        ("It's near my home.", "离我家很近。"),
        ("Let's go to the park.", "我们去公园吧。"),
        ("The shop is on the left.", "商店在左边。"),
        ("The bank is behind the school.", "银行在学校后面。"),
        ("How can I get there?", "我怎样去那里？"),
        ("There is a cat under the table.", "桌子下有只猫。"),
        ("The book is on the desk.", "书在桌子上。"),
    ]),
    ("shop", "购物", "🛍️", [
        ("How much is it?", "多少钱？"),
        ("It's ten yuan.", "十元。"),
        ("Can I help you?", "我可以帮你吗？"),
        ("I want this one.", "我想要这个。"),
        ("Do you have a smaller size?", "有小一号的吗？"),
        ("That's too expensive.", "那太贵了。"),
        ("Here's my money.", "这是我的钱。"),
        ("Thank you, goodbye.", "谢谢，再见。"),
        ("Let's go shopping.", "我们去购物吧。"),
        ("I need a new bag.", "我需要一个新书包。"),
    ]),
    ("body", "身体", "🖐️", [
        ("Where does it hurt?", "哪里疼？"),
        ("I have a headache.", "我头疼。"),
        ("My leg hurts.", "我的腿疼。"),
        ("Open your mouth.", "张开嘴。"),
        ("Show me your hand.", "让我看看你的手。"),
        ("I have a cold.", "我感冒了。"),
        ("See a doctor.", "看医生。"),
        ("Take some medicine.", "吃点药。"),
        ("Wash your hands.", "洗手。"),
        ("Brush your teeth.", "刷牙。"),
        ("I have two eyes.", "我有两只眼睛。"),
        ("Touch your nose.", "摸摸你的鼻子。"),
    ]),
    ("play", "玩耍", "🎮", [
        ("Let's play football.", "我们踢足球吧。"),
        ("Do you like swimming?", "你喜欢游泳吗？"),
        ("I like reading books.", "我喜欢看书。"),
        ("Can you ride a bike?", "你会骑自行车吗？"),
        ("Yes, I can.", "是的，我会。"),
        ("No, I can't.", "不，我不会。"),
        ("Let's sing a song.", "我们唱首歌吧。"),
        ("Let's draw a picture.", "我们画幅画吧。"),
        ("Let's fly a kite.", "我们放风筝吧。"),
        ("Play with me, please.", "请跟我一起玩。"),
        ("It's fun!", "真好玩！"),
    ]),
    ("animal", "动物", "🐶", [
        ("I have a dog.", "我有一只狗。"),
        ("The cat is black.", "这只猫是黑色的。"),
        ("Birds can fly.", "鸟会飞。"),
        ("Fish can swim.", "鱼会游泳。"),
        ("I like pandas.", "我喜欢熊猫。"),
        ("The elephant is big.", "大象很大。"),
        ("The rabbit is small.", "兔子很小。"),
        ("Monkeys like bananas.", "猴子喜欢香蕉。"),
        ("Look at the giraffe!", "看那只长颈鹿！"),
        ("My cat is very cute.", "我的猫很可爱。"),
        ("Let's feed the ducks.", "我们喂鸭子吧。"),
    ]),
    ("color", "颜色", "🎨", [
        ("What color is it?", "它是什么颜色？"),
        ("It's red.", "它是红色的。"),
        ("I like blue.", "我喜欢蓝色。"),
        ("The sky is blue.", "天空是蓝色的。"),
        ("Grass is green.", "草是绿色的。"),
        ("The sun is yellow.", "太阳是黄色的。"),
        ("Snow is white.", "雪是白色的。"),
        ("My bag is pink.", "我的书包是粉色的。"),
        ("Mix red and blue.", "把红色和蓝色混合。"),
        ("You get purple.", "你就得到紫色。"),
    ]),
    ("number", "数字", "🔢", [
        ("How many books do you have?", "你有几本书？"),
        ("I have five books.", "我有五本书。"),
        ("Let's count to ten.", "我们数到十。"),
        ("One, two, three...", "一、二、三……"),
        ("My number is twenty.", "我的号码是二十。"),
        ("There are twelve months.", "一年有十二个月。"),
        ("There are seven days in a week.", "一周有七天。"),
        ("I'm in Class Three.", "我在三班。"),
        ("This is my third book.", "这是我的第三本书。"),
        ("Half of the pizza is mine.", "半个披萨是我的。"),
    ]),
    ("ask", "提问", "❓", [
        ("What is this?", "这是什么？"),
        ("What is that?", "那是什么？"),
        ("Who is he?", "他是谁？"),
        ("Who is she?", "她是谁？"),
        ("Whose bag is this?", "这是谁的书包？"),
        ("Which one do you like?", "你喜欢哪一个？"),
        ("Why do you like it?", "你为什么喜欢它？"),
        ("Because it's fun.", "因为它很有趣。"),
        ("How do you go to school?", "你怎么去学校？"),
        ("I go by bus.", "我坐公交车去。"),
        ("When is your birthday?", "你的生日是什么时候？"),
        ("Where do you live?", "你住在哪里？"),
    ]),
    ("daily", "日常", "🌅", [
        ("I get up early.", "我起得早。"),
        ("I wash my face.", "我洗脸。"),
        ("I brush my teeth.", "我刷牙。"),
        ("I eat breakfast at seven.", "我七点吃早饭。"),
        ("I go to school at eight.", "我八点上学。"),
        ("I have lunch at school.", "我在学校吃午饭。"),
        ("I do homework after school.", "放学后我写作业。"),
        ("I watch TV in the evening.", "我在晚上看电视。"),
        ("I go to bed at nine.", "我九点睡觉。"),
        ("On Sunday I play outside.", "星期天我在外面玩。"),
        ("I help my mom at home.", "我在家帮妈妈。"),
        ("Weekend is my favorite.", "周末是我最喜欢的。"),
    ]),
    ("travel", "出行", "🚗", [
        ("Let's take the bus.", "我们坐公交车吧。"),
        ("The train is coming.", "火车来了。"),
        ("How do we get to the park?", "我们怎么去公园？"),
        ("Walk for five minutes.", "走五分钟。"),
        ("It's a long trip.", "这是一次长途旅行。"),
        ("Look both ways.", "两边都看看。"),
        ("Wait for the green light.", "等绿灯。"),
        ("Cross the street here.", "从这里过马路。"),
        ("Be careful!", "小心！"),
        ("I ride my bike to school.", "我骑自行车上学。"),
    ]),
    ("study", "学习", "📚", [
        ("I study English every day.", "我每天学英语。"),
        ("Let's read a story.", "我们读个故事吧。"),
        ("This word is new to me.", "这个单词我没学过。"),
        ("Please write it down.", "请写下来。"),
        ("Spell your name.", "拼出你的名字。"),
        ("Read the sentence aloud.", "朗读这个句子。"),
        ("Answer the questions.", "回答问题。"),
        ("Fill in the blanks.", "填空。"),
        ("Match the pictures.", "连线图片。"),
        ("Practice makes perfect.", "熟能生巧。"),
        ("I love learning new words.", "我喜欢学新单词。"),
    ]),
    ("nature", "自然", "🌳", [
        ("Look at the rainbow!", "看那道彩虹！"),
        ("The flowers are beautiful.", "花很美。"),
        ("Trees give us fresh air.", "树给我们新鲜空气。"),
        ("Listen to the birds.", "听鸟儿唱歌。"),
        ("The wind is blowing.", "风在吹。"),
        ("Stars twinkle at night.", "星星在夜里闪烁。"),
        ("The moon is round tonight.", "今晚的月亮很圆。"),
        ("It's spring now.", "现在是春天。"),
        ("Leaves fall in autumn.", "秋天树叶落下。"),
        ("In winter, we make a snowman.", "冬天我们堆雪人。"),
    ]),
]

def build_sentences():
    """从场景模板构建语句列表"""
    words_all = {}
    if os.path.isdir(WORDS_SHARD):
        for f in sorted(os.listdir(WORDS_SHARD)):
            arr = json.load(open(os.path.join(WORDS_SHARD, f), encoding='utf-8'))
            for w in arr: words_all[w['word']] = w
    items = []
    i = 0
    for scene_code, scene_label, scene_emoji, arr in SCENES:
        for en, zh in arr:
            i += 1
            # 抽关键词
            toks = re.findall(r"[A-Za-z]+", en.lower())
            kw = []
            seen = set()
            for t in toks:
                if len(t) < 3: continue
                if t in words_all and t not in seen:
                    kw.append({"word": t, "id": words_all[t]['id']})
                    seen.add(t)
                if len(kw) >= 3: break
            items.append({
                "id": "s%04d" % i,
                "en": en,
                "zh": zh,
                "scene": scene_label,
                "sceneCode": scene_code,
                "sceneEmoji": scene_emoji,
                "grade": (i % 3) + 1,
                "keywords": kw,
                "audio": "audio/sentence/s%04d.mp3" % i,
            })
    return items

def write_shards(items, size=100):
    out = []
    for i in range(0, len(items), size):
        part = items[i:i+size]
        fname = "shard-%03d.json" % ((i // size) + 1)
        json.dump(part, open(os.path.join(SENT_SHARD, fname), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        out.append({"path": "data/sentences/" + fname, "count": len(part)})
    return out

if __name__ == "__main__":
    items = build_sentences()
    print(f"[sent] built {len(items)} base sentences from templates")
    shards = write_shards(items)
    print(f"[sent] shards: {len(shards)}")
