#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""grid_slice.py — 网格图按【实际像素】切成 N×N 子图 + 两道像素级可执行判据。

铁律（主控 12:0x）：模型会自选尺寸（探针请求 1024 实返 1254），故一律以 im.size 为准，
禁止写死 1024；切前断言 w%N==0 且 h%N==0，不等则 resize 到最近的 N 倍数再切（不用整数除法吃边）。

判据：
 ① 每格非空：格内灰度 std > 阈值（默认 6）；否则记 empty。
 ② 边界不粘连：格四周 2px 环带均值 若显著暗于格内中位（画了分隔线/串色），记 seam 警告。
 语义序核对（判据③「第 k 格==工单第 k 件」）由人工读 contact sheet 完成——本脚本可 --contact 出一张
 带序号+预期文本标签的拼版总览图，读一张即核全批顺序，序错整批作废重出。

用法：
  python3 tools/grid_slice.py <grid.png> <N> <outdir> [--empty-std 6] [--seam-delta 40]
      [--contact contact.png --labels labels.json]
  labels.json = ["预期第0格文本", ...]（长度须 == N*N）
退出码：0 全过；非 0 有 empty/seam（供脚本闸门）。
"""
import sys, os, json
from PIL import Image, ImageDraw, ImageStat


def nearest_mult(v, n):
    lo = (v // n) * n
    hi = lo + n
    return lo if (v - lo) <= (hi - v) else hi


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = dict()
    i = 1
    while i < len(sys.argv):
        if sys.argv[i].startswith('--'):
            k = sys.argv[i][2:]
            if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith('--'):
                flags[k] = sys.argv[i + 1]; i += 2
            else:
                flags[k] = True; i += 1
        else:
            i += 1
    grid, N, outdir = args[0], int(args[1]), args[2]
    empty_std = float(flags.get('empty-std', 6))
    seam_delta = float(flags.get('seam-delta', 40))
    N = int(N)
    os.makedirs(outdir, exist_ok=True)

    im = Image.open(grid).convert('RGB')
    w, h = im.size
    report = {'source': grid, 'orig_size': [w, h], 'N': N}
    if w % N or h % N:
        tw, th = nearest_mult(w, N), nearest_mult(h, N)
        report['resized_to'] = [tw, th]
        im = im.resize((tw, th))
        w, h = tw, th
    cw, ch = w // N, h // N
    report['cell'] = [cw, ch]

    cells = []
    empties, seams = [], []
    for r in range(N):
        for c in range(N):
            k = r * N + c
            box = (c * cw, r * ch, (c + 1) * cw, (r + 1) * ch)
            cell = im.crop(box)
            outp = os.path.join(outdir, 'cell_%02d.png' % k)
            cell.save(outp)
            g = cell.convert('L')
            std = ImageStat.Stat(g).stddev[0]
            # 四周 2px 环带
            border = []
            bw = min(2, cw // 2, ch // 2)
            px = g.load()
            for x in range(cw):
                for y in list(range(bw)) + list(range(ch - bw, ch)):
                    border.append(px[x, y])
            for y in range(ch):
                for x in list(range(bw)) + list(range(cw - bw, cw)):
                    border.append(px[x, y])
            bmean = sum(border) / max(1, len(border))
            imean = ImageStat.Stat(g).mean[0]
            seam = bmean < (imean - seam_delta)          # 边缘明显更暗＝疑似分隔线/串色
            rec = {'k': k, 'std': round(std, 1), 'border_mean': round(bmean, 1),
                   'mean': round(imean, 1), 'path': outp}
            if std < empty_std:
                rec['empty'] = True; empties.append(k)
            if seam:
                rec['seam'] = True; seams.append(k)
            cells.append(rec)
    report['cells'] = cells
    report['empty_cells'] = empties
    report['seam_cells'] = seams
    report['ok'] = not empties and not seams

    # contact sheet（带序号 + 预期标签）供逐格读图核对顺序
    if flags.get('contact'):
        labels = []
        if flags.get('labels'):
            labels = json.load(open(flags['labels'], encoding='utf-8'))
        thumb = 220
        pad = 26
        sheet = Image.new('RGB', (N * (thumb + pad) + pad, N * (thumb + pad) + pad + 8), (245, 245, 245))
        d = ImageDraw.Draw(sheet)
        for r in range(N):
            for c in range(N):
                k = r * N + c
                cell = im.crop((c * cw, r * ch, (c + 1) * cw, (r + 1) * ch)).resize((thumb, thumb))
                x = pad + c * (thumb + pad); y = pad + r * (thumb + pad)
                sheet.paste(cell, (x, y))
                lab = ('%d' % k) + ((' ' + str(labels[k])[:22]) if k < len(labels) else '')
                d.rectangle([x, y - 22, x + thumb, y], fill=(30, 30, 30))
                d.text((x + 4, y - 20), lab, fill=(255, 255, 255))
        sheet.save(flags['contact'])
        report['contact'] = flags['contact']

    jpath = os.path.join(outdir, 'slice-report.json')
    json.dump(report, open(jpath, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('切片 %d×%d=%d 格｜源 %dx%d→cell %dx%d｜empty=%s seam=%s｜report=%s'
          % (N, N, len(cells), *report['orig_size'], cw, ch, empties or '无', seams or '无', jpath))
    if flags.get('contact'):
        print('contact sheet:', flags['contact'])
    sys.exit(0 if report['ok'] else 3)


if __name__ == '__main__':
    main()
