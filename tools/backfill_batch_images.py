#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""backfill_batch_images.py — 把切片好的格子图回填到数据（句子图 / 故事分行图）。

manifest = JSON 数组，每项：
  {"kind":"sentence","id":"s0001","cell":"/abs/cell_00.png"}
  {"kind":"storyline","id":"t0003-01","cell":"/abs/cell_03.png"}   # id 已含 storyid-行号(1基)
约定：
  sentence → img/sentence/<id>.jpg，置 s["images"]=[该路径]
  storyline → img/story/<id>.jpg，置对应 story.lines[行号-1]["image"]=该路径
只改 images/image 两个字段，绝不动 en/zh/audio/example 等；分片按原紧凑格式回写。
幂等：目标图已存在且同内容则跳过搬运，仍确保字段已设。
用法：python3 tools/backfill_batch_images.py <manifest.json> [--dry]
"""
import sys, os, json, glob, hashlib
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha(p):
    return hashlib.sha1(open(p, 'rb').read()).hexdigest()


class Store:
    """按分片加载并保留数组引用，改完整体写回（避免重复 load 丢改动）。"""
    def __init__(self, kind):
        self.arrays = {}          # shard_path -> list
        self.index = {}           # id -> (shard_path, position)
        for f in sorted(glob.glob(os.path.join(ROOT, 'data', kind, 'shard-*.json'))):
            arr = json.load(open(f, encoding='utf-8'))
            self.arrays[f] = arr
            for i, o in enumerate(arr):
                self.index[o['id']] = (f, i)

    def get(self, _id):
        if _id not in self.index:
            return None
        f, i = self.index[_id]
        return self.arrays[f][i]

    def flush(self, dry):
        if dry:
            return
        for f, arr in self.arrays.items():
            with open(f, 'w', encoding='utf-8') as w:
                json.dump(arr, w, ensure_ascii=False, separators=(', ', ': '))


def main():
    dry = '--dry' in sys.argv
    manifest = json.load(open(sys.argv[1], encoding='utf-8'))
    sent = Store('sentences')
    sto = Store('stories')
    copied = skipped = missing = 0
    problems = []

    def put(cell, dest):
        nonlocal copied, skipped
        absp = os.path.join(ROOT, dest)
        if os.path.exists(absp) and sha(absp) == sha(cell):
            skipped += 1
        else:
            if not dry:
                os.makedirs(os.path.dirname(absp), exist_ok=True)
                Image.open(cell).convert('RGB').save(absp, 'JPEG', quality=88)
            copied += 1

    for it in manifest:
        kind, cell, _id = it['kind'], it['cell'], it['id']
        if not os.path.isfile(cell):
            problems.append('cell 缺:%s' % cell); missing += 1; continue
        if kind == 'sentence':
            obj = sent.get(_id)
            if obj is None:
                problems.append('句子 id 不在库:%s' % _id); missing += 1; continue
            dest = 'img/sentence/%s.jpg' % _id
            put(cell, dest)
            if obj.get('images') != [dest]:
                obj['images'] = [dest]
        elif kind == 'storyline':
            sid, ln = _id.rsplit('-', 1)
            st = sto.get(sid)
            if st is None:
                problems.append('故事 id 不在库:%s' % _id); missing += 1; continue
            li = int(ln) - 1
            if not (0 <= li < len(st.get('lines', []))):
                problems.append('行号越界:%s(故事%s仅%d行)' % (_id, sid, len(st.get('lines', [])))); missing += 1; continue
            dest = 'img/story/%s.jpg' % _id
            put(cell, dest)
            if st['lines'][li].get('image') != dest:
                st['lines'][li]['image'] = dest
        else:
            problems.append('未知 kind:%s' % kind)

    sent.flush(dry)
    sto.flush(dry)
    print('回填：搬运 %d｜幂等跳过 %d｜缺失/越界 %d%s'
          % (copied, skipped, missing, '（--dry 未落盘）' if dry else ''))
    if problems:
        print('问题：', problems[:20])
    sys.exit(0 if missing == 0 else 4)


if __name__ == '__main__':
    main()
