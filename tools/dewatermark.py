#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dewatermark.py — 去除生图工具自动加在整图右下角的 "AI生成/WORKBUDDY" 水印。

切片后水印只落在末格(cell_08)右下角。做法：取水印区域正上方同尺寸图像块，
垂直镜像后贴回，边缘 12px 渐变羽化；只处理疑似水印格，其余格零改动。

用法：python3 tools/dewatermark.py <cell.png> [--check] [--force]
  --check 只报告是否疑似含水印，不改文件
"""
import sys, os
from PIL import Image, ImageFilter


def has_watermark(im):
    """右下角区域若存在与整体色调差异明显的高对比文字块，判为疑似。"""
    w, h = im.size
    box = im.crop((int(w * 0.60), int(h * 0.85), w, h)).convert('RGB')
    # 水印为半透明白字，局部亮度方差与均值会偏高
    px = list(box.getdata())
    if not px:
        return False
    lum = [0.299 * r + 0.587 * g + 0.114 * b for r, g, b in px]
    mean = sum(lum) / len(lum)
    high = sum(1 for v in lum if v > 200) / len(lum)
    return high > 0.02 or mean > 205


def clean(im):
    im = im.convert('RGB')
    w, h = im.size
    x0, y0 = int(w * 0.58), int(h * 0.84)
    bw, bh = w - x0, h - y0
    # 取正上方同尺寸块垂直镜像：不引入人物结构重复（横向镜像会在地面处出现第二条腿）
    src = im.crop((x0, y0 - bh, x0 + bw, y0)).transpose(Image.FLIP_TOP_BOTTOM)
    mask = Image.new('L', (bw, bh), 255)
    fade = min(14, bh // 2)
    mp = mask.load()
    for y in range(fade):
        a = int(255 * y / fade)
        for x in range(bw):
            mp[x, y] = a
    mask = mask.filter(ImageFilter.GaussianBlur(2))
    im.paste(src, (x0, y0), mask)
    return im


def main():
    p = sys.argv[1]
    check = '--check' in sys.argv
    force = '--force' in sys.argv
    im = Image.open(p)
    hit = has_watermark(im)
    print('%s 疑似水印=%s' % (os.path.basename(p), hit))
    if check or not hit and not force:
        return
    out = clean(im)
    out.save(p)
    print('  已修复')


if __name__ == '__main__':
    main()
