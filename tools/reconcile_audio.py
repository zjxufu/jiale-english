#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""reconcile_audio.py — 磁盘 mp3 与 数据引用 的【双向】对账（缺陷：门禁集合≠磁盘集合）
背景：qc_audio 只从「数据引用」出发校验（引用文件是否存在/文本是否一致），
      所以「磁盘上存在、但没有任何数据引用」的孤儿 mp3 永远不进门禁——正是
      audio.story 磁盘 6,575 vs 门禁 total 6,219 差 356 的根因（故事由 8 行削到 6 行，
      第 7/8 行 mp3 沦为孤儿）。
本工具双向对账 word/example/sentence/story 四类，输出 orphan（磁盘有、数据无）与
missing（数据有、磁盘无）；把 orphan 名单写到 tools/orphan-audio.txt。
默认只报告；--apply 才把 orphan 文件【移动】到 recycle/orphan-audio-<日期>/（不删除、可回退）。
"""
import json, glob, os, sys, time, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATS = ("word", "example", "sentence", "story", "phrase", "letter")


def data_refs():
    """返回 {cat: set(相对路径)}，数据引用到的音频。"""
    refs = {c: set() for c in CATS}
    for f in sorted(glob.glob(os.path.join(ROOT, "data/words/shard-*.json"))):
        for w in json.load(open(f, encoding="utf-8")):
            if w.get("audioWord"): refs["word"].add(w["audioWord"])
            if w.get("audioExample"): refs["example"].add(w["audioExample"])
            for key in ("phrases", "forms"):
                for it in (w.get(key) or []):
                    if isinstance(it, dict) and str(it.get("audio", "")).startswith("audio/phrase"):
                        refs["phrase"].add(it["audio"])
            cmpath = str(((w.get("compare") or {}).get("audio")) or "")
            if cmpath.startswith("audio/phrase"): refs["phrase"].add(cmpath)
    for f in sorted(glob.glob(os.path.join(ROOT, "data/sentences/shard-*.json"))):
        for s in json.load(open(f, encoding="utf-8")):
            if s.get("audio"): refs["sentence"].add(s["audio"])
    for f in sorted(glob.glob(os.path.join(ROOT, "data/stories/shard-*.json"))):
        for st in json.load(open(f, encoding="utf-8")):
            for ln in st.get("lines", []) or []:
                if ln.get("audio"): refs["story"].add(ln["audio"])
            if st.get("audioIntro"): refs["story"].add(st["audioIntro"])
    # 字母名音频引用 = data/letters.json 每条 nameAudio（字母模块单一数据源）
    lp = os.path.join(ROOT, "data", "letters.json")
    if os.path.exists(lp):
        for it in json.load(open(lp, encoding="utf-8")).get("items", []):
            if it.get("nameAudio"): refs["letter"].add(it["nameAudio"])
    return refs


def disk_files():
    d = {}
    for c in CATS:
        p = os.path.join(ROOT, "audio", c)
        d[c] = set("audio/%s/%s" % (c, x) for x in os.listdir(p)) if os.path.isdir(p) else set()
    return d


def main():
    apply = "--apply" in sys.argv
    refs, disk = data_refs(), disk_files()
    total_orphan = []
    for c in CATS:
        orphan = sorted(disk[c] - refs[c])       # 磁盘有、数据无
        missing = sorted(refs[c] - disk[c])      # 数据有、磁盘无
        print("[%s] 磁盘=%d 数据引用=%d  orphan(多)=%d  missing(缺)=%d" %
              (c, len(disk[c]), len(refs[c]), len(orphan), len(missing)))
        for m in missing[:5]:
            print("   MISSING:", m)
        total_orphan += [(c, o) for o in orphan]
    with open(os.path.join(ROOT, "tools/orphan-audio.txt"), "w", encoding="utf-8") as f:
        for c, o in total_orphan:
            f.write(o + "\n")
    print("orphan 合计 %d 条，名单写入 tools/orphan-audio.txt" % len(total_orphan))
    if not apply:
        print("(未 --apply，仅报告)"); return
    dest = os.path.join(ROOT, "recycle", "orphan-audio-" + time.strftime("%y%m%d-%H%M%S"))
    os.makedirs(dest, exist_ok=True)
    moved = 0
    for _, o in total_orphan:
        src = os.path.join(ROOT, o)
        if os.path.exists(src):
            shutil.move(src, os.path.join(dest, os.path.basename(o)))
            moved += 1
    print("已移动 %d 个孤儿到 %s（可回退，非删除）" % (moved, dest))


if __name__ == "__main__":
    main()
