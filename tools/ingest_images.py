#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ingest_images.py — 把值守投递的 incoming/img-word/<英文单词小写>.png 收编入规范目录
流程（可反复跑、幂等）：
  1) 扫描 incoming/img-word/*.png|jpg|webp；
  2) 用文件名（去后缀、小写、trim）匹配 data/words 的 word → 得 w#### id；
  3) 搬到 img/word/<id>.<ext>，回填该词 realImageUrl（+ imgLicense='handraw FB-004'）；
  4) 原投递件移到 incoming/_done/（已处理，避免重复）；
  5) 输出三档计数：入库 N / 幂等跳过 M / 未匹配词条 K。
未匹配（K）：文件名不是任何单词表词条 → 移到 incoming/_unmatched/ 供人工核对，不静默丢。
幂等：若 img/word/<id>.<ext> 已存在且同内容，则跳过搬运仅确保 realImageUrl 已设。
"""
import os, re, json, glob, shutil, hashlib, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
IN = "incoming/img-word"
DONE = "incoming/_done"
UNM = "incoming/_unmatched"
DEST = "img/word"
EXTS = (".png", ".jpg", ".jpeg", ".webp")


def sha(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def load_words():
    ws = []
    for f in sorted(glob.glob("data/words/shard-*.json")):
        ws += json.load(open(f, encoding="utf-8"))
    return ws


def main():
    dry = "--dry" in sys.argv
    os.makedirs(DEST, exist_ok=True)
    os.makedirs(DONE, exist_ok=True)
    os.makedirs(UNM, exist_ok=True)
    wmap = {}
    shard_of = {}
    for f in sorted(glob.glob("data/words/shard-*.json")):
        arr = json.load(open(f, encoding="utf-8"))
        for w in arr:
            key = re.sub(r"\s+", " ", (w.get("word") or "").strip().lower())
            wmap[key] = w["id"]
            shard_of[w["id"]] = f
    files = [p for p in glob.glob(os.path.join(IN, "*")) if os.path.splitext(p)[1].lower() in EXTS]
    ing = skip = unm = 0
    touched_shards = {}
    for src in files:
        base = os.path.splitext(os.path.basename(src))[0]
        key = re.sub(r"\s+", " ", base.strip().lower())
        wid = wmap.get(key)
        if not wid:
            unm += 1
            if not dry:
                shutil.move(src, os.path.join(UNM, os.path.basename(src)))
            continue
        ext = os.path.splitext(src)[1].lower()
        dest = "%s/%s%s" % (DEST, wid, ext)
        rel = dest
        same = os.path.exists(dest) and sha(dest) == sha(src)
        if same:
            skip += 1
        elif not dry:
            shutil.copy2(src, dest)
            ing += 1
        else:
            ing += 1
        # 回填 realImageUrl（仅首次/变化）
        f = shard_of[wid]
        touched_shards.setdefault(f, None)
        if not dry:
            arr = json.load(open(f, encoding="utf-8"))
            for w in arr:
                if w["id"] == wid:
                    if w.get("realImageUrl") != rel or w.get("imgLicense") != "handraw FB-004 Warm Vintage Line-and-Wash":
                        w["realImageUrl"] = rel
                        w["imgLicense"] = "handraw FB-004 Warm Vintage Line-and-Wash"
                        w["imgSource"] = w.get("imgSource") or "handraw-style (FB-004), 值守模型生成"
            json.dump(arr, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        if not dry:
            shutil.move(src, os.path.join(DONE, datetime.datetime.now().strftime("%y%m%d-%H%M%S-") + os.path.basename(src)))
    print("ingest：入库 %d / 幂等跳过 %d / 未匹配 %d（未匹配移入 %s，已处理移入 %s）%s"
          % (ing, skip, unm, UNM, DONE, "（--dry）" if dry else ""))
    return ing


if __name__ == "__main__":
    main()
