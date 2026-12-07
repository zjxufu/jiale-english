#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_story_anim.py — 给 data/stories/*.json 批量写入动画标记（缺陷三）
每篇：scene（场景背景 key）；每行：fx（动画 token 数组）。
t0001 为手调纵切样板，其余按内容确定性推导。幂等：重跑覆盖 scene/fx 两字段，
不碰 en/zh/audio/vocab/quiz，因此不影响音频。重跑 build_stories 后须再跑本脚本。
token 取值须与 js/app.js lineFx()/applyStageFx() 及 css/style.css @keyframes 对齐：
  slide-l slide-r bob pop wiggle glow   场景: bg-forest bg-sky bg-night bg-city bg-room bg-sea bg-school bg-default
"""
import json, glob, re, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

TOPIC_SCENE = {
    'animals': 'bg-forest', 'nature': 'bg-forest', 'transport': 'bg-city', 'school': 'bg-school',
    'home': 'bg-room', 'family': 'bg-room', 'clothing': 'bg-room', 'food': 'bg-room',
    'feeling': 'bg-sky', 'action': 'bg-sky', 'time': 'bg-night', 'numbers': 'bg-default', 'colors': 'bg-default',
}
# t0001 纵切样板：每行手调 fx（首行入场、命中生词脉冲、动作句抖动）
T0001_FX = [
    ['slide-l', 'bob', 'pop'],
    ['slide-r', 'pop', 'glow'],
    ['slide-l', 'bob', 'wiggle'],
    ['slide-r', 'bob', 'pop', 'glow'],
    ['slide-l', 'pop', 'wiggle'],
    ['slide-r', 'bob', 'pop'],
    ['slide-l', 'bob', 'glow'],
]

def scene_of(st):
    t = st.get('topicCode') or ''
    if t in TOPIC_SCENE:
        return TOPIC_SCENE[t]
    em = st.get('emoji') or ''
    if re.search(r'[🌙⭐🌌🌛]', em): return 'bg-night'
    if re.search(r'[🌊🏝⛵🐟🦈]', em): return 'bg-sea'
    if re.search(r'[🌲🌳🍄🦋🐝]', em): return 'bg-forest'
    if re.search(r'[🏙🚗🚌🚇🏢🚦]', em): return 'bg-city'
    return 'bg-default'

def line_fx(st, ln, i, n):
    if st['id'] == 't0001':
        return T0001_FX[i] if i < len(T0001_FX) else (['slide-l', 'bob', 'pop'] if i % 2 else ['slide-r', 'bob', 'pop'])
    fx = ['slide-l' if i % 2 else 'slide-r', 'pop' if i == 0 else 'bob']
    en = (ln.get('en') or '').lower()
    voc = {v.get('word', '').lower() for v in (st.get('vocab') or []) if v.get('word')}
    if voc and any(w.strip('.,!?') in voc for w in re.findall(r"[a-z']+", en)):
        fx.append('glow')
    if re.search(r'\b(run|jump|dance|play|hop|kick)\b', en):
        fx.append('wiggle')
    return fx

def main():
    files = sorted(glob.glob('data/stories/shard-*.json'))
    before = sum(os.path.getsize(f) for f in files)
    stories = lines = markers = 0
    for f in files:
        arr = json.load(open(f, encoding='utf-8'))
        for st in arr:
            st['scene'] = scene_of(st)
            for i, ln in enumerate(st.get('lines') or []):
                ln['fx'] = line_fx(st, ln, i, len(st.get('lines') or []))
                lines += 1; markers += len(ln['fx'])
            stories += 1
        json.dump(arr, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    after = sum(os.path.getsize(f) for f in files)
    print("故事 %d 篇｜行 %d｜fx 标记 %d｜均句 %.2f｜均标记/句 %.2f" % (
        stories, lines, markers, lines / max(1, stories), markers / max(1, lines)))
    print("data/stories 体积 %dB → %dB (+%.1f%%)" % (before, after, (after - before) / max(1, before) * 100))

if __name__ == '__main__':
    main()
