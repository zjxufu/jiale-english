#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_precache.py — 生成 sw.js 的高频词离线预缓存清单（预制 mp3 主线 · 缺陷一）
默认：打印 AUDIO_PRECACHE 的 JS 数组（200 条最高频词 mp3 路径）。
--size：只打印这些文件的合计体积(MB)。
被 tools/重跑顺序.sh 在需要刷新预缓存时手动调用；结果手工/脚本写入 sw.js 的 AUDIO_PRECACHE。
"""
import json, glob, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
N = 200

def load_words():
    ws = []
    for f in sorted(glob.glob('data/words/shard-*.json')):
        ws += json.load(open(f, encoding='utf-8'))
    return ws

def rank(w):
    v = w.get('bnc')
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().isdigit():
        return int(v)
    return 10 ** 9  # 无频次的排最后

def paths():
    out = []
    for w in sorted(load_words(), key=rank)[:N]:
        p = w.get('audioWord')
        if p and os.path.exists(p):
            out.append(p)
    return out

def main():
    ps = paths()
    if '--size' in sys.argv:
        total = sum(os.path.getsize(p) for p in ps)
        print("%.2f" % (total / 1024 / 1024))
        return
    print("const AUDIO_PRECACHE = [")
    print(",\n".join("  '%s'" % p for p in ps))
    print("];")
    total = sum(os.path.getsize(p) for p in ps)
    sys.stderr.write("(%d 条，合计 %.2f MB)\n" % (len(ps), total / 1024 / 1024))

if __name__ == '__main__':
    main()
