#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""refresh_index.py — 只重算 data/index.json 的展示数字，不碰任何分片/例句/音频。
独立入口：绝不调用 build.py（那会重写 word 分片、把例句返工重置回通用模板）。
重算项：counts（词/句/故事，按分片实际记录数）、audioCount（磁盘四目录 mp3 实数）、
imgCount（img/wikimedia 真图数，当前诚实为 0）、每个分片项的 count、builtAt。
用法：python3 tools/refresh_index.py [--dry]   （--dry 只打印不落盘）
"""
import json, glob, os, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDX = os.path.join(ROOT, "data", "index.json")
# audioCount 口径 = word+example+sentence+story+phrase+letter 六目录内 .mp3 实测合计；
# 不含测试工具音 audio/test-tone.mp3（audio/ 根、非内容目录）
AUDIO_DIRS = ("audio/word", "audio/example", "audio/sentence", "audio/story", "audio/phrase", "audio/letter")


def count_audio():
    n = 0
    per = {}
    for d in AUDIO_DIRS:
        p = os.path.join(ROOT, d)
        c = len([f for f in os.listdir(p) if f.endswith('.mp3')]) if os.path.isdir(p) else 0
        per[d] = c
        n += c
    return n, per


def count_real_images():
    # 真插画口径 = img/word 与 img/sentence 下的形象插画（png/webp/jpg），不含 img/letter 首字块与 img/topic 图标
    n = 0
    for d in ("img/word", "img/sentence"):
        p = os.path.join(ROOT, d)
        if os.path.isdir(p):
            n += len([f for f in os.listdir(p) if f.lower().endswith((".png", ".webp", ".jpg", ".jpeg"))])
    return n


def shard_records(kind):
    total = 0
    counts = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", kind, "shard-*.json"))):
        arr = json.load(open(f, encoding='utf-8'))
        cnt = len(arr) if isinstance(arr, list) else len(arr.get('items', []))
        counts.append(cnt); total += cnt
    return total, counts


def count_letters():
    """letterCount = data/letters.json items 条数（字母模块条目，应恒为 26）。"""
    p = os.path.join(ROOT, "data", "letters.json")
    if not os.path.exists(p):
        return 0
    d = json.load(open(p, encoding='utf-8'))
    return len(d.get('items', [])) if isinstance(d, dict) else len(d)


def count_visuals():
    """故事/语句分镜插画计数（独立字段，不并入 imgCount 口径——imgCount 只数 img/word+img/sentence 真插画）。
    storyVisualCount = 有 image 的故事行数；sentenceVisualCount = 有 images 的语句数。"""
    story = 0
    for f in glob.glob(os.path.join(ROOT, "data", "stories", "shard-*.json")):
        for st in json.load(open(f, encoding='utf-8')):
            story += sum(1 for ln in st.get('lines', []) if ln.get('image'))
    sent = 0
    for f in glob.glob(os.path.join(ROOT, "data", "sentences", "shard-*.json")):
        for s in json.load(open(f, encoding='utf-8')):
            if s.get('images'):
                sent += 1
    return story, sent


def main():
    dry = '--dry' in sys.argv
    index = json.load(open(IDX, encoding='utf-8'))
    before = dict(audioCount=index.get('audioCount'), imgCount=index.get('imgCount'),
                  letterCount=index.get('letterCount'), counts=index.get('counts'))

    w, wcounts = shard_records('words')
    s, scounts = shard_records('sentences')
    t, tcounts = shard_records('stories')
    audio_n, _ = count_audio()
    img_n = count_real_images()
    letter_n = count_letters()
    story_vis, sent_vis = count_visuals()

    index.setdefault('counts', {}).update({'words': w, 'sentences': s, 'stories': t})
    index['audioCount'] = audio_n
    index['imgCount'] = img_n
    index['letterCount'] = letter_n
    index['storyVisualCount'] = story_vis
    index['sentenceVisualCount'] = sent_vis
    index['builtAt'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    # 刷新每个分片项的 count（保持 path 不变）
    for kind, ccounts in (('words', wcounts), ('sentences', scounts), ('stories', tcounts)):
        for entry, c in zip(index.get(kind, []), ccounts):
            if isinstance(entry, dict):
                entry['count'] = c

    print("刷新前:", before)
    print("刷新后: audioCount=%d imgCount=%d letterCount=%d counts=%s" % (audio_n, img_n, letter_n, index['counts']))
    if dry:
        print("(--dry 未落盘)")
        return
    with open(IDX, 'w', encoding='utf-8') as f:
        json.dump(index, f, ensure_ascii=False, indent=2)
    print("已写 data/index.json")


if __name__ == '__main__':
    main()
