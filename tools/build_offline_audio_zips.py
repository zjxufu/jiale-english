#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_offline_audio_zips.py — 把 audio/ 打成分类离线包 zip（每包 ≤ 上限，默认 55MB，
留余量给 GitHub 100MB 单文件硬线 + 传输），并产出 offline-audio/manifest.json：
  每个 zip 的 name / bytes / sha256 / count / contains（目录），供 App 内「一键下载离线音频」
  顺序拉取 + 断点续传 + 本地 sha 校验。zip 内保留 audio/<cat>/<file> 相对路径，解压即就位。

分桶策略：按类别聚合，单类别若超上限则再按文件名序切成多片（story 6219 件通常最大）。
幂等：固定排序 + ZIP 时间戳归零 → 同输入同字节（sha 稳定，App 校验可靠）。
用法：python3 tools/build_offline_audio_zips.py [--max-mb 55] [--out offline-audio] [--dry]
"""
import os, sys, json, zipfile, hashlib, argparse
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATS = ("word", "example", "sentence", "story", "phrase", "letter")


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def list_files():
    items = []
    for c in CATS:
        d = os.path.join(ROOT, 'audio', c)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith('.mp3'):
                p = os.path.join(d, f)
                items.append((c, 'audio/%s/%s' % (c, f), os.path.getsize(p)))
    return items


def bucketize(items, max_bytes):
    """按类别装箱；单类别累计超上限就另起一片（story-2.zip 等）。返回 [(bucket_name, [ (arcpath,abspath) ], bytes)]"""
    by_cat = OrderedDict((c, []) for c in CATS)
    for c, arc, sz in items:
        abspath = os.path.join(ROOT, arc)
        by_cat[c].append((arc, abspath, sz))
    buckets = []
    for c, lst in by_cat.items():
        if not lst:
            continue
        cur, cur_sz, part = [], 0, 1
        for arc, abspath, sz in lst:
            if cur and cur_sz + sz > max_bytes:
                buckets.append(('%s-%d' % (c, part), cur, cur_sz))
                cur, cur_sz, part = [], 0, part + 1
            cur.append((arc, abspath)); cur_sz += sz
        if cur:
            suffix = '' if part == 1 else '-%d' % part
            buckets.append((c + suffix, cur, cur_sz))
    return buckets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-mb', type=float, default=55.0)
    ap.add_argument('--out', default='offline-audio')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    max_bytes = int(a.max_mb * 1024 * 1024)
    items = list_files()
    total_bytes = sum(s for _, _, s in items)
    buckets = bucketize(items, max_bytes)
    outdir = os.path.join(ROOT, a.out)
    print('audio 文件 %d 件，合计 %.1f MB → 计划 %d 个 zip（上限 %.0fMB/个）'
          % (len(items), total_bytes / 1048576, len(buckets), a.max_mb))

    manifest = {'generated_note': 'sha256 为 zip 字节校验；App 内下载后必比对', 'max_mb': a.max_mb,
                'total_files': len(items), 'total_bytes': total_bytes, 'zips': []}
    if a.dry:
        for name, lst, sz in buckets:
            print('  %-16s %5d 件  %.1f MB' % (name + '.zip', len(lst), sz / 1048576))
        print('(--dry 未落盘)')
        return
    os.makedirs(outdir, exist_ok=True)
    for name, lst, sz in buckets:
        zpath = os.path.join(outdir, name + '.zip')
        # 固定顺序 + 时间戳归零 → 幂等字节
        with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for arc, abspath in sorted(lst):
                zi = zipfile.ZipInfo(arc, date_time=(1980, 1, 1, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                with open(abspath, 'rb') as f:
                    z.writestr(zi, f.read())
        zb = os.path.getsize(zpath)
        manifest['zips'].append({'name': name + '.zip', 'bytes': zb, 'sha256': sha256(zpath),
                                 'count': len(lst), 'contains': name.split('-')[0]})
        print('  写 %s %.1f MB (%d 件)' % (zpath, zb / 1048576, len(lst)))
    with open(os.path.join(outdir, 'manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print('manifest 写入 %s（%d 个 zip）' % (os.path.join(outdir, 'manifest.json'), len(manifest['zips'])))


if __name__ == '__main__':
    main()
