#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""image_land.py — 把一个 3×3 网格图落盘为 9 张成品：切片→回填→刷计数→QC。

kind 支持：sentence / storyline / storycover / phrase
  sentence   → img/sentence/<id>.jpg，写 sentences[].images
  storyline  → img/story/<id>.jpg，写 stories[].lines[i].image
  storycover → img/story/cover/<id>.jpg，写 stories[].coverImage
  phrase     → img/phrase/<id>.jpg，写 words[].phrasesImage

只写上述图片/字段，绝不改 en/zh/audio/example 等正文。保留分片原分隔符与结尾换行。
用法：python3 tools/image_land.py <grid.png> <items.json> <outdir> [--dry]
"""
import os, sys, json, glob, shutil, hashlib, subprocess
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, 'tools')


def sha(p):
    return hashlib.sha1(open(p, 'rb').read()).hexdigest()


class Store:
    def __init__(self, kind):
        self.arrays = {}
        self.index = {}
        self.sep = {}
        self.trailing = {}
        self.touched = set()
        for f in sorted(glob.glob(os.path.join(ROOT, 'data', kind, 'shard-*.json'))):
            raw = open(f, encoding='utf-8').read()
            arr = json.loads(raw)
            self.arrays[f] = arr
            self.sep[f] = (', ', ': ') if '": ' in raw[:200] else (',', ':')
            self.trailing[f] = raw.endswith('\n')
            for i, o in enumerate(arr):
                self.index[o['id']] = (f, i)

    def get(self, _id):
        if _id not in self.index:
            return None
        f, i = self.index[self.index_id(_id)]
        return f, self.arrays[f][i]

    def index_id(self, _id):
        return _id

    def flush(self, dry):
        for f in self.touched:
            txt = json.dumps(self.arrays[f], ensure_ascii=False, separators=self.sep[f])
            if self.trailing[f]:
                txt += '\n'
            if not dry:
                open(f, 'w', encoding='utf-8').write(txt)
        return len(self.touched)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry' in sys.argv
    if len(args) < 3:
        print(__doc__); sys.exit(2)
    grid, items_path, outdir = args[0], args[1], args[2]
    items = json.load(open(items_path, encoding='utf-8'))

    # 1) 切片（含像素判据）；--cells <dir> 复用已核对/已去水印的切片
    if '--cells' in sys.argv:
        cells_dir = sys.argv[sys.argv.index('--cells') + 1]
        import shutil as _sh
        os.makedirs(outdir, exist_ok=True)
        for f in glob.glob(os.path.join(cells_dir, 'cell_*.png')):
            _sh.copy2(f, os.path.join(outdir, os.path.basename(f)))
        print('复用已核对切片:', cells_dir)
    else:
        cmd = [sys.executable, os.path.join(TOOLS, 'grid_slice.py'), grid, '3', outdir]
        r = subprocess.run(cmd, cwd=ROOT)
        if r.returncode != 0:
            print('切片判据未过，中止回填'); sys.exit(3)

    # 2) 准备 Store
    sent = Store('sentences'); sto = Store('stories'); word = Store('words')
    copied = skipped = missing = 0
    problems = []

    def put(cell, dest):
        nonlocal copied, skipped
        absp = os.path.join(ROOT, dest)
        if os.path.exists(absp) and sha(absp) == sha(cell):
            skipped += 1; return
        if not dry:
            os.makedirs(os.path.dirname(absp), exist_ok=True)
            Image.open(cell).convert('RGB').save(absp, 'JPEG', quality=88)
        copied += 1

    for k, it in enumerate(items):
        cell = os.path.join(outdir, 'cell_%02d.png' % k)
        if not os.path.isfile(cell):
            problems.append('cell 缺 cell_%02d' % k); missing += 1; continue
        kind, _id = it['kind'], it['id']
        if kind == 'sentence':
            got = sent.get(_id)
            if not got:
                problems.append('语句 id 不在库:' + _id); missing += 1; continue
            f, o = got
            dest = 'img/sentence/%s.jpg' % _id
            put(cell, dest)
            if o.get('images') != [dest]:
                o['images'] = [dest]; sent.touched.add(f)
        elif kind == 'storyline':
            sid, ln = _id.rsplit('-', 1)
            got = sto.get(sid)
            if not got:
                problems.append('故事 id 不在库:' + sid); missing += 1; continue
            f, st = got
            i = int(ln) - 1
            if not (0 <= i < len(st.get('lines', []))):
                problems.append('行号越界:' + _id); missing += 1; continue
            dest = 'img/story/%s.jpg' % _id
            put(cell, dest)
            if st['lines'][i].get('image') != dest:
                st['lines'][i]['image'] = dest; sto.touched.add(f)
        elif kind == 'storycover':
            got = sto.get(_id)
            if not got:
                problems.append('故事 id 不在库:' + _id); missing += 1; continue
            f, st = got
            dest = 'img/story/cover/%s.jpg' % _id
            put(cell, dest)
            if st.get('coverImage') != dest:
                st['coverImage'] = dest; sto.touched.add(f)
        elif kind == 'phrase':
            got = word.get(_id)
            if not got:
                problems.append('词 id 不在库:' + _id); missing += 1; continue
            f, w = got
            dest = 'img/phrase/%s.jpg' % _id
            put(cell, dest)
            if w.get('phrasesImage') != dest:
                w['phrasesImage'] = dest; word.touched.add(f)
        else:
            problems.append('未知 kind:' + kind); missing += 1

    ns = sent.flush(dry); nt = sto.flush(dry); nw = word.flush(dry)
    print('落盘：搬运 %d｜幂等跳过 %d｜缺失 %d｜改写分片 sentences %d stories %d words %d%s'
          % (copied, skipped, missing, ns, nt, nw, '（--dry）' if dry else ''))
    if problems:
        print('问题：', problems[:20])
    sys.exit(0 if missing == 0 else 4)


if __name__ == '__main__':
    main()
