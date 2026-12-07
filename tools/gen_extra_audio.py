#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_extra_audio.py — 给六类（词组/词态/同义/反义/形近/对比）里【尚无音频】的文本生成 mp3
命名规则（写进口径）：`audio/extra/<sha1(norm_text)[:12]>.mp3`；norm=小写、合并空白、去首尾。
去重：同一文本只生成一份、多条目共用一条音频。
复用优先：synonyms/antonyms/similar 若命中 1000 词的 word，则直接用其 audio/word（不再生成，见 --reuse 报告）。
断点续跑：manifest=tools/extra-audio-manifest.json，status==ok 且文本一致则跳过。
并发：asyncio + edge-tts，nice -n 10 由外层 shell 施加。
用法：
  python3 tools/gen_extra_audio.py --plan        # 只算清单，不生成
  python3 tools/gen_extra_audio.py --limit 20    # 先跑 20 条冒烟
  python3 tools/gen_extra_audio.py --all         # 全量（耗时长，建议后台）
  python3 tools/gen_extra_audio.py --backfill    # 生成后把 audio 字段写回分片
"""
import os, re, json, glob, sys, time, hashlib, asyncio, argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
EDGE_BIN = os.path.expanduser("~/.local/bin/edge-tts")
VOICE = "en-US-AriaNeural"
MANIFEST = "tools/extra-audio-manifest.json"
CATS = ("phrases", "forms", "synonyms", "antonyms", "similar", "compare")


def norm(s): return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def path_for(text):
    return "audio/extra/" + hashlib.sha1(norm(text).encode("utf-8")).hexdigest()[:12] + ".mp3"


def load_words():
    ws = []
    for f in sorted(glob.glob("data/words/shard-*.json")):
        ws += json.load(open(f, encoding="utf-8"))
    return ws


def word_audio_index(ws):
    """文本(归一) -> 已有 audio/word 路径，供复用。"""
    idx = {}
    for w in ws:
        if w.get("word") and w.get("audioWord"):
            idx[norm(w["word"])] = w["audioWord"]
    return idx


def collect(ws, widx):
    """返回 {text: (path, [ (wid, cat, item) ] )} 需新生成；reused 命中已有词音频的。"""
    need = {}
    reused = 0
    for w in ws:
        wid = w.get("id")
        for cat, getter in (
            ("phrases", lambda: [(p.get("en") if isinstance(p, dict) else p, p, "en") for p in (w.get("phrases") or [])]),
            ("forms", lambda: [(x.get("value") if isinstance(x, dict) else x, x, "value") for x in (w.get("forms") or [])]),
            ("synonyms", lambda: [(x.get("word") if isinstance(x, dict) else x, x, "word") for x in (w.get("synonyms") or [])]),
            ("antonyms", lambda: [(x.get("word") if isinstance(x, dict) else x, x, "word") for x in (w.get("antonyms") or [])]),
            ("similar", lambda: [(x.get("word") if isinstance(x, dict) else x, x, "word") for x in (w.get("similar") or [])]),
            ("compare", lambda: [((w.get("compare") or {}).get("target"), w.get("compare"), "target")] if (w.get("compare") or {}).get("target") else []),
        ):
            for text, holder, field in getter():
                t = norm(text)
                if not t:
                    continue
                if t in widx:          # 命中 1000 词音频 → 复用，不生成
                    reused += 1
                    continue
                need.setdefault(t, [path_for(text), []])[1].append((wid, cat, holder, field))
    return need, reused


def load_manifest():
    return json.load(open(MANIFEST, encoding="utf-8")) if os.path.exists(MANIFEST) else {}


async def gen_one(text, path, sem, man):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    async with sem:
        for attempt in range(3):
            proc = await asyncio.create_subprocess_exec(
                EDGE_BIN, "--voice", VOICE, "--text", text, "--write-media", path,
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            await proc.wait()
            if proc.returncode == 0 and os.path.exists(path) and os.path.getsize(path) > 0:
                man[path] = {"status": "ok", "text": text, "size": os.path.getsize(path)}
                return True
            await asyncio.sleep(1 + attempt)
        man[path] = {"status": "fail", "text": text}
        return False


async def run(limit=None):
    ws = load_words(); widx = word_audio_index(ws)
    need, reused = collect(ws, widx)
    texts = list(need.keys())
    if limit: texts = texts[:limit]
    man = load_manifest()
    todo = [t for t in texts if not (man.get(path_for(t), {}).get("status") == "ok" and man[path_for(t)].get("text") == norm(t))]
    print("需新生成文本 %d｜复用已有词音频 %d 处｜本次待跑 %d" % (len(need), reused, len(todo)))
    sem = asyncio.Semaphore(6)
    done = 0
    for i in range(0, len(todo), 20):
        batch = todo[i:i + 20]
        await asyncio.gather(*[gen_one(t, path_for(t), sem, man) for t in batch])
        json.dump(man, open(MANIFEST, "w", encoding="utf-8"), ensure_ascii=False)
        done += len(batch)
        print("[extra] %d/%d" % (done, len(todo)))
    print("done. manifest=%s 刷新磁盘请用 tools/refresh_index.py" % MANIFEST)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--backfill", action="store_true")
    a = ap.parse_args()
    if a.plan:
        ws = load_words(); need, reused = collect(ws, word_audio_index(ws))
        print("需新生成唯一文本:", len(need), "| 可复用已有词音频处:", reused)
        return
    asyncio.run(run(limit=None if a.all else (a.limit or 20)))


if __name__ == "__main__":
    main()
