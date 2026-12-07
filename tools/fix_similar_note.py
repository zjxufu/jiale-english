#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fix_similar_note.py — 就地把 data/words 分片里 similar[].note 的「编辑距离 N」
替换为业务话术（1→只差1个字母 / 2→差2个字母 / ≥3→拼写有些像）。幂等，不重跑 build。
被 tools/重跑顺序.sh 在 build 之后调用（与 build.py:932 的新串保持一致）。
"""
import json, glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
pat = re.compile(r"编辑距离\s*(\d+)")


def to_note(d):
    d = int(d)
    return "只差 1 个字母" if d == 1 else ("差 2 个字母" if d == 2 else "拼写有些像")


def main():
    dry = "--dry" in sys.argv
    changed = scanned = 0
    for f in sorted(glob.glob("data/words/shard-*.json")):
        arr = json.load(open(f, encoding="utf-8"))
        for w in arr:
            for s in (w.get("similar") or []):
                note = s.get("note") if isinstance(s, dict) else None
                if isinstance(note, str):
                    scanned += 1
                    m = pat.search(note)
                    if m:
                        s["note"] = to_note(m.group(1))
                        changed += 1
                    elif not note.startswith(("只差", "差 ", "拼写")):
                        pass
        if not dry:
            json.dump(arr, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("similar note 扫描 %d 条，改写 %d 条%s" % (scanned, changed, "（--dry 未落盘）" if dry else ""))
    # 复核残留
    left = sum(1 for f in glob.glob("data/words/shard-*.json") for w in json.load(open(f, encoding="utf-8"))
               for s in (w.get("similar") or []) if isinstance(s, dict) and "编辑距离" in str(s.get("note", "")))
    print("残留含『编辑距离』:", left)


if __name__ == "__main__":
    main()
