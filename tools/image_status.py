#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""image_status.py — 给句子/故事行加显式配图状态位（对齐字母模块 pendingImage 做法）。

三态互斥（qc 分开计数，别合成一个空值）：
  已完成   = s.images 非空（图已入库）
  待重试   = s.imageStatus == "retry"（生成失败待补，带 imageReason / imageAttempts）
  未轮到   = 既无 images 也无 retry 标记（还没排到）

用法：
  python3 tools/image_status.py mark --kind sentence --ids s0202,s0203 --reason "grid fetch-failed x2"
  python3 tools/image_status.py clear --kind sentence --ids s0211   # 成功出图后清 retry 位
  python3 tools/image_status.py report
只写 imageStatus/imageReason/imageAttempts 三个元数据字段，不动正文；保留各分片原分隔符/换行。
"""
import sys, os, json, glob, argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Store:
    def __init__(self, kind):
        self.arrays = {}; self.index = {}; self.sep = {}; self.trailing = {}; self.touched = set()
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
        f, i = self.index[_id]
        return f, self.arrays[f][i]

    def flush(self):
        for f in self.touched:
            txt = json.dumps(self.arrays[f], ensure_ascii=False, separators=self.sep[f])
            if self.trailing[f]:
                txt += '\n'
            open(f, 'w', encoding='utf-8').write(txt)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['mark', 'clear', 'report'])
    ap.add_argument('--kind', default='sentences')
    ap.add_argument('--ids', default='')
    ap.add_argument('--reason', default='grid fetch-failed')
    a = ap.parse_args()
    st = Store(a.kind)
    ids = [x for x in a.ids.split(',') if x.strip()]

    if a.cmd == 'mark':
        n = 0
        for _id in ids:
            got = st.get(_id)
            if not got:
                print('  不在库:', _id); continue
            f, o = got
            o['imageStatus'] = 'retry'
            o['imageReason'] = a.reason
            o['imageAttempts'] = int(o.get('imageAttempts', 0)) + 1
            st.touched.add(f); n += 1
        st.flush()
        print('标记待重试 %d 条（%s）' % (n, a.kind))
    elif a.cmd == 'clear':
        n = 0
        for _id in ids:
            got = st.get(_id)
            if not got:
                continue
            f, o = got
            for k in ('imageStatus', 'imageReason'):
                if k in o:
                    del o[k]
            st.touched.add(f); n += 1
        st.flush()
        print('清除待重试位 %d 条' % n)
    else:  # report
        done = retry = untouched = 0
        retry_ids = []
        for arr in st.arrays.values():
            for o in arr:
                if o.get('images'):
                    done += 1
                elif o.get('imageStatus') == 'retry':
                    retry += 1; retry_ids.append(o['id'])
                else:
                    untouched += 1
        print('%s：已完成 %d｜待重试 %d｜未轮到 %d' % (a.kind, done, retry, untouched))
        if retry_ids:
            print('  待重试清单:', ','.join(sorted(retry_ids)))


if __name__ == '__main__':
    main()
