#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_visuals.py — 把 emoji 返工映射与主题插画层落到 data/words/*.json
可重复执行（幂等），只改 emoji / topicIllustration / topicIllustrationLicense 三字段，
绝不碰 exampleSentence / audioWord / audioExample / forms / phrases 等，因此不影响音频。
被 tools/重跑顺序.sh 在 build 之后调用；重跑 build.py 会重置 emoji，故必须随后再跑本脚本。
"""
import json, glob, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
EMOJI_MAP_F = 'tools/emoji_fix_map.json'
TOPIC_MAP_F = 'tools/topic_map.json'

def load(p):
    with open(p, encoding='utf-8') as f: return json.load(f)

def main():
    emap = load(EMOJI_MAP_F)
    tmap = load(TOPIC_MAP_F)
    files = sorted(glob.glob('data/words/shard-*.json'))
    n_emoji = n_topic = n_total = 0
    missing_svg = set()
    for fp in files:
        arr = load(fp)
        for w in arr:
            n_total += 1
            wd = w.get('word')
            if wd in emap:
                new = emap[wd]
                if w.get('emoji') != new:
                    w['emoji'] = new; n_emoji += 1
            key = tmap.get(wd)
            if key:
                url = 'img/topic/%s.svg' % key
                if not os.path.exists(url): missing_svg.add(key)
                w['topicIllustration'] = url
                w['topicIllustrationLicense'] = 'authored-svg-scene'
                n_topic += 1
        with open(fp, 'w', encoding='utf-8') as f:
            json.dump(arr, f, ensure_ascii=False, separators=(',', ':'))
    print("词总数 %d｜emoji 改动 %d｜主题插画写入 %d" % (n_total, n_emoji, n_topic))
    if missing_svg:
        print("!! 缺失插画 SVG: %s" % sorted(missing_svg)); sys.exit(1)

if __name__ == '__main__':
    main()
