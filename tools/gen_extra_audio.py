#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_extra_audio.py — 给 phrases/forms（无 id、无现成音频）生成 mp3 并回填
口径（用户 12-08 定死）：
  - 目录 audio/phrase/，命名 p<四位序号>.mp3（如 p0001.mp3），按【去重文本字典序】编号；
  - 映射表 tools/extra-audio-map.json = { 归一化文本: "pNNNN" }，可复现、可幂等；
  - synonyms/antonyms/similar 不在此列（已在数据里回填 audio 指向 audio/word/<id>.mp3，零生成）；
  - compare.target 若等于某 1000 词则复用，否则并入本批生成。
  - 生成走 edge-tts，断点续跑（manifest tools/phrase-audio-manifest.json），失败清单单独写 tools/phrase-audio-fail.txt。
用法：
  python3 tools/gen_extra_audio.py --plan        # 只算清单+建 map，不生成
  python3 tools/gen_extra_audio.py --limit 20    # 冒烟
  python3 tools/gen_extra_audio.py --all         # 全量（建议 setsid nice -n 10 后台）
  python3 tools/gen_extra_audio.py --backfill    # 生成后把 audio 字段写回 phrases/forms（及可复用的 compare.target）
"""
import os, re, json, glob, sys, asyncio, argparse, hashlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
EDGE_BIN = os.path.expanduser("~/.local/bin/edge-tts")
VOICE = "en-US-AriaNeural"
MAPF = "tools/extra-audio-map.json"
MANIFEST = "tools/phrase-audio-manifest.json"
FAILF = "tools/phrase-audio-fail.txt"
DIR = "audio/phrase"


def norm(s): return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def load_words():
    ws = []
    for f in sorted(glob.glob("data/words/shard-*.json")):
        ws += json.load(open(f, encoding="utf-8"))
    return ws


def collect_need(ws):
    """返回需新生成的归一化文本集合（phrases/forms/compare.target 里不等于任何 1000 词的）。"""
    words = {norm(w.get("word")) for w in ws if w.get("word")}
    need = set()
    for w in ws:
        for p in (w.get("phrases") or []):
            t = norm(p.get("en") if isinstance(p, dict) else p)
            if t and t not in words: need.add(t)
        for x in (w.get("forms") or []):
            t = norm(x.get("value") if isinstance(x, dict) else x)
            if t and t not in words: need.add(t)
        c = w.get("compare") or {}
        t = norm(c.get("target"))
        if t and t not in words: need.add(t)
    return need


def build_map(need):
    texts = sorted(need)
    m = {}
    for i, t in enumerate(texts, 1):
        m[t] = "p%04d" % i
    return m


def load_manifest():
    return json.load(open(MANIFEST, encoding="utf-8")) if os.path.exists(MANIFEST) else {}


async def gen_one(text, fname, sem, man):
    os.makedirs(DIR, exist_ok=True)
    path = "%s/%s.mp3" % (DIR, fname)
    if man.get(fname, {}).get("status") == "ok" and os.path.exists(path):
        return True
    async with sem:
        for attempt in range(3):
            proc = await asyncio.create_subprocess_exec(
                EDGE_BIN, "--voice", VOICE, "--text", text, "--write-media", path,
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            await proc.wait()
            if proc.returncode == 0 and os.path.exists(path) and os.path.getsize(path) > 0:
                man[fname] = {"status": "ok", "text": text, "size": os.path.getsize(path)}
                return True
            await asyncio.sleep(1 + attempt)
        man[fname] = {"status": "fail", "text": text}
        return False


def backfill():
    m = json.load(open(MAPF, encoding="utf-8"))
    man = load_manifest()
    words = {norm(w.get("word")) for w in load_words() if w.get("word")}
    wordpath = {norm(w.get("word")): w.get("audioWord") for w in load_words() if w.get("word")}
    changed = fail = 0
    for f in sorted(glob.glob("data/words/shard-*.json")):
        arr = json.load(open(f, encoding="utf-8"))
        for w in arr:
            for key, tf in (("phrases", lambda p: norm(p.get("en") if isinstance(p, dict) else p)),
                            ("forms", lambda x: norm(x.get("value") if isinstance(x, dict) else x))):
                for it in (w.get(key) or []):
                    if not isinstance(it, dict): continue
                    t = tf(it)
                    if t in words and wordpath.get(t):
                        it["audio"] = wordpath[t]; changed += 1
                    elif t in m and man.get(m[t], {}).get("status") == "ok":
                        it["audio"] = "%s/%s.mp3" % (DIR, m[t]); changed += 1
                    elif t in m and man.get(m[t], {}).get("status") == "fail":
                        fail += 1
            c = w.get("compare") or {}
            t = norm(c.get("target"))
            if t and t in words and wordpath.get(t):
                c["audio"] = wordpath[t]
            elif t and t in m and man.get(m[t], {}).get("status") == "ok":
                c["audio"] = "%s/%s.mp3" % (DIR, m[t])
        json.dump(arr, open(f, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("回填 audio 字段：改 %d 处；生成失败引用 %d（见 %s）" % (changed, fail, FAILF))


async def run(limit):
    ws = load_words()
    need = collect_need(ws)
    m = build_map(need)
    json.dump(m, open(MAPF, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    texts = sorted(need)
    if limit: texts = texts[:limit]
    man = load_manifest()
    sem = asyncio.Semaphore(6)
    done = fails = 0
    todo = [t for t in texts if man.get(m[t], {}).get("status") != "ok"]
    print("去重需生成=%d 本次=%d 已在map=%d" % (len(need), len(todo), len(m)))
    for i in range(0, len(todo), 20):
        batch = todo[i:i+20]
        rs = await asyncio.gather(*[gen_one(t, m[t], sem, man) for t in batch])
        done += sum(rs); fails += sum(1 for x in rs if not x)
        json.dump(man, open(MANIFEST, "w", encoding="utf-8"), ensure_ascii=False)
        print("[phrase] ok=%d fail=%d / %d" % (done, fails, len(todo)))
    with open(FAILF, "w", encoding="utf-8") as ff:
        for fn, v in man.items():
            if v.get("status") != "ok": ff.write("%s\t%s\n" % (fn, v.get("text", "")))
    print("完成。ok=%d fail=%d，map=%d，失败清单=%s。跑 --backfill 回填，再 refresh_index" % (done, fails, len(m), FAILF))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--backfill", action="store_true")
    a = ap.parse_args()
    if a.backfill: return backfill()
    ws = load_words(); need = collect_need(ws)
    if a.plan:
        print("需新生成唯一文本:", len(need)); build_map(need); return
    asyncio.run(run(None if a.all else (a.limit or 20)))


if __name__ == "__main__":
    main()
