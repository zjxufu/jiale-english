#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_emoji_svg.py — 为无 emoji 的词生成主题色块 + 首字母 SVG（作为 imageUrl 兜底）
放在 img/letter/ 目录，前端可在 imageUrl 命中时用图；否则显示 emoji
"""
import os, json, re

ROOT = "/home/huarun/brightstart-english"
OUT = os.path.join(ROOT, "img", "letter")
DATA = os.path.join(ROOT, "data", "words")
os.makedirs(OUT, exist_ok=True)

# 主题色板
TOPIC_COLOR = {
    "animals":  ("#ffd6a5", "#7a4f1a"),
    "food":     ("#ffadad", "#8f2a2a"),
    "family":   ("#bdb2ff", "#4a3a9c"),
    "school":   ("#a0c4ff", "#1e4a8a"),
    "colors":   ("#ffc6ff", "#8f2f8f"),
    "body":     ("#fdffb6", "#8f7a1a"),
    "nature":   ("#9bf6ff", "#1e7c85"),
    "transport":("#caffbf", "#237c46"),
    "home":     ("#ffc8a2", "#8f4a20"),
    "clothing": ("#b8e0ff", "#22558a"),
    "action":   ("#ffe5a8", "#8a6620"),
    "feeling":  ("#ffcfdf", "#8f2a5a"),
    "time":     ("#d0f4de", "#1a7040"),
    "numbers":  ("#e0bbe4", "#5c2a70"),
    "other":    ("#dfe7fd", "#283763"),
}

def svg_path(word, id_):
    return f"img/letter/{id_}.svg"

def make_svg(word, topic):
    bg, fg = TOPIC_COLOR.get(topic, TOPIC_COLOR["other"])
    first = word[0].upper() if word else "?"
    # SVG 128×128，圆角矩背景 + 大字首字母
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
<rect width="128" height="128" rx="24" fill="{bg}"/>
<text x="64" y="86" font-family="-apple-system, PingFang SC, sans-serif" font-size="72" font-weight="900" fill="{fg}" text-anchor="middle">{first}</text>
</svg>
'''

def main():
    count = 0
    for f in sorted(os.listdir(DATA)):
        if not f.endswith('.json'): continue
        p = os.path.join(DATA, f)
        arr = json.load(open(p, encoding='utf-8'))
        for w in arr:
            wd = w.get('word','')
            if not wd: continue
            svg = make_svg(wd, w.get('topicCode','other'))
            outp = os.path.join(ROOT, svg_path(wd, w['id']))
            with open(outp, 'w', encoding='utf-8') as g:
                g.write(svg)
            # 改名：不再叫 imageUrl 抢主显位；叫 fallbackImageUrl，仅在 emoji 缺失时前端才用
            w['fallbackImageUrl'] = svg_path(wd, w['id'])
            w['fallbackLicense'] = 'authored-svg-letter'
            # 真插画字段留空，未来接图才填
            w.setdefault('realImageUrl', None)
            w.setdefault('imgLicense', None)
            w.setdefault('imgSource', None)
            # 清掉旧的 imageUrl 假覆盖字段
            w.pop('imageUrl', None)
            count += 1
        json.dump(arr, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f"[svg-letter] generated {count} SVGs, written as fallbackImageUrl")

if __name__ == "__main__":
    main()
