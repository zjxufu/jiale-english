#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""glyph_ascii.py — 纯 python 把 SVG path 采样成 ASCII 点阵，用来在没有浏览器的机器上
肉眼核对字母形状是否正确（可观测性：本机不可跑浏览器，但几何可读性必须自证）。
用法：
  python3 tools/glyph_ascii.py A           # 打印 A 大写+小写
  python3 tools/glyph_ascii.py all         # 打印全部（上下两行对照）
"""
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import letter_strokes as LS


def parse(d):
    """返回 [(x,y), ...] 采样点列表。支持 M/L/Q/C/Z（绝对坐标）。"""
    toks = re.findall(r'([MLQCZ])|(-?\d+(?:\.\d+)?)', d)
    cmds = []
    i = 0
    cur = None
    nums = []
    for c, n in toks:
        if c:
            if cur is not None:
                cmds.append((cur, nums))
            cur = c
            nums = []
        else:
            nums.append(float(n))
    if cur is not None:
        cmds.append((cur, nums))

    pts = []
    x = y = 0.0
    sx = sy = 0.0
    for cmd, args in cmds:
        if cmd == 'M':
            x, y = args[0], args[1]
            sx, sy = x, y
            pts.append((x, y))
        elif cmd == 'L':
            for k in range(0, len(args), 2):
                nx, ny = args[k], args[k + 1]
                _seg(pts, (x, y), 'L', (nx, ny))
                x, y = nx, ny
        elif cmd == 'Q':
            for k in range(0, len(args), 4):
                cx, cy, nx, ny = args[k:k + 4]
                _seg(pts, (x, y), 'Q', (cx, cy, nx, ny))
                x, y = nx, ny
        elif cmd == 'C':
            for k in range(0, len(args), 6):
                c1x, c1y, c2x, c2y, nx, ny = args[k:k + 6]
                _seg(pts, (x, y), 'C', (c1x, c1y, c2x, c2y, nx, ny))
                x, y = nx, ny
        elif cmd == 'Z':
            _seg(pts, (x, y), 'L', (sx, sy))
            x, y = sx, sy
    return pts


def _seg(pts, start, kind, p):
    x0, y0 = start
    if kind == 'L':
        x1, y1 = p
        n = 24
        for t in range(1, n + 1):
            u = t / n
            pts.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))
    elif kind == 'Q':
        cx, cy, x1, y1 = p
        n = 30
        for t in range(1, n + 1):
            u = t / n
            iu = 1 - u
            pts.append((iu * iu * x0 + 2 * iu * u * cx + u * u * x1,
                        iu * iu * y0 + 2 * iu * u * cy + u * u * y1))
    elif kind == 'C':
        c1x, c1y, c2x, c2y, x1, y1 = p
        n = 40
        for t in range(1, n + 1):
            u = t / n
            iu = 1 - u
            pts.append((iu ** 3 * x0 + 3 * iu * iu * u * c1x + 3 * iu * u * u * c2x + u ** 3 * x1,
                        iu ** 3 * y0 + 3 * iu * iu * u * c1y + 3 * iu * u * u * c2y + u ** 3 * y1))


def render(paths, vb_h, cols=30, rows=26):
    grid = [[' '] * cols for _ in range(rows)]
    for d in paths:
        for (x, y) in parse(d):
            cx = int(round((x / 100.0) * (cols - 1)))
            cy = int(round((y / float(vb_h)) * (rows - 1)))
            if 0 <= cy < rows and 0 <= cx < cols:
                grid[cy][cx] = '#'
    return ['|' + ''.join(r) + '|' for r in grid]


def show(letter):
    up = [s['d'] for s in LS.L[letter]['upper']]
    lo = [s['d'] for s in LS.L[letter]['lower']]
    gu = render(up, 130)
    gl = render(lo, 145)
    print("=== %s / %s ===" % (letter, letter.lower()))
    for a, b in zip(gu, gl):
        print(a + "   " + b)
    print()


if __name__ == '__main__':
    arg = sys.argv[1] if len(sys.argv) > 1 else 'A'
    if arg == 'all':
        for ch in sorted(LS.L):
            show(ch)
    else:
        show(arg.upper())
