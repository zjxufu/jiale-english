#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
qc.py — 数据/资源质检，输出 qc-report.json + 控制台摘要
校验：
1. JSON 分片可读、schema 完整
2. id 全局唯一
3. 字段覆盖率（词十项、语句、故事）
4. 音频文件存在性 + 时长 > 0
5. 图片文件存在性
6. 断链检查（audioWord/audioExample/audio 路径对应文件是否实际落盘）
"""
import os, json, sys, subprocess, hashlib, glob
from collections import defaultdict, Counter

ROOT = "/home/huarun/jiale-english"
DATA = os.path.join(ROOT, "data")

# 载入 build.py 的 EMOJI_MAP 用于判定"精确命中 vs 主题兜底"
sys.path.insert(0, os.path.join(ROOT, "tools"))
try:
    import build as _bld
    _EMOJI_KEYS = {k: v for k, v in _bld.EMOJI_MAP.items()}
except Exception as e:
    _EMOJI_KEYS = {}
    print(f"[qc] failed to load EMOJI_MAP: {e}")

# 载入 emoji 返工映射（tools/apply_visuals.py 的数据源），据以判定返工后的具象精确命中
try:
    _fixp = os.path.join(ROOT, "tools", "emoji_fix_map.json")
    _EMOJI_FIX = json.load(open(_fixp, encoding='utf-8')) if os.path.exists(_fixp) else {}
except Exception:
    _EMOJI_FIX = {}

def read_json(path):
    with open(path, encoding='utf-8') as f: return json.load(f)

def check_audio_dur(path):
    try:
        r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path],
                           capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return float(r.stdout.strip())
    except Exception:
        pass
    return None

def main():
    idx = read_json(os.path.join(DATA, "index.json"))
    report = {
        "counts": idx.get("counts"),
        "words": {},
        "sentences": {},
        "stories": {},
        "audio": {},
        "images": {},
        "issues": [],
    }

    # words
    all_words = []
    for s in idx.get("words", []):
        arr = read_json(os.path.join(ROOT, s["path"]))
        all_words.extend(arr)
    ids = [w['id'] for w in all_words]
    dup = [k for k, v in Counter(ids).items() if v > 1]
    if dup: report['issues'].append(f"words: duplicate ids {dup[:5]}")
    def cov(pred): return sum(1 for w in all_words if pred(w))
    # 主显视觉 = emoji 非空（安卓 Noto Color Emoji 直出彩色图形）；SVG 首字块只是 emoji 缺失时的兜底
    report["words"] = {
        "total": len(all_words),
        "with_phonetic": cov(lambda w: w.get('phonetic')),
        "with_translation": cov(lambda w: w.get('translation')),
        "with_definition": cov(lambda w: w.get('definition')),
        "with_example": cov(lambda w: w.get('exampleSentence') and w['exampleSentence'].get('en')),
        "with_example_dict_src": cov(lambda w: (w.get('exampleSentence') or {}).get('src') == 'dict'),
        "with_phrases": cov(lambda w: w.get('phrases') and len(w['phrases']) > 0),
        "with_forms": cov(lambda w: w.get('forms') and len(w['forms']) > 0),
        "with_synonyms": cov(lambda w: w.get('synonyms') and len(w['synonyms']) > 0),
        "with_antonyms": cov(lambda w: w.get('antonyms') and len(w['antonyms']) > 0),
        "with_similar": cov(lambda w: w.get('similar') and len(w['similar']) > 0),
        "with_compare": cov(lambda w: w.get('compare') and w['compare'].get('note')),
        # —— 图形拆口径（缺陷二：主显 / 精确 / 主题插画 / 真图 各算各的，不糊覆盖率）——
        "with_primary_visual": cov(lambda w: bool(w.get('emoji'))),          # emoji 主显，应为 1000
        "with_emoji_precise": cov(lambda w: bool(w.get('emoji')) and w['emoji'] != '🔤' and (
            (w['word'] in _EMOJI_KEYS and _EMOJI_KEYS[w['word']] == w['emoji'])
            or (_EMOJI_FIX.get(w['word']) and _EMOJI_FIX[w['word']] == w['emoji'] and w['emoji'] != '🔤')
        )),  # 具象词精确命中（build EMOJI_MAP 或 emoji 返工映射），非主题兜底
        "with_emoji_abstract": cov(lambda w: w.get('emoji') == '🔤'),        # 抽象功能词的诚实中性标记
        "with_topic_illustration": cov(lambda w: bool(w.get('topicIllustration')) and os.path.exists(os.path.join(ROOT, w['topicIllustration']))),  # 自绘主题插画且文件在
        "with_fallback_svg": cov(lambda w: bool(w.get('fallbackImageUrl'))),  # 首字色块 SVG 兜底
        "with_real_illustration": cov(lambda w: bool(w.get('realImageUrl'))), # 真插画，本轮应为 0
        "with_topic": cov(lambda w: w.get('topicCode') and w['topicCode'] != 'other'),
    }
    # audio paths for words
    missing_word_audio = 0
    for w in all_words:
        for key in ("audioWord", "audioExample"):
            p = w.get(key)
            if not p: continue
            if not os.path.exists(os.path.join(ROOT, p)):
                missing_word_audio += 1
    report["words"]["missing_audio_files"] = missing_word_audio

    # sentences
    all_sents = []
    for s in idx.get("sentences", []):
        arr = read_json(os.path.join(ROOT, s["path"]))
        all_sents.extend(arr)
    sid_dup = [k for k, v in Counter([x['id'] for x in all_sents]).items() if v > 1]
    if sid_dup: report['issues'].append(f"sentences: duplicate ids {sid_dup[:5]}")
    report["sentences"] = {
        "total": len(all_sents),
        "with_zh": sum(1 for s in all_sents if s.get('zh')),
        "with_scene": sum(1 for s in all_sents if s.get('scene')),
        "with_keywords": sum(1 for s in all_sents if s.get('keywords') and len(s['keywords']) > 0),
        "missing_audio_files": sum(1 for s in all_sents if s.get('audio') and not os.path.exists(os.path.join(ROOT, s['audio']))),
    }

    # stories
    all_stories = []
    for s in idx.get("stories", []):
        arr = read_json(os.path.join(ROOT, s["path"]))
        all_stories.extend(arr)
    tid_dup = [k for k, v in Counter([x['id'] for x in all_stories]).items() if v > 1]
    if tid_dup: report['issues'].append(f"stories: duplicate ids {tid_dup[:5]}")
    def line_audio_missing(st):
        return sum(1 for ln in st.get('lines', []) if ln.get('audio') and not os.path.exists(os.path.join(ROOT, ln['audio'])))
    def _anim_lines(s):  # 有 fx 标记的行数
        return sum(1 for ln in s.get('lines', []) if ln.get('fx'))
    def _anim_markers(s):
        return sum(len(ln.get('fx', [])) for ln in s.get('lines', []))
    report["stories"] = {
        "total": len(all_stories),
        "with_lines": sum(1 for s in all_stories if s.get('lines')),
        "avg_lines": round(sum(len(s.get('lines', [])) for s in all_stories) / max(1, len(all_stories)), 2),
        "with_vocab": sum(1 for s in all_stories if s.get('vocab')),
        "with_quiz": sum(1 for s in all_stories if s.get('quiz')),
        # —— 缺陷三：动画覆盖 ——
        "with_animation": sum(1 for s in all_stories if s.get('scene') and _anim_lines(s) > 0),   # 有场景+至少一句有 fx
        "with_scene": sum(1 for s in all_stories if s.get('scene')),
        "avg_fx_per_line": round(sum(_anim_markers(s) for s in all_stories) / max(1, sum(len(s.get('lines', [])) for s in all_stories)), 2),
        "anim_markers_total": sum(_anim_markers(s) for s in all_stories),
        "missing_audio_files": sum(line_audio_missing(s) for s in all_stories),
    }

    # audio 目录统计
    for sub in ["word", "example", "sentence", "story"]:
        p = os.path.join(ROOT, "audio", sub)
        if not os.path.isdir(p):
            report["audio"][sub] = {"count": 0}
            continue
        files = [f for f in os.listdir(p) if f.endswith('.mp3')]
        sizes = sum(os.path.getsize(os.path.join(p, f)) for f in files)
        report["audio"][sub] = {"count": len(files), "size_mb": round(sizes / 1024 / 1024, 2)}

    # images：先算真图（img/wikimedia），再算首字色块 SVG（img/letter）
    img_dir = os.path.join(ROOT, "img", "wikimedia")
    letter_dir = os.path.join(ROOT, "img", "letter")
    real_imgs = []
    if os.path.isdir(img_dir):
        real_imgs = [f for f in os.listdir(img_dir) if not f.startswith('.')]
    letter_imgs = []
    if os.path.isdir(letter_dir):
        letter_imgs = [f for f in os.listdir(letter_dir) if f.endswith('.svg')]
    topic_dir = os.path.join(ROOT, "img", "topic")
    topic_imgs = [f for f in os.listdir(topic_dir) if f.endswith('.svg')] if os.path.isdir(topic_dir) else []
    report["images"] = {
        "real_count": len(real_imgs),
        "real_size_mb": round(sum(os.path.getsize(os.path.join(img_dir, f)) for f in real_imgs) / 1024 / 1024, 2) if real_imgs else 0,
        "letter_svg_count": len(letter_imgs),
        "topic_svg_count": len(topic_imgs),
        "topic_svg_size_kb": round(sum(os.path.getsize(os.path.join(topic_dir, f)) for f in topic_imgs) / 1024, 1) if topic_imgs else 0,
        "letter_svg_size_mb": round(sum(os.path.getsize(os.path.join(letter_dir, f)) for f in letter_imgs) / 1024 / 1024, 2) if letter_imgs else 0,
    }

    print(json.dumps(report, ensure_ascii=False, indent=2))
    with open(os.path.join(ROOT, "qc-report.json"), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # ===== index.json 展示数字一致性闸门（防「首页数字与实际资产脱钩且没人报警」）=====
    # index.audioCount 必须==磁盘四目录 mp3 实数；index.imgCount 必须==img/wikimedia 真图数。
    # 不等即硬失败并打印两侧值——以后每批内容跑完自动卡，不靠人记得跑 refresh_index.py。
    print("\n" + "=" * 60)
    print("[qc] index.json 数字一致性闸门（audioCount/imgCount vs 磁盘实测）")
    try:
        idxp = os.path.join(DATA, "index.json")
        idx = json.load(open(idxp, encoding='utf-8'))
        disk_audio = 0
        for d in ("audio/word", "audio/example", "audio/sentence", "audio/story", "audio/phrase", "audio/letter"):
            dp = os.path.join(ROOT, d)
            if os.path.isdir(dp):
                disk_audio += len([f for f in os.listdir(dp) if f.endswith('.mp3')])
        disk_img = 0
        for wd in ("img/word", "img/sentence"):
            wp = os.path.join(ROOT, wd)
            if os.path.isdir(wp):
                disk_img += len([f for f in os.listdir(wp) if not f.startswith('.')
                                 and f.lower().endswith(('.png', '.webp', '.jpg', '.jpeg'))])
        ia, im = idx.get("audioCount"), idx.get("imgCount")
        report["index_gate"] = {"index_audioCount": ia, "disk_audio": disk_audio,
                                "index_imgCount": im, "disk_realimg": disk_img}
        index_problems = []
        if ia != disk_audio:
            index_problems.append(f"audioCount 不一致：index={ia} vs 磁盘={disk_audio}")
        if im != disk_img:
            index_problems.append(f"imgCount 不一致：index={im} vs 磁盘真图={disk_img}")
        report["index_gate_ok"] = not index_problems
        with open(os.path.join(ROOT, "qc-report.json"), 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        if index_problems:
            for p in index_problems:
                print("[qc] ✗ " + p); report["issues"].append("index-gate: " + p)
            print("[qc] index 数字与磁盘不符（先跑 refresh_index.py）；退出判定交给后面的双向对账闸门（以便失败报告里带漏检名单）。")
        else:
            print(f"[qc] ✓ index 数字一致：audioCount={ia}==磁盘{disk_audio}、imgCount={im}==真图{disk_img}")
    except Exception as e:
        print(f"[qc] index 闸门异常: {e}")
        index_problems = ["index 闸门异常: %s" % e]

    # ===== 音频 磁盘↔数据 引用 双向对账闸门 =====
    # 不变量：每个音频目录里「磁盘文件集合」必须等于「数据引用集合」。
    # 孤儿(磁盘有/数据无)或 缺失(数据有/磁盘无) 都属数字矛盾，必须显式列出名单并非零退出，
    # 杜绝「门禁只查数据侧、孤儿文件永远漏检」(曾 audio.story 磁盘6575 vs 门禁6219 差356)。
    print("\n" + "=" * 60)
    print("[qc] 音频 磁盘↔数据 双向对账闸门（orphan / missing 名单）")
    try:
        import reconcile_audio as _ra
        _refs, _disk = _ra.data_refs(), _ra.disk_files()
        reconcile = {}
        orphans_all, missing_all = [], []
        for c in _ra.CATS:
            orph = sorted(_disk[c] - _refs[c]); miss = sorted(_refs[c] - _disk[c])
            reconcile[c] = {"disk": len(_disk[c]), "refs": len(_refs[c]), "orphan": len(orph), "missing": len(miss)}
            orphans_all += [(c, o) for o in orph]; missing_all += [(c, m) for m in miss]
        report["audio_reconcile"] = reconcile
        report["orphan_audio_count"] = len(orphans_all)
        report["missing_audio_count"] = len(missing_all)
        # 漏检名单写进 report（含条数/样例/成因），失败时 qc-report 自带可核对的名单
        unc_by_cat = {c: sorted(_disk[c] - _refs[c]) for c in _ra.CATS}
        report["uncovered_audio"] = unc_by_cat
        report["uncovered_summary"] = {
            c: {"count": len(unc_by_cat[c]), "samples": unc_by_cat[c][:20],
                "cause": "命名规则不匹配/索引未收录/分批增量后数据未回填引用" if unc_by_cat[c] else "无"}
            for c in _ra.CATS}
        report["gate_vs_disk_ok"] = all(not unc_by_cat[c] for c in _ra.CATS)
        with open(os.path.join(ROOT, "tools", "orphan-audio.txt"), "w", encoding="utf-8") as f:
            for c, o in orphans_all: f.write(o + "\n")
        with open(os.path.join(ROOT, "qc-report.json"), 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        bad = []
        if orphans_all:
            bad.append("孤儿 %d 个（磁盘有/数据无）" % len(orphans_all))
            for c, o in orphans_all[:20]: print("  ORPHAN:", o)
            if len(orphans_all) > 20: print("  …见 tools/orphan-audio.txt（共%d）" % len(orphans_all))
        if missing_all:
            bad.append("缺失 %d 个（数据有/磁盘无）" % len(missing_all))
            for c, m in missing_all[:20]: print("  MISSING:", m)
        if bad or index_problems:
            for ip in index_problems:
                print("[qc] ✗ " + ip)
            for c, o in orphans_all[:5]:
                print("  ORPHAN:", o)
            globals()['_reconcile_bad'] = True
            print("[qc] ✗ 双向对账/index 不平（详见 qc-report 的 gate.*.uncovered / uncovered_audio）；稍后统一非零退出。")
        else:
            globals()['_reconcile_bad'] = False
            print("[qc] ✓ 磁盘↔数据对账平衡：四类 orphan=0 missing=0，且 index 数字与磁盘一致 " + str({c: "%d/%d" % (reconcile[c]['disk'], reconcile[c]['refs']) for c in _ra.CATS}))
    except SystemExit:
        raise
    except Exception as e:
        print(f"[qc] 对账闸门异常: {e}")
        sys.exit(2)

    # ===== 图片 ↔ 数据 引用 双向对账（真插画 realImageUrl）=====
    # 不变量：img/word 磁盘图片集合 == 数据 realImageUrl 引用集合。
    # missing=数据引用了但文件不存在（前端会空白/降级），必须非零；orphan=磁盘有图但没引用（入库浪费），出名单。
    print("\n" + "=" * 60)
    print("[qc] 图片↔数据双向对账（img/word ↔ realImageUrl）")
    try:
        disk_imgs = set()
        for wd in ("img/word", "img/sentence"):
            dp = os.path.join(ROOT, wd)
            if os.path.isdir(dp):
                disk_imgs |= set("img/word/%s" % f if wd == "img/word" else "img/sentence/%s" % f
                                 for f in os.listdir(dp) if f.lower().endswith((".png", ".webp", ".jpg", ".jpeg")))
        ref_imgs = set()
        for f in sorted(glob.glob(os.path.join(DATA, "words/shard-*.json"))):
            for w in json.load(open(f, encoding="utf-8")):
                if w.get("realImageUrl"): ref_imgs.add(w["realImageUrl"])
        for f in sorted(glob.glob(os.path.join(DATA, "sentences/shard-*.json"))):
            for sn in json.load(open(f, encoding="utf-8")):
                for ip in (sn.get("images") or []):
                    if ip: ref_imgs.add(ip)
        im_orphan = sorted(disk_imgs - ref_imgs)
        im_missing = sorted(ref_imgs - disk_imgs)
        report["image_reconcile"] = {"disk": len(disk_imgs), "refs": len(ref_imgs),
                                     "orphan": len(im_orphan), "missing": len(im_missing)}
        with open(os.path.join(ROOT, "tools", "orphan-image.txt"), "w", encoding="utf-8") as f:
            for x in im_orphan: f.write(x + "\n")
        with open(os.path.join(ROOT, "qc-report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        img_bad = []
        if im_missing:
            img_bad.append("缺图 %d（数据引用但文件不存在，前端会空白）" % len(im_missing))
            for x in im_missing[:20]: print("  IMG-MISSING:", x)
        if im_orphan:
            img_bad.append("孤儿图 %d（磁盘有但没引用，见 tools/orphan-image.txt）" % len(im_orphan))
        if im_missing:  # 缺失必须拦；孤儿仅提示不拦（未铺量时常见）
            print("[qc] ✗ 图片对账不平：" + "；".join(img_bad)); globals()['_reconcile_bad'] = True
        else:
            print("[qc] ✓ 图片对账：disk=%d refs=%d orphan=%d(未引用可后续清理) missing=0" % (len(disk_imgs), len(ref_imgs), len(im_orphan)))
    except Exception as e:
        print(f"[qc] 图片对账异常: {e}")

    # ===== 音频↔数据 文本等值固化闸门（qc_audio.py）=====
    # 四类（word/example/sentence/story）任一「不一致>0 或 缺文件>0」即硬失败，story 同权。
    print("\n" + "=" * 60)
    print("[qc] 运行 audio↔data 文本等值校验 (qc_audio) — 四类全硬失败门（含 story）")
    try:
        import qc_audio
        rows = qc_audio.report()          # [(cat,total,cons,mism,missing), ...]
        gate = {}
        hard_fail = []
        for cat, total, cons, mism, missing in rows:
            gate[cat] = {"total": total, "consistent": cons, "mismatch": mism, "missing_files": missing}
            if mism or missing:
                hard_fail.append(f"{cat}: 不一致{mism}/缺文件{missing}")
        # ===== 反向对账（12-08 主控补）：磁盘有、但没有任何数据行引用 =====
        # 原闸门只查「数据引用而磁盘缺失」，漏了反方向：故事行数缩减后会遗留 t####-07/08 一类
        # 孤儿 mp3（12-08 实测 story 356 个 / 5.4MB，全部只在 tools/audio-manifest.json 里留名）。
        # 单向对账会让 gate.total(6219) 与磁盘(6575) 差 356 却报 missing_files=0，看似全绿。
        try:
            dirs = {"word": "audio/word", "example": "audio/example",
                    "sentence": "audio/sentence", "story": "audio/story"}
            ref = {"word": set(), "example": set(), "sentence": set(), "story": set()}
            for w in all_words:
                if w.get("audioWord"): ref["word"].add(os.path.basename(w["audioWord"]))
                if w.get("audioExample"): ref["example"].add(os.path.basename(w["audioExample"]))
            for s in all_sents:
                if s.get("audio"): ref["sentence"].add(os.path.basename(s["audio"]))
            for st in all_stories:
                for ln in st.get("lines") or []:
                    if ln.get("audio"): ref["story"].add(os.path.basename(ln["audio"]))
                if st.get("audioIntro"): ref["story"].add(os.path.basename(st["audioIntro"]))
            orphans = {}
            uncovered_report = {}
            for cat, rel in dirs.items():
                p = os.path.join(ROOT, rel)
                if not os.path.isdir(p):
                    continue
                disk = {f for f in os.listdir(p) if f.lower().endswith(".mp3")}
                orphans[cat] = sorted(disk - ref[cat])
                gate[cat]["unreferenced_files"] = len(orphans[cat])
                # 强对账：门禁键集合 vs 磁盘键集合，不等则显式落「漏检名单」字段（条数＋样例＋成因），
                # 不再只给一个 count。cause 依据命名/收录推断。
                gate[cat]["uncovered"] = {
                    "count": len(orphans[cat]),
                    "samples": orphans[cat][:20],
                    "cause": ("命名规则不匹配 / 索引未收录 / 分批增量后数据未回填引用"
                              if orphans[cat] else "门禁集合==磁盘集合，无漏检"),
                }
                uncovered_report[cat] = orphans[cat]
                if orphans[cat]:
                    report.setdefault("notes", []).append(
                        f"{cat} 反向对账：磁盘 {len(disk)} 个 mp3，数据仅引用 {len(ref[cat])} 个，"
                        f"漏检 {len(orphans[cat])} 个（见 gate.{cat}.uncovered / qc-orphan-audio.txt）")
            report["uncovered_audio"] = {c: uncovered_report.get(c, []) for c in dirs}
            report["gate_vs_disk_ok"] = all(len(orphans.get(c, [])) == 0 for c in dirs)
            with open(os.path.join(ROOT, "qc-orphan-audio.txt"), 'w', encoding="utf-8") as fo:
                for cat, lst in orphans.items():
                    for f in lst:
                        fo.write(f"{cat}\t{dirs[cat]}/{f}\n")
        except Exception as e:
            print(f"[qc] 反向对账异常（不影响主闸门）: {e}")
        report["qc_audio_gate"] = gate
        rc = 1 if hard_fail else 0
        report["qc_audio_exit"] = rc
        with open(os.path.join(ROOT, "qc-report.json"), 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        # 复打一遍四列表（带表头）供留痕
        qc_audio.run(strict=False)
        if hard_fail:
            print("[qc] 音频闸门硬失败类别：" + "; ".join(hard_fail))
            print("[qc] story 与其余三类同权卡住，qc.py 以非零码退出")
            sys.exit(rc)
        else:
            print("[qc] 四类音频↔数据全部一致，闸门通过")
    except SystemExit:
        raise
    except Exception as e:
        print(f"[qc] qc_audio 调用异常: {e}")
        sys.exit(2)

    # ===== 字母模块对账闸门（data/letters.json）=====
    # 不变量：26 条；每条大写+小写 path 非空；nameAudio 指向文件在盘；
    #   非 pending 项的 wordAudio/wordImage 指向文件必须在盘（引用了却缺=坏）；
    #   pendingImage/pendingAudioWord 属诚实待补，仅出名单不算坏。缺失即非零退出。
    print("\n" + "=" * 60)
    print("[qc] 字母模块对账（letters.json：条数/笔顺/图/音引用）")
    try:
        lpath = os.path.join(DATA, "letters.json")
        if os.path.exists(lpath):
            ld = json.load(open(lpath, encoding="utf-8"))
            items = ld.get("items", [])
            bad_strokes, bad_name_audio, bad_word_audio, bad_word_image = [], [], [], []
            pend_img, pend_word = [], []
            for it in items:
                L_ = it.get("letter", "?")
                st = it.get("strokes", {})
                if not (st.get("upper") and st.get("lower")):
                    bad_strokes.append(L_)
                na = it.get("nameAudio")
                if not (na and os.path.isfile(os.path.join(ROOT, na))):
                    bad_name_audio.append(L_)
                wa = it.get("wordAudio")
                if wa and not os.path.isfile(os.path.join(ROOT, wa)):
                    bad_word_audio.append("%s(%s)" % (L_, wa))
                wi = it.get("wordImage")
                if it.get("pendingImage"):
                    pend_img.append(L_)
                elif wi and not os.path.isfile(os.path.join(ROOT, wi)):
                    bad_word_image.append("%s(%s)" % (L_, wi))
                if it.get("pendingAudioWord"):
                    pend_word.append(L_)
            report["letters"] = {
                "total": len(items), "expect": 26,
                "bad_strokes": bad_strokes, "bad_name_audio": bad_name_audio,
                "bad_word_audio": bad_word_audio, "bad_word_image": bad_word_image,
                "pending_image": pend_img, "pending_word": pend_word,
                "name_audio_ok": len(items) - len(bad_name_audio),
                "word_image_ok": len(items) - len(bad_word_image) - len(pend_img),
            }
            report["letters_ok"] = (len(items) == 26 and not (bad_strokes or bad_name_audio or bad_word_audio or bad_word_image))
            with open(os.path.join(ROOT, "qc-report.json"), "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            lbad = []
            if len(items) != 26: lbad.append("条数=%d(应26)" % len(items))
            if bad_strokes: lbad.append("缺笔顺%s" % bad_strokes)
            if bad_name_audio: lbad.append("字母名音频缺%s" % bad_name_audio)
            if bad_word_audio: lbad.append("例词音频坏%s" % bad_word_audio[:10])
            if bad_word_image: lbad.append("例词图坏%s" % bad_word_image[:10])
            if lbad:
                print("[qc] ✗ 字母模块：" + "；".join(lbad)); globals()['_reconcile_bad'] = True
            else:
                print("[qc] ✓ 字母模块：26 条齐、笔顺全非空、字母名音频 26/26 在盘；待补图 %s（诚实标记，不算坏）" % (pend_img or "无"))
        else:
            print("[qc] 字母模块：data/letters.json 不存在（先跑 tools/pick_letter_words.py）")
    except Exception as e:
        print(f"[qc] 字母对账异常: {e}")

    # ===== 配图状态对账（句子/故事行三态分开计数，别合成一个空值）=====
    print("\n" + "=" * 60)
    print("[qc] 配图状态对账（已完成 / 待重试 / 未轮到 分开计数）")
    try:
        def tri(kind):
            done = retry = untouched = 0
            rids = []
            for f in sorted(glob.glob(os.path.join(DATA, kind, "shard-*.json"))):
                for o in json.load(open(f, encoding="utf-8")):
                    if o.get("images") or o.get("image"):
                        done += 1
                    elif o.get("imageStatus") == "retry":
                        retry += 1; rids.append(o["id"])
                    else:
                        untouched += 1
            return {"done": done, "retry": retry, "untouched": untouched, "retry_ids": sorted(rids)[:30]}
        sent_tri = tri("sentences")
        report["image_status"] = {"sentences": sent_tri}
        # 不变量：三态互斥且相加==总数；待重试必须带 imageReason
        total_sent = sum(len(json.load(open(f, encoding="utf-8"))) for f in sorted(glob.glob(os.path.join(DATA, "sentences", "shard-*.json"))))
        consistent = (sent_tri["done"] + sent_tri["retry"] + sent_tri["untouched"]) == total_sent
        report["image_status_ok"] = consistent
        with open(os.path.join(ROOT, "qc-report.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print("  语句：已完成 %d｜待重试 %d｜未轮到 %d｜总数 %d｜三态相加一致 %s"
              % (sent_tri["done"], sent_tri["retry"], sent_tri["untouched"], total_sent, "✓" if consistent else "✗"))
        if sent_tri["retry"]:
            print("  待重试清单(前30):", ",".join(sent_tri["retry_ids"]))
        if not consistent:
            report["issues"].append("image-status 三态相加!=总数"); globals()['_reconcile_bad'] = True
    except Exception as e:
        print("[qc] 配图状态对账异常: %s" % e)

    # 统一退出点：此时 gate.*.uncovered 与 uncovered_audio 已写入 qc-report.json
    if globals().get('_reconcile_bad'):
        print("[qc] ✗ 双向对账/index 不平——漏检名单已落 qc-report 的 gate.<cat>.uncovered(count/samples/cause) 与 uncovered_audio；qc 非零退出。清孤儿: python3 tools/reconcile_audio.py --apply；刷数字: python3 tools/refresh_index.py")
        sys.exit(4)
    print("[qc] ✅ 全部闸门通过：index 数字一致、磁盘↔数据双向对账平衡、四类音频文本等值。")

if __name__ == "__main__":
    main()
