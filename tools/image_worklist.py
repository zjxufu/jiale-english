#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""image_worklist.py — 按数据/磁盘实况生成待出图工单（A/B/C 三层），9 件/批，断点续跑。

三层口径：
  A  sentence = 语句无 images 者（imageStatus=retry 也排入，优先）；
     phrase   = 有 phrases 但无 phrasesImage 的词条（167 项，一项=该词全部短语一张图）。
  B  storycover = 故事无 coverImage 者（1000 项，新增字段）。
  C  storyline  = 故事逐行无 image 者（6219 项，前端已支持逐句换图）。

用法：
  python3 tools/image_worklist.py --report
  python3 tools/image_worklist.py --layer A --limit 3 --out /tmp/jle-work-A.json
  python3 tools/image_worklist.py --layer B --limit 3 --out /tmp/jle-work-B.json
  python3 tools/image_worklist.py --layer C --limit 3 --out /tmp/jle-work-C.json
输出 batches: [{tag, items:[{kind,id,text,zh,scene?,sid?}...]}]，每批最多 9 件。
"""
import os, sys, json, glob, argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BATCH = 9


def load_shards(kind):
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'data', kind, 'shard-*.json'))):
        out.extend(json.load(open(f, encoding='utf-8')))
    return out


def collect():
    sents = load_shards('sentences')
    stories = load_shards('stories')
    words = load_shards('words')

    A = []
    for s in sents:
        if s.get('images'):
            continue
        A.append({'kind': 'sentence', 'id': s['id'], 'text': s.get('en', ''),
                  'zh': s.get('zh', ''), 'scene': s.get('scene', ''),
                  'retry': 1 if s.get('imageStatus') == 'retry' else 0})
    for w in words:
        if w.get('phrases') and not w.get('phrasesImage'):
            ph = w['phrases']
            # 短语文本：每个短语的 zh 里含完整搭配（如 "a photo 拍照"）；拼成可画的短句
            txt = '; '.join([str(x.get('en', '')) + ' ' + str(x.get('zh', '')) for x in ph[:3]])
            A.append({'kind': 'phrase', 'id': w['id'], 'text': txt,
                      'zh': w.get('word', ''), 'scene': 'phrase', 'retry': 0})
    A.sort(key=lambda x: (-x['retry'], x['id']))

    B = [{'kind': 'storycover', 'id': s['id'], 'text': s.get('title', ''),
          'zh': s.get('titleZh', ''), 'scene': s.get('topicCode', ''), 'retry': 0}
         for s in stories if not s.get('coverImage')]
    B.sort(key=lambda x: x['id'])

    C = []
    for s in stories:
        for i, ln in enumerate(s.get('lines', []), 1):
            if ln.get('image'):
                continue
            C.append({'kind': 'storyline', 'id': '%s-%02d' % (s['id'], i),
                      'text': ln.get('en', ''), 'zh': ln.get('zh', ''),
                      'scene': s.get('topicCode', ''), 'sid': s['id'],
                      'retry': 1 if ln.get('imageStatus') == 'retry' else 0})
    C.sort(key=lambda x: (-x['retry'], x['id']))
    return A, B, C


def batchify(items, limit):
    out = []
    for i in range(0, min(len(items), limit * BATCH), BATCH):
        out.append({'items': items[i:i + BATCH]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--report', action='store_true')
    ap.add_argument('--layer', choices=['A', 'B', 'C'])
    ap.add_argument('--limit', type=int, default=3)
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    A, B, C = collect()
    layers = {'A': A, 'B': B, 'C': C}
    if a.report:
        for k, v in layers.items():
            kinds = {}
            for x in v:
                kinds[x['kind']] = kinds.get(x['kind'], 0) + 1
            print('%s: %d 项 %s | ≈%d 批' % (k, len(v), kinds, (len(v) + BATCH - 1) // BATCH))
        return
    if not a.layer:
        ap.error('需 --layer A|B|C 或 --report')
    items = layers[a.layer]
    data = {'layer': a.layer, 'pending': len(items),
            'batches': batchify(items, a.limit)}
    txt = json.dumps(data, ensure_ascii=False, indent=1)
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(txt + '\n')
        print('写出 %s：%d 批 / %d 项（该层剩余 %d）' %
              (a.out, len(data['batches']), sum(len(b['items']) for b in data['batches']), len(items)))
    else:
        print(txt)


if __name__ == '__main__':
    main()
