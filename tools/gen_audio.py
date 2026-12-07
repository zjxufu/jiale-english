#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_audio.py — 批量为词/例句/语句/故事生成 edge-tts mp3
特性：
- 断点续跑（已存在文件跳过）
- 并发限流（默认 6，避免 429）
- 指数退避重试（3 次）
- manifest 落盘，方便后续增量
"""
import os, sys, json, time, asyncio, hashlib, shutil, argparse
import urllib.request, urllib.error

ROOT = "/home/huarun/jiale-english"
DATA = os.path.join(ROOT, "data")
AUDIO = os.path.join(ROOT, "audio")
MANIFEST = os.path.join(ROOT, "tools", "audio-manifest.json")
VOICE = "en-US-AriaNeural"
EDGE_BIN = "/home/huarun/.local/bin/edge-tts"

def load_manifest():
    if os.path.exists(MANIFEST):
        return json.load(open(MANIFEST, encoding='utf-8'))
    return {}

def save_manifest(m):
    tmp = MANIFEST + ".tmp"
    json.dump(m, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, MANIFEST)

def collect_targets():
    """从 data/index.json 和分片文件收集所有 {path, text} 待生成音频"""
    idx = json.load(open(os.path.join(DATA, "index.json"), encoding='utf-8'))
    targets = {}
    def add(path, text, kind):
        if not text: return
        p = os.path.join(ROOT, path)
        rel = path
        if rel not in targets:
            targets[rel] = {"path": rel, "abs": p, "text": text.strip(), "kind": kind}
    for s in idx.get("words", []):
        arr = json.load(open(os.path.join(ROOT, s["path"]), encoding='utf-8'))
        for w in arr:
            add(w.get("audioWord"), w.get("word"), "word")
            ex = w.get("exampleSentence") or {}
            add(w.get("audioExample"), ex.get("en"), "example")
    for s in idx.get("sentences", []):
        arr = json.load(open(os.path.join(ROOT, s["path"]), encoding='utf-8'))
        for sn in arr:
            add(sn.get("audio"), sn.get("en"), "sentence")
    for s in idx.get("stories", []):
        arr = json.load(open(os.path.join(ROOT, s["path"]), encoding='utf-8'))
        for st in arr:
            for ln in st.get("lines", []) or []:
                add(ln.get("audio"), ln.get("en"), "story-line")
            if st.get("audioIntro"):
                add(st.get("audioIntro"), st.get("titleZh") or st.get("title"), "story-intro")
    return list(targets.values())

async def gen_one(t, sem, manifest, retries=3):
    rel = t["path"]
    abs_p = t["abs"]
    existing = manifest.get(rel)
    # drift-aware 续跑：仅当【文件在位且体积OK】且【manifest.text 与当前正文一致】才算真续跑；
    # 正文一旦变化（或从无记录）一律重新合成，避免"刷 text 不重合成"的假一致。
    if (os.path.exists(abs_p) and os.path.getsize(abs_p) > 500
            and existing and existing.get("status") == "ok"
            and existing.get("text", "").strip() == t["text"].strip()):
        manifest[rel] = {"status": "ok", "size": os.path.getsize(abs_p), "text": t["text"]}
        return True
    os.makedirs(os.path.dirname(abs_p), exist_ok=True)
    async with sem:
        for attempt in range(retries):
            cmd = [EDGE_BIN, "--voice", VOICE, "--text", t["text"], "--write-media", abs_p, "--no-progress"]
            try:
                proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                await asyncio.wait_for(proc.wait(), timeout=30)
                if proc.returncode == 0 and os.path.exists(abs_p) and os.path.getsize(abs_p) > 500:
                    manifest[rel] = {"status": "ok", "size": os.path.getsize(abs_p), "text": t["text"]}
                    return True
            except (asyncio.TimeoutError, Exception) as e:
                pass
            backoff = 2 ** attempt + 1
            await asyncio.sleep(backoff)
        manifest[rel] = {"status": "fail", "text": t["text"]}
        return False

async def run_batch(concurrency=6, chunk=20):
    targets = collect_targets()
    print(f"[gen] targets: {len(targets)}")
    manifest = load_manifest()
    ok = fail = skip = 0
    sem = asyncio.Semaphore(concurrency)
    for i in range(0, len(targets), chunk):
        batch = targets[i:i+chunk]
        tasks = []
        for t in batch:
            m = manifest.get(t["path"])
            # drift-aware 续跑：状态 ok 且文本未变才跳过；文本漂移(正文改过)必须重做
            if m and m.get("status") == "ok" and m.get("text", "").strip() == t["text"].strip():
                skip += 1; continue
            tasks.append(gen_one(t, sem, manifest))
        if tasks:
            results = await asyncio.gather(*tasks)
            ok += sum(1 for x in results if x)
            fail += sum(1 for x in results if not x)
        if (i // chunk) % 5 == 4:
            save_manifest(manifest)
            print(f"[gen] progress {i+len(batch)}/{len(targets)} ok={ok} fail={fail} skip={skip}")
    save_manifest(manifest)
    print(f"[gen] done ok={ok} fail={fail} skip={skip}")
    # ★ 结构性修复：build.py 只在整跑时算 audioCount；gen_audio 增量补音频后不刷，
    #   导致每加一批音频 index 就旧一次（22:00 批次即造成 audioCount 7998 vs 磁盘 9575）。
    #   故 gen_audio 收尾强制刷新 index.json（口径=四类目录 mp3 实测合计）。
    try:
        import refresh_index
        refresh_index.main()
        print("[gen] index.json 已按磁盘实测刷新 audioCount")
    except Exception as e:
        print(f"[gen] 警告:刷新 index.json 失败:{e}(请手动 python3 tools/refresh_index.py)")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--chunk", type=int, default=20)
    args = ap.parse_args()
    asyncio.run(run_batch(args.concurrency, args.chunk))
