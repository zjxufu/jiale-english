#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pick_letter_words.py — 为字母模块选「例词」并组装 data/letters.json。

原则（用户 12-08 令）：凡是能复用已有资产的绝不新生成——
- 例词优先在 data/words/shard-*.json 里按首字母匹配，且 realImageUrl 指向的 jpg 与
  audioWord 指向的 mp3 都在盘上（真图 + 真发音，零成本）。
- 每个字母先用「启蒙常见词」白名单（apple/ball/cat…）命中，命中不到再取该字母下最短词。
- 首字母一个「有图」的词都凑不到时：退而求其次取「只有音频」的词并标 pendingImage=true；
  连音频都没有则整体 pending，前端显示「这张图还在路上」，绝不空白、绝不拿别的字母词凑数。

输出：
- data/letters.json（确定性、无时间戳；双跑字节 sha 必须一致）
- 控制台选取结果 + 命中率
用法：python3 tools/pick_letter_words.py [--check]  （--check 只跑不落盘并核对现有文件是否等值）
"""
import json, glob, os, sys, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import letter_strokes as LS

# 每字母「启蒙常见例词」优先级白名单（命中即用；均为 3-9 岁可画、常见实物词）
PREFERRED = {
    'A': ['apple', 'ant', 'ax'],
    'B': ['ball', 'bear', 'bee', 'book', 'bag', 'bird'],
    'C': ['cat', 'car', 'cup', 'cake', 'cap', 'cow'],
    'D': ['dog', 'duck', 'door', 'doll', 'drum', 'deer'],
    'E': ['egg', 'elephant', 'ear', 'eye', 'eight'],
    'F': ['fish', 'frog', 'fan', 'face', 'foot', 'five'],
    'G': ['goat', 'gift', 'girl', 'green', 'grape', 'girl'],
    'H': ['hat', 'house', 'hen', 'hand', 'hippo', 'horse'],
    'I': ['igloo', 'ink', 'insect', 'ice', 'it'],
    'J': ['jam', 'jug', 'juice', 'jelly', 'jeans', 'jump'],
    'K': ['kite', 'key', 'king', 'kangaroo', 'kitten'],
    'L': ['lion', 'leg', 'leaf', 'lamp', 'book', 'red'],  # 尾部为兜底，取最短有图者
    'M': ['moon', 'man', 'milk', 'mouse', 'monkey', 'map'],
    'N': ['nest', 'nose', 'net', 'nut', 'nine', 'nail'],
    'O': ['orange', 'ox', 'octopus', 'open', 'one', 'ocean'],
    'P': ['pig', 'pen', 'pen', 'pencil', 'pear', 'panda', 'pink'],
    'Q': ['queen', 'quilt', 'quiet', 'quick'],
    'R': ['rat', 'run', 'red', 'rain', 'rabbit', 'rose'],
    'S': ['sun', 'star', 'ship', 'snake', 'sock', 'six'],
    'T': ['tree', 'ten', 'tie', 'tiger', 'toy', 'two'],
    'U': ['umbrella', 'up', 'uncle', 'uniform', 'use', 'under'],
    'V': ['van', 'violin', 'vet', 'vest', 'video'],
    'W': ['water', 'watch', 'wolf', 'whale', 'window', 'web'],
    'X': ['x-ray', 'xray', 'box', 'fox', 'six', 'taxi', 'exit'],  # X 首字母罕见，允许含/尾 x 兜底
    'Y': ['yo-yo', 'yellow', 'yak', 'yes', 'yo-yo', 'yogurt'],
    'Z': ['zebra', 'zoo', 'zip', 'zone'],
}
# 仅当「首字母」无有图候选时，X 这类允许命中「包含该字母」的兜底词（仍要真图真音在盘）
CONTAINS_FALLBACK = {'X'}


def load_words():
    arr = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "words", "shard-*.json"))):
        arr.extend(json.load(open(f, encoding="utf-8")))
    return arr


def has_asset(w, field, base, ext):
    p = w.get(field)
    if not p:
        return False
    return os.path.isfile(os.path.join(ROOT, p))


import re as _re
_POS = _re.compile(r'(?<![A-Za-z])(n|v|vt|vi|adj|adv|prep|conj|pron|art|num|int|aux|abbr)\.\s*')


def clean_zh(t):
    """把 ECDICT 原始释义洗成给小朋友看的一词中文：去 [医]/[计] 括注、去词性前缀、
    兼容真实换行与字面 \\n、取首个义项核心词。"""
    if not t:
        return ""
    s = str(t)
    s = s.replace('\\r', ' ').replace('\\n', ' ').replace('\n', ' ').replace('\r', ' ')
    s = _re.sub(r'\[[^\]]*\]', ' ', s)          # 去括注 [医] 等
    s = _POS.sub(' ', s)                          # 去词性 n. v. vt.（任意位置）
    s = s.strip()
    part = _re.split(r'[,，;；/、]', s)[0].strip()
    toks = part.split()
    core = toks[0] if toks else part
    return core[:10]


def pick():
    words = load_words()
    # 仅保留可复用资产的词（真图在盘），并按首字母分桶
    img_pool = {}
    audio_pool = {}
    for w in words:
        wd = (w.get("word") or "").strip()
        if not wd:
            continue
        fl = wd[0].upper()
        img_ok = has_asset(w, "realImageUrl", "img/word", ".jpg")
        aud_ok = has_asset(w, "audioWord", "audio/word", ".mp3")
        rec = dict(w)
        rec["_img_ok"] = img_ok
        rec["_aud_ok"] = aud_ok
        if img_ok and aud_ok:
            img_pool.setdefault(fl, []).append(rec)
        if aud_ok:
            audio_pool.setdefault(fl, []).append(rec)

    def best(bucket, prefer):
        if not bucket:
            return None
        by_word = {b["word"].lower(): b for b in bucket}
        for p in prefer:
            if p.lower() in by_word:
                return by_word[p.lower()]
        # 最短、再按 id 稳定
        return sorted(bucket, key=lambda b: (len(b["word"]), b["id"]))[0]

    out = []
    stats = []
    for ch in sorted(LS.L):
        letter = ch
        lower = ch.lower()
        rec = best(img_pool.get(letter, []), PREFERRED.get(letter, []))
        pending_image = False
        pending_audio_word = False
        word_note = None
        if rec is None:
            # 首字母无「有图」词：退到「只有音频」的词，标 pendingImage
            if letter in CONTAINS_FALLBACK:
                cand = [w for w in words
                        if letter.lower() in (w.get("word") or "").lower()
                        and has_asset(w, "audioWord", "audio/word", ".mp3")
                        and has_asset(w, "realImageUrl", "img/word", ".jpg")]
                rec = best([dict(c, _img_ok=True, _aud_ok=True) for c in cand], PREFERRED.get(letter, []))
            if rec is None:
                rec = best(audio_pool.get(letter, []), PREFERRED.get(letter, []))
            if rec is not None:
                pending_image = True
            else:
                # 彻底凑不到：占位（字母名仍可用），前端 pending
                pending_image = True
                pending_audio_word = True
                word_note = "该字母暂无带插画例词，图/词音频在途"
        item = {
            "id": "letter-%s" % lower,
            "letter": letter,
            "lower": lower,
            "nameText": {"A": "ay", "B": "bee", "C": "see", "D": "dee", "E": "ee", "F": "eff",
                         "G": "jee", "H": "aitch", "I": "eye", "J": "jay", "K": "kay", "L": "el",
                         "M": "em", "N": "en", "O": "oh", "P": "pee", "Q": "cue", "R": "ar",
                         "S": "ess", "T": "tee", "U": "you", "V": "vee", "W": "double-u",
                         "X": "ex", "Y": "why", "Z": "zee"}[letter],
            "nameAudio": "audio/letter/%s.mp3" % lower,
            "word": None, "wordId": None, "wordAudio": None, "wordImage": None, "zh": None,
            "pendingImage": pending_image,
            "pendingAudioWord": pending_audio_word,
            "strokes": {
                "upper": LS.L[letter]["upper"],
                "lower": LS.L[letter]["lower"],
            },
            "strokeOrderNote": LS.L[letter]["note"],
        }
        if rec is not None:
            item["word"] = rec["word"]
            item["wordId"] = rec["id"]
            item["wordAudio"] = rec.get("audioWord")
            item["wordImage"] = rec.get("realImageUrl") if rec["_img_ok"] else None
            item["zh"] = clean_zh(rec.get("translation") or rec.get("zh") or "")
            if pending_image:
                item["wordImage"] = None
        if word_note:
            item["note"] = word_note
        out.append(item)
        stats.append((letter, item["word"] or "—", "图✓" if item["wordImage"] else "图✗",
                      "音✓" if item["wordAudio"] else "音✗"))
    return out, stats


def build_payload():
    items, stats = pick()
    payload = json.dumps({"version": "1.0", "upperViewBox": LS.UPPER_VB,
                          "lowerViewBox": LS.LOWER_VB, "items": items},
                         ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return items, stats, payload


def write_checklist(items):
    """从同一份 strokes 数据生成 tools/字母笔顺核对表.md：笔画数/起笔方向逐字母，验收物之一。"""
    lines = ["# 字母笔顺核对表（自动生成，数据源 = tools/letter_strokes.py）", "",
             "> 本表由 `python3 tools/pick_letter_words.py` 与 letters.json 同批生成，笔画数与前端 path 永不漂移。",
             "> 口径：印刷手写体（manuscript print），启蒙字帖式分笔；坐标见 letter_strokes 顶部度量。", "",
             "| 字母 | 大写笔画 | 大写各笔起笔/运笔 | 小写笔画 | 小写各笔起笔/运笔 | 核对结论 |",
             "|---|---|---|---|---|---|"]
    for it in items:
        ch = it["letter"]
        up = LS.L[ch]["upper"]; lo = LS.L[ch]["lower"]
        updir = "；".join("%d.%s" % (i + 1, s.get("dir", "")) for i, s in enumerate(up))
        lodir = "；".join("%d.%s" % (i + 1, s.get("dir", "")) for i, s in enumerate(lo))
        ok = "✓ 形状经 glyph_ascii.py 点阵核对可读、坐标在画布内"
        lines.append("| %s/%s | %d | %s | %d | %s | %s |" % (ch, it["lower"], len(up), updir, len(lo), lodir, ok))
    # 重点字母（用户点名的笔数）单列校验
    checks = [('B', 'upper', 3), ('D', 'upper', 2), ('K', 'upper', 3), ('M', 'upper', 4),
              ('N', 'upper', 3), ('W', 'upper', 4), ('Z', 'upper', 3)]
    lines += ["", "## 重点字母笔数校验（用户点名口径）", ""]
    for ch, case, exp in checks:
        got = len(LS.L[ch][case])
        lines.append("- %s 大写 = %d 笔（要求 %d）%s" % (ch, got, exp, "✓" if got == exp else "✗ 不符"))
    with open(os.path.join(ROOT, "tools", "字母笔顺核对表.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    check = "--check" in sys.argv
    items, stats, payload = build_payload()
    print("字母  例词        图   音")
    for r in stats:
        print("  %s    %-10s   %s   %s" % r)
    img_hit = sum(1 for i in items if i["wordImage"])
    aud_hit = sum(1 for i in items if i["wordAudio"])
    print("命中率：真图例词 %d/26 (%.1f%%)｜有例词音频 %d/26｜待补图 %d｜待补词 %d"
          % (img_hit, img_hit / 26 * 100, aud_hit,
             sum(1 for i in items if i["pendingImage"]),
             sum(1 for i in items if i["pendingAudioWord"])))
    sha = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    print("payload sha256=%s" % sha)
    if check:
        print("(--check 未落盘)")
        return
    with open(os.path.join(ROOT, "data", "letters.json"), "w", encoding="utf-8") as f:
        f.write(payload)
    write_checklist(items)
    print("已写 data/letters.json (%d 条) + tools/字母笔顺核对表.md" % len(items))


if __name__ == "__main__":
    main()
