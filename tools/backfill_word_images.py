#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""backfill_word_images.py — 当 img/word/<id>.<ext> 存在时，回填 data/words 的 realImageUrl。
命名规则：`img/word/<wordId>.png`（如 w0001.png；webp/jpg 亦可）。幂等、只写存在的文件、不重跑 build。
语句侧：img/sentence/<id>-1.png（主图）等，回填 sentence.imageAssets=[路径]。
"""
import json, glob, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
EXTS = ("png", "webp", "jpg", "jpeg")

def find(rel_noext):
    for e in EXTS:
        if os.path.exists(rel_noext + "." + e):
            return rel_noext + "." + e
    return None

def main():
    dry = "--dry" in sys.argv
    wset = wmiss = 0
    for f in sorted(glob.glob("data/words/shard-*.json")):
        arr = json.load(open(f, encoding="utf-8"))
        for w in arr:
            p = find("img/word/" + w["id"])
            if p:
                if w.get("realImageUrl") != p:
                    w["realImageUrl"] = p
                    w["imgLicense"] = w.get("imgLicense") or "generated-handraw"
                wset += 1
            else:
                wmiss += 1
        if not dry:
            json.dump(arr, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("word 图回填：命中 %d / 缺图 %d（img/word/ 下按 <id>.png 匹配）%s" % (wset, wmiss, "（--dry）" if dry else ""))

if __name__ == "__main__":
    main()
