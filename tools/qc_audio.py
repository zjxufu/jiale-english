#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
qc_audio.py — 音频↔数据 文本等值固化校验
逐条比对 manifest.text 与数据当前文本，覆盖 audio/word、audio/example、
audio/sentence、audio/story 四类，输出「总数／一致／不一致／文件缺失」四列。
判定：
  一致   = manifest 有记录 且 text==数据当前文本(去空白) 且 mp3 文件存在(>500B)
  不一致 = manifest 无记录，或 text≠数据当前文本（内容漂移，须重新生成/补登记）
  文件缺失 = mp3 不在磁盘或体积<=500B
存在任何「不一致」或「文件缺失」即以非零码退出，作为每批内容跑完的闸门。
可被 qc.py 末尾调用（run(strict=True)），也可独立 `python3 tools/qc_audio.py`。
"""
import os, sys, json, glob

ROOT = "/home/huarun/jiale-english"
MANIFEST = os.path.join(ROOT, "tools", "audio-manifest.json")
CATS = ["word", "example", "sentence", "story"]

def _load_index():
    return json.load(open(os.path.join(ROOT, "data", "index.json"), encoding="utf-8"))

def build_expected():
    """从 index.json 枚举分片，返回 {category: {rel_path: text}}（只读）。"""
    idx = _load_index()
    exp = {c: {} for c in CATS}
    def add(cat, path, text):
        if path and text and text.strip():
            exp[cat][path] = text.strip()
    for s in idx.get("words", []):
        for w in json.load(open(os.path.join(ROOT, s["path"]), encoding="utf-8")):
            add("word", w.get("audioWord"), w.get("word"))
            ex = w.get("exampleSentence") or {}
            add("example", w.get("audioExample"), ex.get("en"))
    for s in idx.get("sentences", []):
        for sn in json.load(open(os.path.join(ROOT, s["path"]), encoding="utf-8")):
            add("sentence", sn.get("audio"), sn.get("en"))
    for s in idx.get("stories", []):
        for st in json.load(open(os.path.join(ROOT, s["path"]), encoding="utf-8")):
            for ln in st.get("lines", []) or []:
                add("story", ln.get("audio"), ln.get("en"))
            if st.get("audioIntro"):
                add("story", st.get("audioIntro"), st.get("titleZh") or st.get("title"))
    return exp

def _check(manifest, exp, cats):
    rows = []
    for cat in cats:
        total = cons = mism = missing = 0
        for rel, text in exp[cat].items():
            total += 1
            ment = manifest.get(rel)
            text_ok = bool(ment) and (ment.get("text", "").strip() == text)
            abs_p = os.path.join(ROOT, rel)
            file_ok = os.path.exists(abs_p) and os.path.getsize(abs_p) > 500
            if not file_ok:
                missing += 1
            if text_ok and file_ok:
                cons += 1
            elif not text_ok:
                mism += 1
        rows.append((cat, total, cons, mism, missing))
    return rows

def report(only=None, verbose=False):
    """返回各类别四列计数 (cat,total,consistent,mismatch,missing)。不做退出。"""
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    exp = build_expected()
    return _check(manifest, exp, only if only else CATS)

def run(strict=True, verbose=True, only=None):
    rows = report(only=only)
    cats = only if only else CATS
    any_bad = any((m > 0 or s > 0) for _, _, _, m, s in rows)
    if verbose:
        print("audio↔data 文本等值校验 (qc_audio.py)")
        print(f"{'类别':<10}{'总数':>7}{'一致':>7}{'不一致':>7}{'文件缺失':>9}")
        for cat, total, cons, mism, missing in rows:
            print(f"{cat:<10}{total:>7}{cons:>7}{mism:>7}{missing:>9}")
        grand = [sum(r[i] for r in rows) for i in range(1, 5)]
        print(f"{'合计':<10}{grand[0]:>7}{grand[1]:>7}{grand[2]:>7}{grand[3]:>9}")
        print("=> 结果：" + ("存在不一致/缺文件，QC 未通过" if any_bad else "全部一致，QC 通过"))
    if strict and any_bad:
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(run(strict=True))
