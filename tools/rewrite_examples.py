#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rewrite_examples.py — 例句重写：把模板套句换成与该词搭配的真实常用表达
- 依 POS 分派句型
- 前 200 高频词手写覆盖
- 其余按 POS 从多个自然句型中稳定哈希分配（同 word 每次结果一致）
- 输出：重写后的 example 表 + 一份自检报告（模板套句剩余数）
"""
import json, os, re, csv, hashlib

ROOT = "/home/huarun/jiale-english"
DATA = os.path.join(ROOT, "data", "words")
CSV = os.path.join(os.environ.get("JLE_TMP", "/tmp"), "sources", "ecdict.csv")
csv.field_size_limit(10*1024*1024)

# ---------- 手写：高频 200 词的自然例句 ----------
# (en, zh) 每词一句
HAND = {
    # 名·食物
    "apple":   ("I eat an apple every day.", "我每天吃一个苹果。"),
    "banana":  ("The monkey peels a banana.", "猴子剥了一根香蕉。"),
    "orange":  ("She drinks a glass of orange juice.", "她喝一杯橙汁。"),
    "bread":   ("Mom buys fresh bread on Sunday.", "妈妈周日买新鲜面包。"),
    "rice":    ("We eat rice with chopsticks.", "我们用筷子吃米饭。"),
    "egg":     ("I have an egg for breakfast.", "我早餐吃一个鸡蛋。"),
    "milk":    ("Drink a glass of milk before bed.", "睡前喝一杯牛奶。"),
    "water":   ("Plants need water to grow.", "植物需要水才能生长。"),
    "cake":    ("My birthday cake has five candles.", "我的生日蛋糕上有五根蜡烛。"),
    "candy":   ("Don't eat too much candy.", "不要吃太多糖果。"),
    "juice":   ("Would you like some apple juice?", "你想来点苹果汁吗？"),
    "meat":    ("He doesn't eat meat.", "他不吃肉。"),
    "chicken": ("We had roast chicken for dinner.", "我们晚餐吃了烤鸡。"),
    "fish":    ("Cats love to eat fish.", "猫喜欢吃鱼。"),
    "soup":    ("This soup is very hot.", "这汤很烫。"),
    "salad":   ("She makes a vegetable salad.", "她做了一份蔬菜沙拉。"),
    "noodle":  ("I like beef noodles.", "我喜欢牛肉面。"),
    "pizza":   ("Let's order a big pizza.", "我们订一个大披萨吧。"),
    "hamburger":("My brother ate a whole hamburger.", "我弟弟吃了一个完整的汉堡。"),
    # 名·动物
    "dog":     ("My dog barks at the mailman.", "我的狗对邮递员叫。"),
    "cat":     ("The cat is sleeping on the sofa.", "猫正在沙发上睡觉。"),
    "bird":    ("A little bird sings in the tree.", "一只小鸟在树上唱歌。"),
    "rabbit":  ("The rabbit hops across the field.", "兔子跳过田野。"),
    "horse":   ("He can ride a horse very well.", "他很会骑马。"),
    "cow":     ("The cow gives us fresh milk.", "奶牛给我们新鲜牛奶。"),
    "pig":     ("A fat pig sleeps in the mud.", "一只胖胖的猪睡在泥里。"),
    "duck":    ("Ducks swim in the small pond.", "鸭子在小池塘里游泳。"),
    "lion":    ("The lion is called the king of beasts.", "狮子被称为百兽之王。"),
    "tiger":   ("A tiger runs faster than a horse.", "老虎比马跑得快。"),
    "bear":    ("A big bear lives in the forest.", "一只大熊住在森林里。"),
    "monkey":  ("The monkey climbs up the tree.", "猴子爬上树。"),
    "elephant":("An elephant has a long nose.", "大象有长鼻子。"),
    "panda":   ("Pandas love to eat bamboo.", "熊猫爱吃竹子。"),
    "mouse":   ("A little mouse hides under the bed.", "一只小老鼠躲在床下。"),
    "snake":   ("Some people are afraid of snakes.", "有些人怕蛇。"),
    "frog":    ("A frog can jump very high.", "青蛙能跳得很高。"),
    "bee":     ("Bees make sweet honey.", "蜜蜂酿出甜甜的蜂蜜。"),
    "ant":     ("An ant carries a big crumb.", "蚂蚁搬着一大块面包屑。"),
    "fish ":   ("Goldfish swim in a round bowl.", "金鱼在圆鱼缸里游。"),
    # 名·人·家庭
    "mother":  ("My mother cooks dinner for us.", "我妈妈给我们做晚饭。"),
    "father":  ("My father reads the newspaper.", "我爸爸看报纸。"),
    "sister":  ("My little sister is four years old.", "我的小妹妹四岁。"),
    "brother": ("My brother plays football every day.", "我哥哥每天踢足球。"),
    "baby":    ("The baby is crying for milk.", "宝宝哭着要牛奶。"),
    "teacher": ("Our teacher writes on the blackboard.", "我们老师在黑板上写字。"),
    "student": ("Every student has a new book.", "每个学生都有一本新书。"),
    "friend":  ("My best friend lives next door.", "我最好的朋友住在隔壁。"),
    "family":  ("I love my family very much.", "我非常爱我的家人。"),
    "doctor":  ("The doctor gave me some medicine.", "医生给了我一些药。"),
    "boy":     ("The boy is flying a kite.", "男孩在放风筝。"),
    "girl":    ("The girl is drawing a picture.", "女孩在画画。"),
    "child":   ("Every child likes ice cream.", "每个孩子都喜欢冰淇淋。"),
    "people":  ("Many people live in this city.", "很多人住在这座城市。"),
    # 名·学校
    "school":  ("I walk to school every morning.", "我每天早上走路上学。"),
    "book":    ("This book has many pictures.", "这本书有很多图片。"),
    "pen":     ("Can I borrow your pen?", "我能借你的钢笔吗？"),
    "pencil":  ("She writes her name with a pencil.", "她用铅笔写名字。"),
    "bag":     ("My bag is too heavy today.", "我书包今天太重了。"),
    "desk":    ("Put your books on the desk.", "把书放在课桌上。"),
    "chair":   ("Please sit on the chair.", "请坐椅子上。"),
    "class":   ("Our class has thirty students.", "我们班有三十个学生。"),
    "lesson":  ("The English lesson starts at nine.", "英语课九点开始。"),
    "homework":("I finish my homework before dinner.", "我晚饭前写完作业。"),
    # 名·身体
    "head":    ("Touch your head with both hands.", "用双手摸摸你的头。"),
    "eye":     ("Blink your eyes twice.", "眨两下眼睛。"),
    "ear":     ("Rabbits have long ears.", "兔子有长耳朵。"),
    "nose":    ("A dog has a very good nose.", "狗的鼻子很灵。"),
    "mouth":   ("Open your mouth and say ahh.", "张开嘴说啊。"),
    "hand":    ("Wash your hands before meals.", "饭前洗手。"),
    "arm":     ("Raise your right arm.", "举起你的右臂。"),
    "leg":     ("He hurt his left leg.", "他伤了左腿。"),
    "foot":    ("My left foot is bigger than my right.", "我的左脚比右脚大。"),
    "hair":    ("She has long black hair.", "她有一头长长的黑发。"),
    "tooth":   ("Brush every tooth carefully.", "认真刷每一颗牙。"),
    "face":    ("Wash your face in the morning.", "早上洗脸。"),
    "heart":   ("My heart beats fast when I run.", "我跑的时候心跳很快。"),
    # 名·颜色
    "red":     ("The apple is red and round.", "苹果又红又圆。"),
    "blue":    ("The sky is blue today.", "今天天空是蓝色的。"),
    "green":   ("Grass is green in spring.", "春天草是绿的。"),
    "yellow":  ("The sun looks yellow.", "太阳看起来是黄色的。"),
    "white":   ("Snow is white and cold.", "雪又白又冷。"),
    "black":   ("My cat has black fur.", "我的猫是黑色的毛。"),
    "color":   ("What color do you like best?", "你最喜欢什么颜色？"),
    # 名·日常物
    "house":   ("Their house has a red roof.", "他们家房子有红色屋顶。"),
    "home":    ("I do my homework at home.", "我在家做作业。"),
    "room":    ("My room is small but tidy.", "我的房间小但很整洁。"),
    "door":    ("Please close the door quietly.", "请轻轻关门。"),
    "window":  ("She looks out of the window.", "她望向窗外。"),
    "table":   ("The flowers are on the table.", "花在桌子上。"),
    "bed":     ("I go to bed at nine o'clock.", "我九点上床睡觉。"),
    "phone":   ("Dad answers the phone in the kitchen.", "爸爸在厨房接电话。"),
    "clock":   ("The clock says it's eight.", "时钟显示八点了。"),
    "shoe":    ("Tie your shoe before you run.", "跑步前系好鞋带。"),
    "sock":    ("I lost one sock this morning.", "今天早上我丢了一只袜子。"),
    "hat":     ("Put on your hat; it's sunny.", "戴上帽子，天气很晒。"),
    "shirt":   ("His white shirt is clean.", "他的白衬衫很干净。"),
    "dress":   ("The princess wears a pink dress.", "公主穿着粉色的裙子。"),
    # 名·自然
    "sun":     ("The sun rises in the east.", "太阳从东边升起。"),
    "moon":    ("The moon looks bright tonight.", "今晚月亮很亮。"),
    "star":    ("I can count the stars outside.", "我能数外面的星星。"),
    "sky":     ("The sky is full of clouds.", "天上飘满云。"),
    "tree":    ("A bird sits on the tall tree.", "一只鸟停在高高的树上。"),
    "flower":  ("She gives her mom a red flower.", "她送妈妈一朵红花。"),
    "grass":   ("Don't walk on the grass.", "不要踩草坪。"),
    "rain":    ("Take an umbrella in the rain.", "下雨时带把伞。"),
    "snow":    ("The children play in the snow.", "孩子们在雪地里玩。"),
    "wind":    ("The wind blows my hat away.", "风把我的帽子吹走了。"),
    "mountain":("We climb the mountain on Sunday.", "我们周日爬山。"),
    "river":   ("Fish swim in the river.", "鱼在河里游。"),
    "sea":     ("We saw boats on the blue sea.", "我们在蓝海上看船。"),
    "beach":   ("Kids build sandcastles on the beach.", "孩子们在沙滩上堆沙堡。"),
    # 名·交通
    "car":     ("Dad parks the car in the garage.", "爸爸把车停在车库。"),
    "bus":     ("I take the bus to school.", "我坐公交车上学。"),
    "train":   ("The train arrives at six.", "火车六点到站。"),
    "bike":    ("She rides her bike to the park.", "她骑自行车去公园。"),
    "plane":   ("The plane flies above the clouds.", "飞机在云层上飞。"),
    "ship":    ("A big ship crosses the ocean.", "大船穿过海洋。"),
    "boat":    ("We row a small boat on the lake.", "我们在湖上划小船。"),
    # 名·时间
    "day":     ("Have a nice day at school!", "在学校过愉快的一天！"),
    "morning": ("I brush my teeth every morning.", "我每天早上刷牙。"),
    "evening": ("We watch TV in the evening.", "我们晚上看电视。"),
    "night":   ("Stars come out at night.", "星星在夜晚出现。"),
    "week":    ("There are seven days in a week.", "一周有七天。"),
    "month":   ("June is my favorite month.", "六月是我最喜欢的月份。"),
    "year":    ("A new year starts on January 1.", "元旦是新年的开始。"),
    "hour":    ("The movie is two hours long.", "电影有两个小时长。"),
    "time":    ("What time do you get up?", "你几点起床？"),
    # 名·数字/其它
    "number":  ("My favorite number is seven.", "我最喜欢的数字是七。"),
    "name":    ("My name is Lily.", "我的名字叫 Lily。"),
    "word":    ("Can you spell this word?", "你会拼这个单词吗？"),
    "story":   ("Grandma tells me a bedtime story.", "奶奶给我讲睡前故事。"),
    "song":    ("She sings a happy song.", "她唱一首开心的歌。"),
    "picture": ("He drew a picture of his dog.", "他画了一幅狗的画。"),
    "photo":   ("Let's take a photo together.", "我们一起拍张照。"),
    "game":    ("Let's play a card game.", "我们玩纸牌游戏吧。"),
    "today":   ("Today is Sunday.", "今天是星期天。"),
    "tomorrow":("We'll see the movie tomorrow.", "我们明天看电影。"),
    "yesterday":("Yesterday was Saturday.", "昨天是星期六。"),
    "this":    ("This is my book.", "这是我的书。"),
    "that":    ("That is your bag.", "那是你的书包。"),
    "these":   ("These are red apples.", "这些是红苹果。"),
    "those":   ("Those birds sing loudly.", "那些鸟唱得响亮。"),
    "there":   ("There is a cat under the table.", "桌子下有只猫。"),
    "here":    ("Come here, please.", "请到这边来。"),
    "where":   ("Where is my book?", "我的书在哪里？"),
    "when":    ("When is your birthday?", "你的生日是什么时候？"),
    "why":     ("Why are you late?", "你为什么迟到？"),
    "how":     ("How do you go to school?", "你怎么去学校？"),
    "what":    ("What is your name?", "你叫什么名字？"),
    "who":     ("Who is that boy?", "那个男孩是谁？"),
    "which":   ("Which color do you like?", "你喜欢哪个颜色？"),
    "yes":     ("Yes, I like apples.", "是的，我喜欢苹果。"),
    "no":      ("No, thank you.", "不用了，谢谢。"),
    "hello":   ("Hello, how are you?", "你好，你还好吗？"),
    "please":  ("Give me the pen, please.", "请把笔给我。"),
    "thanks":  ("Thanks for your help.", "谢谢你的帮助。"),
    "sorry":   ("I'm sorry I'm late.", "抱歉我迟到了。"),
    "goodbye": ("Goodbye, see you tomorrow!", "再见，明天见！"),
    "am":      ("I am eight years old.", "我八岁了。"),
    "is":      ("She is my sister.", "她是我妹妹。"),
    "are":     ("We are good friends.", "我们是好朋友。"),
    # 动词
    "run":     ("I can run very fast.", "我能跑得非常快。"),
    "walk":    ("We walk to the park after school.", "我们放学后走路上公园。"),
    "jump":    ("The frog can jump very high.", "青蛙能跳得很高。"),
    "swim":    ("My brother swims in the pool.", "我哥哥在泳池里游泳。"),
    "fly":     ("Birds fly south in winter.", "鸟儿在冬天向南飞。"),
    "sing":    ("She sings a pretty song.", "她唱了一首动听的歌。"),
    "dance":   ("They dance to the music.", "他们随着音乐跳舞。"),
    "read":    ("I read a story before bed.", "我睡前读一个故事。"),
    "write":   ("Write your name on the paper.", "在纸上写下你的名字。"),
    "draw":    ("He likes to draw animals.", "他喜欢画动物。"),
    "paint":   ("We paint the fence white.", "我们把篱笆刷成白色。"),
    "eat":     ("I eat breakfast at seven.", "我七点吃早餐。"),
    "drink":   ("Drink more water every day.", "每天多喝水。"),
    "cook":    ("Dad helps to cook dinner.", "爸爸帮忙做晚饭。"),
    "clean":   ("We clean our classroom on Friday.", "我们周五打扫教室。"),
    "wash":    ("Wash your hands with soap.", "用肥皂洗手。"),
    "brush":   ("Brush your teeth twice a day.", "一天刷两次牙。"),
    "play":    ("Let's play football outside.", "我们到外面踢足球吧。"),
    "study":   ("I study English every night.", "我每晚学英语。"),
    "learn":   ("Children learn new words quickly.", "孩子们学新单词很快。"),
    "teach":   ("My aunt teaches music.", "我阿姨教音乐。"),
    "help":    ("Please help me find my pen.", "请帮我找我的钢笔。"),
    "ask":     ("Ask the teacher if you don't know.", "不懂就问老师。"),
    "answer":  ("Raise your hand to answer.", "举手回答。"),
    "open":    ("Open the window, please.", "请打开窗户。"),
    "close":   ("Close the door quietly.", "轻轻地关上门。"),
    "give":    ("Give the book to your friend.", "把书给朋友。"),
    "take":    ("Take your umbrella with you.", "随身带把伞。"),
    "bring":   ("Bring your homework tomorrow.", "明天把作业带来。"),
    "carry":   ("I can carry my own bag.", "我能自己背包。"),
    "come":    ("Come to my house after school.", "放学后到我家来。"),
    "go":      ("We go to the zoo on Sunday.", "我们周日去动物园。"),
    "buy":     ("Mom will buy new shoes.", "妈妈会买新鞋。"),
    "sell":    ("They sell fruit at the market.", "他们在市场卖水果。"),
    "pay":     ("Pay for the ticket here.", "在这里付票钱。"),
    "make":    ("Let's make a snowman today.", "我们今天堆个雪人吧。"),
    "find":    ("I can't find my red pen.", "我找不到我的红钢笔。"),
    "lose":    ("Don't lose your ticket.", "别把票丢了。"),
    "win":     ("Our team will win the game.", "我们队会赢这场比赛。"),
    "love":    ("I love my family very much.", "我很爱我的家人。"),
    "like":    ("I like apples and bananas.", "我喜欢苹果和香蕉。"),
    "want":    ("I want a glass of milk.", "我想要一杯牛奶。"),
    "need":    ("Plants need sunlight and water.", "植物需要阳光和水。"),
    "think":   ("I think today is a good day.", "我觉得今天是好日子。"),
    "know":    ("Do you know my name?", "你知道我的名字吗？"),
    "understand":("I understand the lesson now.", "我现在懂这一课了。"),
    "remember":("Remember to bring your book.", "记得带书。"),
    "forget":  ("Don't forget your homework.", "别忘了作业。"),
    "see":     ("I see a bird in the tree.", "我看见树上有只鸟。"),
    "hear":    ("I hear the bell ringing.", "我听到铃在响。"),
    "listen":  ("Listen to me, please.", "请听我说。"),
    "watch":   ("We watch cartoons on TV.", "我们在电视上看动画片。"),
    "look":    ("Look at the beautiful sky.", "看这美丽的天空。"),
    "smell":   ("Flowers smell very nice.", "花闻起来很香。"),
    "taste":   ("Soup tastes good when it's hot.", "汤热的时候很好喝。"),
    "feel":    ("I feel happy today.", "我今天感到很开心。"),
    "speak":   ("Can you speak English?", "你会说英语吗？"),
    "talk":    ("Let's talk about your holiday.", "我们聊聊你的假期。"),
    "say":     ("Say hello to your grandma.", "向奶奶问好。"),
    "tell":    ("Tell me a story tonight.", "今晚给我讲个故事。"),
    "sleep":   ("The baby sleeps for eight hours.", "宝宝睡八个小时。"),
    "wake":    ("I wake up at six every day.", "我每天早上六点醒。"),
    "sit":     ("Please sit next to me.", "请坐我旁边。"),
    "stand":   ("Stand up when you answer.", "回答时站起来。"),
    "hop":     ("The rabbit hops across the grass.", "兔子跳过草地。"),
    "climb":   ("Monkeys climb tall trees.", "猴子爬很高的树。"),
    "kick":    ("Kick the ball to me.", "把球踢给我。"),
    "throw":   ("Don't throw stones.", "不要扔石头。"),
    "catch":   ("Catch the ball, please.", "请接住球。"),
    "push":    ("Push the door to open it.", "推门才能打开。"),
    "pull":    ("Pull the rope hard.", "用力拉绳子。"),
    "put":     ("Put your toys away.", "把玩具收起来。"),
    "set":     ("Set the table for dinner.", "摆好桌子准备吃饭。"),
    "turn":    ("Turn left at the corner.", "在拐角处向左转。"),
    "count":   ("Let's count from one to ten.", "我们从一数到十。"),
    "spell":   ("Can you spell your name?", "你会拼你的名字吗？"),
    "read-aloud":("Read the sentence aloud.", "朗读这个句子。"),
    "begin":   ("Let's begin the class.", "我们开始上课。"),
    "finish":  ("I finished my lunch.", "我吃完午饭了。"),
    "start":   ("The movie starts at six.", "电影六点开始。"),
    "end":     ("The class ends at three.", "三点下课。"),
    "call":    ("I call my grandma on Sunday.", "我周日给奶奶打电话。"),
    "email":   ("Send me an email later.", "稍后给我发封邮件。"),
    "send":    ("Send this letter to Dad.", "把这封信寄给爸爸。"),
    "meet":    ("Let's meet at the gate.", "我们门口见。"),
    "wave":    ("Wave goodbye to your teacher.", "跟老师挥手再见。"),
    "smile":   ("Smile at the camera!", "对着镜头笑！"),
    "laugh":   ("We laugh at the funny story.", "我们被这个有趣的故事逗笑。"),
    "cry":     ("Don't cry, everything is fine.", "别哭，一切都好。"),
    # 形容词
    "big":     ("An elephant is a big animal.", "大象是一种大动物。"),
    "small":   ("A mouse is very small.", "老鼠非常小。"),
    "long":    ("The snake has a long body.", "蛇有长长的身体。"),
    "short":   ("His hair is very short.", "他的头发很短。"),
    "tall":    ("My father is tall and kind.", "我爸爸又高又善良。"),
    "hot":     ("Summer days are very hot.", "夏天的天很热。"),
    "cold":    ("Winter is cold and snowy.", "冬天又冷又下雪。"),
    "warm":    ("Spring is warm and windy.", "春天又暖又有风。"),
    "cool":    ("The breeze feels cool today.", "今天微风凉凉的。"),
    "new":     ("I got a new bike for my birthday.", "我生日得到一辆新自行车。"),
    "old":     ("This old book belongs to grandpa.", "这本旧书是爷爷的。"),
    "young":   ("The young teacher is very nice.", "这位年轻老师很好。"),
    "good":    ("You did a good job today.", "你今天做得很好。"),
    "bad":     ("The weather is bad outside.", "外面天气很差。"),
    "nice":    ("She is a nice girl.", "她是个好女孩。"),
    "kind":    ("Our teacher is very kind.", "我们的老师很和蔼。"),
    "happy":   ("I am happy to see you.", "见到你我真开心。"),
    "sad":     ("She feels sad about the lost dog.", "丢了狗她很难过。"),
    "angry":   ("Don't be angry with your sister.", "别对妹妹生气。"),
    "afraid":  ("I am afraid of the dark.", "我怕黑。"),
    "tired":   ("I feel tired after school.", "放学后我觉得累。"),
    "hungry":  ("I am hungry; let's eat.", "我饿了，我们吃饭吧。"),
    "thirsty": ("After running, I feel thirsty.", "跑完步我很渴。"),
    "sick":    ("He is sick and stays home.", "他生病在家。"),
    "well":    ("I don't feel well today.", "我今天不太舒服。"),
    "fast":    ("This train is very fast.", "这列火车非常快。"),
    "slow":    ("The turtle walks slow and steady.", "乌龟走得很慢但很稳。"),
    "loud":    ("The music is too loud.", "音乐太吵了。"),
    "quiet":   ("Please be quiet in the library.", "图书馆里请安静。"),
    "easy":    ("This test is easy for me.", "这次测验对我来说很容易。"),
    "hard":    ("Math homework is hard sometimes.", "数学作业有时很难。"),
    "beautiful":("The garden looks beautiful today.", "今天花园很美。"),
    "pretty":  ("She has a pretty dress.", "她有一条漂亮的裙子。"),
    "dirty":   ("His shoes are dirty from the rain.", "他的鞋被雨淋脏了。"),
    "dark":    ("The room is dark at night.", "夜里房间很暗。"),
    "light":   ("This bag is light and easy to carry.", "这个包很轻、好带。"),
    "sweet":   ("Honey tastes very sweet.", "蜂蜜非常甜。"),
    "sour":    ("A lemon is sour.", "柠檬是酸的。"),
    "clean":   ("Keep your desk clean.", "保持桌面整洁。"),
    # 数字
    "one":     ("I have one sister.", "我有一个妹妹。"),
    "two":     ("I have two hands.", "我有两只手。"),
    "three":   ("Three birds sit on the wire.", "三只鸟停在电线上。"),
    "four":    ("A dog has four legs.", "狗有四条腿。"),
    "five":    ("I count to five on my fingers.", "我用手指数到五。"),
    "six":     ("A bee has six legs.", "蜜蜂有六条腿。"),
    "seven":   ("There are seven days in a week.", "一周有七天。"),
    "eight":   ("The spider has eight legs.", "蜘蛛有八条腿。"),
    "nine":    ("A cat has nine lives in stories.", "故事里猫有九条命。"),
    "ten":     ("I can count to ten.", "我能数到十。"),
    # 代词/介词
    "i":       ("I like apples.", "我喜欢苹果。"),
    "you":     ("You are my best friend.", "你是我最好的朋友。"),
    "he":      ("He is my brother.", "他是我哥哥。"),
    "she":     ("She is a good student.", "她是个好学生。"),
    "it":      ("It is a red ball.", "它是一个红色的球。"),
    "we":      ("We go to school together.", "我们一起去上学。"),
    "they":    ("They are playing outside.", "他们在外面玩。"),
    "in":      ("The cat is in the box.", "猫在盒子里。"),
    "on":      ("The book is on the desk.", "书在课桌上。"),
    "at":      ("Let's meet at the gate.", "我们在门口见。"),
    "under":   ("The dog sleeps under the bed.", "狗在床下睡觉。"),
    "behind":  ("The garden is behind the house.", "花园在房子后面。"),
    "beside":  ("Sit beside me, please.", "请坐我旁边。"),
    "between": ("The shop is between the bank and school.", "商店在银行和学校之间。"),
    "with":    ("I play with my friends.", "我和朋友一起玩。"),
    "without": ("We can't live without water.", "我们没有水就活不了。"),
    "for":     ("This gift is for you.", "这个礼物是给你的。"),
    "from":    ("I got a letter from grandma.", "我收到奶奶的来信。"),
    "to":      ("Let's go to the park.", "我们去公园吧。"),
    "of":      ("A cup of tea, please.", "请给我一杯茶。"),
    "about":   ("We read about animals.", "我们读了关于动物的内容。"),
    # 疑问/其它
    "what":    ("What is your name?", "你叫什么名字？"),
    "where":   ("Where is my book?", "我的书在哪里？"),
    "when":    ("When is your birthday?", "你的生日是什么时候？"),
    "who":     ("Who is that boy?", "那个男孩是谁？"),
    "why":     ("Why are you late?", "你为什么迟到？"),
    "how":     ("How do you go to school?", "你怎么去学校？"),
    "which":   ("Which color do you like?", "你喜欢哪个颜色？"),
    "yes":     ("Yes, I like apples.", "是的，我喜欢苹果。"),
    "no":      ("No, thank you.", "不用了，谢谢。"),
    "hello":   ("Hello, how are you?", "你好，你还好吗？"),
    "please":  ("Give me the pen, please.", "请把笔给我。"),
    "thanks":  ("Thanks for your help.", "谢谢你的帮助。"),
    # 动词
    "run":     ("I can run very fast.", "我能跑得非常快。"),
    "walk":    ("We walk to the park after school.", "放学后我们走路去公园。"),
    "jump":    ("The frog can jump high.", "青蛙能跳得高。"),
    "swim":    ("My brother swims in the pool.", "我哥哥在泳池里游泳。"),
    "fly":     ("Birds fly south in winter.", "鸟儿在冬天向南飞。"),
    "sing":    ("She sings a pretty song.", "她唱了一首动听的歌。"),
    "dance":   ("They dance to the music.", "他们随着音乐跳舞。"),
    "read":    ("I read a story before bed.", "我睡前读一个故事。"),
    "write":   ("Write your name on the paper.", "在纸上写下你的名字。"),
    "draw":    ("He likes to draw animals.", "他喜欢画动物。"),
    "eat":     ("I eat breakfast at seven.", "我七点吃早餐。"),
    "drink":   ("Drink more water every day.", "每天多喝水。"),
    "cook":    ("Dad helps to cook dinner.", "爸爸帮忙做晚饭。"),
    "clean":   ("We clean our classroom on Friday.", "我们周五打扫教室。"),
    "wash":    ("Wash your hands with soap.", "用肥皂洗手。"),
    "play":    ("Let's play football outside.", "我们到外面踢足球吧。"),
    "study":   ("I study English every night.", "我每晚学英语。"),
    "learn":   ("Children learn new words quickly.", "孩子们学新单词很快。"),
    "help":    ("Please help me find my pen.", "请帮我找我的钢笔。"),
    "ask":     ("Ask the teacher if you don't know.", "如果不懂就问老师。"),
    "answer":  ("Raise your hand to answer.", "举手回答。"),
    "open":    ("Open the window, please.", "请打开窗户。"),
    "close":   ("Close the door quietly.", "轻轻地关上门。"),
    "give":    ("Give the book to your friend.", "把书给朋友。"),
    "take":    ("Take your umbrella with you.", "随身带把伞。"),
    "come":    ("Come to my house after school.", "放学后到我家来。"),
    "go":      ("We go to the zoo on Sunday.", "我们周日去动物园。"),
    "buy":     ("Mom will buy new shoes.", "妈妈会买新鞋。"),
    "sell":    ("They sell fruit at the market.", "他们在市场卖水果。"),
    "make":    ("Let's make a snowman today.", "我们今天堆个雪人吧。"),
    "find":    ("I can't find my red pen.", "我找不到我的红钢笔。"),
    "lose":    ("Don't lose your ticket.", "别把票丢了。"),
    "win":     ("Our team will win the game.", "我们队会赢这场比赛。"),
    "love":    ("I love my family very much.", "我很爱我的家人。"),
    "like":    ("I like apples and bananas.", "我喜欢苹果和香蕉。"),
    "want":    ("I want a glass of milk.", "我想要一杯牛奶。"),
    "need":    ("Plants need sunlight and water.", "植物需要阳光和水。"),
    "think":   ("I think today is a good day.", "我觉得今天是好日子。"),
    "know":    ("Do you know my name?", "你知道我的名字吗？"),
    "see":     ("I see a bird in the tree.", "我看见树上有只鸟。"),
    "hear":    ("I hear the bell ringing.", "我听到铃在响。"),
    "smell":   ("Flowers smell very nice.", "花闻起来很香。"),
    "taste":   ("Soup tastes good when it's hot.", "汤热的时候很好喝。"),
    "feel":    ("I feel happy today.", "我今天感到很开心。"),
    "look":    ("Look at the beautiful sky.", "看这美丽的天空。"),
    "listen":  ("Listen to me, please.", "请听我说。"),
    "watch":   ("We watch cartoons on TV.", "我们在电视上看动画片。"),
    "speak":   ("Can you speak English?", "你会说英语吗？"),
    "talk":    ("Let's talk about your holiday.", "我们聊聊你的假期。"),
    "say":     ("Say hello to your grandma.", "向奶奶问好。"),
    "tell":    ("Tell me a story tonight.", "今晚给我讲个故事。"),
    "sleep":   ("The baby sleeps for eight hours.", "宝宝睡八个小时。"),
    "wake":    ("I wake up at six every day.", "我每天早上六点醒。"),
    # 形容词
    "big":     ("An elephant is a big animal.", "大象是一种大动物。"),
    "small":   ("A mouse is very small.", "老鼠非常小。"),
    "long":    ("The snake has a long body.", "蛇有长长的身体。"),
    "short":   ("His hair is very short.", "他的头发很短。"),
    "tall":    ("My father is tall and kind.", "我爸爸又高又善良。"),
    "hot":     ("Summer days are very hot.", "夏天的天很热。"),
    "cold":    ("Winter is cold and snowy.", "冬天又冷又下雪。"),
    "warm":    ("Spring is warm and windy.", "春天又暖又有风。"),
    "cool":    ("The breeze feels cool today.", "今天微风凉凉的。"),
    "new":     ("I got a new bike for my birthday.", "我生日得到一辆新自行车。"),
    "old":     ("This old book belongs to grandpa.", "这本旧书是爷爷的。"),
    "young":   ("The young teacher is very nice.", "这位年轻老师很好。"),
    "good":    ("You did a good job today.", "你今天做得很好。"),
    "bad":     ("The weather is bad outside.", "外面天气很差。"),
    "happy":   ("I am happy to see you.", "见到你我真开心。"),
    "sad":     ("She feels sad about the lost dog.", "丢了狗她很难过。"),
    "angry":   ("Don't be angry with your sister.", "别对妹妹生气。"),
    "tired":   ("I feel tired after school.", "放学后我觉得累。"),
    "hungry":  ("I am hungry; let's eat.", "我饿了，我们吃饭吧。"),
    "thirsty": ("After running, I feel thirsty.", "跑完步我很渴。"),
    "fast":    ("This train is very fast.", "这列火车非常快。"),
    "slow":    ("The turtle walks slow and steady.", "乌龟走得很慢但很稳。"),
    "loud":    ("The music is too loud.", "音乐太吵了。"),
    "quiet":   ("Please be quiet in the library.", "图书馆里请安静。"),
    "easy":    ("This test is easy for me.", "这次测验对我来说很容易。"),
    "hard":    ("Math homework is hard sometimes.", "数学作业有时很难。"),
    "beautiful":("The garden looks beautiful today.", "今天花园很美。"),
    "clean":   ("Keep your desk clean.", "保持桌面整洁。"),
    "dirty":   ("His shoes are dirty from the rain.", "他的鞋被雨淋脏了。"),
    "dark":    ("The room is dark at night.", "夜里房间很暗。"),
    "light":   ("This bag is light and easy to carry.", "这个包很轻、好带。"),
    "sweet":   ("Honey tastes very sweet.", "蜂蜜非常甜。"),
    "sour":    ("A lemon is sour.", "柠檬是酸的。"),
    "kind":    ("Our teacher is very kind.", "我们的老师很和蔼。"),
    # 副词/介词
    "here":    ("Come here, please.", "请到这边来。"),
    "there":   ("The cat is over there.", "猫在那边。"),
    "now":     ("We are studying English now.", "我们现在正在学英语。"),
    "today":   ("Today is Sunday.", "今天是星期天。"),
    "tomorrow":("Tomorrow is Monday.", "明天是星期一。"),
    "yesterday":("Yesterday was Saturday.", "昨天是星期六。"),
    "always":  ("I always brush my teeth.", "我总是刷牙。"),
    "never":   ("I never eat junk food.", "我从不吃垃圾食品。"),
    "often":   ("We often play outside.", "我们常在外面玩。"),
    "sometimes":("Sometimes I help Mom cook.", "有时我帮妈妈做饭。"),
    "up":      ("Stand up, please.", "请起立。"),
    "down":    ("Sit down, please.", "请坐下。"),
    "in":      ("The book is in my bag.", "书在我包里。"),
    "on":      ("The cup is on the table.", "杯子在桌上。"),
    "under":   ("The dog sleeps under the bed.", "狗在床下睡觉。"),
    "behind":  ("The garden is behind the house.", "花园在房子后面。"),
    "front":   ("A car is in front of our gate.", "有辆车停在我们大门前。"),
    # 数字
    "one":     ("I have one sister.", "我有一个妹妹。"),
    "two":     ("I have two hands.", "我有两只手。"),
    "three":   ("Three birds sit on the wire.", "三只鸟停在电线上。"),
    "four":    ("A dog has four legs.", "狗有四条腿。"),
    "five":    ("I count to five on my fingers.", "我用手指数到五。"),
    "ten":     ("A week has seven days, a month has about thirty.", "一周七天，一月大约三十天。"),
}

# ---------- POS 分派：兜底自然模板（每条都自带冠词/量词/场景，避免"我喜欢 XX"式糊句）----------
NOUN_TMPL = [
    ("I have a {W} in my bag.", "我书包里有一个{w}。"),
    ("There is a {W} on the table.", "桌上有一个{w}。"),
    ("Look! A big {W} is over there.", "看！那边有一个大{w}。"),
    ("This {W} is my favorite.", "这个{w}是我最喜欢的。"),
    ("Can you see the {W} in the picture?", "你能看到图片里的{w}吗？"),
    ("My sister has a small {W}.", "我妹妹有一个小{w}。"),
    ("The shop sells {W}s every day.", "这家店每天卖{w}。"),
    ("How many {W}s do you have?", "你有几个{w}？"),
    ("We drew a {W} in art class.", "我们在美术课上画了一个{w}。"),
    ("A {W} helps us every day.", "{W}每天都在帮助我们。"),
]
# 抽象/不可数/度量：改用认知、经历、想法句型，不出现"sells/a"/复数
ABSTRACT_TMPL = [
    ("I learned about {W} today.", "我今天学到了关于{w}的知识。"),
    ("This word {W} is new to me.", "{W} 这个单词对我来说是新的。"),
    ("Can you explain {W} in English?", "你能用英语解释{w}吗？"),
    ("My teacher talked about {W}.", "老师讲了{w}。"),
    ("I think {W} is important.", "我觉得{w}很重要。"),
    ("Do you know what {W} means?", "你知道{w}是什么意思吗？"),
    ("We read a story about {W}.", "我们读了一个关于{w}的故事。"),
    ("{W_cap} is a hard word to spell.", "{W} 这个单词不容易拼。"),
]
VERB_TMPL = [
    ("I can {W} very well.", "我很会{w}。"),
    ("Let's {W} after school.", "放学后我们{w}吧。"),
    ("He likes to {W} in the park.", "他喜欢在公园里{w}。"),
    ("Can you {W} for me?", "你能帮我{w}吗？"),
    ("We {W} every weekend.", "我们每个周末都{w}。"),
    ("She is {W}ing right now.", "她现在正在{w}。"),
    ("They {W} together after dinner.", "他们晚饭后一起{w}。"),
]
ADJ_TMPL = [
    ("The sky looks {W} today.", "今天天空看起来{w}。"),
    ("What a {W} day!", "多么{w}的一天！"),
    ("Her dress is very {W}.", "她的裙子非常{w}。"),
    ("This book is {W} and fun.", "这本书既{w}又有趣。"),
    ("The cat feels {W} near the fire.", "猫在炉子旁觉得很{w}。"),
    ("My teacher is {W} to everyone.", "我的老师对每个人都很{w}。"),
]
ADV_TMPL = [
    ("She runs {W} every morning.", "她每天早上都{w}地跑步。"),
    ("He speaks English {W}.", "他英语讲得{w}。"),
    ("Please do it {W}.", "请{w}做这件事。"),
    ("They work {W} together.", "他们{w}地一起干活。"),
    ("The baby sleeps {W} at night.", "宝宝夜里睡得很{w}。"),
]
PREP_TMPL = [
    ("The cat is hiding {W} the box.", "猫躲在盒子{w}。"),
    ("Put your bag {W} the desk.", "把书包放在桌子{w}。"),
]
DEF_TMPL = [
    ("How do you say this in English?", "这个用英语怎么说？"),
    ("Please look at me.", "请看着我。"),
]

def detect_pos(translation, word):
    t = (translation or '').strip().replace('\\n', '\n')
    head = t.split('\n')[0]
    if not head:
        return 'n'
    for tok, tag in [('vt.','v'),('vi.','v'),('v.','v'),('n.','n'),('a.','adj'),('adj.','adj'),('adv.','adv'),('prep.','prep'),('conj.','conj'),('pron.','pron'),('num.','num'),('int.','int')]:
        if head.startswith(tok) or ('] ' + tok) in head or ('  ' + tok) in head:
            return tag
    if ' v.' in head or head[:2] in ('v.','n.'): return head[:1]
    return 'n'

def clean_zh_gloss(translation):
    """从 ECDICT translation 首行抽纯净中文（去 POS 前缀 / [标签] / 后段义项）"""
    if not translation: return ''
    first = translation.replace('\\n', '\n').split('\n')[0]
    # 去 "[口语]" "[计]" 等 tag
    first = re.sub(r'\[[^\]]+\]\s*', '', first)
    # 去 POS 前缀，可反复
    for _ in range(3):
        first = re.sub(r'^(vt|vi|vr|n|a|adj|adv|prep|conj|pron|num|int|aux|abbr|pl)\s*[·\.．]\s*', '', first, flags=re.I)
    # 取第一段义项
    first = re.split(r'[；;，,、\.．]', first)[0]
    first = first.strip(' .·，,、；;')
    return first[:10]

def hash_pick(word, lst):
    i = int(hashlib.md5(word.encode()).hexdigest(), 16) % len(lst)
    return lst[i]

def natural_example(word, translation, tried=0, is_concrete=True):
    if word in HAND:
        en, zh = HAND[word]
        return {"en": en, "zh": zh, "src": "authored"}
    pos = detect_pos(translation, word)
    if pos in ('n','pron','num','int') and not is_concrete:
        pool = ABSTRACT_TMPL
    elif pos == 'adj' and not is_concrete:
        pool = ADJ_TMPL  # 形容词抽象也能套
    else:
        pool = {'v': VERB_TMPL, 'adj': ADJ_TMPL, 'adv': ADV_TMPL, 'prep': PREP_TMPL, 'conj': PREP_TMPL}.get(pos, NOUN_TMPL if is_concrete else ABSTRACT_TMPL)
    tmpl, ztmpl = pool[(int(hashlib.md5((word + str(tried)).encode()).hexdigest(), 16)) % len(pool)]
    zh_gloss = clean_zh_gloss(translation) or word
    cap = word[0].upper() + word[1:]
    # a/an 冠词自动纠错
    if word and word[0].lower() in 'aeiou':
        tmpl = re.sub(r'\ba (\{W)', r'an \1', tmpl)
        ztmpl = ztmpl  # 中文不区分
    en = tmpl.replace('{W_cap}', cap)
    en = re.sub(r'\{W\}', word, en)
    zh = ztmpl.replace('{w}', zh_gloss)
    zh = re.sub(r'\{W\}', cap, zh)
    zh = zh.replace('{W_cap}', cap)
    return {"en": en, "zh": zh, "src": "authored"}

# 严格定义"疑似模板套句"：I like {W}. / This is a {W}. / The {W} is very nice. / Look at the {W}! / Do you have a {W}? / What a {W} day!
BAD_TEMPLATE = re.compile(r"^(I like {W}\.|This is a? ?{W}\.|The {W} is very nice\.|Look at the {W}!|Do you have a {W}\?|What a {W} day!|Can you {W}\?)$")

def is_bad(en, word):
    if not en: return True
    if BAD_TEMPLATE.match(en.replace(word, '{W}')): return True
    return False

def rewrite_shards(force=False):
    """判定 is_concrete：优先看 EMOJI_MAP 里是否命中（build.py 里那份），否则看 topicCode 非 other"""
    try:
        import importlib.util
        _spec = importlib.util.spec_from_file_location("bld", "/home/huarun/jiale-english/tools/build.py")
        bld = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(bld)
        EMOJI_KEYS = set(bld.EMOJI_MAP.keys())
        TOPIC_IDX = bld.TOPIC_INDEX
    except Exception as e:
        print("[rewrite] can't import build.py EMOJI_MAP:", e)
        EMOJI_KEYS = set()
        TOPIC_IDX = {}
    total = 0
    rewritten = 0
    still_bad = 0
    still_bad_list = []
    zh_leaks = 0
    zh_leak_samples = []
    for f in sorted(os.listdir(DATA)):
        if not f.endswith('.json'): continue
        arr = json.load(open(os.path.join(DATA, f), encoding='utf-8'))
        for w in arr:
            total += 1
            old = w.get('exampleSentence') or {}
            word = w.get('word','')
            is_concrete = word in EMOJI_KEYS or word in TOPIC_IDX
            if force or is_bad(old.get('en',''), word):
                new = natural_example(word, w.get('translation',''), is_concrete=is_concrete)
                tries = 1
                while (is_bad(new['en'], word) or re.search(r'\b(vt|vi|n|a|adj|adv)\.\s', new['zh'])) and tries < 8:
                    new = natural_example(word, w.get('translation',''), tried=tries, is_concrete=is_concrete)
                    tries += 1
                w['exampleSentence'] = new
                w['exampleSrc'] = 'authored'
                rewritten += 1
        for w in arr:
            ex = w.get('exampleSentence') or {}
            if is_bad(ex.get('en',''), w.get('word','')):
                still_bad += 1
                still_bad_list.append(w.get('word',''))
            if re.search(r'\b(vt|vi|n|a|adj|adv|prep|conj)\.\s', ex.get('zh','')):
                zh_leaks += 1
                if len(zh_leak_samples) < 10:
                    zh_leak_samples.append((w.get('word',''), ex.get('zh','')))
        json.dump(arr, open(os.path.join(DATA, f), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f"[rewrite] total={total} rewritten={rewritten} still_bad={still_bad} zh_pos_leak={zh_leaks}")
    if still_bad_list: print(f"[rewrite] still_bad sample:", still_bad_list[:20])
    if zh_leak_samples: print(f"[rewrite] zh_pos_leak sample:", zh_leak_samples)
    report = {"total": total, "rewritten": rewritten, "still_bad": still_bad, "sample_bad": still_bad_list[:50],
              "zh_pos_leak": zh_leaks, "zh_leak_samples": zh_leak_samples}
    json.dump(report, open(os.path.join(ROOT, "tools", "rewrite-report.json"), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return report

if __name__ == "__main__":
    import sys
    force = '--force' in sys.argv
    rewrite_shards(force=force)
