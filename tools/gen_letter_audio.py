#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_letter_audio.py — 生成 26 条「字母名」发音 audio/letter/<lower>.mp3（edge-tts）。
增量续跑（文件在位+体积OK+manifest.text 未变则跳过），并发限流≤4、退避重试；
收尾强制 refresh_index.main()（沿用 gen_audio 的防漂移铁律）。文本源 = data/letters.json 的 nameText。
用法：nice -n 10 python3 tools/gen_letter_audio.py [--dry]
"""
import os, sys, json, asyncio

ROOT = "/home/huarun/jiale-english"
VOICE = "en-US-AriaNeural"
EDGE_BIN = "/home/huarun/.local/bin/edge-tts"
LETTERS = os.path.join(ROOT, "data", "letters.json")
MANIFEST = os.path.join(ROOT, "tools", "letter-audio-manifest.json")


def load_manifest():
    return json.load(open(MANIFEST, encoding="utf-8")) if os.path.exists(MANIFEST) else {}


def save_manifest(m):
    tmp = MANIFEST + ".tmp"
    json.dump(m, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, MANIFEST)


def targets():
    items = json.load(open(LETTERS, encoding="utf-8"))["items"]
    return [(it["nameAudio"], it["nameText"], it["letter"]) for it in items]


async def gen_one(path, text, sem, man, retries=3):
    absp = os.path.join(ROOT, path)
    ex = man.get(path)
    if (os.path.exists(absp) and os.path.getsize(absp) > 400
            and ex and ex.get("status") == "ok" and ex.get("text") == text):
        return True, "skip"
    os.makedirs(os.path.dirname(absp), exist_ok=True)
    async with sem:
        for a in range(retries):
            cmd = [EDGE_BIN, "--voice", VOICE, "--text", text, "--write-media", absp, "--no-progress"]
            try:
                p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL,
                                                          stderr=asyncio.subprocess.DEVNULL)
                await asyncio.wait_for(p.wait(), timeout=30)
                if p.returncode == 0 and os.path.exists(absp) and os.path.getsize(absp) > 400:
                    man[path] = {"status": "ok", "size": os.path.getsize(absp), "text": text}
                    return True, "ok"
            except Exception:
                pass
            await asyncio.sleep(2 ** a + 1)
        man[path] = {"status": "fail", "text": text}
        return False, "fail"


async def run(dry=False):
    ts = targets()
    man = load_manifest()
    if dry:
        todo = [t for t in ts if not (os.path.exists(os.path.join(ROOT, t[0]))
                and man.get(t[0], {}).get("text") == t[1]
                and man.get(t[0], {}).get("status") == "ok")]
        print("[letter-audio] targets=%d 待生成=%d" % (len(ts), len(todo)))
        return
    sem = asyncio.Semaphore(4)
    results = await asyncio.gather(*[gen_one(p, tx, sem, man) for p, tx, _ in ts])
    ok = sum(1 for a, b in results if a and b == "ok")
    skip = sum(1 for a, b in results if b == "skip")
    fail = sum(1 for a, b in results if not a)
    save_manifest(man)
    print("[letter-audio] 新生成=%d 续跑跳过=%d 失败=%d（共 %d）" % (ok, skip, fail, len(ts)))
    try:
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import refresh_index
        refresh_index.main()
        print("[letter-audio] index.json 已按磁盘实测刷新")
    except Exception as e:
        print("[letter-audio] 警告 刷新 index 失败:%s" % e)
    if fail:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(run("--dry" in sys.argv))
